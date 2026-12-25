'use strict';

/**
 * Crew battles (economy/crewBattles.js) against a real Postgres: the week's draw (like with like, not last week's rival, a gang
 * for who's left over, once however many ask at once), attacks (three a week, a different rival each, quitting counts, one
 * whose match was lost given back), stars and which of them count, rivals met online, a battle's end, and its pay (once, by
 * the crew it was won for). Builds a scratch database like economy/crews.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/crewBattles.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_crew_battles_test';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { Client } = require('pg');

const DB = path.join(__dirname, '../db');
const conn = (database) => new Client({
    host: process.env.DB_HOST || 'localhost', port: Number(process.env.DB_PORT || 5432),
    user: process.env.DB_USER || 'turf_admin', password: process.env.DB_PASS || undefined, database,
});

(async () => {
    const admin = conn('postgres');
    await admin.connect();
    await admin.query(`DROP DATABASE IF EXISTS ${process.env.DB_NAME}`);
    await admin.query(`CREATE DATABASE ${process.env.DB_NAME}`);
    await admin.end();
    const c = conn(process.env.DB_NAME);
    await c.connect();
    await c.query(fs.readFileSync(path.join(DB, 'schema.sql'), 'utf8'));
    await c.end();

    const { pool } = require('../db/pool');
    const { migrate } = require('../db/migrate');
    await migrate(pool);
    await migrate(pool);   // running it again changes nothing
    const crews = require('./crews');
    const battles = require('./crewBattles');
    const territory = require('./territory');
    const q = (sql, params) => pool.query(sql, params);

    // ── Pairs ──
    const some = (list) => battles.pairUp(list.map(([id, size, last]) => ({ id, size, level: 5, last })), () => 0).map(([a, b]) => [a.id, b?.id || null]);
    assert.deepEqual(some([['a', 20], ['b', 2], ['c', 18], ['d', 3]]), [['a', 'c'], ['d', 'b']], 'like with like');
    assert.deepEqual(some([['a', 20], ['b', 3]]), [['a', null], ['b', null]], 'not twenty against three: gangs for both');
    assert.deepEqual(some([['a', 5, 'b'], ['b', 5, 'a'], ['c', 5]]), [['a', 'c'], ['b', null]], "not last week's rival, when there's another");
    assert.deepEqual(some([['a', 5, 'b'], ['b', 5, 'a']]), [['a', 'b']], '(but them again when there is not)');
    assert.deepEqual(some([]), []);
    assert.deepEqual([battles.starsOf('loss', 6000), battles.starsOf('draw', 0), battles.starsOf('win', 100), battles.starsOf('win', 2000), battles.starsOf('win', 3999), battles.starsOf('win', 4000)], [0, 0, 1, 2, 2, 3]);

    // ── Three crews ──
    const player = async (name) => (await q(`INSERT INTO players (username, email, password_hash) VALUES ($1, $2, 'x') RETURNING id`, [name, `${name}@x`])).rows[0].id;
    const karat = async (id) => Number((await q('SELECT karat FROM players WHERE id = $1', [id])).rows[0].karat);
    const P = {};
    for (const n of ['ann', 'abe', 'ada', 'bob', 'bea', 'cat', 'zoe', 'old']) P[n] = await player(n);
    const look = { color: '#ff8800', shape: 1 };
    const make = async (name, tag, boss, ...rest) => {
        const id = (await crews.create(P[boss], { name, tag, ...look })).crew.id;
        for (const r of rest) await crews.join(P[r], id);
        return id;
    };
    const A = await make('Night Shift', 'NS', 'ann', 'abe', 'ada'), B = await make('Dockside', 'DOCK', 'bob', 'bea');
    const asleep = await make('Sleepers', 'ZZZ', 'old');
    await q("UPDATE players SET last_login = NOW() - INTERVAL '40 days' WHERE id = $1", [P.old]);

    const now = new Date();
    const week = territory.weekOf(now);
    const DAY = 86400000, start = Date.parse(week + 'T00:00:00Z');
    const mid = new Date(start + 2 * DAY);
    // Everyone at once: one draw
    await Promise.all(['ann', 'bob', 'abe', 'bea'].map(n => battles.overview(P[n], mid)));
    let rows = (await q('SELECT crew_a, crew_b, gang FROM crew_battles')).rows;
    assert.equal(rows.length, 1, 'one battle, for the two crews that are about');
    assert.deepEqual([rows[0].crew_a, rows[0].crew_b, rows[0].gang], [A, B, null]);
    // One that was away gets a gang when it looks; so does one started later
    let o = await battles.overview(P.old, mid);
    assert.equal(o.battle.gang, true);
    assert.match(o.battle.them.name, /^The /);
    assert.ok(o.battle.them.members.length >= 3 && o.battle.them.members.every(m => m.id.startsWith('gang:') && m.clan && m.avatar.startsWith('card:')));
    assert.equal(new Set(o.battle.them.members.map(m => m.username)).size, o.battle.them.members.length, 'different people');
    assert.equal((await battles.overview(P.cat, mid)).battle, null, 'in no crew');
    const C = await make('Latecomers', 'LATE', 'cat');
    assert.equal((await battles.overview(P.cat, mid)).battle.gang, true);
    assert.equal((await q('SELECT COUNT(*)::int AS n FROM crew_battles')).rows[0].n, 3);

    // ── Attacking ──
    o = await battles.overview(P.ann, mid);
    assert.deepEqual([o.battle.us.tag, o.battle.them.tag, o.battle.left, o.battle.counted], ['NS', 'DOCK', 3, 6], 'as many count as the smaller crew can make');
    assert.deepEqual(o.battle.them.members.map(m => !!m.hired), [false, false, true], 'a hired hand makes up three to attack');
    assert.ok(o.battle.them.members.slice(0, 2).every(m => m.standin && m.clan), 'no deck of their own: a starter');
    await assert.rejects(battles.begin(P.ann, P.abe, mid), /aren't|not in that crew/, 'not their own');
    await assert.rejects(battles.begin(P.ann, 'nonsense', mid), /not in that crew/);
    await assert.rejects(battles.begin(P.zoe, P.bob, mid), /not in a crew/);
    let x = await battles.begin(P.ann, P.bob, mid);
    assert.deepEqual([x.name, x.owner, x.crew.tag], ['bob', null, 'DOCK']);
    assert.equal((await battles.overview(P.ann, mid)).battle.left, 2, 'made, whatever comes of it');
    let r = await battles.finish(x.id, { outcome: 'win', morale: 4500 }, mid);
    assert.deepEqual([r.stars, r.us.stars, r.them.stars, r.left, r.target], [3, 3, 0, 2, 'bob']);
    assert.equal(await battles.finish(x.id, { outcome: 'win', morale: 4500 }, mid), null, 'once');
    await assert.rejects(battles.begin(P.ann, P.bob, mid), /already/, 'a different rival each time');
    // Its match never started: not made. Its match lost by the server: given back at the next one
    x = await battles.begin(P.ann, P.bea, mid);
    await battles.undo(x.id);
    assert.equal((await battles.overview(P.ann, mid)).battle.left, 2);
    await battles.begin(P.ann, P.bea, mid);
    x = await battles.begin(P.ann, P.bea, mid);
    r = await battles.finish(x.id, { outcome: 'loss', morale: 0 }, mid);
    assert.deepEqual([r.stars, r.us.stars, r.left], [0, 3, 1]);
    x = await battles.begin(P.ann, 'gang:0', mid);
    await battles.finish(x.id, { outcome: 'win', morale: 2500 }, mid);
    await assert.rejects(battles.begin(P.ann, 'gang:0', mid), /your 3 attacks/);
    // Leaving for another crew doesn't bring new ones
    await crews.leave(P.ann, mid);
    await crews.join(P.ann, C);
    await assert.rejects(battles.begin(P.ann, 'gang:0', mid), /your 3 attacks/);
    await crews.leave(P.ann, mid);
    await crews.join(P.ann, A);
    // Two at once with one attack left: one goes
    for (const [who, on] of [['abe', P.bob], ['abe', P.bea]]) await battles.finish((await battles.begin(P[who], on, mid)).id, { outcome: 'win', morale: 1000 }, mid);
    const view = (await battles.overview(P.abe, mid)).battle;
    assert.deepEqual([view.us.stars, view.us.made, view.left], [7, 5, 1]);
    assert.deepEqual(view.us.members.map(m => [m.username, m.stars, m.made]), [['ann', 5, 3], ['abe', 2, 2], ['ada', 0, 0]]);
    assert.deepEqual([view.them.members.find(m => m.username === 'bob').best, view.them.members.find(m => m.username === 'bob').mine, view.them.members.find(m => m.username === 'bob').tries], [3, 1, 2]);
    assert.equal(view.log.length, 5);
    const short = await battles.brief(P.abe, mid);
    assert.deepEqual([short.us.tag, short.us.stars, short.them.tag, short.them.stars, short.left, short.reward], ['NS', 7, 'DOCK', 0, 1, 0], 'in short');
    assert.equal(await battles.brief(P.zoe, mid), null);
    // From the other side
    const theirs = (await battles.overview(P.bob, mid)).battle;
    assert.deepEqual([theirs.us.tag, theirs.us.stars, theirs.them.stars, theirs.log[0].side], ['DOCK', 0, 7, 'them']);
    // Only the best six count: ada's three wins of two stars take the place of the loss and a one
    for (const on of [P.bob, P.bea, 'gang:0']) await battles.finish((await battles.begin(P.ada, on, mid)).id, { outcome: 'win', morale: 2000 }, mid);
    assert.equal((await battles.overview(P.ada, mid)).battle.us.stars, 3 + 2 + 2 + 2 + 2 + 1, 'six of eight');

    // ── A rival met online ──
    assert.equal(await battles.street(P.ann, P.abe, mid), null, 'not their own');
    assert.equal(await battles.street(P.ann, P.cat, mid), null, "not a crew they aren't battling");
    assert.equal(await battles.street(P.ann, P.zoe, mid), null, 'in no crew');
    r = await battles.street(P.bob, P.ann, mid);
    assert.deepEqual([r.kind, r.stars, r.us.stars, r.target], ['street', 1, 1, 'ann']);
    assert.equal(await battles.street(P.bob, P.ann, mid), null, 'once a week each');

    // A gang's stars come in through the week
    const gang = async (at) => (await battles.overview(P.cat, at)).battle.them.stars;
    await q("UPDATE crew_battles SET created_at = $1", [new Date(start).toISOString()]);
    const [early, late] = [await gang(new Date(start + 0.2 * DAY)), await gang(new Date(start + 6.9 * DAY))];
    assert.ok(early < late && late >= 3, `${early} then ${late}`);
    assert.equal((await battles.overview(P.cat, new Date(start + 6.9 * DAY))).battle.log.length, late, "and are in the log");

    // ── The week is over ──
    const next = new Date(start + 7 * DAY + 3600000);
    await q('UPDATE players SET last_login = $1', [next.toISOString()]);
    assert.equal((await battles.overview(P.ann, mid)).reward, null, 'nothing to be paid yet');
    o = await battles.overview(P.ann, next);
    assert.deepEqual([o.reward.karat, o.reward.weeks[0].result, o.reward.weeks[0].us.stars, o.reward.weeks[0].them.stars], [200, 'win', 12, 1]);
    assert.deepEqual([o.battle.record.wins, o.battle.record.last.result, o.battle.left], [1, 'win', 3], 'and a new battle');
    assert.equal((await battles.overview(P.bob, next)).reward, null, "bob didn't attack");
    assert.equal((await battles.overview(P.bob, next)).battle.record.losses, 1);
    assert.notEqual((await q('SELECT crew_a, crew_b FROM crew_battles WHERE week = $1 AND (crew_a = $2 OR crew_b = $2)', [territory.weekOf(next), A])).rows[0].crew_b, null, 'against a crew');
    assert.equal((await battles.brief(P.ann, next)).reward, 200);
    const had = await karat(P.ann);
    const [one, two] = await Promise.all([battles.claim(P.ann, next), battles.claim(P.ann, next)]);
    assert.equal(one.karat + two.karat, 200, 'paid once');
    assert.equal(await karat(P.ann), had + 200);
    assert.equal(Number((await q("SELECT value FROM player_counters WHERE player_id = $1 AND key = 'crew_battles_won'", [P.ann])).rows[0].value), 1);
    // Whoever has left since is paid for what they did; a crew that ends leaves its battles behind
    await crews.leave(P.abe, next);
    assert.equal((await battles.overview(P.abe, next)).reward.karat, 200);
    await crews.leave(P.bob, next);
    await crews.leave(P.bea, next);
    assert.equal((await q('SELECT COUNT(*)::int AS n FROM crews WHERE id = $1', [B])).rows[0].n, 0);
    const after = (await battles.overview(P.ann, next)).battle;
    assert.ok(after.them.members.length >= 3, 'still people to attack');
    assert.equal((await battles.overview(P.abe, next)).reward.weeks[0].them.name, 'Dockside');
    // Deleting an account takes its attacks along
    await require('../routes/account').deleteAccount?.(P.ada).catch(() => q('DELETE FROM players WHERE id = $1', [P.ada]));
    assert.equal((await q('SELECT COUNT(*)::int AS n FROM crew_battle_attacks WHERE player_id = $1', [P.ada])).rows[0].n, 0);
    assert.ok(asleep);

    await pool.end();
    console.log('crew battles: ok');
})().catch((err) => { console.error(err); process.exit(1); });
