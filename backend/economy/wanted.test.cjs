'use strict';

/**
 * The wanted list against a real Postgres (economy/wanted.js): cards asked for and taken off, how many there can be,
 * those that can't be wanted (prizes, unknown ones, ones the player has enough of), one dropping out once they have all
 * a deck can use, and the auction house showing the wanted ones first. Builds a scratch database like showcase.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/wanted.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_wanted_test';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { Client } = require('pg');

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
    await c.query(fs.readFileSync(path.join(__dirname, '../db/schema.sql'), 'utf8'));
    await c.end();

    const { pool } = require('../db/pool');
    const { migrate } = require('../db/migrate');
    await migrate(pool);
    const q = (sql, params) => pool.query(sql, params);
    const wanted = require('./wanted');
    const auction = require('./auction');
    const { prizeCardIds } = await import('../../shared/turf.js');

    const clan = (await q('SELECT unnest(enum_range(NULL::pack_type))::text AS c LIMIT 1')).rows[0].c;
    const real = await require('./packOpener').packCardIds();
    const prize = [...prizeCardIds()][0];
    const ids = real.slice(0, wanted.MOST + 2);
    const uuid = {};
    for (const [i, id] of [...ids, prize].entries()) {
        uuid[id] = (await q(`INSERT INTO cards (name, clan, card_type, rarity, art_url, authority, attack, defense)
            VALUES ($1, $2, $3, 1, $1, 1, 0, 0) RETURNING id`, [id, clan, i === 1 ? 'leader' : 'gang_member'])).rows[0].id;
    }
    const p = (await q(`INSERT INTO players (username, email, password_hash) VALUES ('sam', 'sam@test.local', 'x') RETURNING id`)).rows[0].id;
    const [a, boss, b, d] = ids;

    assert.deepEqual(await wanted.get(p), [], 'nothing wanted yet');
    assert.deepEqual(await wanted.get(null), []);
    assert.deepEqual(await wanted.set(p, a, true), [a]);
    assert.deepEqual(await wanted.set(p, boss, true), [boss, a], 'the last one first');
    assert.deepEqual(await wanted.set(p, a, true), [a, boss], 'asked for again: once, and first');
    assert.deepEqual(await wanted.set(p, a, false), [boss], 'taken off');
    assert.deepEqual(await wanted.set(p, a, false), [boss], 'taken off twice');
    await assert.rejects(wanted.set(p, prize, true), /can't be found/, 'a prize card');
    await assert.rejects(wanted.set(p, 'card_none_001', true), /can't be found/, 'no such card');
    await assert.rejects(wanted.set(p, "x'; DROP TABLE players", true), /Which card/);
    await assert.rejects(wanted.set(p, 7, true), /Which card/);

    // One they have enough of can't be wanted, and drops out once they do
    await wanted.set(p, b, true);
    await q('INSERT INTO player_inventory (player_id, card_id, quantity) VALUES ($1, $2, 2)', [p, uuid[b]]);
    assert.deepEqual(await wanted.get(p), [b, boss], 'two copies: still after the third');
    await q('UPDATE player_inventory SET quantity = 3 WHERE player_id = $1 AND card_id = $2', [p, uuid[b]]);
    assert.deepEqual(await wanted.get(p), [boss], 'three copies: found');
    await assert.rejects(wanted.set(p, b, true), /all a deck can use/);
    await q('INSERT INTO player_inventory (player_id, card_id, quantity) VALUES ($1, $2, 1)', [p, uuid[boss]]);
    assert.deepEqual(await wanted.get(p), [], 'one leader is enough');

    // Only so many at a time
    const more = ids.filter(id => id !== b && id !== boss);
    for (const id of more.slice(0, wanted.MOST)) await wanted.set(p, id, true);
    assert.equal((await wanted.get(p)).length, wanted.MOST);
    await q('DELETE FROM player_inventory WHERE player_id = $1', [p]);
    await assert.rejects(wanted.set(p, b, true), /cards at a time/);
    for (const id of await wanted.get(p)) await wanted.set(p, id, false);

    // Two presses at once both count
    await Promise.all([wanted.set(p, a, true), wanted.set(p, d, true)]);
    assert.deepEqual((await wanted.get(p)).sort(), [a, d].sort());
    await wanted.set(p, a, false);

    // The auction house shows them first
    const seller = (await q(`INSERT INTO players (username, email, password_hash) VALUES ('ann', 'ann@test.local', 'x') RETURNING id`)).rows[0].id;
    for (const [i, id] of [a, b, d].entries()) {
        await q(`INSERT INTO auctions (seller_id, card_id, rarity, start_price, ends_at) VALUES ($1, $2, 1, 10, NOW() + $3 * INTERVAL '1 hour')`, [seller, uuid[id], i + 1]);
    }
    assert.deepEqual((await auction.browse(p, {})).map(l => l.card), [d, a, b], 'the wanted one first, then the soonest to end');
    assert.deepEqual((await auction.browse(seller, {})).map(l => l.card), [a, b, d], 'for somebody else: the soonest to end');
    assert.deepEqual((await auction.browse(p, { search: a })).map(l => l.card), [a]);

    await pool.end();
    console.log('Wanted: OK');
})().catch((err) => {
    console.error(err);
    process.exit(1);
});
