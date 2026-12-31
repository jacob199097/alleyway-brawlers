'use strict';

/**
 * ACHIEVEMENTS
 * Goals beyond winning. Each one is measured against a stat (players columns, running totals in
 * player_counters, or the collection) and unlocks by itself once the stat reaches its target:
 * Karat and Dust are paid at once, and cosmetics become usable:
 *
 *   title   shown under the player's name instead of their level title
 *   avatar  'clan:<clan>' — the clan's emblem (other pictures: free ones, levels, clan mastery; a card you
 *           merely own is not a picture, so the unlocked ones mean something)
 *   back    '<clan>' — that clan's card back on any deck (players.card_back)
 *   cover   '<style>' — a free variant cover of that style, for a card of their choosing (economy/variants.js); a clan
 *           achievement's is for one of that clan's
 *
 * Clan achievements are made from the card data (shared/clans.js), so a new clan gets its own
 * without code changes. Matches report what happened through recordMatch (socket/onlineMatch.js);
 * other unlocks (packs, crafting, friends) are announced over the socket ("achievements").
 */

const { pool } = require('../db/pool');
const mastery = require('./mastery');
const { bump, best, counters } = require('./counters');

const START_MORALE = 6000;
const CLUTCH_MORALE = 500;

// { id, name, desc, stat, target, reward: {karat, dust, title, avatar, back} }
const BASE = [
    { id: 'first_win',    name: 'First Blood',      desc: 'Win a match.',                             stat: 'wins', target: 1,    reward: { karat: 100, title: 'Brawler' } },
    { id: 'wins_25',      name: 'Street Fighter',   desc: 'Win 25 matches.',                          stat: 'wins', target: 25,   reward: { karat: 300, title: 'Street Fighter', cover: 'newsprint' } },
    { id: 'wins_100',     name: 'King of the Alley', desc: 'Win 100 matches.',                        stat: 'wins', target: 100,  reward: { karat: 1000, title: 'King of the Alley', cover: 'foil' } },
    { id: 'matches_50',   name: 'Regular',          desc: 'Play 50 matches.',                         stat: 'matches', target: 50, reward: { dust: 200 } },
    { id: 'online_win',   name: 'Real Rival',       desc: 'Beat another player online.',              stat: 'wins_online', target: 1,  reward: { karat: 150 } },
    { id: 'online_25',    name: 'Rival',            desc: 'Beat 25 players online.',                  stat: 'wins_online', target: 25, reward: { dust: 500, title: 'Rival' } },
    { id: 'ranked_win',   name: 'Contender',        desc: 'Win a Ranked match.',                      stat: 'wins_ranked', target: 1,  reward: { karat: 200, title: 'Contender' } },
    { id: 'hard_cpu',     name: 'Machine Breaker',  desc: 'Beat the hard CPU.',                       stat: 'wins_hard_cpu', target: 1, reward: { karat: 200 } },
    { id: 'flawless',     name: 'Untouchable',      desc: 'Win without losing any Morale.',           stat: 'flawless', target: 1, reward: { dust: 300, title: 'Untouchable', cover: 'noir' } },
    { id: 'clutch',       name: 'Comeback Kid',     desc: `Win with ${CLUTCH_MORALE} Morale or less.`, stat: 'clutch', target: 1, reward: { karat: 200, title: 'Comeback Kid', cover: 'sketch' } },
    { id: 'kos_100',      name: 'Knockout Artist',  desc: "KO 100 of your opponents' characters.",    stat: 'kos', target: 100, reward: { karat: 300, title: 'Knockout Artist', cover: 'noir' } },
    { id: 'rampage',      name: 'Rampage',          desc: 'KO 5 characters in one match.',            stat: 'best_kos', target: 5, reward: { dust: 200 } },
    { id: 'promote_25',   name: 'Moving Up',        desc: 'Promote 25 characters.',                   stat: 'promotes', target: 25, reward: { dust: 200 } },
    { id: 'awaken',       name: 'Awakening',        desc: 'Awaken your leader.',                      stat: 'awakens', target: 1, reward: { karat: 150 } },
    // Crowd Hype (economy/hype.js)
    { id: 'hype_a',       name: 'Showtime',         desc: 'Reach A Hype in a 1v1 match.',             stat: 'hype_a', target: 1, reward: { karat: 100 } },
    { id: 'hype_s',       name: 'Alley Legend',     desc: 'Reach S Hype in a 1v1 match.',             stat: 'hype_s', target: 1, reward: { dust: 200, title: 'Crowd Favourite' } },
    { id: 'hype_s_25',    name: 'The Main Event',   desc: 'Reach S Hype in 25 1v1 matches.',          stat: 'hype_s', target: 25, reward: { karat: 500, title: 'The Main Event', cover: 'blacklight' } },
    { id: 'packs_10',     name: 'Pack Rat',         desc: 'Open 10 packs.',                           stat: 'packs', target: 10, reward: { dust: 300 } },
    { id: 'packs_50',     name: 'High Roller',      desc: 'Open 50 packs.',                           stat: 'packs', target: 50, reward: { title: 'High Roller', dust: 600, cover: 'pop' } },
    { id: 'collect_25',   name: 'Collector',        desc: 'Own 25 different cards.',                  stat: 'collection', target: 25, reward: { dust: 300, title: 'Collector', cover: 'comic' } },
    { id: 'collect_60',   name: 'Archivist',        desc: 'Own 60 different cards.',                  stat: 'collection', target: 60, reward: { dust: 500, title: 'Archivist', cover: 'sketch' } },
    { id: 'collect_150',  name: 'Connoisseur',      desc: 'Own 150 different cards.',                 stat: 'collection', target: 150, reward: { title: 'Connoisseur', cover: 'mural' } },
    { id: 'collect_300',  name: 'Shelf Trouble',    desc: 'Own 300 different cards.',                 stat: 'collection', target: 300, reward: { title: 'The Hoarder', cover: 'glass' } },
    { id: 'collect_600',  name: 'Every Face in Town', desc: 'Own 600 different cards.',               stat: 'collection', target: 600, reward: { title: 'Keeper of the Alley', cover: 'prism' } },
    { id: 'legendary',    name: 'Legend in Hand',   desc: 'Own a Legendary card.',                    stat: 'legendaries', target: 1, reward: { dust: 200 } },
    { id: 'craft_1',      name: 'Craftsman',        desc: 'Craft a card.',                            stat: 'crafted', target: 1, reward: { title: 'Craftsman' } },
    { id: 'craft_legend', name: 'Master Forger',    desc: 'Craft a Legendary card.',                  stat: 'crafted_legendary', target: 1, reward: { karat: 300, title: 'Master Forger' } },
    // Crew battles (economy/crewBattles.js)
    { id: 'crew_raid_1',  name: 'On the Offensive', desc: "Win one of your attacks in a crew battle.", stat: 'crew_raids', target: 1, reward: { dust: 150 } },
    { id: 'crew_stars_30', name: 'Star Taker',      desc: 'Take 30 stars for your crew in crew battles.', stat: 'crew_stars', target: 30, reward: { karat: 400, title: 'Star Taker', cover: 'newsprint' } },
    { id: 'crew_won_5',   name: 'Street War',       desc: 'Win 5 crew battles you attacked in.',      stat: 'crew_battles_won', target: 5, reward: { karat: 600, title: 'Warlord', cover: 'blacklight' } },
    // Variant covers (economy/variants.js)
    { id: 'covers_1',     name: 'First Printing',   desc: 'Put a variant cover on a card.',           stat: 'covers', target: 1, reward: { dust: 100 } },
    { id: 'covers_10',    name: 'Bagged and Boarded', desc: 'Own 10 variant covers.',                 stat: 'covers', target: 10, reward: { karat: 500, title: 'Cover Collector', cover: 'prism' } },
    { id: 'covers_25',    name: 'The Long Box',     desc: 'Own 25 variant covers.',                   stat: 'covers', target: 25, reward: { karat: 1000, title: 'The Curator', cover: 'prism' } },
    { id: 'daily_7',      name: 'Dedicated',        desc: 'Claim the day 7 daily reward.',            stat: 'daily_weeks', target: 1, reward: { karat: 200, title: 'Dedicated' } },
    // The Daily Puzzle (economy/puzzle.js)
    { id: 'puzzle_1',     name: 'One Turn Left',    desc: 'Solve a Daily Puzzle.',                     stat: 'puzzles', target: 1, reward: { dust: 50 } },
    { id: 'puzzle_25',    name: 'Schemer',          desc: 'Solve 25 Daily Puzzles.',                  stat: 'puzzles', target: 25, reward: { karat: 500, title: 'The Schemer' } },
    { id: 'puzzle_week',  name: 'Every Angle',      desc: 'Solve the Daily Puzzle 7 days in a row.',  stat: 'puzzle_streak', target: 7, reward: { dust: 300, title: 'Mastermind', cover: 'sketch' } },
    { id: 'scrap_50',     name: 'Recycler',         desc: 'Scrap 50 cards.',                          stat: 'scrapped', target: 50, reward: { karat: 150 } },
    { id: 'level_10',     name: 'Veteran',          desc: 'Reach level 10.',                          stat: 'level', target: 10, reward: { karat: 300, title: 'Veteran', cover: 'mural' } },
    { id: 'level_25',     name: 'Old Guard',        desc: 'Reach level 25.',                          stat: 'level', target: 25, reward: { karat: 800, title: 'Old Guard', cover: 'woodblock' } },
    { id: 'friends_5',    name: 'Crew Boss',        desc: 'Have 5 friends.',                          stat: 'friends', target: 5, reward: { karat: 200, title: 'Crew Boss' } },
    // Turf Defense (economy/turf.js)
    { id: 'turf_1',       name: 'Turf Defender',    desc: 'Beat a Turf Defense boss with a partner.', stat: 'turf_clears', target: 1, reward: { karat: 200, title: 'Turf Defender' } },
    { id: 'turf_all',     name: 'Block Captain',    desc: 'Beat four of the Turf Defense bosses.',      stat: 'turf_bosses', target: 4, reward: { dust: 500, title: 'Block Captain', cover: 'pop' } },
    { id: 'turf_nightmare', name: 'Nightmare Slayer', desc: 'Beat a Turf Defense boss on Nightmare.', stat: 'turf_nightmare', target: 1, reward: { dust: 600, title: 'Nightmare Slayer', cover: 'blacklight' } },
    // Story Mode (economy/story.js); each campaign's own title is below, with the clans'
    { id: 'story_1',      name: 'Lights Out',       desc: 'Win a Story Mode mission.',               stat: 'story_chapters', target: 1, reward: { karat: 50 } },
    { id: 'story_all',    name: 'The Lamplighter',  desc: 'Finish all six Story Mode campaigns.',     stat: 'story_campaigns', target: 6, reward: { karat: 500, dust: 500, title: 'The Lamplighter', cover: 'glass' } },
    { id: 'story_roads',  name: 'Every Road',       desc: 'Complete 100% of a Story Mode campaign: every mission and both endings.', stat: 'story_full', target: 1, reward: { karat: 300, title: 'Pathfinder', cover: 'newsprint' } },
    { id: 'story_whole',  name: 'The Whole Story',  desc: 'Complete 100% of all six Story Mode campaigns.', stat: 'story_full', target: 6, reward: { karat: 1000, dust: 1000, title: 'The Storyteller', cover: 'foil' } },
];

/** "a" or "an" before a word ("an Underworld deck"). */
const article = (word) => (/^[aeiou]/i.test(String(word)) ? 'an' : 'a');

/** Every achievement: the fixed ones, then two per clan in the game. */
async function definitions() {
    const { clanList } = await import('../../shared/clans.js');
    const out = [...BASE];
    for (const c of clanList()) {
        out.push({ id: `clan_${c.id}_10`, name: `${c.name} Loyalist`, desc: `Win 10 matches with ${article(c.name)} ${c.name} deck.`,
            stat: `wins_clan_${c.id}`, target: 10, clan: c.id,
            reward: { back: c.id, avatar: `clan:${c.id}`, title: `${c.name} Loyalist` } });
        out.push({ id: `clan_${c.id}_50`, name: `${c.name} Legend`, desc: `Win 50 matches with ${article(c.name)} ${c.name} deck.`,
            stat: `wins_clan_${c.id}`, target: 50, clan: c.id,
            reward: { dust: 500, title: `${c.name} Legend`, cover: 'foil' } });
    }
    const { CAMPAIGNS } = await import('../../shared/story.js');
    for (const c of CAMPAIGNS) {   // (a title and, on the board, the clan's finisher in gold: match profiles' champion)
        const name = clanList().find(x => x.id === c.clan)?.name || c.clan;
        out.push({ id: `story_${c.clan}`, name: c.title, desc: `Finish the ${name} campaign in Story Mode.`,
            stat: `story_done_${c.clan}`, target: 1, clan: c.clan, reward: { title: `${name} Champion` } });
    }
    return out;
}

/** Everything achievements are measured against, for one player. */
async function stats(db, playerId) {
    const { gameCardIds } = require('./packOpener');
    const [{ rows: [p] }, totals, { rows: owned }, { rows: [f] }] = await Promise.all([
        db.query('SELECT wins, losses, draws, level FROM players WHERE id = $1', [playerId]),
        counters(db, playerId),
        db.query(`SELECT c.art_url, c.rarity FROM player_inventory pi JOIN cards c ON c.id = pi.card_id
                  WHERE pi.player_id = $1 AND c.art_url = ANY($2)`, [playerId, await gameCardIds()]),
        db.query(`SELECT COUNT(*)::int AS n FROM friendships WHERE status = 'accepted'
                  AND (requester_id = $1 OR addressee_id = $1)`, [playerId]),
    ]);
    if (!p) return null;
    return {
        ...totals,
        wins: p.wins, level: p.level, matches: p.wins + p.losses + p.draws,
        collection: owned.length, legendaries: owned.filter(r => r.rarity >= 5).length,
        friends: f.n,
    };
}

/** Unlock everything the player has earned but doesn't have yet, paying its Karat and Dust. → the new ones */
async function check(playerId) {
    if (!playerId || String(playerId).startsWith('cpu:')) return [];
    const [defs, st, { rows }] = await Promise.all([
        definitions(), stats(pool, playerId),
        pool.query('SELECT achievement_id FROM player_achievements WHERE player_id = $1', [playerId]),
    ]);
    if (!st) return [];
    const have = new Set(rows.map(r => r.achievement_id));
    const fresh = [];
    for (const a of defs) {
        if (have.has(a.id) || (st[a.stat] || 0) < a.target) continue;
        const client = await pool.connect();
        try {
            await client.query('BEGIN');
            // The insert is the claim: a second check running at the same time pays nothing
            const { rowCount } = await client.query(
                `INSERT INTO player_achievements (player_id, achievement_id) VALUES ($1, $2) ON CONFLICT DO NOTHING`,
                [playerId, a.id]);
            if (rowCount && (a.reward.karat || a.reward.dust)) {
                await client.query('UPDATE players SET karat = karat + $1, dust = dust + $2 WHERE id = $3',
                    [a.reward.karat || 0, a.reward.dust || 0, playerId]);
            }
            await client.query('COMMIT');
            if (rowCount) fresh.push(publicView(a));
        } catch (err) {
            await client.query('ROLLBACK');
            console.error('[Achievements] unlock failed:', err.message);
        } finally {
            client.release();
        }
    }
    return fresh;
}

const publicView = (a) => ({ id: a.id, name: a.name, desc: a.desc, reward: a.reward });

// Unlocks outside a match are announced over the player's socket (server.js sets this)
let notifier = null;
function setNotifier(fn) { notifier = fn; }

/** check(), then tell the player about anything new. For unlocks outside matches. */
async function checkAndAnnounce(playerId) {
    try {
        const fresh = await check(playerId);
        if (fresh.length) notifier?.(playerId, 'achievements', { unlocked: fresh });
        return fresh;
    } catch (err) {
        console.error('[Achievements] check failed:', err.message);
        return [];
    }
}

/**
 * A finished match, from the server's own record of it. Updates the player's totals and returns
 * the achievements it unlocked (sent with mp:over).
 *   m = { playerId, outcome, mode, difficulty, clan, kos, promotes, awakens, morale }
 */
async function recordMatch(m) {
    if (!m.playerId || String(m.playerId).startsWith('cpu:')) return [];
    const win = m.outcome === 'win';
    const id = m.playerId;
    try {
        await pool.query('UPDATE players SET last_played_at = NOW() WHERE id = $1', [id]);   // (profiles: "last played")
        await bump(pool, id, 'kos', m.kos || 0);
        await best(pool, id, 'best_kos', m.kos || 0);
        await bump(pool, id, 'promotes', m.promotes || 0);
        await bump(pool, id, 'awakens', m.awakens || 0);
        if (win) {
            const cpu = String(m.mode || '').startsWith('cpu');   // (cpu, cpu_ranked, cpu_challenge, cpu_ghost, cpu_crew)
            if (!cpu) await bump(pool, id, 'wins_online');
            if (m.mode === 'ranked' || m.mode === 'cpu_ranked') await bump(pool, id, 'wins_ranked');
            if (m.mode === 'cpu_ranked' || (['cpu', 'cpu_ghost', 'cpu_crew'].includes(m.mode) && m.difficulty === 'hard')) await bump(pool, id, 'wins_hard_cpu');
            if (m.morale >= START_MORALE) await bump(pool, id, 'flawless');
            if (m.morale > 0 && m.morale <= CLUTCH_MORALE) await bump(pool, id, 'clutch');
            if (m.clan && /^[a-z0-9_]+$/.test(m.clan)) await bump(pool, id, `wins_clan_${m.clan}`);
        }
        const unlocked = await check(id);
        // Clan mastery levels reached this match (economy/mastery.js) show as banners too
        return [...unlocked, ...await mastery.record(id, m.clan, m.outcome).catch((err) => {
            console.error('[Mastery] record failed:', err.message);
            return [];
        })];
    } catch (err) {
        console.error('[Achievements] recordMatch failed:', err.message);
        return [];
    }
}

/** Every achievement with the player's progress, plus what they've unlocked to wear. */
async function overview(playerId) {
    await check(playerId);   // catches up on anything earned before achievements existed
    const [defs, st, { rows }, { rows: [p] }] = await Promise.all([
        definitions(), stats(pool, playerId),
        pool.query('SELECT achievement_id, unlocked_at FROM player_achievements WHERE player_id = $1', [playerId]),
        pool.query('SELECT avatar_url, title, card_back, border, banner FROM players WHERE id = $1', [playerId]),
    ]);
    const at = new Map(rows.map(r => [r.achievement_id, r.unlocked_at]));
    return {
        achievements: defs.map(a => ({
            ...publicView(a), clan: a.clan || null, target: a.target,
            progress: Math.min(a.target, st?.[a.stat] || 0),
            unlocked: at.has(a.id), unlockedAt: at.get(a.id) || null,
        })),
        cosmetics: await cosmetics(playerId, defs, new Set(at.keys())),
        mastery: await mastery.overview(playerId),
        equipped: { avatar: p?.avatar_url || '', title: p?.title || null, back: p?.card_back || null, border: p?.border || null, banner: p?.banner || null },
    };
}

/** What the player may wear: { avatars, titles: [{id, text}], backs, borders: [{id, text, tier}] } */
async function cosmetics(playerId, defs, unlocked) {
    defs = defs || await definitions();
    if (!unlocked) {
        const { rows } = await pool.query('SELECT achievement_id FROM player_achievements WHERE player_id = $1', [playerId]);
        unlocked = new Set(rows.map(r => r.achievement_id));
    }
    const got = defs.filter(a => unlocked.has(a.id));
    // Every 5 levels: a profile picture ("level:5", "level:10", ...; economy/postMatch.js)
    const { rows: [lv] } = await pool.query('SELECT level FROM players WHERE id = $1', [playerId]);
    const levelAvatars = [];
    for (let n = 5; n <= (lv?.level || 1); n += 5) levelAvatars.push(`level:${n}`);
    const { freeAvatars } = await import('../../shared/clans.js');
    const ms = await mastery.cosmetics(playerId);   // clan mastery pictures and titles
    // Pictures given to this player by hand (scripts/give_avatar.js)
    const { rows: gifts } = await pool.query('SELECT avatar FROM player_avatar_gifts WHERE player_id = $1 ORDER BY granted_at', [playerId]);
    const honours = await require('./seasons').honours(playerId);   // each season's highest rank: a title and a border
    const events = await require('./events').earned(playerId);   // winter's, Halloween's and the seasons' tracks: titles and card backs
    return {
        avatars: [...new Set([...freeAvatars(), ...levelAvatars, ...got.map(a => a.reward.avatar).filter(Boolean), ...ms.avatars,
            ...gifts.map(g => g.avatar)])],
        titles: [...honours.map(h => ({ id: h.id, text: h.title })), ...events.titles, ...got.filter(a => a.reward.title).map(a => ({ id: a.id, text: a.reward.title })), ...ms.titles],
        backs: [...new Set([...got.map(a => a.reward.back).filter(Boolean), ...events.backs])],
        borders: honours.map(h => ({ id: h.id, text: `${h.name} ${h.tier_name}`, tier: h.tier })),
    };
}

/** The title text for a player's chosen title (players.title holds the achievement id; a season's title, "season:N",
 *  names the rank the player reached in it, so it needs the player). */
async function titleText(achievementId, playerId = null) {
    if (!achievementId) return null;
    if (String(achievementId).startsWith('season:')) return (await require('./seasons').honourOf(playerId, achievementId))?.title || null;
    if (String(achievementId).startsWith('mastery:')) return mastery.titleText(achievementId);
    if (String(achievementId).startsWith('event:')) return require('./events').titleText(achievementId);
    const a = (await definitions()).find(d => d.id === achievementId);
    return a?.reward.title || null;
}

/** Whether a player may use a background (players.banner): none at all, an arena, any picture they may wear, or a card they own. */
async function mayUseBanner(playerId, key, avatars) {
    if (typeof key !== 'string' || key.length > 80) return false;
    if (key === 'none' || avatars.includes(key)) return true;
    if (key.startsWith('arena:')) return require('../utils/arenas').ARENAS.includes(key.slice(6));
    if (!key.startsWith('card:')) return false;
    const { rowCount } = await pool.query(
        'SELECT 1 FROM player_inventory pi JOIN cards c ON c.id = pi.card_id WHERE pi.player_id = $1 AND c.art_url = $2', [playerId, key.slice(5)]);
    return rowCount > 0;
}

/**
 * Change what the player wears. Each field is optional; null resets title/back/border/banner to the default.
 * → { ok: true } or { error }
 */
async function equip(playerId, { avatar, title, back, border, banner } = {}) {
    const mine = await cosmetics(playerId);
    const sets = [], params = [];
    if (avatar !== undefined) {
        const ok = typeof avatar === 'string' && mine.avatars.includes(avatar);
        if (!ok) return { error: "You haven't unlocked that avatar." };
        params.push(avatar); sets.push(`avatar_url = $${params.length}`);
    }
    if (title !== undefined) {
        if (title !== null && !mine.titles.some(t => t.id === title)) return { error: "You haven't unlocked that title." };
        params.push(title); sets.push(`title = $${params.length}`);
    }
    if (back !== undefined) {
        if (back !== null && !mine.backs.includes(back)) return { error: "You haven't unlocked that card back." };
        params.push(back); sets.push(`card_back = $${params.length}`);
    }
    if (border !== undefined) {
        if (border !== null && !mine.borders.some(b => b.id === border)) return { error: "You haven't earned that border." };
        params.push(border); sets.push(`border = $${params.length}`);
    }
    if (banner !== undefined) {
        if (banner !== null && !(await mayUseBanner(playerId, banner, mine.avatars))) return { error: "That background isn't yours to use: pick a card you own, or an arena." };
        params.push(banner); sets.push(`banner = $${params.length}`);
    }
    if (!sets.length) return { error: 'Nothing to change.' };
    params.push(playerId);
    await pool.query(`UPDATE players SET ${sets.join(', ')} WHERE id = $${params.length}`, params);
    return { ok: true };
}

module.exports = { definitions, check, checkAndAnnounce, recordMatch, overview, cosmetics, equip, titleText, setNotifier };
