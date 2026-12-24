// Replays games recorded from the Godot rules (godot/tests/export_golden.gd) through the
// server's JavaScript rules and checks every event matches.
//   godot --headless --path godot --script res://tests/export_golden.gd -- golden.json 25
//   node shared/duel/engine.test.mjs golden.json
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { DuelState } from './DuelState.js';
import { choose } from './DuelAI.js';

const hype = createRequire(import.meta.url)('../../backend/economy/hype.js');   // (Crowd Hype: the server's count against the game's, hype_count.gd)

const file = process.argv[2];
if (!file) {
    console.error('usage: node shared/duel/engine.test.mjs <golden.json>');
    process.exit(2);
}
const games = JSON.parse(readFileSync(file, 'utf8'));

/** Deep equality that treats 1 and 1.0 alike and ignores key order. */
function diff(a, b, path = '') {
    if (typeof a === 'number' && typeof b === 'number') return a === b ? null : `${path}: ${a} != ${b}`;
    if (a === null || b === null || typeof a !== 'object' || typeof b !== 'object') {
        return a === b ? null : `${path}: ${JSON.stringify(a)} != ${JSON.stringify(b)}`;
    }
    if (Array.isArray(a) !== Array.isArray(b)) return `${path}: array vs object`;
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    for (const k of keys) {
        const d = diff(a[k], b[k], `${path}.${k}`);
        if (d) return d;
    }
    return null;
}

let failed = 0;
let aiMoves = 0, aiMismatch = 0;   // the server's CPU (DuelAI.js) must pick the Godot CPU's moves
let totalEvents = 0;
let crowds = 0, crowdRanks = {};
games.forEach((g, gi) => {
    const d = new DuelState(g.decks, g.hideouts, g.leaders, g.first, -1, g.rules || {});
    for (const [side, fx] of Object.entries(g.leader_fx || {})) Object.assign(d.sides[side].leader, structuredClone(fx));   // Card Forge leaders
    d.start();
    const crowd = (g.hype || []).map(([side, points, best]) => ({ side, points, best, t: hype.tracker() }));
    for (const [si, step] of g.steps.entries()) {
        if (step.action) {
            const mine = choose(d, step.side, (g.levels || {})[step.side] || 'normal');
            aiMoves++;
            if (diff(mine, step.action)) {
                if (aiMismatch < 5) console.error(`game ${gi} step ${si}: JS CPU chose ${JSON.stringify(mine)}, Godot ${JSON.stringify(step.action)}`);
                aiMismatch++;
            }
            if (!d.doAction(step.side, step.action)) {
                console.error(`game ${gi} step ${si}: JS refused ${JSON.stringify(step.action)}`);
                failed++;
                return;
            }
        }
        const got = d.takeEvents();
        const want = step.events;
        for (const c of crowd) for (const ev of got) hype.track(c.t, ev, c.side);
        totalEvents += want.length;
        if (got.length !== want.length) {
            console.error(`game ${gi} step ${si}: ${got.length} events, expected ${want.length}`);
            console.error('  got  ', got.map(e => e.type).join(','));
            console.error('  want ', want.map(e => e.type).join(','));
            failed++;
            return;
        }
        for (let i = 0; i < want.length; i++) {
            const problem = diff(got[i], want[i], `${want[i].type}`);
            if (problem) {
                console.error(`game ${gi} step ${si} event ${i}: ${problem}`);
                failed++;
                return;
            }
        }
    }
    for (const c of crowd) {
        crowds++;
        crowdRanks[hype.RANKS[c.best].letter || '-'] = (crowdRanks[hype.RANKS[c.best].letter || '-'] || 0) + 1;
        if (Math.abs(c.t.points - c.points) > 1e-6 || c.t.best !== c.best) {
            console.error(`game ${gi}: Crowd Hype of ${c.side}: the server counts ${c.t.points} (best ${c.t.best}), the game ${c.points} (${c.best})`);
            failed++;
        }
    }
    if (d.winner !== g.winner) {
        console.error(`game ${gi}: winner ${d.winner} != ${g.winner}`);
        failed++;
    }
});
console.log(`${games.length} games, ${totalEvents} events compared, ${failed} mismatching game(s)`);
console.log(`Crowd Hype: ${crowds} meters compared, best ranks ${JSON.stringify(crowdRanks)}`);
console.log(`CPU moves: ${aiMoves} compared, ${aiMismatch} different`);
process.exit(failed || aiMismatch ? 1 : 0);
