'use strict';

/**
 * What's on (economy/events.js) against a real Postgres: a gift a day and never two, quests counted from the first visit, the
 * prize for all of them, the season's track by its XP, nothing paid twice, what's won to wear staying when it's over, and what's
 * left on a track paid when its season ends. First, what the data names is there. Builds a scratch database like showcase.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/events.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_events_test';
process.env.HOLIDAY = 'winter';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { Client } = require('pg');
const events = require('./events');
const { DATA } = events;

const conn = (database) => new Client({
    host: process.env.DB_HOST || 'localhost', port: Number(process.env.DB_PORT || 5432),
    user: process.env.DB_USER || 'turf_admin', password: process.env.DB_PASS || undefined, database,
});

function data() {
    const styles = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/variants.json'), 'utf8')).styles;
    const holidays = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/holidays.json'), 'utf8'));
    const STATS = ['matches', 'wins', 'losses', 'kos', 'promotes', 'awakens', 'hype_a', 'hype_s', 'packs', 'crafted', 'scrapped', 'puzzles', 'story_chapters', 'turf_clears'];
    const picture = (f) => fs.existsSync(path.join(__dirname, '../../assets', f));
    const reward = (r, at) => {
        assert.ok(Object.keys(r).length, `${at}: an empty reward`);
        for (const [k, v] of Object.entries(r)) {
            assert.ok(['karat', 'dust', 'contraband', 'packs', 'cover', 'title', 'back'].includes(k), `${at}: ${k}?`);
            if (k === 'cover') assert.ok(styles[v] && !styles[v].buy, `${at}: the cover ${v} isn't an earned-only one`);
            else if (k === 'back') assert.ok(picture(`card_back_${v}.png`), `${at}: no assets/card_back_${v}.png`);
            else if (k !== 'title') assert.ok(Number.isInteger(v) && v > 0, `${at}: ${k} ${v}`);
        }
    };
    for (const [id, h] of Object.entries(DATA.holidays)) {
        assert.ok(holidays[id], `${id} has no dates in holidays.json`);
        h.gifts.forEach((r, i) => reward(r, `${id} gift ${i + 1}`));
        assert.equal(new Set(h.quests.map((q) => q.id)).size, h.quests.length, `${id}: two quests with one id`);
        for (const q of h.quests) {
            assert.ok(STATS.includes(q.stat), `${id}: nothing counts "${q.stat}"`);
            assert.ok(!['gift', 'prize', 'track'].includes(q.id) && !/^t\d+$/.test(q.id), `${id}: a quest can't be called ${q.id}`);
            assert.ok(q.label.includes(String(q.target)) || /twice|once/.test(q.label), `${id}: "${q.label}" says another number than ${q.target}`);
            reward(q.reward, `${id} ${q.id}`);
        }
        reward(h.prize, `${id} prize`);
        for (const i of [h.gift, h.open, ...h.about.map((a) => a[0])]) assert.ok(picture(`icons/${i}.png`), `${id}: no icon ${i}`);
    }
    for (const n of ['0', '1', '7']) events.trackOf(n).forEach((r, i) => reward(r, `season ${n} step ${i + 1}`));
    assert.equal(events.trackOf('0').filter((r) => r.cover === DATA.seasons[0].cover).length, 3);
    assert.ok(!JSON.stringify(events.trackOf('1')).includes('season'), "a season without its own looks doesn't promise any");
    for (const s of Object.values(DATA.seasons)) for (const [i] of s.about) assert.ok(picture(`icons/${i}.png`), `no icon ${i}`);
}

(async () => {
    data();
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
    const { bump } = require('./counters');
    const p = (await q(`INSERT INTO players (username, email, password_hash, wins, losses, xp) VALUES ('sam', 'sam@test.local', 'x', 40, 30, 1300) RETURNING id`)).rows[0].id;
    await bump(pool, p, 'kos', 500);
    const purse = async () => (await q('SELECT karat, dust, contraband, free_packs FROM players WHERE id = $1', [p])).rows[0];

    // ── The first visit: everything from now on counts, nothing from before ──
    let [winter, season] = await events.overview(p);
    assert.match(winter.key, /^winter:20\d\d$/);
    assert.equal(winter.kind, 'holiday');
    assert.equal(season.key, 'season:0');
    assert.ok(winter.quests.every((x) => x.progress === 0), 'what was done before the event does not count');
    assert.ok(winter.gifts.waiting);
    assert.equal(winter.waiting, 1, 'the gift');
    assert.equal(season.xp, 1300, 'the first season counts all the XP an account has');
    assert.equal(season.waiting, 2);
    const W = winter.key;

    // ── Gifts: one a day, whichever days; three asked for at once are still one ──
    const before = await purse();
    const got = await Promise.all([1, 2, 3].map(() => events.claim(p, W, 'gift')));
    assert.equal(got.filter((r) => !r.error).length, 1, 'one gift a day');
    assert.match(got.find((r) => r.error).error, /tomorrow/);
    assert.equal((await purse()).karat - before.karat, DATA.holidays.winter.gifts[0].karat);
    for (let day = 2; day <= 10; day++) {
        await q(`UPDATE player_events SET gift_on = gift_on - 3 WHERE player_id = $1 AND event = $2`, [p, W]);   // (days missed: none lost)
        const r = await events.claim(p, W, 'gift');
        assert.equal(r.event?.gifts.taken, day, r.error);
        assert.deepEqual(r.rewards, [DATA.holidays.winter.gifts[day - 1]]);
    }
    await q(`UPDATE player_events SET gift_on = gift_on - 1 WHERE player_id = $1 AND event = $2`, [p, W]);
    assert.match((await events.claim(p, W, 'gift')).error, /opened them all/);

    // ── Quests ──
    assert.match((await events.claim(p, W, 'win')).error, /not yet complete/);
    await q('UPDATE players SET wins = wins + 5, losses = losses + 2, xp = xp + 900 WHERE id = $1', [p]);
    [winter, season] = await events.overview(p);
    assert.deepEqual(winter.quests.filter((x) => ['play', 'win'].includes(x.id)).map((x) => x.progress), [7, 5]);
    const dust = (await purse()).dust;
    assert.ok(!(await events.claim(p, W, 'win')).error);
    assert.equal((await purse()).dust - dust, DATA.holidays.winter.quests.find((x) => x.id === 'win').reward.dust);
    assert.match((await events.claim(p, W, 'win')).error, /already/);
    assert.match((await events.claim(p, W, 'prize')).error, /every job/);
    assert.match((await events.claim(p, W, 'nonsense')).error, /Unknown/);
    await q('UPDATE players SET wins = wins + 1 WHERE id = $1', [p]);
    for (const x of DATA.holidays.winter.quests) if (!['matches', 'wins'].includes(x.stat)) await bump(pool, p, x.stat, x.target);
    const won = await events.claim(p, W, 'prize');
    assert.deepEqual(won.rewards, [DATA.holidays.winter.prize], won.error);
    assert.match((await events.claim(p, W, 'prize')).error, /already/);

    // ── The season's track ──
    assert.equal(season.waiting, 4);
    assert.match((await events.claim(p, 'season:0', 't5')).error, /Not yet/);
    const one = await events.claim(p, 'season:0', 't2');
    assert.deepEqual(one.rewards, [{ dust: 50 }], one.error);
    const all = await events.claim(p, 'season:0', 'track');
    assert.equal(all.rewards.length, 3);
    assert.equal(all.event.waiting, 0);
    assert.match((await events.claim(p, 'season:0', 'track')).error, /Not yet/);
    assert.match((await events.claim(p, 'season:0', 't99')).error, /no such/);
    assert.match((await events.claim(p, 'halloween:2026', 'gift')).error, /over/);

    // ── What's won to wear ──
    const achievements = require('./achievements');
    let mine = await achievements.cosmetics(p);
    assert.ok(mine.backs.includes('winter'));
    assert.deepEqual(mine.titles.filter((t) => t.id.startsWith('event:')), [{ id: 'event:winter', text: 'Snowed In' }]);
    assert.deepEqual(await achievements.equip(p, { title: 'event:winter', back: 'winter' }), { ok: true });
    assert.equal(await achievements.titleText('event:winter', p), 'Snowed In');
    assert.match((await achievements.equip(p, { back: 'halloween' })).error, /haven't unlocked/);
    const variants = require('./variants');
    const free = (await variants.tokens(p)).filter((t) => t.style === 'prism');
    assert.equal(free.length, 2, "the last gift's and the prize's");
    assert.equal(new Set(free.map((t) => t.source)).size, 2);
    const id = Object.keys(await variants.coverable())[0];
    const clan = (await q('SELECT unnest(enum_range(NULL::pack_type))::text AS c LIMIT 1')).rows[0].c;
    const card = (await q(`INSERT INTO cards (name, clan, card_type, rarity, art_url, authority, attack, defense) VALUES ($1, $2, 'gang_member', 1, $1, 1, 0, 0) RETURNING id`, [id, clan])).rows[0].id;
    await q('INSERT INTO player_inventory (player_id, card_id, quantity) VALUES ($1, $2, 1)', [p, card]);
    await variants.acquire(p, id, '', { token: free[0].source });
    assert.equal((await variants.worn(p))[id], 'prism');
    assert.equal((await variants.tokens(p)).filter((t) => t.style === 'prism').length, 1, 'used once');

    // ── The season ends: what was reached and never taken is paid, and what's to wear stays ──
    await q('UPDATE players SET xp = 15000 WHERE id = $1', [p]);
    const was = await purse();
    const ended = await require('./seasons').endSeason({ name: 'Season 1', weeks: 8 }, true);
    assert.equal(ended.track, 1);
    const left = events.trackOf('0').slice(4), sum = (k) => left.reduce((a, r) => a + (r[k] || 0), 0);
    const now = await purse();
    for (const [k, col] of [['karat', 'karat'], ['dust', 'dust'], ['contraband', 'contraband'], ['packs', 'free_packs']]) assert.equal(now[col] - was[col], sum(k), k);
    assert.equal((await q(`SELECT COUNT(*)::int AS n FROM player_mail WHERE player_id = $1 AND subject LIKE '%track%'`, [p])).rows[0].n, 1, 'and a mail says so');
    mine = await achievements.cosmetics(p);
    assert.ok(mine.backs.includes('alpha') && mine.titles.some((t) => t.id === 'event:season:0' && t.text === 'Alpha Brawler'));
    assert.equal((await variants.tokens(p)).filter((t) => t.style === 'blueprint').length, 3);
    [, season] = await events.overview(p);
    assert.equal(season.key, 'season:1');
    assert.equal(season.xp, 0, 'a new season counts from its first visit');

    // ── No time of the year on: only the season ──
    process.env.HOLIDAY = 'off';
    assert.deepEqual((await events.overview(p)).map((e) => e.kind), ['season']);
    assert.ok((await achievements.cosmetics(p)).backs.includes('winter'), 'winter is over, its card back stays');

    // ── It's over: what was won and never taken is paid, once, with a letter ──
    const newcomer = async (name) => (await q(`INSERT INTO players (username, email, password_hash) VALUES ($1, $2, 'x') RETURNING id`, [name, `${name}@test.local`])).rows[0].id;
    const [all6, none] = [await newcomer('kim'), await newcomer('lou')];
    for (const x of [all6, none]) await q('INSERT INTO player_events (player_id, event) VALUES ($1, $2)', [x, W]);
    await q('UPDATE players SET wins = 20 WHERE id = $1', [all6]);
    for (const x of DATA.holidays.winter.quests) if (!['matches', 'wins'].includes(x.stat)) await bump(pool, all6, x.stat, x.target);
    const letters = async (x) => (await q(`SELECT body FROM player_mail WHERE player_id = $1 AND subject LIKE '%Cold Streets%'`, [x])).rows.map((r) => r.body);
    const end = require('../utils/holiday').endOf('winter', W.split(':')[1]);
    assert.equal(await events.settleOver(new Date(end - 1000)), 0, 'not before its last second');
    process.env.HOLIDAY = '';
    const rest = await purse();
    const settled = await Promise.all([events.settleOver(new Date(end + 1000)), events.settleOver(new Date(end + 1000))]);   // (two at once pay once)
    assert.equal(settled[0] + settled[1], 2, 'the two with something left');
    const paid = await purse(), quests = DATA.holidays.winter.quests;
    assert.equal(paid.karat - rest.karat, quests.reduce((n, x) => n + (x.reward.karat || 0), 0));
    assert.equal(paid.dust - rest.dust, quests.filter((x) => x.id !== 'win').reduce((n, x) => n + (x.reward.dust || 0), 0), 'not the quest that was claimed');
    assert.equal((await letters(p)).length, 1);
    assert.match((await letters(all6))[0], /7 rewards .* the title Snowed In/);
    assert.deepEqual(await letters(none), []);
    assert.ok((await achievements.cosmetics(all6)).backs.includes('winter'), 'the prize too');
    assert.ok(!(await achievements.cosmetics(none)).backs.includes('winter'));
    assert.equal(await events.settleOver(new Date(end + 60000)), 0);

    await pool.end();
    console.log('events: ok');
})().catch((err) => { console.error(err); process.exit(1); });
