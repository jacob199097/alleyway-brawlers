'use strict';

/**
 * ONLINE MATCHES (server-authoritative)
 *
 * The server runs every online duel with the shared rules engine (shared/duel/DuelState.js,
 * the same rules as the Godot client's CPU duels). Clients only send actions; the server
 * validates them, applies them, and sends each player the resulting events, filtered so
 * neither player learns the other's hand, deck or face-down cards.
 *
 * Socket.io events (Godot client, scripts/net.gd):
 * CPU matches (VS CPU) run here too, against a server-side CPU (shared/duel/DuelAI.js),
 * so their rewards come from a result the server saw rather than one a client reported.
 *
 *   Matches against players start with Scissors Paper Rock (mp:rps, mp:rps_pick {rpsId, pick},
 *   mp:rps_result, mp:rps_choose, mp:rps_first {rpsId, goFirst}, mp:rps_decided, mp:rps_cancel);
 *   the winner chooses to go first or second.
 *   client → server  mp:queue {ranked}, mp:cancel, mp:cpu {difficulty}, mp:challenge {targetPlayerId}, mp:accept {fromPlayerId},
 *                    mp:decline {fromPlayerId}, mp:action {matchId, action}, mp:concede {matchId},
 *                    mp:resync {matchId?}, mp:rematch, mp:rematch_decline, mp:spectate {targetPlayerId}, mp:unspectate,
 *                    mp:arena {matchId, do, ...} (only for show, passed on to the other player: arenaPlay.js),
 *                    mp:ghost {id} (one of the ghosts offered, while still in the queue)
 *                    mp:crew {target} (one of the week's crew battle attacks: economy/crewBattles.js)
 *   server → client  mp:queued, mp:cancelled, mp:error {message}, mp:challenge {fromPlayerId, fromUsername},
 *                    mp:declined {byUsername}, mp:start {matchId, you, opponent, view, resync, clock},
 *                    mp:update {matchId, events, view, clock, away}, mp:opponent {status, graceSecs?},
 *                    mp:over {matchId, result, reason, rewards, series, late}, mp:none {matchId, calledOff} (resync with no match),
 *                    mp:ghosts {ghosts} (nobody in the queue for a while: other players' decks, played by the CPU: economy/ghosts.js),
 *                    mp:rematch_offer {fromUsername, ranked, game}, mp:rematch_sent, mp:rematch_declined {message}
 *   clock = seconds the player who acts next has before a safe move is played for them;
 *   away = that player was auto-played last time (so they get AWAY_SECS).
 *   late: the match ended while this player was away, and this is the first they hear of it (keep.js, missedResults).
 *   A restart of the server doesn't end a match: see keep.js.
 *
 *   Spectators (friends of a player, mp:spectate) get mp:start {spectate: true, ...} and every
 *   mp:update and mp:over from that player's side, with both hands and all face-down cards hidden
 *   (viewer "spectator" owns no seat). Players get mp:spectators {count} when it changes.
 *
 * Every player sees the match from their own side: their seat is always "player".
 * Database access is passed in (createOnlineService), so tests can run it without Postgres.
 */

const { randomUUID } = require('crypto');
const { awayNotGone } = require('./away');
const keep = require('./keep');   // (matches through a restart, and results for whoever was away)
const { arenaPlay } = require('./arenaPlay');   // (throwing the arena's things about: what may be passed on)
const rivalry = require('../economy/rivalry');   // (two players' record against each other)
const contracts = require('../economy/contracts');   // (judging them; the database parts come in through deps)
const veterans = require('../economy/veterans');   // (card mastery quests: what each card did, counted from the events)
const hype = require('../economy/hype');           // (Crowd Hype: counted from the same events)
const crewBattles = require('../economy/crewBattles');   // (its numbers; the battles come in through deps)
const ghosts = require('../economy/ghosts');       // (its numbers; whose ghosts comes in through deps)

const TURN_SECS        = 90;    // a player who doesn't act for this long is auto-played
// Once auto-played, a player who still isn't acting gets AWAY_SECS per move, and loses after
// AFK_FORFEIT auto-played moves in a row (any move of their own resets it)
const AWAY_SECS        = 15;
const AFK_FORFEIT      = 8;
const RECONNECT_SECS   = 60;    // a disconnected player loses after this long (their clock waits meanwhile)
const REMATCH_SECS     = 60;    // after a match against a player, either can offer a rematch this long
const CHALLENGE_SECS   = 60;
const RANKED_LEVEL     = 5;     // Ranked Brawl (player against player) unlocks at this level
// A Casual or Ranked match and its rematches are a best of SERIES_GAMES (rematching is optional: both
// players accept). Ranked: Rank Points follow the series score (whoever is ahead holds a win's points, a
// level series none), so trading wins earns nothing. Once a series is decided there's no rematch: the
// players find someone else in the queue (no farming). Friendly challenges rematch as often as they like.
// and leaving early keeps the score as it stands. Once it's decided, a rematch is friendly.
const SERIES_GAMES     = 3;
const BOT_MOVE_MS      = 350;   // the server CPU's think time between moves
const BOT_EVENT_MS     = 140;   // and this much more for each event the last move made (the player's screen animates them)
const BOT_MAX_MS       = 3000;
// Emotes: a fixed list (no free text), at most one every EMOTE_GAP_MS and MAX_EMOTES a match
// Scissors Paper Rock decides who goes first in matches against players
const RPS_PICK_SECS    = 15;    // a player who doesn't pick in time throws at random
const RPS_CHOOSE_SECS  = 10;    // the winner's first/second choice (goes first if no answer)
const RPS_BEATS        = { rock: 'scissors', paper: 'rock', scissors: 'paper' };
const EMOTES           = ['hello', 'nice', 'wp', 'thinking', 'oops', 'hurry', 'gotcha', 'gg'];
const EMOTE_GAP_MS     = 2500;
const MAX_EMOTES       = 30;
const GAME_VERSION     = (() => { try { return require('../../shared/game_version.json').latest; } catch { return ''; } })();

const engine = import('../../shared/duel/DuelState.js');
const cpu = import('../../shared/duel/DuelAI.js');
const cpuDecks = import('../../shared/cpuDecks.js');

// ── Perspective and hidden information ──────────────────────────────────────

const other = (seat) => (seat === 'player' ? 'opponent' : 'player');
const newSeries = (a, b) => ({ ids: [a.playerId, b.playerId], games: 0,
    wins: { [a.playerId]: 0, [b.playerId]: 0 }, applied: { [a.playerId]: 0, [b.playerId]: 0 } });   // applied: Rank Points so far
const seriesOver = (s) => s.games >= SERIES_GAMES || Object.values(s.wins).some(w => w * 2 > SERIES_GAMES);
function seriesLeader(s) {
    const [x, y] = s.ids;
    return s.wins[x] === s.wins[y] ? null : s.wins[x] > s.wins[y] ? x : y;
}

/** Deep copy with "player" and "opponent" swapped (values and keys) — the other seat's view. */
function swapSides(v) {
    if (v === 'player') return 'opponent';
    if (v === 'opponent') return 'player';
    if (Array.isArray(v)) return v.map(swapSides);
    if (v && typeof v === 'object') {
        const out = {};
        for (const [k, val] of Object.entries(v)) out[swapSides(k)] = swapSides(val);
        return out;
    }
    return v;
}

const { pickArena, arenaBonus } = require('../utils/arenas');   // (the 1v1 arenas, and each one's effect)
const { weatherPlan } = require('../utils/weather');   // (the weather that rolls in mid-match)

function redact(c) {
    return { uid: c.uid, face_down: true, position: c.position, downed: c.downed,
        has_attacked: c.has_attacked, deployed_turn: c.deployed_turn, cardType: c.cardType, mods: [] };
}

/** What `viewer` may see of one event (still in server seats; swapped afterwards). */
/** Authority paid for a card set face-down (DuelState hidden_spend) stays secret from the other seats:
 *  they get the Authority without it. */
function hideSpend(ev, viewer) {
    let out = ev;
    if (ev.type === 'authority' && ev.side !== viewer && ev.shown != null) {
        const { shown, hidden, ...rest } = ev;
        out = { ...rest, value: shown, delta: hidden ? 0 : ev.delta };
    }
    if (out.counts) {
        let counts = null;
        for (const [seat, c] of Object.entries(out.counts)) {
            if (seat === viewer || !c.hidden_spend) continue;
            counts = counts || { ...out.counts };
            const { hidden_spend, ...rest } = c;
            counts[seat] = { ...rest, authority: c.authority + hidden_spend };
        }
        if (counts) out = { ...out, counts };
    }
    return out;
}

function filterEvent(ev, viewer, allies = []) {
    ev = hideSpend(ev, viewer);
    if (ev.side === viewer) return ev;
    if (allies.includes(ev.side) && ['draw', 'summon', 'set', 'bounce', 'effect'].includes(ev.type)) return ev;   // (a teammate's: shown)
    switch (ev.type) {
        case 'draw': return { ...ev, card: { uid: ev.card.uid } };
        case 'summon': return ev.card.face_down ? { ...ev, card: redact(ev.card) } : ev;
        case 'set': return { ...ev, card: redact(ev.card) };
        case 'bounce': return { ...ev, card: { uid: ev.card.uid } };   // back into a hidden hand
        case 'effect': {   // (a search: what it found stays the searcher's)
            if (ev.public_text == null) return ev;
            const { public_text, ...rest } = ev;
            return { ...rest, text: public_text };
        }
        case 'prompt': return { type: 'prompt', side: ev.side, kind: ev.kind, key: 'hidden', counts: ev.counts };
        case 'answered': return { type: 'answered', side: ev.side, key: ev.key, option: '', counts: ev.counts };
        case 'mulligan': return { type: 'mulligan', side: ev.side, count: ev.count, counts: ev.counts };   // (how many went back, not which)
    }
    return ev;
}

/** Stats for the other side's face-down cards stay hidden. */
function statsFilter(ev, viewer, allies = []) {
    if (ev.type !== 'stats') return ev;
    const values = {};
    for (const [seat, slots] of Object.entries(ev.values)) {
        values[seat] = seat === viewer || allies.includes(seat) ? slots : Object.fromEntries(Object.entries(slots).filter(([, v]) => !v[4]));
    }
    return { ...ev, values };
}

/** The whole board as `viewer` may see it (server seats; swapped afterwards). FFA (socket/ffaMatch.js):
 *  every seat, each one's place once they're out, and the turn order (seats). Turf Defense
 *  (socket/coopMatch.js): also the teams, each seat's most Morale and the boss's phase. */
function viewFor(state, viewer) {
    const sides = {};
    // MARKED (DuelState.reveals): the viewer sees their opponents' hands and face-down cards (not an ally's)
    const marked = viewer !== 'spectator' && !!state.sides[viewer] && state.reveals(viewer);
    const foes = marked ? state.foesOf(viewer) : [];
    for (const seat of state.ffa ? state.seats : ['player', 'opponent']) {
        const s = state.sides[seat];
        const own = seat === viewer;
        // Turf Defense: teammates see each other's hand and face-down cards (not their deck or Hideout)
        const ally = viewer !== 'spectator' && !own && typeof state._teammates === 'function' && state._teammates(viewer, seat);
        const sees = own || ally || foes.includes(seat);
        sides[seat] = {
            morale: s.morale, authority: s.authority + (sees ? 0 : (s.hidden_spend || 0)), authority_max: s.authority_max,
            brutus_bonus: s.brutus_bonus, promoted: s.promoted, mentor_used: s.mentor_used,
            leader_state: s.leader_state, leader: s.leader ? structuredClone(s.leader) : null,
            hand: sees ? structuredClone(s.hand) : s.hand.map(c => ({ uid: c.uid })),
            // Your own deck's cards (the client checks a search or call has something to find),
            // sorted so the draw order stays hidden; theirs is just a count
            deck: own ? s.deck.map(c => structuredClone(c)).sort((a, b) => String(a.id).localeCompare(String(b.id)) || a.uid - b.uid)
                : s.deck.map(() => ({})),
            hideout: own ? structuredClone(s.hideout) : s.hideout.map(c => ({ uid: c.uid })),
            gutter: structuredClone(s.gutter),
            field: s.field.map(c => (c == null ? null : (sees || !c.face_down) ? structuredClone(c) : redact(c))),
        };
        if (state.ffa) sides[seat].out = s.out || 0;
        if (state.teams) {
            sides[seat].max_morale = s.max_morale;
            sides[seat].boss_phase = s.boss_phase || 0;
        }
    }
    let pending = {};
    if (state.pending && Object.keys(state.pending).length) {
        if (state.pending.side === viewer) {
            pending = { ...state.pending };
            delete pending.cb;
            delete pending.still;
            delete pending.refresh;
        } else {
            pending = { kind: state.pending.kind, side: state.pending.side };
        }
    }
    const view = { turn: state.turn, active: state.active, phase: state.phase, winner: state.winner, pending, sides };
    if (state.ffa) view.seats = [...state.seats];
    if (state.teams) view.teams = { ...state.teams };
    return view;
}

function forSeat(v, seat) {
    return seat === 'player' ? v : swapSides(v);
}

// ── Service ─────────────────────────────────────────────────────────────────

/**
 * @param {object} deps
 * @param {(playerId) => Promise<{deck, hideout, leader}|{error}>} deps.loadSetup
 * @param {(playerId) => Promise<{username, level, avatar_url}>} deps.loadProfile
 * @param {(args) => Promise<object>} deps.resolveMatch       rewards per playerId
 * @param {(playerId, questId, amount) => Promise} [deps.incrementDailyQuest]
 * @param {(playerId) => Promise} [deps.recordDailyWin]
 * @param {(args) => Promise<object>} [deps.resolveCpuMatch]  {playerId, outcome, ranked, turns} → rewards
 * @param {number} [deps.turnSecs] [deps.awaySecs] [deps.backSecs]  shorter move clocks, and wait after a restart (tests)
 * @param {number} [deps.botMoveMs] [deps.botEventMs]  the server CPU's pause between moves (tests: none)
 * @param {(a, b) => Promise<boolean>} [deps.areFriends]  may a watch b's match (mp:spectate)
 * @param {(m) => Promise<Array>} [deps.recordMatch]  a player's match for achievements → what it unlocked
 * @param {(playerId, cardIds) => Promise<object>} [deps.veteranTiers]  their veteran cards' tiers {cardId: tier}
 * @param {(playerId, cardIds) => Promise<object>} [deps.covers]  the variant covers these cards wear {id: style} (economy/variants.js)
 * @param {(playerId, cardIds) => Promise<string[]>} [deps.animatedCards]  which of these cards they own animated (economy/animated.js)
 * @param {(playerId, cardIds) => Promise<object>} [deps.veteranXp]  their cards' card XP {cardId: xp}
 * @param {(playerId, cardIds) => Promise<object>} [deps.veteranKos]  their cards' knockouts {cardId: kos}
 * @param {(playerId, cardIds, won, tracker) => Promise<Array>} [deps.recordVeterans]  cards played + what they did (veterans.track) → new veteran tiers
 * @param {(m) => Promise<object|null>} [deps.recordInfluence]  turf map influence won in the match's district
 * @param {(district) => object|null} [deps.districtGang]  the gang running a district ({name, district, seed}): a turf map fight's CPU
 *        m = {playerId, outcome, mode, difficulty, clan, kos, promotes, awakens, morale}
 * @param {(deckId, outcome, {foe, mode}) => Promise} [deps.recordDeck]  a deck's record (foe: the clan it met, if it was a clan's deck)
 * @param {(playerId, level) => Promise<Array>} [deps.ghosts]  whose ghosts could meet a player (economy/ghosts.js) → [{id, wins, losses}]
 * @param {(ownerId, outcome) => Promise} [deps.recordGhost]  how a ghost's match went, for its owner
 * @param {(playerId, target) => Promise<object>} [deps.beginRaid]  a crew battle attack starts (economy/crewBattles.js begin); throws with why not
 * @param {(id) => Promise} [deps.undoRaid]  one whose match never started
 * @param {(id, {outcome, morale}) => Promise<object|null>} [deps.finishRaid]  how it went → what the results screen shows
 * @param {(winnerId, loserId) => Promise<object|null>} [deps.crewStreet]  a match online between two crews battling each other → the same
 * @param {number} [deps.ghostSecs]  how long the queue is empty before ghosts are offered (tests)
 * @param {(playerId, tracker, {pays, cpu}) => Promise} [deps.settleHype]  a match's Crowd Hype (economy/hype.js) → {letter, karat}
 * @param {(row) => Promise} [deps.recordStats]  a finished match for the balance dashboard (match_stats)
 * @param {(playerId, week) => Promise<object|null>} [deps.claimChallenge]  a won weekly challenge → its banner (first win only)
 * @param {(playerId) => boolean} [deps.isBusyElsewhere]  in a free-for-all lobby or match (socket/ffaMatch.js)
 * @param {(playerId) => Promise<object|null>} [deps.activeContract]  the player's contract (economy/contracts.js activeFor)
 * @param {(playerId, id) => Promise<object|null>} [deps.completeContract]  pays a contract done in the match → {payout, karat}
 * @param {(playerId, id) => Promise<object|null>} [deps.contractMatchPlayed]  an eligible match ended without it → {status, matches_left}
 */
function createOnlineService(io, deps) {
    const sockets = new Map();       // playerId → socket (latest connection)
    const queue = [];                // [{ playerId, setup, profile }]
    const matches = new Map();       // matchId → match
    const byPlayer = new Map();      // playerId → match
    const challenges = new Map();    // "from:to" → expiry
    const rpsByPlayer = new Map();   // playerId → Scissors Paper Rock session before a match
    const rematchable = new Map();   // playerId → { opp, until } after a match against a player
    const rematchAsks = new Map();   // playerId → the opponent they offered a rematch to
    const watching = new Map();      // spectator playerId → { match, seat } (the seat they watch from)
    const missed = keep.missedResults();
    const calledOff = new Map();     // playerId → the id of a match of theirs a restart ended
    const ending = new Set();        // matches being paid out: { ids, done }
    const paying = new Set();        // contracts done in the middle of a match, being paid
    let frozen = false;              // the server is stopping: nothing moves any more
    const busyHere = (id) => byPlayer.has(id) || rpsByPlayer.has(id);
    const busy = (id) => busyHere(id) || !!deps.isBusyElsewhere?.(id);

    const emitTo = (playerId, event, data) => sockets.get(playerId)?.emit(event, data);

    async function prepare(playerId) {
        const [setup, profile] = await Promise.all([deps.loadSetup(playerId), deps.loadProfile(playerId)]);
        if (setup.error) throw new Error(setup.error);
        // The deck's clan and the player's mastery with it (their plate shows it)
        if (deps.masteryLevel && !profile.bot) {
            const clan = await deckClan(setup).catch(() => null);
            if (clan) {
                profile.clan = clan;
                profile.clan_level = await deps.masteryLevel(playerId, clan)?.catch?.(() => null) ?? null;
            }
        }
        return { playerId, setup, profile };
    }

    // ── Scissors Paper Rock (who goes first) ──
    // series: the best of 3 a rematch carries on (a new Casual or Ranked match starts one)
    function startRps(a, b, mode, series = null) {
        series ||= mode === 'ranked' || mode === 'casual' ? newSeries(a, b) : null;
        const rps = { id: randomUUID(), a, b, mode, series, round: 0, picks: {}, timer: null, over: false, arena: pickArena() };
        rpsByPlayer.set(a.playerId, rps);
        rpsByPlayer.set(b.playerId, rps);
        if (!deps.rivalry) return rpsRound(rps);
        // Their record against each other (economy/rivalry.js): both see it, here and in the opening
        Promise.resolve(deps.rivalry(a.playerId, b.playerId)).catch(() => null).then(r => {
            a.rivalry = r || null;
            b.rivalry = r ? rivalry.mirror(r) : null;
            if (!rps.over) rpsRound(rps);
        });
    }

    /** A record as sent: the stake only where it's paid (not in a friendly challenge). */
    const rivalryView = (r, mode) => (r && r.games ? { ...r, stake: mode === 'friendly' ? 0 : r.stake } : null);

    function rpsRound(rps) {
        rps.round += 1;
        rps.picks = {};
        for (const [me, foe] of [[rps.a, rps.b], [rps.b, rps.a]]) {
            emitTo(me.playerId, 'mp:rps', { rpsId: rps.id, round: rps.round, secs: RPS_PICK_SECS, mode: rps.mode, opponent: foe.profile, arena: rps.arena,
                rivalry: rivalryView(me.rivalry, rps.mode) });
        }
        clearTimeout(rps.timer);
        rps.timer = setTimeout(() => rpsResolve(rps), RPS_PICK_SECS * 1000 + 500);
    }

    function rpsPick(playerId, rpsId, pick) {
        const rps = rpsByPlayer.get(playerId);
        if (!rps || rps.over || rps.id !== rpsId || !RPS_BEATS[pick] || rps.picks[playerId] || rps.chooser) return;
        rps.picks[playerId] = pick;
        if (rps.picks[rps.a.playerId] && rps.picks[rps.b.playerId]) rpsResolve(rps);
    }

    function rpsResolve(rps) {
        if (rps.over || rps.chooser) return;
        clearTimeout(rps.timer);
        const throws = Object.keys(RPS_BEATS);
        for (const p of [rps.a, rps.b]) rps.picks[p.playerId] ||= throws[Math.floor(Math.random() * 3)];
        const pa = rps.picks[rps.a.playerId], pb = rps.picks[rps.b.playerId];
        const winner = pa === pb ? null : RPS_BEATS[pa] === pb ? rps.a : rps.b;
        for (const [me, foe] of [[rps.a, rps.b], [rps.b, rps.a]]) {
            emitTo(me.playerId, 'mp:rps_result', { rpsId: rps.id, round: rps.round,
                you: rps.picks[me.playerId], opponent: rps.picks[foe.playerId],
                outcome: !winner ? 'draw' : winner === me ? 'win' : 'loss' });
        }
        if (!winner) {
            rps.timer = setTimeout(() => rpsRound(rps), 2200);
            return;
        }
        rps.chooser = winner;
        rps.timer = setTimeout(() => {
            emitTo(winner.playerId, 'mp:rps_choose', { rpsId: rps.id, secs: RPS_CHOOSE_SECS });
            rps.timer = setTimeout(() => rpsDecide(rps, winner.playerId, true), RPS_CHOOSE_SECS * 1000 + 500);
        }, 1600);
    }

    function rpsDecide(rps, playerId, goFirst) {
        if (rps.over || !rps.chooser || rps.chooser.playerId !== playerId) return;
        rps.over = true;
        clearTimeout(rps.timer);
        const firstPlayer = goFirst ? rps.chooser : (rps.chooser === rps.a ? rps.b : rps.a);
        for (const p of [rps.a, rps.b]) {
            emitTo(p.playerId, 'mp:rps_decided', { rpsId: rps.id, first: p === firstPlayer ? 'you' : 'opponent' });
        }
        rps.timer = setTimeout(() => {
            rpsByPlayer.delete(rps.a.playerId);
            rpsByPlayer.delete(rps.b.playerId);
            // Seat "player" is a, so the first player's seat follows from who that is
            startMatch(rps.a, rps.b, rps.mode, firstPlayer === rps.a ? 'player' : 'opponent', null, rps.arena, null, rps.series)
                .catch(err => console.error('[Online] Start failed:', err));
        }, 1800);
    }

    /** A player left during Scissors Paper Rock: no match; a queued opponent goes back in the queue. */
    function rpsCancel(rps, leaver) {
        if (rps.over && !rpsByPlayer.has(leaver)) return;
        rps.over = true;
        clearTimeout(rps.timer);
        rpsByPlayer.delete(rps.a.playerId);
        rpsByPlayer.delete(rps.b.playerId);
        const stay = rps.a.playerId === leaver ? rps.b : rps.a;
        const requeue = (rps.mode === 'casual' || rps.mode === 'ranked') && !rps.series?.games && sockets.get(stay.playerId)?.connected;   // (not a rematch)
        emitTo(stay.playerId, 'mp:rps_cancel', { requeued: requeue,
            message: requeue ? 'Your opponent left. Finding you another match…' : 'Your opponent left before the match started.' });
        if (requeue) {
            enqueue(stay);
        }
    }

    // rules: the match's rules (DuelState) when there's no challenge: a turf map gang's edge
    async function startMatch(a, b, mode, firstSeat = null, challenge = null, arena = null, rules = null, series = null, story = null) {
        const { DuelState } = await engine;
        if (frozen) throw new Error('The server is restarting for an update. Try again in a moment.');
        rules = challenge ? challenge.rules : rules || {};
        const where = pickArena(arena);
        const edge = challenge ? null : arenaBonus(where, mode);   // (Ranked arenas are only scenery; a weekly challenge keeps its own rules)
        if (edge && !rules.arena_bonus) rules = { ...rules, arena_bonus: edge };   // (a story mission's own effect takes its place)
        rules = { ...rules, weather: weatherPlan(where, mode, !!challenge) };
        const first = firstSeat || (Math.random() < 0.5 ? 'player' : 'opponent');
        const seed = 1 + Math.floor(Math.random() * 2147483646);
        const decks = { player: a.setup.deck, opponent: b.setup.deck };
        const hideouts = { player: a.setup.hideout, opponent: b.setup.hideout };
        const leaders = { player: a.setup.leader, opponent: b.setup.leader };
        const state = new DuelState(decks, hideouts, leaders, first, seed, rules);
        // Each player's veteran cards in this deck (economy/veterans.js): both players see their marks
        // A contract (economy/contracts.js): followed through an eligible match (Casual, Ranked, CPU on Normal or harder)
        const botLevel = [a, b].find(e => e.bot)?.level || null;
        const counts = contracts.eligible(mode, botLevel, challenge);
        for (const e of [a, b]) {
            if (e.bot && !e.ghost || e.setup.lent) continue;   // (a lent story deck: none of these cards are the player's)
            const owner = e.ghost || e.playerId;   // (a ghost's cards look as they do on the player whose deck it is)
            e.vets = await deps.veteranTiers?.(owner, deckIds(e.setup))?.catch?.(() => ({})) ?? {};
            e.vetXp = await deps.veteranXp?.(owner, deckIds(e.setup))?.catch?.(() => ({})) ?? {};
            e.vetKos = await deps.veteranKos?.(owner, deckIds(e.setup))?.catch?.(() => ({})) ?? {};
            e.anim = await deps.animatedCards?.(owner, deckIds(e.setup))?.catch?.(() => []) ?? [];   // (their animated cards: both see them move)
            e.covers = await deps.covers?.(owner, [...deckIds(e.setup), ...(e.profile?.showcase || [])])?.catch?.(() => ({})) ?? {};   // (and the covers they wear)
            const c = counts && !e.bot ? await deps.activeContract?.(e.playerId)?.catch?.(() => null) ?? null : null;
            e.contractRow = c;
            e.contract = c ? contracts.tracker(c) : null;
        }
        const match = {
            id: randomUUID(), mode, state, startedAt: Date.now(), over: false, timer: null, challenge, arena: where, series, story,
            seats: { player: newSeat(a), opponent: newSeat(b) },
        };
        // Everything needed to play the match again (replays: routes/replays.js, replaySteps)
        match.record = {
            id: match.id, version: GAME_VERSION, mode, seed, first, rules, arena: match.arena,
            decks: structuredClone(decks), hideouts: structuredClone(hideouts), leaders: structuredClone(leaders),
            playerIds: { player: a.playerId, opponent: b.playerId },
            profiles: { player: profileOf(match.seats.player), opponent: profileOf(match.seats.opponent) },
            actions: [],
        };
        matches.set(match.id, match);
        byPlayer.set(a.playerId, match);
        byPlayer.set(b.playerId, match);
        stopWatching(a.playerId);
        stopWatching(b.playerId);
        state.start();
        const events = state.takeEvents();
        for (const seat of ['player', 'opponent']) sendStart(match, seat, false);
        broadcast(match, events);
        for (const [seat, s] of Object.entries(match.seats)) {   // (their connection went just as it was starting)
            if (!s.bot && !sockets.has(s.playerId) && !match.over) dropped(match, seat);
        }
        console.log(`[Online] ${a.profile.username} vs ${b.profile.username}${b.bot && b.setup?.clan ? ` [${b.setup.clan}]` : ''} (${mode}) — ${match.id}`);
    }

    /** A player's (or CPU's) side of a match, with nothing counted yet. */
    const newSeat = (e) => ({ ...e, connected: true, grace: null, cardsPlayed: 0, idle: 0, kos: 0, promotes: 0, awakens: 0,
        drawn: new Set(), played: new Set(), vet: veterans.tracker(), hype: hype.tracker() });

    function profileOf(seat) {
        return { username: seat.profile.username, level: seat.profile.level, avatar_url: seat.profile.avatar_url, banner: seat.profile.banner || null, chosen_clan: seat.profile.chosen_clan || null, rank: seat.profile.rank || null,
            clan: seat.profile.clan || null, clan_level: seat.profile.clan_level || null,
            title: seat.profile.title || null, card_back: seat.profile.card_back || null, vets: seat.vets || {}, vet_xp: seat.vetXp || {}, vet_kos: veterans.kosNow(seat.vetKos, seat.vet), anim: seat.anim || [], covers: seat.covers || {},
            showcase: seat.profile.showcase || [], showcase_looks: seat.profile.showcase_looks || {}, champion: seat.profile.champion || [], crew: seat.profile.crew || null, border_tier: seat.profile.border_tier || null,
            ...(seat.profile.bot ? { bot: true, subtitle: seat.profile.subtitle || 'CPU OPPONENT', ...(seat.profile.says ? { says: seat.profile.says } : {}), ...(seat.profile.stars ? { stars: seat.profile.stars } : {}), ...(seat.ghost ? { ghost: true } : {}) } : {}) };   // (a CPU: who it is, and what they say as it starts; a turf gang's stars; a player's ghost)
    }

    // Each player meets every clan's CPU, in a random order, before any comes round again
    const cpuClanBags = new Map();   // playerId -> clans still to come
    function nextCpuClan(playerId, clans) {
        let bag = (cpuClanBags.get(playerId) || []).filter(c => clans.includes(c));
        if (!bag.length) bag = [...clans];
        const clan = bag.splice(Math.floor(Math.random() * bag.length), 1)[0];
        cpuClanBags.set(playerId, bag);
        return clan;
    }

    /** The deck a story match is played with: the one lent for its campaign (its clan's starter), or
     *  (deck: 'mine') the player's own, if it's that clan's. → a match entry; throws with why not. */
    async function storyEntry(playerId, clan, deck) {
        const { storyDeck, findCampaign } = await import('../../shared/story.js');
        if (deck !== 'mine') {
            const profile = await deps.loadProfile(playerId);
            return { playerId, setup: storyDeck(clan), profile: { ...profile, clan, clan_level: null } };
        }
        const e = await prepare(playerId);
        if (await deckClan(e.setup) !== clan) {
            const { clanList } = await import('../../shared/clans.js');
            const name = clanList().find(c => c.id === clan)?.name || clan;
            throw new Error(`${findCampaign(clan)?.title || 'This campaign'} is played with ${name} cards. Your deck is another clan's: pick the story deck instead.`);
        }
        return e;
    }

    /** Story Mode alone (shared/story.js): a chapter's foe on the other side of a 1v1 board. */
    async function startStory(me, { campaign, chapter, deck } = {}) {
        const { chapterFight, soloRules } = await import('../../shared/story.js');
        const { bossSetup, bossAnimated } = await import('../../shared/turf.js');
        const got = chapterFight(String(campaign ?? ''), Number(chapter), 'solo');
        if (!got || !deps.storyEntry) throw new Error("That mission isn't in the story.");
        const allowed = await deps.storyEntry(me, campaign, Number(chapter));
        if (allowed.error) throw new Error(allowed.error);
        const { boss, lv } = got;
        const mine = await storyEntry(me, campaign, deck);
        const setup = { ...bossSetup(boss, lv), clan: boss.clan };
        const foe = { playerId: `cpu:${randomUUID()}`, bot: true, level: lv.ai, setup, anim: bossAnimated(boss, setup),   // (its main cards move)
            profile: { username: boss.name, level: 1, avatar_url: `card:${boss.portrait}`, bot: true, subtitle: boss.title || 'CPU OPPONENT' } };
        await startMatch(mine, foe, 'cpu_story', 'player', null, boss.arena, soloRules(boss, lv), null, got);
    }

    /** The server CPU's seat: one of a clan's decks (shared/cpuDecks.js), each clan in turn for this player.
     *  gang: a turf map fight's local gang (territory.gangOf): it plays under their name and picture, at its star rating. */
    async function cpuSeat(ranked, level, playerId, gang = null) {
        const { cpuDeck, rivalProfile } = await cpuDecks;
        const { pickableClans } = await import('../../shared/clans.js');
        const setup = cpuDeck(nextCpuClan(playerId, pickableClans().map(c => c.id)));
        const profile = rivalProfile(setup, ranked ? 'RANKED CPU' : 'CPU OPPONENT');   // (who plays that deck: one of its clan)
        if (gang) {
            // (its picture: a character card of its own, the same one every time for that district)
            const { CARD_CATALOG } = await import('../../shared/cards.js');
            const faces = Object.values(CARD_CATALOG).filter(c => c.cardType === 'gang_member' && !c.token && (c.rarity || 1) >= 2)
                .map(c => c.id).sort();
            Object.assign(profile, { username: gang.name, subtitle: `RUNS ${String(gang.district).toUpperCase()}`, stars: gang.stars || 0,
                avatar_url: faces.length ? `card:${faces[gang.seed % faces.length]}` : 'cpu', says: undefined });
        }
        return {
            playerId: `cpu:${randomUUID()}`, bot: true, setup, level,
            profile, stars: gang?.stars || null,
        };
    }

    const seatToAct = (st) => (st.pending && st.pending.side ? st.pending.side : st.active);

    function sendStart(match, seat, resync) {
        const s = match.seats[seat];
        emitTo(s.playerId, 'mp:start', {
            matchId: match.id, mode: match.mode, resync, arena: match.arena, arenaBonus: match.state.rules.arena_bonus || null, weather: match.state.rules.weather || [],
            you: profileOf(s), opponent: profileOf(match.seats[other(seat)]),
            view: forSeat(viewFor(match.state, seat), seat),
            clock: Math.max(0, Math.round(((match.clockEnds || Date.now()) - Date.now()) / 1000)) || TURN_SECS,
            // their opponent dropped and has this long to come back (the waiting countdown)
            opponentGone: match.seats[other(seat)].connected ? 0 : Math.max(0, Math.ceil(((match.seats[other(seat)].goneUntil || 0) - Date.now()) / 1000)),
            challenge: match.challenge ? { name: match.challenge.name, text: match.challenge.text } : null,
            contract: contractView(s),   // (theirs only)
            rivalry: rivalryView(s.rivalry, match.mode),
            story: storyInfo(match),
            raid: raidInfo(match),
        });
    }

    /** A crew battle's attack for the game's screen: whose person it is, and the Morale its stars take. */
    const raidInfo = (match) => {
        const raid = match.seats.opponent.raid;
        return raid ? { crew: raid.crew, name: raid.name, stars: crewBattles.STAR_MORALE } : null;
    };

    /** A story match for the game's screen: the campaign and chapter, and its foe (shaped like Turf Defense's boss). */
    function storyInfo(match) {
        if (!match.story) return null;
        const { boss, lv } = match.story;
        const { levels, ...about } = boss;
        return { campaign: boss.story, chapter: boss.chapter, foe: { ...about, level: lv.level, level_name: lv.name, morale: lv.morale,
            style: lv.style || '', twist: lv.twist ? { name: lv.twist.name, text: lv.twist.text } : null,
            draw: lv.draw || 0, authority: lv.authority || 0, phases: (lv.phases || []).map(p => ({ below: p.below, label: p.label })) } };
    }

    /** What a player sees of their contract in a match: its goal, payout, matches left and progress. */
    function contractView(s) {
        const t = s.contract;
        return t ? { text: t.text, payout: t.payout, matches_left: t.matches_left, win: t.win, progress: contracts.progressText(t), done: t.done } : null;
    }

    /** What a move did, counted: for the balance dashboard, achievements, contracts, veterans and the crowd. */
    function count(match, events) {
        for (const ev of events) {
            if (['summon', 'set', 'hustle'].includes(ev.type)) match.seats[ev.side].cardsPlayed += 1;
            // For the balance dashboard: which cards each side drew and played
            if (ev.card && match.seats[ev.side]) {
                if (ev.type === 'draw') match.seats[ev.side].drawn.add(ev.card.id);
                else if (['summon', 'set', 'hustle', 'lasting', 'promote', 'awaken'].includes(ev.type)) match.seats[ev.side].played.add(ev.card.id);
            }
            // For achievements: a KO counts for the other side; promotions and awakenings for their own
            if (ev.type === 'ko' && match.seats[other(ev.side)]) match.seats[other(ev.side)].kos += 1;
            if (ev.type === 'promote' && match.seats[ev.side]) match.seats[ev.side].promotes += 1;
            if (ev.type === 'awaken' && match.seats[ev.side]) match.seats[ev.side].awakens += 1;
            for (const seat of ['player', 'opponent']) {
                if (match.seats[seat].contract) contracts.track(match.seats[seat].contract, ev, seat);
                veterans.track(match.seats[seat].vet, ev, seat);
                hype.track(match.seats[seat].hype, ev, seat);
            }
        }
    }

    function broadcast(match, events) {
        count(match, events);
        const doneNow = {};   // seat → its contract, just done (a "contract" event in that player's update)
        for (const seat of ['player', 'opponent']) {
            const s = match.seats[seat], t = s.contract;
            if (!t || !contracts.doneNow(t)) continue;
            t.done = true;
            doneNow[seat] = t;
            const pay = Promise.resolve(deps.completeContract?.(s.playerId, t.id)).catch(err => console.error('[Online] Contract payout failed:', err.message)).finally(() => paying.delete(pay));
            paying.add(pay);
        }
        match.lastEvents = events.length;
        const clock = match.state.winner ? 0 : armTimer(match);
        const away = !match.state.winner && match.seats[seatToAct(match.state)].idle > 0;
        for (const seat of ['player', 'opponent']) {
            const visible = events.map(ev => statsFilter(filterEvent(ev, seat), seat));
            if (doneNow[seat]) visible.push({ type: 'contract', side: seat, status: 'done', text: doneNow[seat].text, payout: doneNow[seat].payout, counts: match.state._counts() });
            emitTo(match.seats[seat].playerId, 'mp:update', {
                matchId: match.id,
                events: forSeat(visible, seat),
                view: forSeat(viewFor(match.state, seat), seat),
                clock, away,
                ...(match.seats[seat].contract ? { contract: contractView(match.seats[seat]) } : {}),
            });
        }
        if (match.spectators?.size) {
            // What nobody's seat owns: hands, draws and face-down cards stay hidden
            const visible = events.map(ev => statsFilter(filterEvent(ev, 'spectator'), 'spectator'));
            const view = viewFor(match.state, 'spectator');
            for (const [id, seat] of match.spectators) {
                emitTo(id, 'mp:update', { matchId: match.id, events: forSeat(visible, seat), view: forSeat(view, seat), clock, away });
            }
        }
        if (match.state.winner) finish(match, match.state.winner, match.state.endReason || 'morale');
    }

    /** Whoever has to act next gets TURN_SECS (AWAY_SECS if they were just auto-played); then the
     *  server plays a safe move for them. When it's the server CPU's move, it plays after a short
     *  pause instead. Returns the seconds given. */
    function armTimer(match) {
        clearTimeout(match.timer);
        const s = match.seats[seatToAct(match.state)];
        if (!s.bot && !s.connected && !s.away) {   // (gone: no moves played for them; RECONNECT_SECS decides)
            match.clockEnds = null;
            return deps.turnSecs ?? TURN_SECS;
        }
        if (s.bot) {
            // (after the last move's animations: a CPU that moves at once plays out on screen at double speed)
            const wait = Math.min(BOT_MAX_MS, (deps.botMoveMs ?? BOT_MOVE_MS) + (deps.botEventMs ?? BOT_EVENT_MS) * (match.lastEvents || 0));
            match.timer = setTimeout(() => botMove(match), wait);
            match.clockEnds = null;
            return TURN_SECS;
        }
        const secs = s.idle > 0 ? (deps.awaySecs ?? AWAY_SECS) : (deps.turnSecs ?? TURN_SECS);
        match.timer = setTimeout(() => autoPlay(match), secs * 1000);
        match.clockEnds = Date.now() + secs * 1000;
        return secs;
    }

    async function botMove(match) {
        const { choose } = await cpu;
        if (match.over || frozen) return;
        const st = match.state;
        const seat = seatToAct(st);
        if (!match.seats[seat].bot) return armTimer(match);
        let action = choose(st, seat, match.seats[seat].level || 'normal');
        if (!Object.keys(action).length || !st.doAction(seat, action)) {
            action = { kind: 'next' };
            if (!st.doAction(seat, action)) return autoPlay(match);
        }
        match.record.actions.push([seat, action]);
        broadcast(match, st.takeEvents());
    }

    function autoPlay(match) {
        if (match.over || frozen) return;
        const st = match.state;
        const p = st.pending;
        const seat = p && p.side ? p.side : st.active;
        match.seats[seat].idle += 1;
        if (match.seats[seat].idle >= AFK_FORFEIT) return finish(match, other(seat), 'afk');
        let action = { kind: 'next' };
        if (p && p.kind === 'choose') action = { kind: 'choose', option: p.options[0].id };
        else if (p && p.kind === 'discard') action = { kind: 'discard', uid: st.sides[seat].hand[0].uid };
        if (st.doAction(seat, action)) {
            match.record.actions.push([seat, action]);
            broadcast(match, st.takeEvents());
        }
    }

    function act(playerId, matchId, action) {
        if (frozen) return;   // (their game asks for the board again once the server is back)
        const match = byPlayer.get(playerId);
        if (!match || match.id !== matchId || match.over) return emitTo(playerId, 'mp:error', { message: 'Match not found.' });
        const seat = match.seats.player.playerId === playerId ? 'player' : 'opponent';
        if (!action || typeof action !== 'object' || typeof action.kind !== 'string') {
            return emitTo(playerId, 'mp:error', { message: 'Invalid action.' });
        }
        // Actions name slots relative to their owner, so they need no perspective swap
        const ok = match.state.doAction(seat, action);
        deps.onAction?.(match, seat, action, ok);
        if (!ok) {
            emitTo(playerId, 'mp:error', { message: 'That move is not allowed right now.' });
            return sendStart(match, seat, true);
        }
        match.seats[seat].idle = 0;
        match.record.actions.push([seat, action]);
        broadcast(match, match.state.takeEvents());
    }

    /** The match is over: paid, recorded and told. (Kept track of until that's done: a restart waits for it, and so does a player who comes back.) */
    function finish(match, winnerSeat, reason) {
        if (match.over || frozen) return;
        const end = { ids: Object.values(match.seats).map(s => s.playerId) };
        ending.add(end);
        end.done = settle(match, winnerSeat, reason).catch(err => console.error('[Online] A match failed to end:', err)).finally(() => ending.delete(end));
        return end.done;
    }

    async function settle(match, winnerSeat, reason) {
        match.over = true;
        clearTimeout(match.timer);
        for (const seat of Object.values(match.seats)) clearTimeout(seat.grace);
        matches.delete(match.id);
        byPlayer.delete(match.seats.player.playerId);
        byPlayer.delete(match.seats.opponent.playerId);
        const winner = winnerSeat ? match.seats[winnerSeat] : null;
        const loser = winnerSeat ? match.seats[other(winnerSeat)] : null;
        let rewards = {};
        const bot = Object.values(match.seats).find(s => s.bot);
        if (bot) {
            // CPU match: only the human is rewarded, from the result the server saw
            const human = Object.values(match.seats).find(s => !s.bot);
            try {
                rewards[human.playerId] = match.story ? await deps.resolveStory?.({
                    playerId: human.playerId, clan: match.story.boss.story, chapter: match.story.boss.chapter,
                    won: winner === human, turns: match.state.turn, difficulty: bot.level || 'normal',
                }) || null : await deps.resolveCpuMatch?.({
                    playerId: human.playerId,
                    outcome: !winnerSeat ? 'draw' : winner === human ? 'win' : 'loss',
                    ranked: match.mode === 'cpu_ranked', turns: match.state.turn, difficulty: bot.level || 'normal', stars: bot.stars || null, ghost: !!bot.ghost || !!bot.raid,
                }) || null;
                if (human.cardsPlayed > 0) deps.incrementDailyQuest?.(human.playerId, 'daily_play_10', Math.min(40, human.cardsPlayed))?.catch?.(() => {});
            } catch (err) {
                console.error('[Online] CPU match rewards failed:', err.message);
            }
        } else try {
            const series = match.series || null;
            if (series) {
                series.games += 1;
                if (winner) series.wins[winner.playerId] += 1;
            }
            const ranked = match.mode === 'ranked' ? series : null;   // (Rank Points: Ranked only)
            rewards = await deps.resolveMatch({
                winnerId: winner?.playerId ?? null, loserId: loser?.playerId ?? null,
                p1Id: match.seats.player.playerId, p2Id: match.seats.opponent.playerId,
                matchMeta: {
                    turns: match.state.turn, ranked: match.mode === 'ranked', rivalry: match.mode !== 'friendly',
                    series: ranked ? { leader: seriesLeader(ranked), applied: { ...ranked.applied } } : null,
                    p1MoraleEnd: match.state.sides.player.morale, p2MoraleEnd: match.state.sides.opponent.morale,
                    durationSecs: Math.round((Date.now() - match.startedAt) / 1000),
                },
            }) || {};
            if (ranked) for (const id of ranked.ids) ranked.applied[id] += Number(rewards[id]?.rankPointDelta) || 0;
            if (winner) deps.recordDailyWin?.(winner.playerId)?.catch?.(() => {});
            for (const s of Object.values(match.seats)) {
                if (s.cardsPlayed > 0) deps.incrementDailyQuest?.(s.playerId, 'daily_play_10', Math.min(40, s.cardsPlayed))?.catch?.(() => {});
            }
        } catch (err) {
            console.error('[Online] Rewards failed:', err.message);
        }
        // Crew battles: an attack's stars, or a rival met online (before achievements: they count them)
        const raids = {};
        try {
            if (bot?.raid) {
                const [seat, s] = Object.entries(match.seats).find(([, x]) => !x.bot);
                raids[s.playerId] = await deps.finishRaid?.(bot.raid.id, { outcome: !winnerSeat ? 'draw' : winnerSeat === seat ? 'win' : 'loss',
                    morale: match.state.sides[seat].morale }) || null;
            } else if (!bot && winner && ['casual', 'ranked'].includes(match.mode)) {
                raids[winner.playerId] = await deps.crewStreet?.(winner.playerId, loser.playerId) || null;
            }
        } catch (err) {
            console.error('[Online] Crew battle failed:', err.message);
        }
        // The crowd (economy/hype.js): each player's best rank, paid win or lose (before achievements: they count it)
        const hypes = {};
        for (const [seat, s] of Object.entries(match.seats)) {
            if (s.bot || !deps.settleHype) continue;
            const r = rewards[s.playerId];
            hypes[s.playerId] = await Promise.resolve(deps.settleHype(s.playerId, s.hype, { pays: !match.story && !!r && !r.dailyCapReached,
                cpu: bot ? { difficulty: bot.level || 'normal', ranked: match.mode === 'cpu_ranked', stars: bot.stars || null, ghost: !!bot.ghost || !!bot.raid } : null }))
                .catch(err => { console.error('[Online] Hype failed:', seat, err.message); return null; });
            if (r?.newKarat !== undefined) r.newKarat += hypes[s.playerId]?.karat || 0;
        }
        // Each deck's record, and the match for the balance dashboard
        for (const seat of ['player', 'opponent']) {
            const s = match.seats[seat];
            const outcome = !winnerSeat ? 'draw' : winnerSeat === seat ? 'win' : 'loss';
            if (s.ghost) deps.recordGhost?.(s.ghost, outcome)?.catch?.(() => {});
            if (s.bot || !s.setup?.deckId) continue;
            const foe = match.story ? null : await deckClan(match.seats[other(seat)].setup);   // (a story foe isn't a clan's deck: only the totals)
            deps.recordDeck?.(s.setup.deckId, outcome, { foe, mode: match.mode })?.catch?.(err => console.error('[Online] Deck record failed:', err.message));
        }
        try {
            const side = async (seat) => {
                const s = match.seats[seat];
                return { bot: !!s.bot, level: s.level || null, clan: await deckClan(s.setup), leader: s.setup?.leader || '',
                    deck: [...new Set((s.setup?.deck || []).map(x => x?.id ?? x))], drawn: [...s.drawn], played: [...s.played],
                    won: winnerSeat === seat };
            };
            await deps.recordStats?.({ id: match.id, mode: match.mode, version: GAME_VERSION,
                data: { turns: match.state.turn, reason, winner: winnerSeat || null, first: match.record.first,
                    challenge: match.challenge?.id || null, player: await side('player'), opponent: await side('opponent') } });
        } catch (err) {
            console.error('[Online] Match stats failed:', err.message);
        }
        // Achievements: what each player did this match
        const unlocked = {};
        const mastery = {};   // each player's clan mastery after the match (the post-match screen)
        const veterans = {};  // cards that reached a new veteran tier
        const turf = {};      // the turf map influence it won
        for (const seat of ['player', 'opponent']) {
            const s = match.seats[seat];
            if (s.bot || !deps.recordMatch) continue;
            const outcome = !winnerSeat ? 'draw' : winnerSeat === seat ? 'win' : 'loss';
            if (s.setup?.lent) {   // (a lent story deck earns the story's own achievements, and no clan's)
                unlocked[s.playerId] = await deps.checkAchievements?.(s.playerId)?.catch?.(() => []) ?? [];
                continue;
            }
            const clan = await deckClan(s.setup);
            unlocked[s.playerId] = await deps.recordMatch({
                playerId: s.playerId, outcome,
                mode: match.mode, difficulty: bot?.level || null, clan,
                kos: s.kos, promotes: s.promotes, awakens: s.awakens, morale: match.state.sides[seat].morale,
            }).catch(() => []);
            mastery[s.playerId] = await deps.masteryProgress?.(s.playerId, clan, outcome)?.catch?.(() => null) ?? null;
            const vetIds = [...s.played, ...(s.setup?.leader ? [s.setup.leader] : [])];   // (and its leader: a leader's quests)
            veterans[s.playerId] = await deps.recordVeterans?.(s.playerId, vetIds, outcome === 'win', s.vet)?.catch?.(() => []) ?? [];
            // (a CPU match past the daily reward cap wins no influence either)
            if (!match.story && (!bot || (rewards[s.playerId] && !rewards[s.playerId].dailyCapReached))) {
                turf[s.playerId] = await deps.recordInfluence?.({ playerId: s.playerId, district: match.arena, clan,
                    mode: match.mode, outcome, difficulty: bot?.level || null, stars: bot?.stars || null })?.catch?.(() => null) ?? null;
            }
            // The weekly challenge: the first win of the week pays (economy/challenge.js)
            if (match.challenge && winnerSeat === seat) {
                const won = await deps.claimChallenge?.(s.playerId, match.challenge.week)?.catch?.(() => null);
                if (won) unlocked[s.playerId].push(won);
            }
        }
        // Contracts: a "win" goal done now (paid), or one match fewer (none left: it has failed)
        const contractEnd = {};
        for (const seat of ['player', 'opponent']) {
            const s = match.seats[seat], t = s.contract;
            if (!t) continue;
            try {
                if (!t.done && contracts.doneAtEnd(t, { won: winnerSeat === seat, morale: match.state.sides[seat].morale, turns: match.state.turn })) {
                    t.done = true;
                    await deps.completeContract?.(s.playerId, t.id);
                    contractEnd[s.playerId] = { text: t.text, status: 'done', payout: t.payout, now: true };
                } else if (t.done) {
                    contractEnd[s.playerId] = { text: t.text, status: 'done', payout: t.payout };
                } else {
                    const r = await deps.contractMatchPlayed?.(s.playerId, t.id) ?? null;
                    contractEnd[s.playerId] = { text: t.text, status: r?.status || 'active', matches_left: r?.matches_left ?? Math.max(0, t.matches_left - 1), price: t.price };
                }
            } catch (err) {
                console.error('[Online] Contract failed to update:', err.message);
            }
        }
        for (const seat of ['player', 'opponent']) {
            const s = match.seats[seat];
            const news = {
                contract: contractEnd[s.playerId] || null,
                rivalry: s.rivalry ? rivalry.after(s.rivalry, !winnerSeat ? 'draw' : winnerSeat === seat ? 'win' : 'loss') : null,
                matchId: match.id, reason,
                result: !winnerSeat ? 'draw' : winnerSeat === seat ? 'win' : 'loss',
                rewards: rewards[s.playerId] || null,
                achievements: unlocked[s.playerId] || [],
                mastery: mastery[s.playerId] || null,
                veterans: veterans[s.playerId] || [],
                turf: turf[s.playerId] || null,
                crew_battle: raids[s.playerId] || null,
                hype: hypes[s.playerId] || null,
                player_morale: match.state.sides[seat].morale,
                opponent_morale: match.state.sides[other(seat)].morale,
                turns: match.state.turn,
                series: match.series ? { game: match.series.games, of: SERIES_GAMES, over: seriesOver(match.series), ranked: match.mode === 'ranked',
                    you: match.series.wins[s.playerId], them: match.series.wins[match.seats[other(seat)].playerId],
                    rankPoints: match.mode === 'ranked' ? match.series.applied[s.playerId] : 0 } : null,
            };
            if (!s.bot) missed.add(s.playerId, news);   // (handed over if they weren't there to hear it: mp:resync)
            emitTo(s.playerId, 'mp:over', news);
        }
        if (!bot && match.series && seriesOver(match.series)) {   // (a decided series: no rematch, only a reason why)
            const until = Date.now() + REMATCH_SECS * 1000;
            const [p, o] = [match.seats.player.playerId, match.seats.opponent.playerId];
            rematchable.set(p, { opp: o, until, over: true });
            rematchable.set(o, { opp: p, until, over: true });
        } else if (!bot) {
            // Either player can offer a rematch for a while (mp:rematch): the next game of a series still
            // being decided, or (a friendly challenge) another friendly
            const until = Date.now() + REMATCH_SECS * 1000;
            const [p, o] = [match.seats.player.playerId, match.seats.opponent.playerId];
            const series = match.series || null;
            rematchable.set(p, { opp: o, until, series, mode: series ? match.mode : 'friendly' });
            rematchable.set(o, { opp: p, until, series, mode: series ? match.mode : 'friendly' });
            rematchAsks.delete(p);
            rematchAsks.delete(o);
        }
        for (const [id, seat] of match.spectators || []) {
            watching.delete(id);
            emitTo(id, 'mp:over', {
                matchId: match.id, reason, spectate: true,
                result: !winnerSeat ? 'draw' : winnerSeat === seat ? 'win' : 'loss',
                player_morale: match.state.sides[seat].morale,
                opponent_morale: match.state.sides[other(seat)].morale,
                turns: match.state.turn,
            });
        }
        match.spectators?.clear();
        console.log(`[Online] Match ${match.id} over (${reason}) — winner ${winner?.profile.username ?? 'none'}`);
        match.record.end = { winner: winnerSeat || '', reason, turns: match.state.turn };
        Promise.resolve(deps.saveReplay?.(match.record)).catch(err => console.error('[Online] Replay save failed:', err.message));
    }

    // ── Players who drop out, and restarts of the server (keep.js) ──
    /** A player's connection is gone: their seat is kept this long. */
    function dropped(match, seat, secs = RECONNECT_SECS) {
        const s = match.seats[seat];
        s.connected = false;
        s.goneUntil = Date.now() + secs * 1000;
        clearTimeout(s.grace);
        s.grace = setTimeout(() => {
            if (match.asleep) callOff(match);
            else if (!s.away) finish(match, other(seat), 'disconnect');
        }, secs * 1000);
    }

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
            if (s.raid) Promise.resolve(deps.undoRaid?.(s.raid.id)).catch(() => {});   // (a crew battle's attack: theirs to make again)
        }
        console.log(`[Online] Match ${match.id} called off after a restart`);
    }

    /** The server is stopping: nothing moves any more. → the matches in play, as kept, and the ones just being paid out. */
    function freeze() {
        frozen = true;
        const out = [];
        for (const match of matches.values()) {
            clearTimeout(match.timer);
            for (const s of Object.values(match.seats)) clearTimeout(s.grace);
            out.push({ id: match.id, mode: match.mode, startedAt: match.startedAt, challenge: match.challenge || null, arena: match.arena,
                series: match.series || null, story: match.story || null, record: match.record, print: keep.fingerprint(match.state, viewFor),
                seats: Object.fromEntries(Object.entries(match.seats).map(([k, s]) => [k, keep.seatToKeep(s, sockets.get(s.playerId))])) });
        }
        return { matches: out, ending: [...[...ending].map(e => e.done), ...paying] };
    }

    /** ...and it's back: the matches played back in, asleep until one of their players is here again. */
    async function thaw(list) {
        const { DuelState } = await engine;
        const total = { back: 0, lost: 0 };
        for (const kept of list) {
            const { print, seats, ...rest } = kept;
            const match = { ...rest, over: false, timer: null, asleep: true, seats: {} };
            for (const seat of ['player', 'opponent']) {
                const { contractDone, idle, ...e } = seats[seat];
                match.seats[seat] = { ...newSeat(e), contract: e.contractRow ? contracts.tracker(e.contractRow) : null };
            }
            matches.set(match.id, match);
            try {
                keep.playBack(match, DuelState, (m, events) => {
                    count(m, events);
                    for (const [k, s] of Object.entries(m.seats)) if (s.contract && seats[k].contractDone && contracts.doneNow(s.contract)) s.contract.done = true;   // (counted no further, as it was)
                });
                if (keep.fingerprint(match.state, viewFor) !== print) throw new Error("it doesn't come out the same");
            } catch (err) {
                console.log(`[Online] Match ${match.id} (${match.mode}, from ${match.record.version || '?'}) can't go on: ${err.message}`);
                callOff(match);
                total.lost += 1;
                continue;
            }
            for (const [seat, s] of Object.entries(match.seats)) {
                s.idle = seats[seat].idle || 0;
                if (s.contract) s.contract.done = !!seats[seat].contractDone;
                if (s.bot) continue;
                byPlayer.set(s.playerId, match);
                dropped(match, seat, deps.backSecs ?? keep.BACK_SECS);
                if (s.away) s.goneUntil = 0;   // (nobody's told to wait for them)
            }
            total.back += 1;
        }
        return total;
    }

    // ── Spectators ──
    function spectatorStart(match, id, seat) {
        emitTo(id, 'mp:start', {
            matchId: match.id, mode: match.mode, resync: true, spectate: true, arena: match.arena,
            you: profileOf(match.seats[seat]), opponent: profileOf(match.seats[other(seat)]),
            view: forSeat(viewFor(match.state, 'spectator'), seat),
            clock: Math.max(0, Math.round(((match.clockEnds || Date.now()) - Date.now()) / 1000)) || TURN_SECS,
        });
    }

    function tellWatchers(match) {
        const count = match.spectators?.size || 0;
        for (const seat of ['player', 'opponent']) emitTo(match.seats[seat].playerId, 'mp:spectators', { matchId: match.id, count });
    }

    function stopWatching(id) {
        const w = watching.get(id);
        if (!w) return;
        watching.delete(id);
        w.match.spectators?.delete(id);
        if (!w.match.over) tellWatchers(w.match);
    }

    /** `playerId` won't rematch: their opponent is told, and neither can ask any more. */
    function declineRematch(playerId, message) {
        const r = rematchable.get(playerId);
        if (!r) return;
        rematchable.delete(playerId);
        rematchable.delete(r.opp);
        rematchAsks.delete(playerId);
        rematchAsks.delete(r.opp);
        if (r.until >= Date.now()) emitTo(r.opp, 'mp:rematch_declined', { message });
    }

    function leaveQueue(playerId) {
        const i = queue.findIndex(e => e.playerId === playerId);
        if (i >= 0) clearTimeout(queue.splice(i, 1)[0].ghostTimer);
        return i >= 0;
    }

    /** Into the queue, and told so. With nobody there for a while, they're offered ghosts (and go on waiting). */
    function enqueue(entry) {
        queue.push(entry);
        emitTo(entry.playerId, 'mp:queued', { position: queue.filter(e => e.mode === entry.mode).length, ranked: entry.mode === 'ranked' });
        entry.ghosts = null;
        clearTimeout(entry.ghostTimer);
        if (deps.ghosts) entry.ghostTimer = setTimeout(() => offerGhosts(entry).catch(err => console.error('[Online] Ghosts failed:', err.message)),
            (deps.ghostSecs ?? ghosts.AFTER_SECS) * 1000);
    }

    // ── Ghosts (economy/ghosts.js): other players' decks, played by the CPU ──
    /** Up to three of them to pick from, of different clans where there are any. */
    async function offerGhosts(entry) {
        const found = [], more = [];
        for (const who of await deps.ghosts(entry.playerId, entry.profile.level)) {
            if (found.length >= ghosts.OFFERED || !queue.includes(entry)) break;
            const g = await prepare(who.id).then(x => ({ ...x, wins: Number(who.wins) || 0, losses: Number(who.losses) || 0 }), () => null);   // (a deck that can't be played: the next)
            if (g) (found.some(f => f.profile.clan === g.profile.clan) ? more : found).push(g);
        }
        found.push(...more.slice(0, ghosts.OFFERED - found.length));
        if (!found.length || !queue.includes(entry)) return;   // (they've left, or found somebody)
        entry.ghosts = found;
        emitTo(entry.playerId, 'mp:ghosts', { ranked: entry.mode === 'ranked', ghosts: found.map(g => ({
            id: g.playerId, username: g.profile.username, level: g.profile.level, avatar_url: g.profile.avatar_url,
            title: g.profile.title || null, border_tier: g.profile.border_tier || null, rank: g.profile.rank || null,
            clan: g.profile.clan || null, clan_level: g.profile.clan_level || null, leader: g.setup.leader || null,
            wins: g.wins, losses: g.losses })) });
    }

    /** One of the ghosts they were offered: out of the queue and at it. */
    async function startGhost(me, id) {
        const entry = queue.find(e => e.playerId === me);
        const g = entry?.ghosts?.find(x => x.playerId === id);
        if (!g) throw new Error('That ghost has gone. Search again for others.');
        leaveQueue(me);
        const { playerId, setup, profile } = g;
        await startMatch(entry, { playerId: `cpu:${randomUUID()}`, bot: true, ghost: playerId, level: ghosts.levelFor(entry.profile.level), setup,
            profile: { ...profile, username: `${profile.username}'s ghost`, bot: true, subtitle: 'GHOST  ·  PLAYED BY THE CPU' } }, 'cpu_ghost');
    }

    // ── Crew battles (economy/crewBattles.js): a rival's own deck, played by the CPU ──
    const attacking = new Set();   // (players whose attack is being set up: a second press does nothing)
    async function startRaid(me, target) {
        if (!deps.beginRaid || attacking.has(me)) return;
        attacking.add(me);
        let raid = null;
        try {
            const entry = await prepare(me);
            raid = await deps.beginRaid(me, String(target ?? ''));
            // Their deck as it is now; one that can't be played (or a ghost at rest): one of their clan's in its place
            const own = raid.owner ? await prepare(raid.owner).catch(() => null) : null;
            const { cpuDeck } = await cpuDecks;
            const by = `${raid.crew.name.toUpperCase()}  ·  PLAYED BY THE CPU`;
            await startMatch(entry, { playerId: `cpu:${randomUUID()}`, bot: true, level: ghosts.levelFor(entry.profile.level), raid,
                ...(own ? { ghost: raid.owner, setup: own.setup } : { setup: cpuDeck(raid.clan) }),
                profile: own ? { ...own.profile, username: `${own.profile.username}'s ghost`, bot: true, subtitle: by }
                    : { username: raid.name, level: raid.level || 1, avatar_url: raid.avatar || 'cpu', bot: true, subtitle: by, crew: raid.crew } }, 'cpu_crew');
            raid = null;
        } finally {
            attacking.delete(me);
            if (raid) await deps.undoRaid?.(raid.id)?.catch?.(() => {});   // (it never started: not one of their attacks)
        }
    }

    function register(socket, playerData) {
        const me = playerData.playerId;
        sockets.set(me, socket);

        // Casual, or Ranked ({ ranked: true }): two queues, each matched only with itself. Ranked is
        // player against player only (from level 5) and moves Rank Points.
        socket.on('mp:queue', async ({ ranked } = {}) => {
            const mode = ranked === true ? 'ranked' : 'casual';
            const waiting = () => queue.filter(e => e.mode === mode).length;
            if (byPlayer.has(me)) return resync();   // (they're in a match still: back into it)
            if (busy(me)) return socket.emit('mp:error', { message: 'You are already in a match.' });
            const queued = queue.find(e => e.playerId === me);
            if (queued?.mode === mode) return socket.emit('mp:queued', { position: waiting(), ranked: mode === 'ranked' });
            leaveQueue(me);   // (in the other queue: this one replaces it)
            let entry;
            try {
                entry = { ...await prepare(me), mode };
            } catch (err) {
                return socket.emit('mp:error', { message: err.message || 'Could not load your deck.' });
            }
            if (mode === 'ranked' && Number(entry.profile.level || 1) < RANKED_LEVEL) {
                return socket.emit('mp:error', { message: `Ranked Brawl unlocks at level ${RANKED_LEVEL}.` });
            }
            const rival = queue.find(e => e.playerId !== me && e.mode === mode);
            if (rival) {
                leaveQueue(rival.playerId);
                startRps(rival, entry, mode);
            } else {
                enqueue(entry);
            }
        });

        // A match against the server CPU (VS CPU; Ranked is against players only: mp:queue)
        // challenge: this week's challenge (shared/challenges.js): its rules twist, against a Hard CPU
        // district: started from the turf map (arena is the district): the CPU is the gang running it, as
        // hard as its star rating (difficulty is ignored)
        // story: { campaign, chapter, deck: 'story' | 'mine' }: a Story Mode chapter, alone
        socket.on('mp:cpu', async ({ ranked, difficulty, challenge, arena, district, story } = {}) => {
            if (busy(me)) return socket.emit('mp:error', { message: 'You are already in a match.' });
            if (ranked === true) {   // (an older game's Ranked button)
                return socket.emit('mp:error', { message: 'Ranked Brawl is against other players now. Update the game to play it.' });
            }
            leaveQueue(me);
            try {
                if (story && typeof story === 'object') return await startStory(me, story);
                const entry = await prepare(me);
                if (challenge === true) {
                    const { weeklyChallenge } = await import('../../shared/challenges.js');
                    await startMatch(entry, await cpuSeat(false, 'hard', me), 'cpu_challenge', null, weeklyChallenge(), arena);
                    return;
                }
                const gang = ranked !== true && district === true && typeof arena === 'string' ? deps.districtGang?.(arena) || null : null;
                const level = ranked === true ? 'hard' : gang?.ai || (['easy', 'normal', 'hard'].includes(difficulty) ? difficulty : 'normal');
                const rules = gang ? { ...(gang.morale ? { morale: { opponent: gang.morale } } : {}), ...(gang.edge ? { edge: { opponent: gang.edge } } : {}) } : null;
                await startMatch(entry, await cpuSeat(ranked === true, level, me, gang), ranked === true ? 'cpu_ranked' : 'cpu', null, null, arena, rules);
            } catch (err) {
                socket.emit('mp:error', { message: err.message || 'Could not start the match.' });
            }
        });

        // One of the ghosts offered while nobody's in the queue (mp:ghosts)
        socket.on('mp:ghost', async ({ id } = {}) => {
            if (busy(me)) return;   // (somebody real turned up as they picked: that match is on)
            try {
                await startGhost(me, id);
            } catch (err) {
                socket.emit('mp:error', { message: err.message || 'Could not start the match.' });
            }
        });

        // One of the week's attacks in the crew battle: target is one of the rivals GET /api/crews/battle named
        socket.on('mp:crew', async ({ target } = {}) => {
            if (busy(me)) return socket.emit('mp:error', { message: 'You are already in a match.' });
            leaveQueue(me);
            try {
                await startRaid(me, target);
            } catch (err) {
                socket.emit('mp:error', { message: err.message || 'Could not start the match.' });
            }
        });

        // Emotes go to the opponent only (a CPU doesn't read them)
        socket.on('mp:emote', ({ matchId, key } = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== matchId || match.over || !EMOTES.includes(key)) return;
            const seat = match.seats.player.playerId === me ? 'player' : 'opponent';
            const s = match.seats[seat];
            const now = Date.now();
            if (now - (s.lastEmote || 0) < EMOTE_GAP_MS || (s.emotes || 0) >= MAX_EMOTES) return;
            s.lastEmote = now;
            s.emotes = (s.emotes || 0) + 1;
            emitTo(match.seats[other(seat)].playerId, 'mp:emote', { matchId, key });
        });

        // Playing with the arena (throwing its things about, clicking its scenery): the other player sees it
        socket.on('mp:arena', (data = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== data?.matchId || match.over) return;
            const seat = match.seats.player.playerId === me ? 'player' : 'opponent';
            const play = arenaPlay(match.seats[seat], data);
            if (play) emitTo(match.seats[other(seat)].playerId, 'mp:arena', { matchId: match.id, ...play });
        });

        socket.on('mp:cancel', () => {
            leaveQueue(me);
            socket.emit('mp:cancelled', {});
        });

        socket.on('mp:challenge', ({ targetPlayerId } = {}) => {
            if (typeof targetPlayerId !== 'string' || targetPlayerId === me) return;
            const target = sockets.get(targetPlayerId);
            // A friend whose game isn't on screen hears about it on their phone, if they have one (utils/push.js)
            const friend = async () => { try { return !deps.areFriends || await deps.areFriends(me, targetPlayerId); } catch { return false; } };
            if (!target?.connected) {
                return (async () => {
                    const sent = (await friend()) && await phoneInvite(targetPlayerId, `${playerData.username} wants to brawl`,
                        'Open Alleyway Brawlers and challenge them back.');
                    if (sent) socket.emit('mp:notice', { message: "They're offline. We've sent a notification to their phone." });
                    else socket.emit('mp:error', { message: 'That player is offline.' });
                })();
            }
            if (busy(targetPlayerId)) return socket.emit('mp:error', { message: 'That player is in a match.' });
            challenges.set(`${me}:${targetPlayerId}`, Date.now() + CHALLENGE_SECS * 1000);
            emitTo(targetPlayerId, 'mp:challenge', { fromPlayerId: me, fromUsername: playerData.username });
            if (target.data?.background) {   // (a phone with the game minimized: it can't show the pop-up until it's back)
                friend().then((f) => f && phoneInvite(targetPlayerId, `${playerData.username} challenges you`,
                    `Open the game within ${CHALLENGE_SECS} seconds to take them on.`));
            }
            socket.emit('mp:challengeSent', { targetPlayerId });
        });

        socket.on('mp:decline', ({ fromPlayerId } = {}) => {
            if (challenges.delete(`${fromPlayerId}:${me}`)) {
                emitTo(fromPlayerId, 'mp:declined', { byUsername: playerData.username });
            }
        });

        socket.on('mp:accept', async ({ fromPlayerId } = {}) => {
            const key = `${fromPlayerId}:${me}`;
            const expires = challenges.get(key);
            challenges.delete(key);
            if (!expires || expires < Date.now()) return socket.emit('mp:error', { message: 'That challenge has expired.' });
            if (busy(me) || busy(fromPlayerId)) return socket.emit('mp:error', { message: 'A player is already in a match.' });
            leaveQueue(me);
            leaveQueue(fromPlayerId);
            try {
                const [a, b] = await Promise.all([prepare(fromPlayerId), prepare(me)]);
                startRps(a, b, 'friendly');
            } catch (err) {
                socket.emit('mp:error', { message: err.message || 'Could not start the match.' });
                emitTo(fromPlayerId, 'mp:error', { message: err.message || 'Could not start the match.' });
            }
        });

        // Rematch: both players ask (the second ask starts it, with Scissors Paper Rock again): the next
        // game of a Casual or Ranked series still being decided, or another friendly
        socket.on('mp:rematch', async () => {
            const r = rematchable.get(me);
            if (!r || r.until < Date.now()) return socket.emit('mp:rematch_declined', { message: 'The rematch offer has expired.' });
            if (r.over) return socket.emit('mp:rematch_declined', { message: 'That was the best of 3: find a new opponent to play again.' });
            if (!sockets.get(r.opp)?.connected) return socket.emit('mp:rematch_declined', { message: 'Your opponent has left.' });
            if (busy(me) || busy(r.opp)) return socket.emit('mp:rematch_declined', { message: 'Your opponent is already in another match.' });
            if (rematchAsks.get(r.opp) !== me) {
                rematchAsks.set(me, r.opp);
                emitTo(r.opp, 'mp:rematch_offer', { fromUsername: playerData.username, ranked: r.mode === 'ranked', series: !!r.series, game: r.series ? r.series.games + 1 : 0 });
                return socket.emit('mp:rematch_sent', {});
            }
            rematchAsks.delete(me);
            rematchAsks.delete(r.opp);
            rematchable.delete(me);
            rematchable.delete(r.opp);
            leaveQueue(me);
            leaveQueue(r.opp);
            try {
                const [a, b] = await Promise.all([prepare(r.opp), prepare(me)]);
                startRps(a, b, r.mode || 'friendly', r.series);
            } catch (err) {
                for (const id of [me, r.opp]) emitTo(id, 'mp:rematch_declined', { message: err.message || 'Could not start the rematch.' });
            }
        });

        // Declining an offer, or leaving the results screen
        socket.on('mp:rematch_decline', () => declineRematch(me, 'Your opponent left.'));

        // Watch a friend's match (players are told how many are watching)
        socket.on('mp:spectate', async ({ targetPlayerId } = {}) => {
            if (typeof targetPlayerId !== 'string' || targetPlayerId === me) return;
            if (busy(me)) return socket.emit('mp:error', { message: "You can't watch while you're in a match." });
            const match = byPlayer.get(targetPlayerId);
            if ((!match || match.over) && rpsByPlayer.has(targetPlayerId)) {
                return socket.emit('mp:error', { message: 'Their match is about to start. Try again in a moment.' });
            }
            if (!match || match.over) return socket.emit('mp:error', { message: "They aren't in a match right now." });
            try {
                if (deps.areFriends && !(await deps.areFriends(me, targetPlayerId))) {
                    return socket.emit('mp:error', { message: 'You can only watch your friends.' });
                }
            } catch (err) {
                return socket.emit('mp:error', { message: 'Could not check your friends list.' });
            }
            if (match.over) return socket.emit('mp:error', { message: 'That match just ended.' });
            stopWatching(me);
            leaveQueue(me);
            const seat = match.seats.player.playerId === targetPlayerId ? 'player' : 'opponent';
            match.spectators ||= new Map();
            match.spectators.set(me, seat);
            watching.set(me, { match, seat });
            spectatorStart(match, me, seat);
            tellWatchers(match);
        });

        socket.on('mp:unspectate', () => stopWatching(me));

        socket.on('mp:action', ({ matchId, action } = {}) => act(me, matchId, action));

        socket.on('mp:rps_pick', ({ rpsId, pick } = {}) => rpsPick(me, rpsId, pick));
        socket.on('mp:rps_first', ({ rpsId, goFirst } = {}) => {
            const rps = rpsByPlayer.get(me);
            if (rps && rps.id === rpsId) rpsDecide(rps, me, goFirst !== false);
        });

        socket.on('mp:concede', ({ matchId } = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== matchId) return;
            const seat = match.seats.player.playerId === me ? 'player' : 'opponent';
            finish(match, other(seat), 'concede');
        });

        // A client (re)connecting mid-match asks for the board again
        async function resync({ matchId } = {}) {
            const w = watching.get(me);
            if (w && !w.match.over) return spectatorStart(w.match, me, w.seat);
            const match = byPlayer.get(me);
            if (!match) {
                // It ended while they were away: how, and what it paid (once that's settled)
                for (const e of [...ending]) if (e.ids.includes(me)) await e.done;
                const late = missed.take(me, matchId);
                if (late) return socket.emit('mp:over', late);
                return socket.emit('mp:none', { matchId, calledOff: !!matchId && calledOff.get(me) === matchId });
            }
            const seat = match.seats.player.playerId === me ? 'player' : 'opponent';
            const s = match.seats[seat];
            if (!s.connected) {
                s.connected = true;
                s.away = false;
                s.goneUntil = 0;
                clearTimeout(s.grace);
                emitTo(match.seats[other(seat)].playerId, 'mp:opponent', { status: 'back' });
                if (match.asleep || seatToAct(match.state) === seat) armTimer(match);   // (their clock starts again; the first one back after a restart wakes the match)
                match.asleep = false;
            }
            sendStart(match, seat, true);
        }
        socket.on('mp:resync', resync);

        socket.on('disconnect', (reason) => {
            if (sockets.get(me) !== socket) return;   // an older connection closing
            sockets.delete(me);
            leaveQueue(me);
            stopWatching(me);
            declineRematch(me, 'Your opponent has left.');
            const rps = rpsByPlayer.get(me);
            if (rps) rpsCancel(rps, me);
            const match = byPlayer.get(me);
            if (!match || match.over) return;
            const seat = match.seats.player.playerId === me ? 'player' : 'opponent';
            const s = match.seats[seat];
            s.connected = false;
            if (awayNotGone(reason)) {   // (the game minimized on a phone: its moves go on being played, AFK_FORFEIT decides)
                s.away = true;
                if (seatToAct(match.state) === seat) armTimer(match);
                return;
            }
            dropped(match, seat);
            if (seatToAct(match.state) === seat) armTimer(match);   // (their clock stops: nothing is played for them)
            emitTo(match.seats[other(seat)].playerId, 'mp:opponent', { status: 'disconnected', graceSecs: RECONNECT_SECS });
        });
    }

    return { register, isInMatch: (playerId) => busy(playerId), isBusyHere: busyHere, leaveQueue, notify: emitTo, freeze, thaw, _matches: matches };
}

/** An invite as a phone notification (utils/push.js, required here so tests without a database load this file).
 *  → whether the player has a phone to send it to. */
async function phoneInvite(playerId, title, body) {
    try {
        const push = require('../utils/push');
        if (!(await push.hasPhone(playerId))) return false;
        push.invite(playerId, title, body);
        return true;
    } catch {
        return false;
    }
}

/** A setup's card ids, leader and hideout too (veteran tiers). */
function deckIds(setup) {
    return [...new Set([...(setup?.deck || []), ...(setup?.hideout || [])].map(c => c?.id).concat(setup?.leader).filter(x => typeof x === 'string'))];
}

/** The clan most of a deck's cards belong to (achievements: wins with a clan). */
async function deckClan(setup) {
    const { getCard } = await engine;
    const count = {};
    for (const spec of setup?.deck || []) {
        const clan = getCard(spec?.id ?? spec)?.clan;   // (a CPU's deck is just the ids)
        if (clan && clan !== 'neutral') count[clan] = (count[clan] || 0) + 1;   // (Neutral cards aren't a clan)
    }
    return Object.keys(count).sort((a, b) => count[b] - count[a])[0] || null;
}

// ── Database-backed dependencies (production) ───────────────────────────────

/**
 * The player's active 40-card deck as rules-engine card specs (stats from the DB, rules from
 * the shared catalog), the promoted forms they own for its Strivers, and the deck's leader.
 */
async function loadSetupFromDb(pool, playerId) {
    const { getCard } = await engine;
    const { deckHideout } = require('../utils/deckHideout');
    const { rows: decks } = await pool.query(
        `SELECT id, leader_card_id, hideout_set FROM decks WHERE player_id = $1
         ORDER BY is_active DESC, updated_at DESC LIMIT 1`, [playerId]);
    if (!decks.length) return { error: 'You need a complete deck (40 to 60 cards) to play online.' };
    const { rows } = await pool.query(
        `SELECT c.id, c.name, c.card_type, c.authority, c.attack, c.defense, c.rarity, c.art_url,
                LEAST(dc.copies, pi.quantity) AS copies
         FROM   deck_cards dc
         JOIN   cards c             ON c.id = dc.card_id
         JOIN   player_inventory pi ON pi.card_id = c.id AND pi.player_id = $2
         WHERE  dc.deck_id = $1`, [decks[0].id, playerId]);
    const total = rows.reduce((s, r) => s + r.copies, 0);
    if (total < 40 || total > 60) return { error: 'You need a complete deck (40 to 60 cards) to play online.' };
    const spec = (r) => {
        const out = { id: r.art_url };
        for (const k of ['name', 'authority', 'attack', 'defense', 'rarity']) if (r[k] != null) out[k] = r[k];
        return out;
    };
    const deck = [];
    for (const r of rows) {
        if (!Object.keys(getCard(r.art_url)).length) {
            return { error: `${r.name} isn't playable online yet. Take it out of your deck to play.` };
        }
        if (r.card_type === 'gang_member' && Math.trunc(Number(getCard(r.art_url).level) || 1) > 1) {
            return { error: `${r.name} (level ${getCard(r.art_url).level}) waits in the Hideout: swap it for its level 1 card in the Deck Builder.` };
        }
        for (let i = 0; i < r.copies; i++) deck.push(spec(r));
    }
    // The Hideout the player chose in the Deck Editor (utils/deckHideout.js)
    const hideout = [];
    for (const r of await deckHideout(pool, decks[0], playerId)) {
        if (!Object.keys(getCard(r.art_url)).length) continue;   // (not playable by the rules yet)
        for (let i = 0; i < r.copies; i++) hideout.push(spec(r));
    }
    let leader = '';
    if (decks[0].leader_card_id) {
        const { rows: lr } = await pool.query('SELECT art_url FROM cards WHERE id = $1', [decks[0].leader_card_id]);
        if (lr.length && Object.keys(getCard(lr[0].art_url)).length) leader = lr[0].art_url;
    }
    return { deck, hideout, leader, deckId: decks[0].id };
}

async function loadProfileFromDb(pool, playerId) {
    const { rows } = await pool.query('SELECT username, level, avatar_url, banner, chosen_clan, title, card_back, rank, border FROM players WHERE id = $1', [playerId]);
    if (!rows[0]) return { username: 'Player', level: 1, avatar_url: null };
    const { titleText } = require('../economy/achievements');
    const { border, ...p } = rows[0];
    return { ...p, title: await titleText(p.title, playerId).catch(() => null),
        champion: await require('../economy/story').championsOf(playerId).catch(() => []),
        border_tier: await require('../economy/seasons').borderTier(playerId, border).catch(() => null),
        crew: await require('../economy/crews').badge(playerId).catch(() => null),
        showcase: await require('../economy/showcase').get(playerId).catch(() => []),
        showcase_looks: await require('../economy/showcase').looks(playerId).catch(() => ({})) };
}

/**
 * Play a recorded match again and return what `seat` saw: the mp:start message, every mp:update
 * and the mp:over result. complete is false if today's rules refuse a recorded move (a replay
 * from an older version of the game); it then stops there.
 */
// viewer: whose eyes ("spectator": a friend watching, both hands hidden); seat: whose side it's seen from
async function replaySteps(rec, seat, viewer = seat) {
    const { DuelState } = await engine;
    const st = new DuelState(rec.decks, rec.hideouts, rec.leaders, rec.first, rec.seed, rec.rules || {});
    st.start();
    // Snapshots (structuredClone): the view shares objects with the live state, which later moves change
    const view = () => structuredClone(forSeat(viewFor(st, viewer), seat));
    const pack = (events) => ({
        matchId: 'replay', view: view(),
        events: structuredClone(forSeat(events.map(ev => statsFilter(filterEvent(ev, viewer), viewer)), seat)),
    });
    const start = { matchId: 'replay', mode: rec.mode, resync: false, replay: true,
        you: rec.profiles[seat], opponent: rec.profiles[other(seat)], view: view() };
    const updates = [pack(st.takeEvents())];
    let complete = true;
    for (const [s, a] of rec.actions) {
        if (!st.doAction(s, a)) {
            complete = false;
            break;
        }
        updates.push(pack(st.takeEvents()));
    }
    const end = rec.end || {};
    const over = { matchId: 'replay', reason: end.reason || 'morale', turns: end.turns || st.turn,
        result: !end.winner ? 'draw' : end.winner === seat ? 'win' : 'loss' };
    return { start, updates, over, complete, version: rec.version || '' };
}

module.exports = { createOnlineService, loadSetupFromDb, loadProfileFromDb, swapSides, viewFor, filterEvent, statsFilter, replaySteps };
