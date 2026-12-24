'use strict';

/**
 * Crews (economy/crews.js) against a real Postgres: making one, joining an open or a closed one, invites, who may do
 * what, the size limit, a new boss when the old one goes; influence won on the turf map counting for the crew it was
 * won for, its standing and districts, the week's goal paid once to those who put enough in; and deleted accounts.
 * Builds a scratch database like economy/territory.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/crews.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_crews_test';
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
    await c.query(`ALTER TYPE pack_type ADD VALUE IF NOT EXISTS 'nebula'`);
    await c.end();

    const { pool } = require('../db/pool');
    const { migrate } = require('../db/migrate');
    await migrate(pool);
    await migrate(pool);   // running it again changes nothing
    const crews = require('./crews');
    const territory = require('./territory');
    const { deleteAccount } = require('../routes/account');
    const newPlayer = async (name) => (await pool.query(
        `INSERT INTO players (username, email, password_hash) VALUES ($1, $2, 'x') RETURNING id`, [name, `${name}@x`])).rows[0].id;
    const karat = async (id) => (await pool.query('SELECT karat FROM players WHERE id = $1', [id])).rows[0].karat;
    const [ann, bob, cat, dan, eve] = [await newPlayer('ann'), await newPlayer('bob'), await newPlayer('cat'), await newPlayer('dan'), await newPlayer('eve')];
    const look = { color: '#FF8800', shape: 1 };

    // ── Making one ──
    for (const [bad, why] of [[{ name: 'ab', tag: 'AB' }, /3 to 20/], [{ name: 'x'.repeat(21), tag: 'AB' }, /3 to 20/], [{ name: '<b>bold</b>', tag: 'AB' }, /3 to 20/],
        [{ name: 'Night Shift', tag: 'A' }, /2 to 4/], [{ name: 'Night Shift', tag: 'TOOLONG' }, /2 to 4/]]) {
        await assert.rejects(crews.create(ann, { ...bad, ...look }), why);
    }
    await assert.rejects(crews.create(ann, { name: 'Night Shift', tag: 'NS', color: 'red', shape: 1 }), /colour/);
    await assert.rejects(crews.create(ann, { name: 'Night Shift', tag: 'NS', color: '#ff8800', shape: 99 }), /badge/);
    let o = await crews.create(ann, { name: '  Night   Shift ', tag: 'ns', ...look });
    assert.deepEqual([o.crew.name, o.crew.tag, o.crew.color, o.crew.role, o.crew.open], ['Night Shift', 'NS', '#ff8800', 'boss', true]);
    await assert.rejects(crews.create(ann, { name: 'Another', tag: 'AN', ...look }), /Leave your crew first/);
    await assert.rejects(crews.create(bob, { name: 'NIGHT SHIFT', tag: 'ZZ', ...look }), /name is taken/);
    await assert.rejects(crews.create(bob, { name: 'Other', tag: 'NS', ...look }), /tag is taken/);
    const night = o.crew.id;
    assert.equal((await crews.overview(bob)).crew, null);

    // ── Joining: open, then by asking, then by invite ──
    assert.deepEqual(await crews.join(bob, night), { joined: true });
    await assert.rejects(crews.join(bob, night), /Leave your crew first/);
    await assert.rejects(crews.join(cat, 'nonsense'), /gone/);
    await assert.rejects(crews.edit(bob, { ...look, open: false }), /Only the boss/);
    await crews.edit(ann, { color: '#00aaff', shape: 2, open: false });
    assert.deepEqual(await crews.join(cat, night), { joined: false }, 'closed: they ask');
    assert.equal((await crews.overview(cat)).asked[0].name, 'Night Shift');
    assert.equal((await crews.overview(bob)).crew.requests, undefined, "a plain member doesn't see who asked");
    assert.deepEqual((await crews.overview(ann)).crew.requests.map(r => r.username), ['cat']);
    await assert.rejects(crews.answer(bob, cat, true), /boss and captains/);
    await crews.answer(ann, cat, true);
    assert.equal((await crews.overview(cat)).crew.role, 'member');
    await assert.rejects(crews.invite(bob, 'dan'), /boss and captains/);
    await crews.setRole(ann, bob, 'captain');
    assert.deepEqual(await crews.invite(bob, 'dan'), { joined: false });
    await assert.rejects(crews.invite(bob, 'nobody'), /not found/);
    await assert.rejects(crews.invite(bob, 'cat'), /already/);
    await assert.rejects(crews.answer(ann, dan, true), /haven't answered/, "nobody is let in who didn't ask");
    assert.equal((await crews.overview(dan)).invites.length, 1, 'and the invite still stands');
    await crews.decline(dan, night);
    assert.equal((await crews.overview(dan)).invites.length, 0);
    await crews.invite(bob, 'dan');
    assert.deepEqual(await crews.join(dan, night), { joined: true }, 'invited: straight in, though it is closed');
    await pool.query("INSERT INTO friendships (requester_id, addressee_id, status) VALUES ($1, $2, 'blocked')", [eve, bob]);
    await assert.rejects(crews.invite(bob, 'eve'), /not found/, 'someone who blocked them');

    // ── Who may do what ──
    await assert.rejects(crews.kick(cat, dan), /boss and captains/);
    await assert.rejects(crews.kick(bob, ann), /can't do that/);
    await assert.rejects(crews.setRole(bob, cat, 'captain'), /Only the boss/);
    await assert.rejects(crews.setRole(ann, cat, 'king'), /No such role/);
    await assert.rejects(crews.kick(ann, eve), /not in your crew/);
    await crews.kick(bob, dan);
    assert.equal((await crews.overview(dan)).crew, null);

    // ── Influence: the turf map's, for the crew as well ──
    const [d1, d2] = territory.DISTRICTS.map(d => d.id);
    const last = new Date('2026-10-28T10:00:00Z'), now = new Date('2026-11-03T10:00:00Z');
    const fight = (playerId, district, n, at = last) => Promise.all(Array.from({ length: n }, () => 0)).then(async (l) => {
        let r; for (const _ of l) r = await territory.record({ playerId, district, clan: 'nebula', mode: 'ranked', outcome: 'win', at }); return r;
    });
    let won = await fight(ann, d1, 10);   // 30
    assert.deepEqual([won.points, won.crew.tag, won.crew.points, won.crew.total], [3, 'NS', 3, 30]);
    won = await fight(bob, d1, 4);        // 42: the first goal
    assert.equal(won.crew.total, 42);
    await fight(cat, d2, 1);              // cat: 3, under what a member must put in
    assert.equal((await fight(dan, d1, 1)).crew, undefined, 'no crew, nothing for one');
    await crews.create(dan, { name: 'Day Shift', tag: 'DS', color: '#112233', shape: 0 });
    await fight(dan, d2, 4);              // 12 in d2: they run it
    const s = await crews.standings(territory.weekOf(last));
    assert.deepEqual(s.list.map(x => [x.tag, x.points, x.rank, x.runs]), [['NS', 45, 1, [d1]], ['DS', 12, 2, [d2]]]);
    assert.equal(s.districts[d1].tag, 'NS');
    assert.deepEqual((await crews.search('')).map(x => x.tag).sort(), ['DS', 'NS']);
    assert.deepEqual((await crews.search('night')).map(x => x.tag), ['NS']);
    assert.deepEqual(await crews.search('%'), [], 'a % is a letter like any other');

    // ── The week's pay ──
    assert.equal((await crews.overview(ann, last)).reward, null, 'a week still running pays nothing yet');
    const before = await karat(ann);
    assert.equal((await crews.overview(ann, now)).reward.karat, 50 + crews.TOP_KARAT);
    assert.equal((await crews.overview(cat, now)).reward, null, 'too little put in');
    assert.equal((await crews.overview(dan, now)).reward, null, "their crew didn't reach its goal");
    const both = await Promise.all([crews.claim(ann, now), crews.claim(ann, now)]);
    assert.deepEqual(both.map(b => b.karat).sort((a, b) => a - b), [0, 100], 'asked for twice at once: paid once');
    assert.equal(await karat(ann), before + 100);
    // Leaving pays what's waiting, and the influence stays with the crew
    assert.equal((await crews.leave(bob, now)).karat, 100);
    assert.equal((await crews.standings(territory.weekOf(last))).list[0].points, 45);

    // ── A crew never without a boss, never too big, gone when it's empty ──
    await crews.setRole(ann, cat, 'boss');
    assert.deepEqual([(await crews.overview(ann)).crew.role, (await crews.overview(cat)).crew.role], ['captain', 'boss']);
    await deleteAccount(cat);
    assert.equal((await crews.overview(ann)).crew.role, 'boss', "the boss's account is deleted: the captain takes over");
    await crews.edit(ann, { ...look, open: true });
    const many = [];
    for (let i = 0; i < crews.MAX_MEMBERS; i++) many.push(await newPlayer('p' + i));
    const joined = await Promise.allSettled(many.map(p => crews.join(p, night)));
    assert.equal(joined.filter(j => j.status === 'fulfilled').length, crews.MAX_MEMBERS - 1, 'all at once: exactly full');
    assert.match(joined.find(j => j.status === 'rejected').reason.message, /full/);
    const day = (await crews.overview(dan)).crew.id;
    await crews.leave(dan, now);
    assert.equal(await crews.view(day), null);

    // The match profile and a crewmate's profile
    const { loadProfileFromDb } = require('../socket/onlineMatch');
    assert.deepEqual((await loadProfileFromDb(pool, ann)).crew, { name: 'Night Shift', tag: 'NS', color: '#ff8800', shape: 1 });
    assert.equal((await loadProfileFromDb(pool, eve)).crew, null);
    assert.equal(await crews.together(ann, many[0]) || await crews.together(ann, many[1]), true);
    assert.equal(await crews.together(ann, eve), false);

    // The turf map knows them
    await fight(ann, d1, 4, now);
    const map = await territory.overview(ann, now);
    assert.deepEqual([map.crews.mine.tag, map.crews.mine.points, map.crews.top[0].tag], ['NS', 12, 'NS']);
    assert.equal(map.districts.find(d => d.id === d1).crew.tag, 'NS');

    await pool.end();
    console.log('crews: ok');
})().catch((err) => {
    console.error(err);
    process.exit(1);
});
