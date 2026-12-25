/**
 * Makes the Daily Puzzles (shared/puzzles.json): boards where you can win this turn, if you find how.
 *   node tools/make_puzzles.mjs [easy medium hard]      how many of each to have (tops up what's there)
 *   node tools/make_puzzles.mjs --check                 plays every one's answer; drops those that no longer win
 *                                                       (cards changed since: run it again without --check to replace them)
 * A board comes out of a CPU match between two clans' starters, at the start of a turn. That turn is then played out a few
 * thousand ways at random, against a rival with too much Morale to lose, to see how much each way takes; the rival is given
 * what only a few of them do. How few is how hard the puzzle is. No coins, dice, face-down cards, or cards drawn on the
 * way: everything that matters is on the table.
 */
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { cpus } from 'node:os';
import { DuelState, FRONT, BACK } from '../shared/duel/DuelState.js';
import { choose } from '../shared/duel/DuelAI.js';
import { clanList, starterRecipe, expand } from '../shared/clans.js';
import { CARD_CATALOG } from '../shared/cards.js';
import { board, replay, LEVELS } from '../shared/puzzles.js';

const FILE = new URL('../shared/puzzles.json', import.meta.url);
const WANT = { easy: 60, medium: 90, hard: 60 };
// How many of the random ways through the turn win it, and how many moves the shortest takes
const SPECS = { easy: { from: 0.006, to: 0.04, moves: [3, 6] }, medium: { from: 0.0015, to: 0.006, moves: [4, 8] }, hard: { from: 0.0003, to: 0.0013, moves: [6, 12] } };
const TRIES = 7000;

const chancy = (c) => !!c && ((c.effects || []).some(e => e && (e.luck || e.if_luck || e.per === 'roll' || ['blind', 'confuse'].includes(e.do) || (e.random ?? false)))
    || ['lucky'].includes(c.effectKey));
const hand = (c) => c.effectKey && !(c.effects || []).length;   // (hand-written rules: a few old cards)

/** Everything the player may do now. mine: the uids they may use (what was in hand or on the table when the turn began). */
function moves(d, mine) {
    const p = d.pending;
    if (p && Object.keys(p).length) {
        if (p.kind === 'discard') return d.sides.player.hand.map(c => ({ kind: 'discard', uid: c.uid }));
        return p.options.map(o => ({ kind: 'choose', option: o.id }));
    }
    const out = [];
    const s = d.sides.player;
    if (d.phase !== 'brawl') {
        for (const c of s.hand) {
            if (!mine.has(c.uid)) continue;
            if (c.cardType === 'hustle') {
                if (d.canHustle('player', c)) out.push({ kind: 'hustle', uid: c.uid });
            } else if (c.cardType === 'gang_member' && d.canSummonSomewhere('player', c)) {
                const n = DuelState.tributesFor(c);
                const on = FRONT.filter(f => s.field[f]);
                if (n === 0) {
                    for (const f of FRONT) for (const list of [[], [f]]) {
                        if (d.canSummon('player', c, f, list)) out.push({ kind: 'summon', uid: c.uid, slot: f, position: 'atk', tributes: list });
                    }
                } else {
                    const pick = (k, from) => k === 0 ? [[]] : from.flatMap((x, i) => pick(k - 1, from.slice(i + 1)).map(r => [x, ...r]));
                    for (const list of pick(n, on)) if (d.canSummon('player', c, list[0], list)) out.push({ kind: 'summon', uid: c.uid, slot: list[0], position: 'atk', tributes: list });
                }
            }
        }
        for (const f of FRONT) if (d.canChangePosition('player', f)) out.push({ kind: 'position', slot: f });
    }
    for (const f of FRONT) {
        if (d.phase !== 'brawl' && d.canPromote('player', f)) out.push({ kind: 'promote', slot: f });
        for (const k of d.activations('player', f)) out.push({ kind: 'activate', slot: f, fx: k });
        if (d.canUseAbility('player', f)) out.push({ kind: 'ability', slot: f });
        if (d.canAttackWith('player', f)) for (const t of d.attackTargets('player', 'opponent', f)) out.push({ kind: 'attack', from: f, target: t });
    }
    for (const c of s.gutter) for (const k of d.gutterActivations('player', c.uid)) out.push({ kind: 'gutter', uid: c.uid, fx: k });
    return out;
}

/** One way through the turn, at random → { taken, steps }, or null if chance or a drawn card had a part in it. */
function wander(p, rnd, onlyAttacks = false) {
    const d = board(p);
    let luck = false;
    d._luck = () => { luck = true; return 0; };
    const mine = new Set([...d.sides.player.hand, ...d.sides.player.field.filter(Boolean)].map(c => c.uid));
    const from = d.sides.opponent.morale;
    const steps = [];
    let taken = 0;
    for (let n = 0; n < 40 && d.winner === ''; n++) {
        if (d.pending?.side === 'opponent') {
            if (!d.doAction('opponent', choose(d, 'opponent', 'hard'))) return null;
            continue;
        }
        if (d.active !== 'player') break;
        let list = moves(d, mine);
        if (onlyAttacks) list = list.filter(a => ['attack', 'choose', 'discard'].includes(a.kind));
        const asked = !!d.pending?.kind;
        // (moving on is one of the moves, a rarer one while there's more to do)
        const go = !asked && (!list.length || rnd() < (d.phase === 'brawl' ? 0.08 : 0.16));
        if (go && d.phase === 'regroup') break;
        const a = go ? { kind: 'next' } : list[Math.floor(rnd() * list.length)];
        if (!d.doAction('player', a)) return null;
        if (luck) return null;
        steps.push(a);
        const now = from - d.sides.opponent.morale;
        if (now > taken) taken = now;
    }
    d.takeEvents();
    return { taken: d.winner === 'player' ? from : taken, steps, won: d.winner === 'player' };
}

/** The answer without the steps it didn't need. */
function shortest(p, steps) {
    let best = steps;
    for (let i = 0; i < best.length;) {
        const less = best.filter((_, k) => k !== i);
        if (replay(p, less).won) best = less;
        else i++;
    }
    return best;
}
const real = (steps) => steps.filter(a => a.kind !== 'next');

function snapshot(d, clans) {
    const flip = d.active === 'opponent';
    const side = (k) => d.sides[flip ? (k === 'player' ? 'opponent' : 'player') : k];
    const count = (list) => Object.entries(list.reduce((m, c) => ({ ...m, [c.id]: (m[c.id] || 0) + 1 }), {}));
    const of = (k) => {
        const s = side(k);
        const forms = new Set(s.hideout.map(c => c.id));
        return { morale: s.morale, authority: s.authority, authority_max: s.authority_max, hand: s.hand.map(c => c.id),
            field: FRONT.map(f => s.field[f] ? { id: s.field[f].id, position: s.field[f].position, ...(s.field[f].downed ? { downed: true } : {}) } : null),
            leader: { id: s.leader.id, influence: s.leader.influence }, gutter: s.gutter.map(c => c.id),
            hideout: count(s.hideout.filter(c => forms.has(c.id))).map(([id, n]) => [id, n]), deck: s.deck.slice(-6).map(c => c.id) };
    };
    return { turn: d.turn, clans: flip ? [clans[1], clans[0]] : clans, sides: { player: of('player'), opponent: of('opponent') } };
}

/** Whether a board is one to look at: things to do, somebody in the way, and nothing hidden or left to chance. */
function fit(p) {
    const me = p.sides.player;
    const them = p.sides.opponent;
    const all = [...me.hand, ...me.field.filter(Boolean).map(x => x.id), ...them.field.filter(Boolean).map(x => x.id), me.leader.id, them.leader.id];
    if (all.some(id => chancy(CARD_CATALOG[id]) || hand(CARD_CATALOG[id]))) return false;
    const mine = me.field.filter(Boolean).length;
    const foes = them.field.filter(Boolean).length;
    return mine >= 1 && foes >= 1 && foes <= 4 && me.hand.length >= 2 && me.hand.length <= 6 && me.authority >= 3;
}

function* positions(rnd) {
    const ids = clanList().map(c => c.id).filter(id => starterRecipe(id));
    for (;;) {
        const a = ids[Math.floor(rnd() * ids.length)];
        const b = ids[Math.floor(rnd() * ids.length)];
        const [x, y] = [starterRecipe(a), starterRecipe(b)];
        const d = new DuelState({ player: expand(x.deck), opponent: expand(y.deck) }, { player: expand(x.hideout), opponent: expand(y.hideout) },
            { player: x.leader, opponent: y.leader }, rnd() < 0.5 ? 'player' : 'opponent', 1 + Math.floor(rnd() * 2147483646));
        d.start();
        let seen = 0;
        for (let n = 0; !d.winner && n < 1500; n++) {
            d.takeEvents();
            const side = d.pending?.side || d.active;
            if (!d.pending?.kind && d.phase === 'deployment' && d.turn !== seen && d.turn >= 6 && d.sides.player.leader_state === 'dormant' && d.sides.opponent.leader_state === 'dormant') {
                seen = d.turn;
                const p = snapshot(d, [a, b]);
                if (fit(p)) yield p;
            }
            if (!d.doAction(side, choose(d, side, 'hard'))) break;
        }
    }
}

function mulberry(s) {
    return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/** The puzzles a board makes: one a level at most, the hardest first. */
function made(p, rnd) {
    const open = structuredClone(p);
    open.sides.opponent.morale = 6000;
    const ways = [];
    for (let i = 0; i < TRIES; i++) {
        if (i === 400 && Math.max(0, ...ways.map(w => w.taken)) < 900) return [];   // (nothing much to find here)
        const w = wander(open, rnd);
        if (w) ways.push(w);
    }
    ways.sort((a, b) => b.taken - a.taken);
    const out = [];
    for (const level of [...LEVELS].reverse()) {
        const spec = SPECS[level];
        const at = ways[Math.max(1, Math.round(TRIES * spec.from * Math.pow(spec.to / spec.from, 0.2 + rnd() * 0.6)))];
        const q = at && riddle(p, level, Math.floor(at.taken / 50) * 50, ways, rnd);
        if (q && !out.some(o => o.sides.opponent.morale === q.sides.opponent.morale)) out.push(q);
    }
    return out;
}

/** This board with the rival on this much Morale, if that makes a puzzle of this level; or null. */
function riddle(p, level, morale, ways, rnd) {
    const spec = SPECS[level];
    if (morale < 900 || morale > 5000) return null;
    const out = structuredClone(p);
    out.sides.opponent.morale = morale;
    const wins = ways.filter(w => w.taken >= morale && replay(out, w.steps).won);
    const share = wins.length / TRIES;
    if (!wins.length || share < spec.from || share > spec.to) return null;
    let best = null;
    for (const w of wins.sort((a, b) => a.steps.length - b.steps.length).slice(0, 25)) {
        const s = shortest(out, w.steps);
        if (!best || real(s).length < real(best).length) best = s;
    }
    const n = real(best).length;
    if (n < spec.moves[0] || n > spec.moves[1]) return null;
    if (!best.some(a => ['summon', 'hustle', 'activate', 'gutter', 'position', 'promote'].includes(a.kind)) || !best.some(a => a.kind === 'attack')) return null;
    for (let i = 0; i < 300; i++) if (wander(out, rnd, true)?.won) return null;   // (just attacking does it)
    // What the CPU would do mustn't win it: that's anybody's first idea
    const d = board(out);
    for (let k = 0; k < 60 && !d.winner && (d.pending?.side === 'opponent' || d.active === 'player'); k++) if (!d.doAction(d.pending?.side || d.active, choose(d, d.pending?.side || d.active, 'hard'))) break;
    if (d.winner === 'player') return null;
    return { level, moves: replay(out, best).moves, ...out, answer: best, share: Math.round(share * 100000) / 1000 };
}

if (!isMainThread) {
    const rnd = mulberry(workerData.seed);
    const go = positions(rnd);
    parentPort.on('message', () => parentPort.postMessage(made(go.next().value, rnd)));
} else {
    const args = process.argv.slice(2);
    const have = existsSync(FILE) ? JSON.parse(readFileSync(FILE, 'utf8')).puzzles : [];
    const good = have.filter(p => { const r = replay(p, p.answer); p.moves = r.moves; return r.won; });
    console.log(`${have.length} puzzles, ${have.length - good.length} no longer work`);
    if (!args.includes('--check')) {
        const nums = args.map(Number).filter(Number.isFinite);
        const want = Object.fromEntries(LEVELS.map((l, i) => [l, nums[i] ?? WANT[l]]));
        let id = Math.max(0, ...have.map(p => p.id)) + 1;
        const per = (l) => good.filter(p => p.level === l).length;
        const short = () => LEVELS.filter(l => per(l) < want[l]).sort((a, b) => per(a) / want[a] - per(b) / want[b])[0];
        const seed = Date.now() % 1e9;
        if (short()) await Promise.all(Array.from({ length: Math.max(1, cpus().length - 4) }, (_, i) => new Promise((res) => {
            const w = new Worker(new URL(import.meta.url), { workerData: { seed: seed + i * 7919 } });
            const next = () => { if (short()) w.postMessage('go'); else { w.terminate(); res(); } };
            w.on('error', (e) => { console.error(e); res(); });
            w.on('message', (found) => {
                // (one a board, for the level that lacks most; not a clan always in it)
                const p = found.sort((a, b) => per(a.level) / want[a.level] - per(b.level) / want[b.level])[0];
                const board = (q) => JSON.stringify([q.sides.player.hand, q.sides.opponent.field]);
                if (p && per(p.level) < want[p.level] && good.filter(q => q.clans[0] === p.clans[0]).length <= good.length / 4 + 2 && !good.some(q => board(q) === board(p))) {
                    good.push({ id: id++, ...p });
                    if (good.length % 10 === 0) console.log(`${good.length}: ${LEVELS.map(l => `${l} ${per(l)}`).join('  ')}`);
                }
                next();
            });
            next();
        })));
    }
    writeFileSync(FILE, `{"_about": "The Daily Puzzles (shared/puzzles.js): made and checked by tools/make_puzzles.mjs, never by hand.", "puzzles": [\n${good.map(p => JSON.stringify(p)).join(',\n')}\n]}\n`);
    const clans = good.reduce((m, p) => ({ ...m, [p.clans[0]]: (m[p.clans[0]] || 0) + 1 }), {});
    console.log(`${good.length} kept`, LEVELS.map(l => `${l} ${good.filter(p => p.level === l).length}`).join('  '), clans);
    process.exit(0);
}
