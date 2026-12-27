'use strict';

/**
 * WHAT'S ON: the times of the year (winter, Halloween: godot/data/holidays.json has their dates) and the season, as events.
 * Everything in them is data the game reads too (godot/data/events.json); this decides and pays.
 *
 *   A time of the year   a gift a day (UTC), whichever days they come: none is lost by missing one. Quests, counted from the
 *                        day the player first saw the event. A prize for all of them.
 *   A season             a track: every `step` XP won in the season is a reward, for everyone, Ranked or not. The first season
 *                        counts all the XP an account has; later ones what's won from the first visit after they started.
 *
 * A player's part in one is a player_events row ('winter:2026', 'season:0'), made the first time they're shown it. Titles, card
 * backs and free covers (tokens: economy/variants.js) aren't stored: they're what the row says they took, so they're theirs for
 * good. When a season ends, whatever was reached and not taken is paid (settleSeason, from economy/seasons.js endSeason), and when a
 * time of the year is over, the quests and the prize that were won and not taken (settleOver, from server.js).
 * Whoever pays locks the player first, then their row here: always in that order.
 */

const fs = require('fs');
const path = require('path');
const holiday = require('../utils/holiday');

const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/events.json'), 'utf8'));
const TODAY = "(now() AT TIME ZONE 'UTC')::date";
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const db = () => require('../db/pool').pool;

const secondsToTomorrow = (now = Date.now()) => Math.ceil(((Math.floor(now / 86400000) + 1) * 86400000 - now) / 1000);

/** What a season's track has: its own title, card back and cover where the data says "season" ({} for what it hasn't). */
function trackOf(season) {
    const own = DATA.seasons[season] || DATA.seasons['*'];
    return DATA.track.map((r) => {
        const out = {};
        for (const [k, v] of Object.entries(r)) {
            if (v !== 'season') out[k] = v;
            else if (own[k]) out[k] = own[k];
            else if (!Object.keys(r).some((x) => x !== k)) out.dust = 150;   // (a season with none of its own yet)
        }
        return out;
    });
}

/** The events on now: [{key, id, kind: 'holiday' | 'season', ends (unix seconds, or null), about (its data)}]. */
async function on(client = db()) {
    const out = [];
    const h = holiday.current();
    if (h && DATA.holidays[h.id]) out.push({ key: `${h.id}:${h.year}`, id: h.id, kind: 'holiday', ends: h.until, about: DATA.holidays[h.id] });
    const s = await require('./seasons').current(client);
    if (s) {
        const card = (await import('../../shared/seasons.js')).seasonPrize(s.id)[0] || null;   // (what Kingpins and Legends win)
        out.push({ key: `season:${s.id}`, id: String(s.id), kind: 'season', name: s.name, card, ends: s.ends_at ? Math.floor(new Date(s.ends_at).getTime() / 1000) : null,
            about: DATA.seasons[s.id] || DATA.seasons['*'] });
    }
    return out;
}

/** A player's counts that quests and tracks go by (player_counters, and what the account itself says). */
async function stats(client, playerId) {
    const { rows: [p] } = await client.query('SELECT wins, losses, draws, xp FROM players WHERE id = $1', [playerId]);
    if (!p) return null;
    const { rows } = await client.query('SELECT key, value FROM player_counters WHERE player_id = $1', [playerId]);
    return { ...Object.fromEntries(rows.map((r) => [r.key, Number(r.value)])), wins: p.wins, matches: p.wins + p.losses + p.draws, xp: Number(p.xp) || 0 };
}

/** What an event counts from: only the counts it needs. */
function baseOf(event, now) {
    if (event.kind === 'season') return { xp: event.id === '0' ? 0 : now.xp || 0 };
    return Object.fromEntries((event.about.quests || []).map((q) => [q.stat, now[q.stat] || 0]));
}

/** The player's row for an event, made if it's their first time. */
async function rowOf(client, playerId, event, now, lock = false) {
    await client.query('INSERT INTO player_events (player_id, event, base) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING',
        [playerId, event.key, JSON.stringify(baseOf(event, now))]);
    const { rows: [r] } = await client.query(
        `SELECT base, gifts, gift_on = ${TODAY} AS today, taken FROM player_events WHERE player_id = $1 AND event = $2${lock ? ' FOR UPDATE' : ''}`, [playerId, event.key]);
    return r;
}

/** An event as the game shows it, with where the player is in it. */
function view(event, row, now) {
    const { key, id, kind, ends, about } = event;
    if (kind === 'season') {
        const xp = Math.max(0, (now.xp || 0) - (row.base.xp || 0));
        const track = trackOf(id).map((reward, i) => ({ reward, reached: xp >= (i + 1) * DATA.step, claimed: row.taken.includes(`t${i + 1}`) }));
        return { key, id, kind, name: event.name, card: event.card || null, ends, xp, step: DATA.step, track, waiting: track.filter((t) => t.reached && !t.claimed).length };
    }
    const quests = (about.quests || []).map((q) => ({ id: q.id, label: q.label, target: q.target, reward: q.reward,
        progress: Math.min(q.target, Math.max(0, (now[q.stat] || 0) - (row.base[q.stat] || 0))), claimed: row.taken.includes(q.id) }));
    const gifts = { list: about.gifts || [], taken: row.gifts, waiting: !row.today && row.gifts < (about.gifts || []).length, next_in: secondsToTomorrow() };
    const prize = { reward: about.prize || {}, ready: quests.length > 0 && quests.every((q) => q.progress >= q.target), claimed: row.taken.includes('prize') };
    return { key, id, kind, ends, gifts, quests, prize,
        waiting: Number(gifts.waiting) + quests.filter((q) => q.progress >= q.target && !q.claimed).length + Number(prize.ready && !prize.claimed) };
}

/** GET /api/events: everything that's on, the holiday first. */
async function overview(playerId) {
    const now = await stats(db(), playerId);
    if (!now) return null;
    const out = [];
    for (const e of await on()) out.push(view(e, await rowOf(db(), playerId, e, now), now));
    return out;
}

/** Pays the part of a reward that's counted. (Titles, backs and covers come from the row itself.) */
async function pay(client, playerId, r) {
    const { rows: [p] } = await client.query(
        `UPDATE players SET karat = karat + $2, dust = dust + $3, contraband = contraband + $4, free_packs = free_packs + $5 WHERE id = $1
         RETURNING karat, dust, contraband, free_packs`, [playerId, r.karat || 0, r.dust || 0, r.contraband || 0, r.packs || 0]);
    return p;
}

/** A few rewards, said: "350 Karat, a pack and the title Alpha Brawler". */
function inWords(rewards) {
    const s = sum(rewards), covers = {}, out = [];
    if (s.karat) out.push(`${s.karat} Karat`);
    if (s.dust) out.push(`${s.dust} Dust`);
    if (s.contraband) out.push(`${s.contraband} Contraband`);
    if (s.packs) out.push(s.packs === 1 ? 'a free pack' : `${s.packs} free packs`);
    for (const r of rewards) {
        if (r.cover) covers[r.cover] = (covers[r.cover] || 0) + 1;
        if (r.back) out.push('a card back');
        if (r.title) out.push(`the title ${r.title}`);
    }
    const { STYLES } = require('./variants');
    for (const [id, n] of Object.entries(covers)) out.push(`${n === 1 ? 'a free' : `${n} free`} ${STYLES[id]?.name || id} cover${n === 1 ? '' : 's'}`);
    return out.length > 1 ? `${out.slice(0, -1).join(', ')} and ${out.at(-1)}` : out[0] || '';
}

const sum = (rewards) => rewards.reduce((a, r) => ({ karat: a.karat + (r.karat || 0), dust: a.dust + (r.dust || 0),
    contraband: a.contraband + (r.contraband || 0), packs: a.packs + (r.packs || 0) }), { karat: 0, dust: 0, contraband: 0, packs: 0 });

/**
 * Takes something from an event. what: 'gift' (today's), 'prize', a quest's id, 't5' (a step of the track) or 'track' (all that's
 * reached). → { rewards: [...], event (as it is now), karat, dust, contraband, free_packs } or { error }
 */
async function claim(playerId, key, what) {
    const event = (await on()).find((e) => e.key === key);
    if (!event) return { error: "That's over." };
    const client = await db().connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        const now = await stats(client, playerId);
        const row = now && await rowOf(client, playerId, event, now, true);
        if (!row) { await client.query('ROLLBACK'); return { error: 'Player not found.' }; }
        const v = view(event, row, now);
        let rewards = [], taken = [], error = '';
        if (event.kind === 'season') {
            const wanted = v.track.map((t, i) => ({ ...t, id: `t${i + 1}` })).filter((t) => what === 'track' || t.id === what);
            const ready = wanted.filter((t) => t.reached && !t.claimed);
            error = !wanted.length ? "There's no such reward." : ready.length ? '' : wanted.every((t) => t.claimed) ? "You've taken that already." : 'Not yet: keep playing.';
            rewards = ready.map((t) => t.reward);
            taken = ready.map((t) => t.id);
        } else if (what === 'gift') {
            error = v.gifts.waiting ? '' : v.gifts.taken >= v.gifts.list.length ? "You've opened them all." : "You've opened today's. Come back tomorrow!";
            rewards = [v.gifts.list[v.gifts.taken]];
        } else if (what === 'prize') {
            error = v.prize.claimed ? "You've taken that already." : v.prize.ready ? '' : 'Finish every job first.';
            rewards = [v.prize.reward];
            taken = ['prize'];
        } else {
            const q = v.quests.find((x) => x.id === what);
            error = !q ? 'Unknown quest.' : q.claimed ? "You've taken that already." : q.progress >= q.target ? '' : 'Quest not yet complete.';
            rewards = q ? [q.reward] : [];
            taken = [what];
        }
        if (error) { await client.query('ROLLBACK'); return { error }; }
        if (what === 'gift') await client.query(`UPDATE player_events SET gifts = gifts + 1, gift_on = ${TODAY} WHERE player_id = $1 AND event = $2`, [playerId, key]);
        else await client.query('UPDATE player_events SET taken = taken || $3::text[] WHERE player_id = $1 AND event = $2', [playerId, key, taken]);
        const paid = await pay(client, playerId, sum(rewards));
        const after = view(event, await rowOf(client, playerId, event, now), now);
        await client.query('COMMIT');
        return { rewards, event: after, ...paid };
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        throw err;
    } finally {
        client.release();
    }
}

/** Every reward a row says its player has taken: [{at (what it was for), reward}]. */
function takenFrom(key, row) {
    const [id, no] = key.split(':');
    if (id === 'season') {
        const track = trackOf(no);
        return row.taken.filter((t) => /^t\d+$/.test(t) && track[Number(t.slice(1)) - 1]).map((t) => ({ at: t, reward: track[Number(t.slice(1)) - 1] }));
    }
    const about = DATA.holidays[id];
    if (!about) return [];
    const out = (about.gifts || []).slice(0, row.gifts).map((reward, i) => ({ at: `g${i + 1}`, reward }));
    for (const q of about.quests || []) if (row.taken.includes(q.id)) out.push({ at: q.id, reward: q.reward });
    if (row.taken.includes('prize')) out.push({ at: 'prize', reward: about.prize || {} });
    return out;
}

/** What a player has to wear from events: {titles: [{id, text}], backs: [id], covers: [{source, style, clan, name}]} (covers: free ones, used or not). */
async function earned(playerId, client = db()) {
    const { rows } = await client.query('SELECT event, gifts, taken FROM player_events WHERE player_id = $1 ORDER BY begun_at', [playerId]);
    const titles = new Map(), backs = new Set(), covers = [];
    for (const r of rows) {
        const [id, no] = r.event.split(':');
        const name = id === 'season' ? `Season ${no}` : DATA.holidays[id]?.name || id;
        for (const { at, reward } of takenFrom(r.event, r)) {
            if (reward.title) titles.set(titleId(r.event), reward.title);
            if (reward.back) backs.add(reward.back);
            if (reward.cover) covers.push({ source: `token:event:${r.event}:${at}`, style: reward.cover, clan: null, name });
        }
    }
    return { titles: [...titles].map(([id, text]) => ({ id, text })), backs: [...backs], covers };
}

/** A title's id (players.title): 'event:winter', the same every year, or 'event:season:0'. */
const titleId = (key) => (key.startsWith('season:') ? `event:${key}` : `event:${key.split(':')[0]}`);

/** The words of an event's title by its id, or null. */
function titleText(id) {
    const at = String(id || '').replace(/^event:/, '');
    if (at.startsWith('season:')) return DATA.seasons[at.slice(7)]?.title || null;
    return DATA.holidays[at]?.prize?.title || null;
}

/** The covers events give, for the cover picker: [{style, clan, name, desc}]. A season's only while it runs: it doesn't come back. */
async function ways(client = db()) {
    const out = [];
    for (const [id, h] of Object.entries(DATA.holidays)) {
        const month = MONTHS[Number(String(holiday.HOLIDAYS[id]?.from || '').slice(0, 2)) - 1];
        if (h.prize?.cover) out.push({ style: h.prize.cover, clan: null, name: month ? `${h.name}, in ${month}` : h.name, desc: `A gift and a prize of ${h.name}, once a year.` });
    }
    const s = await require('./seasons').current(client);
    const own = s && DATA.seasons[s.id];
    if (own?.cover) out.push({ style: own.cover, clan: null, name: `Season ${s.id}'s track`, desc: `On Season ${s.id}'s track, that season only.` });
    return out;
}

/** The season's over: everything on its track that was reached and never taken is paid. Inside endSeason's transaction. → how many players */
async function settleSeason(client, season) {
    const key = `season:${season}`, track = trackOf(season);
    await client.query('SELECT id FROM players WHERE id IN (SELECT player_id FROM player_events WHERE event = $1) ORDER BY id FOR UPDATE', [key]);   // (nobody claims meanwhile)
    const { rows } = await client.query(
        `SELECT e.player_id, e.taken, GREATEST(0, p.xp - COALESCE((e.base->>'xp')::int, 0))::int AS xp
           FROM player_events e JOIN players p ON p.id = e.player_id WHERE e.event = $1`, [key]);
    let n = 0;
    for (const r of rows) {
        const due = track.map((reward, i) => ({ reward, id: `t${i + 1}` })).filter((t, i) => r.xp >= (i + 1) * DATA.step && !r.taken.includes(t.id));
        if (!due.length) continue;
        await client.query('UPDATE player_events SET taken = taken || $3::text[] WHERE player_id = $1 AND event = $2', [r.player_id, key, due.map((t) => t.id)]);
        await pay(client, r.player_id, sum(due.map((t) => t.reward)));
        await client.query(`INSERT INTO player_mail (player_id, sender, subject, body) VALUES ($1, 'AlleyWay Brawlers', $2, $3)`, [r.player_id,
            `What you'd left on Season ${season}'s track`,
            `The season's over. You'd reached ${due.length === 1 ? 'a reward' : `${due.length} rewards`} on its track and not taken ${due.length === 1 ? 'it' : 'them'} yet, so here ${due.length === 1 ? 'it is' : 'they are'}: ${inWords(due.map((t) => t.reward))}.`]);
        n++;
    }
    return n;
}

let looked = { on: null, next: 0 };   // (which time of the year was on when settleOver last looked, and when the next of the players' is over: nothing to do till then)

/**
 * Times of the year that are over: every quest that was done, and the prize, that a player never took is paid, with a letter. Each
 * player's row is settled once ('over' among what they took). Called every half a minute, and when the server starts. → how many players
 */
async function settleOver(now = new Date()) {
    const h = holiday.current(now), at = h ? `${h.id}:${h.year}` : '';
    if (at === looked.on && now.getTime() < looked.next) return 0;
    const { rows } = await db().query(
        `SELECT player_id, event FROM player_events WHERE event NOT LIKE 'season:%' AND event <> $1 AND NOT 'over' = ANY(taken)`, [at]);
    let n = 0, next = Infinity;
    for (const { player_id: playerId, event: key } of rows) {
        const [id, year] = key.split(':'), about = DATA.holidays[id], end = holiday.endOf(id, year);
        if (!about || !end) continue;
        if (end > now.getTime()) { next = Math.min(next, end); continue; }
        try {
            if (await settleOne(playerId, { key, id, kind: 'holiday', ends: null, about })) n++;
        } catch (err) {   // (the others are still paid; this one's tried again in an hour)
            console.error(`[Events] settling ${key}:`, err.message);
            next = Math.min(next, now.getTime() + 3600000);
        }
    }
    looked = { on: at, next };
    if (n) console.log(`[Events] ${n} players were paid what they'd left`);
    return n;
}

/** One player's part in a time of the year that's over. → whether there was something to pay */
async function settleOne(playerId, event) {
    const client = await db().connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        const now = await stats(client, playerId);
        const row = now && await rowOf(client, playerId, event, now, true);
        if (!row || row.taken.includes('over')) { await client.query('ROLLBACK'); return false; }
        const v = view(event, row, now);
        const due = v.quests.filter((q) => q.progress >= q.target && !q.claimed).map((q) => ({ id: q.id, reward: q.reward }));
        if (v.prize.ready && !v.prize.claimed) due.push({ id: 'prize', reward: v.prize.reward });
        await client.query('UPDATE player_events SET taken = taken || $3::text[] WHERE player_id = $1 AND event = $2', [playerId, event.key, [...due.map((d) => d.id), 'over']]);
        if (due.length) {
            const it = due.length === 1;
            await pay(client, playerId, sum(due.map((d) => d.reward)));
            await client.query(`INSERT INTO player_mail (player_id, sender, subject, body) VALUES ($1, 'AlleyWay Brawlers', $2, $3)`, [playerId,
                `What you'd left at ${event.about.name}`,
                `${event.about.name} is over for this year. You'd earned ${it ? 'a reward' : `${due.length} rewards`} and not taken ${it ? 'it' : 'them'} yet, so here ${it ? 'it is' : 'they are'}: ${inWords(due.map((d) => d.reward))}.`]);
        }
        await client.query('COMMIT');
        return due.length > 0;
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        throw err;
    } finally {
        client.release();
    }
}

module.exports = { DATA, trackOf, on, overview, claim, earned, titleText, ways, settleSeason, settleOver, view };
