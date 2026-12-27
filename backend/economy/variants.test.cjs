'use strict';

/**
 * Variant covers against a real Postgres (economy/variants.js): which cards can have one and at what price, buying one for
 * Contraband (needs the card and the price, never twice, foil never), the shop's lower price today, a free cover from an
 * achievement or a clan mastery level (each used once, a clan's only on its own cards), putting covers on and off, and
 * what a match's deck reports. Builds a scratch database like contracts.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/variants.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_variants_test';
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
    await migrate(pool);   // running it again changes nothing
    const q = (sql, params) => pool.query(sql, params);
    const variants = require('./variants');
    const mastery = require('./mastery');
    const { CARD_CATALOG } = await import('../../shared/cards.js');

    const able = await variants.coverable();
    assert.ok(!Object.keys(able).some(id => CARD_CATALOG[id].token), 'no covers for tokens');
    const token = Object.keys(CARD_CATALOG).find(id => CARD_CATALOG[id].token);
    // Two clans' cards: a pair from one, one from another (rows the server knows; the schema's clan doesn't matter here)
    const clans = [...new Set(Object.values(able).map(x => x.clan))].filter(x => x && x !== 'neutral');
    const today = variants.featured(able);
    const plainOf = (clan, not = []) => Object.keys(able).find(id => able[id].clan === clan && able[id].line.length === 1 && !not.includes(id) && !today.some(f => f.card === id));
    const a1 = plainOf(clans[0]), a2 = plainOf(clans[0], [a1]), b1 = plainOf(clans[1]);
    const row = (await q('SELECT unnest(enum_range(NULL::pack_type))::text AS c LIMIT 1')).rows[0].c;
    const know = async (id) => {
        const k = CARD_CATALOG[id];
        await q(`INSERT INTO cards (name, clan, card_type, rarity, art_url, authority, attack, defense) VALUES ($1, $2, $3, $4, $5, 1, 0, 0)`,
            [k.name, row, k.cardType, k.rarity, id]);
    };
    for (const id of new Set([a1, a2, b1, today[0].card])) await know(id);
    const give = (who, id) => q('INSERT INTO player_inventory (player_id, card_id, quantity) SELECT $1, id, 2 FROM cards WHERE art_url = $2', [who, id]);
    const player = async (name, cb) => (await q(
        `INSERT INTO players (username, email, password_hash, contraband) VALUES ($1, $2, 'x', $3) RETURNING id`, [name, `${name}@test.local`, cb])).rows[0].id;
    const cb = async (id) => Number((await q('SELECT contraband FROM players WHERE id = $1', [id])).rows[0].contraband);

    // ── Buying ────────────────────────────────────────────────────────────────
    const anna = await player('anna', 0);
    await assert.rejects(variants.acquire(anna, a1, 'noir'), /first: a cover is for a card you have/, 'only for a card they have');
    await give(anna, a1);
    await assert.rejects(variants.acquire(anna, a1, 'noir'), /You need \d+ Contraband/, 'not without the price');
    await q('UPDATE players SET contraband = 5000 WHERE id = $1', [anna]);
    await assert.rejects(variants.acquire(anna, a1, 'foil'), /never sold/, 'gold foil is only earned');
    await assert.rejects(variants.acquire(anna, a1, 'constructor'), /no such cover/);
    await assert.rejects(variants.acquire(anna, token, 'noir'), /can't have a cover/);
    await assert.rejects(variants.acquire(anna, 'nope', 'noir'), /can't have a cover/);
    await assert.rejects(variants.acquire(anna, null, 'noir'), /can't have a cover/);
    const got = await variants.acquire(anna, a1, 'noir');
    assert.equal(got.spent, variants.priceOf(able[a1].rarity));
    assert.equal(await cb(anna), 5000 - got.spent, 'paid');
    assert.equal(got.contraband, 5000 - got.spent, 'and told');
    await assert.rejects(variants.acquire(anna, a1, 'noir'), /already have/, 'never twice');
    assert.equal(await cb(anna), 5000 - got.spent, '(and not paid for twice)');
    // Two at once: one is bought, the other refused
    const both = await Promise.allSettled([variants.acquire(anna, a1, 'sketch'), variants.acquire(anna, a1, 'sketch')]);
    assert.deepEqual(both.map(x => x.status).sort(), ['fulfilled', 'rejected']);
    assert.deepEqual(await variants.worn(anna), { [a1]: 'sketch' }, 'the newest is on the card');

    // The shop today: the same all day, other ones another day, for less
    assert.equal(today.length, variants.DATA.featured);
    assert.deepEqual(variants.featured(able), today);
    assert.notDeepEqual(variants.featured(able, 1000), variants.featured(able, 1001));
    assert.ok(today.every(f => f.price < f.full && variants.STYLES[f.style].buy));
    await give(anna, today[0].card);
    const was = await cb(anna);
    assert.equal((await variants.acquire(anna, today[0].card, today[0].style)).spent, today[0].price, "today's price");
    assert.equal(await cb(anna), was - today[0].price);

    // ── Free covers ───────────────────────────────────────────────────────────
    const ben = await player('ben', 0);
    assert.deepEqual(await variants.tokens(ben), []);
    const ways = (await variants.overview(ben)).ways;
    assert.ok(ways.some(w => w.style === 'foil' && w.clan === null) && ways.some(w => w.clan === clans[0]), 'how to earn them is said');
    const levels = Object.keys(variants.DATA.mastery).map(Number).sort((x, y) => x - y);
    await q('INSERT INTO clan_mastery (player_id, clan, xp) VALUES ($1, $2, $3)', [ben, clans[0], mastery.LEVELS[levels[0] - 1]]);
    let free = await variants.tokens(ben);
    assert.equal(free.length, 1, 'the first of the mastery levels that give one');
    assert.equal(free[0].style, variants.DATA.mastery[levels[0]]);
    assert.equal(free[0].clan, clans[0]);
    assert.equal((await mastery.overview(ben)).find(m => m.clan === clans[0]).rewards.find(r => r.level === levels[0]).reward.cover, free[0].style,
        'the mastery page says so too');
    await give(ben, a1); await give(ben, a2); await give(ben, b1);
    await assert.rejects(variants.acquire(ben, b1, null, { token: free[0].source }), /its own clan's cards/);
    const took = await variants.acquire(ben, a1, null, { token: free[0].source });
    assert.deepEqual([took.style, took.spent], [free[0].style, 0]);
    await assert.rejects(variants.acquire(ben, a2, null, { token: free[0].source }), /used that free cover/, 'once each');
    assert.deepEqual(await variants.tokens(ben), []);
    await q('UPDATE clan_mastery SET xp = $2 WHERE player_id = $1', [ben, mastery.LEVELS.at(-1)]);
    assert.equal((await variants.tokens(ben)).length, levels.length - 1, 'the later levels give theirs');
    // An achievement's: any clan's card
    await q("INSERT INTO player_achievements (player_id, achievement_id) VALUES ($1, 'flawless')", [ben]);
    const flawless = (await variants.tokens(ben)).find(t => t.source === 'token:flawless');
    assert.equal(flawless.clan, null);
    await assert.rejects(variants.acquire(ben, b1, null, { token: 'token:wins_100' }), /used that free cover/, 'not one they have not earned');
    const race = await Promise.allSettled([variants.acquire(ben, b1, null, { token: flawless.source }), variants.acquire(ben, a2, null, { token: flawless.source })]);
    assert.deepEqual(race.map(x => x.status).sort(), ['fulfilled', 'rejected'], 'one free cover, one card');
    assert.ok(!(await variants.overview(ben)).ways.some(w => w.name === flawless.name), "what's earned isn't listed as still to earn");

    // ── Wearing ───────────────────────────────────────────────────────────────
    await variants.wear(anna, a1, 'noir');
    assert.equal((await variants.worn(anna, [a1, b1]))[a1], 'noir');
    await assert.rejects(variants.wear(anna, a1, 'foil'), /don't have that cover/);
    assert.equal((await variants.worn(anna, [a1]))[a1], 'noir', '(and the one it wore stays on)');
    await variants.wear(anna, a1, null);
    assert.deepEqual(await variants.worn(anna, [a1]), {});
    await assert.rejects(variants.wear(anna, "x'; --", 'noir'), /no such cover/);
    const o = await variants.overview(anna);
    assert.deepEqual(o.owned.filter(x => x.card === a1).map(x => [x.style, x.worn]), [['noir', false], ['sketch', false]]);
    assert.ok(o.resetsIn > 0 && o.resetsIn <= 86400);
    assert.deepEqual(await variants.worn(null), {});

    // ── A Striver's line ──────────────────────────────────────────────────────
    // Lines as the catalogue has them: every level says the same line, first level first, and nobody else is in one
    const lines = variants.linesOf(CARD_CATALOG);
    for (const [id, line] of lines) {
        assert.ok(line.includes(id) && line.length > 1);
        for (let i = 1; i < line.length; i++) assert.equal(CARD_CATALOG[line[i - 1]].promotesTo, line[i]);
        assert.equal(able[id].rarity, Math.max(...line.map(x => Number(CARD_CATALOG[x].rarity))), 'one price for the whole line');
    }
    assert.ok(Object.keys(CARD_CATALOG).every(id => !CARD_CATALOG[id].promotesTo || lines.has(id)));
    assert.deepEqual(variants.linesOf({ a: { promotesTo: 'b' }, b: { promotesTo: 'a' }, c: { promotesTo: 'gone' } }).size, 0, 'a broken line is no line');
    assert.equal(new Set(today.map(f => able[f.card].line[0])).size, today.length, "a line isn't in the shop twice a day");
    const [l1, l2, l3] = [...lines.values()].find(l => l.length === 3 && !l.some(id => today.some(f => f.card === id)));
    for (const id of [l1, l2, l3]) await know(id);
    const cleo = await player('cleo', 5000);
    await assert.rejects(variants.acquire(cleo, l1, 'noir'), /first: a cover is for a card you have/);
    await give(cleo, l2);
    const all3 = (style) => ({ [l1]: style, [l2]: style, [l3]: style });
    assert.equal((await variants.acquire(cleo, l3, 'noir')).spent, variants.priceOf(able[l1].rarity), 'any level will do, for one price');
    assert.deepEqual(await variants.worn(cleo), all3('noir'), 'every level wears it');
    assert.deepEqual(await variants.worn(cleo, [l1]), { [l1]: 'noir' }, "(a deck's own cards only)");
    assert.deepEqual((await variants.overview(cleo)).owned.map(o => [o.card, o.style, o.worn]).sort(), [l1, l2, l3].map(id => [id, 'noir', true]).sort());
    await assert.rejects(variants.acquire(cleo, l1, 'noir'), /already have/, 'not again for another level');
    await variants.acquire(cleo, l1, 'comic');
    assert.deepEqual(await variants.worn(cleo), all3('comic'), 'the new one is on them all');
    await variants.wear(cleo, l2, 'noir');
    assert.deepEqual(await variants.worn(cleo), all3('noir'));
    await variants.wear(cleo, l3, null);
    assert.deepEqual(await variants.worn(cleo), {});
    // Covers got before (one level at a time, each wearing its own): the newest one worn is on them all
    const dan = await player('dan', 0);
    await q(`INSERT INTO variant_cards (player_id, card_id, style, source, worn, acquired_at) VALUES
        ($1, $2, 'comic', 'contraband', TRUE, NOW() - INTERVAL '2 days'), ($1, $3, 'noir', 'contraband', TRUE, NOW()), ($1, $3, 'comic', 'contraband', FALSE, NOW())`, [dan, l1, l2]);
    assert.deepEqual(await variants.worn(dan), all3('noir'));
    assert.equal((await variants.overview(dan)).owned.length, 6, 'both styles, on all three, each said once');
    await variants.wear(dan, l3, 'comic');
    assert.deepEqual(await variants.worn(dan), all3('comic'));

    // Deleting the account takes them too
    await q('DELETE FROM players WHERE id = $1', [anna]);
    assert.equal(Number((await q('SELECT COUNT(*) AS n FROM variant_cards WHERE player_id = $1', [anna])).rows[0].n), 0);

    await pool.end();
    console.log('variant covers: ok');
})().catch((err) => { console.error(err); process.exit(1); });
