// The keywords added 2026-11-15 (shared/duel/DuelState.js; duel_state.gd plays the same rules, which the
// golden test checks): BRACE, RECKLESS, RALLY, TAUNT, HEIST, ECHO, SHROUD, CORRODE, DEBT and CONFUSE.
//   node shared/duel/keywords.test.mjs
import assert from 'node:assert';
import { DuelState, DIRECT } from './DuelState.js';

let uid = 0;
const duel = (phase = 'deployment') => {
    const st = new DuelState({ player: [], opponent: [] }, {}, {}, 'player', -1);
    st.turn = 4;
    st.phase = phase;
    st.active = 'player';
    for (const side of ['player', 'opponent']) st.sides[side].deck = Array.from({ length: 10 }, () => st.makeCard({ id: `deck_${uid++}`, name: 'Filler', cardType: 'gang_member', clanTag: 'test', attack: 100, defense: 100, authority: 9 }));
    return st;
};
const unit = (st, effects = [], atk = 1000, def = 1000, extra = {}) => st.makeCard({ id: `test_${uid++}`, name: `Unit ${uid}`, cardType: 'gang_member',
    clanTag: 'test', attack: atk, defense: def, authority: 2, effects, ...extra });
const put = (st, side, slot, c) => { st.sides[side].field[slot] = c; c.deployed_turn = 1; st._recalc(); return c; };
const answerAll = (st) => { while (st._asks.length) { const a = st._asks.shift(); st._runAnswer(() => a.cb(a.options[0].id)); } };
const attack = (st, from, target) => { const ok = st.doAction('player', { kind: 'attack', from, target }); answerAll(st); return ok; };
const coins = (st, ...rolls) => { st._luck = () => rolls.length ? rolls.shift() : 0.1; };   // < 0.5 heads, else tails

// BRACE X: the first time each turn it's attacked, the attacker loses X ATK
let st = duel('brawl');
let a1 = put(st, 'player', 0, unit(st, [], 1500, 1000));
let a2 = put(st, 'player', 1, unit(st, [], 1500, 1000));
let wall = put(st, 'opponent', 0, unit(st, [{ when: 'passive', do: 'brace', amount: 600 }], 1000, 1000));
assert.ok(attack(st, 0, 0));
assert.equal(a1.attack, 900, 'the attacker lost 600 ATK');
assert.ok(a1.downed && !wall.downed, '900 against 1000: the attacker lost the brawl');
assert.ok(attack(st, 1, 0));
assert.equal(a2.attack, 1500, 'only the first attack each turn');
assert.ok(wall.downed);

// RECKLESS X: +X ATK for its brawl, then it goes Down
st = duel('brawl');
let wild = put(st, 'player', 0, unit(st, [{ when: 'passive', do: 'reckless', amount: 500 }], 1000, 1000));
let foe = put(st, 'opponent', 0, unit(st, [], 1300, 1000));
assert.ok(attack(st, 0, 0));
assert.ok(foe.downed, '1500 beats 1300');
assert.ok(wild.downed, 'and the reckless one goes Down after');
assert.equal(st.sides.opponent.morale, 6000 - 200);

// RALLY N: the other characters of yours get +N ATK this turn
st = duel();
let rallier = put(st, 'player', 0, unit(st));
let mate = put(st, 'player', 1, unit(st));
st._doFx('player', 0, rallier, { do: 'rally', amount: 300 });
st._recalc();
assert.equal(mate.attack, 1300);
assert.equal(rallier.attack, 1000, 'not itself');
assert.ok(st.fxCan('player', 0, rallier, { do: 'rally', amount: 300 }));
st._endTurn();
answerAll(st);
assert.equal(mate.attack, 1000, 'only this turn');

// TAUNT: a standing one must be attacked: no other target, no direct attack, not even with INFILTRATE
st = duel('brawl');
let sneak = put(st, 'player', 0, unit(st, [{ when: 'passive', do: 'infiltrate' }]));
let taunt = put(st, 'opponent', 2, unit(st, [{ when: 'passive', do: 'taunt' }], 500, 500));
put(st, 'opponent', 3, unit(st, [{ when: 'passive', do: 'guard' }]));
assert.deepEqual(st.attackTargets('player', 'opponent', 0), [2]);
taunt.downed = true;
assert.ok(st.attackTargets('player', 'opponent', 0).includes(3), 'a Downed one does not taunt');
void sneak;

// HEIST X: Morale damage in a brawl draws X
st = duel('brawl');
st.sides.player.deck = [unit(st), unit(st)];
put(st, 'player', 0, unit(st, [{ when: 'passive', do: 'heist', amount: 1 }], 2000, 1000));
put(st, 'opponent', 0, unit(st, [], 1500, 1000));
assert.ok(attack(st, 0, 0));
assert.equal(st.sides.player.hand.length, 1, 'beat an ATK character: drew 1');
st = duel('brawl');
st.sides.player.deck = [unit(st)];
put(st, 'player', 0, unit(st, [{ when: 'passive', do: 'heist' }], 2000, 1000));
assert.ok(attack(st, 0, DIRECT));
assert.equal(st.sides.player.hand.length, 1, 'a direct attack too');
st = duel('brawl');
st.sides.player.deck = [unit(st)];
put(st, 'player', 0, unit(st, [{ when: 'passive', do: 'heist' }], 2000, 1000));
put(st, 'opponent', 0, unit(st, [], 500, 1500, { position: 'def' })).position = 'def';
assert.ok(attack(st, 0, 0));
assert.equal(st.sides.player.hand.length, 0, 'beating a DEF character costs no Morale: no draw');

// ECHO: a "when played" effect happens again at the start of your next turn
st = duel();
st.sides.player.deck = [unit(st), unit(st), unit(st), unit(st)];
let echo = unit(st, [{ when: 'deploy', do: 'draw', amount: 1, echo: true }]);
st.sides.player.hand.push(echo);
st.sides.player.authority = 5;
assert.ok(st.doAction('player', { kind: 'summon', uid: echo.uid, slot: 0, position: 'atk' }));
answerAll(st);
assert.equal(st.sides.player.hand.length, 1, 'drew 1 when played');
st._endTurn();
answerAll(st);
st._endTurn();
answerAll(st);
assert.equal(st.sides.player.hand.length, 1 + 1 + 1, 'the turn draw and the ECHO');
assert.ok(!st.sides.player.echoes, 'once');
// ...not if it left the field
st = duel();
st.sides.player.deck = [unit(st), unit(st), unit(st), unit(st)];
echo = unit(st, [{ when: 'deploy', do: 'draw', amount: 1, echo: true }]);
st.sides.player.hand.push(echo);
st.sides.player.authority = 5;
st.doAction('player', { kind: 'summon', uid: echo.uid, slot: 0, position: 'atk' });
answerAll(st);
st._ko('player', 0);
st._endTurn();
answerAll(st);
st._endTurn();
answerAll(st);
assert.equal(st.sides.player.hand.length, 1 + 1, 'just the turn draw');
// ...a Hustle's echoes from the Gutter
st = duel();
st.sides.player.deck = [unit(st), unit(st), unit(st), unit(st)];
const trick = st.makeCard({ id: 'test_echo_h', name: 'Echo Trick', cardType: 'hustle', clanTag: 'test', authority: 0, effects: [{ do: 'damage', amount: 300, echo: true }] });
st.sides.player.hand.push(trick);
assert.ok(st.doAction('player', { kind: 'hustle', uid: trick.uid }));
answerAll(st);
assert.equal(st.sides.opponent.morale, 5700);
st._endTurn();
answerAll(st);
st._endTurn();
answerAll(st);
assert.equal(st.sides.opponent.morale, 5400, 'it happened again');

// SHROUD: can't be attacked or targeted by the opponent until it attacks
st = duel('brawl');
let ghost = put(st, 'opponent', 0, unit(st, [{ when: 'passive', do: 'shroud' }]));
let att = put(st, 'player', 0, unit(st, [], 2000, 1000));
assert.deepEqual(st.attackTargets('player', 'opponent', 0), [DIRECT], 'not attackable, and it does not block a direct attack');
assert.ok(!st.fxCan('player', 0, att, { do: 'ko', target: 'enemy' }), 'an enemy effect cannot choose it');
st.active = 'opponent';
st.turn = 5;
assert.ok(st.doAction('opponent', { kind: 'attack', from: 0, target: 0 }));
answerAll(st);
assert.ok(ghost.unshrouded, 'it attacked: the SHROUD is gone');
st.active = 'player';
st.turn = 6;
ghost.downed = false;
assert.ok(st.attackTargets('player', 'opponent', 0).includes(0));
st._doFx('opponent', 0, ghost, { do: 'cleanse', target: 'self' });
assert.ok(ghost.unshrouded, 'CLEANSE does not bring it back');

// CORRODE X: at the start of its owner's next 3 turns, it loses X DEF
st = duel();
let src = put(st, 'player', 0, unit(st));
let rust = put(st, 'opponent', 0, unit(st, [], 1000, 1000));
st._doFx('player', 0, src, { do: 'corrode', target: 'enemies', amount: 200 });
assert.ok(st.statuses(rust).includes('corrode'));
for (let i = 0; i < 4; i++) { st._endTurn(); answerAll(st); }
assert.equal(rust.defense, 1000 - 400, 'two of its turns so far');
for (let i = 0; i < 2; i++) { st._endTurn(); answerAll(st); }
assert.equal(rust.defense, 1000 - 600);
assert.ok(!st.statuses(rust).includes('corrode'), 'done after 3');
for (let i = 0; i < 2; i++) { st._endTurn(); answerAll(st); }
assert.equal(rust.defense, 400);
// CLEANSE takes it away, and immunity to CORRODE keeps it off
st = duel();
src = put(st, 'player', 0, unit(st));
rust = put(st, 'opponent', 0, unit(st));
let proof = put(st, 'opponent', 1, unit(st, [{ when: 'passive', do: 'immune', statuses: ['corrode'] }]));
st._doFx('player', 0, src, { do: 'corrode', target: 'enemies', amount: 200 });
assert.ok(rust.corrode && !proof.corrode);
st._doFx('opponent', 0, rust, { do: 'cleanse', target: 'self' });
assert.ok(!rust.corrode);

// DEBT N: the opponent's next card costs N more, until the end of their next turn
st = duel();
src = put(st, 'player', 0, unit(st));
st._doFx('player', 0, src, { do: 'debt', amount: 2 });
const hand = [unit(st), unit(st)];
st.sides.opponent.hand.push(...hand);
assert.equal(st.costOf('opponent', hand[0]), 4);
assert.equal(st.costOf('player', hand[0]), 2, 'not your own cards');
st._endTurn();
answerAll(st);
st.sides.opponent.authority = 6;
assert.ok(st.doAction('opponent', { kind: 'summon', uid: hand[0].uid, slot: 0, position: 'atk' }));
assert.equal(st.sides.opponent.authority, 2, 'paid 4');
assert.equal(st.costOf('opponent', hand[1]), 2, 'paid off: the next one costs as usual');
// ...and it runs out after their next turn if they play nothing
st = duel();
src = put(st, 'player', 0, unit(st));
st._doFx('player', 0, src, { do: 'debt', amount: 2 });
st._endTurn();
answerAll(st);
assert.equal(st.costOf('opponent', hand[1]), 4);
st._endTurn();
answerAll(st);
assert.equal(st.costOf('opponent', hand[1]), 2);

// CONFUSE: each attack flips a coin; tails, a random other target (an enemy, or one of its own side)
st = duel('brawl');
let dizzy = put(st, 'player', 0, unit(st, [], 2000, 1000));
let mine = put(st, 'player', 1, unit(st, [], 500, 500));
let meant = put(st, 'opponent', 0, unit(st, [], 1000, 1000));
let other = put(st, 'opponent', 1, unit(st, [], 1000, 1000));
st._doFx('opponent', 0, meant, { do: 'confuse', target: 'enemy' });
answerAll(st);
assert.ok(st.statuses(dizzy).includes('confuse'));
coins(st, 0.1);   // heads: as chosen
assert.ok(attack(st, 0, 0));
assert.ok(meant.downed && !other.downed);
st = duel('brawl');
dizzy = put(st, 'player', 0, unit(st, [], 2000, 1000));
mine = put(st, 'player', 1, unit(st, [], 500, 500));
meant = put(st, 'opponent', 0, unit(st, [], 1000, 1000));
other = put(st, 'opponent', 1, unit(st, [], 1000, 1000));
dizzy.confuse_until = 99;
coins(st, 0.9, 0.0);   // tails, then the first of the others: the enemy in lane 2
assert.ok(attack(st, 0, 0));
assert.ok(!meant.downed && other.downed, 'it hit the wrong enemy');
st = duel('brawl');
dizzy = put(st, 'player', 0, unit(st, [], 2000, 1000));
mine = put(st, 'player', 1, unit(st, [], 500, 500));
meant = put(st, 'opponent', 0, unit(st, [], 1000, 1000));
dizzy.confuse_until = 99;
coins(st, 0.9, 0.99);   // tails, then the last of the others: its own ally
assert.ok(attack(st, 0, 0));
assert.ok(mine.downed && !meant.downed, 'it hit its own ally');
assert.equal(st.sides.player.morale, 6000 - 1500, 'its own side lost the difference');
const evs = st.takeEvents();
assert.ok(evs.some(e => e.type === 'attack' && e.foe === 'player' && e.target === 1 && e.confused), 'the attack is shown on its own side');
// immunity and CLEANSE work as for BLIND
st = duel();
src = put(st, 'player', 0, unit(st));
proof = put(st, 'opponent', 1, unit(st, [{ when: 'passive', do: 'immune', statuses: ['confuse'] }]));
st._doFx('player', 0, src, { do: 'confuse', target: 'enemies' });
assert.ok(!proof.confuse_until);

// "When it's KO'd / Downed: ... the attacker": the character that beat it in the brawl
st = duel('brawl');
let avenger = put(st, 'opponent', 0, unit(st, [{ when: 'self_ko', do: 'ko', target: 'attacker' }], 1000, 1000));
let hitter = put(st, 'player', 0, unit(st, [], 2000, 1000));
avenger.downed = true;
avenger.position = 'def';
assert.ok(attack(st, 0, 0));
assert.ok(!st.cardAt('opponent', 0), "the Downed avenger was KO'd");
assert.ok(!st.cardAt('player', 0), "and it KO'd the character that KO'd it");
st = duel('brawl');
let spiteful = put(st, 'opponent', 0, unit(st, [{ when: 'self_downed', do: 'poison', target: 'attacker', amount: 200 }], 1000, 1000));
hitter = put(st, 'player', 0, unit(st, [], 2000, 1000));
assert.ok(attack(st, 0, 0));
assert.ok(spiteful.downed && hitter.poison, 'Downed, it POISONED the attacker');
// A tie: both go Down, but the first one's effect may have sent the other away before its turn to
for (const gone of ['ko', 'bounce', 'exile']) {
    st = duel('brawl');
    let sly = put(st, 'opponent', 0, unit(st, [{ when: 'self_downed', do: gone, target: 'attacker' }], 1500, 1000));
    put(st, 'player', 0, unit(st, [], 1500, 1000));
    assert.ok(attack(st, 0, 0), `a tie with one that will ${gone} the attacker`);
    assert.ok(sly.downed && !st.cardAt('player', 0), 'Downed in a tie, it took the attacker with it, and nothing else fell over');
}
st = duel();
let quiet = put(st, 'opponent', 0, unit(st, [{ when: 'self_ko', do: 'ko', target: 'attacker' }]));
let bystander = put(st, 'player', 1, unit(st));
src = put(st, 'player', 0, unit(st));
st._doFx('player', 0, src, { do: 'ko', target: 'enemies' });
assert.ok(!st.cardAt('opponent', 0) && st.cardAt('player', 0) === src && st.cardAt('player', 1) === bystander, "KO'd by an effect: no character beat it, nothing happens");

// An "immune" passive can ignore BRACE, TAUNT and SHROUD (named in its list; never by default)
const ignores = (...kinds) => [{ when: 'passive', do: 'immune', statuses: ['stun', ...kinds] }];
st = duel('brawl');
put(st, 'opponent', 0, unit(st, [{ when: 'passive', do: 'taunt' }]));
put(st, 'opponent', 1, unit(st));
put(st, 'opponent', 2, unit(st, [{ when: 'passive', do: 'shroud' }]));
put(st, 'player', 0, unit(st, [{ when: 'passive', do: 'immune' }], 2000, 1000));
put(st, 'player', 1, unit(st, ignores('taunt'), 2000, 1000));
put(st, 'player', 2, unit(st, ignores('shroud', 'taunt'), 2000, 1000));
assert.deepEqual(st.attackTargets('player', 'opponent', 0), [0], 'immune to every status still has to attack the TAUNT');
assert.deepEqual(st.attackTargets('player', 'opponent', 1), [0, 1], 'ignoring TAUNT: any it can see (not the SHROUDED one)');
assert.deepEqual(st.attackTargets('player', 'opponent', 2), [0, 1, 2], 'ignoring SHROUD too: that one as well');
const seer = st.cardAt('player', 2);
assert.ok(st._fxTargets('player', 2, seer, { do: 'ko', target: 'enemy' }, {}, 'any').some(x => x.slot === 2), 'its effects can choose the SHROUDED one');
assert.ok(!st._noTarget('opponent', 2, st.cardAt('opponent', 2), seer, 'player', 2), 'it sees through SHROUD');
assert.ok(st._noTarget('opponent', 2, st.cardAt('opponent', 2), st.cardAt('player', 0), 'player', 0), 'another card does not');
st = duel('brawl');
let braced = put(st, 'opponent', 0, unit(st, [{ when: 'passive', do: 'brace', amount: 600 }], 1000, 1000));
let steady = put(st, 'player', 0, unit(st, ignores('brace'), 1500, 1000));
assert.ok(attack(st, 0, 0));
assert.equal(steady.attack, 1500, 'ignoring BRACE: no ATK lost');
assert.ok(braced.downed, 'and it won the brawl');

// "Only if an enemy is SUPPRESSED" (foe_st_<status>): any status an enemy character has
st = duel();
src = put(st, 'player', 0, unit(st));
let pinned = put(st, 'opponent', 0, unit(st));
assert.ok(!st._fxCond('player', 0, { if: 'foe_st_suppress' }, null), 'no enemy SUPPRESSED yet');
st._doFx('player', 0, src, { do: 'suppress', target: 'enemies', amount: 100 });
assert.ok(st._fxCond('player', 0, { if: 'foe_st_suppress' }, null), 'now one is');
assert.ok(!st._fxCond('player', 0, { if: 'foe_st_corrode' }, null), 'but none is CORRODED');
assert.ok(!st._fxCond('opponent', 0, { if: 'foe_st_suppress' }, null), "the SUPPRESSED one is the opponent's own");
void pinned;

// COMBO: a card played right after another of its clan (from the hand: a character or a Hustle)
const inHand = (st, effects, clan = 'test', extra = {}) => { const c = unit(st, effects, 1000, 1000, { clanTag: clan, ...extra }); st.sides.player.hand.push(c); return c; };
const play = (st, c, slot) => st.doAction('player', c.cardType === 'hustle' ? { kind: 'hustle', uid: c.uid } : { kind: 'summon', uid: c.uid, slot, position: 'atk' });
st = duel();
st.sides.player.authority = 15;
const drawCombo = [{ when: 'combo', do: 'draw', amount: 1 }];
let opener = inHand(st, drawCombo), second = inHand(st, drawCombo), third = inHand(st, [{ when: 'combo', do: 'damage', amount: 300, combo_n: 3 }]);
let handBefore = st.sides.player.hand.length;
assert.ok(play(st, opener, 0));
answerAll(st);
assert.equal(st.sides.player.hand.length, handBefore - 1, 'the first card of a chain: no COMBO');
assert.ok(play(st, second, 1));
answerAll(st);
assert.equal(st.sides.player.hand.length, handBefore - 2 + 1, 'the second in a row: its COMBO draws');
assert.ok(st.takeEvents().some(e => e.type === 'combo' && e.n === 2), 'the game is told: COMBO x2');
assert.ok(play(st, third, 2));
answerAll(st);
assert.equal(st.sides.opponent.morale, 6000 - 300, 'COMBO x3 on the third in a row');
// another clan (or a Neutral card) in between starts it again; so does a new turn
st = duel();
st.sides.player.authority = 15;
const c1 = inHand(st, []), cx = inHand(st, [], 'elsewhere'), c2 = inHand(st, drawCombo), cn = inHand(st, [], 'neutral'), c3 = inHand(st, drawCombo);
handBefore = st.sides.player.hand.length;
for (const [c, slot] of [[c1, 0], [cx, 1], [c2, 2], [cn, 3], [c3, 4]]) { assert.ok(play(st, c, slot)); answerAll(st); }
assert.equal(st.sides.player.hand.length, handBefore - 5, 'no COMBO: the chain broke each time');
// a Hustle continues a chain (its COMBO effects aren't part of its others), and its COMBO ones happen on it
st = duel();
st.sides.player.authority = 15;
const starter = inHand(st, []);
const trickCombo = st.makeCard({ id: 'test_combo_h', name: 'Combo Trick', cardType: 'hustle', clanTag: 'test', authority: 0,
    effects: [{ do: 'damage', amount: 100 }, { when: 'combo', do: 'damage', amount: 400 }] });
st.sides.player.hand.push(trickCombo);
const lone = st.makeCard({ id: 'test_combo_h2', name: 'Lone Trick', cardType: 'hustle', clanTag: 'test', authority: 0,
    effects: [{ do: 'damage', amount: 100 }, { when: 'combo', do: 'damage', amount: 400 }] });
const st2 = duel();
st2.sides.player.hand.push(st2.makeCard({ ...lone, id: 'test_combo_h2' }));
assert.ok(st2.doAction('player', { kind: 'hustle', uid: st2.sides.player.hand[0].uid }));
answerAll(st2);
assert.equal(st2.sides.opponent.morale, 5900, 'played first: just its own effect');
assert.ok(play(st, starter, 0));
answerAll(st);
assert.ok(play(st, trickCombo));
answerAll(st);
assert.equal(st.sides.opponent.morale, 6000 - 100 - 400, 'after another of its clan: its COMBO too');

// A PROMOTE continues a chain as a card played does (it isn't one for "cards played this turn"), and the chain lasts
// until its player's next turn: a Striver that PROMOTES on the opponent's carries it on
for (const when of ['mine', 'theirs', 'my next']) {
    st = duel();
    st.sides.player.authority = 15;
    st.sides.player.hideout.push(st.makeCard({ id: 'card_nebu_002', name: 'Kade', cardType: 'gang_member', subtype: 'striver', clanTag: 'nebula', level: 2, attack: 1600, defense: 1200, authority: 4,
        effects: [{ when: 'combo', do: 'damage', amount: 300, combo_n: 3 }] }));
    put(st, 'player', 0, unit(st, [], 1000, 1000, { id: 'card_nebu_001', name: 'Kade', subtype: 'striver', level: 1, clanTag: 'nebula' }));
    for (const slot of [1, 2]) { assert.ok(play(st, inHand(st, [], 'nebula'), slot)); answerAll(st); }
    for (let k = 0; k < { mine: 0, theirs: 1, 'my next': 2 }[when]; k++) { st.turn++; st.active = k ? 'player' : 'opponent'; st._beginTurn(); answerAll(st); }
    const played = st.sides.player.played, before = st.sides.opponent.morale;
    st.takeEvents();
    st._promote('player', 0, 'test');
    answerAll(st);
    assert.equal(st.cardAt('player', 0)?.id, 'card_nebu_002');
    const hit = when !== 'my next';
    assert.equal(st.sides.opponent.morale, before - (hit ? 300 : 0), `PROMOTED after two of its clan (${when} turn): COMBO x3 ${hit ? 'happens' : 'is over'}`);
    assert.equal(st.takeEvents().some(e => e.type === 'combo' && e.n === 3), hit, 'and the game is told');
    assert.equal(st.sides.player.played, played, 'a PROMOTE is no card played');
}

// NEGATE: once a turn, an enemy card's effect may be stopped; its player is asked first (so they can save it)
st = duel();
st.sides.player.authority = 15;
put(st, 'opponent', 0, unit(st, [{ when: 'passive', do: 'negate_fx' }]));
const zap = (more = {}) => inHand(st, [{ when: 'deploy', do: 'damage', amount: 300, ...more }]);
const z1 = zap({ then: { do: 'draw', amount: 1 } }), z2 = zap(), z3 = zap();
const pendingAll = (s2) => { while (s2.pending && s2.pending.kind === 'choose') s2._answer(s2.pending.side, s2.pending.options[0].id); answerAll(s2); };
handBefore = st.sides.player.hand.length;
assert.ok(play(st, z1, 0));
let q = st.pending;
assert.equal(q?.key, 'negate', 'an enemy effect: the NEGATE player is asked');
assert.equal(q.side, 'opponent');
assert.deepEqual(q.options.map(o => o.id), ['negate', 'allow'], 'the CPU negates');
assert.equal(st.sides.opponent.morale, 6000, 'nothing happens before the answer');
assert.ok(st._answer('opponent', 'allow'));
assert.equal(st.sides.opponent.morale, 5700, 'let through: it happens');
assert.equal(st.sides.player.hand.length, handBefore - 1 + 1, 'and its follow-up, with no question of its own');
assert.ok(!st.pending.key && st._asks.length === 0);
assert.ok(play(st, z2, 1));
q = st.pending;
assert.equal(q?.key, 'negate', 'kept: asked again next time');
assert.ok(st._answer('opponent', 'negate'));
assert.equal(st.sides.opponent.morale, 5700, 'negated: it does not happen');
assert.ok(st.takeEvents().some(e => e.type === 'negated' && e.side === 'opponent' && e.target_side === 'player' && e.target === 1), 'the game is told');
assert.ok(play(st, z3, 2));
assert.ok(!st.pending.key && st._asks.length === 0, 'once a turn');
assert.equal(st.sides.opponent.morale, 5400);
// What it can stop: a character's effects (the default), Hustles and Ambushes ("hustle"), or any card's
const hustleNegated = (negates) => {
    const s2 = duel();
    put(s2, 'opponent', 0, unit(s2, [{ when: 'passive', do: 'negate_fx', ...(negates ? { negates } : {}) }]));
    const t = s2.makeCard({ id: `test_neg_h${uid++}`, name: 'Trick', cardType: 'hustle', clanTag: 'test', authority: 0, effects: [{ do: 'damage', amount: 100 }] });
    s2.sides.player.hand.push(t);
    assert.ok(s2.doAction('player', { kind: 'hustle', uid: t.uid }));
    pendingAll(s2);
    return s2.sides.opponent.morale === 6000;
};
assert.ok(!hustleNegated(''), "a character's NEGATE lets Hustles through");
assert.ok(hustleNegated('hustle') && hustleNegated('any'), 'a Hustle NEGATE (or any) stops it');
// Its own side's effects are never asked about
st = duel();
st.sides.player.authority = 15;
put(st, 'player', 3, unit(st, [{ when: 'passive', do: 'negate_fx', negates: 'any' }]));
assert.ok(play(st, zap(), 0));
assert.ok(!st.pending.key && st.sides.opponent.morale === 5700, 'your own NEGATE never stops your effects');

// Arena effects (rules.arena_bonus: the server's, from godot/data/arenas.json; never in Ranked), for every
// card and player alike
const arenaDuel = (bonus, phase = 'deployment') => {
    const s2 = duel(phase);
    s2.rules = { ...s2.rules, arena_bonus: bonus };
    s2.sides.player.authority = 15;
    return s2;
};
st = arenaDuel({ title: 'LAVA HEAT', boost: ['burn', 'stoke'], amount: 100 });
const torch = (clan, kind = 'burn') => { const c = unit(st, [{ when: 'deploy', do: kind, target: 'enemy', amount: 200 }], 1000, 1000, { clanTag: clan }); st.sides.player.hand.push(c); return c; };
const foeA = put(st, 'opponent', 0, unit(st, [], 1000, 3000));
assert.ok(play(st, torch('test'), 0));
pendingAll(st);
assert.equal(foeA.burn?.amt, 300, 'BURN 200 is BURN 300 here');
delete foeA.burn;
assert.ok(play(st, torch('elsewhere'), 1));
pendingAll(st);
assert.equal(foeA.burn?.amt, 300, "any clan's");
assert.ok(play(st, torch('elsewhere', 'stoke'), 2));
pendingAll(st);
assert.equal(foeA.burn?.amt, 600, 'and STOKE 200 adds 300');
assert.ok(play(st, torch('test', 'shock'), 3));
pendingAll(st);
assert.equal(foeA.defense, 2800, 'an effect it names only: SHOCK 200 as written');
st = arenaDuel({ title: 'T', atk: 100, def: 50 });
const home = put(st, 'player', 0, unit(st, [], 1000, 1000)), away = put(st, 'opponent', 1, unit(st, [], 1000, 1000, { clanTag: 'elsewhere' }));
assert.ok(home.attack === 1100 && home.defense === 1050 && away.attack === 1100 && away.defense === 1050, 'every character, both sides: +100 ATK, +50 DEF');
st = arenaDuel({ title: 'OPEN GROUND', direct: 100 }, 'brawl');
put(st, 'player', 0, unit(st, [], 1000, 1000));
let was = st.sides.opponent.morale;
assert.ok(attack(st, 0, DIRECT));
assert.equal(was - st.sides.opponent.morale, 1100, 'a direct attack: 100 more');
// Each turn: Authority and a card extra, Morale regained (or lost)
const turnOf = (bonus) => {
    const s2 = arenaDuel(bonus);
    s2.active = 'opponent';
    s2.turn = 5;
    s2.sides.opponent.turns = 3;
    s2.sides.opponent.authority_max = 3;
    s2.sides.opponent.morale -= 500;
    const before = { hand: s2.sides.opponent.hand.length, morale: s2.sides.opponent.morale };
    s2._beginTurn();
    pendingAll(s2);
    const o = s2.sides.opponent;
    return { auth: o.authority, cards: o.hand.length - before.hand, morale: o.morale - before.morale };
};
const plain = turnOf({ title: 'T', atk: 0 });
assert.deepEqual([plain.auth, plain.cards, plain.morale], [4, 1, 0], 'no arena: the usual turn');
assert.equal(turnOf({ title: 'OVERCLOCKED', authority: 1 }).auth, 5, '+1 Authority each turn');
assert.equal(turnOf({ title: 'SPLIT', draw: 1 }).cards, 2, 'a card extra each turn');
assert.equal(turnOf({ title: 'STILL WATERS', morale: 100 }).morale, 100, 'Morale regained at the start of the turn');
assert.equal(turnOf({ title: 'RESTLESS DEAD', morale: -100 }).morale, -100, 'or lost');
st = arenaDuel({ title: 'STILL WATERS', morale: 100 });
st.active = 'opponent';
st._beginTurn();
assert.equal(st.sides.opponent.morale, st.sides.opponent.max_morale ?? 8000, 'never above the most it can be');

// FLYING: only another FLYING character can attack it; to the rest it's out of reach and doesn't block a direct attack
st = duel('brawl');
const bird = put(st, 'opponent', 0, unit(st, [{ when: 'passive', do: 'flying' }]));
put(st, 'player', 0, unit(st, [], 2000, 1000));
put(st, 'player', 1, unit(st, [{ when: 'passive', do: 'flying' }], 2000, 1000));
assert.deepEqual(st.attackTargets('player', 'opponent', 0), [DIRECT], 'a ground character cannot reach it, and attacks directly');
assert.deepEqual(st.attackTargets('player', 'opponent', 1), [0], 'another FLYING character can (and must: it is standing)');
put(st, 'opponent', 1, unit(st));
assert.deepEqual(st.attackTargets('player', 'opponent', 0), [1], 'the ground character on the other side is still a target');
bird.downed = true;   // (a Downed character's effects don't work: it falls out of the sky)
assert.ok(st.attackTargets('player', 'opponent', 0).includes(0), 'Downed, it can be reached by ground characters');

// "After N of your turns": a turn_start / turn_end effect with times waits for its Nth turn on the field, then counts again
st = duel();
const slow = put(st, 'player', 0, unit(st, [{ when: 'turn_start', do: 'heal', amount: 500, times: 3 }]));
st.sides.player.morale = 3000;
st.active = 'player';
for (const want of [3000, 3000, 3500, 3500, 3500, 4000]) {
    st._beginTurn();
    answerAll(st);
    assert.equal(st.sides.player.morale, want, 'every third turn of its owner');
}
delete slow.fx_count;

// COMBO then PROMOTE (a Striver played right after another card of its clan, while the opponent's hand is small)
st = duel();
st.sides.player.authority = 15;
st.sides.player.hideout.push(st.makeCard({ id: 'card_nebu_002', name: 'Kade', cardType: 'gang_member', subtype: 'striver', clanTag: 'nebula', level: 2, attack: 1600, defense: 1200, authority: 4 }));
st.sides.opponent.hand = st.sides.opponent.hand.slice(0, 3);
const kade = inHand(st, [{ when: 'combo', do: 'promote', if: 'foe_hand_le', n: 4 }], 'nebula', { id: 'card_nebu_001', name: 'Kade', subtype: 'striver', level: 1 });
const lead = inHand(st, [], 'nebula');
assert.ok(play(st, lead, 0));
answerAll(st);
assert.ok(play(st, kade, 1));
pendingAll(st);   // (its new form's position)
assert.equal(st.cardAt('player', 1)?.id, 'card_nebu_002', 'played right after another NEBULA card, with their hand at 3: it PROMOTES at once');

// New conditions: cards played this turn, this card's turns on the field, it attacked this turn, this game's KOs
st = duel();
st.sides.player.authority = 15;
const counter = inHand(st, [{ when: 'deploy', do: 'draw', amount: 1, if: 'played_ge', n: 2 }]);
assert.ok(play(st, inHand(st, []), 0));
let handNow = st.sides.player.hand.length;
assert.ok(play(st, counter, 1));
answerAll(st);
assert.equal(st.sides.player.hand.length, handNow - 1 + 1, 'the 2nd card played this turn: played_ge 2 holds, it draws');
const vet = st.cardAt('player', 1);
assert.ok(!st._fxCond('player', 1, { if: 'field_turns_ge', n: 1 }, null), 'no turns on the field yet');
st.sides.player.turns = toTurns(st) + 2;
assert.ok(st._fxCond('player', 1, { if: 'field_turns_ge', n: 2 }, null), "two of its owner's turns later");
assert.ok(!st._fxCond('player', 1, { if: 'self_attacked' }, null));
vet.has_attacked = true;
assert.ok(st._fxCond('player', 1, { if: 'self_attacked' }, null));
assert.ok(!st._fxCond('player', 1, { if: 'kos_ge', n: 1 }, null));
st.sides.opponent.kod = 2;
assert.ok(st._fxCond('player', 1, { if: 'kos_ge', n: 2 }, null), "two enemy characters KO'd this game");
function toTurns(s2) { return Number(s2.sides.player.turns ?? 0); }

// A second condition: both must hold
assert.ok(st._fxCond('player', 1, { if: 'kos_ge', n: 2, if2: 'self_attacked' }, null), 'both hold');
assert.ok(!st._fxCond('player', 1, { if: 'kos_ge', n: 2, if2: 'kos_ge', n2: 3 }, null), 'the second has its own N');
assert.ok(!st._fxCond('player', 1, { if: 'kos_ge', n: 3, if2: 'self_attacked' }, null), 'the first fails');

// Ask first ("You may ..."): its player is asked; NOT NOW and it doesn't happen, YES and it does
const askTurn = (answer) => {
    const s2 = duel();
    put(s2, 'player', 0, unit(s2, [{ when: 'turn_start', do: 'heal', amount: 500, ask: true, label: 'HEAL 500' }]));
    s2.sides.player.morale = 3000;
    s2.active = 'player';
    s2._beginTurn();
    const q = s2._asks.find(a => a.key === 'may');
    assert.ok(q, 'it asks');
    assert.match(q.prompt, /HEAL 500\?$/);
    s2._asks.splice(s2._asks.indexOf(q), 1);
    s2._runAnswer(() => q.cb(answer));
    answerAll(s2);
    return s2.sides.player.morale;
};
assert.equal(askTurn('yes'), 3500, 'YES: it happens');
assert.equal(askTurn('no'), 3000, "NOT NOW: it doesn't");

console.log('keywords: all passed');
