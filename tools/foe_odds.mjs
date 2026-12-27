// How hard every Story Mode mission (alone and together) and every Turf Defense boss level is: Hard CPUs play them, on
// every core, and this says how often the players won, next to how often they should (WANT). For tuning after a change to
// cards, rules, a foe's deck or its numbers.
//   node tools/foe_odds.mjs                          all of them, 60 games each
//   node tools/foe_odds.mjs 200 solo pirates,nebula  more games, only these (solo | coop | turf | all; campaigns, or boss ids for turf)
//   node tools/foe_odds.mjs 200 solo nebula:4,nebula:8  only these missions (or a boss's levels)
//   node tools/foe_odds.mjs 120 all --tune           also works out the numbers that would hit WANT (AI, Authority, cards and Morale; it
//                                                    writes nothing: put them in godot/data/story.json / bosses.json yourself)
//   node tools/foe_odds.mjs 60 solo --rungs          how often they'd win on every rung of the ladder below, at the middle Morale
//   node tools/foe_odds.mjs --decks                  instead: every foe's deck in words
// The players: alone, the campaign's lent deck; together, two of them; Turf Defense, two clans' starters, each pair in turn.
import os from 'node:os';
import { createRequire } from 'node:module';
import { Worker, isMainThread, parentPort } from 'node:worker_threads';
import { CARD_CATALOG } from '../shared/cards.js';
import { pickableClans } from '../shared/clans.js';
import { BOSSES, bossSetup, turfRules } from '../shared/turf.js';
import { DuelState, choose, cpuSetup } from '../shared/duel/DuelAI.js';
import { CAMPAIGNS, STORY, chapterFight, soloRules, storyDeck } from '../shared/story.js';

const { arenaBonus } = createRequire(import.meta.url)('../backend/utils/arenas.js');

// How often two Hard CPUs (one, alone) should win, in percent, by how far into the campaign (step 1-5) or by boss level.
// A person playing with care does better than the CPU does, so a mission at 45 is a hard one, not a coin toss.
const WANT = { solo: [85, 74, 64, 55, 46], coop: [68, 58, 48, 40, 32], turf: [66, 38, 16] };
// What tuning may choose from, from the gentlest to the hardest, and the Morale it aims for by step or level (give or take a
// quarter: Morale by itself changes little but how long a match takes, so the rest does the work)
const LADDER = {
    solo: [{ ai: 'easy' }, { ai: 'easy', authority: 1 }, { ai: 'normal' }, { ai: 'normal', authority: 1 }, { ai: 'hard' }, { ai: 'hard', authority: 1 }, { ai: 'hard', authority: 1, draw: 1 }, { ai: 'hard', authority: 2, draw: 1 }],
    coop: [[1, 1], [2, 1], [3, 1], [4, 1], [4, 2], [5, 2], [6, 2]].map(([authority, draw]) => ({ ai: 'hard', authority, draw })),
    turf: [[1, 0], [2, 0], [3, 0], [3, 1], [4, 1], [5, 1], [5, 2]].map(([authority, draw]) => ({ ai: 'hard', authority, draw })),
};
// Which rungs a step or level may use (the first and the last): an early foe gets no big extras, and a late one never plays badly
const RUNGS = { solo: [[0, 2], [2, 5], [2, 6], [4, 7], [4, 7]], coop: [[0, 3], [0, 3], [1, 5], [1, 6], [2, 6]], turf: [[0, 3], [1, 4], [2, 6]] };
const MIDDLE = { solo: [5000, 5500, 6000, 6500, 7200], coop: [13000, 14500, 16000, 18000, 20000], turf: [12500, 17500, 22000] };

const others = (morale, lv) => (lv.phases || []).map(p => ({ ...p, below: Math.round(p.below * morale / lv.morale / 100) * 100 }));   // (its phases move with it)

/** One game, with other numbers (set: ai, authority, draw, morale) or its own. */
function play({ mode, id, n, set }, g) {
    const fight = mode === 'turf' ? { boss: BOSSES.find(b => b.id === id) } : chapterFight(id, n, mode);
    const boss = fight.boss;
    let lv = mode === 'turf' ? boss.levels[n - 1] : fight.lv;
    if (set) lv = { ...lv, authority: 0, draw: 0, ...set, phases: others(set.morale, lv) };
    const clans = pickableClans().map(c => c.id), foe = bossSetup(boss, lv);
    const mate = (k) => (mode === 'turf' ? cpuSetup(clans[(g + (k ? 1 + Math.floor(g / clans.length) % (clans.length - 1) : 0)) % clans.length]) : storyDeck(id));
    const seats = mode === 'solo' ? { player: mate(0), opponent: foe } : { p1: mate(0), p2: mate(1), boss: foe };
    const pick = (k) => Object.fromEntries(Object.entries(seats).map(([s, x]) => [s, x[k]]));
    const st = new DuelState(pick('deck'), pick('hideout'), pick('leader'), Object.keys(seats)[0], 1000 + g * 77 + n,
        { arena_bonus: arenaBonus(boss.arena, mode), ...(mode === 'solo' ? soloRules(boss, lv) : turfRules(boss, lv)) });
    st.start();
    for (let i = 0; i < 8000 && st.winner === ''; i++) {
        const seat = st.pending?.side || st.active;
        const a = choose(st, seat, seat === 'opponent' || seat === 'boss' ? lv.ai : 'hard');
        if (!Object.keys(a).length || !st.doAction(seat, a)) st.doAction(seat, { kind: 'next' });
        st.takeEvents();
    }
    return { won: st.winner !== '' && !['opponent', 'boss'].includes(st.winner), turns: st.turn };
}

if (!isMainThread) {
    parentPort.on('message', ({ fight, from, to }) => {
        let won = 0, turns = 0;
        for (let g = from; g < to; g++) { const r = play(fight, g); won += r.won ? 1 : 0; turns += r.turns; }
        parentPort.postMessage({ won, turns, games: to - from });
    });
} else {
    const args = process.argv.slice(2), words = args.filter(a => !a.startsWith('--') && !/^\d+$/.test(a));
    if (args.includes('--decks')) {
        const names = (deck) => deck.map(([id, n]) => `${n} ${CARD_CATALOG[id].name.trim()}`).join(', ');
        for (const [who, d] of Object.entries(STORY.decks)) console.log(`${who}: ${d.style}\n   ${names(d.deck)}\n`);
        for (const b of BOSSES) for (const lv of b.levels) console.log(`${b.id} ${lv.name}: ${lv.style}\n   ${names(lv.deck)}\n`);
        process.exit(0);
    }
    const games = Number(args.find(a => /^\d+$/.test(a))) || 60, mode = words[0] || 'all', only = words[1]?.split(',');
    const wanted = (id, n) => !only || only.includes(id) || only.includes(`${id}:${n}`);
    const fights = [];
    for (const m of ['solo', 'coop']) if ([m, 'all'].includes(mode)) for (const c of CAMPAIGNS)
        c.chapters.forEach((ch, i) => wanted(c.clan, i + 1) && fights.push({ mode: m, id: c.clan, n: i + 1, step: ch.step, lv: chapterFight(c.clan, i + 1, m).lv, name: `${ch.foe.who}: ${ch.title}` }));
    if (['turf', 'all'].includes(mode)) for (const b of BOSSES)
        for (const lv of b.levels) if (wanted(b.id, lv.level)) fights.push({ mode: 'turf', id: b.id, n: lv.level, step: lv.level, lv, name: lv.name });

    const pool = Array.from({ length: Math.max(1, Math.min(os.cpus().length - 2, 16)) }, () => new Worker(new URL(import.meta.url)));
    const queue = [];
    const free = [...pool];
    const pump = () => {
        while (free.length && queue.length) {
            const w = free.pop(), { job, done } = queue.shift();
            w.once('message', r => { free.push(w); done(r); pump(); });
            w.postMessage(job);
        }
    };
    /** How often the players win a fight, percent, and how long it takes (split in small jobs over the workers). */
    async function odds(fight, set, count) {
        const parts = [];
        for (let g = 0; g < count; g += 10) parts.push(new Promise(done => { queue.push({ job: { fight: { mode: fight.mode, id: fight.id, n: fight.n, set }, from: g, to: Math.min(count, g + 10) }, done }); }));
        pump();
        const all = await Promise.all(parts);
        return { pct: 100 * all.reduce((a, r) => a + r.won, 0) / count, turns: all.reduce((a, r) => a + r.turns, 0) / count };
    }
    const lean = (p) => Math.log(Math.min(97, Math.max(3, p)) / (100 - Math.min(97, Math.max(3, p))));
    /** The rung of the ladder that comes nearest to what's wanted at the middle Morale, then the Morale from there: by the
     *  slope of the tries so far, or a likely one at first. */
    async function tune(f) {
        const want = WANT[f.mode][f.step - 1], middle = MIDDLE[f.mode][f.step - 1], low = middle * 0.75, high = middle * 1.25;
        const off = (r) => Math.abs(lean(r.pct) - lean(want));
        const rungs = await Promise.all(LADDER[f.mode].slice(RUNGS[f.mode][f.step - 1][0], RUNGS[f.mode][f.step - 1][1] + 1).map(async set => ({ set: { ...set, morale: middle }, ...await odds(f, { ...set, morale: middle }, games) })));
        const tries = [rungs.sort((a, b) => off(a) - off(b))[0]];
        for (let k = 0; k < 5 && Math.abs(tries.at(-1).pct - want) > 2; k++) {
            const near = [...tries].sort((a, b) => off(a) - off(b));
            let slope = -1.6;
            if (near.length > 1) slope = Math.min(-0.8, Math.max(-5, (lean(near[0].pct) - lean(near[1].pct)) / Math.log(near[0].set.morale / near[1].set.morale)));
            const to = Math.round(Math.min(high, Math.max(low, near[0].set.morale * Math.exp((lean(want) - lean(near[0].pct)) / slope))) / 100) * 100;
            if (tries.some(t => t.set.morale === to)) break;
            const set = { ...near[0].set, morale: to };
            tries.push({ set, ...await odds(f, set, games) });
        }
        return tries.sort((a, b) => off(a) - off(b))[0];
    }
    if (args.includes('--rungs')) {
        const said = (s) => `${s.ai}${s.authority ? ` +${s.authority}` : ''}${s.draw ? `/${s.draw}` : ''}`;
        const all = await Promise.all(fights.map(f => Promise.all(LADDER[f.mode].map(set => odds(f, { ...set, morale: MIDDLE[f.mode][f.step - 1] }, games)))));
        fights.forEach((f, i) => console.log(`${f.mode} ${f.id} ${f.n}  want ${WANT[f.mode][f.step - 1]}:  ${all[i].map((r, k) => `${said(LADDER[f.mode][k])} ${Math.round(r.pct)}% (${Math.round(r.turns)})`).join('  ')}  ${f.name}`));
        process.exit(0);
    }
    const tuned = args.includes('--tune');
    const rows = await Promise.all(fights.map(async f => ({ f, r: tuned ? await tune(f) : { set: f.lv, ...await odds(f, null, games) } })));
    let last = '';
    for (const { f, r } of rows) {
        const want = WANT[f.mode][f.step - 1], off = Math.round(r.pct - want);
        if (`${f.mode} ${f.id}` !== last) console.log(`\n${last = `${f.mode} ${f.id}`}`);
        console.log(`  ${f.n}  step ${f.step}  ${String(Math.round(r.pct)).padStart(3)}% (want ${want}${Math.abs(off) > 8 ? `, ${off > 0 ? 'EASY' : 'HARD'} by ${Math.abs(off)}` : ''})  ${Math.round(r.turns)} turns  ${r.set.ai} +${r.set.authority || 0} Authority +${r.set.draw || 0} cards  Morale ${r.set.morale}  ${f.name}`);
    }
    if (tuned) console.log(`\n${JSON.stringify(rows.map(({ f, r }) => [f.mode, f.id, f.n, r.set, Math.round(r.pct)]))}`);
    process.exit(0);
}
