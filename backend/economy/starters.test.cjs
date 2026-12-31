'use strict';

/**
 * Starter decks that change (economy/starters.js), against a real Postgres: a starter nobody changed becomes the new one (the same deck,
 * its record, name and being active kept), one a player made their own stays and gets the new one beside it, a deleted one stays
 * deleted; cards only topped up, never taken; once for each version, with one mail; new players and bought starters count as up to
 * date; cards that aren't in the database yet wait. Builds a scratch database like showcase.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/starters.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_starters_test';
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
    const one = async (sql, params) => (await q(sql, params)).rows[0];
    const starters = require('./starters');
    const { seedStarter } = require('../routes/onboarding');
    const { pickableClans, starterRecipe } = await import('../../shared/clans.js');
    const { deckMark, starterVersion, readGiven } = await import('../../shared/startersGiven.js');

    // Marks go by the cards, not their order, and today's starters are among those given
    assert.equal(deckMark([['a', 1], ['b', 2]]), deckMark([['b', 2], ['c', 0], ['a', 1]]));
    assert.notEqual(deckMark([['a', 1], ['b', 2]]), deckMark([['a', 2], ['b', 2]]));
    for (const clan of pickableClans()) {
        assert.ok(readGiven()[clan.id].includes(deckMark(starterRecipe(clan.id).deck)), `${clan.name}: node tools/make_starters.mjs`);
    }

    const [A, B] = pickableClans();
    const now = starterRecipe(A.id);
    // The starter as it was: three copies of its last card less, and three of another card the new one hasn't got
    const last = now.deck.at(-1);
    const old = { ...now, deck: [...now.deck.slice(0, -1), ['old_card', last[1]]], hideout: now.hideout.slice(3) };
    const given = { ...readGiven(), [A.id]: ['0123456789ab', deckMark(old.deck)] };

    const uuid = {};
    const card = async (id) => { uuid[id] = (await one(`INSERT INTO cards (name, clan, card_type, rarity, art_url, authority, attack, defense)
        VALUES ($1, (enum_range(NULL::pack_type))[1], 'gang_member', 1, $1, 1, 0, 0) RETURNING id`, [id])).id; };
    const all = new Set();
    for (const r of [now, old, starterRecipe(B.id)]) for (const id of [r.leader, ...r.deck.map(x => x[0]), ...r.hideout.map(x => x[0])]) all.add(id);
    const late = last[0];   // (this one comes to the database later)
    for (const id of all) if (id !== late) await card(id);

    const player = async (name) => (await one(
        `INSERT INTO players (username, email, password_hash, chosen_clan) VALUES ($1, $2, 'x', $3) RETURNING id`, [name, name + '@x', A.id])).id;
    const tx = async (fn) => { const cl = await pool.connect(); try { await cl.query('BEGIN'); await fn(cl); await cl.query('COMMIT'); } finally { cl.release(); } };
    const give = async (id, recipe, name = `${A.name} Starter`, active = true) => {
        await tx(cl => seedStarter(cl, id, recipe, A.name, active, name));
        await q('INSERT INTO player_starter_grants (player_id, clan) VALUES ($1, $2) ON CONFLICT DO NOTHING', [id, A.id]);
        return (await one('SELECT id FROM decks WHERE player_id = $1 AND name = $2', [id, name])).id;
    };
    const decks = async (id) => (await q('SELECT id, name, is_active, leader_card_id, games, wins FROM decks WHERE player_id = $1 ORDER BY created_at', [id])).rows;
    const cards = async (deck) => (await q('SELECT c.art_url AS id, dc.copies AS n FROM deck_cards dc JOIN cards c ON c.id = dc.card_id WHERE dc.deck_id = $1', [deck])).rows.map(r => [r.id, r.n]);
    const hideout = async (deck) => Number((await one('SELECT COUNT(*) AS n FROM deck_hideout WHERE deck_id = $1', [deck])).n);
    const owned = async (id) => Object.fromEntries((await q('SELECT c.art_url AS id, pi.quantity AS n, pi.seen FROM player_inventory pi JOIN cards c ON c.id = pi.card_id WHERE pi.player_id = $1', [id])).rows.map(r => [r.id, r]));
    const refresh = (id) => starters.refresh(id, { given });

    // ann never changed hers (she renamed it, plays with it, and it has a record); ben made his his own; cat deleted hers; dan has two
    const [ann, ben, cat, dan] = [await player('ann'), await player('ben'), await player('cat'), await player('dan')];
    const hers = await give(ann, old);
    await q(`UPDATE decks SET name = 'My first deck', games = 7, wins = 5 WHERE id = $1`, [hers]);
    const his = await give(ben, old);
    await q('UPDATE deck_cards SET copies = copies + 1 WHERE deck_id = $1 AND card_id = (SELECT card_id FROM deck_cards WHERE deck_id = $1 AND copies < 3 LIMIT 1)', [his]);
    await q(`INSERT INTO decks (player_id, name) VALUES ($1, $2)`, [ben, `${A.name} Starter 2`]);
    await give(cat, old);
    await q('DELETE FROM decks WHERE player_id = $1', [cat]);
    await give(dan, old);
    await give(dan, old, `${A.name} Starter 2`, false);
    const bens = await cards(his), before = await owned(ann);

    // A card of the new starter isn't in the database yet: nothing happens, and it's tried again
    assert.deepEqual(await refresh(ann), []);
    assert.deepEqual(new Map(await cards(hers)), new Map(old.deck));
    await card(late);

    let news = await refresh(ann);
    assert.equal(news.length, 1);
    assert.deepEqual([news[0].updated, news[0].added], [['My first deck'], '']);
    assert.equal(deckMark(await cards(hers)), deckMark(now.deck), 'the same deck, with the new cards');
    assert.equal(await hideout(hers), now.hideout.length);
    let [deck, ...others] = await decks(ann);
    assert.equal(others.length, 0);
    assert.deepEqual([deck.id, deck.name, deck.is_active, deck.games, deck.wins, deck.leader_card_id], [hers, 'My first deck', true, 7, 5, uuid[now.leader]]);
    const after = await owned(ann);
    for (const [id, r] of Object.entries(before)) assert.ok(after[id].n >= r.n, `${id}: nothing taken`);
    for (const [id, n] of [...now.deck, ...now.hideout]) assert.ok(after[id].n >= n, `${id}: enough for the deck`);
    assert.deepEqual([after[late].n, after[late].seen], [last[1], false], 'the new card, NEW! to her');
    assert.equal(news[0].cards, last[1] + now.hideout.slice(0, 3).reduce((s, x) => s + x[1], 0));
    assert.deepEqual(await refresh(ann), [], 'once');
    assert.deepEqual(await owned(ann), after, 'and no more cards');

    news = await refresh(ben);
    assert.deepEqual([news[0].updated, news[0].added], [[], `${A.name} Starter 3`]);
    assert.deepEqual(new Map(await cards(his)), new Map(bens), 'his own deck as he left it');
    const bd = await decks(ben);
    assert.equal(bd.length, 3);
    const beside = bd.find(d => d.name === `${A.name} Starter 3`);
    assert.equal(deckMark(await cards(beside.id)), deckMark(now.deck));
    assert.deepEqual([beside.is_active, bd.find(d => d.id === his).is_active], [false, true], 'he still plays with his own');

    news = await refresh(cat);
    assert.deepEqual([news[0].updated, news[0].added, (await decks(cat)).length], [[], '', 0], 'deleted stays deleted');
    assert.ok((await owned(cat))[late]);

    // Everyone at once, as the server starts: dan's two, one mail; those who are up to date are left alone
    await q('UPDATE player_starter_grants SET version = NULL WHERE player_id = $1', [dan]);
    const eve = await player('eve');
    await tx(async cl => { await seedStarter(cl, eve, now, A.name); await starters.record(cl, eve, now); });
    assert.equal((await one('SELECT version FROM player_starter_grants WHERE player_id = $1', [eve])).version, starterVersion(now));
    const mails = async (id) => (await q('SELECT subject, body FROM player_mail WHERE player_id = $1', [id])).rows;
    news = await refresh(dan);
    assert.deepEqual(news[0].updated, [`${A.name} Starter`, `${A.name} Starter 2`], 'one bought in the shop too');
    const text = starters.letter(news).body;
    assert.match(text, /are the new version now/);
    assert.ok(!/undefined|\(s\)/.test(text), text);
    await q('UPDATE player_starter_grants SET version = $2 WHERE player_id = $1', [cat, 'older']);
    await q('DELETE FROM player_inventory WHERE player_id = $1 AND card_id = $2', [cat, uuid[late]]);
    assert.equal(await starters.refreshEveryone(), 1);
    assert.equal((await mails(cat)).length, 1);
    assert.match((await mails(cat))[0].body, new RegExp(`${last[1]} new cards? for your collection`));
    assert.equal((await mails(eve)).length, 0);
    assert.equal(await starters.refreshEveryone(), 0, 'nobody left');

    await pool.end();
    console.log('Starter decks that change: all as they should be');
    process.exit(0);
})().catch(err => { console.error(err); process.exit(1); });
