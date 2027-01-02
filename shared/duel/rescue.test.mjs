// RESCUE (The Capes): one of your characters is attacked and still standing afterwards, or one of your cards
// stands it back up (shared/duel/DuelState.js; duel_state.gd plays the same rules, which the golden test checks).
//   node shared/duel/rescue.test.mjs
import assert from 'node:assert';
import { DuelState } from './DuelState.js';

const unit = (st, name, atk, def, effects = [], more = {}) => st.makeCard({ id: 'test_' + name.toLowerCase(), name, cardType: 'gang_member', clanTag: 'test', attack: atk, defense: def, effects, deployed_turn: 1, ...more });
/** The opponent's Brawl phase; mine and theirs: the characters from lane 1 on. */
const duel = (mine, theirs, leader = null) => {
    const st = new DuelState({ player: [], opponent: [] }, {}, {}, 'player', -1);
    Object.assign(st, { turn: 6, phase: 'brawl', active: 'opponent' });
    mine.forEach((m, i) => { st.sides.player.field[i] = unit(st, ...m); });
    theirs.forEach((m, i) => { const c = unit(st, ...m); c.deployed_turn = 1; st.sides.opponent.field[i] = c; });
    for (let i = 0; i < 10; i++) for (const s of ['player', 'opponent']) st.sides[s].deck.push(unit(st, 'Spare', 100, 100));
    if (leader) { st.sides.player.leader = st.makeCard({ id: 'test_lead', name: 'Lead', cardType: 'leader', clanTag: 'test', attack: 2900, defense: 2500, influence: 5000, ...leader }); st.sides.player.leader_state = 'dormant'; }
    st._recalc();
    return st;
};
const P = (st, i) => st.sides.player.field[i], O = (st, i) => st.sides.opponent.field[i];
const hit = (st, from, target) => assert.ok(st.doAction('opponent', { kind: 'attack', from, target }), 'the attack goes');
const saved = (st) => st.sides.player.rescued ?? 0;
const weaken = [{ when: 'ally_attacked', do: 'buff', target: 'attacker', atk: -700, until: 'turn' }];

// A friend makes the attack fail: a RESCUE, and the cards that wait for one
let st = duel([['Kid', 1000, 500], ['Hero', 1500, 1500, [...weaken, { when: 'rescue', do: 'draw', amount: 1 }, { when: 'rescue', do: 'buff', target: 'rescued', atk: 300, until: 'next_turn' }, { when: 'rescue', do: 'shock', target: 'attacker', amount: 200 }]]], [['Thug', 1500, 1200]]);
hit(st, 0, 0);
assert.equal(saved(st), 1);
assert.equal(st.sides.player.hand.length, 1, 'draws for it');
assert.equal(P(st, 0).attack, 1300, 'the one it saved is stronger');
assert.ok(st.takeEvents().some(e => (e.t ?? e.type) === 'rescue' && e.side === 'player' && e.slot === 0 && e.n === 1), 'the game is told');

// Nobody helps: it goes Down, and that's no RESCUE
st = duel([['Kid', 1000, 500], ['Hero', 1500, 1500, [{ when: 'rescue', do: 'draw', amount: 1 }]]], [['Thug', 1500, 1200]]);
hit(st, 0, 0);
assert.ok(P(st, 0).downed);
assert.equal(saved(st), 0);
assert.equal(st.sides.player.hand.length, 0);

// A SHIELD takes the blow: a RESCUE
st = duel([['Kid', 1000, 500]], [['Thug', 1500, 1200]]);
P(st, 0).shield = true;
hit(st, 0, 0);
assert.equal(saved(st), 1);

// The attacker is stopped on the way (Downed before the brawl): a RESCUE too
st = duel([['Kid', 1000, 500], ['Hero', 1500, 1500, [{ when: 'ally_attacked', do: 'down', target: 'attacker' }]]], [['Thug', 1500, 1200]]);
hit(st, 0, 0);
assert.ok(O(st, 0).downed && !P(st, 0).downed);
assert.equal(saved(st), 1);

// Beaten, and stood back up at once by a friend: one RESCUE, not two
st = duel([['Kid', 1000, 500], ['Medic', 1500, 1500, [{ when: 'ally_downed', do: 'stand', target: 'allies' }]]], [['Thug', 1500, 1200]]);
hit(st, 0, 0);
assert.ok(!P(st, 0).downed);
assert.equal(saved(st), 1);

// On your own turn: RECKLESS, Down, back up (by its own effect, once a turn)
st = duel([['Diver', 1500, 1000, [{ when: 'passive', do: 'reckless', amount: 500 }, { when: 'self_downed', do: 'stand', target: 'self', once: true }]]], [['Thug', 900, 900]]);
st.active = 'player';
assert.ok(st.doAction('player', { kind: 'attack', from: 0, target: 0 }));
assert.ok(!P(st, 0).downed);
assert.equal(saved(st), 1);
assert.equal(st.sides.opponent.rescued ?? 0, 0, "the one that went Down isn't a RESCUE for its side");

// Attacks on a leader, or on a player, are nobody's RESCUE
st = duel([], [['Thug', 1500, 1200]], {});
hit(st, 0, -2);
assert.equal(saved(st), 0);

// Nobody gets a RESCUE for someone who stands up by themselves a round later
st = duel([['Kid', 1000, 500]], [['Thug', 1500, 1200]]);
hit(st, 0, 0);
P(st, 0).down_turns = 1;
st._endTurn();
while (st._asks.length) { const x = st._asks.shift(); st._runAnswer(() => x.cb(x.options[0].id)); }
assert.ok(!P(st, 0).downed);
assert.equal(saved(st), 0);

// "For each" and "N or more", and a Dormant leader that strikes back and Awakens on the third, mid-attack
const lead = { awakenCondition: { rescues: 3 }, effects: [{ when: 'dormant_rescue', do: 'damage', amount: 100 }] };
st = duel([['Kid', 1000, 500], ['Fan', 1000, 1500, [{ when: 'passive', do: 'buff', target: 'self', atk: 200, per: 'rescues', per_max: 2 }, { when: 'rescue', do: 'heal', amount: 100, if: 'rescued_ge', n: 3 }]]], [['Thug', 1500, 1200], ['Thug', 1500, 1200], ['Thug', 1500, 1200]], lead);
st.sides.player.morale -= 1000;
const before = { mine: st.sides.player.morale, theirs: st.sides.opponent.morale };
for (const from of [0, 1, 2]) { P(st, 0).shield = true; hit(st, from, 0); }
assert.equal(saved(st), 3);
assert.equal(P(st, 1).attack, 1400, 'for each, two at most');
assert.equal(st.sides.opponent.morale, before.theirs - 300, 'the leader strikes back each time');
assert.equal(st.pending.key, 'awaken', 'and is offered the field in the middle of their turn');
assert.equal(st.pending.side, 'player');

// A Dormant leader that gets the first one to fall each turn back up: a RESCUE, once a turn
st = duel([['Kid', 1000, 500], ['Pal', 900, 500]], [['Thug', 1500, 1200], ['Thug', 1500, 1200]], { effects: [{ when: 'dormant_ally_downed', do: 'stand', target: 'fallen', once: true }] });
hit(st, 0, 0);
assert.ok(!P(st, 0).downed && Object.keys(st.pending).length === 0, 'back on its feet, and nobody is asked which one');
assert.equal(saved(st), 1);
hit(st, 1, 1);
assert.ok(P(st, 1).downed, 'only the first each turn');
assert.equal(saved(st), 1);

console.log('rescue: ok');
