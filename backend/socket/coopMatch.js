'use strict';

/**
 * TURF DEFENSE: two players together against a boss, a clan's leader at full power played by the
 * server CPU (server-authoritative like onlineMatch.js). The rules are the shared engine with seats
 * p1, p2 and boss on two teams; shared/turf.js builds the boss's deck and rules from
 * godot/data/bosses.json (its Morale, extra draws and Authority, and the phases that fire as its
 * Morale drops).
 *
 * Quick match: a player queues for a boss level they've unlocked (coop:queue {boss, level}); the
 * first two waiting for the same one are paired. Everyone else online hears that someone is looking
 * (coop:looking), so the other player can jump in. Each player sees the match from their own seat:
 * theirs is "player", their partner "ally", the boss "boss". A player who goes out watches on while
 * their partner fights; both win when the boss's Morale is gone, both lose when both are out.
 * Rewards are paid at the end, to both (economy/turf.js).
 *
 * Or with a friend: coop:invite {targetPlayerId, boss, level} sends them coop:invite; their
 * coop:invite_accept {fromPlayerId} starts the match for the two of them (each must have that level
 * open, as in the queue), coop:invite_decline tells the inviter. An invite lasts INVITE_SECS.
 *
 * Story Mode with a friend (shared/story.js, economy/story.js) runs here too: boss is 'story-<clan>', level the
 * chapter, and deck 'mine' plays your own deck (that clan's) instead of the one the story lends (coop:queue,
 * coop:invite, coop:invite_accept). A friend you invite may help with a chapter that isn't open to them yet.
 *
 * It opens with a comic, each reading at their own pace, and the first clock waits for it. Either can ask to skip it
 * (coop:scene {state: 'skip'}, or 'read' to take that back); once both have (or the other has read it: 'done'), it's
 * over for them (coop:go) and the clock starts afresh.
 *
 *   client → server  coop:queue {boss, level}, coop:leave, coop:action {matchId, action}, coop:scene {matchId, state},
 *                    coop:emote {matchId, key}, coop:concede {matchId}, coop:quit, coop:resync {matchId?}
 *                    coop:invite {targetPlayerId, boss, level}, coop:invite_accept {fromPlayerId},
 *                    coop:invite_decline {fromPlayerId}
 *   server → client  coop:queue {boss, level, since}, coop:left {reason}, coop:error {message}, coop:none {matchId, calledOff},
 *                    coop:invite {fromPlayerId, fromUsername, boss, level, boss_name, level_name},
 *                    coop:inviteSent {targetPlayerId, boss, level}, coop:inviteDeclined {byUsername},
 *                    coop:looking {username, boss, level, boss_name, level_name} (to everyone else),
 *                    coop:start {matchId, mode: 'coop', resync, boss: bossInfo, players: {player, ally, boss}, view, clock},
 *                    coop:update {matchId, events, view, clock, away}, coop:emote {matchId, key},
 *                    coop:scene {matchId, player, ally} (who's asked to skip), coop:go {matchId, clock, skipped},
 *                    coop:over {matchId, won, rewards, achievements, mastery, turns, boss, late} (late, calledOff: keep.js)
 */

const { randomUUID } = require('crypto');
const { awayNotGone } = require('./away');
const keep = require('./keep');   // (matches through a restart, and results for whoever was away)
const { arenaPlay } = require('./arenaPlay');   // (a click on the arena's scenery: what may be passed on)
const { viewFor, filterEvent, statsFilter } = require('./onlineMatch');
const { rename } = require('./ffaMatch');
const { arenaBonus } = require('../utils/arenas');   // (the district's arena: its effect for everyone)
const { weatherPlan } = require('../utils/weather');   // (and its weather)
const veterans = require('../economy/veterans');   // (card mastery quests: what each card did, counted from the events)

const TURN_SECS   = 90;
const STORY_OPENING_SECS = 120;   // added to a story match's first clock, for its opening cutscene
const SCENE_QUIET_SECS = 6;       // a partner whose game says nothing of the comic by then (an older one) isn't asked
const AWAY_SECS   = 15;
const AFK_FORFEIT = 8;
const RECONNECT_SECS = 60;
const BOT_MOVE_MS  = 450;
const BOT_EVENT_MS = 160;   // and this much more for each event its last move made (the players' screens animate them)
const BOT_MAX_MS   = 3200;
const LOOKING_GAP_MS = 60 * 1000;   // a player's "looking for a partner" news goes out at most this often
const INVITE_SECS = 60;
// Quick messages to your partner (no free text), at most one every EMOTE_GAP_MS and MAX_EMOTES a match
const EMOTES = ['boss', 'help', 'nice', 'tank', 'wait', 'thanks', 'go', 'gg'];
const EMOTE_GAP_MS = 2000;
const MAX_EMOTES = 60;

const engine = import('../../shared/duel/DuelState.js');
const cpu = import('../../shared/duel/DuelAI.js');
const turf = import('../../shared/turf.js');
const story = import('../../shared/story.js');

/** The fight a client asked for: a Turf Defense boss's level or a story chapter → {boss, lv} (null: there's none). */
async function fightOf(id, level) {
    const { isStory, chapterFight } = await story;
    if (isStory(id)) return chapterFight(id.slice('story-'.length), Number(level), 'coop');
    const { findBoss, bossLevel } = await turf;
    const boss = findBoss(String(id ?? ''));
    const lv = bossLevel(boss, level);
    return boss && lv ? { boss, lv } : null;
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

/** Seat → what `viewer` calls it: their own "player", their partner "ally", the boss "boss". */
function namesFor(viewer) {
    return { p1: viewer === 'p1' ? 'player' : 'ally', p2: viewer === 'p2' ? 'player' : 'ally', boss: 'boss' };
}

/** An action as `seat` named things → the engine's seat names. */
function actionFrom(action, seat) {
    const back = Object.fromEntries(Object.entries(namesFor(seat)).map(([s, n]) => [n, s]));
    const a = { ...action };
    if (typeof a.foe === 'string') a.foe = back[a.foe] ?? a.foe;
    if (typeof a.option === 'string' && back[a.option]) a.option = back[a.option];
    return a;
}

/**
 * @param {object} deps
 * @param {(playerId) => Promise<{deck, hideout, leader, deckId}|{error}>} deps.loadSetup
 * @param {(playerId) => Promise<object>} deps.loadProfile
 * @param {(playerId) => Promise<object>} deps.loadClears   {bossId: {level: {clears}}} (economy/turf.js)
 * @param {(args) => Promise<object>} deps.resolveTurf      {playerId, bossId, level, won, turns} → rewards
 * @param {(playerId) => boolean} [deps.isBusyElsewhere]    in another match or queue
 * @param {(playerId) => void} [deps.leaveOtherQueue]
 * @param {(a, b) => Promise<boolean>} [deps.areFriends]   invites go to friends only
 * @param {(m) => Promise<Array>} [deps.recordMatch]        achievements
 * @param {(playerId, clan, outcome) => Promise} [deps.masteryProgress]
 * @param {(playerId, cardIds) => Promise<object>} [deps.veteranTiers]  veteran cards' tiers {cardId: tier}
 * @param {(playerId, cardIds) => Promise<object>} [deps.veteranXp]  the cards' card XP {cardId: xp}
 * @param {(playerId, cardIds) => Promise<object>} [deps.veteranKos]  the cards' knockouts {cardId: kos}
 * @param {(playerId, cardIds, won, tracker) => Promise<Array>} [deps.recordVeterans]  cards played + what they did (veterans.track) → new veteran tiers
 * @param {(m) => Promise<object|null>} [deps.recordInfluence]  turf map influence won in the boss's district
 * @param {(deckId, outcome) => Promise} [deps.recordDeck]
 * @param {(playerId, questId, amount) => Promise} [deps.incrementDailyQuest]
 * @param {number} [deps.turnSecs] [deps.openingSecs] [deps.sceneQuietSecs] [deps.awaySecs] [deps.reconnectSecs] [deps.botMoveMs] [deps.botEventMs]  (tests)
 */
function createCoopService(io, deps) {
    const sockets = new Map();
    const queues = new Map();         // "boss:level" → [entry] waiting (in the order they came)
    const queued = new Map();         // playerId → its queue key
    const byPlayer = new Map();       // playerId → match (until they leave it)
    const matches = new Map();
    const missed = keep.missedResults();
    const calledOff = new Map();      // playerId → the id of a match of theirs a restart ended
    const ending = new Set();         // matches being paid out: { ids, done }
    let frozen = false;               // the server is stopping: nothing moves any more
    const lastLooking = new Map();    // playerId → when their last coop:looking went out
    const invites = new Map();        // "from:to" → {boss, level, expires}
    const emitTo = (id, ev, data) => sockets.get(id)?.emit(ev, data);
    const busy = (id) => queued.has(id) || byPlayer.has(id);
    const secs = (k, d) => deps[k] ?? d;

    function profileOf(e) {
        const p = e.profile || {};
        return { username: p.username, level: p.level, avatar_url: p.avatar_url, banner: p.banner || null, chosen_clan: p.chosen_clan || null, title: p.title || null,
            card_back: p.card_back || null, cpu: !!e.bot, boss: !!e.bot, vets: e.vets || {}, vet_xp: e.vetXp || {}, vet_kos: veterans.kosNow(e.vetKos, e.vet), anim: e.anim || [], covers: e.covers || {}, border_tier: p.border_tier || null };
    }

    // ── Quick match ──
    function leaveQueue(playerId, reason = '') {
        const key = queued.get(playerId);
        if (!key) return;
        queued.delete(playerId);
        const q = (queues.get(key) || []).filter(e => e.playerId !== playerId);
        if (q.length) queues.set(key, q);
        else queues.delete(key);
        if (reason) emitTo(playerId, 'coop:left', { reason });
    }

    /** How many are waiting for each boss level ({"archon:1": 1}): the Turf Defense screen shows it. */
    function waiting() {
        return Object.fromEntries([...queues.entries()].map(([k, q]) => [k, q.length]));
    }

    /** A story chapter's player: the lent deck, or their own if it's the campaign's clan. guest: helping a friend. */
    async function loadStoryEntry(playerId, boss, deck, guest) {
        const allowed = await deps.storyEntry(playerId, boss.story, boss.chapter, guest);
        if (allowed.error) return allowed;
        const [setup, profile] = await Promise.all([
            deck === 'mine' ? deps.loadSetup(playerId) : story.then(s => s.storyDeck(boss.story)), deps.loadProfile(playerId)]);
        if (setup.error) return setup;
        if (deck === 'mine' && await deckClan(setup) !== boss.story) return { error: "Your deck is another clan's: pick the story deck instead." };
        return { entry: { playerId, setup, profile, since: Date.now() } };
    }

    /** A player ready for a boss level (it's open to them, their deck loads): {entry} or {error}. */
    async function loadEntry(playerId, boss, lv, deck = '', guest = false) {
        const { bossLevel } = await turf;
        try {
            if (boss.story) return await loadStoryEntry(playerId, boss, deck, guest);
            const clears = await deps.loadClears(playerId);
            if (lv.level > 1 && !(clears?.[boss.id]?.[lv.level - 1]?.clears > 0)) {
                return { error: `Beat ${boss.name} on ${bossLevel(boss, lv.level - 1).name} first.` };
            }
            const [setup, profile] = await Promise.all([deps.loadSetup(playerId), deps.loadProfile(playerId)]);
            if (setup.error) throw new Error(setup.error);
            return { entry: { playerId, setup, profile, since: Date.now() } };
        } catch (err) {
            return { error: err.message || 'Could not load your deck.' };
        }
    }

    async function queue(me, socket, bossId, level, deck) {
        if (busy(me) || deps.isBusyElsewhere?.(me)) return socket.emit('coop:error', { message: 'You are already in a match.' });
        const fight = await fightOf(bossId, level);
        if (!fight) return socket.emit('coop:error', { message: 'That boss isn\'t on the streets.' });
        const { boss, lv } = fight;
        // (a story chapter someone is waiting in: helping them is open to everyone, as an invite is)
        const helping = !!boss.story && !!queues.get(`${boss.id}:${lv.level}`)?.some(e => e.playerId !== me);
        const got = await loadEntry(me, boss, lv, deck, helping);
        if (got.error) return socket.emit('coop:error', { message: got.error });
        const entry = got.entry;
        if (busy(me) || deps.isBusyElsewhere?.(me)) return;
        deps.leaveOtherQueue?.(me);
        const key = `${boss.id}:${lv.level}`;
        const q = queues.get(key) || [];
        const partner = q.find(e => e.playerId !== me && sockets.get(e.playerId)?.connected !== false);
        if (partner) {
            leaveQueue(partner.playerId);
            startMatch(boss, lv, [partner, entry]).catch(err => {
                console.error('[Turf] Start failed:', err);
                for (const e of [partner, entry]) emitTo(e.playerId, 'coop:error', { message: 'The match could not start.' });
            });
            return;
        }
        q.push(entry);
        queues.set(key, q);
        queued.set(me, key);
        socket.emit('coop:queue', { boss: boss.id, level: lv.level, since: entry.since });
        // Everyone else online hears it (their game shows a "join them" pop-up)
        if (Date.now() - (lastLooking.get(me) || 0) > LOOKING_GAP_MS) {
            lastLooking.set(me, Date.now());
            for (const [id, s] of sockets) {
                if (id !== me && !busy(id) && !deps.isBusyElsewhere?.(id)) {
                    s.emit('coop:looking', { username: entry.profile?.username || 'A player', boss: boss.id, level: lv.level,
                        boss_name: boss.name, level_name: lv.name });
                }
            }
        }
    }

    // ── With a friend ──
    const inMatch = (id) => byPlayer.has(id) || !!deps.isBusyElsewhere?.(id);

    async function invite(me, myName, socket, targetPlayerId, bossId, level, deck) {
        if (typeof targetPlayerId !== 'string' || targetPlayerId === me) return;
        const fight = await fightOf(bossId, level);
        if (!fight) return socket.emit('coop:error', { message: 'That boss isn\'t on the streets.' });
        const { boss, lv } = fight;
        if (inMatch(me)) return socket.emit('coop:error', { message: 'You are already in a match.' });
        const target = sockets.get(targetPlayerId);
        if (inMatch(targetPlayerId)) return socket.emit('coop:error', { message: 'That player is in a match.' });
        try {
            if (deps.areFriends && !(await deps.areFriends(me, targetPlayerId))) {
                return socket.emit('coop:error', { message: 'You can only invite your friends.' });
            }
        } catch (err) {
            return socket.emit('coop:error', { message: 'Could not check your friends list.' });
        }
        const mine = await loadEntry(me, boss, lv, deck);   // (the level is open to you and your deck is ready)
        if (mine.error) return socket.emit('coop:error', { message: mine.error });
        const title = `${myName} needs a partner`, body = `${boss.story ? 'Story Mode' : 'Turf Defense'} against ${boss.name} (${lv.name}). Open Alleyway Brawlers to join them.`;
        if (!target?.connected) {   // (not in the game: their phone hears about it, if they have one)
            if (await phoneInvite(targetPlayerId, title, body)) {
                return socket.emit('coop:notice', { message: "They're offline. We've sent a notification to their phone." });
            }
            return socket.emit('coop:error', { message: 'That player is offline.' });
        }
        if (target.data?.background) phoneInvite(targetPlayerId, title, body);   // (a phone with the game minimized)
        invites.set(`${me}:${targetPlayerId}`, { boss: boss.id, level: lv.level, deck, expires: Date.now() + INVITE_SECS * 1000 });
        emitTo(targetPlayerId, 'coop:invite', { fromPlayerId: me, fromUsername: myName, boss: boss.id, level: lv.level, story: boss.story || null,
            boss_name: boss.name, level_name: lv.name });
        socket.emit('coop:inviteSent', { targetPlayerId, boss: boss.id, level: lv.level });
    }

    async function acceptInvite(me, myName, socket, fromPlayerId, deck) {
        const key = `${fromPlayerId}:${me}`;
        const inv = invites.get(key);
        invites.delete(key);
        if (!inv || inv.expires < Date.now()) return socket.emit('coop:error', { message: 'That invite has expired.' });
        if (!sockets.get(fromPlayerId)?.connected) return socket.emit('coop:error', { message: 'Your friend went offline.' });
        if (inMatch(me) || inMatch(fromPlayerId)) return socket.emit('coop:error', { message: 'A player is already in a match.' });
        const fight = await fightOf(inv.boss, inv.level);
        if (!fight) return socket.emit('coop:error', { message: 'That boss isn\'t on the streets.' });
        const { boss, lv } = fight;
        const [theirs, mine] = await Promise.all([loadEntry(fromPlayerId, boss, lv, inv.deck), loadEntry(me, boss, lv, deck, true)]);
        if (mine.error) {
            emitTo(fromPlayerId, 'coop:error', { message: `${myName} can't join: ${mine.error}` });
            return socket.emit('coop:error', { message: mine.error });
        }
        if (theirs.error) {
            emitTo(fromPlayerId, 'coop:error', { message: theirs.error });
            return socket.emit('coop:error', { message: 'Your friend can\'t start that fight right now.' });
        }
        if (inMatch(me) || inMatch(fromPlayerId)) return socket.emit('coop:error', { message: 'A player is already in a match.' });
        for (const id of [fromPlayerId, me]) {
            leaveQueue(id);
            deps.leaveOtherQueue?.(id);
        }
        startMatch(boss, lv, [theirs.entry, mine.entry]).catch(err => {
            console.error('[Turf] Start failed:', err);
            for (const id of [fromPlayerId, me]) emitTo(id, 'coop:error', { message: 'The match could not start.' });
        });
    }

    // ── Match ──
    async function startMatch(boss, lv, players) {
        const { DuelState } = await engine;
        if (frozen) throw new Error('The server is restarting.');
        const { bossSetup, bossAnimated, turfRules, bossInfo } = await turf;
        const b = bossSetup(boss, lv);
        const humans = Math.random() < 0.5 ? players : [players[1], players[0]];
        const entries = {
            p1: humans[0], p2: humans[1],
            boss: { playerId: `cpu:${randomUUID()}`, bot: true, level: lv.ai || 'normal', setup: b, anim: bossAnimated(boss, b),   // (its main cards move)
                profile: { username: boss.name, level: lv.level, avatar_url: 'cpu' } },
        };
        for (const e of humans) {
            if (e.setup.lent) continue;   // (a lent story deck: none of these cards are the player's)
            const ids = [...(e.setup?.deck || []), ...(e.setup?.hideout || [])].map(c => c?.id).concat(e.setup?.leader).filter(x => typeof x === 'string');
            e.vets = await deps.veteranTiers?.(e.playerId, ids)?.catch?.(() => ({})) ?? {};
            e.vetXp = await deps.veteranXp?.(e.playerId, ids)?.catch?.(() => ({})) ?? {};
            e.vetKos = await deps.veteranKos?.(e.playerId, ids)?.catch?.(() => ({})) ?? {};
            e.anim = await deps.animatedCards?.(e.playerId, ids)?.catch?.(() => []) ?? [];
            e.covers = await deps.covers?.(e.playerId, ids)?.catch?.(() => ({})) ?? {};
        }
        const seats = ['p1', 'p2', 'boss'];
        const pick = (k) => Object.fromEntries(seats.map(s => [s, entries[s].setup[k]]));
        const seed = 1 + Math.floor(Math.random() * 2147483646);
        const edge = arenaBonus(boss.arena, 'coop');   // (the district's arena: its effect, as in Casual)
        const rules = { ...(edge ? { arena_bonus: edge } : {}), ...turfRules(boss, lv), weather: weatherPlan(boss.arena, 'coop') };
        const state = new DuelState(pick('deck'), pick('hideout'), pick('leader'), 'p1', seed, rules);
        const match = { id: randomUUID(), mode: 'coop', state, seats: {}, over: false, timer: null, startedAt: Date.now(),
            boss, lv, info: { ...bossInfo(boss, lv), ...(boss.story ? { story: boss.story, chapter: boss.chapter } : {}) },
            record: structuredClone({ decks: pick('deck'), hideouts: pick('hideout'), leaders: pick('leader'), first: 'p1', seed, rules, actions: [] }) };   // (to play it back after a restart: keep.js)
        for (const s of seats) match.seats[s] = newSeat(s, entries[s]);
        matches.set(match.id, match);
        for (const s of ['p1', 'p2']) byPlayer.set(entries[s].playerId, match);
        state.start();
        const events = state.takeEvents();
        for (const s of ['p1', 'p2']) sendStart(match, s, false);
        broadcast(match, events);
        console.log(`[Turf] ${humans.map(e => e.profile?.username).join(' + ')} vs ${boss.name} (${lv.name}) — ${match.id}`);
    }

    /** A player's (or the boss's) side of a match, with nothing counted yet. */
    const newSeat = (seat, e) => ({ settled: null, watching: !e.bot, ...e, seat, connected: true, grace: null, idle: 0, kos: 0, promotes: 0, awakens: 0,
        cardsPlayed: 0, damage: 0, played: new Set(), vet: veterans.tracker() });

    const seatOf = (match, playerId) => ['p1', 'p2'].find(s => match.seats[s].playerId === playerId);
    const partnerOf = (seat) => (seat === 'p1' ? 'p2' : 'p1');
    const toAct = (st) => (st.pending && st.pending.side ? st.pending.side : st.active);

    function viewOf(match, seat) {
        return rename(viewFor(match.state, seat), namesFor(seat));
    }

    function playersFor(match, seat) {
        const names = namesFor(seat);
        return Object.fromEntries(Object.keys(match.seats).map(s => [names[s], profileOf(match.seats[s])]));
    }

    /** The other people in a match: a player dropped (or came back), with how long they have. */
    function tellOthers(match, seat, data) {
        for (const [k, o] of Object.entries(match.seats)) {
            if (k !== seat && !o.bot && o.connected) emitTo(o.playerId, 'mp:opponent', data);
        }
    }

    function sendStart(match, seat, resync) {
        emitTo(match.seats[seat].playerId, 'coop:start', {
            matchId: match.id, mode: 'coop', resync, boss: match.info, players: playersFor(match, seat), view: viewOf(match, seat),
            arena: match.boss.arena, arenaBonus: match.state.rules.arena_bonus || null, weather: match.state.rules.weather || [],
            clock: Math.max(0, Math.round(((match.clockEnds || Date.now()) - Date.now()) / 1000)) || secs('turnSecs', TURN_SECS),
        });
    }

    /** What a move did, counted (achievements, quests, veterans). */
    function count(match, events) {
        const st = match.state;
        for (const ev of events) {
            for (const [seat, x] of Object.entries(match.seats)) if (x.vet) veterans.track(x.vet, ev, seat);
            const s = match.seats[ev.side];
            if (!s) continue;
            if (['summon', 'set', 'hustle'].includes(ev.type)) s.cardsPlayed += 1;
            if (ev.card?.id && ['summon', 'set', 'hustle', 'lasting', 'promote', 'awaken'].includes(ev.type)) s.played.add(ev.card.id);
            if (ev.type === 'promote') s.promotes += 1;
            if (ev.type === 'awaken') s.awakens += 1;
        }
        // A KO of the boss's characters counts for whoever was attacking at the time (the active player)
        for (const ev of events) if (ev.type === 'ko' && ev.side === 'boss' && match.seats[st.active] && st.active !== 'boss') match.seats[st.active].kos += 1;
    }

    function broadcast(match, events) {
        const st = match.state;
        match.lastEvents = events.length;
        count(match, events);
        const clock = st.winner ? 0 : armTimer(match);
        const away = !st.winner && match.seats[toAct(st)].idle > 0;
        for (const seat of ['p1', 'p2']) {
            const s = match.seats[seat];
            if (!s.watching) continue;
            const names = namesFor(seat);
            const allies = ['p1', 'p2'].filter(x => x !== seat);   // (your teammate: you see their hand and face-down cards)
            emitTo(s.playerId, 'coop:update', {
                matchId: match.id, clock, away,
                events: rename(events.map(ev => statsFilter(filterEvent(ev, seat, allies), seat, allies)), names),
                view: rename(viewFor(st, seat), names),
            });
        }
        if (st.winner) finish(match);
    }

    // ── A story mission's opening comic: skipped once both want it over ──
    const SCENES = ['read', 'skip', 'done'];

    function scene(playerId, matchId, state) {
        const match = byPlayer.get(playerId);
        if (!match || match.id !== matchId || match.over || !match.boss.story || match.open || !SCENES.includes(state)) return;
        const seat = seatOf(match, playerId);
        match.scene = { ...match.scene, [seat]: state };
        for (const s of ['p1', 'p2']) emitTo(match.seats[s].playerId, 'coop:scene', { matchId: match.id, player: match.scene[s] || 'read', ally: match.scene[partnerOf(s)] || 'read' });
        letIn(match);
    }

    /** The fight is on for both, if nobody is still reading who'd rather not be hurried. */
    function letIn(match) {
        if (match.over || match.open) return;
        const at = ['p1', 'p2'].map(s => match.seats[s].connected && !match.state.sides[s].out ? match.scene?.[s] || '' : 'done');
        const quiet = Date.now() - match.startedAt >= secs('sceneQuietSecs', SCENE_QUIET_SECS) * 1000;
        if (at.includes('') && at.includes('skip') && !quiet) {
            match.sceneTimer ??= setTimeout(() => { match.sceneTimer = null; letIn(match); }, secs('sceneQuietSecs', SCENE_QUIET_SECS) * 1000 + 50);
            return;
        }
        if (at.includes('read') || (at.includes('') && !(quiet && at.includes('skip')))) return;
        match.open = true;
        if (!match.moved) {   // (nobody has played yet: the first clock needn't wait any more)
            match.moved = true;
            if (!match.seats[toAct(match.state)].bot) armTimer(match);
        }
        const clock = Math.max(0, Math.round(((match.clockEnds || Date.now()) - Date.now()) / 1000)) || secs('turnSecs', TURN_SECS);
        for (const s of ['p1', 'p2']) emitTo(match.seats[s].playerId, 'coop:go', { matchId: match.id, clock, skipped: match.scene?.[s] === 'skip' });
    }

    function armTimer(match) {
        clearTimeout(match.timer);
        const s = match.seats[toAct(match.state)];
        if (s.bot) {
            // The boss moves at the pace the players' screens can show it
            const wait = Math.min(BOT_MAX_MS, secs('botMoveMs', BOT_MOVE_MS) + secs('botEventMs', BOT_EVENT_MS) * (match.lastEvents || 0));
            match.timer = setTimeout(() => botMove(match), wait);
            match.clockEnds = null;
            return secs('turnSecs', TURN_SECS);
        }
        // (Story Mode opens with a cutscene: the first clock waits for it)
        const opening = match.boss.story && !match.moved ? deps.openingSecs ?? (deps.turnSecs ? 0 : STORY_OPENING_SECS) : 0;
        const t = s.idle > 0 ? secs('awaySecs', AWAY_SECS) : secs('turnSecs', TURN_SECS) + opening;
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
        if (s.idle >= AFK_FORFEIT && !s.bot) {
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
        if (!match || match.id !== matchId || match.over) return emitTo(playerId, 'coop:error', { message: 'Match not found.' });
        const seat = seatOf(match, playerId);
        if (!action || typeof action !== 'object' || typeof action.kind !== 'string') {
            return emitTo(playerId, 'coop:error', { message: 'Invalid action.' });
        }
        const ok = move(match, seat, actionFrom(action, seat));
        if (!ok) {
            emitTo(playerId, 'coop:error', { message: 'That move is not allowed right now.' });
            return sendStart(match, seat, true);
        }
        match.seats[seat].idle = 0;
        match.moved = true;   // (the first clock had an opening to wait for)
        broadcast(match, match.state.takeEvents());
    }

    /** A player's result (once): rewards, achievements, clan mastery. */
    async function settle(match, seat) {
        const s = match.seats[seat];
        if (s.settled) return s.settled;
        const st = match.state;
        const won = st.winner !== '' && st.winner !== 'boss';
        const outcome = won ? 'win' : 'loss';
        s.settled = { won, rewards: null, achievements: [], mastery: null, veterans: [], turf: null };
        try {
            s.settled.rewards = match.boss.story ? await deps.resolveStory({ playerId: s.playerId, clan: match.boss.story, chapter: match.boss.chapter,
                won, turns: st.turn, difficulty: 'normal' }) : await deps.resolveTurf({ playerId: s.playerId, bossId: match.boss.id, level: match.lv.level, won, turns: st.turn });
        } catch (err) {
            console.error('[Turf] Rewards failed:', err.message);
        }
        if (s.setup?.deckId) deps.recordDeck?.(s.setup.deckId, outcome)?.catch?.(() => {});
        if (s.cardsPlayed > 0) deps.incrementDailyQuest?.(s.playerId, 'daily_play_10', Math.min(40, s.cardsPlayed))?.catch?.(() => {});
        if (s.setup?.lent) {   // (a lent story deck earns the story's own achievements, and no clan's)
            s.settled.achievements = await deps.checkAchievements?.(s.playerId)?.catch?.(() => []) ?? [];
            return s.settled;
        }
        const clan = await deckClan(s.setup);
        s.settled.achievements = await deps.recordMatch?.({
            playerId: s.playerId, outcome, mode: 'cpu_coop', difficulty: null,
            clan, kos: s.kos, promotes: s.promotes, awakens: s.awakens, morale: st.sides[seat].morale,
        })?.catch?.(() => []) || [];
        s.settled.mastery = await deps.masteryProgress?.(s.playerId, clan, outcome)?.catch?.(() => null) ?? null;
        s.settled.veterans = await deps.recordVeterans?.(s.playerId, [...(s.played || [])], won, s.vet)?.catch?.(() => []) ?? [];
        if (!match.boss.story) s.settled.turf = await deps.recordInfluence?.({ playerId: s.playerId, district: match.boss.arena, clan, mode: 'coop', outcome })?.catch?.(() => null) ?? null;
        return s.settled;
    }

    /** The match is over: paid and told. (Kept track of until that's done: a restart waits for it, and so does a player who comes back.) */
    function finish(match) {
        if (match.over || frozen) return;
        match.over = true;
        const end = { ids: ['p1', 'p2'].map(s => match.seats[s].playerId) };
        ending.add(end);
        end.done = wrapUp(match).catch(err => console.error('[Turf] A match failed to end:', err)).finally(() => ending.delete(end));
        return end.done;
    }

    async function wrapUp(match) {
        clearTimeout(match.timer);
        clearTimeout(match.sceneTimer);
        for (const s of Object.values(match.seats)) clearTimeout(s.grace);
        matches.delete(match.id);
        for (const seat of ['p1', 'p2']) {
            const s = match.seats[seat];
            await settle(match, seat);
            if (byPlayer.get(s.playerId) === match) byPlayer.delete(s.playerId);
            if (s.watching) {
                const news = { matchId: match.id, won: s.settled.won, boss: match.info,
                    players: playersFor(match, seat), rewards: s.settled.rewards, achievements: s.settled.achievements,
                    mastery: s.settled.mastery, veterans: s.settled.veterans, turf: s.settled.turf, turns: match.state.turn,
                    morale: { player: match.state.sides[seat].morale, ally: match.state.sides[partnerOf(seat)].morale, boss: match.state.sides.boss.morale } };
                missed.add(s.playerId, news);   // (handed over if they weren't there to hear it: coop:resync)
                emitTo(s.playerId, 'coop:over', news);
            }
        }
        console.log(`[Turf] Match ${match.id} over — ${match.state.winner === 'boss' ? match.boss.name : 'the crew'} won (turn ${match.state.turn})`);
    }

    function goOut(match, seat, reason) {
        if (match.over || frozen || match.state.sides[seat].out) return;
        concede(match, seat, reason);
        broadcast(match, match.state.takeEvents());
        if (match.scene) letIn(match);   // (nobody left to wait for)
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
        console.log(`[Turf] Match ${match.id} called off after a restart`);
    }

    function freeze() {
        frozen = true;
        const out = [];
        for (const match of matches.values()) {
            clearTimeout(match.timer);
            clearTimeout(match.sceneTimer);
            for (const s of Object.values(match.seats)) clearTimeout(s.grace);
            out.push({ id: match.id, mode: match.mode, startedAt: match.startedAt, boss: match.boss, lv: match.lv, info: match.info, record: match.record,
                print: keep.fingerprint(match.state, viewFor),
                seats: Object.fromEntries(Object.entries(match.seats).map(([k, s]) => [k, keep.seatToKeep(s, sockets.get(s.playerId))])) });
        }
        return { matches: out, ending: [...ending].map(e => e.done) };
    }

    /** The matches from before, asleep until one of their players is here again (a story's opening comic is over by then). */
    async function thaw(list) {
        const { DuelState } = await engine;
        const total = { back: 0, lost: 0 };
        for (const kept of list) {
            const { print, seats, ...rest } = kept;
            const match = { ...rest, over: false, timer: null, asleep: true, moved: true, open: true, seats: {} };
            for (const [seat, e] of Object.entries(seats)) match.seats[seat] = newSeat(seat, e);
            matches.set(match.id, match);
            try {
                keep.playBack(match, DuelState, count);
                if (keep.fingerprint(match.state, viewFor) !== print) throw new Error("it doesn't come out the same");
            } catch (err) {
                console.log(`[Turf] Match ${match.id} can't go on: ${err.message}`);
                callOff(match);
                total.lost += 1;
                continue;
            }
            for (const seat of ['p1', 'p2']) {
                const s = match.seats[seat];
                s.idle = seats[seat].idle || 0;
                if (!s.watching) continue;   // (they left for good: their share still comes at the end)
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

        socket.on('coop:queue', ({ boss, level, deck } = {}) => queue(me, socket, boss, level, deck));

        socket.on('coop:invite', ({ targetPlayerId, boss, level, deck } = {}) => invite(me, playerData.username, socket, targetPlayerId, boss, level, deck));
        socket.on('coop:invite_accept', ({ fromPlayerId, deck } = {}) => acceptInvite(me, playerData.username, socket, fromPlayerId, deck));
        socket.on('coop:invite_decline', ({ fromPlayerId } = {}) => {
            if (invites.delete(`${fromPlayerId}:${me}`)) emitTo(fromPlayerId, 'coop:inviteDeclined', { byUsername: playerData.username });
        });

        socket.on('coop:leave', () => {
            leaveQueue(me);
            socket.emit('coop:left', { reason: '' });
        });

        socket.on('coop:action', ({ matchId, action } = {}) => act(me, matchId, action));

        socket.on('coop:scene', ({ matchId, state } = {}) => scene(me, matchId, state));

        socket.on('coop:emote', ({ matchId, key } = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== matchId || match.over || !EMOTES.includes(key)) return;
            const s = match.seats[seatOf(match, me)];
            const now = Date.now();
            if (now - (s.lastEmote || 0) < EMOTE_GAP_MS || (s.emotes || 0) >= MAX_EMOTES) return;
            s.lastEmote = now;
            s.emotes = (s.emotes || 0) + 1;
            emitTo(match.seats[partnerOf(seatOf(match, me))].playerId, 'coop:emote', { matchId, key });
        });

        // A click on the arena's scenery: the partner sees it too
        socket.on('coop:arena', (data = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== data?.matchId || match.over) return;
            const seat = seatOf(match, me);
            const play = arenaPlay(match.seats[seat], data, ['poke']);
            if (play) emitTo(match.seats[partnerOf(seat)].playerId, 'coop:arena', { matchId: match.id, ...play });
        });

        socket.on('coop:concede', ({ matchId } = {}) => {
            const match = byPlayer.get(me);
            if (!match || match.id !== matchId) return;
            goOut(match, seatOf(match, me), 'concede');
        });

        // Leaving for good (out and done watching, or giving up): no more updates; the result still
        // comes when the match ends (rewards are paid either way)
        socket.on('coop:quit', () => {
            const match = byPlayer.get(me);
            if (!match) return;
            const seat = seatOf(match, me);
            match.seats[seat].watching = false;
            if (!match.over && !match.state.sides[seat].out) goOut(match, seat, 'concede');
            byPlayer.delete(me);
        });

        socket.on('coop:resync', async ({ matchId } = {}) => {
            const key = queued.get(me);
            if (key) {
                const [boss, level] = key.split(':');
                const e = (queues.get(key) || []).find(x => x.playerId === me);
                return socket.emit('coop:queue', { boss, level: Number(level), since: e?.since || Date.now() });
            }
            const match = byPlayer.get(me);
            if (!match || match.over) {
                for (const e of [...ending]) if (e.ids.includes(me)) await e.done;   // (it may be paying out right now)
                const late = missed.take(me, matchId);
                if (late) return socket.emit('coop:over', late);
                return socket.emit('coop:none', { matchId, calledOff: !!matchId && calledOff.get(me) === matchId });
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
        });

        socket.on('disconnect', (reason) => {
            if (sockets.get(me) !== socket) return;
            sockets.delete(me);
            leaveQueue(me);
            const match = byPlayer.get(me);
            if (!match || match.over) return;
            const seat = seatOf(match, me);
            const s = match.seats[seat];
            s.connected = false;
            if (match.state.sides[seat].out) return;
            if (match.scene) letIn(match);   // (their partner isn't kept in the comic for them)
            if (awayNotGone(reason)) {   // (the game minimized on a phone: its moves go on being played, the away rule decides)
                s.away = true;
                return;
            }
            tellOthers(match, seat, { status: 'disconnected', graceSecs: secs('reconnectSecs', RECONNECT_SECS), name: s.profile?.username || '' });
            s.grace = setTimeout(() => goOut(match, seat, 'disconnect'), secs('reconnectSecs', RECONNECT_SECS) * 1000);
        });
    }

    return { register, isBusy: busy, leaveQueue, waiting, freeze, thaw, _matches: matches };
}

/** The clan most of a deck's cards belong to (achievements and clan mastery). */
async function deckClan(setup) {
    const { getCard } = await engine;
    const count = {};
    for (const spec of setup?.deck || []) {
        const clan = getCard(typeof spec === 'object' ? spec.id : spec)?.clan;
        if (clan && clan !== 'neutral') count[clan] = (count[clan] || 0) + 1;   // (Neutral cards aren't a clan)
    }
    return Object.keys(count).sort((a, b) => count[b] - count[a])[0] || null;
}

module.exports = { createCoopService, namesFor, actionFrom, EMOTES };
