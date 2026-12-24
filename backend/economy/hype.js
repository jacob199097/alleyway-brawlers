'use strict';

/**
 * CROWD HYPE (1v1): how much of a show a player puts on, D to S. The game shows it as a meter beside the
 * board (godot/scripts/duel/hype.gd); this is the server's own count of it, from the match's events, so what
 * it pays can't be faked. Both work it out the same way from the same numbers (godot/data/hype.json): change
 * this and hype_count.gd together (the golden test, shared/duel/engine.test.mjs, plays the same matches through both).
 *
 * At the end of a match the best rank reached pays a little Karat, win or lose (a CPU match pays its share, and
 * nothing past the daily cap; Story Mode pays by its own rules), counts for the "crowd" daily quest and for the
 * achievements (counters hype_a, hype_s). It never touches the match's rules.
 */

const fs = require('fs');
const path = require('path');

const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/hype.json'), 'utf8'));
const RANKS = DATA.ranks;
const G = DATA.gains;
const A = RANKS.findIndex(r => r.letter === 'A');
const S = RANKS.findIndex(r => r.letter === 'S');

/** A match's hype for one player. */
function tracker() {
    return { points: 0, best: 0, seen: {}, kos: 0 };
}

function rankAt(p) {
    let r = 0;
    RANKS.forEach((x, i) => { if (p >= x.points) r = i; });
    return r;
}

function set(t, p) {
    t.points = Math.min(DATA.top, Math.max(0, p));
    t.best = Math.max(t.best, rankAt(t.points));
}

function add(t, kind, amount) {
    const n = t.seen[kind] || 0;
    t.seen[kind] = n + 1;
    if (kind !== 'ko') amount *= DATA.again ** n;
    if (amount >= 1) set(t, t.points + amount);
}

/** One of the match's events (me: the player's seat). The same as track() in hype_count.gd. */
function track(t, ev, me) {
    if (!t || !ev) return;
    const mine = ev.side === me;
    switch (ev.type) {
        case 'turn':
            t.seen = {};
            t.kos = 0;
            if (!mine) set(t, t.points * DATA.cool);
            break;
        case 'summon':
            if (mine && !ev.card?.face_down) add(t, 'summon', G.summon + G.summon_rarity * Math.max(0, Math.trunc(Number(ev.card?.rarity) || 1) - 2));
            break;
        case 'combo': if (mine) add(t, 'combo', G.combo + G.combo_link * Math.trunc(Number(ev.n) || 2)); break;
        case 'hustle': case 'ambush': case 'negated': case 'promote': case 'awaken': case 'heist':
            if (mine) add(t, ev.type, G[ev.type]);
            break;
        case 'clash':
            if (!mine) break;
            add(t, 'clash', G.clash);
            if (Number(ev.def) > 0 && Number(ev.att) >= Number(ev.def) * 2 && (ev.vs === 'ATK' || ev.vs === 'DEF')) add(t, 'overkill', G.overkill);
            break;
        case 'ko':
            if (!mine) {
                t.kos += 1;
                add(t, 'ko', G.ko + G.ko_more * (t.kos - 1));
            } else set(t, t.points - G.lost);
            break;
        case 'leader_down': if (!mine) add(t, 'leader_down', G.leader_down); break;
        case 'damage': if (!mine) add(t, 'damage', Math.min(G.damage_max, Math.max(G.damage_min, (Number(ev.amount) || 0) / G.damage_per))); break;
    }
}

/** What a finished match's best rank is worth: { letter, karat }, or null if nobody noticed. scale: a CPU match's share. */
function result(t, scale = 1) {
    if (!t || !t.best) return null;
    const r = RANKS[t.best];
    return { letter: r.letter, karat: Math.round(r.karat * scale) };
}

/** Pays and counts it → { letter, karat } (what was paid), or null. scale 0: counted, not paid. */
async function settle(playerId, t, scale = 1) {
    const got = result(t, scale);
    if (!playerId || !got) return null;
    const { pool } = require('../db/pool');
    const { bump } = require('./counters');
    const { incrementDailyQuest } = require('../routes/quests');
    if (got.karat > 0) await pool.query('UPDATE players SET karat = karat + $1 WHERE id = $2', [got.karat, playerId]);
    if (t.best >= A) {
        await bump(pool, playerId, 'hype_a');
        await incrementDailyQuest(playerId, 'daily_hype', 1);
    }
    if (t.best >= S) await bump(pool, playerId, 'hype_s');
    return got;
}

module.exports = { tracker, track, result, settle, RANKS };
