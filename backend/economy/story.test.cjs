'use strict';

/**
 * Story Mode progress and rewards (economy/story.js) against a real Postgres: missions opening along the
 * roads that lead to them, the way a player goes, their choices and endings, the campaign's percentage, the first clear's pay, repeats and defeats paid like a CPU match (with its daily limit), joining a friend's mission ahead of your own
 * story (it counts), finishing a campaign (its pack, title, prize card, given once, and the clan's finisher in gold), and the leader each ending wins, the first time it's seen. Builds a scratch database like
 * economy/progression.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/story.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_story_test';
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
    await c.query(`ALTER TYPE pack_type ADD VALUE IF NOT EXISTS 'pirates'`);
    await c.end();

    const { pool } = require('../db/pool');
    const { migrate } = require('../db/migrate');
    await migrate(pool);
    await migrate(pool);   // running it again changes nothing
    const story = require('./story');
    const achievements = require('./achievements');
    const { loadProfileFromDb } = require('../socket/onlineMatch');
    const { STORY } = await import('../../shared/story.js');
    const { rows: [{ id: me }] } = await pool.query(`INSERT INTO players (username, email, password_hash) VALUES ('ann', 'ann@x', 'x') RETURNING id`);
    const { rows: [{ id: pal }] } = await pool.query(`INSERT INTO players (username, email, password_hash) VALUES ('ben', 'ben@x', 'x') RETURNING id`);
    const player = async (id = me) => (await pool.query('SELECT karat, xp, free_packs, wins, losses FROM players WHERE id = $1', [id])).rows[0];
    const chapters = async (id = me) => (await story.status(id)).campaigns.find(x => x.clan === 'pirates').chapters;
    const fight = (n, won, id = me) => story.resolve({ playerId: id, clan: 'pirates', chapter: n, won, turns: 12, difficulty: 'normal' });

    // Nothing played: chapter 1 of every campaign is open, the rest aren't
    for (const x of (await story.status(me)).campaigns) assert.deepEqual(x.chapters.map(y => y.unlocked), [true, false, false, false, false, false, false, false]);
    assert.deepEqual(await story.entry(me, 'pirates', 1), { open: true });
    assert.match((await story.entry(me, 'pirates', 5)).error, /“.+” or “.+”/);
    assert.deepEqual(await story.entry(me, 'pirates', 2, true), { open: false }, 'a friend may help');
    for (const [clan, n] of [['pirates', 9], ['pirates', 0], ['pirates', 1.5], ['nobody', 1], [undefined, undefined]]) assert.ok((await story.entry(me, clan, n)).error);

    // A defeat: paid like a CPU match, an attempt, nothing opens
    let r = await fight(1, false);
    assert.ok(!r.won && !r.first && r.karatEarned > 0);
    assert.deepEqual((await chapters()).slice(0, 2).map(x => [x.unlocked, x.clears, x.attempts]), [[true, 0, 1], [false, 0, 0]]);

    // The first clear pays the chapter's own, once
    const before = await player();
    r = await fight(1, true);
    assert.ok(r.first && !r.finished && r.story === 'pirates' && r.chapter === 1);
    assert.equal(r.karatEarned, STORY.rewards[0].karat);
    assert.equal((await player()).karat, before.karat + STORY.rewards[0].karat);
    assert.equal((await player()).xp, before.xp + STORY.rewards[0].xp);
    assert.ok((await chapters())[1].unlocked);
    r = await fight(1, true);
    assert.ok(!r.first && r.karatEarned < STORY.rewards[0].karat, 'again: like a CPU match');
    assert.equal((await achievements.check(me)).some(a => a.id === 'story_1'), true, 'the first chapter\'s achievement');

    // Which way next: only what the mission asks, only once it's won
    const pirates = async (id = me) => (await story.status(id)).campaigns.find(x => x.clan === 'pirates');
    assert.deepEqual((await pirates()).run, { path: [1], next: null, ending: null, runs: 2 }, 'the first mission twice: a second time through');
    for (const [n, pick] of [[1, 3], [1, 'sunk'], [2, 3], [7, 8], [9, 1], [1, null], ['x', 2]]) assert.ok((await story.choose(me, 'pirates', n, pick)).error, `${n} -> ${pick}`);
    let c1 = await story.choose(me, 'pirates', 1, 6);
    assert.ok(c1.run.next === 6 && c1.percent === 10 && !c1.full);
    assert.ok((await story.choose(pal, 'pirates', 1, 6)).error, "not for someone who hasn't won it");
    assert.ok((await chapters())[5].unlocked && (await chapters())[1].unlocked, 'both roads are open');

    // Joining a friend's mission that isn't open to you yet: it's yours too, pay and all, and opens what comes after it
    r = await fight(3, false, pal);
    assert.ok(!r.first && r.karatEarned > 0 && (await chapters(pal))[2].attempts === 1 && !(await chapters(pal))[2].unlocked);
    r = await fight(3, true, pal);
    assert.ok(r.first && r.karatEarned === STORY.rewards[2].karat && r.percent === 10);
    assert.deepEqual((await chapters(pal)).map(x => x.unlocked), [true, false, true, true, false, false, false, true]);
    assert.deepEqual((await pirates(pal)).run.path, [3]);
    assert.equal((await story.choose(pal, 'pirates', 3, 8)).run.next, 8, 'and the choice at its end is theirs');

    // The end of the campaign: its pack, the title, and the finisher in gold
    assert.deepEqual(await story.championsOf(me), []);
    for (const n of [2, 3, 4]) assert.ok((await fight(n, true)).first);
    const packs = (await player()).free_packs;
    const card = STORY.campaigns.find(x => x.clan === 'pirates').prize;
    await pool.query(`INSERT INTO cards (name, clan, card_type, rarity, art_url) VALUES ('The prize', 'pirates', 'gang_member', 5, $1)`, [card]);
    const owned = async (id = me) => Number((await pool.query('SELECT quantity FROM player_inventory i JOIN cards c ON c.id = i.card_id WHERE i.player_id = $1 AND c.art_url = $2', [id, card])).rows[0]?.quantity || 0);
    r = await fight(5, false);
    assert.ok(!r.prize && await owned() === 0, 'a defeat gives no prize');
    r = await fight(5, true);
    assert.ok(r.first && r.finished && r.prize === card && await owned() === 1, "the campaign's prize card");
    assert.equal((await player()).free_packs, packs + STORY.finish.packs + r.packsEarned);
    assert.deepEqual(await story.championsOf(me), ['pirates']);
    assert.ok(!(await fight(5, true)).prize && await owned() === 1, 'the prize only once');
    assert.deepEqual((await loadProfileFromDb(pool, me)).champion, ['pirates'], 'in the match profile');
    const got = await achievements.check(me);
    assert.ok(got.some(a => a.id === 'story_pirates' && a.reward.title === 'Pirates Champion'), "the campaign's title");
    assert.ok((await pirates()).finished);
    assert.deepEqual((await pirates()).run.path, [1, 2, 3, 4, 5]);
    assert.equal((await pirates()).percent, 50);

    // How it ends, then the other road, the other ending: all of it
    const [one, two] = Object.keys(STORY.campaigns.find(x => x.clan === 'pirates').endings);
    const leaders = STORY.campaigns.find(x => x.clan === 'pirates').leaders;
    for (const id of Object.values(leaders)) await pool.query(`INSERT INTO cards (name, clan, card_type, rarity, art_url) VALUES ($1, 'pirates', 'leader', 4, $1)`, [id]);
    const has = async (id, who = me) => Number((await pool.query('SELECT quantity FROM player_inventory i JOIN cards c ON c.id = i.card_id WHERE i.player_id = $1 AND c.art_url = $2', [who, id])).rows[0]?.quantity || 0);
    assert.deepEqual((await pirates()).endings.map(e => e.leader), [leaders[one], leaders[two]], 'who each ending wins');
    c1 = await story.choose(me, 'pirates', 5, one);
    assert.ok(c1.seen && c1.percent === 60 && c1.run.ending === one);
    assert.ok(c1.leader === leaders[one] && await has(leaders[one]) === 1 && await has(leaders[two]) === 0, "the ending's leader");
    c1 = await story.choose(me, 'pirates', 5, one);
    assert.ok(!c1.seen && c1.leader === null && await has(leaders[one]) === 1, 'seen, and won, once');
    assert.ok((await fight(1, true)).karatEarned >= 0);
    assert.deepEqual((await pirates()).run, { path: [1], next: null, ending: null, runs: 3 });
    assert.equal((await pirates()).percent, 60, 'starting again loses nothing');
    for (const n of [6, 7, 8]) { r = await fight(n, true); assert.ok(r.first && r.karatEarned === STORY.rewards[{ 6: 1, 7: 2, 8: 3 }[n]].karat); }
    assert.equal(r.percent, 90);
    r = await fight(5, true);
    assert.ok(!r.first && !r.finished);
    assert.deepEqual((await pirates()).run.path, [1, 6, 7, 8, 5]);
    c1 = await story.choose(me, 'pirates', 5, two);
    assert.ok(c1.full && c1.percent === 100 && (await pirates()).endings.every(e => e.seen));
    assert.ok(c1.leader === leaders[two] && await has(leaders[two]) === 1, 'the other ending, the other leader');
    assert.equal((await achievements.check(me)).some(a => a.id === 'story_roads'), true, 'every road: its achievement');
    assert.equal((await story.status(me)).percent, 16);

    // Someone who finished it before there was a prize gets it when the server starts, once, with a mail; nobody else does
    await pool.query(`INSERT INTO story_progress (player_id, clan, chapter, clears, attempts) VALUES ($1, 'pirates', 5, 1, 1)`, [pal]);
    const mails = async () => (await pool.query('SELECT player_id, subject FROM player_mail WHERE subject LIKE $1', ['%prize%'])).rows;
    assert.equal(await story.settlePrizes(), 1);
    assert.ok(await owned(pal) === 1 && await owned() === 1);
    assert.deepEqual((await mails()).map(m => m.player_id), [pal]);
    assert.equal(await story.settlePrizes(), 0, 'and not again');
    assert.ok(!(await fight(5, true, pal)).prize && await owned(pal) === 1);

    // ...and who saw an ending before endings won leaders gets theirs the same way
    await pool.query(`INSERT INTO story_endings (player_id, clan, ending) VALUES ($1, 'pirates', $2)`, [pal, two]);
    assert.equal(await story.settlePrizes(), 1);
    assert.ok(await has(leaders[two], pal) === 1 && await has(leaders[one], pal) === 0 && await has(leaders[two]) === 1);
    assert.deepEqual((await pool.query(`SELECT player_id FROM player_mail WHERE subject LIKE '%leader%'`)).rows.map(m => m.player_id), [pal]);
    assert.equal(await story.settlePrizes(), 0, 'and not again');
    assert.equal((await story.choose(pal, 'pirates', 5, two)).leader, null);

    // The daily limit on CPU pay holds for repeats, and never for a first clear
    for (let i = 0; i < 15; i++) await fight(1, true);
    r = await fight(1, true);
    assert.ok(r.dailyCapReached && r.karatEarned === 0);
    r = await story.resolve({ playerId: me, clan: 'nebula', chapter: 1, won: true });
    assert.ok(r.first && r.karatEarned === STORY.rewards[0].karat);
    await assert.rejects(story.resolve({ playerId: me, clan: 'nebula', chapter: 9, won: true }));
    console.log('story progress: all good');
    await pool.end();
})().catch(err => { console.error(err); process.exit(1); });
