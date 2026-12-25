'use strict';

/**
 * The Daily Puzzle (economy/puzzle.js), through the routes the game calls, against a real Postgres. Builds a scratch
 * database like economy/progression.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/puzzle.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_puzzle_test';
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
    const puzzle = require('./puzzle');
    const { counters } = require('./counters');
    const { puzzleOf, replay } = await import('../../shared/puzzles.js');

    const app = require('express')();
    app.use(require('express').json());
    app.use('/api/puzzle', require('../routes/puzzle'));
    const server = await new Promise(r => { const s = app.listen(0, '127.0.0.1', () => r(s)); });
    const call = async (playerId, method, url, body) => {
        const token = require('jsonwebtoken').sign({ playerId, id: playerId, sub: playerId, username: 'x' }, process.env.JWT_SECRET);
        const r = await fetch(`http://127.0.0.1:${server.address().port}/api/puzzle${url}`, { method,
            headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
        return { status: r.status, data: await r.json() };
    };
    const player = async (name) => (await q(`INSERT INTO players (username, email, password_hash) VALUES ($1, $2, 'x') RETURNING id`, [name, name + '@x'])).rows[0].id;
    const purse = async (id) => (await q('SELECT karat, free_packs FROM players WHERE id = $1', [id])).rows[0];
    const day = puzzle.today();
    const p = puzzleOf(day);
    const karat = puzzle.KARAT[p.level];

    // ── The day's puzzle, without its answer ──
    const ann = await player('ann');
    let s = (await call(ann, 'GET', '')).data;
    assert.equal(s.day, day);
    assert.equal(s.puzzle.id, p.id);
    assert.ok(!('answer' in s.puzzle) && !JSON.stringify(s).includes('"answer"'), 'the answer stays here');
    assert.deepEqual([s.solved, s.tries, s.streak, s.reward], [false, 0, 0, { karat }]);
    assert.ok(s.seconds_left > 0 && s.seconds_left <= 86400);

    // ── Tries are counted, and the hint comes after a few ──
    assert.equal((await call(ann, 'POST', '/hint', { day })).status, 409);
    for (let i = 1; i <= puzzle.HINT_AFTER; i++) assert.equal((await call(ann, 'POST', '/try', { day })).data.tries, i);
    const { hint } = (await call(ann, 'POST', '/hint', { day })).data;
    assert.deepEqual(hint, p.answer.find(a => a.kind !== 'next'));

    // ── Moves that don't win pay nothing; the ones that do pay once, asked for twice at the same time ──
    const before = await purse(ann);
    for (const moves of [undefined, [], p.answer.slice(0, -1), 'x', [{ kind: 'win' }]]) assert.equal((await call(ann, 'POST', '/solve', { day, moves })).status, 422);
    assert.equal((await call(ann, 'POST', '/solve', { day: '2020-01-01', moves: p.answer })).status, 422, 'an old day');
    assert.deepEqual(await purse(ann), before);
    const twice = await Promise.all([1, 2].map(() => call(ann, 'POST', '/solve', { day, moves: p.answer })));
    assert.deepEqual(twice.map(r => r.data.first).sort(), [false, true]);
    const won = twice.find(r => r.data.first).data;
    assert.deepEqual([won.reward, won.streak, won.moves, won.tries], [{ karat }, 1, p.moves, puzzle.HINT_AFTER]);
    assert.equal((await purse(ann)).karat - before.karat, karat);
    s = (await call(ann, 'GET', '')).data;
    assert.deepEqual([s.solved, s.streak, s.moves, s.played, s.solvers], [true, 1, p.moves, 1, 1]);
    assert.equal((await call(ann, 'POST', '/try', { day })).data.tries, puzzle.HINT_AFTER, 'solved: tries stand');

    // ── Six days in a row before today: the seventh pays a pack too; a day missed starts over ──
    const bob = await player('bob');
    for (let n = 1; n <= 6; n++) await q('INSERT INTO player_puzzles (player_id, day, puzzle, moves, solved_at) VALUES ($1, $2, 1, 4, now())', [bob, puzzle.before(day, n)]);
    assert.deepEqual((await call(bob, 'GET', '')).data.reward, { karat, free_packs: puzzle.STREAK_PACKS });
    const had = await purse(bob);
    const seventh = (await call(bob, 'POST', '/solve', { day, moves: p.answer })).data;
    assert.deepEqual([seventh.streak, seventh.reward.free_packs, seventh.solvers], [7, puzzle.STREAK_PACKS, 2]);
    assert.equal((await purse(bob)).free_packs - had.free_packs, puzzle.STREAK_PACKS);
    const cy = await player('cy');
    for (const n of [2, 3, 4]) await q('INSERT INTO player_puzzles (player_id, day, puzzle, moves, solved_at) VALUES ($1, $2, 1, 4, now())', [cy, puzzle.before(day, n)]);
    assert.equal((await call(cy, 'GET', '')).data.streak, 0, 'yesterday was missed');

    // ── What the achievements go by ──
    const c1 = await counters(pool, bob);
    assert.deepEqual([Number(c1.puzzles), Number(c1.puzzle_streak)], [1, 7]);
    assert.ok(replay(p, p.answer).won);

    server.close();
    await pool.end();
    console.log("the Daily Puzzle: a day's board, tries, the hint, what it pays and the days in a row, all good");
})().catch(err => { console.error(err); process.exit(1); });
