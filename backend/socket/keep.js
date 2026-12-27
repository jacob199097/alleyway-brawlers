'use strict';

/**
 * Matches through a restart of the server, and results that wait for a player who was away. Used by every kind of match
 * (onlineMatch.js, ffaMatch.js, coopMatch.js).
 *
 * The server is restarted for every update. As it stops (server.js, SIGTERM) each service freezes: no more moves, and every match in
 * play is written down (table live_matches) as what it takes to play it again: the decks, the seed, the rules and every move so far,
 * the same as a replay. As it starts again they're played back in, before anybody can connect. The players' games reconnect by
 * themselves within seconds, ask for their match (…:resync) and go on where they were.
 *   A match that doesn't come out exactly as it was (the update changed a card or a rule in it) can't go on: it's called off, and
 * counts for nobody. So is one that none of its players comes back to in BACK_SECS. If only one of them does, the usual rule holds: the
 * other one loses, or, on a phone with the game minimized, has their moves played for them (away.js).
 */

const { createHash } = require('crypto');

const BACK_SECS = 90;                     // how long a match waits for its players after a restart
const FRESH_MS = 10 * 60 * 1000;          // a match written down longer ago than this is let go (the server was down for long)
const RESULT_MS = 30 * 60 * 1000;         // how long a result waits for a player who wasn't there to see it
const OUT = '_out';                       // in a match's moves: a player who left it (DuelState.concede), not one of their actions

/** What a seat is made of that can't be worked out again by playing the match. */
const SEAT = ['playerId', 'bot', 'level', 'ghost', 'raid', 'stars', 'setup', 'profile', 'vets', 'vetXp', 'vetKos', 'anim', 'covers',
    'contractRow', 'rivalry', 'idle', 'emotes', 'lastEmote', 'settled', 'watching'];

// (away: a phone with the game minimized, away.js: it can't come back by itself, so its moves go on being played for it once the match does)
const seatToKeep = (s, socket) => ({ away: !!s.away || !!socket?.data?.background, ...Object.fromEntries(SEAT.filter(k => s[k] !== undefined).map(k => [k, s[k]])), ...(s.contract ? { contractDone: !!s.contract.done } : {}) });

/** The board in a few letters: the same after playing a match back as when it was written down, or it isn't the same match. */
function fingerprint(state, viewFor) {
    const seats = state.ffa ? state.seats : ['player', 'opponent'];
    return createHash('sha1').update(JSON.stringify([state.winner, seats.map(s => viewFor(state, s))])).digest('hex');
}

/** A match's record played back into `match.state`, telling `count` of each move's events as they were told the first time. */
function playBack(match, DuelState, count) {
    const rec = match.record;
    match.state = new DuelState(structuredClone(rec.decks), structuredClone(rec.hideouts), structuredClone(rec.leaders), rec.first, rec.seed, structuredClone(rec.rules || {}));
    match.state.start();
    count(match, match.state.takeEvents());
    for (const [seat, action] of rec.actions) {
        if (action.kind === OUT) match.state.concede(seat, action.reason);
        else if (!match.state.doAction(seat, structuredClone(action))) throw new Error('a move in it is no longer allowed');
        count(match, match.state.takeEvents());
    }
}

/** Results by player, for whoever wasn't there: handed over when their game asks for that match (…:resync {matchId}). */
function missedResults() {
    const kept = new Map();   // playerId → { matchId, data, until }
    return {
        add(playerId, data) {
            const now = Date.now();
            if (kept.size > 500) for (const [id, r] of kept) if (r.until < now) kept.delete(id);
            kept.set(playerId, { matchId: data.matchId, data: { ...data, late: true }, until: now + RESULT_MS });
        },
        take(playerId, matchId) {
            const r = kept.get(playerId);
            if (!r || r.matchId !== matchId || r.until < Date.now()) return null;
            kept.delete(playerId);
            return r.data;
        },
    };
}

/** The server is stopping: every match written down. services: { online, ffa, coop }. → how many */
async function save(pool, services) {
    const rows = [], ends = [];
    for (const [kind, service] of Object.entries(services)) {
        const { matches, ending } = service.freeze();
        for (const m of matches) rows.push([m.id, kind, JSON.stringify(m)]);
        ends.push(...ending);
    }
    for (const row of rows) {
        await pool.query('INSERT INTO live_matches (id, kind, data) VALUES ($1, $2, $3) ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data, saved_at = NOW()', row);
    }
    await Promise.allSettled(ends);   // (matches that were just paying out: let them finish)
    return rows.length;
}

/** The server is starting: back they come. Each is taken out of the table as it's read, so it can only come back once. */
async function restore(pool, services, log = console) {
    const { rows } = await pool.query('DELETE FROM live_matches RETURNING kind, data, saved_at');
    if (!rows.length) return { back: 0, lost: 0 };
    const total = { back: 0, lost: 0 };
    for (const [kind, service] of Object.entries(services)) {
        const kept = rows.filter(r => r.kind === kind);
        const fresh = kept.filter(r => Date.now() - new Date(r.saved_at).getTime() < FRESH_MS);
        const { back, lost } = await service.thaw(fresh.map(r => r.data));
        total.back += back;
        total.lost += lost + kept.length - fresh.length;
    }
    log.log(`[Server] Matches from before the restart: ${total.back} carried on${total.lost ? `, ${total.lost} called off` : ''}.`);
    return total;
}

module.exports = { save, restore, missedResults, playBack, fingerprint, seatToKeep, BACK_SECS, OUT };
