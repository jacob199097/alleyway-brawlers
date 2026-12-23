'use strict';

/**
 * Rivalries (economy/rivalry.js) against a real Postgres: two players' record from the matches table, the streak,
 * the names for it, and the winner's extra XP (Casual and Ranked, the pair's first match of the day only, capped).
 * Builds a scratch database like economy/progression.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/rivalry.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_rivalry_test';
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
    await require('../db/migrate').migrate(pool);
    const rivalry = require('./rivalry');
    const { resolveMatch } = require('./postMatch');
    const ids = [];
    for (const n of ['ann', 'bob', 'cat']) {
        ids.push((await pool.query(`INSERT INTO players (username, email, password_hash) VALUES ($1, $2, 'x') RETURNING id`, [n, `${n}@x`])).rows[0].id);
    }
    const [ann, bob, cat] = ids;
    const play = (winner, loser, meta = { ranked: false, rivalry: true }) =>
        resolveMatch({ winnerId: winner, loserId: loser, p1Id: ann, p2Id: bob, matchMeta: meta });
    const daysAgo = (n) => pool.query(`UPDATE matches SET played_at = played_at - make_interval(days => $1)`, [n]);

    // Strangers: nothing to show, nothing at stake
    let r = await rivalry.record(pool, ann, bob);
    assert.deepEqual([r.games, r.tier, r.stake, r.grudge], [0, '', 0, false]);
    let won = await play(bob, ann);
    assert.equal(won[bob].rivalryXp, 0, 'a first meeting pays nothing extra');
    const plain = won[bob].xpEarned;

    // The same day again: still nothing (no farming)
    won = await play(bob, ann);
    assert.equal(won[bob].rivalryXp, 0, 'once a day');

    // Another day: two meetings behind them, both lost by ann
    await daysAgo(1);
    r = await rivalry.record(pool, ann, bob);
    assert.deepEqual([r.wins, r.losses, r.streak, r.tier, r.grudge, r.stake], [0, 2, -2, 'REMATCH', true, 20]);
    assert.deepEqual(await rivalry.record(pool, bob, ann), rivalry.mirror(r), "bob's side is the mirror of ann's");
    won = await play(ann, bob);
    assert.equal(won[ann].rivalryXp, 20);
    assert.equal(won[ann].xpEarned, plain + 20);
    assert.equal(won[bob].rivalryXp, 0, 'only the winner');
    const now = await rivalry.record(pool, ann, bob);
    assert.deepEqual([now.wins, now.losses, now.streak, now.tier, now.stake], [1, 2, 1, 'RIVALS', 0]);
    assert.deepEqual(rivalry.after(r, 'win'), now, 'what the result screen shows is what the next match will say');

    // A draw ends a streak; a friendly pays nothing; the stake is capped
    await daysAgo(1);
    const d = await resolveMatch({ winnerId: null, loserId: null, p1Id: ann, p2Id: bob, matchMeta: { ranked: false, rivalry: true } });
    assert.equal(d[ann].rivalryXp, 0);
    r = await rivalry.record(pool, ann, bob);
    assert.deepEqual([r.draws, r.streak, r.games], [1, 0, 4]);
    await daysAgo(1);
    assert.equal((await play(ann, bob, { ranked: false, rivalry: false }))[ann].rivalryXp, 0, 'a friendly challenge');
    for (let i = 0; i < 6; i++) await play(bob, ann);
    await daysAgo(1);
    r = await rivalry.record(pool, ann, bob);
    assert.deepEqual([r.games, r.tier, r.stake, r.streak], [11, 'NEMESIS', rivalry.XP_MAX, -6]);
    assert.equal((await play(bob, ann))[bob].rivalryXp, rivalry.XP_MAX);

    // Nobody else's matches count
    assert.equal((await rivalry.record(pool, ann, cat)).games, 0);
    console.log('rivalries: all good');
    await pool.end();
})().catch(err => { console.error(err); process.exit(1); });
