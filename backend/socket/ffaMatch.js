'use strict';

/**
 * FREE-FOR-ALL: 4 players, every one for themselves (server-authoritative, like onlineMatch.js).
 * The rules are the shared engine with seats p1..p4 (shared/duel/DuelState.js: every opponent is an
 * enemy, the last one standing wins).
 *
 * Lobby: players who queue (ffa:queue) go into the open lobby (up to 4), whose LOBBY_SECS timer starts
 * when it opens. Each readies up (ffa:ready). With 4 in and all ready it starts at once; otherwise when
 * the timer runs out: players who aren't ready drop out, and CPUs take the empty seats (always 4 players).
 * A lobby nobody is ready in closes.
 *
 * Match: each player sees it from their own seat: theirs is "player", the others "foe1".."foe3" in
 * turn order after them (the view's \`seats\` lists them all in turn order). Actions name opponents the
 * same way (attack.foe, a "choose an opponent" answer); they're translated back here. A player who
 * goes out is told their place and rewards straight away (ffa:out) and may watch the rest or leave
 * (ffa:quit). Conceding, being away too long or disconnected puts a player out; the game goes on.
 *
 *   client → server  ffa:queue, ffa:ready {ready}, ffa:leave (the lobby), ffa:action {matchId, action},
 *                    ffa:concede {matchId}, ffa:quit (stop watching after going out), ffa:resync {matchId?}
 *   server → client  ffa:lobby {lobbyId, secs, players: [{username, level, avatar_url, title, ready, you}], max},
 *                    ffa:left {reason}, ffa:error {message},
 *                    ffa:start {matchId, resync, arena, players: {player: profile, foe1: ...}, view, clock},
 *                    ffa:update {matchId, events, view, clock, away},
 *                    ffa:out {matchId, place, players, rewards, achievements},
 *                    ffa:over {matchId, place, places: {player: 1, foe1: 3, ...}, rewards, achievements, late},
 *                    ffa:none {matchId, calledOff} (no match to come back to; late, calledOff: keep.js)
 * Rewards by place (economy/postMatch.js resolveFfaMatch): 1st a win, 2nd between a win and a loss,
 * the rest a loss.
 */

const { randomUUID } = require('crypto');
const { awayNotGone } = require('./away');
const keep = require('./keep');   // (matches through a restart, and results for whoever was away)
const { viewFor, filterEvent, statsFilter } = require('./onlineMatch');

const LOBBY_SECS   = 60;
const MAX_PLAYERS  = 4;
const MIN_PLAYERS  = 3;   // (the rules' fewest for a free-for-all: fillTo can't go lower)
// Where a free-for-all is fought: any 1v1 arena (godot/data/arenas.json) or the FFA's own Crossroads
const ARENAS = (() => {
    try { return [...JSON.parse(require('fs').readFileSync(require('path').join(__dirname, '../../godot/data/arenas.json'), 'utf8')).map(a => String(a.id)), 'crossroads']; }
    catch { return ['crossroads']; }
})();
const { arenaBonus } = require('../utils/arenas');   // (an arena's effect, as in Casual)
const { weatherPlan } = require('../utils/weather');   // (and its weather)
const TURN_SECS    = 90;
const AWAY_SECS    = 15;
const AFK_FORFEIT  = 8;
const RECONNECT_SECS = 60;
const BOT_MOVE_MS  = 350;
const BOT_EVENT_MS = 140;   // and this much more for each event its last move made (the players' screens animate them)
const BOT_MAX_MS   = 3000;
const SEATS = ['p1', 'p2', 'p3', 'p4'];

const engine = import('../../shared/duel/DuelState.js');
const cpu = import('../../shared/duel/DuelAI.js');
const cpuDecks = import('../../shared/cpuDecks.js');

// ── Perspective ─────────────────────────────────────────────────────────────

/** Seat → what \`viewer\` calls it: their own is "player", then foe1, foe2, ... in turn order. */
function namesFor(seats, viewer) {
    const i = seats.indexOf(viewer);
    const out = {};
    seats.forEach((s, k) => {
        const d = (k - i + seats.length) % seats.length;
        out[s] = d === 0 ? 'player' : `foe${d}`;
    });
    return out;
}

/** Deep copy with every seat name (values and keys) renamed. */
function rename(v, names) {
    if (typeof v === 'string') return names[v] ?? v;
    if (Array.isArray(v)) return v.map(x => rename(x, names));
    if (v && typeof v === 'object') {
        const out = {};
        for (const [k, val] of Object.entries(v)) out[names[k] ?? k] = rename(val, names);
        return out;
    }
    return v;
}

/** An action as \`seat\` named things → the engine's seat names. */
function actionFrom(action, seats, seat) {
    const back = Object.fromEntries(Object.entries(namesFor(seats, seat)).map(([s, n]) => [n, s]));
    const a = { ...action };
    if (typeof a.foe === 'string') a.foe = back[a.foe] ?? a.foe;
    if (typeof a.option === 'string' && back[a.option]) a.option = back[a.option];
    return a;
}

function shuffle(a) {
    for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
}

/**
 * @param {object} deps
 * @param {(playerId) => Promise<{deck, hideout, leader, deckId}|{error}>} deps.loadSetup
 * @param {(playerId) => Promise<object>} deps.loadProfile
 * @param {(playerId) => boolean} [deps.isBusyElsewhere]  in a 1v1 match or about to start one
 * @param {(playerId) => void} [deps.leaveOtherQueue]     take them out of the 1v1 queue
 * @param {(args) => Promise<object>} [deps.resolveFfa]   {playerId, place, humans} → rewards
 * @param {(m) => Promise<Array>} [deps.recordMatch]  achievements and clan mastery
 * @param {(deckId, outcome) => Promise} [deps.recordDeck]
 * @param {(playerId, questId, amount) => Promise} [deps.incrementDailyQuest]
 * @param {(playerId) => Promise} [deps.recordDailyWin]
 * @param {number} [deps.backSecs]  how long a match waits after a restart (tests)
 * @param {number} [deps.lobbySecs] [deps.turnSecs] [deps.awaySecs] [deps.reconnectSecs] [deps.botMoveMs] [deps.botEventMs]  (tests)
 * @param {number} [deps.fillTo]  CPUs fill the seats up to this many players (default 4; tests: 3)
 */
function createFfaService(io, deps) {
    const sockets = new Map();
    let lobby = null;                 // the open lobby: {id, players: [{entry, ready}], endsAt, timer}
    const inLobby = new Map();        // playerId → lobby
    const byPlayer = new Map();       // playerId → match (until they leave it)
    const matches = new Map();
    const missed = keep.missedResults();
    const calledOff = new Map();      // playerId → the id of a match of theirs a restart ended
    const ending = new Set();         // results being paid out: { ids, done }
    let frozen = false;               // the server is stopping: nothing moves any more
    const emitTo = (id, ev, data) => sockets.get(id)?.emit(ev, data);
    const busy = (id) => inLobby.has(id) || byPlayer.has(id);
    const secs = (k, d) => deps[k] ?? d;

    async function prepare(playerId) {
        const [setup, profile] = await Promise.all([deps.loadSetup(playerId), deps.loadProfile(playerId)]);
        if (setup.error) throw new Error(setup.error);
        return { playerId, setup, profile };
    }

    function profileOf(e) {
        const p = e.profile || {};
        return { username: p.username, level: p.level, avatar_url: p.avatar_url, banner: p.banner || null, chosen_clan: p.chosen_clan || null, title: p.title || null,
            card_back: p.card_back || null, cpu: !!e.bot, border_tier: p.border_tier || null };
    }

    // ── Lobby ──
    function lobbyNews(l) {
        const left = Math.max(0, Math.round((l.endsAt - Date.now()) / 1000));
        for (const p of l.players) {
            emitTo(p.entry.playerId, 'ffa:lobby', {
                lobbyId: l.id, secs: left, max: MAX_PLAYERS,
                players: l.players.map(q => ({ ...profileOf(q.entry), ready: q.ready, you: q === p })),
            });
        }
    }

    function openLobby() {
        const l = { id: randomUUID(), players: [], endsAt: Date.now() + secs('lobbySecs', LOBBY_SECS) * 1000, timer: null, over: false };
        l.timer = setTimeout(() => lobbyTimeUp(l), secs('lobbySecs', LOBBY_SECS) * 1000);
        return l;
    }

    function leaveLobby(playerId, reason = '') {
        const l = inLobby.get(playerId);
        if (!l) return;
        inLobby.delete(playerId);
        l.players = l.players.filter(p => p.entry.playerId !== playerId);
        if (reason) emitTo(playerId, 'ffa:left', { reason });
        if (!l.players.length) closeLobby(l);
        else lobbyNews(l);
    }

    function closeLobby(l) {
        l.over = true;
        clearTimeout(l.timer);
        if (lobby === l) lobby = null;
    }

    function lobbyTimeUp(l) {
        if (l.over) return;
        for (const p of l.players.filter(q => !q.ready)) leaveLobby(p.entry.playerId, 'You weren\'t ready in time.');
        if (l.over || !l.players.length) return closeLobby(l);
        startFromLobby(l).catch(err => console.error('[FFA] Start failed:', err));
    }

    async function startFromLobby(l) {
        closeLobby(l);
        const entries = l.players.map(p => p.entry);
        for (const e of entries) inLobby.delete(e.playerId);
        const { randomCpuClan } = await cpu;
        const { cpuDeck } = await cpuDecks;
        let n = 0;
        while (entries.length < Math.min(MAX_PLAYERS, Math.max(MIN_PLAYERS, deps.fillTo ?? MAX_PLAYERS))) {
            n += 1;
            entries.push({ playerId: `cpu:${randomUUID()}`, bot: true, level: 'normal', setup: cpuDeck(randomCpuClan()),
                profile: { username: `CPU ${n}`, level: 1, avatar_url: 'cpu' } });
        }
        await startMatch(shuffle(entries));
    }

    // ── Match ──
    async function startMatch(entries) {
        const { DuelState } = await engine;
        if (frozen) return;
        const seats = SEATS.slice(0, entries.length);
        const decks = {}, hideouts = {}, leaders = {};
        seats.forEach((s, i) => {
            decks[s] = entries[i].setup.deck;
            hideouts[s] = entries[i].setup.hideout;
            leaders[s] = entries[i].setup.leader;
        });
        const first = seats[Math.floor(Math.random() * seats.length)];
        const seed = 1 + Math.floor(Math.random() * 2147483646);
        const arena = deps.arena || ARENAS[Math.floor(Math.random() * ARENAS.length)];   // (deps.arena: tests pick)
        const edge = arenaBonus(arena, 'ffa');
        const rules = { ...(edge ? { arena_bonus: edge } : {}), weather: weatherPlan(arena, 'ffa') };
        const state = new DuelState(decks, hideouts, leaders, first, seed, rules);
        const match = { id: randomUUID(), mode: 'ffa', state, seats: {}, over: false, timer: null, startedAt: Date.now(),
            arena,
            humans: entries.filter(e => !e.bot).length,
            record: structuredClone({ decks, hideouts, leaders, first, seed, rules, actions: [] }) };   // (to play it back after a restart: keep.js)
        seats.forEach((s, i) => { match.seats[s] = newSeat(s, entries[i]); });
        matches.set(match.id, match);
        for (const e of entries) if (!e.bot) byPlayer.set(e.playerId, match);
        state.start();
        const events = state.takeEvents();
        for (const s of seats) if (!match.seats[s].bot) sendStart(match, s, false);
        broadcast(match, events);
        console.log(`[FFA] ${entries.map(e => e.profile.username).join(' vs ')} — ${match.id}`);
    }

    /** A player's (or CPU's) side of a match, with nothing counted yet. */
    const newSeat = (seat, e) => ({ settled: null, watching: !e.bot, ...e, seat, connected: true, grace: null, idle: 0, kos: 0, promotes: 0, awakens: 0,
        cardsPlayed: 0 });

    const seatOf = (match, playerId) => Object.keys(match.seats).find(s => match.seats[s].playerId === playerId);
    const toAct = (st) => (st.pending && st.pending.side ? st.pending.side : st.active);

    function viewOf(match, seat) {
        const st = match.state;
        return rename(viewFor(st, seat), namesFor(st.seats, seat));
    }

    function playersFor(match, seat) {
        const names = namesFor(match.state.seats, seat);
        return Object.fromEntries(match.state.seats.map(s => [names[s], profileOf(match.seats[s])]));
    }

    /** The other people in a match: a player dropped (or came back), with how long they have. */
    function tellOthers(match, seat, data) {
        for (const [k, o] of Object.entries(match.seats)) {
            if (k !== seat && !o.bot && o.connected) emitTo(o.playerId, 'mp:opponent', data);
        }
    }

    function sendStart(match, seat, resync) {
        emitTo(match.seats[seat].playerId, 'ffa:start', {
            matchId: match.id, mode: 'ffa', resync, arena: match.arena, arenaBonus: match.state.rules.arena_bonus || null, weather: match.state.rules.weather || [], players: playersFor(match, seat), view: viewOf(match, seat),
            clock: Math.max(0, Math.round(((match.clockEnds || Date.now()) - Date.now()) / 1000)) || secs('turnSecs', TURN_SECS),
        });
    }

    /** What a move did, counted (achievements, quests). */
    function count(match, events) {
        const st = match.state;
        for (const ev of events) {
            const s = match.seats[ev.side];
            if (!s) continue;
            if (['summon', 'set', 'hustle'].includes(ev.type)) s.cardsPlayed += 1;
            if (ev.type === 'promote') s.promotes += 1;
            if (ev.type === 'awaken') s.awakens += 1;
        }
        // A KO counts for whoever was attacking at the time (the active player)
        for (const ev of events) if (ev.type === 'ko' && ev.side !== st.active && match.seats[st.active]) match.seats[st.active].kos += 1;
    }

    function broadcast(match, events) {
        const st = match.state;
        match.lastEvents = events.length;
        count(match, events);
        const clock = st.winner ? 0 : armTimer(match);
        const away = !st.winner && match.seats[toAct(st)].idle > 0;
        for (const seat of Object.keys(match.seats)) {
            const s = match.seats[seat];
            if (s.bot || !s.watching) continue;
            const names = namesFor(st.seats, seat);
            emitTo(s.playerId, 'ffa:update', {
                matchId: match.id, clock, away,
                events: rename(events.map(ev => statsFilter(filterEvent(ev, seat), seat)), names),
                view: rename(viewFor(st, seat), names),
            });
        }
        // Players who just went out hear their place (and get their rewards) straight away
        for (const seat of Object.keys(match.seats)) {
            if (st.sides[seat].out && !match.seats[seat].settled && !st.winner) settle(match, seat, 'ffa:out');
        }
        if (st.winner) finish(match);
    }

    function armTimer(match) {
        clearTimeout(match.timer);
        const s = match.seats[toAct(match.state)];
        if (s.bot) {
            // CPUs move at the pace the players' screens can show it
            const wait = Math.min(BOT_MAX_MS, secs('botMoveMs', BOT_MOVE_MS) + secs('botEventMs', BOT_EVENT_MS) * (match.lastEvents || 0));
            match.timer = setTimeout(() => botMove(match), wait);
            match.clockEnds = null;
            return secs('turnSecs', TURN_SECS);
        }
        const t = s.idle > 0 ? secs('awaySecs', AWAY_SECS) : secs('turnSecs', TURN_SECS);
        match.timer = setTimeout(() => autoPlay(match), t * 1000);
        match.clockEnds = Date.now() + t * 1000;
        return t;
    }

    async function botMove(match) {
        const { choose } = await cpu;
        if (match.over || frozen) return;
        const st = match.state;
        const seat = toAct(st);
        if (!match.seats[seat].bot) return armTimer(match);
        const action = choose(st, seat, match.seats[seat].level || 'normal');
        if (!Object.keys(action).length || !move(match, seat, action)) {
            if (!move(match, seat, { kind: 'next' })) return autoPlay(match);
        }
        broadcast(match, st.takeEvents());
    }

    /** A move, if it's allowed, written down (keep.js). */
    function move(match, seat, action) {
        if (!match.state.doAction(seat, action)) return false;
        match.record.actions.push([seat, action]);
        return true;
    }

    /** A player leaves the match, written down as well. */
    function concede(match, seat, reason) {
        match.state.concede(seat, reason);
        match.record.actions.push([seat, { kind: keep.OUT, reason }]);
    }

    function autoPlay(match) {
        if (match.over || frozen) return;
        const st = match.state;
        const p = st.pending;
        const seat = toAct(st);
        const s = match.seats[seat];
        s.idle += 1;
        if (s.idle >= AFK_FORFEIT) {
            concede(match, seat, 'afk');
            return broadcast(match, st.takeEvents());
        }
        let action = { kind: 'next' };
        if (p && p.kind === 'choose') action = { kind: 'choose', option: p.options[0].id };
        else if (p && p.kind === 'discard') action = { kind: 'discard', uid: st.sides[seat].hand[0].uid };
        if (move(match, seat, action)) broadcast(match, st.takeEvents());
        else armTimer(match);
    }

    function act(playerId, matchId, action) {
        if (frozen) return;   // (their game asks for the board again once the server is back)
        const match = byPlayer.get(playerId);
        if (!match || match.id !== matchId || match.over) return emitTo(playerId, 'ffa:error', { message: 'Match not found.' });
        const seat = seatOf(match, playerId);
        if (!action || typeof action !== 'object' || typeof action.kind !== 'string') {
            return emitTo(playerId, 'ffa:error', { message: 'Invalid action.' });
        }
        const ok = move(match, seat, actionFrom(action, match.state.seats, seat));
        if (!ok) {
            emitTo(playerId, 'ffa:error', { message: 'That move is not allowed right now.' });
            return sendStart(match, seat, true);
        }
        match.seats[seat].idle = 0;
        broadcast(match, match.state.takeEvents());
    }

    /** A player's result (once): their place, rewards, achievements; told with \`event\`. */
    function settle(match, seat, event) {
        const s = match.seats[seat];
        if (s.settled) return Promise.resolve(s.settling).then(() => s.settled);   // (one still being paid: wait for it)
        s.settling = payOut(match, seat, event).catch(err => { console.error('[FFA] A result failed:', err); return s.settled; })
            .finally(() => { s.settling = null; });
        return follow([s.playerId], s.settling);
    }

    async function payOut(match, seat, event) {
        const s = match.seats[seat];
        const place = match.state.places[seat] || match.state.sides[seat].out || 0;
        s.settled = { place, rewards: null, achievements: [], mastery: null };
        if (!s.bot) {
            const outcome = place === 1 ? 'win' : 'loss';
            try {
                s.settled.rewards = await deps.resolveFfa?.({ playerId: s.playerId, place, humans: match.humans }) || null;
            } catch (err) {
                console.error('[FFA] Rewards failed:', err.message);
            }
            if (s.setup?.deckId) deps.recordDeck?.(s.setup.deckId, outcome)?.catch?.(() => {});
            if (s.cardsPlayed > 0) deps.incrementDailyQuest?.(s.playerId, 'daily_play_10', Math.min(40, s.cardsPlayed))?.catch?.(() => {});
            if (place === 1) deps.recordDailyWin?.(s.playerId)?.catch?.(() => {});
            const clan = await deckClan(s.setup);
            s.settled.achievements = await deps.recordMatch?.({
                playerId: s.playerId, outcome, mode: match.humans >= 2 ? 'ffa' : 'cpu_ffa', difficulty: null,
                clan, kos: s.kos, promotes: s.promotes, awakens: s.awakens,
                morale: match.state.sides[seat].morale,
            })?.catch?.(() => []) || [];
            s.settled.mastery = await deps.masteryProgress?.(s.playerId, clan, outcome)?.catch?.(() => null) ?? null;
            if (event && s.watching) emitTo(s.playerId, event, resultFor(match, seat));
        }
        return s.settled;
    }

    /** A settled player's result, as their game gets it. */
    function resultFor(match, seat) {
        const { place, rewards, achievements, mastery } = match.seats[seat].settled;
        return { matchId: match.id, place, ...placesFor(match, seat), rewards, achievements, mastery, turns: match.state.turn };
    }

    function placesFor(match, seat) {
        const names = namesFor(match.state.seats, seat);
        const places = {};
        for (const s of match.state.seats) if (match.state.places[s]) places[names[s]] = match.state.places[s];
        return { places, players: playersFor(match, seat) };
    }

    /** Something being paid out: a restart waits for it, and so does a player who comes back. */
    function follow(ids, done) {
        const end = { ids, done };
        ending.add(end);
        done.finally(() => ending.delete(end));
        return done;
    }

    function finish(match) {
        if (match.over || frozen) return;
        match.over = true;
        return follow(Object.values(match.seats).map(s => s.playerId), wrapUp(match).catch(err => console.error('[FFA] A match failed to end:', err)));
    }

    async function wrapUp(match) {
        clearTimeout(match.timer);
        for (const s of Object.values(match.seats)) clearTimeout(s.grace);
        matches.delete(match.id);
        for (const seat of Object.keys(match.seats)) {
            const s = match.seats[seat];
            if (s.bot) continue;
            await settle(match, seat, null);
            if (byPlayer.get(s.playerId) === match) byPlayer.delete(s.playerId);
            if (s.watching) {
                missed.add(s.playerId, resultFor(match, seat));   // (handed over if they weren't there to hear it: ffa:resync)
                emitTo(s.playerId, 'ffa:over', resultFor(match, seat));
            }
        }
        const winner = match.state.winner ? match.seats[match.state.winner] : null;
        console.log(`[FFA] Match ${match.id} over — winner ${winner?.profile?.username ?? 'none'}`);
    }

    function goOut(match, seat, reason) {
        if (match.over || frozen || match.state.sides[seat].out) return;
        concede(match, seat, reason);
        broadcast(match, match.state.takeEvents());
    }

    // ── Restarts of the server (keep.js) ──
    /** A match a restart ended (nobody came back to it, or the update changed something in it): it counts for nobody. */
    function callOff(match) {
        if (match.over) return;
        match.over = true;
        clearTimeout(match.timer);
        matches.delete(match.id);
        for (const s of Object.values(match.seats)) {
            clearTimeout(s.grace);
            if (byPlayer.get(s.playerId) === match) byPlayer.delete(s.playerId);
            if (!s.bot) calledOff.set(s.playerId, match.id);
        }
        console.log(`[FFA] Match ${match.id} called off after a restart`);
    }

    function freeze() {
        frozen = true;
        const out = [];
        for (const match of matches.values()) {
            clearTimeout(match.timer);
            for (const s of Object.values(match.seats)) clearTimeout(s.grace);
            out.push({ id: match.id, mode: match.mode, startedAt: match.startedAt, arena: match.arena, humans: match.humans, record: match.record,
                print: keep.fingerprint(match.state, viewFor),
                seats: Object.fromEntries(Object.entries(match.seats).map(([k, s]) => [k, keep.seatToKeep(s, sockets.get(s.playerId))])) });
        }
        return { matches: out, ending: [...ending].map(e => e.done) };
    }

    /** The matches from before, asleep until one of their players is here again. */
    async function thaw(list) {
        const { DuelState } = await engine;
        const total = { back: 0, lost: 0 };
        for (const kept of list) {
            const { print, seats, ...rest } = kept;
            const match = { ...rest, over: false, timer: null, asleep: true, seats: {} };
            for (const [seat, e] of Object.entries(seats)) match.seats[seat] = newSeat(seat, e);
            matches.set(match.id, match);
            try {
                keep.playBack(match, DuelState, count);
                if (keep.fingerprint(match.state, viewFor) !== print) throw new Error("it doesn't come out the same");
            } catch (err) {
                console.log(`[FFA] Match ${match.id} can't go on: ${err.message}`);
                callOff(match);
                total.lost += 1;
                continue;
            }
            for (const [seat, s] of Object.entries(match.seats)) {
                s.idle = seats[seat].idle || 0;
                if (s.bot || match.state.sides[seat].out) continue;   // (one who's out has their result already)
                byPlayer.set(s.playerId, match);
                s.connected = false;
                s.grace = setTimeout(() => {
                    if (match.asleep) callOff(match);
                    else if (!s.away) goOut(match, seat, 'disconnect');
                }, secs('backSecs', keep.BACK_SECS) * 1000);
            }
            total.back += 1;
        }
        return total;
    }

    // ── Sockets ──
    function register(socket, playerData) {
        const me = playerData.playerId;
        sockets.set(me, socket);

        socket.on('ffa:queue', async () => {
            if (byPlayer.has(me) && !byPlayer.get(me).over) return resync();   // (they're in a match still: back into it)
            if (busy(me) || deps.isBusyElsewhere?.(me)) return socket.emit('ffa:error', { message: 'You are already in a match.' });
            let entry;
            try {
                entry = await prepare(me);
            } catch (err) {
                return socket.emit('ffa:error', { message: err.message || 'Could not load your deck.' });
            }
            if (busy(me)) return;
            deps.leaveOtherQueue?.(me);
            if (!lobby || lobby.over || lobby.players.length >= MAX_PLAYERS) lobby = openLobby();
            const l = lobby;
            l.players.push({ entry, ready: false });
            inLobby.set(me, l);
            if (l.players.length >= MAX_PLAYERS) lobby = null;   // full: the next player opens a new one
            lobbyNews(l);
        });

        socket.on('ffa:ready', ({ ready } = {}) => {
            const l = inLobby.get(me);
            if (!l || l.over) return;
            const p = l.players.find(q => q.entry.playerId === me);
            p.ready = ready !== false;
            if (l.players.length >= MAX_PLAYERS && l.players.every(q => q.ready)) {
                startFromLobby(l).catch(err => console.error('[FFA] Start failed:', err));
            } else {
                lobbyNews(l);
            }
        });

        socket.on('ffa:leave', () => {
            leaveLobby(me);
            socket.emit('ffa:left', { reason: '' });
        });

        socket.on('ffa:action', ({ matchId, action } = {}) => act(me, matchId, action));

        socket.on('ffa:concede', ({ matchId } = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== matchId) return;
            goOut(match, seatOf(match, me), 'concede');
        });

        // Out of the match (or never coming back to watch): stop the updates
        socket.on('ffa:quit', () => {
            const match = byPlayer.get(me);
            if (!match) return;
            const seat = seatOf(match, me);
            match.seats[seat].watching = false;
            if (!match.over && !match.state.sides[seat].out) goOut(match, seat, 'concede');
            byPlayer.delete(me);
        });

        async function resync({ matchId } = {}) {
            const l = inLobby.get(me);
            if (l) return lobbyNews(l);
            const match = byPlayer.get(me);
            if (!match || match.over) {
                for (const e of [...ending]) if (e.ids.includes(me)) await e.done;   // (it may be paying out right now)
                const late = missed.take(me, matchId);
                if (late) return socket.emit('ffa:over', late);
                return socket.emit('ffa:none', { matchId, calledOff: !!matchId && calledOff.get(me) === matchId });
            }
            const seat = seatOf(match, me);
            const s = match.seats[seat];
            if (!s.connected) {
                s.connected = true;
                s.away = false;
                clearTimeout(s.grace);
                tellOthers(match, seat, { status: 'back', name: s.profile?.username || '' });
            }
            s.watching = true;
            if (match.asleep) {   // (the first one back after a restart wakes the match)
                match.asleep = false;
                armTimer(match);
            }
            sendStart(match, seat, true);
            if (s.settled && !s.settling) emitTo(me, 'ffa:out', resultFor(match, seat));   // (out while they were away: their place)
        }
        socket.on('ffa:resync', resync);

        socket.on('disconnect', (reason) => {
            if (sockets.get(me) !== socket) return;
            sockets.delete(me);
            leaveLobby(me);
            const match = byPlayer.get(me);
            if (!match || match.over) return;
            const seat = seatOf(match, me);
            const s = match.seats[seat];
            s.connected = false;
            if (match.state.sides[seat].out) {
                byPlayer.delete(me);
                return;
            }
            if (awayNotGone(reason)) {   // (the game minimized on a phone: its moves go on being played, the away rule decides)
                s.away = true;
                return;
            }
            tellOthers(match, seat, { status: 'disconnected', graceSecs: secs('reconnectSecs', RECONNECT_SECS), name: s.profile?.username || '' });
            s.grace = setTimeout(() => goOut(match, seat, 'disconnect'), secs('reconnectSecs', RECONNECT_SECS) * 1000);
        });
    }

    return { register, isBusy: busy, freeze, thaw, _matches: matches };
}

/** The clan most of a deck's cards belong to (achievements: wins with a clan). */
async function deckClan(setup) {
    const { getCard } = await engine;
    const count = {};
    for (const spec of setup?.deck || []) {
        const clan = getCard(typeof spec === 'object' ? spec.id : spec)?.clan;
        if (clan && clan !== 'neutral') count[clan] = (count[clan] || 0) + 1;   // (Neutral cards aren't a clan)
    }
    return Object.keys(count).sort((a, b) => count[b] - count[a])[0] || null;
}

module.exports = { createFfaService, namesFor, rename, actionFrom };
