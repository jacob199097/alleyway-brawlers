'use strict';

/**
 * CREWS: up to MAX_MEMBERS players who run together. Every match that wins influence on the turf map
 * (economy/territory.js) wins the same for the player's crew, in the district it was fought in. That gives a crew
 *   - a goal everyone adds to, each week (GOALS): when the week is over, every member who put in at least MIN_OWN
 *     is paid what the crew reached, and TOP_KARAT more in the week's top crew (claimed, once a week, CLAIM_WEEKS back)
 *   - its standing among the crews, and the districts it runs: the most influence there of any crew (RUNS at least)
 * Influence stays with the crew it was won for, whoever leaves after. A crew has one boss (who made it), captains
 * (who can invite, let people in and kick members) and members; it ends when the last one leaves.
 */

const { pool } = require('../db/pool');

const MAX_MEMBERS = 20;
const MAX_WAITING = 30;            // requests to join, or invites out, a crew can have waiting
const GOALS = [{ at: 40, karat: 50 }, { at: 100, karat: 100 }, { at: 200, karat: 200 }];   // (karat: in all, not on top)
const MIN_OWN = 5;                 // influence a member must have put in that week to be paid
const TOP_KARAT = 50;
const RUNS = 10;
const CLAIM_WEEKS = 4;
const SHAPES = 6;                  // badge shapes (godot/scripts/ui/crew_badge.gd)
const RANK = { boss: 2, captain: 1, member: 0 };

const territory = () => require('./territory');   // (it uses this file too)
const fail = (message, status = 400) => Object.assign(new Error(message), { status });

async function inTransaction(work) {
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        const out = await work(client);
        await client.query('COMMIT');
        return out;
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        if (err.code === '23505') throw fail(/tag/.test(err.constraint || '') ? 'That tag is taken.' : /name/.test(err.constraint || '') ? 'That name is taken.' : 'Already done.');
        throw err;
    } finally {
        client.release();
    }
}

const isId = (s) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(String(s));

function checkLook({ color, shape }) {
    if (!/^#[0-9a-f]{6}$/i.test(String(color))) throw fail('Pick a colour.');
    if (!Number.isInteger(shape) || shape < 0 || shape >= SHAPES) throw fail('Pick a badge.');
}

/** A player's place in a crew, or null: {crew_id, role}. */
async function memberOf(playerId, db = pool) {
    const { rows } = await db.query('SELECT crew_id, role FROM crew_members WHERE player_id = $1', [playerId]);
    return rows[0] || null;
}

/** The same, for something only a captain or the boss may do. */
async function officer(playerId, db, least = 'captain') {
    const me = await memberOf(playerId, db);
    if (!me) throw fail("You're not in a crew.");
    if (RANK[me.role] < RANK[least]) throw fail(least === 'boss' ? 'Only the boss can do that.' : 'Only the boss and captains can do that.', 403);
    return me;
}

/** What goes with a player's name: {name, tag, color, shape}, or null. */
async function badge(playerId) {
    const { rows } = await pool.query(
        'SELECT c.name, c.tag, c.color, c.shape FROM crew_members m JOIN crews c ON c.id = m.crew_id WHERE m.player_id = $1', [playerId]);
    return rows[0] || null;
}

/** Whether two players are in the same crew. */
async function together(a, b) {
    const { rowCount } = await pool.query(
        'SELECT 1 FROM crew_members x JOIN crew_members y ON y.crew_id = x.crew_id WHERE x.player_id = $1 AND y.player_id = $2', [a, b]);
    return rowCount > 0;
}

// ── The week ─────────────────────────────────────────────────────────────────

/** Influence just won on the turf map, for the player's crew too → {name, tag, color, shape, points, total, goals} or null. */
async function record({ playerId, district, points, week }) {
    const me = await memberOf(playerId);
    if (!me || !(points > 0)) return null;
    await pool.query(
        `INSERT INTO crew_influence (week, crew_id, district, player_id, points) VALUES ($1, $2, $3, $4, $5)
         ON CONFLICT (week, crew_id, district, player_id) DO UPDATE SET points = crew_influence.points + EXCLUDED.points`,
        [week, me.crew_id, district, playerId, points]);
    const { rows: [t] } = await pool.query('SELECT SUM(points)::int AS total FROM crew_influence WHERE week = $1 AND crew_id = $2', [week, me.crew_id]);
    return { ...await badge(playerId), points, total: t.total, goals: GOALS };
}

/**
 * Every crew that won influence in a week, best first: [{id, name, tag, color, shape, points, rank, runs: [district]}],
 * and who runs each district: {district: crew}. Crews level on points share a rank; a district two crews are level in is nobody's.
 */
async function standings(week) {
    const { rows } = await pool.query(
        `SELECT i.crew_id AS id, i.district, SUM(i.points)::int AS points, c.name, c.tag, c.color, c.shape
         FROM crew_influence i JOIN crews c ON c.id = i.crew_id WHERE i.week = $1
         GROUP BY i.crew_id, i.district, c.id`, [week]);
    const by = new Map();
    const best = {};
    for (const r of rows) {
        if (!by.has(r.id)) by.set(r.id, { id: r.id, name: r.name, tag: r.tag, color: r.color, shape: r.shape, points: 0, runs: [] });
        by.get(r.id).points += r.points;
        const b = best[r.district];
        if (!b || r.points > b.points) best[r.district] = { id: r.id, points: r.points, tied: false };
        else if (r.points === b.points) b.tied = true;
    }
    const list = [...by.values()].sort((a, b) => b.points - a.points || a.name.localeCompare(b.name));
    list.forEach((c, i) => { c.rank = i > 0 && list[i - 1].points === c.points ? list[i - 1].rank : i + 1; });
    const districts = {};
    for (const [d, b] of Object.entries(best)) {
        if (b.tied || b.points < RUNS) continue;
        const { id, name, tag, color, shape, runs } = by.get(b.id);
        runs.push(d);
        districts[d] = { id, name, tag, color, shape, points: b.points };
    }
    return { list, districts };
}

const reached = (points) => GOALS.reduce((k, g) => points >= g.at ? g.karat : k, 0);

/** Finished weeks a player hasn't claimed: [{week, karat, crew, points, top}] (in two crews in a week: the one that pays more). */
async function unclaimed(playerId, now = new Date(), db = pool) {
    const current = territory().weekOf(now);
    const weeks = Array.from({ length: CLAIM_WEEKS }, (_, i) => new Date(Date.parse(current + 'T00:00:00Z') - (i + 1) * 7 * 86400000).toISOString().slice(0, 10));
    const { rows } = await db.query(
        `SELECT week::text AS week, crew_id FROM crew_influence WHERE player_id = $1 AND week = ANY($2::date[])
            AND week NOT IN (SELECT week FROM crew_claims WHERE player_id = $1)
         GROUP BY week, crew_id HAVING SUM(points) >= $3`, [playerId, weeks, MIN_OWN]);
    const out = [];
    for (const w of weeks.filter(x => rows.some(r => r.week === x))) {
        const { list } = await standings(w);
        const pays = rows.filter(r => r.week === w).map(r => list.find(c => c.id === r.crew_id)).filter(Boolean).map(c => {
            const karat = reached(c.points);
            const top = karat > 0 && c.rank === 1;
            return { week: w, karat: karat + (top ? TOP_KARAT : 0), crew: c.name, points: c.points, top };
        }).sort((a, b) => b.karat - a.karat);
        if (pays[0]?.karat > 0) out.push(pays[0]);
    }
    return out;
}

/** Pays every finished week waiting, once each → {karat, newKarat}. */
async function claim(playerId, now = new Date()) {
    const pending = await unclaimed(playerId, now);
    return inTransaction(async (client) => {
        let karat = 0;
        for (const w of pending) {
            const { rowCount } = await client.query(
                'INSERT INTO crew_claims (player_id, week, karat) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING', [playerId, w.week, w.karat]);
            if (rowCount) karat += w.karat;
        }
        const { rows: [p] } = await client.query('UPDATE players SET karat = karat + $1 WHERE id = $2 RETURNING karat', [karat, playerId]);
        return { karat, newKarat: p ? p.karat : null };
    });
}

// ── Seeing them ──────────────────────────────────────────────────────────────

/** A crew as anyone sees it, with this week's scores: null if there's none. */
async function view(crewId, now = new Date()) {
    if (!isId(crewId)) return null;
    const { rows: [c] } = await pool.query('SELECT id, name, tag, color, shape, open, created_at FROM crews WHERE id = $1', [crewId]);
    if (!c) return null;
    const week = territory().weekOf(now);
    const { rows: members } = await pool.query(
        `SELECT m.player_id AS id, p.username, p.avatar_url AS avatar, p.level, p.is_online AS online, m.role, m.joined_at,
                COALESCE((SELECT SUM(points) FROM crew_influence i WHERE i.week = $2 AND i.crew_id = m.crew_id AND i.player_id = m.player_id), 0)::int AS points
         FROM crew_members m JOIN players p ON p.id = m.player_id WHERE m.crew_id = $1`, [crewId, week]);
    members.sort((a, b) => b.points - a.points || RANK[b.role] - RANK[a.role] || a.joined_at - b.joined_at);
    const { list } = await standings(week);
    const at = list.find(x => x.id === c.id);
    const names = Object.fromEntries(territory().DISTRICTS.map(d => [d.id, d.name]));
    return { ...c, members, points: at?.points || 0, rank: at?.rank || null, crews: list.length, runs: (at?.runs || []).map(d => names[d] || d) };
}

/** The crew screen (GET /api/crews): yours if you're in one, invites waiting for you, and Karat to claim. */
async function overview(playerId, now = new Date()) {
    const me = await memberOf(playerId);
    const crew = me ? await view(me.crew_id, now) : null;
    if (crew) {
        crew.role = me.role;
        if (RANK[me.role] > 0) {
            const { rows } = await pool.query(
                `SELECT r.player_id AS id, p.username, p.avatar_url AS avatar, p.level, r.kind FROM crew_requests r JOIN players p ON p.id = r.player_id
                 WHERE r.crew_id = $1 ORDER BY r.created_at`, [me.crew_id]);
            crew.requests = rows.filter(r => r.kind === 'request');
            crew.invites = rows.filter(r => r.kind === 'invite');
        }
    }
    const { rows: waiting } = await pool.query(
        `SELECT c.id, c.name, c.tag, c.color, c.shape, r.kind, (SELECT COUNT(*) FROM crew_members m WHERE m.crew_id = c.id)::int AS members
         FROM crew_requests r JOIN crews c ON c.id = r.crew_id WHERE r.player_id = $1 ORDER BY r.created_at DESC`, [playerId]);
    const pending = await unclaimed(playerId, now);
    const week = territory().weekOf(now);
    return {
        crew, invites: waiting.filter(w => w.kind === 'invite'), asked: waiting.filter(w => w.kind === 'request'),
        reward: pending.length ? { karat: pending.reduce((s, w) => s + w.karat, 0), weeks: pending } : null,
        endsAt: new Date(Date.parse(week + 'T00:00:00Z') + 7 * 86400000).toISOString(),
        goals: GOALS, minOwn: MIN_OWN, topKarat: TOP_KARAT, max: MAX_MEMBERS, shapes: SHAPES,
    };
}

/** Crews to look at: this week's best first, or those with the words in their name or tag. At most 30. */
async function search(words, now = new Date()) {
    const q = String(words || '').trim().slice(0, 30).replace(/[\\%_]/g, '\\$&');
    const { rows } = await pool.query(
        `SELECT c.id, c.name, c.tag, c.color, c.shape, c.open, COUNT(m.*)::int AS members,
                COALESCE((SELECT SUM(points) FROM crew_influence i WHERE i.crew_id = c.id AND i.week = $1), 0)::int AS points
         FROM crews c JOIN crew_members m ON m.crew_id = c.id
         WHERE $2 = '' OR c.name ILIKE '%' || $2 || '%' OR c.tag ILIKE $2 || '%'
         GROUP BY c.id ORDER BY points DESC, members DESC, c.name LIMIT 30`, [territory().weekOf(now), q]);
    return rows.map(r => ({ ...r, full: r.members >= MAX_MEMBERS }));
}

// ── Joining and leaving ──────────────────────────────────────────────────────

async function create(playerId, { name, tag, color, shape, open = true } = {}) {
    name = String(name || '').trim().replace(/\s+/g, ' ');
    tag = String(tag || '').trim().toUpperCase();
    if (!/^[\p{L}\p{N}][\p{L}\p{N} '&.!-]{2,19}$/u.test(name)) throw fail('A crew name is 3 to 20 letters or digits.');
    if (!/^[A-Z0-9]{2,4}$/.test(tag)) throw fail('A tag is 2 to 4 letters or digits.');
    checkLook({ color, shape });
    await inTransaction(async (client) => {
        if (await memberOf(playerId, client)) throw fail('Leave your crew first.');
        const { rows: [c] } = await client.query(
            'INSERT INTO crews (name, tag, color, shape, open) VALUES ($1, $2, $3, $4, $5) RETURNING id', [name, tag, color.toLowerCase(), shape, !!open]);
        await enter(client, c.id, playerId, 'boss');
    });
    return overview(playerId);
}

/** Puts a player in a crew (locked, so it never gets past MAX_MEMBERS), and drops whatever else was waiting for them. */
async function enter(client, crewId, playerId, role = 'member') {
    const { rows: [c] } = await client.query('SELECT id FROM crews WHERE id = $1 FOR UPDATE', [crewId]);
    if (!c) throw fail('That crew is gone.', 404);
    if (await memberOf(playerId, client)) throw fail('Already in a crew.');
    const { rows: [n] } = await client.query('SELECT COUNT(*)::int AS n FROM crew_members WHERE crew_id = $1', [crewId]);
    if (n.n >= MAX_MEMBERS) throw fail('That crew is full.');
    await client.query('INSERT INTO crew_members (player_id, crew_id, role) VALUES ($1, $2, $3)', [playerId, crewId, role]);
    await client.query('DELETE FROM crew_requests WHERE player_id = $1', [playerId]);
}

async function wait(client, crewId, playerId, kind) {
    const { rows: [n] } = await client.query('SELECT COUNT(*)::int AS n FROM crew_requests WHERE crew_id = $1 AND kind = $2', [crewId, kind]);
    if (n.n >= MAX_WAITING) throw fail(kind === 'invite' ? 'Too many invites waiting: take some back first.' : 'That crew has too many requests waiting.');
    await client.query('INSERT INTO crew_requests (crew_id, player_id, kind) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING', [crewId, playerId, kind]);
}

/** Joins a crew that's open, or that invited you; else asks to → {joined}. */
async function join(playerId, crewId) {
    if (!isId(crewId)) throw fail('That crew is gone.', 404);
    return inTransaction(async (client) => {
        const { rows: [c] } = await client.query('SELECT open FROM crews WHERE id = $1 FOR UPDATE', [crewId]);
        if (!c) throw fail('That crew is gone.', 404);
        if (await memberOf(playerId, client)) throw fail('Leave your crew first.');
        const { rows: [asked] } = await client.query('SELECT kind FROM crew_requests WHERE crew_id = $1 AND player_id = $2', [crewId, playerId]);
        if (c.open || asked?.kind === 'invite') {
            await enter(client, crewId, playerId);
            return { joined: true };
        }
        await wait(client, crewId, playerId, 'request');
        return { joined: false };
    });
}

/** Asks a player into your crew by username (one who has asked already is let in) → {joined}. */
async function invite(playerId, username) {
    return inTransaction(async (client) => {
        const me = await officer(playerId, client);
        const { rows: [p] } = await client.query(
            `SELECT id FROM players p WHERE username = $1 AND NOT EXISTS (SELECT 1 FROM friendships f WHERE f.status = 'blocked'
                AND ((f.requester_id = p.id AND f.addressee_id = $2) OR (f.requester_id = $2 AND f.addressee_id = p.id)))`, [String(username || '').trim(), playerId]);
        if (!p) throw fail('Player not found.', 404);
        const theirs = await memberOf(p.id, client);
        if (theirs) throw fail(theirs.crew_id === me.crew_id ? "They're in your crew already." : "They're in another crew.");
        const { rows: [asked] } = await client.query('SELECT kind FROM crew_requests WHERE crew_id = $1 AND player_id = $2', [me.crew_id, p.id]);
        if (asked?.kind === 'request') {
            await enter(client, me.crew_id, p.id);
            return { joined: true };
        }
        await wait(client, me.crew_id, p.id, 'invite');
        return { joined: false };
    });
}

/** Lets in someone who asked, or turns them down (and takes back an invite). */
async function answer(playerId, who, yes) {
    if (!isId(who)) throw fail('Not found.', 404);
    return inTransaction(async (client) => {
        const me = await officer(playerId, client);
        const { rows: [r] } = await client.query('DELETE FROM crew_requests WHERE crew_id = $1 AND player_id = $2 RETURNING kind', [me.crew_id, who]);
        if (!r) throw fail("They aren't asking any more.", 404);
        if (yes) {
            if (r.kind !== 'request') throw fail("They haven't answered yet.");
            await enter(client, me.crew_id, who);
        }
        return { ok: true };
    });
}

/** Turns down an invite, or takes back your request to join. */
async function decline(playerId, crewId) {
    if (!isId(crewId)) throw fail('Not found.', 404);
    await pool.query('DELETE FROM crew_requests WHERE crew_id = $1 AND player_id = $2', [crewId, playerId]);
    return { ok: true };
}

/** After someone's gone: a crew with nobody ends, one with no boss gets one (a captain before a member, the longest in). */
async function settle(client, crewId) {
    const { rows } = await client.query('SELECT player_id, role FROM crew_members WHERE crew_id = $1 ORDER BY joined_at, player_id', [crewId]);
    if (!rows.length) await client.query('DELETE FROM crews WHERE id = $1', [crewId]);
    else if (!rows.some(r => r.role === 'boss')) {
        const next = rows.find(r => r.role === 'captain') || rows[0];
        await client.query("UPDATE crew_members SET role = 'boss' WHERE player_id = $1", [next.player_id]);
    }
}

async function remove(client, crewId, playerId) {
    await client.query('SELECT id FROM crews WHERE id = $1 FOR UPDATE', [crewId]);
    await client.query('DELETE FROM crew_members WHERE player_id = $1 AND crew_id = $2', [playerId, crewId]);
    await settle(client, crewId);
}

/** Leaves your crew. Finished weeks are paid first: a crew that ends takes its scores with it. */
async function leave(playerId, now = new Date()) {
    if (!await memberOf(playerId)) throw fail("You're not in a crew.");
    const paid = await claim(playerId, now);
    await inTransaction(async (client) => {
        const me = await memberOf(playerId, client);
        if (me) await remove(client, me.crew_id, playerId);
    });
    return paid;
}

/** An officer and a member of the same crew, ranked below them. */
async function under(client, playerId, who, least) {
    const me = await officer(playerId, client, least);
    const them = isId(who) ? await memberOf(who, client) : null;
    if (!them || them.crew_id !== me.crew_id) throw fail("They're not in your crew.", 404);
    if (RANK[them.role] >= RANK[me.role]) throw fail("You can't do that to them.", 403);
    return me;
}

async function kick(playerId, who) {
    return inTransaction(async (client) => {
        const me = await under(client, playerId, who, 'captain');
        await remove(client, me.crew_id, who);
        return { ok: true };
    });
}

/** The boss makes someone a captain, a member again, or the boss in their place. */
async function setRole(playerId, who, role) {
    if (!(role in RANK)) throw fail('No such role.');
    return inTransaction(async (client) => {
        await under(client, playerId, who, 'boss');
        await client.query('UPDATE crew_members SET role = $1 WHERE player_id = $2', [role, who]);
        if (role === 'boss') await client.query("UPDATE crew_members SET role = 'captain' WHERE player_id = $1", [playerId]);
        return { ok: true };
    });
}

/** The boss changes its badge, or whether anyone can join. */
async function edit(playerId, { color, shape, open } = {}) {
    checkLook({ color, shape });
    return inTransaction(async (client) => {
        const me = await officer(playerId, client, 'boss');
        await client.query('UPDATE crews SET color = $1, shape = $2, open = $3 WHERE id = $4', [color.toLowerCase(), shape, !!open, me.crew_id]);
        return { ok: true };
    });
}

/** Before an account is deleted (routes/account.js): their crew goes on without them. */
async function forgetPlayer(client, playerId) {
    const me = await memberOf(playerId, client);
    if (me) await remove(client, me.crew_id, playerId);
}

module.exports = { memberOf, overview, view, search, standings, badge, together, record, claim, unclaimed, create, join, invite, answer, decline, leave, kick, setRole, edit, forgetPlayer,
    GOALS, MIN_OWN, TOP_KARAT, RUNS, MAX_MEMBERS, SHAPES };
