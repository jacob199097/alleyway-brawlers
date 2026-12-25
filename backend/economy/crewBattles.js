'use strict';

/**
 * CREW BATTLES: every week (Monday to Monday, UTC) a crew is drawn against another of about its size, or, when there's
 * none to be had, against a street gang. Each member has ATTACKS attacks: a match against a rival member's own deck,
 * played by the CPU (as a ghost's is: ghosts.js), a different rival each time. A win takes one star, more for the Morale
 * the attacker has left (STAR_MORALE). Beating a rival crew's member online, Casual or Ranked, takes one more (each once a week,
 * STREET_MAX at most). When the week ends the crew with more stars has won, and every member who attacked is paid (PAYS).
 *
 * Fair for crews of different sizes: only a crew's best attacks count, as many as the smaller one can make.
 * The draw is made by the week's first request (one at a time: an advisory lock), which also ends last week's battles;
 * a crew started later, or away at the draw, gets a gang when it first looks.
 * An attack is written down as it starts, so quitting is a loss; one the server lost with its match is given back.
 */

const db = () => require('../db/pool').pool;   // (looked up when needed: the match tests load this without a database)
const { bump } = require('./counters');
const territory = () => require('./territory');

const ATTACKS = 3;
const STAR_MORALE = [2000, 4000];   // Morale left for the second and the third star (a match starts at 6000)
const STREET_MAX = 3;
const PAYS = { win: 200, draw: 120, loss: 75 };
const ACTIVE_DAYS = 14;             // a crew nobody of has been here for longer isn't drawn
const CLAIM_WEEKS = 4;
const LOST_HOURS = 3;               // an attack still going after this has lost its match
const GANG_LEAST = 3, GANG_MOST = 8;
const GANG_STARS = 2.4;             // a gang's stars by the end of the week, for each member of the crew it's up against
const LOG = 16;
const LOCK = 727201;

const fail = (message, status = 400) => Object.assign(new Error(message), { status });
const other = (side) => (side === 'a' ? 'b' : 'a');
const badgeOf = (c) => ({ name: c.name, tag: c.tag, color: c.color, shape: c.shape });
const startOf = (week) => Date.parse(week + 'T00:00:00Z');
const endOf = (week) => startOf(week) + 7 * 86400000;

function hash(s) {
    let h = 2166136261;
    for (const ch of String(s)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
    return h;
}

async function inTransaction(work) {
    const client = await db().connect();
    try {
        await client.query('BEGIN');
        const out = await work(client);
        await client.query('COMMIT');
        return out;
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        throw err;
    } finally {
        client.release();
    }
}

// ── The draw ─────────────────────────────────────────────────────────────────

/** Crews in pairs, like with like (size, then level), not last week's rival if there's another: [[a, b | null]] (null: a gang).
 *  crews: [{id, size, level, last}] */
function pairUp(crews, random = Math.random) {
    const left = [...crews].sort((x, y) => y.size - x.size || y.level - x.level || String(x.id).localeCompare(String(y.id)));
    const out = [];
    while (left.length) {
        const a = left.shift();
        const fits = left.filter(b => a.size <= Math.max(b.size * 2, b.size + 2));
        const fresh = fits.filter(b => b.id !== a.last && b.last !== a.id).slice(0, 3);
        const b = fresh.length ? fresh[Math.floor(random() * fresh.length)] : fits[0] || null;
        if (b) left.splice(left.indexOf(b), 1);
        out.push([a, b]);
    }
    return out;
}

const GANG_COLORS = ['#e23b3b', '#ff8a2a', '#4fd06a', '#28c9c0', '#9a5bff', '#c9ced8'];

/** The gang a crew meets when there's no crew for it: its badge, and how good it is. */
function gangFor(crew, week) {
    const h = hash(`${week}:battle:${crew.id}`);
    const name = territory().gangName(h);
    return { badge: { name, tag: name.split(' ').slice(1).map(w => w[0]).join(''), color: GANG_COLORS[h % GANG_COLORS.length], shape: 5 },
        size: Math.min(GANG_MOST, Math.max(GANG_LEAST, crew.size)), stars: Math.max(3, Math.round(crew.size * GANG_STARS)) };
}

async function pair(client, week, a, b) {
    const gang = b ? null : gangFor(a, week);
    await client.query(
        `INSERT INTO crew_battles (week, crew_a, crew_b, a, b, size_a, size_b, gang) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)`,
        [week, a.id, b?.id || null, badgeOf(a), b ? badgeOf(b) : gang.badge, a.size, b ? b.size : gang.size, gang ? gang.stars : null]);
}

const drawn = new Set();   // (weeks this server knows have been drawn)

/** This week's battles are drawn, and last week's over. → the week */
async function draw(now = new Date()) {
    const week = territory().weekOf(now);
    if (drawn.has(week)) return week;
    await inTransaction(async (client) => {
        await client.query('SELECT pg_advisory_xact_lock($1)', [LOCK]);
        const { rowCount } = await client.query('INSERT INTO crew_battle_weeks (week) VALUES ($1) ON CONFLICT DO NOTHING', [week]);
        if (!rowCount) return;
        await finishWeeks(client, week);
        const { rows } = await client.query(
            `SELECT c.id, c.name, c.tag, c.color, c.shape, COUNT(m.player_id)::int AS size, AVG(p.level)::float AS level,
                    (SELECT CASE WHEN b.crew_a = c.id THEN b.crew_b ELSE b.crew_a END FROM crew_battles b
                      WHERE b.crew_a = c.id OR b.crew_b = c.id ORDER BY b.week DESC LIMIT 1) AS last
             FROM crews c JOIN crew_members m ON m.crew_id = c.id JOIN players p ON p.id = m.player_id
             GROUP BY c.id HAVING MAX(GREATEST(p.last_login, COALESCE(p.last_played_at, p.last_login))) > $1::timestamptz - make_interval(days => $2)`,
            [now.toISOString(), ACTIVE_DAYS]);
        for (const [a, b] of pairUp(rows)) await pair(client, week, a, b);
    });
    drawn.add(week);
    return week;
}

const battleRow = async (on, week, crewId) => (await on.query(
    'SELECT *, week::text AS week FROM crew_battles WHERE week = $1 AND (crew_a = $2 OR crew_b = $2)', [week, crewId])).rows[0] || null;

/** A crew's battle this week (one it wasn't drawn for: a gang, from now on). */
async function battleOf(crewId, now = new Date()) {
    const week = await draw(now);
    const found = await battleRow(db(), week, crewId);
    if (found) return found;
    return inTransaction(async (client) => {
        await client.query('SELECT pg_advisory_xact_lock($1)', [LOCK]);
        const { rows: [c] } = await client.query(
            `SELECT c.id, c.name, c.tag, c.color, c.shape, (SELECT COUNT(*) FROM crew_members m WHERE m.crew_id = c.id)::int AS size FROM crews c WHERE c.id = $1`, [crewId]);
        if (!c || !c.size) return null;
        if (!await battleRow(client, week, crewId)) await pair(client, week, c, null);
        return battleRow(client, week, crewId);
    });
}

// ── The score ────────────────────────────────────────────────────────────────

/** How many of a side's attacks count. */
const counted = (b) => ATTACKS * (b.gang != null ? b.size_a : Math.min(b.size_a, b.size_b));

/** A gang's stars so far: they come in through the week, all of them half a day before it ends. */
function gangStars(b, now) {
    const from = Math.max(startOf(b.week), Number(new Date(b.created_at)));
    const to = Math.max(from + 1, endOf(b.week) - 12 * 3600000);
    return Math.floor(b.gang * Math.min(1, Math.max(0, (now - from) / (to - from))));
}

/** One side's stars, from its attacks: its best ones, as many as count, and the rivals met online. */
function starsFor(b, side, attacks, now) {
    if (side === 'b' && b.gang != null) return gangStars(b, now);
    const mine = attacks.filter(x => x.side === side && x.stars != null);
    const raids = mine.filter(x => x.kind === 'raid').map(x => x.stars).sort((x, y) => y - x).slice(0, counted(b));
    return raids.reduce((s, x) => s + x, 0) + mine.filter(x => x.kind === 'street').reduce((s, x) => s + x.stars, 0);
}

const attacksOf = async (on, battleId) => (await on.query(
    `SELECT x.*, p.username FROM crew_battle_attacks x JOIN players p ON p.id = x.player_id WHERE x.battle_id = $1 ORDER BY x.at`, [battleId])).rows;

/** Every battle of a week gone by gets its result. */
async function finishWeeks(client, week) {
    const { rows } = await client.query('SELECT *, week::text AS week FROM crew_battles WHERE week < $1 AND result IS NULL', [week]);
    for (const b of rows) {
        const attacks = await attacksOf(client, b.id);
        const at = endOf(b.week);
        const [a, z] = [starsFor(b, 'a', attacks, at), starsFor(b, 'b', attacks, at)];
        await client.query('UPDATE crew_battles SET result = $2, stars_a = $3, stars_b = $4 WHERE id = $1',
            [b.id, a > z ? 'a' : z > a ? 'b' : 'draw', a, z]);
    }
}

const sideOf = (b, crewId) => (b.crew_a === crewId ? 'a' : 'b');
const resultFor = (b, side) => (b.result === 'draw' ? 'draw' : b.result === side ? 'win' : 'loss');

// ── Who can be attacked ──────────────────────────────────────────────────────

/** A gang's people (or hired hands in a small crew): characters off the cards, each with their clan's starter deck. */
async function hands(b, n, from = 0) {
    const { CARD_CATALOG } = await import('../../shared/cards.js');
    const { pickableClans } = await import('../../shared/clans.js');
    const clans = pickableClans().map(c => c.id);
    const faces = Object.values(CARD_CATALOG).filter(c => c.cardType === 'gang_member' && !c.token && (c.rarity || 1) >= 2 && (c.level || 1) === 1 && clans.includes(c.clan))
        .sort((x, y) => x.id.localeCompare(y.id));
    const out = [], names = new Set();
    for (let i = 0, h = hash(b.id); out.length < from + n && i < 200; i++) {
        h = hash(`${h}:${i}`);
        const c = faces[h % faces.length];
        if (names.has(c.name)) continue;
        names.add(c.name);
        out.push({ id: `gang:${out.length}`, username: c.name, avatar: `card:${c.id}`, level: null, clan: c.clan, hired: true });
    }
    return out.slice(from);
}

/** The other side's people: its members as they are now, with the deck each would defend with, and hired hands to make up GANG_LEAST. */
async function defenders(b, side) {
    const theirs = b[`crew_${other(side)}`];
    if (!theirs) return hands(b, b.gang != null ? b.size_b : GANG_LEAST);
    const { rows } = await db().query(
        `SELECT p.id, p.username, p.avatar_url AS avatar, p.level, p.ghost_on AS on, m.role, l.art_url AS leader
         FROM crew_members m JOIN players p ON p.id = m.player_id
         LEFT JOIN LATERAL (SELECT leader_card_id FROM decks WHERE player_id = p.id ORDER BY is_active DESC, updated_at DESC LIMIT 1) d ON TRUE
         LEFT JOIN cards l ON l.id = d.leader_card_id
         WHERE m.crew_id = $1 ORDER BY p.level DESC, p.username`, [theirs]);
    const { CARD_CATALOG } = await import('../../shared/cards.js');
    const { pickableClans } = await import('../../shared/clans.js');
    const clans = pickableClans().map(c => c.id);
    const people = rows.map(r => {
        const own = r.on && r.leader && CARD_CATALOG[r.leader];   // (a ghost at rest: a starter deck stands in for theirs)
        return { id: r.id, username: r.username, avatar: r.avatar, level: r.level, leader: own ? r.leader : null,
            clan: own ? CARD_CATALOG[r.leader].clan : clans[hash(r.id) % clans.length], standin: !own };
    });
    return people.length < GANG_LEAST ? [...people, ...await hands(b, GANG_LEAST - people.length)] : people;
}

// ── Attacking ────────────────────────────────────────────────────────────────

/** How many of the week's attacks a player has made, whichever crew it was for (not one lost with its match). */
const used = async (on, playerId, week, now) => (await on.query(
    `SELECT COUNT(*)::int AS n FROM crew_battle_attacks x JOIN crew_battles b ON b.id = x.battle_id
     WHERE x.player_id = $1 AND b.week = $2 AND x.kind = 'raid' AND (x.stars IS NOT NULL OR x.at > $3::timestamptz - make_interval(hours => $4))`,
    [playerId, week, now.toISOString(), LOST_HOURS])).rows[0].n;

/** An attack begins: written down, so it's been made whatever comes of the match. → {id, owner (whose deck, or null), clan (the starter to play
 *  if theirs can't be), name, avatar, crew: {name, tag...}}. Called only when the player isn't in a match. */
async function begin(playerId, target, now = new Date()) {
    const crews = require('./crews');
    const me = await crews.memberOf(playerId);
    if (!me) throw fail("You're not in a crew.");
    const b = await battleOf(me.crew_id, now);
    if (!b) throw fail('Your crew has no battle this week.');
    const side = sideOf(b, me.crew_id);
    const foe = (await defenders(b, side)).find(d => d.id === target);
    if (!foe) throw fail("They're not in that crew any more. Pick another rival.");
    return inTransaction(async (client) => {
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);   // (one at a time)
        // (still "being fought", with no match on: the server lost it, so it's given back)
        await client.query('DELETE FROM crew_battle_attacks WHERE player_id = $1 AND stars IS NULL', [playerId]);
        if (await used(client, playerId, b.week, now) >= ATTACKS) throw fail(`You've made your ${ATTACKS} attacks this week.`);
        const { rows: [row] } = await client.query(
            `INSERT INTO crew_battle_attacks (battle_id, side, player_id, kind, target, target_name, at) VALUES ($1, $2, $3, 'raid', $4, $5, $6)
             ON CONFLICT DO NOTHING RETURNING id`, [b.id, side, playerId, foe.id, foe.username, now.toISOString()]);
        if (!row) throw fail("You've attacked them already this week. Pick another rival.");
        return { id: row.id, owner: foe.hired || foe.standin ? null : foe.id, clan: foe.clan, name: foe.username, avatar: foe.avatar, level: foe.level, crew: b[other(side)] };
    });
}

/** An attack whose match never started: as if it hadn't been made. */
const undo = (id) => db().query('DELETE FROM crew_battle_attacks WHERE id = $1 AND stars IS NULL', [id]);

const starsOf = (outcome, morale) => (outcome === 'win' ? 1 + STAR_MORALE.filter(m => Number(morale) >= m).length : 0);

/** How a battle stands, for the results screen. */
async function standing(battleId, side, playerId, now) {
    const { rows: [b] } = await db().query('SELECT *, week::text AS week FROM crew_battles WHERE id = $1', [battleId]);
    const attacks = await attacksOf(db(), battleId);
    return { us: { ...b[side], stars: starsFor(b, side, attacks, now) }, them: { ...b[other(side)], stars: starsFor(b, other(side), attacks, now) },
        left: Math.max(0, ATTACKS - await used(db(), playerId, b.week, now)) };
}

/** An attack's match is over → {kind, stars, target, us, them, left}, or null if it had been given back. */
async function finish(id, { outcome, morale }, now = new Date()) {
    const stars = starsOf(outcome, morale);
    const { rows: [x] } = await db().query(
        'UPDATE crew_battle_attacks SET stars = $2, morale = $3 WHERE id = $1 AND stars IS NULL RETURNING *', [id, stars, Math.max(0, Math.trunc(Number(morale) || 0))]);
    if (!x) return null;
    if (stars > 0) {
        await bump(db(), x.player_id, 'crew_raids', 1);
        await bump(db(), x.player_id, 'crew_stars', stars);
    }
    return { kind: 'raid', stars, target: x.target_name, ...await standing(x.battle_id, x.side, x.player_id, now) };
}

/** A match online between two players: a star for the winner's crew if the other's in the crew it's battling → as finish, or null. */
async function street(winnerId, loserId, now = new Date()) {
    const { rows } = await db().query(
        'SELECT m.player_id, m.crew_id, p.username FROM crew_members m JOIN players p ON p.id = m.player_id WHERE m.player_id = ANY($1::uuid[])', [[winnerId, loserId]]);
    const [w, l] = [rows.find(r => r.player_id === winnerId), rows.find(r => r.player_id === loserId)];
    if (!w || !l || w.crew_id === l.crew_id) return null;
    const b = await battleRow(db(), await draw(now), w.crew_id);
    if (!b || ![b.crew_a, b.crew_b].includes(l.crew_id)) return null;
    const side = sideOf(b, w.crew_id);
    const { rowCount } = await db().query(
        `INSERT INTO crew_battle_attacks (battle_id, side, player_id, kind, target, target_name, stars, at)
         SELECT $1, $2, $3, 'street', $4, $5, 1, $6 WHERE (SELECT COUNT(*) FROM crew_battle_attacks WHERE battle_id = $1 AND player_id = $3 AND kind = 'street') < $7
         ON CONFLICT DO NOTHING`, [b.id, side, winnerId, loserId, l.username, now.toISOString(), STREET_MAX]);
    if (!rowCount) return null;
    await bump(db(), winnerId, 'crew_stars', 1);
    return { kind: 'street', stars: 1, target: l.username, ...await standing(b.id, side, winnerId, now) };
}

// ── Pay ──────────────────────────────────────────────────────────────────────

/** Battles that are over, which a player attacked in and hasn't been paid for: [{week, karat, result, us, them}] (two in one week: the better). */
async function unclaimed(playerId, now = new Date()) {
    const week = await draw(now);
    const { rows } = await db().query(
        `SELECT DISTINCT b.*, b.week::text AS week, x.side FROM crew_battle_attacks x JOIN crew_battles b ON b.id = x.battle_id
         WHERE x.player_id = $1 AND x.kind = 'raid' AND x.stars IS NOT NULL AND b.result IS NOT NULL AND b.week < $2 AND b.week >= $2::date - $3::int
           AND NOT EXISTS (SELECT 1 FROM crew_battle_claims c WHERE c.player_id = $1 AND c.week = b.week)`, [playerId, week, CLAIM_WEEKS * 7]);
    const best = new Map();
    for (const b of rows) {
        const result = resultFor(b, b.side);
        const one = { week: b.week, karat: PAYS[result], result, us: { ...b[b.side], stars: b[`stars_${b.side}`] }, them: { ...b[other(b.side)], stars: b[`stars_${other(b.side)}`] } };
        if (!best.has(b.week) || best.get(b.week).karat < one.karat) best.set(b.week, one);
    }
    return [...best.values()].sort((x, y) => (x.week < y.week ? 1 : -1));
}

/** Pays them, once each → {karat, newKarat, won: how many were wins}. */
async function claim(playerId, now = new Date()) {
    const pending = await unclaimed(playerId, now);
    return inTransaction(async (client) => {
        let karat = 0, won = 0;
        for (const w of pending) {
            const { rowCount } = await client.query(
                'INSERT INTO crew_battle_claims (player_id, week, karat) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING', [playerId, w.week, w.karat]);
            if (!rowCount) continue;
            karat += w.karat;
            if (w.result === 'win') won += 1;
        }
        if (won) await bump(client, playerId, 'crew_battles_won', won);
        const { rows: [p] } = await client.query('UPDATE players SET karat = karat + $1 WHERE id = $2 RETURNING karat', [karat, playerId]);
        return { karat, won, newKarat: p ? p.karat : null };
    });
}

// ── Seeing it ────────────────────────────────────────────────────────────────

/** A crew's battles so far: {wins, losses, draws, last: {result, us, them} | null}. */
async function record(crewId) {
    const { rows } = await db().query(
        'SELECT *, week::text AS week FROM crew_battles WHERE (crew_a = $1 OR crew_b = $1) AND result IS NOT NULL ORDER BY crew_battles.week DESC', [crewId]);
    const out = { wins: 0, losses: 0, draws: 0, last: null };
    for (const b of rows) {
        const side = sideOf(b, crewId), r = resultFor(b, side);
        out[{ win: 'wins', loss: 'losses', draw: 'draws' }[r]] += 1;
        out.last ||= { result: r, us: { ...b[side], stars: b[`stars_${side}`] }, them: { ...b[other(side)], stars: b[`stars_${other(side)}`] } };
    }
    return out;
}

/** What a gang has done so far, as attacks in the log. */
function gangLog(b, ours, theirs, now) {
    const from = Math.max(startOf(b.week), Number(new Date(b.created_at))), to = endOf(b.week) - 12 * 3600000;
    return Array.from({ length: gangStars(b, now) }, (_, i) => ({ side: 'them', kind: 'raid', stars: 1,
        who: theirs[hash(`${b.id}:by:${i}`) % theirs.length].username, target: ours[hash(`${b.id}:on:${i}`) % ours.length].username,
        at: new Date(from + (to - from) * (i + 1) / b.gang) }));
}

/** The battle screen (GET /api/crews/battle): both sides, who can be attacked, what's happened, and pay that's waiting. */
async function overview(playerId, now = new Date()) {
    const crews = require('./crews');
    const pending = await unclaimed(playerId, now);
    const base = { attacks: ATTACKS, starMorale: STAR_MORALE, streetMax: STREET_MAX, pays: PAYS, battle: null,
        reward: pending.length ? { karat: pending.reduce((s, w) => s + w.karat, 0), weeks: pending } : null };
    const me = await crews.memberOf(playerId);
    const b = me ? await battleOf(me.crew_id, now) : null;
    if (!b) return base;
    const side = sideOf(b, me.crew_id);
    const attacks = await attacksOf(db(), b.id);
    const foes = await defenders(b, side);
    const { rows: members } = await db().query(
        `SELECT p.id, p.username, p.avatar_url AS avatar, p.level FROM crew_members m JOIN players p ON p.id = m.player_id WHERE m.crew_id = $1 ORDER BY p.username`, [me.crew_id]);
    const raids = attacks.filter(x => x.side === side && x.kind === 'raid' && x.stars != null);
    const ours = members.map(m => {
        const mine = raids.filter(x => x.player_id === m.id);
        return { ...m, made: mine.length, stars: attacks.filter(x => x.side === side && x.player_id === m.id && x.stars != null).reduce((s, x) => s + x.stars, 0) };
    }).sort((x, y) => y.stars - x.stars || y.made - x.made || x.username.localeCompare(y.username));
    const log = attacks.filter(x => x.stars != null).map(x => ({ side: x.side === side ? 'us' : 'them', kind: x.kind, stars: x.stars, who: x.username, target: x.target_name, at: x.at }));
    if (b.gang != null) log.push(...gangLog(b, members, foes, now));
    return { ...base,
        battle: {
            endsAt: new Date(endOf(b.week)).toISOString(), counted: counted(b), gang: b.gang != null, left: Math.max(0, ATTACKS - await used(db(), playerId, b.week, now)),
            us: { ...b[side], stars: starsFor(b, side, attacks, now), made: raids.length, members: ours },
            them: { ...b[other(side)], stars: starsFor(b, other(side), attacks, now), made: attacks.filter(x => x.side !== side && x.kind === 'raid' && x.stars != null).length,
                members: foes.map(f => ({ ...f, best: Math.max(0, ...raids.filter(x => x.target === f.id).map(x => x.stars)), tries: raids.filter(x => x.target === f.id).length,
                    mine: attacks.find(x => x.side === side && x.kind === 'raid' && x.player_id === playerId && x.target === f.id && x.stars != null)?.stars ?? null })) },
            log: log.sort((x, y) => new Date(y.at) - new Date(x.at)).slice(0, LOG),
            record: await record(me.crew_id),
        } };
}

/** The battle in a line, for the crew screen and the main menu: {us, them, left, endsAt, reward (Karat waiting)}, or null. */
async function brief(playerId, now = new Date()) {
    const pending = await unclaimed(playerId, now);
    const reward = pending.reduce((s, w) => s + w.karat, 0);
    const me = await require('./crews').memberOf(playerId);
    const b = me ? await battleOf(me.crew_id, now) : null;
    if (!b) return reward ? { reward, us: null, them: null, left: 0 } : null;
    const side = sideOf(b, me.crew_id), attacks = await attacksOf(db(), b.id);
    return { reward, left: Math.max(0, ATTACKS - await used(db(), playerId, b.week, now)), endsAt: new Date(endOf(b.week)).toISOString(),
        us: { ...b[side], stars: starsFor(b, side, attacks, now) }, them: { ...b[other(side)], stars: starsFor(b, other(side), attacks, now) } };
}

module.exports = { draw, brief, pairUp, battleOf, begin, undo, finish, street, overview, unclaimed, claim, record, starsOf, defenders,
    ATTACKS, STAR_MORALE, STREET_MAX, PAYS, _forgetDrawn: () => drawn.clear() };
