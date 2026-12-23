'use strict';

/**
 * STORY MODE progress and rewards (the matches: socket/onlineMatch.js alone, socket/coopMatch.js with a friend;
 * the story, its fights and rewards: godot/data/story.json through shared/story.js).
 *
 * story_progress keeps each player's attempts and clears of each chapter. Chapter 1 of every campaign is open; each
 * one after it opens once the one before is cleared. The first clear of a chapter pays its `rewards` (the last one
 * also `finish`: a free pack); any other result pays like a CPU match, under the same daily limit
 * (postMatch.resolveCpuMatch). Someone helping a friend with a chapter that isn't open to them yet is paid like
 * that too, and it doesn't count as their clear, so nobody is carried past the story.
 * A finished campaign makes the player its clan's champion: that clan's finisher turns gold (championsOf, in the
 * match profiles). Counters for the achievements: story_chapters, story_campaigns, story_done_<clan>.
 */

const { pool } = require('../db/pool');
const { bump } = require('./counters');
const { calcLevel, levelRewards, resolveCpuMatch } = require('./postMatch');

const story = import('../../shared/story.js');

/** { clan: {chapter: {clears, attempts}} } */
async function progressOf(db, playerId) {
    const { rows } = await db.query('SELECT clan, chapter, clears, attempts FROM story_progress WHERE player_id = $1', [playerId]);
    const out = {};
    for (const r of rows) (out[r.clan] ||= {})[r.chapter] = { clears: r.clears, attempts: r.attempts };
    return out;
}

/** Whether a chapter is open: the first always, the others once the one before is cleared. */
function unlocked(progress, clan, n) {
    return Number(n) <= 1 || (progress?.[clan]?.[Number(n) - 1]?.clears || 0) > 0;
}

/** The clans whose campaigns the player has finished. */
async function championsOf(playerId) {
    const { CAMPAIGNS } = await story;
    const { rows } = await pool.query('SELECT clan, chapter FROM story_progress WHERE player_id = $1 AND clears > 0', [playerId]);
    return CAMPAIGNS.filter(c => rows.some(r => r.clan === c.clan && r.chapter === c.chapters.length)).map(c => c.clan);
}

/** The Story Mode screen: every campaign's chapters, open or not, cleared or not, and what the first clear pays.
 *  (Its words and pictures are in the game's own copy of story.json.) */
async function status(playerId) {
    const { STORY, CAMPAIGNS, chapterFight } = await story;
    const progress = await progressOf(pool, playerId);
    return {
        campaigns: CAMPAIGNS.map(c => ({
            clan: c.clan, night: c.night, finished: (progress[c.clan]?.[c.chapters.length]?.clears || 0) > 0,
            chapters: c.chapters.map((_, i) => {
                const n = i + 1, p = progress[c.clan]?.[n] || {};
                const fight = (mode) => { const { lv } = chapterFight(c.clan, n, mode); return { morale: lv.morale, authority: lv.authority || 0, ai: lv.ai }; };
                return { chapter: n, unlocked: unlocked(progress, c.clan, n), clears: p.clears || 0, attempts: p.attempts || 0,
                    reward: { ...STORY.rewards[i], ...(n === c.chapters.length ? STORY.finish : {}) }, solo: fight('solo'), coop: fight('coop') };
            }),
        })),
    };
}

/** A chapter for a player: { open: whether it's theirs to clear } or { error }. guest: helping a friend. */
async function entry(playerId, clan, n, guest = false) {
    const { findChapter } = await story;
    if (!findChapter(clan, n)) return { error: "That chapter isn't in the story." };
    const open = unlocked(await progressOf(pool, playerId), clan, n);
    return open || guest ? { open } : { error: `Finish chapter ${n - 1} first.` };
}

/**
 * A finished chapter, as the server saw it → the player's rewards, like economy/turf.js resolve:
 *   { won, story: clan, chapter, first, finished (this win ended the campaign), karatEarned, xpEarned, packs, ... }
 */
async function resolve({ playerId, clan, chapter, won, turns = 0, difficulty = 'normal' }) {
    const { about, paid } = await record({ playerId, clan, chapter, won });
    return { ...(paid || await resolveCpuMatch({ playerId, outcome: won ? 'win' : 'loss', difficulty })), ...about, turns };
}

/** Count the attempt (and the clear), and pay a first clear: { about, paid: its rewards or null }. */
async function record({ playerId, clan, chapter, won }) {
    const { STORY, findCampaign, findChapter } = await story;
    const n = Number(chapter), campaign = findCampaign(clan);
    if (!findChapter(clan, n)) throw new Error(`No story chapter ${clan} ${chapter}`);
    const last = n === campaign.chapters.length;
    const client = await pool.connect();
    let paid = null;
    try {
        await client.query('BEGIN');
        const { rows: [p] } = await client.query('SELECT karat, xp, level FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        if (!p) throw new Error(`Player ${playerId} not found`);
        const progress = await progressOf(client, playerId);
        const open = unlocked(progress, clan, n);
        const first = won && open && !(progress[clan]?.[n]?.clears > 0);
        if (open) {
            await client.query(
                `INSERT INTO story_progress (player_id, clan, chapter, clears, attempts, first_cleared_at)
                 VALUES ($1, $2, $3, $4, 1, CASE WHEN $4 > 0 THEN NOW() END)
                 ON CONFLICT (player_id, clan, chapter) DO UPDATE SET
                    clears = story_progress.clears + EXCLUDED.clears, attempts = story_progress.attempts + 1,
                    first_cleared_at = COALESCE(story_progress.first_cleared_at, EXCLUDED.first_cleared_at)`,
                [playerId, clan, n, won ? 1 : 0]);
        }
        if (first) {
            const pay = { ...STORY.rewards[n - 1], ...(last ? STORY.finish : {}) };
            const karat = Math.max(0, Math.trunc(pay.karat || 0)), xp = Math.max(0, Math.trunc(pay.xp || 0)), packs = Math.max(0, Math.trunc(pay.packs || 0));
            const newXp = p.xp + xp, newLevel = calcLevel(newXp), lvUp = levelRewards(p.level, newLevel);
            const { rows: [after] } = await client.query(
                `UPDATE players SET karat = karat + $2, xp = $3, level = $4, free_packs = free_packs + $5, wins = wins + 1
                  WHERE id = $1 RETURNING karat`, [playerId, karat, newXp, newLevel, packs + lvUp.packsEarned]);
            await bump(client, playerId, 'story_chapters');
            if (last) {
                await bump(client, playerId, 'story_campaigns');
                await bump(client, playerId, `story_done_${clan}`);
            }
            paid = { outcome: 'win', karatEarned: karat, xpEarned: xp, packs, newKarat: after.karat, newXp, newLevel,
                leveledUp: newLevel > p.level, ...lvUp };
        }
        await client.query('COMMIT');
        return { paid, about: { won, story: clan, chapter: n, first, finished: first && last, open } };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

module.exports = { status, entry, resolve, progressOf, unlocked, championsOf };
