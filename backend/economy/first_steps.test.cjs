'use strict';

/**
 * A new player's first steps (economy/first_steps.js), Crowd Hype's pay (economy/hype.js) and the daily quests
 * that take turns (routes/quests.js), through the routes the game calls, against a real Postgres. Builds a scratch
 * database like economy/progression.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/first_steps.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_first_steps_test';
process.env.JWT_SECRET = process.env.JWT_SECRET || 'test-secret';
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
    await require('../db/migrate').migrate(pool);
    const q = (sql, params) => pool.query(sql, params);
    const steps = require('./first_steps');
    const hype = require('./hype');
    const { bump, counters } = require('./counters');

    // The two routes the game calls, signed in as whoever `as` names
    const app = require('express')();
    app.use(require('express').json());
    app.use('/api/quests', require('../routes/quests').router);
    app.use('/api/onboarding', require('../routes/onboarding').router || require('../routes/onboarding'));
    const server = await new Promise(r => { const s = app.listen(0, '127.0.0.1', () => r(s)); });
    const call = async (playerId, method, url) => {
        const token = require('jsonwebtoken').sign({ playerId, id: playerId, sub: playerId, username: 'x' }, process.env.JWT_SECRET);
        const r = await fetch(`http://127.0.0.1:${server.address().port}${url}`, { method, headers: { Authorization: `Bearer ${token}` } });
        return { status: r.status, data: await r.json() };
    };
    const player = async (name, wins = 0, level = 1) => (await q(
        `INSERT INTO players (username, email, password_hash, wins, level) VALUES ($1, $2, 'x', $3, $4) RETURNING id`, [name, name + '@x', wins, level])).rows[0].id;
    const purse = async (id) => (await q('SELECT karat, dust, free_packs FROM players WHERE id = $1', [id])).rows[0];
    const first = async (id) => (await call(id, 'GET', '/api/quests')).data.first;

    // ── A new player: every step to do, none of them claimable yet ──
    const ann = await player('ann');
    const before = await purse(ann);
    let list = await first(ann);
    assert.deepEqual(list.map(s => s.id), steps.STEPS.map(s => s.id));
    assert.ok(list.every(s => !s.claimed && s.progress < s.target && s.go));
    assert.equal((await call(ann, 'POST', '/api/quests/claim/first_match')).status, 400, 'not before a win');
    assert.equal((await call(ann, 'POST', '/api/quests/claim/first_nothing')).status, 404);

    // ── The tutorial pays its pack there and then, once ──
    const done = await call(ann, 'POST', '/api/onboarding/tutorial');
    assert.equal(done.data.reward.packs, 1);
    assert.equal(done.data.free_packs, before.free_packs + 1);
    assert.equal((await call(ann, 'POST', '/api/onboarding/tutorial')).data.reward, undefined, 'played again: nothing more');
    assert.equal((await purse(ann)).free_packs, before.free_packs + 1);
    list = await first(ann);
    assert.ok(list[0].claimed && !list[1].claimed);

    // ── Each of the others once it's done: a pack opened, a win, a Story mission, level 3 ──
    await bump(pool, ann, 'packs');
    await q('UPDATE players SET wins = 1 WHERE id = $1', [ann]);
    await bump(pool, ann, 'story_chapters');
    await q('UPDATE players SET level = 3 WHERE id = $1', [ann]);
    // (asked for twice at once: paid once)
    const twice = await Promise.all([1, 2].map(() => call(ann, 'POST', '/api/quests/claim/first_pack')));
    assert.deepEqual(twice.map(r => r.status).sort(), [200, 400]);
    for (const id of ['first_match', 'first_story', 'first_level']) {
        const r = await call(ann, 'POST', `/api/quests/claim/${id}`);
        assert.equal(r.status, 200, id);
        assert.ok(r.data.success);
    }
    const after = await purse(ann);
    assert.equal(after.karat - before.karat, 300);
    assert.equal(after.dust - before.dust, 100);
    assert.equal(after.free_packs - before.free_packs, 2);
    assert.deepEqual(await first(ann), [], 'all claimed: the menu goes on to the usual goals');

    // ── Someone from before the steps isn't sent back to school ──
    const vet = await player('vet', 25, 9);
    assert.deepEqual(await first(vet), []);
    assert.equal((await call(vet, 'POST', '/api/onboarding/tutorial')).data.reward, undefined);

    // ── Crowd Hype: the best rank reached pays, a CPU match its share, and counts ──
    const at = (letter) => ({ points: 0, best: hype.RANKS.findIndex(r => r.letter === letter), seen: {}, kos: 0 });
    const bob = await player('bob');
    const start = (await purse(bob)).karat;
    assert.equal(await hype.settle(bob, hype.tracker()), null, 'nobody noticed: nothing');
    assert.deepEqual(await hype.settle(bob, at('C')), { letter: 'C', karat: 0 });
    assert.deepEqual(await hype.settle(bob, at('A')), { letter: 'A', karat: 10 });
    assert.deepEqual(await hype.settle(bob, at('S'), 0.4), { letter: 'S', karat: 8 }, 'an Easy CPU match');
    assert.deepEqual(await hype.settle(bob, at('S'), 0), { letter: 'S', karat: 0 }, 'Story Mode: counted, not paid');
    assert.equal((await purse(bob)).karat - start, 18);
    const c1 = await counters(pool, bob);
    assert.equal(Number(c1.hype_a), 3);
    assert.equal(Number(c1.hype_s), 2);

    // ── The third daily quest takes turns: only the day's own is listed, and only it can be claimed ──
    const daily = (await call(bob, 'GET', '/api/quests')).data.daily.map(d => d.id);
    assert.equal(daily.length, 4);
    const [on, off] = daily.includes('daily_hype') ? ['daily_hype', 'daily_play_10'] : ['daily_play_10', 'daily_hype'];
    assert.ok(!daily.includes(off));
    const { incrementDailyQuest } = require('../routes/quests');
    await incrementDailyQuest(bob, 'daily_play_10', 10);
    assert.equal((await call(bob, 'POST', `/api/quests/claim/${on}`)).status, 200);
    assert.equal((await call(bob, 'POST', `/api/quests/claim/${on}`)).status, 400, 'once a day');
    assert.equal((await call(bob, 'POST', `/api/quests/claim/${off}`)).status, 404, "not today's");

    server.close();
    await pool.end();
    console.log("first steps, the crowd's pay and the day's quests: all good");
})().catch(err => { console.error(err); process.exit(1); });
