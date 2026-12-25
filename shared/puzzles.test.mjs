/**
 * The Daily Puzzles: every one's answer wins it, on this turn, with nothing left to chance; the week goes from easy to hard;
 * every day has one; and moves that don't win, or make no sense, don't.   node shared/puzzles.test.mjs
 */
import assert from 'node:assert';
import { puzzles, puzzleOf, replay, board, LEVELS } from './puzzles.js';

const all = puzzles();
assert.ok(all.length >= 60, `only ${all.length} puzzles`);
assert.equal(new Set(all.map(p => p.id)).size, all.length, 'two with one id');
for (const p of all) {
    const r = replay(p, p.answer);
    assert.ok(r.won, `puzzle ${p.id}: its answer doesn't win (node tools/make_puzzles.mjs --check, then without it)`);
    assert.equal(r.moves, p.moves, `puzzle ${p.id}`);
    assert.ok(LEVELS.includes(p.level));
    const d = board(p);
    assert.equal(d.active, 'player');
    assert.equal(d.phase, 'deployment');
    assert.equal(d.sides.opponent.morale, p.sides.opponent.morale);
    assert.ok(!replay(p, []).won && !replay(p, p.answer.slice(0, -1)).won && !replay(p, [{ kind: 'next' }, { kind: 'next' }, { kind: 'next' }]).won);
}
const day = (n) => new Date(Date.UTC(2026, 11, 25 + n)).toISOString().slice(0, 10);
const seen = new Map();
for (let n = 0; n < 210; n++) {
    const p = puzzleOf(day(n));
    assert.ok(p, day(n));
    assert.equal(p.level, ['hard', 'easy', 'easy', 'medium', 'medium', 'medium', 'hard'][new Date(`${day(n)}T00:00:00Z`).getUTCDay()]);
    assert.ok(!seen.has(p.id) || n - seen.get(p.id) >= 60, `puzzle ${p.id} is back after ${n - seen.get(p.id)} days`);
    seen.set(p.id, n);
}
for (const junk of [null, 'x', {}, [null], [1], ['a'], [{}], [{ kind: 'summon' }], [{ kind: 'choose', option: 'x' }], [{ kind: 'attack', from: 99, target: 99 }], [{ kind: 'constructor' }],
    [{ kind: 'summon', uid: 1, slot: '__proto__', tributes: ['a'] }], Array(500).fill({ kind: 'next' })]) assert.equal(replay(all[0], junk).won, false);
console.log(`${all.length} puzzles, every answer wins: ${LEVELS.map(l => `${all.filter(p => p.level === l).length} ${l}`).join(', ')}; ${seen.size} different in 210 days`);
