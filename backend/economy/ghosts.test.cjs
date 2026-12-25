'use strict';

/**
 * Ghosts (economy/ghosts.js) and deck records (economy/deckRecords.js), through the online service and the routes the
 * game calls, against a real Postgres. Builds a scratch database like economy/progression.test.cjs:
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/ghosts.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_ghosts_test';
process.env.JWT_SECRET = process.env.JWT_SECRET || 'test-secret';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { EventEmitter } = require('events');
const { Client } = require('pg');

const DB = path.join(__dirname, '../db');
const conn = (database) => new Client({
    host: process.env.DB_HOST || 'localhost', port: Number(process.env.DB_PORT || 5432),
    user: process.env.DB_USER || 'turf_admin', password: process.env.DB_PASS || undefined, database,
});
const wait = (ms) => new Promise(r => setTimeout(r, ms));
async function until(what, ms = 8000) {
    for (const end = Date.now() + ms; Date.now() < end; await wait(15)) {
        const v = await what();
        if (v) return v;
    }
    throw new Error('Waited too long: ' + what);
}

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
    require('child_process').execFileSync(process.execPath, [path.join(__dirname, '../scripts/sync_cards.mjs')], { stdio: 'inherit' });
    const q = (sql, params) => pool.query(sql, params);
    const { pickableClans, starterRecipe } = await import('../../shared/clans.js');
    const ghosts = require('./ghosts');
    const records = require('./deckRecords');
    const { resolveCpuMatch, cpuShare } = require('./postMatch');
    const { createOnlineService, loadSetupFromDb, loadProfileFromDb } = require('../socket/onlineMatch');
    const { choose } = await import('../../shared/duel/DuelAI.js');

    const clans = pickableClans().slice(0, 3);
    const onboarding = require('../routes/onboarding');
    const client = await pool.connect();
    const player = async (name, clan, level = 1) => {
        const { rows: [{ id }] } = await q(`INSERT INTO players (username, email, password_hash, level, chosen_clan) VALUES ($1, $2, 'x', $3, $4) RETURNING id`, [name, name + '@x', level, clan?.id || null]);
        if (clan) await onboarding.seedStarter(client, id, starterRecipe(clan.id), clan.name);
        return id;
    };
    const ann = await player('ann', clans[0], 9);
    const bob = await player('bob', clans[1], 7);
    const cat = await player('cat', clans[2], 1);
    const dan = await player('dan', clans[1], 9);
    await player('eve', null, 9);   // (no deck yet: no ghost)
    client.release();

    // ── Whose ghosts ──
    const names = async (who, lv) => {
        const rows = await ghosts.candidates(who, lv);
        const { rows: all } = await q('SELECT id, username::text AS u FROM players');
        return rows.map(r => all.find(a => a.id === r.id).u);
    };
    assert.deepEqual((await names(ann, 9)).sort(), ['bob', 'cat', 'dan'], 'everyone else with a deck');
    assert.equal((await names(ann, 9)).at(-1), 'cat', 'the nearest levels first');
    await q('UPDATE decks SET games = 3 WHERE player_id = $1', [cat]);
    assert.equal((await names(ann, 9))[0], 'cat', 'a deck that has been played comes before one that has not');
    await ghosts.allow(cat, false);
    await q(`INSERT INTO friendships (requester_id, addressee_id, status) VALUES ($1, $2, 'blocked')`, [dan, ann]);
    assert.deepEqual(await names(ann, 9), ['bob'], 'not one turned off, nor one who blocked them');
    await q(`UPDATE players SET last_login = NOW() - INTERVAL '200 days' WHERE id = $1`, [bob]);
    assert.deepEqual(await names(ann, 9), [], 'nor one who has been gone for months');
    await q('UPDATE players SET last_login = NOW()');
    await q('DELETE FROM friendships');
    await ghosts.allow(cat, true);
    await q('UPDATE decks SET games = 0');
    assert.equal(ghosts.levelFor(1), 'normal');
    assert.equal(ghosts.levelFor(5), 'hard');

    // ── In the queue with nobody there ──
    const seen = [];
    const svc = createOnlineService(null, {
        loadSetup: (id) => loadSetupFromDb(pool, id), loadProfile: (id) => loadProfileFromDb(pool, id),
        masteryLevel: (id, clan) => require('./mastery').level(id, clan),
        resolveMatch: async () => ({}), resolveCpuMatch, ghosts: ghosts.candidates, ghostSecs: 0.1, recordGhost: ghosts.record,
        recordDeck: records.record, recordStats: async (r) => { seen.push(r); }, botMoveMs: 0, botEventMs: 0,
        veteranTiers: async (id, ids) => { seen.push(['vets', id]); return { [ids[0]]: 2 }; }, saveReplay: async () => {},
    });
    class Socket extends EventEmitter {
        constructor(id, username) {
            super();
            this.got = [];
            this.connected = true;
            this.data = {};
            svc.register({ on: (n, f) => this.on('in:' + n, f), emit: (n, d) => { this.got.push([n, d]); this.emit('out:' + n, d); }, data: this.data, connected: true, get id() { return id; } }, { playerId: id, username });
        }
        send(n, d) { this.emit('in:' + n, d); }
        last(n) { return this.got.filter(x => x[0] === n).at(-1)?.[1]; }
        count(n) { return this.got.filter(x => x[0] === n).length; }
    }
    const a = new Socket(ann, 'ann');
    a.send('mp:queue', {});
    const offer = await until(() => a.last('mp:ghosts'));
    assert.equal(offer.ghosts.length, 3);
    assert.equal(offer.ranked, false);
    assert.equal(new Set(offer.ghosts.slice(0, 2).map(g => g.clan)).size, 2, 'different clans first');
    const g = offer.ghosts.find(x => x.username === 'bob');
    assert.ok(g && g.id === bob && g.clan === clans[1].id && g.leader && g.level === 7 && g.wins === 0);
    assert.ok(!JSON.stringify(offer).includes('@x'), 'no email address');
    a.send('mp:ghost', { id: 'someone-else' });
    await until(() => a.last('mp:error'));
    assert.equal(svc.isInMatch(ann), false, 'only one that was offered');

    // Somebody real comes along first: they play each other, the offer lapses
    const d = new Socket(dan, 'dan');
    d.send('mp:queue', {});
    await until(() => a.last('mp:rps') && d.last('mp:rps'));
    a.send('mp:ghost', { id: bob });
    await wait(100);
    assert.ok(a.count('mp:error') === 1 && !a.last('mp:start'), 'picking one then does nothing');
    d.emit('in:disconnect', 'client namespace disconnect');   // (dan leaves: ann goes back in the queue, and is offered ghosts again)
    await until(() => a.last('mp:rps_cancel')?.requeued);
    await until(() => a.count('mp:ghosts') === 2);
    // Leaving the queue: nothing more is offered
    a.send('mp:cancel');
    a.send('mp:queue', { ranked: true });
    await until(() => a.last('mp:queued')?.ranked);
    a.send('mp:cancel');
    await wait(300);
    assert.equal(a.count('mp:ghosts'), 2, 'none for someone who has left the queue');

    // ── A match against one, from Ranked: played to the end ──
    a.send('mp:queue', { ranked: true });
    const again = await until(() => (a.count('mp:ghosts') === 3 ? a.last('mp:ghosts') : null));
    assert.equal(again.ranked, true);
    const was = (await q('SELECT karat, rank_points, season_ranked FROM players WHERE id = $1', [ann])).rows[0];
    a.send('mp:ghost', { id: bob });
    const start = await until(() => a.last('mp:start'));
    assert.equal(start.mode, 'cpu_ghost');
    assert.equal(start.opponent.username, "bob's ghost");
    assert.ok(start.opponent.bot && start.opponent.ghost && start.opponent.subtitle.includes('PLAYED BY THE CPU'), 'it says what it is');
    assert.equal(start.opponent.level, 7);
    assert.ok(Object.keys(start.opponent.vets).length === 1 && seen.some(x => x[0] === 'vets' && x[1] === bob), "its owner's veteran cards show");
    const match = [...svc._matches.values()][0];
    assert.equal(match.seats.opponent.level, 'hard');
    while (!match.over) {   // (ann plays by the CPU's rules of thumb too)
        const st = match.state, seat = st.pending?.side || st.active;
        if (seat === 'player' && !st.winner) {
            const act = choose(st, 'player', 'easy');
            a.send('mp:action', { matchId: match.id, action: Object.keys(act).length ? act : { kind: 'next' } });
        }
        await new Promise(r => setImmediate(r));
    }
    const over = await until(() => a.last('mp:over'));
    const row = seen.find(x => x.id === match.id);
    assert.ok(row && row.mode === 'cpu_ghost' && row.data.opponent.bot, 'counted as a CPU match for the balance dashboard');
    const ends = (await q('SELECT karat, rank_points, season_ranked FROM players WHERE id = $1', [ann])).rows[0];
    assert.equal(ends.rank_points, was.rank_points, 'no Rank Points');
    assert.equal(ends.season_ranked, was.season_ranked, 'not a Ranked game');
    const pay = { win: 40, loss: 10, draw: 20 }[over.result];
    assert.equal(ends.karat - was.karat, Math.round(pay * 0.95));
    assert.ok(cpuShare({ ghost: true }) < 1 && cpuShare({ ghost: true }) > cpuShare({ difficulty: 'hard' }), 'less than people, more than the CPU');

    // ── Its owner hears how it did ──
    const mine = await until(async () => { const m = await ghosts.mine(bob); return m.wins + m.losses === 1 || over.result === 'draw' ? m : null; });
    if (over.result !== 'draw') assert.deepEqual(mine.news, over.result === 'loss' ? { wins: 1, losses: 0 } : { wins: 0, losses: 1 });
    assert.equal((await q('SELECT wins + losses AS n FROM players WHERE id = $1', [bob])).rows[0].n, 0, "the owner's own record is left alone");
    assert.equal((await q('SELECT SUM(games)::int AS n FROM decks WHERE player_id = $1', [bob])).rows[0].n, 0, "and their deck's");
    await ghosts.record(bob, 'win');
    await ghosts.told(bob, mine.news);
    assert.deepEqual((await ghosts.mine(bob)).news, { wins: 1, losses: 0 }, 'what came in since is kept for next time');

    // ── The deck's record, and who it was against ──
    const app = require('express')();
    app.use(require('express').json());
    app.use('/api/deck', require('../routes/deck'));
    app.use('/api/profile', require('../routes/profile'));
    const server = await new Promise(r => { const s = app.listen(0, '127.0.0.1', () => r(s)); });
    const call = async (playerId, method, url, body) => {
        const token = require('jsonwebtoken').sign({ sub: playerId, username: 'x' }, process.env.JWT_SECRET);
        const r = await fetch(`http://127.0.0.1:${server.address().port}/api${url}`, { method,
            headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
        return { status: r.status, data: await r.json() };
    };
    const letter = { win: 'W', loss: 'L', draw: 'D' }[over.result];
    let deck = await until(async () => { const x = (await call(ann, 'GET', '/deck')).data[0]; return x.matchups.length ? x : null; });
    assert.equal(deck.recent, letter);
    assert.equal(deck.leader, starterRecipe(clans[0].id).leader);
    assert.deepEqual(deck.matchups, [{ clan: clans[1].id, kind: 'cpu', games: 1, wins: Number(letter === 'W'), draws: Number(letter === 'D') }]);
    for (const [r, mode] of [['win', 'casual'], ['loss', 'ranked'], ['draw', 'friendly']]) await records.record(deck.id, r, { foe: clans[2].id, mode });
    for (let i = 0; i < 9; i++) await records.record(deck.id, 'win');   // (a free-for-all, a boss: the totals only)
    deck = (await call(ann, 'GET', '/deck')).data[0];
    assert.equal(deck.games, 13);
    assert.equal(deck.draws, 1 + Number(letter === 'D'));
    assert.equal(deck.recent, 'DWWWWWWWWW', 'the last ten, the newest last');
    assert.deepEqual(deck.matchups[0], { clan: clans[2].id, kind: 'players', games: 3, wins: 1, draws: 1 });
    assert.equal((await call(bob, 'POST', `/deck/${deck.id}/record/reset`)).status, 404, "not another player's");
    assert.equal((await call(ann, 'POST', `/deck/${deck.id}/record/reset`)).status, 200);
    deck = (await call(ann, 'GET', '/deck')).data[0];
    assert.ok(deck.games === 0 && deck.recent === '' && !deck.matchups.length && deck.record_since);
    await records.record('00000000-0000-0000-0000-000000000000', 'win', { foe: clans[0].id, mode: 'casual' });   // (a deck deleted mid-match)

    // ── The switch, and being told, as the game asks ──
    assert.deepEqual((await call(bob, 'GET', '/profile/me')).data.ghost.news, { wins: 1, losses: 0 });
    assert.equal((await call(bob, 'PUT', '/profile/ghost', { on: false })).data.ghost.on, false);
    assert.equal((await call(bob, 'POST', '/profile/ghost/told', { wins: 1, losses: 0 })).status, 200);
    assert.deepEqual((await call(bob, 'GET', '/profile/me')).data.ghost.news, { wins: 0, losses: 0 });

    server.close();
    await pool.end();
    console.log(`Ghosts and deck records: all right (the ghost's match: ${over.result} in ${over.turns} turns)`);
    process.exit(0);
})().catch(err => { console.error('FAIL', err); process.exit(1); });
