'use strict';

/**
 * STORY MODE progress and rewards (the matches: socket/onlineMatch.js alone, socket/coopMatch.js with a friend;
 * the story, its fights and rewards: godot/data/story.json through shared/story.js).
 *
 * story_progress keeps each player's attempts and clears of each mission (its number: `chapter`). The first mission
 * of every campaign is open; the others open once a mission that leads to them is cleared, so every road stays open
 * for another time through. The first clear of a mission pays the `rewards` of its step (the last one also `finish`:
 * a free pack); any other result pays like a CPU match, under the same daily limit
 * (postMatch.resolveCpuMatch). Joining someone else's mission counts just as if it were your own, open to you yet or
 * not: the clear, its pay, and what it opens.
 * story_runs keeps the way they went this time through (winning the first mission again starts another), with what
 * they chose at each question (choose); story_endings the endings they've seen. Missions and endings together make
 * the campaign's percentage.
 * A finished campaign makes the player its clan's champion: that clan's finisher turns gold (championsOf, in the
 * match profiles), and gives them its prize card (the campaign's `prize`; givePrize), once: a card that's in no pack.
 * Each of its two endings wins a leader of its clan (the campaign's `leaders`; giveLeader), the first time it's chosen.
 * Those who finished it, or saw an ending, before there was a card for it get theirs when the server starts (settlePrizes). Counters for the achievements: story_chapters, story_campaigns, story_done_<clan>, story_full (100%).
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

/** The missions of a campaign a player has cleared (progressOf's), as a Set of numbers. */
const clearedIn = (progress, clan) => new Set(Object.entries(progress[clan] || {}).filter(([, p]) => p.clears > 0).map(([n]) => Number(n)));

/** { clan: Set of the endings seen } */
async function endingsOf(db, playerId) {
    const { rows } = await db.query('SELECT clan, ending FROM story_endings WHERE player_id = $1', [playerId]);
    const out = {};
    for (const r of rows) (out[r.clan] ||= new Set()).add(r.ending);
    return out;
}

/** { clan: { path, next, ending, runs } }: the latest time through each campaign. */
async function runsOf(db, playerId) {
    const { rows } = await db.query('SELECT clan, path, next, ending, runs FROM story_runs WHERE player_id = $1', [playerId]);
    return Object.fromEntries(rows.map(({ clan, ...r }) => [clan, r]));
}

/** The clans whose campaigns the player has finished. */
async function championsOf(playerId) {
    const { CAMPAIGNS, isLast } = await story;
    const { rows } = await pool.query('SELECT clan, chapter FROM story_progress WHERE player_id = $1 AND clears > 0', [playerId]);
    return CAMPAIGNS.filter(c => rows.some(r => r.clan === c.clan && isLast(c.clan, r.chapter))).map(c => c.clan);
}

/** The Story Mode screen: every campaign's missions, open or not, cleared or not, what the first clear pays, the way
 *  this time through went, the endings seen, and how much of it is done.
 *  (Its words and pictures are in the game's own copy of story.json.) */
async function status(playerId) {
    const { STORY, CAMPAIGNS, chapterFight, isOpen, isLast, percent, storyPrize, storyLeader } = await story;
    const [progress, endings, runs] = await Promise.all([progressOf(pool, playerId), endingsOf(pool, playerId), runsOf(pool, playerId)]);
    const campaigns = CAMPAIGNS.map(c => {
        const cleared = clearedIn(progress, c.clan), seen = endings[c.clan] || new Set();
        return {
            clan: c.clan, night: c.night, finished: [...cleared].some(n => isLast(c.clan, n)), percent: percent(c.clan, cleared, seen),
            prize: storyPrize(c.clan),
            endings: Object.entries(c.endings).map(([id, title]) => ({ id, title, seen: seen.has(id), leader: storyLeader(c.clan, id) })),
            run: runs[c.clan] || { path: [], next: null, ending: null, runs: 0 },
            chapters: c.chapters.map((ch, i) => {
                const n = i + 1, p = progress[c.clan]?.[n] || {};
                const fight = (mode) => { const { lv } = chapterFight(c.clan, n, mode); return { morale: lv.morale, authority: lv.authority || 0, draw: lv.draw || 0, ai: lv.ai }; };
                return { chapter: n, step: ch.step, from: ch.from, unlocked: isOpen(c.clan, n, cleared), clears: p.clears || 0, attempts: p.attempts || 0,
                    reward: { ...STORY.rewards[ch.step - 1], ...(isLast(c.clan, n) ? STORY.finish : {}) }, solo: fight('solo'), coop: fight('coop') };
            }),
        };
    });
    return { campaigns, percent: Math.floor(campaigns.reduce((s, c) => s + c.percent, 0) / (campaigns.length || 1)) };
}

/** A mission for a player: { open: whether they've got to it themselves } or { error }. guest: joining someone else's. */
async function entry(playerId, clan, n, guest = false) {
    const { findChapter, isOpen } = await story;
    const ch = findChapter(clan, n);
    if (!ch) return { error: "That mission isn't in the story." };
    const open = isOpen(clan, Number(n), clearedIn(await progressOf(pool, playerId), clan));
    return open || guest ? { open } : { error: `Win ${ch.from.map(p => `“${findChapter(clan, p).title}”`).join(' or ')} first.` };
}

/**
 * What a player chose at the end of a mission they've cleared: the mission to go to, or an ending (its id).
 * → { run, percent, full: that made it 100%, seen: an ending they hadn't seen, leader: the one it won them, or null } or { error }
 */
async function choose(playerId, clan, chapter, pick) {
    const { findChapter, choices, wayTo, percent } = await story;
    const n = Number(chapter);
    if (!Number.isInteger(n) || !findChapter(clan, n)) return { error: "That mission isn't in the story." };
    const can = choices(clan, n), ends = can.ending.includes(pick);
    if (!ends && !can.go.includes(pick)) return { error: "That isn't one of the choices." };
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);   // (one thing at a time, as record)
        const cleared = clearedIn(await progressOf(client, playerId), clan);
        if (!cleared.has(n)) { await client.query('ROLLBACK'); return { error: 'Win that mission first.' }; }
        const seen = (await endingsOf(client, playerId))[clan] || new Set();
        const was = percent(clan, cleared, seen), fresh = ends && !seen.has(pick);
        const path = wayTo(clan, n, (await runsOf(client, playerId))[clan]?.path, cleared);
        const { rows: [run] } = await client.query(
            `INSERT INTO story_runs (player_id, clan, path, next, ending) VALUES ($1, $2, $3, $4, $5)
             ON CONFLICT (player_id, clan) DO UPDATE SET path = EXCLUDED.path, next = EXCLUDED.next, ending = EXCLUDED.ending, updated_at = NOW()
             RETURNING path, next, ending, runs`, [playerId, clan, path, ends ? null : pick, ends ? pick : null]);
        if (fresh) {
            await client.query('INSERT INTO story_endings (player_id, clan, ending) VALUES ($1, $2, $3)', [playerId, clan, pick]);
            seen.add(pick);
        }
        const leader = ends ? await giveLeader(client, playerId, clan, pick) : null;
        const now = percent(clan, cleared, seen), full = now === 100 && was < 100;
        if (full) await bump(client, playerId, 'story_full');
        await client.query('COMMIT');
        return { run, percent: now, full, seen: fresh, leader };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

/**
 * A finished chapter, as the server saw it → the player's rewards, like economy/turf.js resolve:
 *   { won, story: clan, chapter, first, finished (this win ended the campaign), percent, prize (the campaign's card, if this win
 *     gave it, or null), karatEarned, xpEarned, packs, ... }
 */
async function resolve({ playerId, clan, chapter, won, turns = 0, difficulty = 'normal' }) {
    const { about, paid } = await record({ playerId, clan, chapter, won });
    return { ...(paid || await resolveCpuMatch({ playerId, outcome: won ? 'win' : 'loss', difficulty })), ...about, turns };
}

/** A card of the story's (its game ID, or null: none), into a player's collection, if mark() says they haven't had it.
 *  → its game ID or null */
async function giveOnce(client, playerId, id, mark) {
    if (!id) return null;
    const { rows: [card] } = await client.query('SELECT id FROM cards WHERE art_url = $1', [id]);
    if (!card) {   // (they get it once it's there: settlePrizes)
        console.error(`[Story] Prize card ${id} isn't in the cards table`);
        return null;
    }
    if (!(await mark()).rowCount) return null;
    await client.query(
        `INSERT INTO player_inventory (player_id, card_id, quantity) VALUES ($1, $2, 1)
         ON CONFLICT (player_id, card_id) DO UPDATE SET quantity = player_inventory.quantity + 1`, [playerId, card.id]);
    return id;
}

/** The card for finishing a campaign (its last mission, n, is won), if they haven't had it. → its game ID or null */
async function givePrize(client, playerId, clan, n) {
    return giveOnce(client, playerId, (await story).storyPrize(clan), () => client.query(
        `UPDATE story_progress SET prize_at = NOW() WHERE player_id = $1 AND clan = $2 AND chapter = $3 AND clears > 0 AND prize_at IS NULL`, [playerId, clan, n]));
}

/** The leader an ending they've seen wins, if they haven't had it. → its game ID or null */
async function giveLeader(client, playerId, clan, ending) {
    return giveOnce(client, playerId, (await story).storyLeader(clan, ending), () => client.query(
        'UPDATE story_endings SET leader_at = NOW() WHERE player_id = $1 AND clan = $2 AND ending = $3 AND leader_at IS NULL', [playerId, clan, ending]));
}

/** When the server starts: the prize cards of campaigns finished before they had one, and the leaders of endings seen before
 *  they won any, each with a mail. → how many */
async function settlePrizes() {
    const { CAMPAIGNS, isLast, storyPrize, storyLeader } = await story;
    const { CARD_CATALOG } = await import('../../shared/cards.js');
    let given = 0;
    /** give(client, player) → a card's id or null; mail(the card's name) → [subject, words] */
    const settle = async (players, give, mail) => {
        for (const { player_id: id } of players) {
            const client = await pool.connect();
            try {
                await client.query('BEGIN');
                const card = await give(client, id);
                if (card) {
                    await client.query("INSERT INTO player_mail (player_id, sender, subject, body) VALUES ($1, 'AlleyWay Brawlers', $2, $3)", [id, ...mail(CARD_CATALOG[card].name)]);
                    given++;
                }
                await client.query('COMMIT');
            } catch (err) {
                await client.query('ROLLBACK').catch(() => {});
                throw err;
            } finally {
                client.release();
            }
        }
    };
    for (const c of CAMPAIGNS) {
        if (storyPrize(c.clan)) {
            const n = c.chapters.findIndex((_, i) => isLast(c.clan, i + 1)) + 1;
            const { rows } = await pool.query('SELECT player_id FROM story_progress WHERE clan = $1 AND chapter = $2 AND clears > 0 AND prize_at IS NULL', [c.clan, n]);
            await settle(rows, (client, id) => givePrize(client, id, c.clan, n), name => [`Your prize for finishing ${c.title}`,
                `Every Story Mode campaign now has a prize card of its own, and you've finished ${c.title} already. ${name}, a Legendary card, is in your collection.`]);
        }
        for (const [ending, title] of Object.entries(c.endings)) {
            if (!storyLeader(c.clan, ending)) continue;
            const { rows } = await pool.query('SELECT player_id FROM story_endings WHERE clan = $1 AND ending = $2 AND leader_at IS NULL', [c.clan, ending]);
            await settle(rows, (client, id) => giveLeader(client, id, c.clan, ending), name => ['A new leader has joined you',
                `Every ending in Story Mode now wins you a leader, and you've already seen "${title}" in ${c.title}. ${name} is in your collection: open a deck in the deck builder and choose CHANGE LEADER to put them in charge.`]);
        }
    }
    if (given) console.log(`[Story] ${given} prize card${given === 1 ? '' : 's'} given for campaigns finished, or endings seen, before.`);
    return given;
}

/** Count the attempt (and the clear), and pay a first clear: { about, paid: its rewards or null }. */
async function record({ playerId, clan, chapter, won }) {
    const { STORY, findChapter, isLast, wayTo, percent } = await story;
    const n = Number(chapter);
    if (!findChapter(clan, n)) throw new Error(`No story chapter ${clan} ${chapter}`);
    const last = isLast(clan, n);
    const client = await pool.connect();
    let paid = null, prize = null;
    try {
        await client.query('BEGIN');
        const { rows: [p] } = await client.query('SELECT karat, xp, level FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        if (!p) throw new Error(`Player ${playerId} not found`);
        const cleared = clearedIn(await progressOf(client, playerId), clan), seen = (await endingsOf(client, playerId))[clan] || new Set();
        const first = won && !cleared.has(n), was = percent(clan, cleared, seen);
        await client.query(
            `INSERT INTO story_progress (player_id, clan, chapter, clears, attempts, first_cleared_at)
             VALUES ($1, $2, $3, $4, 1, CASE WHEN $4 > 0 THEN NOW() END)
             ON CONFLICT (player_id, clan, chapter) DO UPDATE SET
                clears = story_progress.clears + EXCLUDED.clears, attempts = story_progress.attempts + 1,
                first_cleared_at = COALESCE(story_progress.first_cleared_at, EXCLUDED.first_cleared_at)`,
            [playerId, clan, n, won ? 1 : 0]);
        if (won) {   // (the first mission won again: another time through)
            const path = wayTo(clan, n, (await runsOf(client, playerId))[clan]?.path, cleared);
            await client.query(
                `INSERT INTO story_runs (player_id, clan, path) VALUES ($1, $2, $3)
                 ON CONFLICT (player_id, clan) DO UPDATE SET path = EXCLUDED.path, next = NULL, ending = NULL,
                    runs = story_runs.runs + $4, updated_at = NOW()`, [playerId, clan, path, path.length === 1 ? 1 : 0]);
            cleared.add(n);
        }
        const now = percent(clan, cleared, seen);
        if (now === 100 && was < 100) await bump(client, playerId, 'story_full');
        if (first) {
            const pay = { ...STORY.rewards[findChapter(clan, n).step - 1], ...(last ? STORY.finish : {}) };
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
        if (won && last) prize = await givePrize(client, playerId, clan, n);
        await client.query('COMMIT');
        return { paid, about: { won, story: clan, chapter: n, first, finished: first && last, percent: now, prize } };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

module.exports = { status, entry, choose, resolve, progressOf, championsOf, settlePrizes };
