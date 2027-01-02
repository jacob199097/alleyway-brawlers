/**
 * DUEL STATE — the duel rules, run by the server for online matches.
 *
 * A line-by-line port of godot/scripts/duel/duel_state.gd (which runs CPU duels in the Godot
 * client). Keep the two in step: shared/duel/engine.test.mjs replays games recorded from the
 * Godot rules and checks this engine produces exactly the same events.
 *
 * Players act through doAction(side, action) with plain objects, e.g.
 *   { kind: 'summon', uid: 12, slot: 2, position: 'atk' }
 * Every change is recorded as an event (takeEvents()). Effects that say "you may"/"choose"
 * pause with `pending`, answered by { kind: 'choose', option } or { kind: 'discard', uid }.
 *
 * Free-for-all (FFA): pass 3-4 decks (seats in turn order, e.g. p1..p4) instead of player and
 * opponent. Every opponent is an enemy: attacks name the opponent they go at ({kind: 'attack', from,
 * target, foe}), effects on "an enemy" can pick any opponent's card, "enemies" hit them all, and an
 * effect on "your opponent" (discard, mill, Morale damage, face-down cards) hits the one being fought
 * (in a brawl) or the one its player chooses. A player at 0 Morale (or decked out) is out (their place
 * in `places`); their cards leave at the end of the action and the last one standing wins. Durations
 * that run "through the next turn" last a full round. With two players everything is as before.
 *
 * Teams (Turf Defense, rules.teams {seat: team}, rules.order the turn order): teammates aren't foes,
 * and a team wins when only its seats are left. rules.morale {seat: n} sets a seat's starting (and
 * most) Morale. rules.boss {seat, name, draw, authority, phases: [{below, label, fx}]}: the boss seat
 * draws and gets Authority extra each turn, and each phase's effects (Card Forge effects, run as the
 * boss) happen once when its Morale drops to "below" or less ("boss_phase" event); an effect with
 * each_foe: true hits every player (damage, drain, discard: once at each). rules.edge {seat: n}: that
 * seat gets n Authority extra each turn (the turf map's 4 and 5 star gangs).
 */

import { CARD_CATALOG } from '../cards.js';

export const START_MORALE = 6000;
export const MAX_AUTHORITY = 15;
export const HAND_LIMIT = 9;
export const OPENING_HAND = 5;
export const SECOND_PLAYER_AUTHORITY = 1; // going second: extra Authority on your first turn only
export const LEADER_DEFEAT_PENALTY = 0;   // Morale lost when a Dormant leader is defeated (none: it was never on the field)
export const FRONT = [0, 1, 2, 3, 4];
export const BACK = [5, 6, 7, 8, 9];
export const DIRECT = -1;
const NO_SLOT = -10;
const DORMANT_GIFTS = ['pierce', 'immune', 'untargetable', 'undead', 'lifesteal'];   // passives a Dormant leader can give your characters   // effects of a card that isn't on the field (a Hustle, a sprung Ambush)
// Ambushes with hand-written rules; any other Ambush with effects is a Card Forge Ambush (_springFx)
const HAND_AMBUSHES = ['no_witnesses_ambush', 'lion_ambush', 'kings_test'];
// What an "immune" passive keeps off a card
const IMMUNE_TO = ['poison', 'burn', 'bleed', 'shock', 'freeze', 'stasis', 'stun', 'blind', 'suppress', 'silence', 'bounty', 'charm', 'corrode', 'confuse'];
export const LEADER = -2;

// ── Card data ──────────────────────────────────────────────────────────────

export function getCard(id) {
    return CARD_CATALOG[id] ? structuredClone(CARD_CATALOG[id]) : {};
}

/** The form a card promotes into: promotesTo, or the next `_lvN` card (Hunter). */
export function nextForm(id) {
    const card = CARD_CATALOG[id];
    if (card && typeof card.promotesTo === 'string') return card.promotesTo;
    const m = /^(.*_lv)(\d)$/.exec(id);
    if (m) {
        const guess = `${m[1]}${Number(m[2]) + 1}`;
        if (CARD_CATALOG[guess]) return guess;
    }
    return '';
}

const clone = (o) => structuredClone(o);
const isEmpty = (o) => !o || Object.keys(o).length === 0;
const toInt = (v) => Math.trunc(Number(v ?? 0)) || 0;
// Keyword statuses (Card Forge effects); same rules as duel_state.gd
const FOREVER = 1000000;
const STATUS_TICKS = 3;
const STATUS_KEYS = ['poison', 'burn', 'bleed', 'corrode', 'freeze_until', 'stasis_until', 'silence_until', 'suppress_until', 'blind_until', 'confuse_until', 'bounty'];

export function other(side) {
    return side === 'player' ? 'opponent' : 'player';
}

export function isLion(c) {
    return c != null && c.clanTag === 'lion';
}

function attackValue(c) {
    return toInt(c.attack) + (c.downed ? 0 : 1);
}

/** Strongest first; ties go to the lower lane (same order as the Godot engine). */
function signed(v) {
    return (v > 0 ? '+' : '') + String(v);
}

function statText(mod) {
    const parts = [];
    if (toInt(mod.atk) !== 0) parts.push(`${signed(toInt(mod.atk))} ATK`);
    if (toInt(mod.def) !== 0) parts.push(`${signed(toInt(mod.def))} DEF`);
    return parts.length ? parts.join(' / ') : 'no change';
}

/** "ATK becomes 100 / DEF becomes 100" (a set_stats mod) */
function setText(mod) {
    const parts = [];
    if (mod.set_atk != null) parts.push(`ATK becomes ${mod.set_atk}`);
    if (mod.set_def != null) parts.push(`DEF becomes ${mod.set_def}`);
    return parts.length ? parts.join(' / ') : 'no change';
}

function strongestFirst(a, b) {
    const va = attackValue(a.card);
    const vb = attackValue(b.card);
    if (va !== vb) return vb - va;
    return a.slot - b.slot;
}

/** Cards of a condition's clan (if_clan; '' = any) */
function ofIfClan(cards, e) {
    const clan = String(e.if_clan ?? '');
    return cards.filter(x => clan === '' || x.clanTag === clan);
}

/** if_done ("If you do, ..."): an effect that follows on from the one before it becomes that
 *  effect's then (see _doFx), so it happens only if the one before did something. */
function foldIfDone(list) {
    if (!list.some(e => e && e.if_done)) return list;
    const out = [];
    for (const e of list) {
        if (e && typeof e === 'object' && e.if_done && out.length && out[out.length - 1] && typeof out[out.length - 1] === 'object') {
            let p = out[out.length - 1] = { ...out[out.length - 1] };
            while (p.then) p = p.then = { ...p.then };
            p.then = e;
        } else {
            out.push(e);
        }
    }
    return out;
}

export class DuelState {
    /**
     * @param {{player: Array, opponent: Array}} decks     card ids or {id, ...server stats}
     * @param {{player?: Array, opponent?: Array}} hideouts
     * @param {{player?: string, opponent?: string}} leaders
     * @param {string} first   'player' | 'opponent'
     * @param {number} seed    -1 keeps the given deck order (tests); otherwise decks are shuffled,
     *                         repeatably when seed > 0 (the server records it for replays)
     */
    // rules: a challenge's twist (shared/challenges.js): start_authority, start_morale,
    // opening_hand, pierce (every attack pierces). Same as duel_state.gd.
    constructor(decks, hideouts = {}, leaders = {}, first = 'player', seed = 0, rules = {}) {
        this.rules = { ...(rules || {}) };
        // Turn order: player, opponent; FFA seats by name (p1, p2, ...), whatever order they come in
        const keys = Object.keys(decks);
        const order = Array.isArray(this.rules.order) ? this.rules.order.map(String).filter(k => keys.includes(k)) : [];
        this.seats = order.length === keys.length ? order
            : keys.length === 2 && keys.includes('player') ? ['player', 'opponent'] : [...keys].sort();
        this.ffa = this.seats.length > 2;
        this.teams = this.rules.teams && typeof this.rules.teams === 'object' ? { ...this.rules.teams } : null;
        this.first = first;
        this.places = {};                  // FFA: side -> finishing place (1 = the winner)
        this._rand = seed > 0 ? seededRandom(seed) : Math.random;
        // Luck (coin flips, die rolls) has its own generator, the same in duel_state.gd: from the
        // match's seed (replays repeat), fixed for seed -1 (tests compare engines), else random
        this._luck = seededRandom(seed > 0 ? (seed ^ LUCK_SALT) >>> 0 : seed === -1 ? LUCK_TEST_SEED : Math.floor(Math.random() * 4294967296));
        this._luckLast = null;   // the last flip or roll: {won, value} (if_luck follows it)
        this._luckWait = null;   // a question an effect waits on (DOUBLE OR NOTHING, LOADED DICE, NEGATE): {uid, ask} (its "If tails" waits for it)
        this._roll = 1;          // the last die's value ("for each pip")
        this.turn = 1;
        this.active = first;
        this.phase = 'upkeep';
        this.winner = '';
        this.endReason = ''; // how the game ended: 'morale' or 'deck_out'
        this.pending = {};
        this._did = 0;
        this._attackCtx = null;
        this._underAttack = null;   // the character being attacked, until the attack is over (RESCUE)
        this.sides = {};
        this._events = [];
        this._uid = 0;
        this._asks = [];
        this._inAnswer = false;
        this._newAsks = [];
        this._fixedOrder = seed === -1; // never shuffle (tests compare engines)
        for (const side of this.seats) {
            const deck = decks[side].map(spec => this.makeCard(spec));
            if (seed !== -1) shuffle(deck, this._rand);
            const hideout = (hideouts[side] || []).map(spec => this.makeCard(spec));
            const field = Array(10).fill(null);
            const leaderId = leaders[side] || '';
            const leader = leaderId !== '' ? this.makeCard(leaderId) : null;
            if (leader) leader.influence = leader.influence != null ? toInt(leader.influence) : leader.base_defense;   // (Forge leaders set it; else DEF)
            // rules.leader_influence {seat: k}: that seat's leader starts with k times its Influence (a Turf Defense boss)
            const lk = Number((this.rules.leader_influence || {})[side]) || 0;
            if (leader && lk > 0) leader.influence = Math.round(leader.influence * lk);
            if (leader) leader.influence_max = leader.influence;
            const morale = toInt((this.rules.morale || {})[side]) || toInt(this.rules.start_morale) || START_MORALE;
            this.sides[side] = {
                morale, max_morale: morale,
                authority: toInt(this.rules.start_authority) || 1, authority_max: toInt(this.rules.start_authority) || 1,
                deck, hand: [], field, gutter: [], hideout,
                leader, leader_state: leader ? 'dormant' : 'none',
                brutus_bonus: 0, promoted: {}, mentor_used: false, turns: 0,
            };
        }
    }

    makeCard(spec) {
        const id = typeof spec === 'object' && spec ? String(spec.id) : String(spec);
        const c = getCard(id);
        if (typeof spec === 'object' && spec) {
            for (const key of Object.keys(spec)) if (key !== 'id') c[key] = spec[key];
        }
        this._uid += 1;
        c.uid = this._uid;
        c.id = id;
        for (const key of ['authority', 'level', 'rarity']) c[key] = toInt(c[key]);
        c.base_attack = toInt(c.attack);
        c.base_defense = toInt(c.defense);
        c.attack = c.base_attack;
        c.defense = c.base_defense;
        c.position = 'atk';
        c.face_down = false;
        c.downed = false;
        c.has_attacked = false;
        c.deployed_turn = 0;
        if (c.effectKey == null) c.effectKey = ''; // Card Forge cards may have no hand-written effect
        c.mods = [];
        return c;
    }

    /** The Daily Puzzle: a board laid out as it stands in the middle of a match, your turn, your Deployment phase (a line of
     *  shared/puzzles.json: { turn, sides: { player, opponent } }). Built on an empty match with seed -1. The cards are made in
     *  the same order as load_board in duel_state.gd: their uids must match, the server plays the game's moves over. */
    loadBoard(p) {
        const cards = (list) => (list || []).flatMap(x => Array.isArray(x) ? Array.from({ length: x[1] }, () => this.makeCard(x[0])) : [this.makeCard(x)]);
        for (const side of ['player', 'opponent']) {
            const b = p.sides[side];
            const s = this.sides[side];
            s.morale = toInt(b.morale);
            s.max_morale = START_MORALE;
            s.authority = toInt(b.authority);
            s.authority_max = toInt(b.authority_max);
            s.turns = Math.max(1, Math.floor(toInt(p.turn) / 2));
            s.hand = cards(b.hand);
            for (const f of FRONT) {
                const x = b.field[f];
                if (!x) continue;
                const c = this.makeCard(x.id);
                c.position = x.downed ? 'def' : String(x.position || 'atk');
                c.downed = !!x.downed;
                s.field[f] = c;
            }
            s.leader = this.makeCard(b.leader.id);
            s.leader.influence_max = s.leader.influence != null ? toInt(s.leader.influence) : s.leader.base_defense;
            s.leader.influence = toInt(b.leader.influence);
            s.leader_state = 'dormant';
            s.gutter = cards(b.gutter);
            s.hideout = cards(b.hideout);
            s.deck = cards(b.deck);
        }
        this.turn = toInt(p.turn);
        this.active = 'player';
        this.phase = 'deployment';
        this._recalc();
    }

    takeEvents() {
        const out = this._events;
        this._events = [];
        return out;
    }

    // ── Queries ────────────────────────────────────────────────────────────

    cardAt(side, slot) {
        return this.sides[side].field[slot];
    }

    characters(side) {
        const out = [];
        for (const slot of FRONT) {
            const c = this.sides[side].field[slot];
            if (c != null) out.push({ slot, card: c });
        }
        return out;
    }

    lionCount(side) {
        return this.characters(side).filter(e => isLion(e.card)).length;
    }

    leaderDormant(side) {
        return this.sides[side].leader_state === 'dormant';
    }

    canAct(side) {
        return this.winner === '' && isEmpty(this.pending) && side === this.active && !this.sides[side]?.out;
    }

    // ── Seats (two players, or FFA) ────────────────────────────────────────

    /** The opponents still in, in turn order after side (two players: just the other one). */
    foesOf(side) {
        const i = this.seats.indexOf(side);
        const out = [];
        for (let k = 1; k < this.seats.length; k++) {
            const s = this.seats[(i + k) % this.seats.length];
            if (!this.sides[s].out && !this._teammates(s, side)) out.push(s);
        }
        return out;
    }

    /** Teams: whether two seats play on the same side (never without teams). */
    _teammates(a, b) {
        return this.teams != null && a !== b && this.teams[a] != null && this.teams[a] === this.teams[b];
    }

    _alive() {
        return this.seats.filter(s => !this.sides[s].out);
    }

    /** The next seat still in after side. */
    _nextSeat(side) {
        const i = this.seats.indexOf(side);
        for (let k = 1; k <= this.seats.length; k++) {
            const s = this.seats[(i + k) % this.seats.length];
            if (!this.sides[s].out) return s;
        }
        return side;
    }

    /** Every seat, starting with this one. */
    _order(start) {
        const i = this.seats.indexOf(start);
        return this.seats.map((_, k) => this.seats[(i + k) % this.seats.length]);
    }

    /** How many more turns until the next turn of everyone else has passed (two players: 1). */
    _roundSpan() {
        return Math.max(1, this._alive().length - 1);
    }

    /** The opponent an effect on "your opponent" hits: in a brawl, the other side of it; otherwise
     *  the only one, or the one its player chooses (lowest Morale first). ok: which can be hit at all. */
    _withFoe(side, c, vs, ok, fn) {
        const foes = this.foesOf(side).filter(ok);
        if (!foes.length) return;
        const ctx = this._attackCtx;
        let fixed = null;
        if (vs && vs.side && vs.side !== side && foes.includes(vs.side)) fixed = vs.side;
        else if (ctx && ctx.side === side && foes.includes(ctx.foe)) fixed = ctx.foe;
        else if (ctx && ctx.foe === side && foes.includes(ctx.side)) fixed = ctx.side;
        else if (foes.length === 1) fixed = foes[0];
        if (fixed != null) {
            fn(fixed);
            return;
        }
        const order = [...foes].sort((a, b) => (this.sides[a].morale - this.sides[b].morale) || (this.seats.indexOf(a) - this.seats.indexOf(b)));
        this._ask(side, 'foe', `${c.name}: choose an opponent`, c, order.map(x => ({ id: x, label: x, side: x })), (x) => {
            if (this.sides[x] && !this.sides[x].out) fn(x);
        });
    }

    canDeployNow(side) {
        return this.canAct(side) && ['deployment', 'regroup'].includes(this.phase);
    }

    // Character classes: only Strivers PROMOTE; Heavies need some of your characters sacrificed
    // (tributeCost of them, 1-3; the Heavy takes one of their lanes). Same rules as duel_state.gd.
    static needsTribute(c) {
        return c != null && c.subtype === 'heavy';
    }

    /** How many characters a Heavy sacrifices (0: not a Heavy). */
    static tributesFor(c) {
        if (!DuelState.needsTribute(c)) return 0;
        return Math.min(3, Math.max(1, toInt(c.tributeCost ?? 1) || 1));
    }

    /** tribute: a slot (-1 none) or a list of slots. */
    static tributeList(tribute) {
        if (Array.isArray(tribute)) return tribute.map(toInt);
        const t = toInt(tribute ?? -1);
        return t >= 0 ? [t] : [];
    }

    /** One of your characters a deploy can send to the Gutter (a Heavy's sacrifice, or one deployed over). */
    canSacrifice(side, slot) {
        const t = FRONT.includes(slot) ? this.cardAt(side, slot) : null;
        return t != null && t.cardType !== 'leader' && !this.inStasis(t);
    }

    // Summon c into slot. A Heavy names the characters it sacrifices (tribute: their slots; it takes
    // one of their lanes). Anything else goes in an empty lane, or over one of your characters
    // (tribute: that slot), which goes to the Gutter.
    canSummon(side, c, slot, tribute = -1) {
        if (!this.canDeployNow(side) || c.cardType !== 'gang_member') return false;
        if (!FRONT.includes(slot) || this.sides[side].authority < this.costOf(side, c)) return false;
        const list = DuelState.tributeList(tribute);
        if (new Set(list).size !== list.length || !list.every(t => this.canSacrifice(side, t))) return false;
        if (DuelState.needsTribute(c)) return list.length === DuelState.tributesFor(c) && list.includes(slot);
        if (!list.length) return this.sides[side].field[slot] == null;
        return list.length === 1 && list[0] === slot;
    }

    canSummonSomewhere(side, c) {
        const n = DuelState.tributesFor(c);
        const fodder = FRONT.filter(t => this.canSacrifice(side, t));
        if (n > 0) return fodder.length >= n && this.canSummon(side, c, fodder[0], fodder.slice(0, n));
        return FRONT.some(slot => this.canSummon(side, c, slot) || this.canSummon(side, c, slot, slot));
    }

    // ── Continuous / Equip (same as duel_state.gd) ─────────────────────────
    static isLasting(c) {
        return !!c && ['hustle', 'ambush'].includes(String(c.cardType ?? '')) && ['continuous', 'equip'].includes(String(c.subtype ?? ''));
    }

    _lasting(side, sub = '') {
        const out = [];
        for (const b of BACK) {
            const c = this.sides[side].field[b];
            if (c != null && !c.face_down && DuelState.isLasting(c) && (sub === '' || String(c.subtype) === sub)) out.push({ slot: b, card: c });
        }
        return out;
    }

    _emptyBack(side) {
        const b = BACK.find(x => this.sides[side].field[x] == null);
        return b == null ? -1 : b;
    }

    _runLasting(side, when, def = null, vs = {}) {
        for (const x of this._lasting(side, 'continuous')) {
            if (this.winner !== '') return;
            if (this.sides[side].field[x.slot] === x.card && x.card !== def) this._runFx(side, x.slot, x.card, when, def, vs);
        }
    }

    /** Whose card it is: a CHARMED character fights for whoever charmed it, but goes back to its owner
     *  (to their Gutter, hand or deck if it leaves the field). */
    _ownerOf(side, c) {
        return c && c.charmed ? String(c.charmed.owner) : side;
    }

    /** A Continuous Ambush its owner may flip face-up (outside an attack): set on an earlier turn, not JAMMED. */
    canFlip(side, slot) {
        if (!BACK.includes(slot) || this.winner !== '' || !this.sides[side] || this.sides[side].out) return false;
        const a = this.cardAt(side, slot);
        return a != null && !!a.face_down && a.cardType === 'ambush' && DuelState.isLasting(a)
            && a.set_turn != null && toInt(a.set_turn) < this.turn && toInt(this.sides[side].jam_until ?? -1) < this.turn;
    }

    /** Flip a Continuous Ambush face-up: its "when sprung" effects happen (with no attacker) and it stays. */
    _flipSet(side, slot) {
        const a = this.cardAt(side, slot);
        this._spring(side, slot);
        this._effect(side, a, `${a.name} is flipped face-up`, slot);
        for (const e of this._fx(a, 'defend')) {
            if (this.winner !== '') return;
            if (this._fxCond(side, NO_SLOT, e, null)) this._doFx(side, NO_SLOT, a, e, {});
        }
        this._recalc();
    }

    /** On a player's turn, the others may flip their Continuous Ambushes (its start, and after they deploy). */
    _offerFlips() {
        for (const side of this.foesOf(this.active)) {
            const slots = BACK.filter(b => this.canFlip(side, b));
            if (!slots.length) continue;
            const options = [{ id: 'no', label: 'NOT NOW' },
                ...slots.map(b => ({ id: String(b), label: `FLIP ${String(this.cardAt(side, b).name).toUpperCase()}`, side, slot: b }))];
            this._ask(side, 'flip', 'Flip a Continuous Ambush face-up?', this.cardAt(side, slots[0]), options, (choice) => {
                const b = toInt(choice);
                if (choice !== 'no' && this.canFlip(side, b)) this._flipSet(side, b);
            });
        }
    }

    /** An Equip card (a Hustle that attaches to a character). */
    static isEquip(c) {
        return !!c && String(c.cardType ?? '') === 'hustle' && String(c.subtype ?? '') === 'equip';
    }

    _equipsOn(c) {
        const out = [];
        if (!c || c.uid == null) return out;
        for (const side of Object.keys(this.sides)) {
            for (const x of this._lasting(side, 'equip')) {
                if (toInt(x.card.equipped_to ?? -1) === toInt(c.uid)) out.push({ side, slot: x.slot, card: x.card });
            }
        }
        return out;
    }

    _equipTargets(side, c) {
        const out = [];
        for (const on of String(c.equip_to ?? 'ally') === 'enemy' ? this.foesOf(side) : [side]) {
            for (const x of this.characters(on)) {
                if (!this.inStasis(x.card) && (on === side || !this._noTarget(on, x.slot, x.card, c, side))) out.push({ side: on, slot: x.slot, card: x.card });
            }
        }
        return out;
    }

    _sweepEquips() {
        for (const side of Object.keys(this.sides)) {
            for (const x of this._lasting(side, 'equip')) {
                const to = toInt(x.card.equipped_to ?? -1);
                if (to < 0) continue;
                let on = false;
                for (const s2 of Object.keys(this.sides)) for (const y of this.characters(s2)) if (toInt(y.card.uid) === to) on = true;
                if (!on) {
                    this.sides[side].field[x.slot] = null;
                    delete x.card.equipped_to;
                    this.sides[side].gutter.push(x.card);
                    this._emit('ko', { side, slot: x.slot, card: clone(x.card) });
                }
            }
        }
    }

    // Ambushes and Hustles are set face-down in the back row. An Ambush is paid for when it's set;
    // a Hustle when it's activated, any time on your turn (setHustleSlot, canHustle).
    canSet(side, c, slot) {
        if (!this.canDeployNow(side) || !['ambush', 'hustle'].includes(c.cardType)) return false;
        if (!BACK.includes(slot) || this.sides[side].field[slot] != null) return false;
        return c.cardType === 'hustle' || this.sides[side].authority >= this.costOf(side, c);
    }

    /** The back-row slot of c if it's a Hustle set face-down there (-1: it isn't). */
    setHustleSlot(side, c) {
        if (c == null || c.cardType !== 'hustle' || !c.face_down) return -1;
        const b = BACK.find(x => this.sides[side].field[x] === c);
        return b == null ? -1 : b;
    }

    hustleReady(side, c) {
        switch (c.effectKey || '') {
            case 'lion_rescue': return this._downedLions(side).length > 0;
            case 'blood_scent': return this._promotableStrivers(side).length > 0;
        }
        return true;
    }

    canHustle(side, c) {
        // One set in the back row: in any phase you act in (the turn it was set too)
        const set = this.setHustleSlot(side, c);
        const now = set >= 0 ? this.canAct(side) && ['deployment', 'brawl', 'regroup'].includes(this.phase) : this.canDeployNow(side);
        if (!(now && c.cardType === 'hustle' && this.sides[side].authority >= this.costOf(side, c) && this.hustleReady(side, c))) return false;
        if (DuelState.isLasting(c)) return (set >= 0 || this._emptyBack(side) >= 0) && (String(c.subtype) !== 'equip' || this._equipTargets(side, c).length > 0);
        return this.cardCan(side, NO_SLOT, c, '*');
    }

    /** Whether any of card c's effects for a trigger would do something now (same as card_can). */
    cardCan(side, slot, c, when, vs = {}, def = null) {
        const list = this._fx(c, when);
        if (!list.length) return !(c.effects || []).length;
        return list.some(e => this.fxCan(side, slot, c, e, vs, def));
    }

    /** Whether effect e of card c would do anything now (same as fx_can in duel_state.gd). */
    fxCan(side, slot, c, e, vs = {}, def = null) {
        if (!this._fxCond(side, slot, e, def)) return false;
        if (String(e.per ?? '') !== '' && this._perCount(side, slot, e) <= 0) return false;
        const s = this.sides[side];
        const foes = this.foesOf(side).map(x => this.sides[x]);
        const mine = (x) => x !== c && this._fxKindOk(x, e);
        switch (String(e.do ?? '')) {
            case 'draw': case 'loot': return s.deck.length > 0;
            case 'search': return s.deck.some(mine);
            case 'recover': return s.gutter.some(x => !x.token && mine(x));   // (a token has no hand to go to)
            case 'revive': return this._roomFor(side) && (e.from === 'foe' ? foes.some(x => x.gutter.some(mine)) : s.gutter.some(mine));
            case 'exile_gutter': return foes.some(x => x.gutter.length > 0);
            case 'call': return this._roomFor(side) && s.deck.some(mine);
            case 'token': return this._roomFor(side) && !!CARD_CATALOG[String(e.token ?? '')];
            case 'discard': return foes.some(x => x.hand.length > 0);
            case 'mill': return foes.some(x => x.deck.length > 0);
            case 'mill_self': return s.deck.length > 0;
            case 'entomb': return s.deck.some(mine);
            case 'heal': return s.morale < toInt(s.max_morale ?? START_MORALE);
            case 'break_ambush': return foes.some(x => BACK.some(b => x.field[b] != null && x.field[b].face_down));
            case 'shatter': return foes.some(x => BACK.some(b => x.field[b] != null && !x.field[b].face_down));
            case 'wreck': return foes.some(x => BACK.some(b => x.field[b] != null));
            case 'influence': {
                const l = s.leader;
                return s.leader_state === 'dormant' && l != null && toInt(l.influence) < toInt(l.influence_max ?? l.influence);
            }
            case 'ramp': return s.authority_max < MAX_AUTHORITY;
            case 'jam': return foes.some(x => BACK.some(b => x.field[b] != null && x.field[b].cardType === 'ambush'));
            case 'barricade': return true;
            case 'tax': case 'debt': return foes.length > 0;
            case 'rally': return this.characters(side).some(x => x.card !== c);
            case 'reshuffle': return s.gutter.some(x => !x.token);
            case 'tribute_damage': return toInt(c.tribute_atk ?? 0) > 0;
            case 'attack_again': return this.cardAt(side, slot) === c && !!c.has_attacked && toInt(c.again_turn ?? 0) !== this.turn;
            case 'plunder': {   // PLUNDER from their hand, deck or Gutter (from their field: a target, below)
                const from = String(e.from ?? 'hand');
                if (from === 'hand') return foes.some(x => x.hand.some(y => this._fxKindOk(y, e)));
                if (from === 'deck') return foes.some(x => x.deck.length > 0);
                if (from === 'gutter') return foes.some(x => x.gutter.some(y => !y.token && this._fxKindOk(y, e)));
                break;
            }
        }
        if (!('target' in e)) return true;
        if (['charm', 'plunder'].includes(String(e.do ?? '')) && !this._roomFor(side)) return false;   // (no lane to take it to, nor a character to replace)
        const pool = { down: 'standing', stand: 'downed', force_def: 'attackers', force_atk: 'defenders', ready: 'spent', cleanse: 'statused', rewind: 'changed',
            promote_ally: 'promotable', charm: 'charmable', plunder: 'charmable', give_undead: 'unrisen', absorb: 'absorbable', shield: 'unshielded' }[String(e.do ?? '')] ?? 'any';
        let entries = this._fxTargets(side, slot, c, e, vs, pool);
        if (String(e.target ?? '') === 'enemy') entries = entries.filter(x => !this._noTarget(x.side, x.slot, x.card, c, side, slot));
        return entries.length > 0;
    }

    /** What a card in hand costs to play: its Authority, less any "cost_down" passives on the field. */
    costOf(side, c) {
        let off = 0;
        const s = this.sides[side];
        const add = (slot, src, when = 'passive') => {
            for (const e of this._fx(src, when)) {
                if (String(e.do ?? '') !== 'cost_down' || !this._fxCond(side, slot, e, null)) continue;
                if (String(e.clan ?? '') !== '' && c.clanTag !== String(e.clan)) continue;
                off += Math.max(1, toInt(e.amount ?? 1));
            }
        };
        for (const x of this.characters(side)) if (!x.card.face_down) add(x.slot, x.card);
        for (const x of this._lasting(side, 'continuous')) add(x.slot, x.card);
        if (s.leader_state === 'dormant' && s.leader != null) add(-1, s.leader, 'dormant');
        // An opponent's "cost_up" (TAX passives): your cards cost more
        let up = 0;
        for (const foe of this.foesOf(side)) {
            const more = (slot, src, when = 'passive') => {
                for (const e of this._fx(src, when)) {
                    if (String(e.do ?? '') !== 'cost_up' || !this._fxCond(foe, slot, e, null)) continue;
                    if (String(e.clan ?? '') !== '' && c.clanTag !== String(e.clan)) continue;
                    up += Math.max(1, toInt(e.amount ?? 1));
                }
            };
            for (const x of this.characters(foe)) if (!x.card.face_down) more(x.slot, x.card);
            for (const x of this._lasting(foe, 'continuous')) more(x.slot, x.card);
            const fs = this.sides[foe];
            if (fs.leader_state === 'dormant' && fs.leader != null) more(-1, fs.leader, 'dormant');
        }
        if (s.debt && toInt(s.debt.until) >= this.turn) up += toInt(s.debt.n);   // DEBT: an opponent's card made your next one cost more
        return Math.max(0, toInt(c.authority) - off + up);
    }

    /** A Card Forge passive of this kind that's switched on for the card in this slot (or null). */
    _passive(side, slot, c, kind, ok = null) {
        if (c == null || c.face_down) return null;
        for (const e of this._fx(c, 'passive')) {
            if (String(e.do ?? '') === kind && (ok == null || ok(e)) && this._fxCond(side, slot, e, null)) return e;
        }
        // A Dormant leader can give your characters PIERCE, immunity or "can't be targeted"
        const s = this.sides[side];
        if (DORMANT_GIFTS.includes(kind) && s && s.leader_state === 'dormant' && s.leader != null && s.leader !== c) {
            for (const e of this._fx(s.leader, 'dormant')) {
                if (String(e.do ?? '') === kind && (ok == null || ok(e)) && (String(e.clan ?? '') === '' || c.clanTag === String(e.clan))
                    && this._fxCond(side, -1, e, null)) return e;
            }
        }
        // Continuous cards give your characters the same gifts; an Equip gives its character any passive
        if (s && DORMANT_GIFTS.includes(kind)) {
            for (const x of this._lasting(side, 'continuous')) {
                for (const e of this._fx(x.card, 'passive')) {
                    if (String(e.do ?? '') === kind && (ok == null || ok(e)) && (String(e.clan ?? '') === '' || c.clanTag === String(e.clan))
                        && this._fxCond(side, x.slot, e, null)) return e;
                }
            }
        }
        for (const q of this._equipsOn(c)) {
            for (const e of this._fx(q.card, 'passive')) {
                if (String(e.do ?? '') === kind && (ok == null || ok(e)) && this._fxCond(q.side, q.slot, e, null)) return e;
            }
        }
        return null;
    }

    /** A Dormant leader's triggered effects ("While Dormant, at the start of your turn: ..."). */
    _leaderFx(side, when, def = null, vs = {}) {
        const s = this.sides[side];
        if (s.leader_state === 'dormant' && s.leader != null && this.winner === '') this._runFx(side, -1, s.leader, when, def, vs);
    }

    /** "no_down": this card can't be Downed while its owner controls another character. */
    _staysUp(side, slot, c) {
        return this._passive(side, slot, c, 'no_down') != null && this.characters(side).length > 1;
    }

    /** SHROUD (a Card Forge passive): until it attacks, it can't be attacked or targeted by its opponents' effects. */
    _shrouded(side, slot, c) {
        return c != null && !c.unshrouded && this._passive(side, slot, c, 'shroud') != null;
    }

    /** Whether an opponent's effect can't choose this character: it "can't be targeted", or it's SHROUDED
     *  (by: the card whose effect it is, at bySide / bySlot: one that ignores SHROUD can choose it). */
    _noTarget(side, slot, c, by = null, bySide = null, bySlot = NO_SLOT) {
        return !isEmpty(this._passive(side, slot, c, 'untargetable'))
            || (this._shrouded(side, slot, c) && !(by && this._ignores(bySide, bySlot, by, 'shroud')));
    }

    /** An "immune" passive that names BRACE, TAUNT or SHROUD (kind): this card ignores it. */
    _ignores(side, slot, c, kind) {
        return c != null && side != null && this._passive(side, slot, c, 'immune', im => Array.isArray(im.statuses) && im.statuses.includes(kind)) != null;
    }

    /** DEBT is paid: a card was played (it cost what it owed). */
    _payDebt(side) {
        const s = this.sides[side];
        if (s.debt) delete s.debt;
    }

    inStasis(c) { return c != null && toInt(c.stasis_until ?? 0) >= this.turn; }

    frozen(c) { return c != null && toInt(c.freeze_until ?? 0) >= this.turn; }

    statuses(c) {
        const out = ['poison', 'burn', 'bleed', 'corrode'].filter(k => c[k] !== undefined);
        if (this.frozen(c)) out.push('freeze');
        if (this.inStasis(c)) out.push('stasis');
        if (toInt(c.stun_until ?? 0) >= this.turn) out.push('stun');
        if (toInt(c.blind_until ?? 0) >= this.turn) out.push('blind');
        if (toInt(c.confuse_until ?? 0) >= this.turn) out.push('confuse');
        if (toInt(c.suppress_until ?? 0) >= this.turn) out.push('suppress');
        if (c.shield) out.push('shield');
        if (toInt(c.silence_until ?? 0) >= this.turn) out.push('silence');
        if (c.bounty) out.push('bounty');
        if (c.charmed) out.push('charm');
        if (c.undead_given) out.push('undead');
        if (this._equipsOn(c).length) out.push('equipped');
        // Just promoted or Awakened, or it paid with its attack: it can't attack this turn
        if (toInt(c.rest_turn ?? -1) === this.turn && c.has_attacked && !c.downed) out.push('resting');
        return out;
    }

    /** No attacks yet: until everyone has had a turn (turn 1; a free-for-all's whole first round).
     *  Turf Defense's boss goes last, after both players have had a turn, so it may attack on its first (a Story Mode foe, 1v1, keeps the ordinary rule).
     *  Same as no_attacks_yet in duel_state.gd. */
    noAttacksYet() {
        const round = this.ffa ? this.seats.length : 1;
        return this.turn <= (this.rules.boss && this.ffa ? round - 1 : round);
    }

    canAttackWith(side, slot) {
        if (!this.canAct(side) || this.phase !== 'brawl' || this.noAttacksYet() || !FRONT.includes(slot)) return false;
        const c = this.cardAt(side, slot);
        return c != null && c.position === 'atk' && !c.downed && !c.has_attacked && !c.face_down
            && toInt(c.stun_until ?? 0) < this.turn && toInt(c.suppress_until ?? 0) < this.turn && !this.frozen(c) && !this.inStasis(c);
    }

    // Any enemy character; DIRECT when none is still standing (empty row or only Downed);
    // the enemy LEADER whenever it is dormant. foe: which opponent (FFA; default: the first one).
    // from: the attacker's slot: INFILTRATE lets it attack DIRECT anyway (even past a Guard)
    attackTargets(side, foe = null, from = null) {
        foe = foe ?? this.foesOf(side)[0];
        if (foe == null || foe === side || !this.sides[foe] || this.sides[foe].out) return [];
        const att = from == null ? null : this.cardAt(side, from);
        // (STASIS and SHROUD: it can't be attacked and doesn't block a direct attack; one that ignores SHROUD sees it)
        const sees = this._ignores(side, from, att, 'shroud');
        // FLYING: only another FLYING character can attack it; to the rest it's out of reach (and doesn't block their direct attacks)
        const flies = att != null && this._passive(side, from, att, 'flying') != null;
        const foes = this.characters(foe).filter(e => !this.inStasis(e.card) && (sees || !this._shrouded(foe, e.slot, e.card))
            && (flies || this._passive(foe, e.slot, e.card, 'flying') == null));
        // TAUNT: a standing one must be attacked (no other character, no direct attack, not even INFILTRATE),
        // unless the attacker ignores TAUNT
        const taunts = foes.filter(e => !e.card.downed && this._passive(foe, e.slot, e.card, 'taunt'));
        if (taunts.length && !this._ignores(side, from, att, 'taunt')) return taunts.map(e => e.slot);
        // Elusive characters can't be attacked while their owner has another character that can be
        const open = foes.filter(e => !this._passive(foe, e.slot, e.card, 'elusive'));
        const pool = open.length ? open : foes;
        // A standing Guard must be attacked first
        const guards = pool.filter(e => !e.card.downed && this._passive(foe, e.slot, e.card, 'guard'));
        const sneak = att != null && this._passive(side, from, att, 'infiltrate') != null;
        if (guards.length) return guards.map(e => e.slot).concat(sneak ? [DIRECT] : []);
        const targets = pool.map(e => e.slot);
        if (sneak || !foes.some(e => !e.card.downed)) targets.push(DIRECT);
        if (this.leaderDormant(foe)) targets.push(LEADER);
        return targets;
    }

    canChangePosition(side, slot) {
        if (!this.canDeployNow(side) || !FRONT.includes(slot)) return false;
        const c = this.cardAt(side, slot);
        return c != null && !c.downed && !c.has_attacked && !this.frozen(c) && !this.inStasis(c)
            && c.deployed_turn !== this.turn && (c.position_turn ?? 0) !== this.turn;
    }

    canPromote(side, slot) {
        if (!this.canDeployNow(side) || !FRONT.includes(slot)) return false;
        const c = this.cardAt(side, slot);
        if (c == null || c.ability !== 'maya_promote' || c.face_down || c.downed || c.subtype !== 'striver' || this.inStasis(c)) return false;
        if (this.sides[side].promoted[slot] || !this._nextInHideout(side, c)) return false;
        return this.characters(side).some(e => e.slot !== slot && isLion(e.card) && e.card.authority >= c.authority);
    }

    canUseAbility(side, slot) {
        if (!this.canAct(side) || !['deployment', 'brawl', 'regroup'].includes(this.phase) || !FRONT.includes(slot)) return false;
        const c = this.cardAt(side, slot);
        if (c == null || c.ability !== 'maya_buff' || c.face_down || c.downed || this.inStasis(c)) return false;
        if ((c.ability_turn ?? 0) === this.turn) return false;
        return this.characters(side).some(e => e.slot !== slot && isLion(e.card));
    }

    // Activated abilities (Card Forge "When: Activate"): used from the card during your own turn, once
    // per turn each, paying the cost first. Which ones can be used now: 1 for the first "activate" effect, ...
    //   cost: '' | authority | morale | discard | sacrifice | exhaust; cost_n: how much
    activations(side, slot) {
        const out = [];
        if (!this.canAct(side) || !['deployment', 'brawl', 'regroup'].includes(this.phase) || !FRONT.includes(slot)) return out;
        const c = this.cardAt(side, slot);
        if (c == null || c.face_down) return out;
        if ((c.evolved_turn ?? -1) === this.turn) return out;   // a Striver that evolved this turn waits a turn
        let k = 0;
        for (const [e] of this.activateGroups(c)) {
            k++;
            if (((c.fx_used ?? {})['activate' + k] ?? -1) !== this.turn && this.fxCan(side, slot, c, e)
                && this._canPay(side, slot, c, e)) out.push(k);
        }
        return out;
    }

    /** A card's activated abilities, in order: each ACTIVATE effect with the ones right after it that hang
     *  on how it went (if_luck: "If tails, ..."), so "Flip a coin: heads draw 2, tails draw 1" is one
     *  ability (ACTIVATE k is group k). Same as activate_groups in duel_state.gd. */
    activateGroups(c) {
        return this.fxGroups(c, 'activate');
    }

    /** activateGroups for any trigger ('activate', 'gutter'). */
    fxGroups(c, when) {
        const out = [];
        for (const e of this._fx(c, when)) {
            if (out.length && String(e.if_luck ?? '') !== '') out[out.length - 1].push(e);
            else out.push([e]);
        }
        return out;
    }

    // Gutter abilities (Card Forge "When: In your Gutter"): used from a card in your Gutter during your own
    // turn, once per turn each, paying the cost first (exile_self: the card leaves the game to do it).
    // Which ones card uid can use now: 1 for its first "gutter" effect, ... Same as gutter_activations.
    gutterActivations(side, uid) {
        const out = [];
        if (!this.canAct(side) || !['deployment', 'brawl', 'regroup'].includes(this.phase)) return out;
        const c = this.sides[side].gutter.find(x => x.uid === uid);
        if (c == null || c.token) return out;
        let k = 0;
        for (const [e] of this.fxGroups(c, 'gutter')) {
            k++;
            if (((c.fx_used ?? {})['gutter' + k] ?? -1) !== this.turn && String(e.cost ?? '') !== 'exhaust'
                && this.fxCan(side, NO_SLOT, c, e) && this._canPay(side, NO_SLOT, c, e)) out.push(k);
        }
        return out;
    }

    _gutterActivate(side, uid, k) {
        if (!this.gutterActivations(side, uid).includes(k)) return false;
        const c = this.sides[side].gutter.find(x => x.uid === uid);
        const group = this.fxGroups(c, 'gutter')[k - 1];
        c.fx_used = { ...(c.fx_used ?? {}), ['gutter' + k]: this.turn };
        this._payThen(side, NO_SLOT, c, group[0], `${c.name} acts from the Gutter`, () => {
            this._takeSelf = true;   // (its own "bring it back" may take it from the Gutter)
            for (const x of group) {
                if (this.winner !== '') break;
                this._doFx(side, NO_SLOT, c, x);
            }
            this._takeSelf = false;
        });
        return true;
    }

    _canPay(side, slot, c, e) {
        const s = this.sides[side];
        const n = Math.max(1, toInt(e.cost_n ?? 1));
        switch (String(e.cost ?? '')) {
            case 'authority': return s.authority >= n;
            case 'morale': return s.morale > n;
            case 'discard': return s.hand.length >= n;
            case 'sacrifice': return this.characters(side).some(x => x.slot !== slot);
            case 'exhaust': return !c.has_attacked && !c.downed;
            case 'exile_gutter': return s.gutter.filter(x => x !== c).length >= n;   // (not the card itself: exile_self)
            case 'exile_self': return s.gutter.includes(c);
        }
        return true;
    }

    _activate(side, slot, k) {
        if (!this.activations(side, slot).includes(k)) return false;
        const c = this.cardAt(side, slot);
        const group = this.activateGroups(c)[k - 1];
        const e = group[0];   // (its cost is the first effect's)
        c.fx_used = { ...(c.fx_used ?? {}), ['activate' + k]: this.turn };
        this._payThen(side, slot, c, e, `${c.name} uses an ability`, () => {
            for (const x of group) {
                if (this.winner !== '') return;
                this._doFx(side, slot, c, x);
            }
        });
        return true;
    }

    /** Pays effect e's cost (an activated or Gutter ability), then go(); plain: what it says with no cost. */
    _payThen(side, slot, c, e, plain, go) {
        const n = Math.max(1, toInt(e.cost_n ?? 1));
        switch (String(e.cost ?? '')) {
            case 'authority':
                this._spend(side, n);
                this._effect(side, c, `${c.name}: pays ${n} Authority to activate`, slot);
                go();
                break;
            case 'morale':
                this._effect(side, c, `${c.name}: pays ${n} Morale to activate`, slot);
                this._damage(side, n, true);
                if (this.winner === '') go();
                break;
            case 'discard':
                this._effect(side, c, `${c.name}: discard ${n} to activate`, slot);
                this._askDiscard(side, n, go, `${c.name}: discard to activate`);
                break;
            case 'sacrifice': {
                const allies = this.characters(side).filter(x => x.slot !== slot).map(x => ({ side, slot: x.slot, card: x.card }));
                allies.sort((a, b) => attackValue(a.card) - attackValue(b.card) || a.slot - b.slot);
                this._askTarget(side, 'sacrifice', `${c.name}: choose a character to sacrifice`, c, allies, side, (x) => {
                    const name = x.card.name;
                    this._ko(side, x.slot);
                    this._effect(side, c, `${c.name} sacrifices ${name}`, slot);
                    if (this.winner === '') go();
                });
                break;
            }
            case 'exile_gutter':   // the cards that have been in your Gutter longest
                this._exileGutter(side, this.sides[side].gutter.filter(x => x !== c).slice(0, n));
                this._effect(side, c, `${c.name}: EXILES ${n} card${n === 1 ? '' : 's'} from the Gutter to activate`, slot);
                go();
                break;
            case 'exhaust':
                c.has_attacked = true;
                c.rest_turn = this.turn;
                this._effect(side, c, `${c.name} activates: it can't attack this turn`, slot);
                go();
                break;
            case 'exile_self':   // (a Gutter ability: the card leaves the game)
                this._exileGutter(side, [c]);
                this._effect(side, c, `${c.name}: EXILED from the Gutter to activate`, slot);
                go();
                break;
            default:
                this._effect(side, c, plain, slot);
                go();
        }
    }

    // Whether effect e of the card in slot has anyone to affect right now (the CPU checks before activating)
    fxHasTargets(side, slot, e) {
        const c = this.cardAt(side, slot);
        return c == null || this.fxCan(side, slot, c, e);
    }

    // ── Actions ────────────────────────────────────────────────────────────

    start() {
        const order = this._order(this.active);
        for (let i = 0; i < (toInt(this.rules.opening_hand) || OPENING_HAND); i++) {
            for (const side of order) this._draw(side, true);
        }
        // Each player may redraw their opening hand once, in turn order; then turn 1 begins
        this._opening = true;   // (the opening hands are being kept or redrawn: turn 1 hasn't begun)
        const chain = (k) => {
            while (k < order.length && this.sides[order[k]].out) k += 1;   // (left already: nothing to ask them)
            if (k < order.length) this._askMulligan(order[k], () => chain(k + 1));
            else {
                this._opening = false;
                this._beginTurn();
            }
        };
        chain(0);
        this._flushAsks();
    }

    doAction(side, a) {
        if (this.winner !== '' || !a || typeof a !== 'object') return false;
        let ok = false;
        // A new move (not an answer to a prompt): no brawl is going on any more
        if (a.kind !== 'choose' && a.kind !== 'discard') this._attackCtx = this._underAttack = null;
        switch (a.kind) {
            case 'summon': ok = this._summon(side, toInt(a.uid), toInt(a.slot), String(a.position ?? 'atk'), Array.isArray(a.tributes) ? a.tributes : toInt(a.tribute ?? -1)); break;
            case 'set': ok = this._setAmbush(side, toInt(a.uid), toInt(a.slot)); break;
            case 'hustle': ok = this._hustle(side, toInt(a.uid)); break;
            case 'attack': ok = this._attack(side, toInt(a.from), toInt(a.target), a.foe == null ? null : String(a.foe)); break;
            case 'position': ok = this._changePosition(side, toInt(a.slot)); break;
            case 'promote':
                if (this.canPromote(side, toInt(a.slot))) {
                    this._promote(side, toInt(a.slot), 'Maya');
                    ok = true;
                }
                break;
            case 'ability': ok = this._useAbility(side, toInt(a.slot)); break;
            case 'flip':   // a Continuous Ambush, face-up on your own turn
                if (this.canAct(side) && this.canFlip(side, toInt(a.slot))) {
                    this._flipSet(side, toInt(a.slot));
                    ok = true;
                }
                break;
            case 'activate': ok = this._activate(side, toInt(a.slot), toInt(a.fx ?? 1)); break;
            case 'gutter': ok = this._gutterActivate(side, toInt(a.uid), toInt(a.fx ?? 1)); break;   // a Gutter ability
            case 'choose': ok = this._answer(side, String(a.option)); break;
            case 'discard': ok = this._chooseDiscard(side, toInt(a.uid)); break;
            case 'next': ok = this._nextPhase(side); break;
        }
        if (ok) {
            this._flushAsks();
            while (this._underAttack && isEmpty(this.pending) && this.winner === '') {   // the attack is over: is its target still standing?
                this._attackOver();
                this._flushAsks();
            }
            if (this.ffa) this._sweepOut();
            this._recalc();
        }
        return ok;
    }

    /** A player leaves (conceding, away too long, disconnected). FFA: they're out, in the last place
     *  still open, and the game goes on; two players: the other one wins. Same as concede in duel_state.gd. */
    concede(side, reason = 'concede') {
        if (this.winner !== '' || !this.sides[side] || this.sides[side].out) return false;
        this._lose(side, reason);
        if (this.ffa) this._sweepOut();
        this._recalc();
        return true;
    }

    _summon(side, uid, slot, position, tribute = -1) {
        const i = this._handIndex(side, uid);
        if (i < 0 || !this.canSummon(side, this.sides[side].hand[i], slot, tribute)) return false;
        const c = this.sides[side].hand[i];
        this._spend(side, this.costOf(side, c));
        this._payDebt(side);
        this.sides[side].hand.splice(i, 1);
        const chain = this._comboChain(side, c);
        let tributeAtk = 0;
        for (const slot_ of DuelState.tributeList(tribute)) {   // sacrificed, or deployed over
            const t = this.cardAt(side, slot_);
            this.sides[side].field[slot_] = null;
            tributeAtk += toInt(t.attack);
            const own = this._ownerOf(side, t);
            delete t.charmed;
            t.downed = false;
            t.mods = [];
            this._clearStatus(t);
            if (!t.token || DuelState.remains(t)) this.sides[own].gutter.push(t);   // (tokens vanish, unless REMAINS)
            const ev = { side, slot: slot_, card: clone(t), for: clone(c) };
            if (!DuelState.needsTribute(c)) ev.replace = true;
            this._emit('tribute', ev);
        }
        c.position = position === 'def' ? 'def' : 'atk';
        c.face_down = false;   // characters are always face-up, in ATK or DEF (only Ambushes are set face-down)
        c.has_attacked = false;
        c.deployed_turn = this.turn;
        if (DuelState.needsTribute(c)) c.tribute_atk = tributeAtk;   // (tribute_damage: "the ATK it sacrificed")
        this.sides[side].field[slot] = c;
        this._emit('summon', { side, slot, card: clone(c) });
        this._onDeploy(side, slot, c);
        this._comboFx(side, slot, c, chain);
        if (this.winner === '') this._offerFlips();   // (the others may flip a Continuous Ambush now)
        return true;
    }

    /** COMBO: a card played (a character from the hand, or a Hustle) or PROMOTED (played: false) right after another
     *  card of its clan continues a chain (Neutral cards and Ambushes set face-down don't: a set card's clan stays
     *  hidden). It lasts until its player's next turn, so a Striver that PROMOTES on the opponent's carries on the
     *  chain of the turn before. → how long it is now, this card included. Same as _combo_chain in duel_state.gd. */
    _comboChain(side, c, played = true) {
        const s = this.sides[side];
        const clan = String(c.clanTag ?? '');
        const own = clan !== '' && clan !== 'neutral';
        const mine = toInt(s.turns ?? 0);
        const n = own && s.combo && toInt(s.combo.turns) === mine && s.combo.clan === clan ? toInt(s.combo.n) + 1 : own ? 1 : 0;
        s.combo = { turns: mine, clan: own ? clan : '', n };
        if (!played) return n;
        s.played = toInt(s.played_turn ?? 0) === this.turn ? toInt(s.played ?? 0) + 1 : 1;   // (cards played this turn: "played_ge")
        s.played_turn = this.turn;
        return n;
    }

    /** Its COMBO effects (when "combo"; combo_n: the chain it needs, 2 by default): a chain of n just played. */
    _comboFx(side, slot, c, n) {
        if (n < 2 || this.winner !== '' || !this._fx(c, 'combo').some(e => n >= Math.max(2, toInt(e.combo_n ?? 2)))) return;
        this._emit('combo', { side, slot, n, card: clone(c) });
        this._runFx(side, slot, c, 'combo', null, { combo: n });
    }

    _setAmbush(side, uid, slot) {
        const i = this._handIndex(side, uid);
        if (i < 0 || !this.canSet(side, this.sides[side].hand[i], slot)) return false;
        const c = this.sides[side].hand[i];
        // (a Hustle is paid for when it's activated; an Ambush now, out of its opponents' sight: hidden_spend)
        if (c.cardType !== 'hustle') {
            this._spend(side, this.costOf(side, c), true);
            this._payDebt(side);
        }
        this.sides[side].hand.splice(i, 1);
        c.face_down = true;
        c.set_turn = this.turn;
        this.sides[side].field[slot] = c;
        this._emit('set', { side, slot, card: clone(c) });
        return true;
    }

    _changePosition(side, slot) {
        if (!this.canChangePosition(side, slot)) return false;
        const c = this.cardAt(side, slot);
        c.position = c.position === 'def' ? 'atk' : 'def';
        c.face_down = false;
        c.position_turn = this.turn;
        this._emit('position', { side, slot, card: clone(c) });
        return true;
    }

    // A Hustle from the hand, or one set face-down in the back row (it's played from there)
    _hustle(side, uid) {
        const s = this.sides[side];
        const i = this._handIndex(side, uid);
        const set = i >= 0 ? -1 : (BACK.find(b => s.field[b] != null && s.field[b].uid === uid && this.setHustleSlot(side, s.field[b]) === b) ?? -1);
        const c = i >= 0 ? s.hand[i] : set >= 0 ? s.field[set] : null;
        if (c == null || !this.canHustle(side, c)) return false;
        this._spend(side, this.costOf(side, c));
        this._payDebt(side);
        const chain = this._comboChain(side, c);
        if (i >= 0) s.hand.splice(i, 1);
        else s.field[set] = null;
        if (DuelState.isLasting(c)) {
            // Continuous / Equip: into the back row (a set one stays in its slot), face-up; its "when played" effects happen
            const b = set >= 0 ? set : this._emptyBack(side);
            c.face_down = false;
            s.field[b] = c;
            const ev = { side, slot: b, card: clone(c) };
            if (set >= 0) ev.set = true;
            this._emit('lasting', ev);
            if (String(c.subtype) === 'equip') {
                const on = String(c.equip_to ?? 'ally') === 'enemy' ? (this.foesOf(side)[0] ?? side) : side;
                const entries = this._equipTargets(side, c);
                entries.sort(strongestFirst);
                this._askTarget(side, 'equip', `${c.name}: choose a character to equip`, c, entries, on, (x) => {
                    if (s.field[b] !== c) return;
                    c.equipped_to = x.card.uid;
                    this._emit('equip', { side, slot: b, target_side: x.side ?? on, target_slot: x.slot, card: clone(c) });
                    this._effect(side, c, `${c.name} is equipped to ${x.card.name}`, b);
                    this._recalc();
                    this._runFx(side, b, c, 'deploy');   // (an Equip's effects come once it's on its character)
                    this._comboFx(side, b, c, chain);
                });
            } else {
                this._runFx(side, b, c, 'deploy');
                this._comboFx(side, b, c, chain);
            }
        } else {
            c.face_down = false;
            s.gutter.push(c);
            this._emit('hustle', set >= 0 ? { side, card: clone(c), slot: set, set: true } : { side, card: clone(c) });
            // A Card Forge Hustle: all of its effects happen when it's played (its COMBO ones on a chain)
            if ((c.effects || []).length) this._runFx(side, NO_SLOT, c, '*');
            this._comboFx(side, NO_SLOT, c, chain);
        }
        if (toInt(s.hustle_turn ?? 0) !== this.turn) { s.hustle_turn = this.turn; s.hustles = 0; }
        s.hustles = toInt(s.hustles ?? 0) + 1;   // (Hustles played this turn: "if"/"for each")
        s.hustled = toInt(s.hustled ?? 0) + 1;   // (and this game: a leader can Awaken on it)
        for (const x of this.characters(side)) this._runFx(side, x.slot, x.card, 'hustle_played', c);
        this._runLasting(side, 'hustle_played', c);
        for (const foe of this.foesOf(side)) {
            for (const x of this.characters(foe)) this._runFx(foe, x.slot, x.card, 'foe_hustle', c);
            this._runLasting(foe, 'foe_hustle', c);
        }
        this._leaderFx(side, 'dormant_hustle', c);
        switch (c.effectKey) {
            case 'corner_deal':
                this._draw(side);
                this._draw(side);
                if (this._hasStriver(side)) {
                    this._effect(side, c, 'You control a Striver: no discard');
                } else {
                    this._effect(side, c, 'Drew 2 — now discard 1');
                    this._askDiscard(side, 1, null, `${c.name}: drew 2`);
                }
                break;
            case 'lion_rescue':
                this._askTarget(side, 'lion_rescue', 'Lion Rescue: choose a Downed LIONS character to stand', c,
                    this._downedLions(side), side, (e) => {
                        e.card.downed = false;
                        this._emit('stand', { side, slot: e.slot, card: clone(e.card) });
                        this._effect(side, c, `${e.card.name} stands back up`, e.slot);
                    });
                break;
            case 'blood_scent':
                this._askTarget(side, 'blood_scent', 'Blood Scent: choose a Striver to promote', c,
                    this._promotableStrivers(side), side, (e) => {
                        this._effect(side, c, `${e.card.name}'s promotion is fulfilled`, e.slot);
                        this._promote(side, e.slot, 'Blood Scent');
                    });
                break;
        }
        return true;
    }

    _useAbility(side, slot) {
        if (!this.canUseAbility(side, slot)) return false;
        const maya = this.cardAt(side, slot);
        maya.ability_turn = this.turn;
        const allies = this.characters(side).filter(e => e.slot !== slot && isLion(e.card));
        allies.sort(strongestFirst);
        this._askTarget(side, 'maya_buff', 'Maya Lv.3: choose a LIONS ally to gain +400 ATK / +400 DEF', maya,
            allies, side, (e) => {
                e.card.mods.push({ atk: 400, def: 400, until_turn: this.turn });
                this._effect(side, maya, `${e.card.name} gains +400 ATK and +400 DEF this turn`, slot);
            });
        return true;
    }

    _nextPhase(side) {
        if (!this.canAct(side)) return false;
        switch (this.phase) {
            case 'deployment':
                if (this.noAttacksYet()) {
                    this._emit('notice', { text: this.ffa ? 'NO ATTACKS UNTIL EVERYONE HAS HAD A TURN' : 'NO ATTACKS ON TURN 1' });
                    this._setPhase('regroup');
                } else {
                    this._setPhase('brawl');
                }
                break;
            case 'brawl':
                this._setPhase('regroup');
                break;
            case 'regroup': {
                this._setPhase('end');
                const extra = this.sides[side].hand.length - HAND_LIMIT;
                if (extra > 0) this._askDiscard(side, extra, () => this._endTurn(), `Hand limit: ${this.sides[side].hand.length} cards, keep ${HAND_LIMIT}`);
                else this._endTurn();
                break;
            }
            default:
                return false;
        }
        return true;
    }

    // ── Attacks ────────────────────────────────────────────────────────────

    _attack(side, from, target, foe = null) {
        foe = foe ?? this.foesOf(side)[0];
        if (foe == null || !this.foesOf(side).includes(foe)) return false;
        if (!this.canAttackWith(side, from) || !this.attackTargets(side, foe, from).includes(target)) return false;
        const att = this.cardAt(side, from);
        att.has_attacked = true;
        if (this._shrouded(side, from, att)) att.unshrouded = true;   // (SHROUD: gone once it attacks)
        // Attacks twice each turn: the first attack leaves it ready for one more
        if (this._passive(side, from, att, 'double_attack') && att.second_attack !== this.turn) {
            att.has_attacked = false;
            att.second_attack = this.turn;
        }
        // BLIND: a coin flip; on tails the attack misses (it is still used up, and nothing of it happens)
        const blind = toInt(att.blind_until ?? 0) >= this.turn;
        if (!blind) {
            this._atkConfused(side, from, target, foe, att, false);
            return true;
        }
        this._luckGate(side, from, att, { luck: 'coin' }, (seen) => {
            if (seen) { this._atkConfused(side, from, target, foe, att, true); return; }
            this._markAttacked({ side, foe, from, target, att });
            this._emit('miss', this.ffa ? { side, from, target, foe, card: clone(att) } : { side, from, target, card: clone(att) });
            this._effect(side, att, `${att.name} is BLIND: its attack misses`, from);
        });
        return true;
    }

    /** CONFUSE: a coin flip; on tails it attacks a random other target (another it could attack, or one of its
     *  own side). Then the attack (_atkGo). Same as _atk_confused in duel_state.gd. */
    _atkConfused(side, from, target, foe, att, blind) {
        if (this.winner !== '' || this.cardAt(side, from) !== att) return;
        const wrong = toInt(att.confuse_until ?? 0) >= this.turn ? this._confusedTargets(side, foe, from, target) : [];
        if (!wrong.length) { this._atkGo(side, from, target, foe, att, blind); return; }
        this._luckGate(side, from, att, { luck: 'coin' }, (straight) => {
            if (this.winner !== '' || this.cardAt(side, from) !== att) return;
            if (straight) { this._atkGo(side, from, target, foe, att, blind); return; }
            const w = wrong[Math.min(wrong.length - 1, Math.floor(this._luck() * wrong.length))];
            const cev = { side, from, target: w.slot, card: clone(att) };   // (the game shows it reeling first)
            if (this.ffa || w.side === side) cev.foe = w.side;
            this._emit('confused', cev);
            if (w.side === side) {
                this._friendlyFire(side, from, att, w.slot);
                return;
            }
            const name = w.slot === DIRECT ? 'directly' : w.slot === LEADER ? 'the Dormant leader' : this.cardAt(foe, w.slot).name;
            this._effect(side, att, `${att.name} is CONFUSED: it attacks ${name} instead`, from);
            this._atkGo(side, from, w.slot, foe, att, blind);
        });
    }

    /** The attack itself, once its BLIND and CONFUSE coins (if any) have gone its way. */
    _atkGo(side, from, target, foe, att, blind) {
        this._emit('attack', this.ffa ? { side, from, target, foe, card: clone(att) } : { side, from, target, card: clone(att) });
        const ctx = { side, foe, from, target, att, bonus: 0, blindFlipped: blind };
        this._reckless(ctx);
        this._attackCtx = ctx;   // (an attacker that promotes mid-attack carries on as its new form: _promote)
        this._markAttacked(ctx);
        if (this._passive(side, from, att, 'pierce') || this.rules.pierce) ctx.pierce = true;
        const defNow = target >= 0 ? this.cardAt(foe, target) : null;
        // (at a leader: a Dormant one, or one that has taken the field)
        const atLeader = target === LEADER || (defNow != null && defNow.cardType === 'leader');
        const asks = this._inAnswer ? this._newAsks : this._asks, queued = asks.length;
        const trig = this._fx(att, 'attack').map((e, i) => ['attack', e, i + 1]);
        if (atLeader) trig.push(...this._fx(att, 'attack_leader').map((e, i) => ['attack_leader', e, i + 1]));
        for (const [when, e, k] of trig) {
            const selfBuff = String(e.do ?? '') === 'buff' && String(e.target ?? 'self') === 'self';
            if (selfBuff && String(e.if ?? '') !== '' && when === 'attack') continue;   // settled in the brawl (_brawlBonus)
            if (!this._fxCond(side, from, e, defNow) || !this._fxCountFire(att, `${when}${k}`, e) || !this._fxOnce(att, `${when}${k}`, e)) continue;
            if (selfBuff) {
                this._luckGate(side, from, att, e, (won) => {
                    if (!won) return;
                    const se = this._scaled(side, from, e);
                    if (toInt(se.atk) !== 0) {
                        ctx.bonus += toInt(se.atk);
                        this._effect(side, att, `${att.name}: ${signed(toInt(se.atk))} ATK this brawl`, from);
                    }
                });
            } else if (String(e.do ?? '') === 'pierce') {
                ctx.pierce = true;
                this._effect(side, att, `${att.name}: piercing attack`, from);
            } else {
                this._doFx(side, from, att, e);
            }
        }
        if (isLion(att) && this.sides[side].brutus_bonus > 0) {
            ctx.bonus += this.sides[side].brutus_bonus;
            this.sides[side].brutus_bonus = 0;
            this._effect(side, att, "Brutus's momentum: +300 ATK", from);
        }
        // A choice its triggers ask for (a target, DOUBLE OR NOTHING, LOADED DICE) is made before the brawl: it waits
        if (asks.length > queued) asks.push({ kind: 'then', side, cb: () => this._atkRedirect(ctx) });
        else this._atkRedirect(ctx);
    }

    // An attack whose own trigger removed its target or the attacker ends there
    _atkGone(ctx) {
        if (this.winner !== '') return true;
        if (this.cardAt(ctx.side, ctx.from) !== ctx.att) return true;
        if (ctx.target >= 0 && this.cardAt(ctx.foe, ctx.target) == null) {
            this._effect(ctx.side, ctx.att, `${ctx.att.name}'s target is gone: the attack ends`, ctx.from);
            return true;
        }
        return false;
    }

    _atkRedirect(ctx) {
        const foe = ctx.foe;
        if (this._atkGone(ctx)) return;
        if (ctx.target >= 0) {
            const def = this.cardAt(foe, ctx.target);
            const be = this._readyEnforcer(foe, ctx.target);
            if (isLion(def) && be) {
                const worth = enforcerWorthIt(ctx.att, def, be.card);
                const yes = { id: 'yes', label: 'REDIRECT TO BLOCK ENFORCER', side: foe, slot: be.slot };
                const no = { id: 'no', label: `LET ${String(def.name).toUpperCase()} TAKE IT` };
                this._ask(foe, 'redirect', `Block Enforcer: take the hit for ${def.name}?`, be.card,
                    worth ? [yes, no] : [no, yes], (choice) => {
                        if (choice === 'yes') {
                            be.card.redirect_turn = this.turn;
                            ctx.target = be.slot;
                            this._markAttacked(ctx);
                            this._effect(foe, be.card, 'Block Enforcer steps in and takes the hit', be.slot);
                            this._emit('retarget', this.ffa ? { side: ctx.side, from: ctx.from, target: ctx.target, foe } : { side: ctx.side, from: ctx.from, target: ctx.target });
                        }
                        this._atkAmbush(ctx);
                    });
                return;
            }
        }
        this._atkAmbush(ctx);
    }

    _atkAmbush(ctx) {
        const foe = ctx.foe;
        if (this._atkGone(ctx)) return;
        if (ctx.target < 0) {
            this._atkResolve(ctx);
            return;
        }
        const def = this.cardAt(foe, ctx.target);
        if (def.face_down) {
            def.face_down = false;
            this._emit('flip', { side: foe, slot: ctx.target, card: clone(def) });
        }
        const options = [];
        if (isLion(def)) {
            for (const key of ['no_witnesses_ambush', 'lion_ambush']) {
                for (const slot of BACK) {
                    const a = this.cardAt(foe, slot);
                    if (a != null && a.effectKey === key) {
                        options.push({ id: String(slot), label: `SPRING ${String(a.name).toUpperCase()}`, side: foe, slot });
                    }
                }
            }
        }
        // Card Forge Ambushes can be sprung when any of your characters is attacked
        // (ambushClan: only when the attacked character is of that clan; not while JAMMED)
        const jammed = toInt(this.sides[foe].jam_until ?? -1) >= this.turn;
        for (const slot of BACK) {
            const a = this.cardAt(foe, slot);
            if (a != null && !jammed && a.cardType === 'ambush' && (a.effects || []).length && !HAND_AMBUSHES.includes(String(a.effectKey ?? ''))
                && (String(a.ambushClan ?? '') === '' || def.clanTag === String(a.ambushClan))
                && (DuelState.isLasting(a) ? (a.face_down || this._fx(a, 'defend').length > 0)
                    : this.cardCan(foe, NO_SLOT, a, '*', { side: ctx.side, slot: ctx.from, card: ctx.att, attacked: { side: foe, slot: ctx.target, card: def } }, ctx.att))) {
                options.push({ id: String(slot), label: `SPRING ${String(a.name).toUpperCase()}`, side: foe, slot });
            }
        }
        if (!options.length) {
            this._atkResolve(ctx);
            return;
        }
        options.push({ id: 'no', label: "DON'T SPRING" });
        this._ask(foe, 'ambush', `${ctx.att.name} is attacking ${def.name}. Spring an Ambush?`, ctx.att, options,
            (choice) => {
                if (choice === 'no') {
                    this._atkResolve(ctx);
                    return;
                }
                const slot = toInt(choice);
                const a = this.cardAt(foe, slot);
                if (a == null) {   // (destroyed while the choice was waiting)
                    this._atkResolve(ctx);
                    return;
                }
                this._spring(foe, slot);
                if (!HAND_AMBUSHES.includes(String(a.effectKey ?? ''))) {
                    this._springFx(ctx, foe, a);
                    return;
                }
                if (a.effectKey === 'no_witnesses_ambush') {
                    if (this._staysUp(ctx.side, ctx.from, ctx.att)) {
                        this._effect(foe, a, 'No Witnesses: the attack is negated', slot);
                        return;
                    }
                    this._effect(foe, a, 'No Witnesses: the attacker is Downed and the attack negated', slot);
                    this._goDown(ctx.side, ctx.from, ctx.att);
                    return;
                }
                this._effect(foe, a, "Lion's Ambush: the attacker loses 1000 ATK this brawl", slot);
                ctx.bonus -= 1000;
                this._atkResolve(ctx);
            });
    }

    /** BLINDED since its attack began (an Ambush, the attacked card's own effect): that attack gets its coin
     *  flip too, once (same as _atk_blind_miss in duel_state.gd). true: tails, it misses and the attack ends. */
    _atkBlindMiss(ctx, then) {
        if (ctx.blindFlipped || toInt(ctx.att.blind_until ?? 0) < this.turn) { then(); return; }
        ctx.blindFlipped = true;
        this._luckGate(ctx.side, ctx.from, ctx.att, { luck: 'coin' }, (seen) => {
            if (seen) { then(); return; }
            this._emit('miss', this._withFoeKey({ side: ctx.side, from: ctx.from, target: ctx.target, card: clone(ctx.att) }, ctx.foe));
            this._effect(ctx.side, ctx.att, `${ctx.att.name} is BLIND: its attack misses`, ctx.from);
        });
    }

    /** What comes next in a brawl: at once, or, if a question that holds an effect back (LOADED DICE, NEGATE)
     *  came up on the way (more asked than held before), once it's answered. */
    _atkThen(ctx, held, next) {
        if (toInt(this._heldAsks ?? 0) > held) (this._inAnswer ? this._newAsks : this._asks).push({ kind: 'then', side: ctx.side, cb: next });
        else next();
    }

    _atkResolve(ctx) {
        this._recalc();   // (an attacker that promoted on the way, e.g. into a "?" form, hits with its new stats)
        this._atkBlindMiss(ctx, () => this._atkStrike(ctx));
    }

    _atkStrike(ctx) {
        if (this.winner !== '') return;
        const { side, foe, from, target, att } = ctx;
        if (target === DIRECT) {
            const dmg = Math.max(0, att.attack + ctx.bonus + toInt(this.rules.arena_bonus?.direct) + toInt(this._weather()?.direct));   // (an arena's and the weather's: direct attacks hit harder, or softer)
            this._emit('clash', this._withFoeKey({ side, from, target: DIRECT, att: dmg, def: 0, vs: 'DIRECT' }, foe));
            const before = this.sides[foe].morale;
            this._damage(foe, dmg);
            this._lifesteal(side, from, att, dmg);
            this._heist(side, from, att, before - this.sides[foe].morale);
            if (this.winner === '' && this.cardAt(side, from) === att) this._runFx(side, from, att, 'direct');
            this._bleed(side, att);
            this._recklessDown(ctx);
            return;
        }
        if (target === LEADER) {
            this._hitLeader(ctx);
            this._bleed(side, att);
            this._recklessDown(ctx);
            return;
        }
        const def = this.cardAt(foe, target);
        let k = 0;
        ctx.defAtk = 0;
        ctx.defDef = 0;
        const vs = { side, slot: from, card: att, attacked: { side: foe, slot: target, card: def } };
        // "When another of your characters is attacked" (covering fire)
        for (const x of this.characters(foe)) {
            if (x.slot !== target && this.winner === '' && this.cardAt(side, from) === att) this._runFx(foe, x.slot, x.card, 'ally_attacked', att, vs);
        }
        if (this.cardAt(side, from) === att) this._runLasting(foe, 'ally_attacked', att, vs);
        const held = toInt(this._heldAsks ?? 0);
        for (const e of this._fx(def, 'defend')) {
            k += 1;
            if (this.winner !== '' || this.cardAt(foe, target) !== def || !this._fxCond(foe, target, e, att) || !this._fxCountFire(def, `defend${k}`, e) || !this._fxOnce(def, `defend${k}`, e)) continue;
            if (String(e.do ?? '') === 'buff' && String(e.target ?? 'self') === 'self') {
                this._luckGate(foe, target, def, e, (won) => {
                    if (!won) return;
                    const se = this._scaled(foe, target, e);
                    ctx.defAtk += toInt(se.atk);
                    ctx.defDef += toInt(se.def);
                    this._effect(foe, def, `${def.name}: ${statText(se)} this brawl`, target);
                });
            } else {
                this._doFx(foe, target, def, e, vs);
            }
        }
        this._atkThen(ctx, held, () => {
            // The defender's effects may have removed or stopped the attacker (or itself)
            if (this.winner !== '' || this.cardAt(side, from) !== att || att.downed || this.cardAt(foe, target) !== def) return;
            this._atkBlindMiss(ctx, () => this._atkBrawl(ctx, def));
        });
    }

    /** The brawl itself: BRACE, the brawl's bonuses (their coins may wait for LOADED DICE), then who wins. */
    _atkBrawl(ctx, def) {
        const { side, foe, from, target, att } = ctx;
        // BRACE X: the first time each turn it's attacked, the attacker loses X ATK (for the rest of the turn)
        const brace = this._passive(foe, target, def, 'brace');
        if (brace && toInt(def.brace_turn ?? -1) !== this.turn && !this._ignores(side, from, att, 'brace')) {
            def.brace_turn = this.turn;
            const x = Math.max(1, toInt(brace.amount ?? 1));
            att.mods.push({ atk: -x, def: 0, until_turn: this.turn });
            this._emit('brace', { side: foe, slot: target, from_side: side, from, amount: x });
            this._effect(foe, def, `${def.name} is BRACED: ${att.name} loses ${x} ATK this turn`, target);
        }
        this._recalc();   // (what they did to either card counts in this brawl, e.g. SUPPRESS on the attacker)
        const held = toInt(this._heldAsks ?? 0);
        ctx.extra = 0;
        this._brawlBonus(ctx, def);
        this._atkThen(ctx, held, () => this._atkClash(ctx, def));
    }

    _atkClash(ctx, def) {
        if (this.winner !== '') return;
        const { side, foe, from, target, att } = ctx;
        const defAtk = ctx.defAtk, defDef = ctx.defDef;
        let bonus = ctx.bonus + ctx.extra;
        if (def.effectKey === 'bulwark') {
            bonus -= 300;
            this._effect(foe, def, 'Bulwark: the attacker loses 300 ATK', target);
        }
        const defWasDowned = def.downed;
        const defInfo = { downed: def.downed, position: def.position, face_down: false };
        const victim = { victim: { side: foe, slot: target } };   // (COLLATERAL: the lanes either side of where it stood)
        const vsDef = def.downed || def.position === 'def';
        const aVal = Math.max(0, att.attack + bonus);
        const dVal = vsDef ? def.defense + defDef : def.attack + defAtk;
        this._emit('clash', this._withFoeKey({ side, from, target, att: aVal, def: dVal, vs: vsDef ? 'DEF' : 'ATK' }, foe));

        let result = '';
        if (vsDef) {
            if (aVal > dVal) {
                if (ctx.pierce) this._battleDamage(foe, target, def, aVal - dVal, side, from, att);
                result = this._defeat(foe, target, { side, slot: from, card: att });
            }
            else {
                this._emit('blocked', { side: foe, slot: target });
                if (aVal < dVal) {   // a failed attack costs the difference, as it does against ATK
                    this._battleDamage(side, from, att, dVal - aVal, foe, target, def);
                }
            }
        } else if (aVal > dVal) {
            this._battleDamage(foe, target, def, aVal - dVal, side, from, att);
            result = this._defeat(foe, target, { side, slot: from, card: att });
        } else if (aVal < dVal) {
            this._battleDamage(side, from, att, dVal - aVal, foe, target, def);
            this._defeat(side, from, { side: foe, slot: target, card: def });
        } else {
            this._emit('notice', { text: 'TIE — BOTH GO DOWN' });
            result = this._defeat(foe, target, { side, slot: from, card: att });
            this._defeat(side, from, { side: foe, slot: target, card: def });
        }
        if (this.winner === '' && this.cardAt(side, from) === att && !att.downed) {
            if (result === 'ko') {
                this._onKo(side, from, att, defWasDowned, target, foe);
                this._runFx(side, this._slotOf(side, att, from), att, 'ko', defInfo, victim);
            } else if (result === 'downed') {
                this._onDown(side, from, att, foe);
                this._runFx(side, this._slotOf(side, att, from), att, 'down', defInfo, victim);
            }
        }
        // "While Dormant, when one of your characters Downs an enemy character" (a tie counts)
        if (result === 'downed') this._leaderFx(side, 'dormant_down', def);
        this._bleed(side, att);
        this._bleed(foe, def);
        this._recklessDown(ctx);
    }

    /** CONFUSE: the targets it may hit instead of the one chosen: the others it could attack, and its own
     *  side's other characters (not in STASIS). Same as _confused_targets in duel_state.gd. */
    _confusedTargets(side, foe, from, target) {
        const out = this.attackTargets(side, foe, from).filter(t => t !== target).map(t => ({ side: foe, slot: t }));
        for (const x of this.characters(side)) if (x.slot !== from && !this.inStasis(x.card)) out.push({ side, slot: x.slot });
        return out;
    }

    /** CONFUSED, it attacks one of its own side: a brawl between the two (no "when it attacks", defend or KO
     *  effects, no Ambushes), and their player loses the Morale the losing card would. */
    _friendlyFire(side, from, att, slot) {
        const def = this.cardAt(side, slot);
        this._emit('attack', { side, from, target: slot, foe: side, card: clone(att), confused: true });
        this._effect(side, att, `${att.name} is CONFUSED: it attacks ${def.name}, on its own side`, from);
        const ctx = { side, foe: side, from, target: slot, att, bonus: 0 };
        this._reckless(ctx);
        const vsDef = def.downed || def.position === 'def';
        const aVal = Math.max(0, att.attack + ctx.bonus);
        const dVal = vsDef ? def.defense : def.attack;
        this._emit('clash', { side, from, target: slot, att: aVal, def: dVal, vs: vsDef ? 'DEF' : 'ATK', foe: side });
        if (aVal > dVal) {
            if (!vsDef) this._damage(side, aVal - dVal);
            if (this.cardAt(side, slot) === def) this._defeat(side, slot, { side, slot: from, card: att });
        } else if (vsDef) {
            this._emit('blocked', { side, slot });
            if (aVal < dVal) this._damage(side, dVal - aVal);
        } else if (aVal < dVal) {
            this._damage(side, dVal - aVal);
            if (this.cardAt(side, from) === att) this._defeat(side, from, { side, slot, card: def });
        } else {
            this._emit('notice', { text: 'TIE — BOTH GO DOWN' });
            if (this.cardAt(side, slot) === def) this._defeat(side, slot, { side, slot: from, card: att });
            if (this.cardAt(side, from) === att) this._defeat(side, from, { side, slot, card: def });
        }
        if (this.winner !== '') return;
        this._bleed(side, att);
        if (this.cardAt(side, slot) === def) this._bleed(side, def);
        this._recklessDown(ctx);
    }

    /** RECKLESS X (a Card Forge passive): +X ATK when it attacks, for that brawl; after the brawl it goes Down. */
    _reckless(ctx) {
        const rk = this._passive(ctx.side, ctx.from, ctx.att, 'reckless');
        if (!rk) return;
        ctx.reckless = true;
        const x = Math.max(0, toInt(rk.amount ?? 0));
        if (x <= 0) return;
        ctx.bonus += x;
        this._emit('reckless', { side: ctx.side, slot: ctx.from, amount: x });
        this._effect(ctx.side, ctx.att, `${ctx.att.name} is RECKLESS: +${x} ATK this brawl`, ctx.from);
    }

    _recklessDown(ctx) {
        const att = ctx.att;
        if (!ctx.reckless || this.winner !== '' || this.cardAt(ctx.side, ctx.from) !== att || att.downed || this._staysUp(ctx.side, ctx.from, att)) return;
        this._effect(ctx.side, att, `${att.name} is RECKLESS: it goes Down after the brawl`, ctx.from);
        this._goDown(ctx.side, ctx.from, att);
    }

    /** HEIST X (Pirates; a Card Forge passive): when it makes an opponent lose Morale in a brawl, its player draws X. */
    _heist(side, slot, c, took) {
        if (took <= 0 || this.winner !== '' || c == null || this.cardAt(side, slot) !== c) return;
        const h = this._passive(side, slot, c, 'heist');
        if (!h) return;
        const n = Math.max(1, toInt(h.amount ?? 1));
        this._emit('heist', { side, slot, amount: n });
        this._effect(side, c, `${c.name}: HEIST, draw ${n}`, slot);
        for (let i = 0; i < n && this.winner === ''; i++) this._draw(side);
    }

    /** Battle damage: the Morale a side loses for its card losing a brawl (the other card's side may
     *  gain it with LIFESTEAL). None if its card has "no battle damage" (a Card Forge passive). */
    _battleDamage(side, slot, mine, amount, otherSide, otherSlot, other) {
        if (amount <= 0) return;
        if (!isEmpty(this._passive(side, slot, mine, 'no_battle_damage'))) {
            this._effect(side, mine, `${mine.name}: no battle damage`, slot);
            return;
        }
        const before = this.sides[side].morale;
        this._damage(side, amount);
        this._lifesteal(otherSide, otherSlot, other, amount);
        this._heist(otherSide, otherSlot, other, before - this.sides[side].morale);
    }

    _bleed(side, c) {
        const n = toInt(c.bleed ?? 0);
        if (n <= 0 || this.winner !== '') return;
        const slot = this._slotOf(side, c, -1);
        if (slot < 0) return;
        c.mods.push({ atk: -n, def: -n, until_turn: FOREVER, wound: true });   // (wound: a promotion heals it)
        this._emit('status_tick', { side, slot, kind: 'bleed', amount: n, card: clone(c) });
    }

    _hitLeader(ctx) {
        const foe = ctx.foe;
        const leader = this.sides[foe].leader;
        const dmg = Math.max(0, ctx.att.attack + ctx.bonus);
        this._emit('clash', this._withFoeKey({ side: ctx.side, from: ctx.from, target: LEADER, att: dmg, def: leader.influence, vs: 'INFLUENCE' }, foe));
        leader.influence = Math.max(0, leader.influence - dmg);
        this._emit('leader_hit', { side: foe, amount: dmg, influence: leader.influence });
        if (leader.influence <= 0) {
            this.sides[foe].leader_state = 'defeated';
            this.sides[foe].gutter.push(leader);
            this._emit('leader_down', { side: foe, card: clone(leader) });   // (no Morale lost: it never took the field)
        } else {
            this._leaderFx(foe, 'dormant_hit', ctx.att);
        }
    }

    // ── Battle results ─────────────────────────────────────────────────────

    /** by: the character that beat it in a brawl ({side, slot, card}), for its "when it's KO'd / Downed" effects. */
    _defeat(side, slot, by = null) {
        const c = this.cardAt(side, slot);
        if (isEmpty(c)) return '';   // (gone already: in a tie, what the other one's KO effect did to it)
        if (c.shield) {
            delete c.shield;
            this._effect(side, c, `${c.name}'s shield takes the blow`, slot);
            return 'saved';
        }
        if (c.downed) {
            if (isLion(c) && c.subtype === 'striver' && this._springKingsTest(side, slot, c)) return 'saved';
            this._ko(side, slot, by);
            return 'ko';
        }
        if (this._staysUp(side, slot, c)) {
            this._effect(side, c, `${c.name} stays standing`, slot);
            return 'saved';
        }
        return this._goDown(side, slot, c, by);
    }

    /** A character goes Down, from a lost brawl or an effect: it drops to DEF, and its "when it's
     *  Downed" and its allies' "when another of your characters is Downed" effects happen. BRITTLE
     *  (Card Forge passive): it's KO'd instead (tokens like Skeletons don't clog the field).
     *  → 'ko' | 'downed' */
    _goDown(side, slot, c, by = null) {
        if (this._passive(side, slot, c, 'brittle') != null) {
            this._ko(side, slot, by);
            return 'ko';
        }
        c.downed = true;
        c.position = 'def';   // a Downed character is in DEF
        this._emit('downed', { side, slot, card: clone(c) });
        this._runFx(side, slot, c, 'self_downed', null, by ? { side: by.side, slot: by.slot, card: by.card } : {});   // (target "attacker": the one that beat it)
        this._allyDowned(side, slot, c);
        return 'downed';
    }

    /** Whether a character has UNDEAD now: given, printed, or from a Dormant leader / Continuous card.
     *  Being Downed doesn't switch it off (a Downed character that's then KO'd still rises). */
    _undeadNow(side, slot, c) {
        if (c.undead_given || this._passive(side, slot, c, 'undead') != null) return true;
        if (!c.downed) return false;
        c.downed = false;
        const p = this._passive(side, slot, c, 'undead');
        c.downed = true;
        return p != null;
    }

    /** REMAINS (a passive printed on a token): KO'd or sacrificed, it goes to the Gutter instead of vanishing. */
    static remains(c) {
        return !!c && (c.effects || []).some(e => e && e.when === 'passive' && String(e.do ?? '') === 'remains');
    }

    _ko(side, slot, by = null) {
        const c = this.cardAt(side, slot);
        if (c == null) return;
        const undead = !c.token && !c.risen && this._undeadNow(side, slot, c);
        this.sides[side].field[slot] = null;
        this.sides[side].kod = toInt(this.sides[side].kod ?? 0) + 1;   // (characters KO'd this game: a leader can Awaken on it)
        const bounty = c.bounty;
        const own = this._ownerOf(side, c);
        delete c.charmed;
        c.downed = false;
        c.mods = [];
        this._clearStatus(c);
        if (!c.token || DuelState.remains(c)) this.sides[own].gutter.push(c);   // a token vanishes (REMAINS: it goes to the Gutter)
        // UNDEAD: the first time it's KO'd, it rises at the end of the turn
        if (undead) c.rise_turn = this.turn;
        this._emit('ko', { side, slot, card: clone(c) });
        this._runFx(side, slot, c, 'self_ko', null, by ? { side: by.side, slot: by.slot, card: by.card } : {});   // (target "attacker": the one that beat it)
        // "When another of your characters is KO'd"
        for (const x of this.characters(side)) this._runFx(side, x.slot, x.card, 'ally_ko', c);
        this._runLasting(side, 'ally_ko', c);
        // "When an enemy character is KO'd" (by anything): every opponent's cards
        for (const foe of this.foesOf(side)) {
            for (const x of this.characters(foe)) this._runFx(foe, x.slot, x.card, 'foe_ko', c);
            this._runLasting(foe, 'foe_ko', c);
        }
        // BOUNTY: whoever put it on draws
        if (bounty && this.winner === '' && this.sides[bounty.by]) {
            this._effect(bounty.by, c, `BOUNTY on ${c.name} collected: draw ${bounty.n}`, -1);
            for (let i = 0; i < toInt(bounty.n) && this.winner === ''; i++) this._draw(bounty.by);
        }
    }

    /** "When another of your characters is Downed" (by a brawl or an effect). */
    _allyDowned(side, slot, c) {
        for (const x of this.characters(side)) if (x.slot !== slot && this.winner === '') this._runFx(side, x.slot, x.card, 'ally_downed', c);
        this._runLasting(side, 'ally_downed', c);
        this._leaderFx(side, 'dormant_ally_downed', c);
    }

    // ── RESCUE (The Capes) ─────────────────────────────────────────────────
    // You RESCUE a character when it's attacked and still standing afterwards, and when one of your cards stands
    // it back up. Same as _mark_attacked, _attack_over and _rescued in duel_state.gd.

    _markAttacked(ctx) {
        const c = ctx.target >= 0 ? this.cardAt(ctx.foe, ctx.target) : null;
        this._underAttack = c != null && !c.downed ? { side: ctx.foe, card: c, ctx } : null;
    }

    _attackOver() {
        const u = this._underAttack;
        this._underAttack = null;
        const slot = this._slotOf(u.side, u.card, -1);
        if (slot >= 0 && !u.card.downed) this._rescued(u.side, slot, u.card, { side: u.ctx.side, slot: u.ctx.from, card: u.ctx.att });
    }

    /** by: the attacker it was saved from ({side, slot, card}), for a rescue's target "attacker". */
    _rescued(side, slot, c, by = {}) {
        if (this._underAttack && this._underAttack.card === c) this._underAttack = null;   // (stood back up in the same attack: one rescue, not two)
        const s = this.sides[side];
        s.rescued = toInt(s.rescued ?? 0) + 1;
        this._emit('rescue', { side, slot, card: clone(c), n: s.rescued });
        const vs = { ...by, rescued: { side, slot, card: c } };
        for (const x of this.characters(side)) if (this.winner === '' && this.cardAt(side, x.slot) === x.card) this._runFx(side, x.slot, x.card, 'rescue', null, vs);
        this._runLasting(side, 'rescue', null, vs);
        this._leaderFx(side, 'dormant_rescue', null, vs);
        if (this.winner === '' && (s.leader?.awakenCondition || {}).rescues != null) this._checkAwaken(side, true);
    }

    /** "When this card is milled or discarded": it just went from the deck or hand to its owner's Gutter. */
    _toGutterFx(side, c) {
        if (this.winner === '' && c && !c.token && (c.effects || []).length) {
            this._takeSelf = true;   // (its own "put it onto the field" may take it from the Gutter)
            this._runFx(side, NO_SLOT, c, 'self_gutter');
            this._takeSelf = false;
        }
    }

    /** How many Hustles a side has played this turn. */
    _hustlesThisTurn(side) {
        const s = this.sides[side];
        return toInt(s.hustle_turn ?? 0) === this.turn ? toInt(s.hustles ?? 0) : 0;
    }

    /** Whether a character has a status CLEANSE would take away. */
    _afflicted(c) {
        return c.poison !== undefined || c.burn !== undefined || c.bleed !== undefined || c.corrode !== undefined || c.bounty !== undefined
            || this.frozen(c) || this.inStasis(c) || toInt(c.stun_until ?? 0) >= this.turn || toInt(c.blind_until ?? 0) >= this.turn
            || toInt(c.confuse_until ?? 0) >= this.turn || toInt(c.suppress_until ?? 0) >= this.turn || toInt(c.silence_until ?? 0) >= this.turn;
    }

    /** Put a character back on top of its owner's deck (a token just vanishes). */
    _topdeck(side, slot) {
        const c = this.cardAt(side, slot);
        this.sides[side].field[slot] = null;
        const own = this._ownerOf(side, c);
        delete c.charmed;
        if (c.token) {
            this._emit('ko', { side, slot, card: clone(c) });
            return;
        }
        c.downed = false;
        c.mods = [];
        c.position = 'atk';
        c.face_down = false;
        c.has_attacked = false;
        for (const k of ['shield', 'stun_until', 'down_turns', 'kings_test', 'fx_used', 'fx_count']) delete c[k];
        this._clearStatus(c);
        this.sides[own].deck.push(c);   // (draws take from the end)
        this._emit('topdeck', own === side ? { side, slot, card: clone(c) } : { side, slot, card: clone(c), to: own });
    }

    /** Remove a character from the game: it doesn't go to the Gutter, and no KO effects happen. */
    _exile(side, slot) {
        const c = this.cardAt(side, slot);
        this.sides[side].field[slot] = null;
        delete c.charmed;
        this._clearStatus(c);
        this._emit('ko', { side, slot, card: clone(c), exiled: true });
    }

    /** LIFESTEAL (Card Forge passive): the Morale a character takes from an opponent in a brawl, its owner gains. */
    _lifesteal(side, slot, c, amount) {
        if (amount <= 0 || this.winner !== '' || c == null || isEmpty(this._passive(side, slot, c, 'lifesteal'))) return;
        this._heal(side, c, amount, slot);
    }

    _damage(side, amount, paid = false) {
        if (amount <= 0) return;
        const s = this.sides[side];
        const wall = paid ? 0 : toInt(s.barricade ?? 0);
        if (wall > 0) {
            const held = Math.min(wall, amount);
            s.barricade = wall - held;
            amount -= held;
            this._emit('barricade', { side, amount: s.barricade, held });
            if (amount <= 0) return;
        }
        s.morale = Math.max(0, s.morale - amount);
        this._emit('damage', { side, amount, morale: s.morale });
        if (s.morale <= 0 && this.winner === '') this._lose(side, 'morale');
        // A leader that Awakens at low Morale (its own, or an opponent's) can take the field right
        // away, even in the middle of the other player's Brawl phase
        else if (this.winner === '') {
            for (const x of [side, ...this.foesOf(side)]) this._checkAwaken(x, true);
            this._bossPhases(side);
        }
    }

    /** Turf Defense: the boss's phases its Morale has dropped into, each once, in order. */
    _bossPhases(side) {
        const b = this.rules.boss;
        if (!b || b.seat !== side || this.winner !== '') return;
        const s = this.sides[side];
        const phases = Array.isArray(b.phases) ? b.phases : [];
        while (this.winner === '' && toInt(s.boss_phase ?? 0) < phases.length && s.morale <= toInt(phases[toInt(s.boss_phase ?? 0)].below)) {
            const ph = phases[toInt(s.boss_phase ?? 0)];
            s.boss_phase = toInt(s.boss_phase ?? 0) + 1;
            this._emit('boss_phase', { side, phase: s.boss_phase, label: String(ph.label ?? '') });
            const src = s.leader || { name: String(b.name ?? 'The boss'), uid: -1, effects: [] };
            for (const e of (Array.isArray(ph.fx) ? ph.fx : [])) {
                for (const foe of e.each_foe ? this.foesOf(side) : ['']) {
                    if (this.winner !== '') break;
                    this._doFx(side, NO_SLOT, src, e, foe ? { side: foe } : {});
                }
            }
            this._recalc();
        }
    }

    /** A Story Mode mission's twist (rules.twist: {seat, label, events}, godot/data/story.json): what happens at the start of
     *  turns in that fight and no other. seat: the foe's. An event: turn_of whose turns it goes by ("foe", as when left out; "you":
     *  any player's; "each"), first on that side's own turn number, then every that many (none: once), label, and fx (Card Forge
     *  effects, as a boss's phases have) run as the foe ("as": "you": the first player still in; "active": whoever's turn it
     *  is). On a player's turn what the foe does lands on that player; each_foe hits every player. */
    _twist() {
        const t = this.rules.twist, side = this.active, n = toInt(this.sides[side].turns);
        if (!t || !this.sides[t.seat] || this.sides[t.seat].out) return;
        for (const ev of (Array.isArray(t.events) ? t.events : [])) {
            const whose = String(ev.turn_of ?? 'foe'), since = n - Math.max(1, toInt(ev.first)), every = toInt(ev.every);
            if (whose !== 'each' && (whose === 'foe') !== (side === t.seat)) continue;
            if (since < 0 || (every > 0 ? since % every !== 0 : since !== 0)) continue;
            const label = String(ev.label ?? t.label ?? '');
            this._emit('twist', { side, label });
            const as = ev.as === 'active' ? side : ev.as === 'you' ? this.foesOf(t.seat)[0] : t.seat;
            const src = { name: label, uid: -2, effects: [] };
            for (const e of (Array.isArray(ev.fx) ? ev.fx : [])) {
                for (const foe of e.each_foe ? this.foesOf(as) : [as === t.seat && side !== as ? side : '']) {
                    if (this.winner !== '') return;
                    this._doFx(as, NO_SLOT, src, e, foe ? { side: foe } : {});
                }
            }
            this._recalc();
        }
    }

    /** side is out (no Morale, or decked out). Two players: the other one wins. FFA: they take the
     *  last place still open, their cards leave at the end of the action (_sweepOut), and the last
     *  player standing wins. */
    _lose(side, reason) {
        if (this.winner !== '') return;
        if (!this.ffa) {
            this._end(this.seats.find(x => x !== side), reason);
            return;
        }
        const s = this.sides[side];
        if (s.out) return;
        s.out = this._alive().length;
        this.places[side] = s.out;
        this._emit('eliminated', { side, place: s.out, reason });
        const left = this._alive();
        // The last one standing wins; with teams, the last team standing (every seat left is on it)
        if (left.length === 1 || (this.teams != null && left.every(x => this._teammates(x, left[0]) || x === left[0]))) {
            for (const x of left) this.places[x] = 1;
            this._end(left[0], reason);
        }
    }

    /** FFA, after each action: the cards of players who went out leave the game, their prompts are
     *  dropped, and if it was their turn the next player's begins. */
    _sweepOut() {
        let changed = false;
        for (const side of this.seats) {
            const s = this.sides[side];
            if (!s.out || s.cleared) continue;
            s.cleared = true;
            changed = true;
            s.field = Array(10).fill(null);
            s.hand = [];
            if (s.leader_state === 'dormant') s.leader_state = 'defeated';
        }
        if (!changed || this.winner !== '') return;
        this._asks = this._asks.filter(a => !this.sides[a.side].out);
        let redraw = null;
        if (this.pending.side && this.sides[this.pending.side].out) {
            redraw = this.pending;
            this.pending = {};
        }
        if (this._opening) {   // (before turn 1: the next player starts instead, and the redraws go on without them)
            if (this.sides[this.active].out) this.active = this._nextSeat(this.active);
            if (redraw?.key === 'mulligan') this._runAnswer(() => redraw.cb('keep'));
        }
        while (this.winner === '' && !this._opening && this.sides[this.active].out) {
            for (const side of this.seats) {
                for (const c of this.sides[side].field) if (c != null) c.mods = c.mods.filter(m => m.until_turn > this.turn);
            }
            this.active = this._nextSeat(this.active);
            this.turn += 1;
            this._beginTurn();
        }
        this._flushAsks();
        if (this.seats.some(x => this.sides[x].out && !this.sides[x].cleared)) this._sweepOut();
    }

    /** FFA events about a brawl say which opponent it's with (two players: unchanged). */
    _withFoeKey(ev, foe) {
        if (this.ffa) ev.foe = foe;
        return ev;
    }

    _end(winSide, reason) {
        this.winner = winSide;
        this.endReason = reason;
        this.pending = {};
        this._asks = [];
        this._newAsks = [];
        this._emit('game_over', { winner: this.winner, reason });
    }

    /** The attacker's brawl-only boosts that depend on the defender (into ctx.extra; a coin on one may wait). */
    _brawlBonus(ctx, def) {
        const { side, from, att } = ctx;
        let k = 0;
        for (const e of this._fx(att, 'attack')) {
            k += 1;
            if (String(e.do ?? '') === 'buff' && String(e.target ?? 'self') === 'self'
                    && String(e.if ?? '') !== '' && this._fxCond(side, from, e, def) && this._fxOnce(att, `attack${k}`, e)) {
                this._luckGate(side, from, att, e, (won) => {
                    if (!won) return;
                    const se = this._scaled(side, from, e);
                    if (toInt(se.atk) !== 0) {
                        ctx.extra += toInt(se.atk);
                        this._effect(side, att, `${att.name}: ${signed(toInt(se.atk))} ATK this brawl`, from);
                    }
                });
            }
        }
        ctx.extra += this._keyBrawlBonus(side, from, att, def);
    }

    _keyBrawlBonus(side, from, att, def) {
        const key = att.effectKey || '';
        if (key === 'goldfang_attacker' && def.position === 'def' && !def.downed) {
            this._effect(side, att, 'Goldfang hits a defender: +500 ATK', from);
            return 500;
        }
        if (def.downed && ['hunter_lv1', 'hunter_lv2', 'hunter_lv3', 'mauler'].includes(key)) {
            this._effect(side, att, `${att.name} smells blood: +500 ATK vs Downed`, from);
            return 500;
        }
        return 0;
    }

    _onKo(side, slot, att, wasDowned, target, foe = null) {
        const key = att.effectKey || '';
        foe = foe ?? this.foesOf(side)[0];
        if (key === 'brutus_enter') {
            this.sides[side].brutus_bonus = 300;
            this._effect(side, att, 'Brutus: your next LIONS attacker gains +300 ATK', slot);
        }
        switch (key) {
            case 'eric_lv3_draw':
                this._effect(side, att, 'Eric Lv.3 KO: draw 1 card', slot);
                this._draw(side);
                break;
            case 'lion_clan_bonus':
                if (typeof att.promotesTo === 'string' && !att.abilityOnlyPromote) this._promote(side, slot, att.name);
                break;
            case 'mauler':
                if (wasDowned) {
                    this._effect(side, att, 'Mauler: enemies in the next lanes lose 500 DEF this turn', slot);
                    for (const e of this.characters(foe)) {
                        if (Math.abs(e.slot - target) === 1) e.card.mods.push({ def: -500, until_turn: this.turn });
                    }
                }
                break;
        }
        if (['hunter_lv2', 'hunter_lv3'].includes(key)) {
            const standing = this.characters(foe).filter(e => !e.card.downed && !this._staysUp(foe, e.slot, e.card));
            standing.sort(strongestFirst);
            this._askTarget(side, 'hunter_down', `${att.name} KO: choose an enemy character to Down`, att,
                standing, foe, (e) => {
                    this._effect(side, att, `${att.name} Downs ${e.card.name}`, slot);
                    this._goDown(foe, e.slot, e.card);
                });
        }
        if (wasDowned) {
            if (['hunter_lv1', 'hunter_lv2'].includes(key)) {
                this._promote(side, slot, att.name);
            } else if (key === 'hunter_lv3') {
                att.has_attacked = false;
                this._effect(side, att, `${att.name} may attack again this turn`, slot);
            }
        }
    }

    _onDown(side, slot, att, foe = null) {
        switch (att.effectKey || '') {
            case 'brutus_enter':
                this.sides[side].brutus_bonus = 300;
                this._effect(side, att, 'Brutus: your next LIONS attacker gains +300 ATK', slot);
                break;
            case 'debt_collector': {
                foe = foe ?? this.foesOf(side)[0];
                if (foe != null && this.sides[foe].hand.length) {
                    this._effect(side, att, 'Debt Collector: your opponent discards 1 card', slot);
                    this._askDiscard(foe, 1, null, 'Debt Collector makes you discard');
                }
                break;
            }
        }
    }

    _springKingsTest(side, slot, c) {
        for (const s of BACK) {
            const a = this.cardAt(side, s);
            if (a != null && a.effectKey === 'kings_test') {
                this._spring(side, s);
                this._effect(side, a, `King's Test: ${c.name} survives — it may promote next turn`, s);
                c.kings_test = true;
                return true;
            }
        }
        return false;
    }

    _spring(side, slot) {
        const a = this.cardAt(side, slot);
        a.face_down = false;
        if (DuelState.isLasting(a)) {   // a Continuous Ambush stays, face-up
            this._emit('ambush', { side, slot, card: clone(a), stays: true });
            return;
        }
        this.sides[side].field[slot] = null;
        this.sides[side].gutter.push(a);
        this._emit('ambush', { side, slot, card: clone(a) });
    }

    // ── Effects ────────────────────────────────────────────────────────────

    /** evolved: a Striver's new form arriving by promotion. Its own "when deployed" effects run, but
     *  it doesn't count as a deploy for other cards ("when you / your opponent deploy a character"). */
    _onDeploy(side, slot, c, evolved = false) {
        delete c.fx_count;   // "times" counts start fresh each time a card enters the field
        c.field_mark = toInt(this.sides[side].turns ?? 0);   // (and its turns on the field: "field_turns_ge")
        this._runFx(side, slot, c, 'deploy');
        const foes = this.foesOf(side);
        if (!evolved) {
            for (const x of this.characters(side)) {
                if (x.slot !== slot) this._runFx(side, x.slot, x.card, 'ally_deployed', c);
            }
            for (const foe of foes) for (const x of this.characters(foe)) this._runFx(foe, x.slot, x.card, 'foe_deployed', c);
            this._runLasting(side, 'ally_deployed', c);
            for (const foe of foes) this._runLasting(foe, 'foe_deployed', c);
            this._leaderFx(side, 'dormant_ally_deployed', c);
            for (const foe of foes) this._leaderFx(foe, 'dormant_foe_deployed', c);
        }
        switch (c.effectKey || '') {
            case 'pride_lieutenant_deploy': {
                const allies = this.characters(side).filter(e => e.slot !== slot && isLion(e.card));
                allies.sort(strongestFirst);
                this._askTarget(side, 'lieutenant', 'Pride Lieutenant: choose a LIONS ally to gain +500 ATK', c,
                    allies, side, (e) => {
                        e.card.mods.push({ atk: 500, until_turn: this.turn });
                        this._effect(side, c, `${e.card.name} gains +500 ATK this turn`, slot);
                    });
                break;
            }
            case 'brutus_enter': {
                const enemies = foes.flatMap(f => this.characters(f).map(x => ({ side: f, slot: x.slot, card: x.card })));
                enemies.sort(strongestFirst);
                this._askTarget(side, 'brutus', 'Brutus: choose an enemy character to lose 700 ATK', c,
                    enemies, foes[0] ?? side, (e) => {
                        e.card.mods.push({ atk: -700, until_turn: this.turn + this._roundSpan() });
                        this._effect(side, c, `${e.card.name} loses 700 ATK until the end of your opponent's next turn`, slot);
                    });
                break;
            }
            case 'sovereign': {
                let hit = 0;
                for (const foe of foes) {
                    for (const e of this.characters(foe)) {
                        if (!e.card.downed && e.card.defense <= 1500 && !this._staysUp(foe, e.slot, e.card)) {
                            hit += 1;
                            this._goDown(foe, e.slot, e.card);
                        }
                    }
                }
                if (hit > 0) this._effect(side, c, `Sovereign's arrival Downs ${hit} enem${hit === 1 ? 'y' : 'ies'}`, slot);
                break;
            }
        }
    }

    _promote(side, slot, reason) {
        const s = this.sides[side];
        const old = this.cardAt(side, slot);
        if (old == null || old.subtype !== 'striver' || old.charmed) return;   // only Strivers level up (not a CHARMED one)
        const toId = nextForm(old.id);
        if (toId === '') return;
        if (!this._nextInHideout(side, old)) {   // (its next level has to be waiting in the Hideout)
            this._emit('notice', { side, text: `${String(old.name).toUpperCase()} CAN'T PROMOTE: NO ${String(getCard(toId).name ?? toId).toUpperCase()} LV${toInt(getCard(toId).level) || 2} IN THE HIDEOUT` });
            return;
        }
        if (s.promoted[slot]) {   // (once per turn)
            this._emit('notice', { side, text: `${String(old.name).toUpperCase()} CAN'T PROMOTE AGAIN THIS TURN` });
            return;
        }
        s.promoted[slot] = true;
        // ("When this card is Downed: PROMOTE this card": Downed is what promotes it, so that's no reason to stop)
        const wasDowned = !!old.downed;
        const preview = getCard(toId);
        const ask = this._ask(side, 'position', `Promote to ${preview.name ?? toId}: choose its position`, preview, [
            { id: 'atk', label: 'ATK POSITION' }, { id: 'def', label: 'DEF POSITION' },
        ], (pos) => {
            if (this.cardAt(side, slot) !== old || (old.downed && !wasDowned) || this.inStasis(old)) return;
            let promoted = null;
            const i = s.hideout.findIndex(h => h.id === toId);
            if (i >= 0) promoted = s.hideout.splice(i, 1)[0];
            if (promoted == null) promoted = this.makeCard(toId);
            promoted.position = pos;
            promoted.face_down = false;
            promoted.has_attacked = true;
            promoted.rest_turn = this.turn;   // shown as resting: it can't attack this turn
            promoted.evolved_turn = this.turn;   // ...nor use its Activate abilities (see activations)
            promoted.deployed_turn = this.turn;
            s.field[slot] = promoted;
            if (this._attackCtx && this._attackCtx.att === old) this._attackCtx.att = promoted;   // promoted mid-attack: the attack goes on
            if (this._underAttack && this._underAttack.card === old) this._underAttack.card = promoted;
            // The same fighter, stronger: its ATK/DEF changes (buffs and debuffs) and its Equips carry
            // over; its statuses (STASIS, FREEZE, ...) don't, nor what BLEED and POISON took (wounds: it heals)
            promoted.mods = (old.mods ?? []).filter(m => !m.wound).map(m => ({ ...m }));
            for (const q of this._equipsOn(old)) q.card.equipped_to = promoted.uid;
            old.mods = [];
            old.downed = false;
            this._clearStatus(old);
            s.gutter.push(old);
            this._emit('promote', { side, slot, from: clone(old), card: clone(promoted), reason });
            s.promotions = toInt(s.promotions ?? 0) + 1;   // (promotions this game: a leader can Awaken on it)
            const chain = this._comboChain(side, promoted, false);
            this._onDeploy(side, slot, promoted, true);
            this._comboFx(side, slot, promoted, chain);
            for (const x of this.characters(side)) if (this.winner === '') this._runFx(side, x.slot, x.card, 'ally_promoted', promoted);
            this._runLasting(side, 'ally_promoted', promoted);
            if (promoted.subtype === 'striver' && isLion(promoted) && !s.mentor_used) {
                for (const e of this.characters(side)) {
                    if (e.card.effectKey === 'pride_mentor_draw') {
                        s.mentor_used = true;
                        this._effect(side, e.card, 'Pride Mentor: a Striver promoted — draw 2', e.slot);
                        this._draw(side);
                        this._draw(side);
                        break;
                    }
                }
            }
        });
        // Downed, KO'd or in STASIS before the player answers (an Ambush mid-attack): it doesn't promote
        ask.still = () => this.cardAt(side, slot) === old && !(old.downed && !wasDowned) && !this.inStasis(old);
    }

    /** A Dormant leader whose Awaken condition is met is offered the field (same as _check_awaken in
     *  duel_state.gd): at the start of its owner's turn, and the moment Morale drops (midTurn), once
     *  a turn: "stay Dormant" isn't asked again until the next turn. */
    _checkAwaken(side, midTurn = false) {
        const s = this.sides[side];
        if (s.leader_state !== 'dormant' || s.awaken_asking || (midTurn && s.awaken_waited === this.turn)) return;
        const cond = s.leader.awakenCondition || {};
        if (isEmpty(cond)) return;
        // Any of: N+ standing (clan) characters, Authority N+, Morale N or less, ... (the Card Forge's Awaken box)
        // (King Roan's older form: lions = LIONS characters, authorityThreshold = Authority)
        const clan = cond.lions != null ? 'lion' : String(cond.clan ?? '');
        const chars = this.characters(side).filter(e => (clan === '' || e.card.clanTag === clan) && !e.card.downed && !e.card.face_down).length;
        const ready = chars >= toInt(cond.lions ?? cond.chars ?? 99)
            || s.authority_max >= toInt(cond.authorityThreshold ?? cond.authority ?? 99)
            || (cond.morale != null && s.morale <= toInt(cond.morale))
            || (cond.gutter != null && s.gutter.length >= toInt(cond.gutter))
            || (cond.foe_morale != null && this.foesOf(side).some(f => this.sides[f].morale <= toInt(cond.foe_morale)))
            || (cond.influence != null && toInt(s.leader.influence) <= toInt(cond.influence))
            || (cond.luck != null && toInt(s.luck_won ?? 0) >= toInt(cond.luck))   // N won coin flips / die rolls
            || (cond.plunder != null && toInt(s.plundered ?? 0) >= toInt(cond.plunder))   // N cards PLUNDERED this game
            || (cond.kos != null && this.foesOf(side).reduce((t, f) => t + toInt(this.sides[f].kod ?? 0), 0) >= toInt(cond.kos))   // N enemy characters KO'd
            || (cond.foe_hand != null && this.foesOf(side).some(f => this.sides[f].hand.length <= toInt(cond.foe_hand)))   // their hand down to N
            || (cond.hustles != null && toInt(s.hustled ?? 0) >= toInt(cond.hustles))   // N Hustles played this game
            || (cond.promoted != null && toInt(s.promotions ?? 0) >= toInt(cond.promoted))   // N promotions this game
            || (cond.rescues != null && toInt(s.rescued ?? 0) >= toInt(cond.rescues))   // N characters RESCUED this game
            || (cond.turn != null && toInt(s.turns ?? 0) >= toInt(cond.turn));   // its owner's Nth turn
        if (!ready) return;
        const empties = [];
        const taken = [];
        for (const slot of FRONT) {
            const c = s.field[slot];
            if (c == null) {
                empties.push({ id: String(slot), label: `LANE ${slot + 1} (EMPTY)`, side, slot });
            } else {
                taken.push({ id: String(slot), label: `REPLACE ${String(c.name).toUpperCase()}`, side, slot, value: attackValue(c) });
            }
        }
        taken.sort((a, b) => (a.value - b.value) || (a.slot - b.slot));
        const options = [...empties, ...taken, { id: 'wait', label: 'STAY DORMANT FOR NOW' }];
        s.awaken_asking = true;
        this._ask(side, 'awaken', `${s.leader.name} AWAKENS! Choose a lane`, s.leader, options, (choice) => {
            delete s.awaken_asking;
            if (s.leader_state !== 'dormant') return;
            if (choice === 'wait') {
                s.awaken_waited = this.turn;
                return;
            }
            const slot = toInt(choice);
            const displaced = s.field[slot];
            if (displaced != null) {
                s.field[slot] = null;
                displaced.downed = false;
                displaced.mods = [];
                s.gutter.push(displaced);
                this._emit('ko', { side, slot, card: clone(displaced) });
            }
            const king = s.leader;
            s.leader_state = 'awake';
            king.position = 'atk';
            king.has_attacked = !cond.ready;   // ready: it may attack the turn it Awakens
            if (!cond.ready) king.rest_turn = this.turn;
            king.deployed_turn = this.turn;
            s.field[slot] = king;
            this._emit('awaken', { side, slot, card: clone(king) });
            this._effect(side, king, `${king.name} takes the street`, slot);
            delete king.fx_count;
            this._runFx(side, slot, king, 'awaken');
            this._recalc();
        });
    }

    _recalc() {
        this._sweepEquips();
        const values = {};
        for (const side of Object.keys(this.sides)) {
            const s = this.sides[side];
            const foes = this.foesOf(side);
            const foeHasDowned = foes.some(f => this.characters(f).some(e => e.card.downed));
            const lions = this.lionCount(side);
            const roan = s.leader_state === 'dormant' && s.leader.effectKey === 'king_roan_leader' && lions >= 2;
            const auras = this._auras(side);
            const foeAuras = foes.flatMap(f => this._auras(f)).filter(a => String(a[1].target ?? '') === 'enemies');
            const liveEquips = new Set(Object.keys(this.sides).flatMap(sd => this._lasting(sd, 'equip').map(x => toInt(x.card.uid))));
            values[side] = {};
            for (const slot of FRONT) {
                const c = s.field[slot];
                if (c == null) continue;
                // (what an Equip changed, on its character or any other, goes when the Equip is gone)
                if (c.mods.some(m => m.equip != null)) c.mods = c.mods.filter(m => m.equip == null || liveEquips.has(toInt(m.equip)));
                let atk = c.base_attack;
                let df = c.base_defense;
                let setAtk = false, setDef = false;   // (a set_stats: it is that number; only later changes count)
                for (const m of c.mods) {
                    if (m.set_atk != null) { atk = toInt(m.set_atk); setAtk = true; } else atk += toInt(m.atk);
                    if (m.set_def != null) { df = toInt(m.set_def); setDef = true; } else df += toInt(m.def);
                }
                const atkSet = atk, defSet = df;
                const otherLions = lions - (isLion(c) ? 1 : 0);
                switch (c.effectKey || '') {
                    case 'lion_grunt_synergy': if (otherLions > 0) atk += 300; break;
                    case 'pride_runner_adjacency': if (this._adjacentLion(side, slot)) atk += 400; break;
                    case 'eric_lv3_draw': atk += 100 * otherLions; break;
                    case 'kingpin': if (foeHasDowned) atk += 400; break;
                    case 'sovereign': if (foeHasDowned) atk += 600; break;
                }
                if (roan && isLion(c)) atk += 300;
                for (const a of auras) {
                    if (this._auraHits(a, slot, c)) {
                        atk += toInt(a[1].atk);
                        df += toInt(a[1].def);
                    }
                }
                for (const a of foeAuras) {
                    const clan = String(a[1].clan ?? '');
                    if (clan === '' || c.clanTag === clan) {
                        atk += toInt(a[1].atk);
                        df += toInt(a[1].def);
                    }
                }
                const ab = this.rules.arena_bonus;   // the arena's: every character's stats (_arenaBoost)
                if (ab) { atk += toInt(ab.atk); df += toInt(ab.def); }
                const wb = this._weather();   // and the weather's, while it lasts
                if (wb) { atk += toInt(wb.atk); df += toInt(wb.def); }
                for (const q of this._equipsOn(c)) {   // an Equip's buffs are its character's
                    for (const e of this._fx(q.card, 'passive')) {
                        if (String(e.do ?? '') === 'buff' && this._fxCond(q.side, q.slot, e, null)) {
                            const se = this._scaled(q.side, q.slot, e);
                            atk += toInt(se.atk);
                            df += toInt(se.def);
                        }
                    }
                }
                for (const adj of [slot - 1, slot + 1]) {
                    if (FRONT.includes(adj) && s.field[adj] != null && s.field[adj].effectKey === 'bulwark') df += 400;
                }
                if (setAtk) atk = atkSet;   // (auras, Equips and the like don't change a set number)
                if (setDef) df = defSet;
                if (c.mods.filter(m => m.swap).length % 2 === 1) [atk, df] = [df, atk];   // (swapped: ATK and DEF trade places)
                c.attack = Math.max(0, atk);
                c.defense = Math.max(0, df);
                values[side][slot] = [c.attack, c.defense, c.base_attack, c.base_defense, c.face_down, this.statuses(c)];
            }
        }
        this._emit('stats', { values });
    }

    // ── Card effects from data (Card Forge) ────────────────────────────────
    // Same building blocks and rules as duel_state.gd (see the list there):
    // {when, do, target, atk, def, amount, until, clan, kind, if, n, once, times}
    // Passives (when "passive"): buff (self / allies / enemies), pierce, untargetable, immune,
    // guard, double_attack, cost_down (amount, clan), no_down.

    /** MARKED (a Card Forge passive "reveal", e.g. Marked Cards): this side sees its opponents' hands and
     *  face-down cards. Only what's shown changes, never the rules (backend/socket/onlineMatch.js viewFor
     *  sends them; duel.gd shows them). Same as reveals in duel_state.gd. */
    reveals(side) {
        const s = this.sides[side];
        if (!s) return false;
        const has = (c, when) => this._fx(c, when).some(e => String(e.do ?? '') === 'reveal');
        if (s.field.some(c => c != null && !c.face_down && has(c, 'passive'))) return true;
        return s.leader_state === 'dormant' && s.leader != null && has(s.leader, 'dormant');
    }

    _fx(c, when) {
        if (c == null || this.inStasis(c)) return [];   // STASIS: frozen in time, no effects
        // SILENCED: its effects don't work, except its own PROMOTE (a Striver still levels up)
        const silenced = toInt(c.silence_until ?? 0) >= this.turn;
        // A Downed character's effects don't work, except as it goes Down or is KO'd, and the ones
        // that stand it back up ("At the end of your turn: if this card is Downed, it stands back up")
        const downed = !!c.downed && !['self_downed', 'self_ko'].includes(when);
        // ...but a "?" card keeps the ATK and DEF its own passive gives it (Downed isn't SILENCE)
        const ownStats = (e) => when === 'passive' && !!c.varStats && String(e.do ?? '') === 'buff' && ['', 'self'].includes(String(e.target ?? ''));
        // "*": all of them (Hustles, Ambushes), but a Gutter ability waits for the Gutter
        return foldIfDone(c.effects || []).filter(e => e && typeof e === 'object' && (when === '*' ? !['gutter', 'combo'].includes(String(e.when ?? '')) : String(e.when ?? '') === when)
            && !(silenced && String(e.do ?? '') !== 'promote')
            && !(downed && !(String(e.do ?? '') === 'stand' && String(e.target ?? '') === 'self') && !ownStats(e)));
    }

    /** A sprung Card Forge Ambush (same as _spring_fx in duel_state.gd). */
    _springFx(ctx, foe, a) {
        const vs = { side: ctx.side, slot: ctx.from, card: ctx.att, ctx };   // (ctx: "Negate the attack" marks it)
        const asks = this._inAnswer ? this._newAsks : this._asks, queued = asks.length;
        for (const e of this._fx(a, DuelState.isLasting(a) ? 'defend' : '*')) {   // (a Continuous one's other effects last)
            if (this.winner !== '') return;
            if (!this._fxCond(foe, NO_SLOT, e, ctx.att)) continue;
            if (String(e.do ?? '') === 'buff' && String(e.target ?? '') === 'attacker' && String(e.luck ?? '') !== 'double') {
                this._luckGate(foe, NO_SLOT, a, e, (won) => {   // (a coin flip or die roll on it)
                    if (!won) return;
                    const atk = toInt(this._scaled(foe, NO_SLOT, e).atk ?? 0);
                    if (atk !== 0) {
                        ctx.bonus += atk;
                        this._effect(foe, a, `${a.name}: the attacker gets ${signed(atk)} ATK this brawl`, NO_SLOT);
                    }
                    if (e.negate) this._negate(foe, NO_SLOT, a, vs);
                });
            } else {
                this._doFx(foe, NO_SLOT, a, e, vs);
            }
        }
        if (this.winner !== '') return;
        // The attack goes on, with whatever the Ambush changed, unless it negated the attack or the
        // attacker is Downed, gone or in STASIS
        const go = () => {
            if (this.winner !== '' || ctx.negated) return;
            if (this.cardAt(ctx.side, ctx.from) !== ctx.att || ctx.att.downed || this.inStasis(ctx.att) || this.cardAt(foe, ctx.target) == null) {
                this._effect(foe, a, `${a.name} stops the attack`, NO_SLOT);
                return;
            }
            this._atkResolve(ctx);
        };
        // Effects waiting on a choice (a target, DOUBLE OR NOTHING) happen before the brawl: it waits for them
        if (asks.length > queued) asks.push({ kind: 'then', side: foe, cb: go });
        else go();
    }

    /** times on attack / defend triggers: counts this one; true once it has happened enough (then counts again). */
    _fxCountFire(c, key, e) {
        if (!this._fxCount(c, key, e)) return false;
        if (toInt(e.times ?? 1) > 1) delete c.fx_count[key];
        return true;
    }

    /** times: the effect waits until its trigger has happened that many times (e.g. Downs 2 characters).
     *  total: it waits until its trigger's amounts add up to that much (e.g. 800 BURN damage). */
    _fxCount(c, key, e, vs = null) {
        const total = toInt(e.total ?? 0);
        const need = total > 0 ? total : toInt(e.times ?? 1);
        if (need <= 1) return true;
        const count = c.fx_count || {};
        count[key] = toInt(count[key] ?? 0) + (total > 0 ? toInt((vs && vs.amount) ?? 0) : 1);
        c.fx_count = count;
        return count[key] >= need;
    }

    _fxOnce(c, key, e) {
        if (!e.once) return true;
        const used = c.fx_used || {};
        if (toInt(used[key] ?? -1) === this.turn) return false;
        used[key] = this.turn;
        c.fx_used = used;
        return true;
    }

    /** Every opponent's characters, with their side. */
    _enemyChars(side) {
        const out = [];
        for (const f of this.foesOf(side)) for (const x of this.characters(f)) out.push({ side: f, slot: x.slot, card: x.card });
        return out;
    }

    _fxPool(side, e, except, standingOnly = false) {
        const clan = String(e.clan ?? '');
        return this.characters(side).filter(x => x.slot !== except && (clan === '' || x.card.clanTag === clan)
            && !(standingOnly && x.card.downed));
    }

    /** "For each": what effect e counts (same as _per_count in duel_state.gd). */
    _perCount(side, slot, e) {
        const clan = String(e.per_clan ?? ''), kind = String(e.per_kind ?? '');
        const ofClan = (x) => (clan === '' || x.clanTag === clan) && (kind === '' || x.cardType === kind);
        const s = this.sides[side];
        let n;
        switch (String(e.per ?? '')) {
            case 'allies': n = this.characters(side).filter(x => x.slot !== slot && ofClan(x.card)).length; break;
            case 'enemies': n = this._enemyChars(side).length; break;
            case 'foe_downed': n = this._enemyChars(side).filter(x => x.card.downed).length; break;
            case 'gutter': n = s.gutter.filter(ofClan).length; break;
            case 'foe_gutter': n = this.foesOf(side).reduce((t, f) => t + this.sides[f].gutter.filter(ofClan).length, 0); break;
            case 'hand': n = s.hand.filter(ofClan).length; break;
            case 'roll': n = Math.max(1, toInt(this._roll)); break;   // the die just rolled (_luckGate)
            case 'hustles_turn': n = this._hustlesThisTurn(side); break;   // Hustles you've played this turn
            case 'statused': n = this._enemyChars(side).filter(x => this._afflicted(x.card)).length; break;
            case 'burning': n = this._enemyChars(side).filter(x => x.card.burn !== undefined).length; break;   // BURNING enemies
            case 'rescues': n = toInt(s.rescued ?? 0); break;   // characters you've RESCUED this game
            case 'lost_1000': n = Math.floor(Math.max(0, toInt(s.max_morale ?? START_MORALE) - s.morale) / 1000); break;
            default:
                if (String(e.per ?? '').startsWith('st_')) {   // for each enemy with that status ("st_poison")
                    const st = String(e.per).slice(3);
                    n = this._enemyChars(side).filter(x => this.statuses(x.card).includes(st)).length;
                    break;
                }
                return 1;
        }
        if (e.per_max != null) n = Math.min(n, toInt(e.per_max));
        return n;
    }

    _scaled(side, slot, e) {
        if (String(e.per ?? '') === '') return e;
        const k = this._perCount(side, slot, e);
        const out = { ...e, atk: toInt(e.atk ?? 0) * k, def: toInt(e.def ?? 0) * k, amount: toInt(e.amount ?? 1) * k };
        delete out.per;
        return out;
    }

    /** Room for a card an effect puts onto the field: an empty lane, or a character to replace (_askReplace). */
    _roomFor(side) {
        return this._emptyLane(side) >= 0 || FRONT.some(l => this.canSacrifice(side, l));
    }

    /** A card an effect puts onto the field (call, revive, token): in the first empty lane (place(lane)),
     *  or, the field full, the player may send one of their characters to the Gutter to make room (as
     *  deploying over one does) or keep them all (keep()). The CPU replaces its weakest character only
     *  for a stronger card (better(weakest): when else to). Same as _ask_replace in duel_state.gd. */
    _askReplace(side, c, card, place, keep, better = null) {
        const lane = this._emptyLane(side);
        if (lane >= 0) { place(lane); return; }
        const mine = FRONT.filter(l => this.canSacrifice(side, l)).map(l => ({ slot: l, card: this.cardAt(side, l) }));
        if (!mine.length) { keep(); return; }
        mine.sort((a, b) => attackValue(a.card) - attackValue(b.card) || a.slot - b.slot);
        const opts = mine.map(x => ({ id: String(x.slot), label: `REPLACE ${String(x.card.name).toUpperCase()}  (${x.card.attack} / ${x.card.defense})`, side, slot: x.slot }));
        const no = { id: 'keep', label: 'KEEP THEM ALL' };
        const worth = better ? better(mine[0].card) : attackValue(card) > attackValue(mine[0].card);
        this._ask(side, 'replace', `Your field is full. Replace one of your characters with ${card.name}?`, card, worth ? [...opts, no] : [no, ...opts], (choice) => {
            if (this.winner !== '') return;
            const free = this._emptyLane(side);
            if (free >= 0) { place(free); return; }   // (a lane came free meanwhile)
            const l = toInt(choice);
            if (choice === 'keep' || !FRONT.includes(l) || !this.canSacrifice(side, l)) { keep(); return; }
            const t = this.cardAt(side, l);
            this.sides[side].field[l] = null;
            const own = this._ownerOf(side, t);
            delete t.charmed;
            t.downed = false;
            t.mods = [];
            this._clearStatus(t);
            if (!t.token || DuelState.remains(t)) this.sides[own].gutter.push(t);   // (tokens vanish, unless REMAINS)
            this._emit('tribute', { side, slot: l, card: clone(t), for: clone(card), replace: true });
            this._effect(side, c, `${c.name}: ${t.name} makes room for ${card.name}`, NO_SLOT);
            place(l);
        });
    }

    _emptyLane(side) {
        const lane = FRONT.find(l => this.sides[side].field[l] == null);
        return lane == null ? -1 : lane;
    }

    /** "Choose one" (same as _choose_fx in duel_state.gd) */
    _chooseFx(side, slot, c, opts, vs) {
        if (opts.length === 1) { this._doFx(side, slot, c, opts[0], vs); return; }
        if (!this._fxUseful(side, slot, c, opts[0], vs) && this._fxUseful(side, slot, c, opts[1], vs)) opts = [opts[1], opts[0]];
        const options = opts.map((o, k) => {
            const label = String(o.label ?? '');
            return { id: String(k), label: label !== '' ? label.toUpperCase() : String(o.do ?? '').toUpperCase() };
        });
        this._ask(side, 'fx_choice', `${c.name}: choose one`, c, options, (choice) => {
            const k = toInt(choice);
            if (k >= 0 && k < opts.length && this.winner === '') this._doFx(side, this._slotOf(side, c, slot), c, opts[k], vs);
        });
    }

    _fxUseful(side, slot, c, e, vs) {
        return this.fxCan(side, slot, c, e, vs);
    }

    /** An effect's "Only if" (if, n, if_clan) and its second condition (if2, n2, if2_clan): both must hold. */
    _fxCond(side, slot, e, def) {
        if (!this._fxCondOne(side, slot, e, def)) return false;
        if (String(e.if2 ?? '') === '') return true;
        return this._fxCondOne(side, slot, { ...e, if: e.if2, n: e.n2 ?? 1, if_clan: e.if2_clan ?? '' }, def);
    }

    _fxCondOne(side, slot, e, def) {
        const n = toInt(e.n ?? 1);
        const s = this.sides[side];
        switch (String(e.if ?? '')) {
            case 'vs_def': return def != null && (def.position === 'def' || !!def.face_down || !!def.downed);
            case 'vs_downed': return def != null && !!def.downed;
            case 'vs_atk': return def != null && def.position === 'atk' && !def.downed;
            case 'vs_burning': return def != null && def.burn !== undefined;
            // (if_clan: whose characters count; without it, the effect's clan as before)
            case 'allies': return this._fxPool(side, { ...e, clan: e.if_clan ?? e.clan }, slot).length >= n;
            case 'allies_le': return this._fxPool(side, { ...e, clan: e.if_clan ?? e.clan }, slot).length <= n;
            case 'alone': return this.characters(side).every(x => x.slot === slot);
            case 'adjacent': return this._fxPool(side, { ...e, clan: e.if_clan ?? e.clan }, slot).some(x => Math.abs(x.slot - slot) === 1);
            case 'foe_downed': return this._enemyChars(side).some(x => x.card.downed);
            case 'hand_le': return s.hand.length <= n;
            case 'morale_le': return s.morale <= n;
            case 'foe_morale_le': return this.foesOf(side).some(f => this.sides[f].morale <= n);
            case 'enemies_ge': return this._enemyChars(side).length >= n;
            case 'gutter_ge': return ofIfClan(s.gutter, e).length >= n;
            case 'foe_gutter_ge': return this.foesOf(side).some(f => this.sides[f].gutter.length >= n);
            case 'leader_dormant': return s.leader_state === 'dormant';
            case 'leader_awake': return s.leader_state === 'awake';
            case 'foe_hand_le': return this.foesOf(side).some(f => this.sides[f].hand.length <= n);
            case 'foe_hand_ge': return this.foesOf(side).some(f => this.sides[f].hand.length >= n);
            case 'foe_ambush': return this.foesOf(side).some(f => BACK.some(b => this.sides[f].field[b] != null));
            case 'authority_ge': return s.authority_max >= n;
            case 'ally_downed': return this.characters(side).some(x => x.slot !== slot && x.card.downed && ofIfClan([x.card], e).length > 0);
            case 'hand_ge': return ofIfClan(s.hand, e).length >= n;
            case 'self_def': { const me = this.cardAt(side, slot); return me != null && me.position === 'def'; }
            case 'self_atk': { const me = this.cardAt(side, slot); return me != null && me.position === 'atk' && !me.downed; }
            case 'enemies_le': return this._enemyChars(side).length <= n;
            case 'turn_ge': return this.turn >= n;
            case 'deck_le': return s.deck.length <= n;
            case 'foe_statused': return this._enemyChars(side).some(x => this._afflicted(x.card));
            case 'foe_burning': return this._enemyChars(side).some(x => x.card.burn !== undefined);
            case 'hustles_ge': return this._hustlesThisTurn(side) >= n;
            case 'morale_behind': return this.foesOf(side).some(f => this.sides[f].morale > s.morale);
            case 'morale_ahead': return this.foesOf(side).length > 0 && this.foesOf(side).every(f => this.sides[f].morale < s.morale);
            // This card's own turns on the field (its owner's turns begun since it arrived), and what it did this turn
            case 'field_turns_ge': { const me = this.cardAt(side, slot); return me != null && toInt(s.turns ?? 0) - toInt(me.field_mark ?? s.turns ?? 0) >= n; }
            case 'self_attacked': { const me = this.cardAt(side, slot); return me != null && !!me.has_attacked; }
            case 'played_ge': return (toInt(s.played_turn ?? 0) === this.turn ? toInt(s.played ?? 0) : 0) >= n;   // cards played this turn
            // This game so far
            case 'kos_ge': return this.foesOf(side).reduce((t, f) => t + toInt(this.sides[f].kod ?? 0), 0) >= n;   // enemy characters KO'd
            case 'promoted_ge': return toInt(s.promotions ?? 0) >= n;
            case 'plundered_ge': return toInt(s.plundered ?? 0) >= n;
            case 'rescued_ge': return toInt(s.rescued ?? 0) >= n;
            case 'luck_ge': return toInt(s.luck_won ?? 0) >= n;   // coin flips / die rolls won
        }
        // "An enemy is SUPPRESSED" (foe_st_suppress): an enemy character with that status
        const ifKey = String(e.if ?? '');
        if (ifKey.startsWith('foe_st_')) return this._enemyChars(side).some(x => this.statuses(x.card).includes(ifKey.slice(7)));
        return true;
    }

    _runFx(side, slot, c, when, def = null, vs = {}) {
        if (def && String(when).endsWith('deployed')) vs = { ...vs, deployed: def };   // (target "deployed": that character)
        if (def && String(when).endsWith('ally_downed')) vs = { ...vs, fallen: { side, card: def } };   // (target "fallen": that character)
        const list = this._fx(c, when);
        let i = 0;
        while (i < list.length) {
            const e = list[i];
            i += 1;
            const k = i;
            if (this.winner !== '') return;
            // "Choose one" (or): this effect or the next; the player picks one whose condition holds
            let opts = [e];
            if (e.or && i < list.length) { opts.push(list[i]); i += 1; }
            // when_clan: only when an ally of that clan is deployed (without it, the effect's clan as before)
            const wc = String(e.when_clan ?? e.clan ?? '');
            if ((when === 'ally_deployed' || when === 'dormant_ally_deployed') && wc !== '' && (def == null || def.clanTag !== wc)) continue;
            if (when === 'combo' && toInt(vs.combo ?? 0) < Math.max(2, toInt(e.combo_n ?? 2))) continue;
            opts = opts.filter(o => this._fxCond(side, slot, o, def));
            if (!opts.length || !this._fxCount(c, `${when}${k}`, e, vs)) continue;
            if (this._fxOnce(c, `${when}${k}`, e)) {
                if (toInt(e.times ?? 1) > 1 || toInt(e.total ?? 0) > 0) delete c.fx_count[`${when}${k}`];   // start counting again
                if (opts.length > 1) this._chooseFx(side, slot, c, opts, vs);
                else this._doFx(side, slot, c, opts[0], vs);
                if (e.echo && (when === 'deploy' || when === '*')) this._echoLater(side, slot, c, e);
            }
        }
    }

    /** ECHO: a "when played" effect happens again at the start of its player's next turn (_runEchoes). */
    _echoLater(side, slot, c, e) {
        const s = this.sides[side];
        const fx = { ...e };
        delete fx.echo;
        const onField = FRONT.includes(slot) || BACK.includes(slot);
        (s.echoes = s.echoes || []).push(onField ? { uid: c.uid, fx } : { uid: c.uid, fx, card: clone(c) });
    }

    /** The ECHOES due at the start of side's turn: a card on the field only while it's still there (and its
     *  effects work); a Hustle's from wherever it went. Same as _run_echoes in duel_state.gd. */
    _runEchoes(side) {
        const s = this.sides[side];
        const list = s.echoes || [];
        delete s.echoes;
        for (const x of list) {
            if (this.winner !== '') return;
            let card = x.card ?? null, slot = NO_SLOT;
            if (card == null) {
                const at = s.field.findIndex(f => f != null && f.uid === x.uid);
                if (at < 0) continue;
                card = s.field[at];
                slot = at;
                if (card.downed || this.inStasis(card) || toInt(card.silence_until ?? 0) >= this.turn) continue;
            }
            if (!this._fxCond(side, slot, x.fx, null)) continue;
            this._emit('echo', { side, slot, card: clone(card) });
            this._effect(side, card, `${card.name}: ECHO`, slot);
            this._doFx(side, slot, card, x.fx, {});
        }
    }

    /** then: a follow-up effect that happens only if this one did something ("If you do, ...").
     *  Effects that wait on a choice (a target, a card to take) run it after the answer, and not on SKIP. */
    /** follow: a follow-up (then) of an effect that has already happened: no NEGATE question of its own.
     *  asked: its player has said yes to it (Ask first). */
    _doFx(side, slot, c, e, vs = {}, follow = false, asked = false) {
        const w = this._luckWait;
        if (w && w.uid === c.uid && String(e.if_luck ?? '') !== '') {   // ("If tails, ..." waits for the bet it follows)
            const cb = w.ask.cb;
            w.ask.cb = (...answer) => { if (cb) cb(...answer); if (this.winner === '') this._doFx(side, this._slotOf(side, c, slot), c, e, vs); };
            return;
        }
        if (!follow && !asked && e.ask && String(e.if_luck ?? '') === '') { this._askFirst(side, slot, c, e, vs); return; }
        if (!follow && String(e.if_luck ?? '') === '') {   // NEGATE: an enemy may stop it (asked first: it waits)
            const by = this._negator(side, c);
            if (by) { this._askNegate(side, slot, c, e, vs, by); return; }
        }
        this._doFxGo(side, slot, c, e, vs);
    }

    /** NEGATE (a passive): once a turn, when an enemy card's effect is about to happen, its player may stop
     *  it (and what follows from it). negates: 'character' (a character's effects; the default), 'hustle'
     *  (Hustles and Ambushes) or 'any'. → the first other side's character that can, or null. */
    _negator(side, c) {
        if (this.winner !== '' || c == null) return null;
        const kind = c.cardType === 'gang_member' ? 'character' : c.cardType === 'leader' ? 'leader' : 'hustle';
        const fits = (p) => { const n = String(p.negates ?? 'character'); return n === 'any' || n === kind; };
        for (const foe of this.foesOf(side)) {
            const s = this.sides[foe];
            if (!s || toInt(s.negate_turn ?? -1) === this.turn) continue;
            for (const x of this.characters(foe)) {
                if (!isEmpty(this._passive(foe, x.slot, x.card, 'negate_fx', fits))) return { side: foe, slot: x.slot, card: x.card };
            }
        }
        return null;
    }

    /** Ask first ("You may PROMOTE this card"): its player says whether it happens now (the CPU always does).
     *  Not now: it doesn't happen this time (a once-per-turn or every-Nth-turn effect has had its turn). */
    _askFirst(side, slot, c, e, vs) {
        const what = String(e.label ?? '') !== '' ? `${String(e.label).replace(/\.$/, '')}?` : 'use its effect now?';
        const w = { uid: c.uid, ask: null };   // ("If tails, ..." after it waits for the answer: _doFx)
        w.ask = this._ask(side, 'may', `${c.name}: ${what}`, c,
            [{ id: 'yes', label: 'YES' }, { id: 'no', label: 'NOT NOW' }], (choice) => {
                if (this._luckWait === w) this._luckWait = null;
                if (this.winner !== '') return;
                const at = this._slotOf(side, c, slot);
                if (choice === 'yes') { this._doFx(side, at, c, e, vs, false, true); return; }
                this._luckLast = null;   // (it never happened: no "If heads" or "If tails" after it)
                this._emit('effect', { side, card: clone(c), text: `${c.name}: not now`, slot: at });   // (not _effect: it did nothing)
            });
        this._luckWait = w;
        this._heldAsks = toInt(this._heldAsks ?? 0) + 1;
    }

    /** NEGATE's question (the CPU negates): stop this effect, or let it happen and keep NEGATE for later. */
    _askNegate(side, slot, c, e, vs, by) {
        const w = { uid: c.uid, ask: null };   // ("If tails, ..." after it waits for the answer: _doFx)
        w.ask = this._ask(by.side, 'negate', `${c.name}'s effect is about to happen. NEGATE it with ${by.card.name}? (once a turn)`, c,
            [{ id: 'negate', label: 'NEGATE IT' }, { id: 'allow', label: 'LET IT HAPPEN (SAVE IT)' }], (choice) => {
                if (this._luckWait === w) this._luckWait = null;
                if (this.winner !== '') return;
                const s = this.sides[by.side];
                const at = this._slotOf(by.side, by.card, NO_SLOT);
                if (choice !== 'negate' || toInt(s.negate_turn ?? -1) === this.turn || at === NO_SLOT) {
                    this._doFxGo(side, this._slotOf(side, c, slot), c, e, vs);
                    return;
                }
                s.negate_turn = this.turn;
                this._luckLast = null;   // (it never happened: no "If heads" or "If tails" after it)
                this._emit('negated', { side: by.side, slot: at, card: clone(by.card), target_side: side, target: this._slotOf(side, c, slot), target_card: clone(c) });
                this._effect(by.side, by.card, `${by.card.name} NEGATES ${c.name}'s effect`, at);
            });
        this._luckWait = w;
        this._heldAsks = toInt(this._heldAsks ?? 0) + 1;
    }

    /** The effect itself, once no NEGATE stopped it: DOUBLE OR NOTHING's question, a flip or roll, then it. */
    _doFxGo(side, slot, c, e, vs) {
        if (String(e.luck ?? '') === 'double') { this._askDouble(side, slot, c, e, vs); return; }
        const now = { yes: true };   // (answered later, after a LOADED DICE question: where the card is then)
        this._luckGate(side, slot, c, e, (won) => {
            if (won && this.winner === '') this._doFxRun(side, now.yes ? slot : this._slotOf(side, c, slot), c, e, vs);
        });
        now.yes = false;
    }

    /** DOUBLE OR NOTHING (same as _ask_double in duel_state.gd): the player chooses to bet (a coin;
     *  heads, the effect happens twice; tails, not at all) or to take it once, with no flip. The CPU
     *  bets when it has LOADED DICE to fall back on. */
    _askDouble(side, slot, c, e, vs) {
        const s = this.sides[side];
        const loaded = s && toInt(s.loaded_turn ?? -1) !== this.turn
            && this.characters(side).some(x => !isEmpty(this._passive(side, x.slot, x.card, 'loaded')));
        const bet = { id: 'double', label: 'DOUBLE OR NOTHING' }, once = { id: 'once', label: 'JUST ONCE' };
        const w = { uid: c.uid, ask: null };
        w.ask = this._ask(side, 'double', `${c.name}: double or nothing? Flip a coin: heads, it happens twice; tails, not at all. Or take it once.`,
            c, loaded ? [bet, once] : [once, bet], (choice) => {
                if (this._luckWait === w) this._luckWait = null;
                if (this.winner !== '') return;
                const at = this._slotOf(side, c, slot);
                if (choice !== 'double') {
                    this._luckLast = null;   // (no flip: no "If heads" or "If tails")
                    this._effect(side, c, `${c.name}: no bet, it happens once`, at);
                    this._doFxRun(side, at, c, e, vs);
                    return;
                }
                const now = { yes: true };
                this._luckGate(side, at, c, e, (won) => {
                    if (!won || this.winner !== '') return;
                    this._doFxRun(side, now.yes ? at : this._slotOf(side, c, slot), c, e, vs);
                    if (this.winner === '') this._doFxRun(side, this._slotOf(side, c, slot), c, e, vs);   // heads: twice
                });
                now.yes = false;
            });
        this._luckWait = w;
    }

    _doFxRun(side, slot, c, e, vs) {
        this._doFxThen(side, slot, c, e, vs);
        if (e.negate) this._negate(side, slot, c, vs);   // ("... and negate the attack": an Ambush)
    }

    /** The arena's effect, for every card and player alike (rules.arena_bonus: the server sets it from
     *  godot/data/arenas.json in every mode but Ranked). Any of: boost (an effect kind or a list, e.g.
     *  ["burn", "stoke"]) + amount: those effects are stronger by amount (this); atk / def: every character's
     *  stats (_recalc); direct: direct attacks' damage (_atkStrike); authority / draw: extra each turn, and
     *  morale: regained (or lost, below 0) at the start of each turn (_beginTurn, _arenaMorale). */
    _arenaBoost(c, e) {
        let n = 0;
        for (const b of [this.rules.arena_bonus, this._weather()]) {   // (the weather's adds to the arena's)
            const kinds = b ? (Array.isArray(b.boost) ? b.boost : [b.boost]).map(String) : [];
            if (c && kinds.includes(String(e.do ?? ''))) n += Math.max(0, toInt(b.amount));
        }
        return n;
    }

    /** This turn's weather (rules.weather: the server's fronts, [{from, until, kind, bonus}], backend/utils/weather.js):
     *  the front over this turn, its effect for every card and player alike while it lasts (an arena effect's kinds:
     *  boost + amount, atk / def, direct), or null (clear skies, or weather that's only scenery: no bonus). */
    _weather() {
        const w = this.rules.weather;
        if (!Array.isArray(w)) return null;
        const f = w.find(x => x && typeof x === 'object' && this.turn >= toInt(x.from) && this.turn < toInt(x.until));
        return f && f.bonus && typeof f.bonus === 'object' ? f.bonus : null;
    }

    /** The arena's Morale at the start of a player's turn (rules.arena_bonus.morale: regained, or lost below 0). */
    _arenaMorale(side) {
        const b = this.rules.arena_bonus, n = toInt(b?.morale);
        const why = String(b?.title ?? '') || 'THE ARENA';
        if (n > 0) this._heal(side, null, n, -1, why);
        else if (n < 0) {
            this._emit('notice', { side, text: `${why}: -${-n} MORALE` });
            this._damage(side, -n);
        }
    }

    /** A sprung Ambush stops the attack (vs.ctx: the attack; nothing outside one). */
    _negate(side, slot, c, vs) {
        if (!vs || !vs.ctx || vs.ctx.negated) return;
        vs.ctx.negated = true;
        this._effect(side, c, `${c.name} negates the attack`, slot);
    }

    _doFxThen(side, slot, c, e, vs) {
        const then = e.then && typeof e.then === 'object' ? e.then : null;
        if (then == null) { this._doFxOne(side, slot, c, e, vs); return; }
        const did = this._did, asks = this._inAnswer ? this._newAsks : this._asks, queued = asks.length;
        // (COLLATERAL in the "If you do": the characters next to the one this effect hit, _fxApply's vs.hit)
        const next = () => { if (this.winner === '') this._doFx(side, this._slotOf(side, c, slot), c, then, vs && vs.hit ? { ...vs, victim: vs.hit } : vs, true); };
        if (vs) delete vs.hit;
        this._doFxOne(side, slot, c, e, vs);
        if (this._did > did) next();
        else if (asks.length > queued) {
            const ask = asks[queued], cb = ask.cb;
            ask.cb = (...answer) => { const before = this._did; if (cb) cb(...answer); if (this._did > before) next(); };
        }
    }

    _doFxOne(side, slot, c, e, vs = {}) {
        const s = this.sides[side];
        if (String(e.per ?? '') !== '') {   // "for each ...": nothing to count, nothing happens
            if (this._perCount(side, slot, e) <= 0) return;
            e = this._scaled(side, slot, e);
        }
        const boost = this._arenaBoost(c, e);
        if (boost) e = { ...e, amount: toInt(e.amount ?? 1) + boost };
        const n = Math.max(1, toInt(e.amount ?? 1));
        switch (String(e.do ?? '')) {
            case 'buff': {
                const mod = { atk: toInt(e.atk), def: toInt(e.def), until_turn: this._until(e) };
                if (DuelState.isEquip(c)) mod.equip = c.uid;   // (an Equip's changes leave with it: _recalc)
                const label = statText(mod);
                this._fxApply(side, slot, c, e, vs, 'any', label, (x) => {
                    x.card.mods.push({ ...mod });
                    return `${x.card.name}: ${label}`;
                }, `${c.name}: ${label} to %s`);
                break;
            }
            case 'down':
                this._fxApply(side, slot, c, e, vs, 'standing', 'DOWN', (x) => {
                    const name = x.card.name;
                    return this._goDown(x.side, x.slot, x.card) === 'ko' ? `${c.name} Downs ${name}: it's BRITTLE, so it's KO'd` : `${c.name} Downs ${name}`;
                }, `${c.name} Downs %s`);
                break;
            case 'ko':
                this._fxApply(side, slot, c, e, vs, 'any', 'KO', (x) => {
                    const name = x.card.name;
                    this._ko(x.side, x.slot);
                    return `${c.name} KOs ${name}`;
                }, `${c.name} KOs %s`);
                break;
            case 'ready':
                // Characters that already attacked this turn may attack again (at most once more each turn)
                this._fxApply(side, slot, c, e, vs, 'spent', 'attack again', (x) => {
                    x.card.has_attacked = false;
                    x.card.again_turn = this.turn;
                    return `${x.card.name} may attack again this turn`;
                }, `${c.name}: %s may attack again this turn`);
                break;
            case 'stand':
                this._fxApply(side, slot, c, e, vs, 'downed', 'stand up', (x) => {
                    x.card.downed = false;
                    delete x.card.down_turns;
                    this._emit('stand', { side: x.side, slot: x.slot, card: clone(x.card) });
                    if (x.side === side) this._rescued(side, x.slot, x.card);
                    return `${x.card.name} stands back up`;
                }, `${c.name}: %s stand back up`);
                break;
            case 'bounce':
                this._fxApply(side, slot, c, e, vs, 'any', 'send back to the hand', (x) => {
                    const name = x.card.name;
                    this._bounce(x.side, x.slot);
                    return `${c.name} sends ${name} back to the hand`;
                }, `${c.name} sends %s back to the hand`);
                break;
            case 'topdeck':   // back on top of its owner's deck: they draw it again
                this._fxApply(side, slot, c, e, vs, 'any', 'put on top of the deck', (x) => {
                    const name = x.card.name;
                    this._topdeck(x.side, x.slot);
                    return `${c.name} puts ${name} on top of its owner's deck`;
                }, `${c.name} puts %s on top of the deck`);
                break;
            case 'exile':   // gone for good: not to the Gutter, so nothing can bring it back
                this._fxApply(side, slot, c, e, vs, 'any', 'EXILE', (x) => {
                    const name = x.card.name;
                    this._exile(x.side, x.slot);
                    return `${c.name} EXILES ${name}`;
                }, `${c.name} EXILES %s`);
                break;
            case 'set_stats': {   // its ATK and / or DEF become these numbers: earlier changes stop counting, later ones still do
                const mod = { until_turn: this._until(e) };
                if (DuelState.isEquip(c)) mod.equip = c.uid;
                if (e.atk != null && e.atk !== '') mod.set_atk = Math.max(0, toInt(e.atk));
                if (e.def != null && e.def !== '') mod.set_def = Math.max(0, toInt(e.def));
                const label = setText(mod);
                this._fxApply(side, slot, c, e, vs, 'any', label, (x) => {
                    x.card.mods.push({ ...mod });
                    this._recalc();
                    return `${x.card.name}: ${label}`;
                }, `${c.name}: ${label} for %s`);
                break;
            }
            case 'swap': {   // ATK and DEF trade places (until the end of the turn, the next, or for good)
                const until = this._until(e);
                this._fxApply(side, slot, c, e, vs, 'any', 'swap ATK and DEF', (x) => {
                    x.card.mods.push(DuelState.isEquip(c) ? { swap: true, until_turn: until, equip: c.uid } : { swap: true, until_turn: until });
                    return `${x.card.name}: ATK and DEF swapped`;
                }, `${c.name} swaps the ATK and DEF of %s`);
                break;
            }
            case 'cleanse':   // CLEANSE: its statuses are gone (STASIS, FREEZE, STUN, BLIND, SUPPRESS, SILENCE, POISON, BURN, BLEED, BOUNTY)
                this._fxApply(side, slot, c, e, vs, 'statused', 'cleanse', (x) => {
                    const kept = x.card.undead_given, shown = x.card.unshrouded, braced = x.card.brace_turn;
                    this._clearStatus(x.card);
                    if (kept) x.card.undead_given = kept;
                    if (shown) x.card.unshrouded = shown;   // (a SHROUD that's gone stays gone)
                    if (braced != null) x.card.brace_turn = braced;
                    delete x.card.stun_until;
                    this._emit('cleanse', { side: x.side, slot: x.slot, card: clone(x.card) });
                    return `${x.card.name} is cleansed`;
                }, `${c.name} cleanses %s`);
                break;
            case 'rewind':   // REWIND: its ATK / DEF changes are undone (back to its printed stats)
                this._fxApply(side, slot, c, e, vs, 'changed', 'rewind', (x) => {
                    x.card.mods = [];
                    this._recalc();
                    this._emit('rewind', { side: x.side, slot: x.slot, card: clone(x.card) });
                    return `${x.card.name} is rewound to its printed ATK and DEF`;
                }, `${c.name} rewinds %s`);
                break;
            case 'negate':   // an Ambush: the attack stops (older cards; now an option on any effect: negate)
                this._negate(side, slot, c, vs);
                break;
            case 'jam':   // JAM: the opponent can't spring Ambushes until the end of their next turn
                for (const foe of this.foesOf(side)) {
                    this.sides[foe].jam_until = this._ownerNextTurn(foe);
                    this._emit('jam', { side: foe, until: this.sides[foe].jam_until });
                }
                this._effect(side, c, `${c.name} JAMS your opponent's Ambushes`, slot);
                break;
            case 'barricade':   // BARRICADE N: the next N Morale damage before your next turn is prevented
                s.barricade = toInt(s.barricade ?? 0) + n;
                this._emit('barricade', { side, amount: s.barricade });
                this._effect(side, c, `${c.name} raises a BARRICADE of ${n}`, slot);
                break;
            case 'bounty':   // BOUNTY X: when it's KO'd, whoever put the bounty on it draws X
                this._fxApply(side, slot, c, e, vs, 'any', 'put a BOUNTY on', (x) => {
                    x.card.bounty = { by: side, n };
                    return `${c.name} puts a BOUNTY of ${n} on ${x.card.name}`;
                }, `${c.name} puts a BOUNTY of ${n} on %s`);
                break;
            case 'force_def':
                this._fxApply(side, slot, c, e, vs, 'attackers', 'force into DEF', (x) => {
                    x.card.position = 'def';
                    x.card.position_turn = this.turn;
                    this._emit('position', { side: x.side, slot: x.slot, card: clone(x.card) });
                    return `${c.name} forces ${x.card.name} into DEF`;
                }, `${c.name} forces %s into DEF`);
                break;
            case 'stun':
                this._fxApply(side, slot, c, e, vs, 'any', 'stun', (x) => {
                    x.card.stun_until = this._ownerNextTurn(x.side);
                    return `${c.name} stuns ${x.card.name}: it can't attack next turn`;
                }, `${c.name} stuns %s`);
                break;
            case 'blind':   // BLIND: until its owner's next turn ends, each of its attacks is a coin flip (tails: it misses)
                this._fxApply(side, slot, c, e, vs, 'any', 'BLIND', (x) => {
                    x.card.blind_until = this._ownerNextTurn(x.side);
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'blind', card: clone(x.card) });
                    return `${c.name} BLINDS ${x.card.name}: its attacks have a 50% chance to miss`;
                }, `${c.name} blinds %s`);
                break;
            case 'shield':
                this._fxApply(side, slot, c, e, vs, 'unshielded', 'shield', (x) => {
                    x.card.shield = true;
                    return `${x.card.name} is shielded from the next defeat`;
                }, `${c.name} shields %s`);
                break;
            case 'influence': {
                // A Dormant leader regains Influence, up to what it started with
                const l = s.leader;
                if (s.leader_state !== 'dormant' || l == null) break;
                const gain = Math.min(n, toInt(l.influence_max ?? l.influence) - toInt(l.influence));
                if (gain <= 0) break;
                l.influence += gain;
                this._effect(side, c, `${c.name}: ${l.name} regains ${gain} Influence`, slot);
                this._emit('leader_heal', { side, amount: gain, influence: l.influence });
                break;
            }
            case 'ramp': {
                // More Authority every turn from now on (and this turn)
                const before = s.authority_max;
                s.authority_max = Math.min(MAX_AUTHORITY, s.authority_max + n);
                const d = s.authority_max - before;
                if (d <= 0) break;
                s.authority += d;
                this._effect(side, c, `${c.name}: +${d} max Authority`, slot);
                this._authEv(side, d);
                break;
            }
            case 'silence':
                this._fxApply(side, slot, c, e, vs, 'any', 'silence', (x) => {
                    x.card.silence_until = String(e.until ?? 'turn') === 'forever' ? FOREVER : this.turn + (String(e.until ?? 'turn') === 'next_turn' ? this._roundSpan() : 0);
                    this._recalc();
                    return `${c.name} silences ${x.card.name}: its effects stop`;
                }, `${c.name} silences %s`);
                break;
            case 'draw':
                this._effect(side, c, `${c.name}: draw ${n}`, slot);
                for (let i = 0; i < n; i++) this._draw(side);
                break;
            case 'loot': {   // draw N, then discard discard_n (as many as drawn unless set; 0: none)
                const d = Math.max(0, toInt(e.discard_n ?? n));
                this._effect(side, c, `${c.name}: draw ${n}, then discard ${d}`, slot);
                for (let i = 0; i < n && this.winner === ''; i++) this._draw(side);
                const k = Math.min(d, s.hand.length);
                if (k > 0 && this.winner === '') this._askDiscard(side, k, null, `${c.name}: loot`);
                break;
            }
            case 'search': {
                const found = this._fxTake(side, c, e, s.deck, `${c.name}: choose a card to add to your hand`, (card) => {
                    s.hand.push(card);
                    // What it found stays hidden from the other players, unless the card says to reveal it
                    this._effect(side, c, `${c.name}: searches the deck for ${card.name}`, slot,
                        e.reveal === true ? '' : `${c.name}: searches the deck for a card`);
                    this._emit('draw', { side, card: clone(card), opening: false });
                    return true;
                }, () => this._shuffleDeck(side));
                if (!found) this._emit('effect', { side, card: clone(c), text: `${c.name}: nothing to find in the deck`, slot });   // (not something done)
                break;
            }
            case 'revive':
            case 'call': {
                // A character from your Gutter (revive) or deck (call) onto the field, in the first
                // empty lane, in ATK (the field full: the player may replace one of their characters)
                if (!this._roomFor(side)) break;
                const fromDeck = String(e.do ?? '') === 'call';
                // (from: 'foe': a character from the opponent's Gutter, which fights for you from now on)
                const robbed = !fromDeck && e.from === 'foe' ? this.foesOf(side).find(f => this.sides[f].gutter.some(x => this._fxKindOk(x, e))) : null;
                if (!fromDeck && e.from === 'foe' && robbed == null) break;
                const pile = fromDeck ? s.deck : robbed != null ? this.sides[robbed].gutter : s.gutter;
                const place = (card, lane) => {
                    card.downed = false;
                    card.mods = [];
                    this._clearStatus(card);
                    delete card.fx_count;
                    if (!fromDeck) this._emit('recover', robbed != null ? { side, card: clone(card), from_side: robbed } : { side, card: clone(card) });
                    delete card.rise_turn;   // (taken before it could rise)
                    card.position = e.position === 'def' ? 'def' : 'atk';   // (position: "def": it comes in DEF)
                    card.face_down = false;
                    card.has_attacked = false;
                    card.deployed_turn = this.turn;
                    s.field[lane] = card;
                    const ev = { side, slot: lane, card: clone(card) };
                    if (fromDeck) ev.from = 'deck';
                    this._emit('summon', ev);
                    this._effect(side, c, fromDeck ? `${c.name}: ${card.name} is called in` : robbed != null ? `${c.name} raises ${card.name} from the enemy's Gutter` : `${c.name}: ${card.name} is back on the street`, slot);
                    this._recalc();
                    if (this.cardAt(side, lane) === card) this._onDeploy(side, lane, card);   // (it counts as deployed)
                    return true;
                };
                this._fxTake(side, c, e, pile, `${c.name}: choose a character to ${fromDeck ? 'call in' : 'bring back'}`, (card, cont) => {
                    const free = this._emptyLane(side);
                    if (free >= 0) return place(card, free);
                    this._askReplace(side, c, card, (l) => cont(place(card, l)), () => { pile.push(card); cont(false); });
                    return 'wait';
                }, fromDeck ? () => this._shuffleDeck(side) : null);
                break;
            }
            case 'token': {
                // Copies of a token card (Card Forge: marked Token, never in packs or decks) in the
                // first empty lanes, in ATK (the field full: the player may replace characters for
                // them). They vanish when they leave the field.
                const spec = String(e.token ?? '');
                if (spec === '' || !CARD_CATALOG[spec]) break;
                let made = 0;
                const one = (lane) => {
                    const t = this.makeCard(spec);
                    t.token = true;
                    t.deployed_turn = this.turn;
                    s.field[lane] = t;
                    this._emit('summon', { side, slot: lane, card: clone(t), from: 'token' });
                    made += 1;
                    this._recalc();
                    if (this.cardAt(side, lane) === t) this._onDeploy(side, lane, t);   // (it counts as deployed)
                };
                const finish = () => {
                    if (made > 0) {
                        this._effect(side, c, `${c.name}: ${made} ${CARD_CATALOG[spec].name ?? 'token'} token${made === 1 ? '' : 's'} join${made === 1 ? 's' : ''} the fight`, slot);
                        this._recalc();
                    }
                };
                const more = (k) => {
                    for (; k > 0 && this._emptyLane(side) >= 0; k--) one(this._emptyLane(side));
                    if (k <= 0 || this.winner !== '') { finish(); return; }
                    this._askReplace(side, c, { ...CARD_CATALOG[spec], token: true }, (l) => { one(l); more(k - 1); }, finish);
                };
                more(Math.min(n, FRONT.length));
                break;
            }
            case 'break_ambush':
            case 'shatter':
            case 'wreck': {
                // The opponent's face-down cards in the back row (break_ambush), its face-up Continuous and
                // Equip cards (shatter), or either (wreck): with more of them than it destroys, the player
                // chooses which (_wreckPick)
                const kind = String(e.do);
                const hit = (a) => a != null && (kind === 'wreck' || !!a.face_down === (kind === 'break_ambush'));
                this._withFoe(side, c, vs, (f) => BACK.some(b => hit(this.sides[f].field[b])), (foe) => this._wreckPick(side, slot, c, foe, hit, n));
                break;
            }
            case 'recover': {
                const back = this._fxTake(side, c, e, s.gutter, `${c.name}: choose a card to return to your hand`, (card) => {
                    card.downed = false;
                    card.mods = [];
                    s.hand.push(card);
                    this._effect(side, c, `${c.name}: ${card.name} returns to the hand`, slot);
                    this._emit('recover', { side, card: clone(card) });
                    return true;
                });
                if (back) return;
                break;
            }
            case 'discard':
                this._withFoe(side, c, vs, (f) => this.sides[f].hand.length > 0, (foe) => {
                    const k = Math.min(n, this.sides[foe].hand.length);
                    this._effect(side, c, `${c.name}: your opponent discards ${k}`, slot);
                    this._askDiscard(foe, k, null, `${c.name} makes you discard`);
                });
                break;
            case 'mill':
                this._withFoe(side, c, vs, (f) => this.sides[f].deck.length > 0, (foe) => {
                    const fd = this.sides[foe].deck;
                    const lost = Math.min(n, fd.length);
                    this._effect(side, c, `${c.name}: your opponent loses ${lost} card${lost === 1 ? '' : 's'} from the deck`, slot);
                    for (let i = 0; i < lost; i++) {
                        const milled = fd.pop();
                        this.sides[foe].gutter.push(milled);
                        this._emit('mill', { side: foe, card: clone(milled) });
                        this._toGutterFx(foe, milled);
                    }
                });
                break;
            case 'mill_self': {   // the top N cards of your own deck go to your Gutter (fills it on purpose)
                const lost = Math.min(n, s.deck.length);
                if (lost <= 0) break;
                this._effect(side, c, `${c.name}: the top ${lost} card${lost === 1 ? '' : 's'} of your deck go${lost === 1 ? 'es' : ''} to your Gutter`, slot);
                for (let i = 0; i < lost; i++) {
                    const milled = s.deck.pop();
                    if (milled == null) break;   // (a milled card's own effect may have drawn the rest)
                    s.gutter.push(milled);
                    this._emit('mill', { side, card: clone(milled) });
                    this._toGutterFx(side, milled);
                }
                break;
            }
            case 'entomb': {   // a card of your choice (filters like search) from your deck to your Gutter
                const sent = this._fxTake(side, c, e, s.deck, `${c.name}: choose a card to send to your Gutter`, (card) => {
                    s.gutter.push(card);
                    this._effect(side, c, `${c.name}: sends ${card.name} from the deck to the Gutter`, slot);
                    this._emit('mill', { side, card: clone(card) });
                    this._toGutterFx(side, card);
                    return true;
                }, () => this._shuffleDeck(side));
                if (!sent) this._emit('effect', { side, card: clone(c), text: `${c.name}: nothing in the deck to send`, slot });   // (not something done)
                break;
            }
            case 'tax':   // TAX N: the opponent gets N less Authority on their next turn
                this._withFoe(side, c, vs, () => true, (foe) => {
                    this.sides[foe].tax = toInt(this.sides[foe].tax ?? 0) + n;
                    this._effect(side, c, `${c.name}: TAX ${n}: your opponent gets ${n} less Authority next turn`, slot);
                });
                break;
            case 'debt':   // DEBT N: the opponent's next card costs N more (one played before their next turn ends)
                this._withFoe(side, c, vs, () => true, (foe) => {
                    const fs = this.sides[foe];
                    const owed = fs.debt && toInt(fs.debt.until) >= this.turn ? toInt(fs.debt.n) : 0;
                    fs.debt = { n: owed + n, until: this._ownerNextTurn(foe) };
                    this._emit('debt', { side: foe, amount: owed + n });
                    this._effect(side, c, `${c.name}: DEBT ${n}: your opponent's next card costs ${n} more`, slot);
                });
                break;
            case 'rally': {   // RALLY N: your other characters get +N ATK this turn
                const crew = this.characters(side).filter(x => x.card !== c);
                if (!crew.length) break;
                for (const x of crew) x.card.mods.push({ atk: n, def: 0, until_turn: this.turn });
                this._emit('rally', { side, slot, slots: crew.map(x => x.slot), amount: n });
                this._recalc();
                this._effect(side, c, `${c.name} RALLIES the crew: ${crew.length} of your characters get +${n} ATK this turn`, slot);
                break;
            }
            case 'reshuffle': {   // up to N cards from your Gutter (the oldest, or with choose the player picks; not tokens) shuffled back into your deck
                const back = [];
                const finish = () => {
                    if (!back.length) return;
                    this._effect(side, c, `${c.name}: ${back.length} card${back.length === 1 ? '' : 's'} from your Gutter shuffled back into your deck`, slot);
                    this._emit('recycle', { side, count: back.length });
                    this._shuffleDeck(side);
                };
                const reset = (x) => {
                    x.mods = [];
                    x.downed = false;
                    this._clearStatus(x);
                    delete x.fx_count;
                    delete x.rise_turn;
                    x.has_attacked = false;
                    x.face_down = false;
                    s.deck.push(x);
                    back.push(x);
                };
                if (e.choose) {   // one at a time (it can stop early: "up to")
                    if (this._fxTake(side, c, e, s.gutter, `${c.name}: choose a card to shuffle back into your deck`, (x) => { reset(x); return true; }, finish)) return;
                    break;
                }
                for (const x of s.gutter.filter(x => !x.token).slice(0, n)) {
                    s.gutter.splice(s.gutter.indexOf(x), 1);
                    reset(x);
                }
                finish();
                break;
            }
            case 'tribute_damage': {   // a Heavy: the ATK of the characters it sacrificed, as Morale damage
                const dmg = toInt(c.tribute_atk ?? 0);
                if (dmg <= 0) break;
                this._withFoe(side, c, vs, () => true, (foe) => {
                    this._effect(side, c, `${c.name}: ${dmg} Morale damage (the ATK it sacrificed)`, slot);
                    this._damage(foe, dmg);
                });
                break;
            }
            case 'give_undead':   // UNDEAD for a character: the next time it's KO'd, it rises at the end of the turn
                this._fxApply(side, slot, c, e, vs, 'unrisen', 'UNDEAD', (x) => {
                    x.card.undead_given = true;
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'undead', card: clone(x.card) });
                    return `${x.card.name} is UNDEAD: it will rise once after it's KO'd`;
                }, `${c.name} makes %s UNDEAD`);
                break;
            case 'exile_gutter':   // the newest cards in the opponent's Gutter, out of the game
                this._withFoe(side, c, vs, (f) => this.sides[f].gutter.length > 0, (foe) => {
                    const g = this.sides[foe].gutter;
                    const gone = g.slice(Math.max(0, g.length - n));
                    this._exileGutter(foe, gone);
                    this._effect(side, c, `${c.name} EXILES ${gone.length} card${gone.length === 1 ? '' : 's'} from the enemy's Gutter`, slot);
                });
                break;
            case 'absorb': {   // tribute one of your characters (or the one just deployed): this card gains its ATK and DEF
                if (this.cardAt(side, slot) !== c) break;
                const take = (x) => {
                    if (this.cardAt(side, slot) !== c || this.cardAt(x.side, x.slot) !== x.card) return `${c.name} can't tribute it now`;
                    const atk = toInt(x.card.attack), def = toInt(x.card.defense), name = x.card.name;
                    this._ko(x.side, x.slot);
                    c.mods.push({ atk, def, until_turn: FOREVER });
                    this._recalc();
                    this._emit('absorb', { side, slot, from_slot: x.slot, atk, def, card: clone(c) });
                    return `${c.name} tributes ${name}: +${atk} ATK and +${def} DEF`;
                };
                if (String(e.target ?? '') === 'deployed') {   // the player may say no
                    const x = this._fxTargets(side, slot, c, e, vs, 'any').find(t => t.side === side && t.card !== c);
                    if (!x) break;
                    const worth = x.card.token || toInt(x.card.attack) + toInt(x.card.defense) <= toInt(c.attack) + toInt(c.defense);
                    const yes = { id: 'yes', label: `TRIBUTE ${String(x.card.name).toUpperCase()}` }, no = { id: 'no', label: 'KEEP IT' };
                    this._ask(side, 'absorb', `${c.name}: tribute ${x.card.name}? ${c.name} gains its ATK and DEF`, x.card, worth ? [yes, no] : [no, yes], (choice) => {
                        if (choice === 'yes' && this.winner === '') this._effect(side, c, take(x), slot);
                    });
                    break;
                }
                this._fxApply(side, slot, c, e, vs, 'absorbable', 'tribute', take, `${c.name} tributes %s`);
                break;
            }
            case 'promote_ally':   // PROMOTE one (or all) of your Strivers
                this._fxApply(side, slot, c, e, vs, 'promotable', 'PROMOTE', (x) => {
                    const name = x.card.name;
                    this._promote(x.side, x.slot, c.name);
                    return `${c.name} PROMOTES ${name}`;
                }, `${c.name} PROMOTES %s`);
                break;
            case 'charm':   // CHARM: take control of an enemy character until the end of the turn
                this._fxApply(side, slot, c, e, vs, 'charmable', 'CHARM', (x) => {
                    // A full front row: one of yours may make room (the CPU gives up only a Downed one for a turn's loan)
                    const said = { sync: true, text: '' };
                    const say = (t, l) => { if (said.sync) said.text = t; else this._effect(side, c, t, l); };
                    this._askReplace(side, c, x.card, (lane) => {
                        if (this.cardAt(x.side, x.slot) !== x.card) { say(`${x.card.name} is gone: the CHARM fails`, NO_SLOT); return; }
                        this.sides[x.side].field[x.slot] = null;
                        x.card.charmed = { owner: x.side, slot: x.slot, until: this.turn };
                        x.card.has_attacked = false;
                        delete x.card.rest_turn;
                        this.sides[side].field[lane] = x.card;
                        this._emit('charm', { side: x.side, slot: x.slot, to_side: side, to_slot: lane, card: clone(x.card) });
                        this._recalc();
                        say(`${c.name} CHARMS ${x.card.name}: it fights for ${side === this.active ? 'its charmer' : 'the other side'} this turn`, lane);
                    }, () => say(`${x.card.name} resists the CHARM (no room)`, NO_SLOT), (weakest) => !!weakest.downed);
                    said.sync = false;
                    return said.text || `${c.name} CHARMS ${x.card.name}: make room for it?`;
                }, `${c.name} CHARMS %s`);
                break;
            case 'plunder': {   // PLUNDER: an opponent's card becomes yours (from their hand, deck, Gutter or field)
                const from = String(e.from ?? 'hand');
                if (from === 'field') {   // one of their characters fights for you from now on (CHARM, for good)
                    this._fxApply(side, slot, c, e, vs, 'charmable', 'PLUNDER', (x) => {
                        // A full front row: one of yours may make room for it (for good: the CPU, for a stronger card)
                        const said = { sync: true, text: '' };
                        const say = (t, l) => { if (said.sync) said.text = t; else this._effect(side, c, t, l); };
                        this._askReplace(side, c, x.card, (lane) => {
                            if (this.cardAt(x.side, x.slot) !== x.card) { say(`${x.card.name} is gone: nothing to PLUNDER`, NO_SLOT); return; }
                            this.sides[x.side].field[x.slot] = null;
                            x.card.has_attacked = false;   // (it joins the crew, ready to fight: it may attack this turn, as with CHARM)
                            delete x.card.rest_turn;
                            this.sides[side].field[lane] = x.card;
                            this._emit('charm', { side: x.side, slot: x.slot, to_side: side, to_slot: lane, card: clone(x.card), plunder: true });
                            this.sides[side].plundered = toInt(this.sides[side].plundered ?? 0) + 1;
                            this._recalc();
                            say(`${c.name} PLUNDERS ${x.card.name}: it fights for its new crew`, lane);
                        }, () => say(`${x.card.name} can't be PLUNDERED (no room)`, NO_SLOT));
                        said.sync = false;
                        return said.text || `${c.name} PLUNDERS ${x.card.name}: make room for it?`;
                    }, `${c.name} PLUNDERS %s`);
                    break;
                }
                // (a plundered card is shown to everyone: it goes into the plunderer's hand)
                const take = (foe, card, where) => {
                    card.downed = false;
                    card.mods = [];
                    card.face_down = false;
                    delete card.rise_turn;   // (an UNDEAD card taken from the Gutter doesn't rise)
                    s.hand.push(card);
                    this._emit('plunder', { side, from_side: foe, from: where, card: clone(card) });
                    s.plundered = toInt(s.plundered ?? 0) + 1;   // (cards PLUNDERED this game: a leader can Awaken on it)
                    this._effect(side, c, `${c.name} PLUNDERS ${card.name} from the enemy's ${where === 'gutter' ? 'Gutter' : where}`, slot);
                };
                const has = (f) => {
                    const fs = this.sides[f];
                    return from === 'deck' ? fs.deck.length > 0 : from === 'gutter' ? fs.gutter.some(y => !y.token && this._fxKindOk(y, e)) : fs.hand.some(y => this._fxKindOk(y, e));
                };
                this._withFoe(side, c, vs, has, (foe) => {
                    const fs = this.sides[foe];
                    if (from === 'deck') {   // the top card(s)
                        for (let i = 0; i < n && fs.deck.length > 0 && this.winner === ''; i++) take(foe, fs.deck.pop(), 'deck');
                    } else if (from === 'gutter') {
                        this._fxTake(side, c, e, fs.gutter, `${c.name}: choose a card to PLUNDER from the enemy's Gutter`, (card) => { take(foe, card, 'gutter'); return true; });
                    } else this._plunderHand(side, c, e, foe, n, take);
                });
                break;
            }
            case 'damage':
                if (e.to === 'self') {   // the card's own player loses it (a risk or a price; a BARRICADE doesn't stop it)
                    this._effect(side, c, `${c.name}: you lose ${n} Morale`, slot);
                    this._damage(side, n, true);
                    break;
                }
                this._withFoe(side, c, vs, () => true, (foe) => {
                    this._effect(side, c, `${c.name}: ${n} Morale damage`, slot);
                    this._damage(foe, n);
                });
                break;
            case 'heal':
                this._heal(side, c, n, slot);
                break;
            case 'drain':
                this._withFoe(side, c, vs, () => true, (foe) => {
                    this._effect(side, c, `${c.name} drains ${n} Morale`, slot);
                    this._damage(foe, n);
                    if (this.winner === '') this._heal(side, c, n, slot);
                });
                break;
            case 'authority':
                s.authority += n;
                this._effect(side, c, `${c.name}: +${n} Authority this turn`, slot);
                this._authEv(side, n);
                break;
            case 'promote':
                if (this.cardAt(side, slot) === c) this._promote(side, slot, c.name);
                break;
            case 'attack_again':
                // At most one extra attack per card each turn, so no trigger can attack forever
                if (this.cardAt(side, slot) === c && c.has_attacked && c.again_turn !== this.turn) {
                    c.has_attacked = false;
                    c.again_turn = this.turn;
                    this._effect(side, c, `${c.name} may attack again this turn`, slot);
                }
                break;
            case 'poison': case 'burn': {
                const kind = String(e.do);
                this._fxApply(side, slot, c, e, vs, 'any', kind.toUpperCase(), (x) => {
                    const cur = x.card[kind] || {};
                    x.card[kind] = { amt: Math.max(n, toInt(cur.amt ?? 0)), left: STATUS_TICKS };
                    this._emit('status', { side: x.side, slot: x.slot, kind, card: clone(x.card) });
                    return kind === 'poison' ? `${x.card.name} is POISONED: -${n} ATK each turn`
                        : `${x.card.name} is BURNING: its owner loses ${n} Morale each turn`;
                }, `${c.name} ${kind === 'poison' ? 'poisons' : 'burns'} %s`);
                break;
            }
            case 'corrode':   // CORRODE X: at the start of its owner's next 3 turns, it loses X DEF
                this._fxApply(side, slot, c, e, vs, 'any', 'CORRODE', (x) => {
                    const cur = x.card.corrode || {};
                    x.card.corrode = { amt: Math.max(n, toInt(cur.amt ?? 0)), left: STATUS_TICKS };
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'corrode', card: clone(x.card) });
                    return `${x.card.name} is CORRODED: -${n} DEF each turn`;
                }, `${c.name} corrodes %s`);
                break;
            case 'confuse':   // CONFUSE: until its owner's next turn ends, each of its attacks is a coin flip (tails: a wrong target)
                this._fxApply(side, slot, c, e, vs, 'any', 'CONFUSE', (x) => {
                    x.card.confuse_until = this._ownerNextTurn(x.side);
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'confuse', card: clone(x.card) });
                    return `${c.name} CONFUSES ${x.card.name}: its attacks may hit the wrong target`;
                }, `${c.name} confuses %s`);
                break;
            case 'stoke':   // STOKE (Arsonists): a character already BURNING burns more (only those: _fxTargets)
                this._fxApply(side, slot, c, e, vs, 'any', 'STOKE', (x) => {
                    const cur = x.card.burn;
                    const amt = cur !== undefined ? toInt(cur.amt ?? 0) + n : n;
                    x.card.burn = { amt, left: STATUS_TICKS };
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'burn', card: clone(x.card) });
                    return cur !== undefined ? `${c.name} STOKES the fire on ${x.card.name}: its owner loses ${amt} Morale each turn`
                        : `${x.card.name} is BURNING: its owner loses ${n} Morale each turn`;
                }, `${c.name} stokes %s`);
                break;
            case 'bleed':
                this._fxApply(side, slot, c, e, vs, 'any', 'BLEED', (x) => {
                    x.card.bleed = Math.max(n, toInt(x.card.bleed ?? 0));
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'bleed', card: clone(x.card) });
                    return `${x.card.name} is BLEEDING: -${n} ATK / DEF after every brawl`;
                }, `${c.name} makes %s bleed`);
                break;
            case 'shock':
                this._fxApply(side, slot, c, e, vs, 'any', 'SHOCK', (x) => {
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'shock', card: clone(x.card) });
                    if (!x.card.downed && n >= toInt(x.card.defense ?? 0) && !this._staysUp(x.side, x.slot, x.card)) {
                        const name = x.card.name;
                        return this._goDown(x.side, x.slot, x.card) === 'ko' ? `${c.name} SHOCKS ${name}: it's BRITTLE, so it's KO'd` : `${c.name} SHOCKS ${name}: it goes Down`;
                    }
                    x.card.mods.push({ atk: 0, def: -n, until_turn: this.turn });
                    this._recalc();
                    return `${c.name} SHOCKS ${x.card.name}: -${n} DEF this turn`;
                }, `${c.name} shocks %s`);
                break;
            case 'force_atk':
                // Pulled out of cover: a face-up character in DEF switches to ATK
                this._fxApply(side, slot, c, e, vs, 'defenders', 'force into ATK', (x) => {
                    x.card.position = 'atk';
                    x.card.position_turn = this.turn;
                    this._emit('position', { side: x.side, slot: x.slot, card: clone(x.card) });
                    return `${c.name} forces ${x.card.name} into ATK`;
                }, `${c.name} forces %s into ATK`);
                break;
            case 'suppress':
                // SUPPRESS X (Militia): pinned down through its owner's next turn: -X ATK and it can't attack
                this._fxApply(side, slot, c, e, vs, 'any', 'SUPPRESS', (x) => {
                    const untilTurn = this._ownerNextTurn(x.side);
                    x.card.suppress_until = untilTurn;
                    x.card.mods.push({ atk: -n, def: 0, until_turn: untilTurn });
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'suppress', card: clone(x.card) });
                    this._recalc();
                    return `${x.card.name} is SUPPRESSED: -${n} ATK and it can't attack through its owner's next turn`;
                }, `${c.name} suppresses %s`);
                break;
            case 'freeze':
                this._fxApply(side, slot, c, e, vs, 'any', 'FREEZE', (x) => {
                    x.card.freeze_until = this._ownerNextTurn(x.side);
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'freeze', card: clone(x.card) });
                    if (x.card.position !== 'def') {
                        x.card.position = 'def';
                        x.card.position_turn = this.turn;
                        this._emit('position', { side: x.side, slot: x.slot, card: clone(x.card) });
                    }
                    return `${x.card.name} is FROZEN in DEF through its owner's next turn`;
                }, `${c.name} freezes %s`);
                break;
            case 'stasis':
                this._fxApply(side, slot, c, e, vs, 'any', 'STASIS', (x) => {
                    x.card.stasis_until = this._ownerNextTurn(x.side);
                    this._emit('status', { side: x.side, slot: x.slot, kind: 'stasis', card: clone(x.card) });
                    return `${x.card.name} is in STASIS until its owner's next turn ends`;
                }, `${c.name} puts %s in STASIS`);
                break;
        }
    }

    // The last turn a change lasts: this turn, through the next one, or (forever) while the card stays on the field
    _until(e) {
        const u = String(e.until ?? 'turn');
        return u === 'next_turn' ? this.turn + this._roundSpan() : u === 'forever' ? FOREVER : this.turn;
    }

    /** The turn on which side's next turn ends (two players: the active one's is 2 away, the other's 1). */
    _ownerNextTurn(side) {
        if (side === this.active) return this.turn + Math.max(2, this._alive().length);
        let d = 1;
        for (let s = this._nextSeat(this.active); s !== side && d < this.seats.length; s = this._nextSeat(s)) d += 1;
        return this.turn + d;
    }

    _clearStatus(c) { for (const k of STATUS_KEYS) delete c[k]; delete c.undead_given; delete c.unshrouded; delete c.brace_turn; }

    /** Cards out of a side's Gutter and out of the game (Card Forge: exile_gutter). */
    _exileGutter(side, cards) {
        if (!cards.length) return;
        const s = this.sides[side];
        for (const g of cards) {
            const i = s.gutter.indexOf(g);
            if (i >= 0) s.gutter.splice(i, 1);
            delete g.rise_turn;   // (an UNDEAD card exiled doesn't rise)
        }
        this._emit('gutter_exile', { side, cards: cards.map(g => clone(g)) });
    }

    _statusTicks(side) {
        for (const e of this.characters(side)) {
            const c = e.card;
            for (const kind of ['poison', 'burn', 'corrode']) {
                if (this.winner !== '' || c[kind] === undefined) continue;
                const st = c[kind];
                const amt = toInt(st.amt);
                st.left = toInt(st.left) - 1;
                if (toInt(st.left) <= 0) delete c[kind];
                this._emit('status_tick', { side, slot: e.slot, kind, amount: amt, card: clone(c) });
                if (kind === 'poison') c.mods.push({ atk: -amt, def: 0, until_turn: FOREVER, wound: true });
                else if (kind === 'corrode') c.mods.push({ atk: 0, def: -amt, until_turn: FOREVER, wound: true });
                else {
                    const before = this.sides[side].morale;
                    this._damage(side, amt);
                    // "When your opponent takes BURN damage" (total: once that much has been taken)
                    const took = before - this.sides[side].morale;
                    if (took <= 0) continue;
                    for (const foe of this.foesOf(side)) {
                        for (const x of this.characters(foe)) {
                            if (this.cardAt(foe, x.slot) === x.card) this._runFx(foe, x.slot, x.card, 'foe_burned', null, { amount: took });
                        }
                        this._runLasting(foe, 'foe_burned', null, { amount: took });
                    }
                }
            }
        }
    }

    _fxApply(side, slot, c, e, vs, poolKind, what, fn, allText) {
        if (vs && typeof vs === 'object') {   // (the character it hits: an "If you do" COLLATERAL after it hits the ones next to it)
            const apply = fn;
            fn = (x) => { vs.hit = { side: x.side, slot: x.slot }; return apply(x); };
        }
        const target = String(e.target ?? 'self');
        const entries = this._fxTargets(side, slot, c, e, vs, poolKind);
        if ((target === 'ally' || target === 'enemy') && this._equippedEntry(c)) {   // an Equip: its own character, no choice
            for (const x of entries) this._effect(side, c, fn(x), slot);
        } else if (target === 'ally' || target === 'enemy') {
            // ("when your opponent deploys": the character just deployed comes first, except for a SILENCE,
            // which goes where it switches the most off)
            const first = vs.deployed != null && String(e.do ?? '') !== 'silence' ? vs.deployed : null;
            entries.sort((a, b) => {
                const da = first != null && a.card === first ? 1 : 0, db = first != null && b.card === first ? 1 : 0;
                if (da !== db) return db - da;
                const va = this._targetValue(side, e, a), vb = this._targetValue(side, e, b);
                return va !== vb ? vb - va : (this.seats.indexOf(a.side) - this.seats.indexOf(b.side)) || a.slot - b.slot;
            });
            const on = target === 'ally' ? side : (this.foesOf(side)[0] ?? side);
            const many = Math.max(1, toInt(e.count ?? 1));
            if (many > 1) this._fxPick(side, slot, c, target, what, fn, entries, on, many, []);
            else this._askTarget(side, 'fx', `${c.name}: choose ${target === 'ally' ? 'an ally' : 'an enemy'} (${what})`, c,
                entries, on, (x) => this._effect(side, c, fn(x), slot), true);
        } else if (target === 'allies' || target === 'enemies' || target === 'all') {
            let count = 0;
            for (const x of entries) {   // (one a chained trigger already removed is skipped)
                if (this.winner !== '' || this.cardAt(x.side, x.slot) !== x.card) continue;
                fn(x);
                count += 1;
            }
            if (count > 0) {
                const who = target === 'allies' ? `${count} of your characters`
                    : target === 'all' ? `${count} character${count === 1 ? '' : 's'}` : `${count} enem${count === 1 ? 'y' : 'ies'}`;
                this._effect(side, c, allText.replace('%s', who), slot);
            }
        } else {
            for (const x of entries) this._effect(side, c, fn(x), slot);
        }
    }

    /** break_ambush / shatter / wreck: destroys k of foe's back-row cards that hit() picks. All of them when
     *  there are no more than k; else the player chooses, one at a time (face-up ones listed first, the CPU's
     *  pick; a face-down one shows nothing of itself). Same as _wreck_pick in duel_state.gd. */
    _wreckPick(side, slot, c, foe, hit, k) {
        if (k <= 0 || this.winner !== '') return;
        const f = this.sides[foe];
        const rest = BACK.filter(b => hit(f.field[b]));
        if (!rest.length) return;
        const destroy = (b) => {
            const a = f.field[b];
            f.field[b] = null;
            f.gutter.push(a);
            const up = !a.face_down;
            if (up) delete a.equipped_to;
            this._emit('ko', { side: foe, slot: b, card: clone(a) });
            this._effect(side, c, up ? `${c.name}: destroys ${a.name}` : `${c.name}: destroys a face-down card`, slot);
        };
        if (rest.length <= k) {
            for (const b of rest) destroy(b);
            this._recalc();   // (what a face-up one gave is gone)
            return;
        }
        rest.sort((a, b) => Number(!!f.field[a].face_down) - Number(!!f.field[b].face_down) || a - b);
        const cards = new Map(rest.map(b => [b, f.field[b]]));
        const options = rest.map(b => ({ id: String(b), label: f.field[b].face_down ? 'A FACE-DOWN CARD' : String(f.field[b].name).toUpperCase(), side: foe, slot: b }));
        const ask = this._ask(side, 'wreck', `${c.name}: choose a card to destroy${k > 1 ? ` (${k} to go)` : ''}`, c, options, (choice) => {
            const b = toInt(choice);
            if (!cards.has(b) || f.field[b] !== cards.get(b)) return;
            destroy(b);
            this._recalc();
            this._wreckPick(side, slot, c, foe, hit, k - 1);
        });
        // Shown later (after other prompts)? Only the cards still there are offered then
        if (ask) ask.refresh = () => options.filter(o => f.field[toInt(o.id)] === cards.get(toInt(o.id)));
    }

    /** "Choose N" (count): up to N different ones, one at a time; each happens before the next is
     *  asked, and SKIP stops (same as _fx_pick in duel_state.gd). */
    _fxPick(side, slot, c, target, what, fn, entries, on, many, done) {
        const rest = entries.filter(x => !done.includes(x.card) && this.cardAt(x.side, x.slot) === x.card);
        if (!rest.length || done.length >= many || this.winner !== '') return;
        this._askTarget(side, 'fx', `${c.name}: choose ${target === 'ally' ? 'an ally' : 'an enemy'} ${done.length + 1} of ${many} (${what})`, c,
            rest, on, (x) => {
                this._effect(side, c, fn(x), slot);
                this._fxPick(side, slot, c, target, what, fn, entries, on, many, [...done, x.card]);
            }, true);
    }

    // The characters effect e of card c would affect, before choosing one (same as _fx_targets)
    /** An effect's "only ones ..." limit: statused, def, atk, downed, standing */
    _onlyFits(c, only) {
        switch (only) {
            case 'statused': return this._afflicted(c);
            case 'def': return c.position === 'def' && !c.downed;
            case 'atk': return c.position === 'atk' && !c.downed;
            case 'downed': return !!c.downed;
            case 'standing': return !c.downed;
            case 'burning': return c.burn !== undefined;
            default: if (only.startsWith('st_')) return this.statuses(c).includes(only.slice(3));   // ("st_poison": POISONED ones)
        }
        return true;
    }

    /** The character an Equip is on, as {side, slot, card}; null for anything else. */
    _equippedEntry(c) {
        if (!c || String(c.subtype ?? '') !== 'equip' || c.equipped_to == null) return null;
        for (const s of Object.keys(this.sides)) for (const x of this.characters(s)) {
            if (toInt(x.card.uid) === toInt(c.equipped_to)) return { side: s, slot: x.slot, card: x.card };
        }
        return null;
    }

    _fxTargets(side, slot, c, e, vs, poolKind) {
        const target = String(e.target ?? 'self');
        const only = String(e.only ?? '');
        const pick = (x) => {
            // "only ones with a status / in DEF position / ...": the card's own limit, on top of the action's
            if (only !== '' && !this._onlyFits(x.card, only)) return false;
            switch (poolKind) {
                case 'standing': return !x.card.downed;
                case 'downed': return !!x.card.downed;
                case 'attackers': return x.card.position === 'atk' && !x.card.downed;
                case 'defenders': return x.card.position === 'def' && !x.card.downed && !x.card.face_down && !this.frozen(x.card);
                case 'spent':   // (it has really attacked: not one that's only sitting this turn out, just Awakened, just promoted or "can't attack this turn")
                    return !!x.card.has_attacked && toInt(x.card.rest_turn ?? -1) !== this.turn && !x.card.downed && (x.card.again_turn ?? 0) !== this.turn;
                case 'statused': return this._afflicted(x.card);
                case 'promotable': return x.card.subtype === 'striver' && this._nextInHideout(x.side, x.card) && !this.sides[x.side].promoted[x.slot]
                    && !x.card.downed && !x.card.charmed;
                case 'charmable': return x.card.cardType !== 'leader' && !x.card.charmed;
                case 'absorbable': return x.card.cardType !== 'leader' && x.card !== c;
                case 'unrisen': return !x.card.token && !x.card.risen && !this._undeadNow(x.side, x.slot, x.card);
                case 'unshielded': return !x.card.shield;
                case 'changed': {   // REWIND helps: an enemy's net gains, your character's net losses
                    const net = (x.card.mods || []).reduce((t, m) => t + toInt(m.atk) + toInt(m.def), 0);
                    return x.side === side ? net < 0 : net > 0;
                }
            }
            return true;
        };
        let entries = [];
        const worn = ['self', 'ally', 'enemy'].includes(target) ? this._equippedEntry(c) : null;
        if (worn) entries = [worn];   // an Equip's "this card" / "one ally" / "one enemy" is the character it's on
        else switch (target) {
            case 'self':
                if (this.cardAt(side, slot) === c) entries = [{ side, slot, card: c }];
                break;
            case 'attacker':
                if (vs && vs.card && this.cardAt(vs.side, vs.slot) === vs.card) entries = [{ side: vs.side, slot: vs.slot, card: vs.card }];
                break;
            case 'attacked': {   // the character being attacked (Ambushes, "when another of your characters is attacked")
                const a = vs && (vs.attacked || (vs.ctx ? { side: vs.ctx.foe, slot: vs.ctx.target, card: this.cardAt(vs.ctx.foe, vs.ctx.target) } : null));
                if (a && a.card && this.cardAt(a.side, a.slot) === a.card) entries = [{ side: a.side, slot: a.slot, card: a.card }];
                break;
            }
            case 'rescued': {   // "that character": the one just RESCUED
                const r = vs && vs.rescued;
                if (r && this.cardAt(r.side, r.slot) === r.card) entries = [{ side: r.side, slot: r.slot, card: r.card }];
                break;
            }
            case 'fallen': {   // "that character": the one of yours that just went Down
                const f = vs && vs.fallen, at = f ? FRONT.find(l => this.sides[f.side].field[l] === f.card) : null;
                if (at != null) entries = [{ side: f.side, slot: at, card: f.card }];
                break;
            }
            case 'deployed':   // "that character": the one just deployed (deploy triggers)
                if (vs && vs.deployed) {
                    for (const s2 of Object.keys(this.sides)) {
                        const at = FRONT.find(l => this.sides[s2].field[l] === vs.deployed);
                        if (at != null) entries = [{ side: s2, slot: at, card: vs.deployed }];
                    }
                }
                break;
            case 'ally': case 'allies':
                entries = this._fxPool(side, e, slot).map(x => ({ side, slot: x.slot, card: x.card }));
                break;
            case 'enemy': case 'enemies':
                for (const foe of this.foesOf(side)) entries.push(...this._fxPool(foe, e, -99).map(x => ({ side: foe, slot: x.slot, card: x.card })));
                break;
            case 'neighbors':   // the allies in the lanes next to this card
                if (FRONT.includes(slot) && this.cardAt(side, slot) === c) entries = this._fxPool(side, e, slot).filter(x => Math.abs(x.slot - slot) === 1).map(x => ({ side, slot: x.slot, card: x.card }));
                break;
            case 'opposite':   // the enemy across the table from it (your lane 1 faces their lane 5)
                if (FRONT.includes(slot) && this.cardAt(side, slot) === c) {
                    for (const foe of this.foesOf(side)) {
                        const t = this.cardAt(foe, 4 - slot);
                        if (t != null && this._fxPool(foe, e, -99).some(x => x.card === t)) entries.push({ side: foe, slot: 4 - slot, card: t });
                    }
                }
                break;
            case 'opposite_wide':   // the enemies in the lane across the table from it and the lanes either side of that one
                if (FRONT.includes(slot) && this.cardAt(side, slot) === c) {
                    for (const foe of this.foesOf(side)) {
                        entries.push(...this._fxPool(foe, e, -99).filter(x => Math.abs(x.slot - (4 - slot)) <= 1).map(x => ({ side: foe, slot: x.slot, card: x.card })));
                    }
                }
                break;
            case 'collateral':   // COLLATERAL: the characters in the lanes either side of the one it just KO'd or Downed (or, after "If you do", the one the effect above hit)
                if (vs && vs.victim && FRONT.includes(vs.victim.slot) && vs.victim.side !== side) {
                    const v = vs.victim;
                    entries = this._fxPool(v.side, e, -99).filter(x => Math.abs(x.slot - v.slot) === 1).map(x => ({ side: v.side, slot: x.slot, card: x.card }));
                }
                break;
            case 'all':   // every character: yours (not this card) and every opponent's
                entries = this._fxPool(side, e, slot).map(x => ({ side, slot: x.slot, card: x.card }));
                for (const foe of this.foesOf(side)) entries.push(...this._fxPool(foe, e, -99).map(x => ({ side: foe, slot: x.slot, card: x.card })));
                break;
        }
        const what_ = String(e.do ?? '');
        // (a leader on the field can be affected like any character, but has no hand to go back to)
        // (STASIS can't be targeted, except to be cleansed of it)
        entries = entries.filter(x => pick(x) && !(x.card.cardType === 'leader' && ['bounce', 'topdeck', 'exile'].includes(what_))
            && (what_ === 'cleanse' || !this.inStasis(x.card)));
        // immune: to the statuses it lists (none listed: all of them)
        const status = what_ === 'stoke' ? 'burn' : what_;   // (STOKE is BURN: immunity to BURN covers it)
        const covers = (im) => !Array.isArray(im.statuses) || !im.statuses.length || im.statuses.includes(status);
        if (IMMUNE_TO.includes(status)) entries = entries.filter(x => !this._passive(x.side, x.slot, x.card, 'immune', covers));
        if (what_ === 'stoke') entries = entries.filter(x => x.card.burn !== undefined);   // (STOKE only fans a fire already burning)
        if (what_ === 'down') entries = entries.filter(x => !this._staysUp(x.side, x.slot, x.card));
        if (target === 'attacker' || target === 'deployed') entries = entries.filter(x => x.side === side || !this._noTarget(x.side, x.slot, x.card, c, side, slot));
        return entries;
    }

    // Same as _target_value in duel_state.gd
    _targetValue(side, e, x) {
        const c = x.card;
        const value = attackValue(c);
        const standingAtk = !c.downed && c.position === 'atk';
        switch (String(e.do ?? '')) {
            case 'shock':
                if (!c.downed && Math.max(1, toInt(e.amount ?? 1)) >= toInt(c.defense ?? 0)) return 100000 + value;
                break;
            case 'ko':
                if (x.side === side) return (c.token ? 50000 : 0) - value;   // (one of its own: what it misses least)
                break;
            case 'stasis':
                if (x.side === side) return (c.downed ? 100000 : 0) + value;
                return (standingAtk ? 100000 : 0) + value;
            case 'poison': case 'bleed': case 'corrode':
                if (c[e.do] !== undefined) return value - 50000;
                if (c.downed) return value - 20000;
                break;
            case 'burn':
                if (c.burn !== undefined) return toInt(c.defense ?? 0) - 50000;
                return (c.downed ? 0 : 10000) + toInt(c.defense ?? 0);
            case 'stoke':   // the hottest fire first: it builds on what's there
                if (c.burn !== undefined) return 100000 + toInt(c.burn.amt ?? 0) + toInt(c.defense ?? 0);
                return (c.downed ? 0 : 10000) + toInt(c.defense ?? 0);
            case 'freeze': case 'stun': case 'blind': case 'confuse': {
                const key = `${e.do}_until`;
                if (toInt(c[key] ?? 0) >= this.turn) return value - 50000;
                if (standingAtk) return 100000 + value;
                break;
            }
            case 'shield':
                if (c.shield) return value - 50000;
                break;
            case 'silence': {
                if (toInt(c.silence_until ?? 0) >= this.turn) return value - 50000;
                // What it switches off: effects still to come (a "when deployed" one is done; PROMOTE still works)
                let worth = 0;
                for (const f of c.effects || []) {
                    const when = String(f?.when ?? '');
                    if (when === 'deploy' || String(f?.do ?? '') === 'promote') continue;
                    worth += when === 'passive' || when === 'activate' ? 3 : 2;
                }
                return worth > 0 ? 100000 + worth * 10000 + value : value - 50000;
            }
        }
        return value;
    }

    _fxKindOk(card, e) {
        const kind = ['revive', 'call'].includes(String(e.do ?? '')) ? 'gang_member' : String(e.kind ?? '');
        const clan = String(e.clan ?? '');
        if (!((kind === '' || card.cardType === kind) && (clan === '' || card.clanTag === clan) && card.cardType !== 'leader')) return false;
        // search / recover / revive filters: Authority N or less, role, level, name
        if (e.max_auth != null && toInt(card.authority) > toInt(e.max_auth)) return false;
        if (String(e.role ?? '') !== '' && (card.cardType !== 'gang_member' || String(card.subtype ?? 'brawler') !== String(e.role))) return false;
        if (e.level != null && (card.cardType !== 'gang_member' || Math.max(1, toInt(card.level)) !== toInt(e.level))) return false;
        if (String(e.name ?? '') !== '' && !String(card.name ?? '').toLowerCase().includes(String(e.name).toLowerCase())) return false;
        return true;
    }

    /** search / recover / revive: take matching cards from a pile (top first), `amount` times;
     *  with `choose` the player picks each one (options best first, so the CPU takes the best).
     *  Same as _fx_take in duel_state.gd. */
    // after: once it's done (every card taken, or skipped), when it looked through the pile (a deck is
    // shuffled then)
    _fxTake(side, c, e, pile, prompt, take, after = null, left = Math.max(1, toInt(e.amount ?? 1))) {
        const matches = [];
        for (let i = pile.length - 1; i >= 0; i--) {
            if ((pile[i] !== c || this._takeSelf) && this._fxKindOk(pile[i], e) && !(pile[i].token && ['recover', 'plunder', 'reshuffle'].includes(String(e.do ?? '')))) matches.push(pile[i]);
        }
        if (!matches.length) {
            if (after && left < Math.max(1, toInt(e.amount ?? 1))) after();   // (found some before)
            return false;
        }
        const done = () => { if (after) after(); };
        // take(card, cont): true taken, false not (the rest stop); 'wait': it asks first, then cont(taken)
        const go = (taken) => {
            if (!taken) return done();
            if (left > 1) this._fxTake(side, c, e, pile, prompt, take, after, left - 1);
            else done();
        };
        const next = (card) => {
            const i = pile.findIndex(x => x.uid === card.uid);
            if (i < 0) return done();
            const r = take(pile.splice(i, 1)[0], go);
            if (r !== 'wait') go(r);
        };
        if (!e.choose) {
            next(matches[0]);
            return true;
        }
        const seen = new Set(), opts = [];
        matches.forEach((m, k) => { const key = `${m.id}|${m.name}`; if (!seen.has(key)) { seen.add(key); opts.push({ m, k }); } });
        opts.sort((a, b) => (toInt(b.m.authority) - toInt(a.m.authority)) || (toInt(b.m.base_attack) - toInt(a.m.base_attack)) || (a.k - b.k));
        const shown = opts.slice(0, 8);
        // (each option carries its card: the player sees the cards to choose from)
        this._ask(side, 'fx_pick', prompt, c, [...shown.map((o, k) => ({ id: String(k), label: `${String(o.m.name).toUpperCase()}  (${toInt(o.m.authority)})`, card: clone(o.m) })),
            { id: 'skip', label: 'SKIP' }],
            (choice) => { const o = choice === 'skip' ? null : shown[toInt(choice)]; if (o) next(o.m); else done(); });
        return true;
    }

    /** PLUNDER from an opponent's hand, left cards: a random one each (the luck generator), or with
     *  choose, the plunderer looks at their hand and picks. Same as _plunder_hand in duel_state.gd. */
    _plunderHand(side, c, e, foe, left, take) {
        const hand = this.sides[foe].hand;
        const pool = hand.filter(x => this._fxKindOk(x, e));
        if (left <= 0 || !pool.length || this.winner !== '') return;
        const next = (card) => {
            const i = hand.indexOf(card);
            if (i >= 0) take(foe, hand.splice(i, 1)[0], 'hand');
            this._plunderHand(side, c, e, foe, left - 1, take);
        };
        if (!e.choose) {
            next(pool[Math.min(pool.length - 1, Math.floor(this._luck() * pool.length))]);
            return;
        }
        const opts = pool.map((m, k) => ({ m, k }));
        opts.sort((a, b) => (toInt(b.m.authority) - toInt(a.m.authority)) || (toInt(b.m.base_attack) - toInt(a.m.base_attack)) || (a.k - b.k));
        const shown = opts.slice(0, 8);
        this._ask(side, 'fx_pick', `${c.name}: choose a card to PLUNDER from their hand`, c, [...shown.map((o, k) => ({ id: String(k),
            label: `${String(o.m.name).toUpperCase()}  (${toInt(o.m.authority)})`, card: clone(o.m) })), { id: 'skip', label: 'SKIP' }],
            (choice) => { const o = choice === 'skip' ? null : shown[toInt(choice)]; if (o) next(o.m); });
    }

    /** A deck that was searched is shuffled (not in the engines' comparison games, which keep a fixed order). */
    _shuffleDeck(side) {
        if (!this._fixedOrder) shuffle(this.sides[side].deck, this._rand);
        this._emit('shuffle', { side });
    }

    /** (why: no card, e.g. the arena's: a notice instead of a card's effect) */
    _heal(side, c, n, slot, why = '') {
        const s = this.sides[side];
        const gain = Math.min(n, toInt(s.max_morale ?? START_MORALE) - s.morale);
        if (gain > 0) {
            s.morale += gain;
            if (why !== '') this._emit('notice', { side, text: `${why}: +${gain} MORALE` });
            else this._effect(side, c, `${c.name}: +${gain} Morale`, slot);
            this._emit('heal', { side, amount: gain, morale: s.morale });
            if (!this._healing) {   // ("when you gain Morale" can't set itself off again)
                this._healing = true;
                for (const x of this.characters(side)) if (this.winner === '') this._runFx(side, x.slot, x.card, 'heal_gained');
                this._runLasting(side, 'heal_gained');
                this._healing = false;
            }
        }
    }

    _bounce(side, slot) {
        const c = this.cardAt(side, slot);
        this.sides[side].field[slot] = null;
        const own = this._ownerOf(side, c);
        delete c.charmed;
        if (c.token) {   // a token has no hand to go back to: it vanishes
            this._emit('ko', { side, slot, card: clone(c) });
            return;
        }
        c.downed = false;
        c.mods = [];
        c.position = 'atk';
        c.face_down = false;
        c.has_attacked = false;
        for (const k of ['shield', 'stun_until', 'down_turns', 'kings_test', 'fx_used', 'fx_count']) delete c[k];
        this._clearStatus(c);
        this.sides[own].hand.push(c);
        this._emit('bounce', own === side ? { side, slot, card: clone(c) } : { side, slot, card: clone(c), to: own });
    }

    _auras(side) {
        const s = this.sides[side];
        const out = [];
        for (const x of this.characters(side)) {
            if (x.card.face_down) continue;
            for (const e of this._fx(x.card, 'passive')) {
                if (String(e.do ?? '') === 'buff' && this._fxCond(side, x.slot, e, null)) out.push([x.slot, this._scaled(side, x.slot, e)]);
            }
        }
        if (s.leader_state === 'dormant' && s.leader != null) {
            for (const e of this._fx(s.leader, 'dormant')) {   // (its "passive" effects work once it's on the field)
                if (String(e.do ?? '') === 'buff' && this._fxCond(side, -1, e, null)) out.push([-1, this._scaled(side, -1, e)]);
            }
        }
        for (const x of this._lasting(side, 'continuous')) {   // (from the back row: they reach every character)
            for (const e of this._fx(x.card, 'passive')) {
                if (String(e.do ?? '') === 'buff' && this._fxCond(side, x.slot, e, null)) out.push([x.slot, this._scaled(side, x.slot, e)]);
            }
        }
        return out;
    }

    _auraHits(a, slot, c) {
        const e = a[1];
        const clan = String(e.clan ?? '');
        if (clan !== '' && c.clanTag !== clan) return false;
        switch (String(e.target ?? 'self')) {
            case 'self': return a[0] === slot;
            case 'allies': return a[0] !== slot;
        }
        return false;
    }

    _slotOf(side, c, fallback) {
        for (const slot of FRONT) if (this.sides[side].field[slot] === c) return slot;
        return fallback;
    }

    // ── Turn flow ──────────────────────────────────────────────────────────

    _beginTurn() {
        const s = this.sides[this.active];
        for (const k of Object.keys(this.sides)) this.sides[k].promoted = {};   // (once per turn: any turn, e.g. a Striver promoting on the opponent's)
        s.mentor_used = false;
        s.turns = toInt(s.turns) + 1;
        // Every character of yours is ready to attack on your turn, including one that arrived on the
        // opponent's (promoted, revived or Awakened then: it was marked as having attacked)
        for (const c of s.field) if (c != null) c.has_attacked = false;
        if (toInt(s.barricade ?? 0) > 0) {   // (it lasts until your next turn)
            s.barricade = 0;
            this._emit('barricade', { side: this.active, amount: 0 });
        }
        this._setPhase('upkeep');
        this._emit('turn', { side: this.active, turn: this.turn });
        s.hidden_spend = 0;   // (its Authority refills: nothing set face-down is still to hide)
        if (s.turns > 1) {   // (every turn but your first)
            s.authority_max = Math.min(MAX_AUTHORITY, s.authority_max + 1);
            s.authority = s.authority_max;
            this._authEv(this.active, 1);
        }
        // Going second is a disadvantage in a duel: one extra Authority on that player's first turn. Not in a
        // free-for-all (or Turf Defense): nobody attacks in the first round, so going later is no handicap
        if (s.turns === 1 && this.active !== this.first && SECOND_PLAYER_AUTHORITY > 0 && !this.ffa) {
            s.authority = s.authority_max + SECOND_PLAYER_AUTHORITY;
            this._authEv(this.active, SECOND_PLAYER_AUTHORITY);
        }
        const arena = this.rules.arena_bonus || {};   // (the arena's: a card and Authority extra each turn)
        if (this.turn > 1) {
            this._draw(this.active);
            for (let i = 0; i < toInt(arena.draw) && this.winner === ''; i++) this._draw(this.active);
        }
        const boss = this.rules.boss;   // (Turf Defense: the boss draws and gets Authority extra)
        if (boss && boss.seat === this.active && this.winner === '') {
            for (let i = 0; i < toInt(boss.draw) && this.winner === ''; i++) this._draw(this.active);
            if (toInt(boss.authority) > 0) {
                s.authority += toInt(boss.authority);
                this._authEv(this.active, toInt(boss.authority));
            }
        }
        const edge = toInt((this.rules.edge || {})[this.active]);   // (a turf map gang of 4 or 5 stars: Authority extra each turn)
        if (edge > 0 && this.winner === '') {
            s.authority += edge;
            this._authEv(this.active, edge);
        }
        if (toInt(arena.authority) > 0 && this.winner === '') {
            s.authority += toInt(arena.authority);
            this._authEv(this.active, toInt(arena.authority));
        }
        if (toInt(s.tax ?? 0) > 0) {   // TAX: this turn's Authority, less what an opponent's card took
            const t = Math.min(toInt(s.tax), s.authority);
            s.tax = 0;
            if (t > 0) {
                s.authority -= t;
                this._authEv(this.active, -t);
                this._emit('notice', { side: this.active, text: `TAX: -${t} AUTHORITY THIS TURN` });
            }
        }
        // A Downed character stays down for a full round, then gets back up in DEF position
        // at the start of its owner's turn (its owner may switch it to ATK straight away)
        for (const e of this.characters(this.active)) {
            if (!e.card.downed) {
                delete e.card.down_turns;
            } else if (toInt(e.card.down_turns) >= 1) {
                e.card.downed = false;
                delete e.card.down_turns;
                e.card.position = 'def';
                this._emit('stand', { side: this.active, slot: e.slot, card: clone(e.card) });
            } else {
                e.card.down_turns = 1;
            }
        }
        this._statusTicks(this.active);
        if (this.winner !== '') return;
        this._arenaMorale(this.active);
        if (this.winner !== '') return;
        this._twist();
        if (this.winner !== '') return;
        for (const e of this.characters(this.active)) this._runFx(this.active, e.slot, e.card, 'turn_start');
        this._runLasting(this.active, 'turn_start');
        this._leaderFx(this.active, 'dormant_turn_start');
        this._runEchoes(this.active);
        for (const e of this.characters(this.active)) {
            if (e.card.kings_test) {
                delete e.card.kings_test;
                const side = this.active;
                const slot = e.slot;
                this._ask(side, 'kings_test', `King's Test: promote ${e.card.name} now?`, e.card, [
                    { id: 'yes', label: 'PROMOTE', side, slot }, { id: 'no', label: 'NOT NOW' },
                ], (choice) => {
                    if (choice === 'yes') this._promote(side, slot, "King's Test");
                });
            }
        }
        this._checkAwaken(this.active);
        this._recalc();
        this._setPhase('deployment');
        if (this.winner === '') this._offerFlips();
    }

    /** The end of a turn: CHARMED characters go back to their owners (to their own lane, else the first
     *  empty one, else their Gutter), and UNDEAD characters KO'd this turn rise (once), in DEF with half
     *  their ATK and DEF. Same as _turn_over in duel_state.gd. */
    _turnOver() {
        for (const side of Object.keys(this.sides)) {
            for (const slot of FRONT) {
                const c = this.sides[side].field[slot];
                if (c == null || !c.charmed || toInt(c.charmed.until) > this.turn) continue;
                const own = String(c.charmed.owner), back = toInt(c.charmed.slot);
                delete c.charmed;
                this.sides[side].field[slot] = null;
                const to = this.sides[own].field[back] == null ? back : this._emptyLane(own);
                if (to < 0) {   // no room back home: to its owner's Gutter
                    c.mods = [];
                    this._clearStatus(c);
                    this.sides[own].gutter.push(c);
                    this._emit('ko', { side, slot, card: clone(c) });
                    continue;
                }
                this.sides[own].field[to] = c;
                this._emit('charm', { side, slot, to_side: own, to_slot: to, card: clone(c), back: true });
            }
        }
        for (const side of Object.keys(this.sides)) {
            const s = this.sides[side];
            for (const c of s.gutter.filter(g => g.rise_turn != null && toInt(g.rise_turn) <= this.turn)) {
                delete c.rise_turn;
                const lane = this._emptyLane(side);
                if (lane < 0 || s.out) continue;   // no room: it stays in the Gutter
                s.gutter.splice(s.gutter.indexOf(c), 1);
                c.risen = true;
                c.downed = false;
                c.position = 'def';
                c.face_down = false;
                c.has_attacked = false;
                delete c.fx_count;
                c.mods = [{ atk: -Math.floor(toInt(c.base_attack) / 2), def: -Math.floor(toInt(c.base_defense) / 2), until_turn: FOREVER }];
                c.deployed_turn = this.turn;
                s.field[lane] = c;
                this._emit('summon', { side, slot: lane, card: clone(c), from: 'undead' });
                this._effect(side, c, `${c.name} rises from the Gutter (UNDEAD)`, lane);
            }
        }
        this._recalc();
    }

    _endTurn() {
        for (const e of this.characters(this.active)) this._runFx(this.active, e.slot, e.card, 'turn_end');
        this._runLasting(this.active, 'turn_end');
        // (FFA: once a round, for the player whose turn is next, not for every opponent after every turn)
        for (const foe of this.ffa ? [this._nextSeat(this.active)] : this.foesOf(this.active)) {
            if (foe === this.active) continue;
            for (const e of this.characters(foe)) this._runFx(foe, e.slot, e.card, 'foe_turn_end');
            this._runLasting(foe, 'foe_turn_end');
        }
        this._leaderFx(this.active, 'dormant_turn_end');
        if (this.winner !== '') return;
        this._turnOver();
        const s = this.sides[this.active];
        for (const c of s.field) if (c != null) c.has_attacked = false;
        s.brutus_bonus = 0;
        for (const side of Object.keys(this.sides)) {
            for (const c of this.sides[side].field) {
                if (c != null) c.mods = c.mods.filter(m => m.until_turn > this.turn);
            }
        }
        this.active = this._nextSeat(this.active);
        this.turn += 1;
        this._beginTurn();
    }

    _setPhase(p) {
        this.phase = p;
        this._emit('phase', { phase: p, side: this.active });
    }

    // ── Prompts ────────────────────────────────────────────────────────────

    _ask(side, key, prompt, card, options, cb) {
        const ask = { kind: 'choose', side, key, prompt, options, card: clone(card), cb };
        if (this._inAnswer) this._newAsks.push(ask);
        else this._asks.push(ask);
        return ask;
    }

    /** optional: the player always chooses (even from one) and may skip it (a card effect's target). */
    /** Entries may carry their own side (FFA: cards on several opponents' boards; their option ids
     *  are then "side:slot"); otherwise they're on targetSide. */
    _askTarget(side, key, prompt, source, entries, targetSide, cb, optional = false) {
        const sideOf = (e) => e.side ?? targetSide;
        // Your opponent's effects can't choose a card that can't be targeted
        const at = source && source.uid != null ? this._slotOf(side, source, NO_SLOT) : NO_SLOT;
        entries = entries.filter(e => sideOf(e) === side || !this._noTarget(sideOf(e), e.slot, e.card, source, side, at));
        if (!entries.length) return;
        if (entries.length === 1 && !optional) {
            cb(entries[0]);
            return;
        }
        const multi = new Set(entries.map(sideOf)).size > 1;
        const idOf = (e) => (multi ? `${sideOf(e)}:${e.slot}` : String(e.slot));
        const options = entries.map(e => ({
            id: idOf(e), label: `${String(e.card.name).toUpperCase()}  (${e.card.attack} / ${e.card.defense})`,
            side: sideOf(e), slot: e.slot,
        }));
        if (optional) options.push({ id: 'skip', label: 'SKIP' });
        const ask = this._ask(side, key, prompt, source, options, (choice) => {
            for (const e of entries) {
                if (idOf(e) === choice && this.cardAt(sideOf(e), e.slot) === e.card) cb(e);
            }
        });
        // Shown later (after other prompts or a brawl)? Only the cards still there are offered then
        if (ask) ask.refresh = () => options.filter(o => o.id === 'skip'
            || entries.some(e => idOf(e) === o.id && this.cardAt(sideOf(e), e.slot) === e.card));
    }

    // Opening hand: keep it, or shuffle it (or some of it: the answer "redraw:<uid>,<uid>...") back and draw as many again (once).
    // The suggested choice comes first: redraw when nothing in hand is cheap enough to play early.
    _askMulligan(side, then) {
        const keep = { id: 'keep', label: 'KEEP THIS HAND' };
        const redraw = { id: 'redraw', label: `REDRAW: SHUFFLE BACK AND DRAW ${this.sides[side].hand.length}` };
        const cheap = this.sides[side].hand.some(c => c.cardType === 'gang_member' && toInt(c.authority) <= 2);
        this._ask(side, 'mulligan', 'Your opening hand. Keep it, or shuffle it back and draw a new one?', {},
            cheap ? [keep, redraw] : [redraw, keep], (choice) => {
                if (choice !== 'keep') this._mulligan(side, this._redrawUids(side, choice));
                then();
            });
    }

    // The cards a "redraw:<uid>,<uid>..." answer sends back ("redraw" alone: []: all of them); null if it's no such answer.
    _redrawUids(side, option) {
        if (option === 'redraw') return [];
        if (typeof option !== 'string' || !option.startsWith('redraw:')) return null;
        const out = [];
        for (const t of option.slice(7).split(',')) {
            const uid = /^\d+$/.test(t) ? Number(t) : -1;
            if (out.includes(uid) || this._handIndex(side, uid) < 0) return null;
            out.push(uid);
        }
        return out.length === this.sides[side].hand.length ? [] : out;
    }

    _mulligan(side, uids) {
        const s = this.sides[side];
        const back = s.hand.filter(c => !uids.length || uids.includes(c.uid));
        const n = back.length;
        for (const c of back) s.deck.unshift(c); // to the bottom: draws come off the back
        s.hand = s.hand.filter(c => !back.includes(c));
        if (!this._fixedOrder) shuffle(s.deck, this._rand);
        this._emit('mulligan', uids.length ? { side, count: n, uids: [...uids] } : { side, count: n });   // (only its owner is told which)
        for (let i = 0; i < n; i++) this._draw(side, true);
    }

    /** why: what the prompt says first, so the player knows what's making them discard. */
    _askDiscard(side, count, then, why = '') {
        const choose = `Choose ${count} card${count === 1 ? '' : 's'} to discard`;
        const ask = { kind: 'discard', side, count, cb: then, prompt: why ? `${why}. ${choose}` : choose };
        if (this._inAnswer) this._newAsks.push(ask);
        else this._asks.push(ask);
    }

    _answer(side, option) {
        if (this.pending.kind !== 'choose' || this.pending.side !== side) return false;
        if (!this.pending.options.some(o => o.id === option)
            && !(this.pending.key === 'mulligan' && this._redrawUids(side, option))) return false;
        const cb = this.pending.cb;
        this._emit('answered', { side, key: this.pending.key, option });
        this.pending = {};
        this._runAnswer(() => cb(option));
        return true;
    }

    _chooseDiscard(side, uid) {
        if (this.pending.kind !== 'discard' || this.pending.side !== side) return false;
        const i = this._handIndex(side, uid);
        if (i < 0) return false;
        this._discardAt(side, i);
        this.pending.count -= 1;
        if (this.pending.count > 0 && this.sides[side].hand.length) {
            this.pending.prompt = `Choose ${this.pending.count} more card${this.pending.count === 1 ? '' : 's'} to discard`;
            this._emit('prompt', promptEvent(this.pending));
            return true;
        }
        const cb = this.pending.cb;
        this.pending = {};
        if (cb) this._runAnswer(cb);
        return true;
    }

    _runAnswer(cb) {
        this._inAnswer = true;
        this._newAsks = [];
        cb();
        this._inAnswer = false;
        this._asks = [...this._newAsks, ...this._asks];
        this._newAsks = [];
    }

    _flushAsks() {
        while (isEmpty(this.pending) && this._asks.length && this.winner === '') {
            const ask = this._asks.shift();
            if (ask.still && !ask.still()) continue;   // no longer applies (e.g. a promotion whose card went Down)
            if (ask.kind === 'then') {   // (not a prompt: what waits for the prompts before it, e.g. a brawl after an Ambush's choices)
                this._runAnswer(ask.cb);
                continue;
            }
            if (ask.kind === 'discard' && !this.sides[ask.side].hand.length) {
                if (ask.cb) this._runAnswer(ask.cb);
                continue;
            }
            if (ask.refresh) {   // (a target choice: only the cards still on the field; none left, no prompt)
                ask.options = ask.refresh();
                if (!ask.options.some(o => o.id !== 'skip')) continue;
            }
            this.pending = ask;
            this._emit('prompt', promptEvent(ask));
        }
    }

    // ── Helpers ────────────────────────────────────────────────────────────

    _draw(side, opening = false) {
        const s = this.sides[side];
        if (!s.deck.length) {
            // Turf Defense: the boss never decks out: with its 60-card deck spent it just doesn't draw
            // (its Gutter stays its Gutter)
            if (this.rules.boss && this.rules.boss.seat === side) return;
            // Decked out: a player who has to draw from an empty deck loses
            if (this.winner === '') this._lose(side, 'deck_out');
            return;
        }
        const c = s.deck.pop();
        s.hand.push(c);
        this._emit('draw', { side, card: clone(c), opening });
    }

    _discardAt(side, i) {
        const c = this.sides[side].hand.splice(i, 1)[0];
        this.sides[side].gutter.push(c);
        this._emit('discard', { side, card: clone(c) });
        this._toGutterFx(side, c);
    }

    _spend(side, amount, hidden = false) {
        if (amount <= 0) return;
        const s = this.sides[side];
        const paid = Math.min(amount, s.authority);
        s.authority -= paid;
        if (hidden) s.hidden_spend = toInt(s.hidden_spend ?? 0) + paid;
        this._authEv(side, -amount, hidden);
    }

    /** An Authority change's event. What a card set face-down cost stays hidden from opponents until the
     *  side's Authority refills (hidden_spend): they're shown "shown", the Authority without it
     *  (backend/socket/onlineMatch.js; duel.gd). Same as _auth_ev in duel_state.gd. */
    _authEv(side, delta, hidden = false) {
        const s = this.sides[side];
        const ev = { side, value: s.authority, max: s.authority_max, delta };
        if (toInt(s.hidden_spend ?? 0) > 0) ev.shown = s.authority + toInt(s.hidden_spend);
        if (hidden) ev.hidden = true;
        this._emit('authority', ev);
    }

    /**
     * Luck (Card Forge, same as _luck_gate in duel_state.gd): whether an effect happens.
     *   luck: 'coin' (heads: it happens) | 'die' (it happens on luck_on or more, 1-6; 'for each
     *   pip' (per: 'roll') multiplies it by the die) | 'double' (DOUBLE OR NOTHING: a coin; heads, it
     *   happens twice: see _doFx). if_luck: 'won' | 'lost': no roll of its own, it follows the last
     *   flip or roll ("If tails, ..."). Anything else always happens. LOADED DICE (a passive): once per
     *   turn, a side's lost flip or roll may be tried again: its player is asked (a "loaded" prompt), so they
     *   can keep it for a flip that matters more.
     *   then(won): what follows, at once, or once the player has answered. Same as _luck_gate in duel_state.gd.
     */
    _luckGate(side, slot, c, e, then) {
        const follow = String(e.if_luck ?? '');
        if (follow !== '') {
            if (!this._luckLast) { then(false); return; }
            this._roll = this._luckLast.value;
            then(follow === 'lost' ? !this._luckLast.won : this._luckLast.won);
            return;
        }
        const kind = String(e.luck ?? '');
        if (kind !== 'coin' && kind !== 'die' && kind !== 'double' && String(e.per ?? '') !== 'roll') { then(true); return; }
        const coin = kind === 'coin' || kind === 'double';
        const need = coin ? 1 : Math.max(1, Math.min(6, toInt(e.luck_on ?? 1)));
        const toss = (again = false) => {
            const r = this._luck();
            const value = coin ? (r < 0.5 ? 1 : 0) : 1 + Math.floor(r * 6);   // coin: 1 heads, 0 tails
            const won = value >= need;
            if (won && this.sides[side]) this.sides[side].luck_won = toInt(this.sides[side].luck_won ?? 0) + 1;   // (a leader can Awaken on it)
            this._luckLast = { won, value };
            this._roll = value;
            const ev = { side, slot, card: clone(c), kind: coin ? 'coin' : 'die', value, need, won };
            if (kind === 'double') ev.double = true;   // (the game shows the stakes: DOUBLE! or nothing)
            if (again) ev.again = true;                // (a LOADED DICE re-roll)
            this._emit('luck', ev);
            this._effect(side, c, coin ? `${c.name} flips a coin: ${value ? 'HEADS' : 'TAILS'}`
                : `${c.name} rolls a ${value}${need > 1 ? (won ? ` (${need}+ needed)` : ` (needed ${need}+)`) : ''}`, slot);
            return won;
        };
        const won = toss();
        const s = this.sides[side];
        const by = !won && s && toInt(s.loaded_turn ?? -1) !== this.turn && this.winner === ''
            ? this.characters(side).find(x => !isEmpty(this._passive(side, x.slot, x.card, 'loaded'))) : null;
        if (!by) { then(won); return; }
        // LOADED DICE: once a turn, try again; the player says whether this is the flip to use it on
        const w = { uid: c.uid, ask: null };   // ("If tails, ..." after it waits for the answer: _doFx)
        w.ask = this._ask(side, 'loaded', `${c.name}: ${coin ? 'tails' : `a ${this._roll}`}. Use LOADED DICE to ${coin ? 'flip' : 'roll'} again? (once a turn)`, by.card,
            [{ id: 'loaded', label: `LOADED DICE: ${coin ? 'FLIP' : 'ROLL'} AGAIN` }, { id: 'keep', label: 'KEEP IT (SAVE THE DICE)' }], (choice) => {
                if (this._luckWait === w) this._luckWait = null;
                if (this.winner !== '') return;
                if (choice !== 'loaded' || toInt(s.loaded_turn ?? -1) === this.turn) { then(false); return; }
                s.loaded_turn = this.turn;
                this._effect(side, by.card, `${by.card.name}: LOADED DICE, ${coin ? 'flip' : 'roll'} again`, this._slotOf(side, by.card, by.slot));
                then(toss(true));
            });
        this._luckWait = w;
        this._heldAsks = toInt(this._heldAsks ?? 0) + 1;
    }

    /** publicText: what the other players see instead (text names a card they mustn't know). */
    _effect(side, c, text, slot = -1, publicText = '') {
        this._did += 1;   // effects that did something (see then in _doFx)
        if (publicText !== '') this._emit('effect', { side, card: clone(c), text, slot, public_text: publicText });
        else this._emit('effect', { side, card: clone(c), text, slot });
    }

    _handIndex(side, uid) {
        return this.sides[side].hand.findIndex(c => c.uid === uid);
    }

    _hasStriver(side) {
        return this.characters(side).some(e => e.card.subtype === 'striver');
    }

    _downedLions(side) {
        return this.characters(side).filter(e => e.card.downed && isLion(e.card)).sort(strongestFirst);
    }

    /** Whether a Striver's next level waits in the side's Hideout: it can't promote without it. */
    _nextInHideout(side, card) {
        const to = nextForm(card.id);
        return to !== '' && this.sides[side].hideout.some(h => h.id === to);
    }

    _promotableStrivers(side) {
        return this.characters(side).filter(e => isLion(e.card) && e.card.subtype === 'striver'
            && !e.card.downed && !e.card.face_down && !this.sides[side].promoted[e.slot]
            && this._nextInHideout(side, e.card))
            .sort((a, b) => (toInt(b.card.level) - toInt(a.card.level)) || (a.slot - b.slot));
    }

    _readyEnforcer(side, targetSlot) {
        for (const e of this.characters(side)) {
            const c = e.card;
            if (e.slot !== targetSlot && c.effectKey === 'block_enforcer_redirect'
                && !c.downed && !c.face_down && (c.redirect_turn ?? 0) !== this.turn) return e;
        }
        return null;
    }

    _adjacentLion(side, slot) {
        return [slot - 1, slot + 1].some(adj => FRONT.includes(adj) && isLion(this.cardAt(side, adj)));
    }

    _emit(type, data = {}) {
        data.type = type;
        data.counts = this._counts();
        this._events.push(data);
    }

    _counts() {
        const out = {};
        for (const side of Object.keys(this.sides)) {
            const s = this.sides[side];
            out[side] = {
                deck: s.deck.length, gutter: s.gutter.length, hideout: s.hideout.length,
                hand: s.hand.length, morale: s.morale,
                authority: s.authority, authority_max: s.authority_max,
                gutter_top: s.gutter.length ? s.gutter[s.gutter.length - 1].id : '',
                leader_state: s.leader_state,
                influence: s.leader ? s.leader.influence : 0,
            };
            if (this.ffa) out[side].out = toInt(s.out);
            if (toInt(s.hidden_spend ?? 0) > 0) out[side].hidden_spend = toInt(s.hidden_spend);
        }
        return out;
    }
}

function enforcerWorthIt(att, target, be) {
    const targetHolds = (target.downed || target.position === 'def' ? target.defense : target.attack) >= att.attack;
    const beHolds = (be.position === 'def' ? be.defense : be.attack) >= att.attack;
    return target.downed || (beHolds && !targetHolds);
}

function promptEvent(ask) {
    const ev = { ...ask };
    delete ev.cb;
    delete ev.still;
    delete ev.refresh;
    return ev;
}

const LUCK_SALT = 0x5BD1E995;
const LUCK_TEST_SEED = 0x2545F491;

/** mulberry32: a small repeatable random number generator (0 <= x < 1). */
function seededRandom(seed) {
    let t = seed >>> 0;
    return () => {
        t = (t + 0x6D2B79F5) >>> 0;
        let r = Math.imul(t ^ (t >>> 15), 1 | t);
        r = (r + Math.imul(r ^ (r >>> 7), 61 | r)) ^ r;
        return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
    };
}

function shuffle(a, rand = Math.random) {
    for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(rand() * (i + 1));
        [a[i], a[j]] = [a[j], a[i]];
    }
}
