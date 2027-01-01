// The CPU's decks (shared/cpuDecks.js, godot/data/cpu_decks.json): each can be played, and between them a clan's hold all its cards.
//   node shared/cpuDecks.test.mjs
import assert from 'node:assert';
import { cpuClans, cpuDeck, otherDecks, rivalProfile } from './cpuDecks.js';
import { CARD_CATALOG } from './cards.js';
import { pickableClans, deckClanProblem } from './clans.js';
import { prizeCardIds, prizeLine, bossAnimated, bossSetup, BOSSES } from './turf.js';
import { STORY, chapterFight } from './story.js';
import { DuelState, choose, cpuSetup } from './duel/DuelAI.js';

const prizes = prizeCardIds();
for (const { id: clan } of pickableClans()) {
    const all = [cpuSetup(clan), ...otherDecks(clan)], seen = new Set();
    assert.ok(all.length > 1, `${clan} has decks besides its starter`);
    for (const d of all) {
        assert.equal(d.deck.length, 40, clan);
        assert.equal(CARD_CATALOG[d.leader].clan, clan);
        assert.ok(!deckClanProblem(clan, [...d.deck, ...d.hideout].map(id => CARD_CATALOG[id])), `${clan}: its own cards and Neutral ones`);
        for (const id of new Set(d.deck)) {
            const c = CARD_CATALOG[id];
            assert.ok(d.deck.filter(x => x === id).length <= 3 && !c.token && c.cardType !== 'leader' && !prizes.has(id), id);
            for (const up of prizeLine(id).slice(1)) assert.ok(d.hideout.includes(up), `${id} can promote`);
            seen.add(id);
        }
    }
    const missing = Object.values(CARD_CATALOG).filter(c => c.clan === clan && !c.token && c.cardType !== 'leader' && !prizes.has(c.id) && (Number(c.level) || 1) === 1 && !seen.has(c.id));
    assert.deepEqual(missing.map(c => c.id), [], `every ${clan} card turns up against a CPU`);
    const leaders = Object.values(CARD_CATALOG).filter(c => c.clan === clan && c.cardType === 'leader' && !c.token).map(c => c.id).sort();
    assert.ok(leaders.length >= 3, `${clan} has three leaders`);
    assert.deepEqual([...new Set(all.map(d => d.leader))].sort(), leaders, `every ${clan} leader leads a CPU's deck`);
    // Plenty of them, no two alike
    assert.ok(all.length > 20, `${clan}: ${all.length} decks`);
    const kinds = all.map(d => new Set(d.deck));
    for (const [i, a] of kinds.entries()) for (const b of kinds.slice(i + 1)) assert.ok([...a].filter(x => b.has(x)).length < 0.75 * Math.min(a.size, b.size), `${clan}: two decks much alike`);
    // Dealt like a pack: every one of them before any comes again, time after time; and they can be played
    for (let round = 0; round < 3; round++) assert.equal(new Set(Array.from({ length: all.length }, () => cpuDeck(clan).deck.join())).size, all.length);
    const mine = all.at(-1), them = cpuSetup(clan);
    const st = new DuelState({ player: mine.deck, opponent: them.deck }, { player: mine.hideout, opponent: them.hideout }, { player: mine.leader, opponent: them.leader }, 'player', 7);
    st.start();
    for (let i = 0; i < 600 && st.winner === ''; i++) {
        const side = st.pending?.side || st.active;
        st.doAction(side, choose(st, side, 'normal'));
        st.takeEvents();
    }
    assert.ok(st.winner !== '' || st.turn > 5, `${clan} plays`);
}

// Each of a clan's decks is somebody's: one of the clan, not in the deck, nobody twice, with a name that fits and a line to say
const everybody = new Set();
for (const { id: clan } of pickableClans()) {
    const all = [cpuSetup(clan), ...otherDecks(clan)].length, met = new Map();
    for (let i = 0; i < all * 2; i++) {
        const d = cpuDeck(clan), who = rivalProfile(d), c = CARD_CATALOG[d.rival];
        assert.ok(c && c.clan === clan && c.cardType === 'gang_member' && !d.deck.includes(c.id), `${clan}: ${d.rival}`);
        assert.ok(who.bot && who.avatar_url === 'card:' + c.id && who.username.length <= 14 && c.name.startsWith(who.username) && who.says === c.flavourText);
        met.set(d.deck.join(), who.username);
    }
    assert.equal(met.size, all);
    for (const name of met.values()) { assert.ok(!everybody.has(name), name + ' twice'); everybody.add(name); }
}
assert.equal(rivalProfile({ deck: [] }).username, 'CPU', 'a deck of nobody: a plain CPU');
assert.equal(rivalProfile(cpuDeck(''), 'RANKED CPU').subtitle, 'RANKED CPU');

// A free-for-all's CPUs are of different clans
for (let i = 0; i < 50; i++) assert.equal(new Set(cpuClans(3)).size, 3);
assert.equal(cpuClans(8).length, 8);

// What moves on a boss's side: its leader, its prize and its best cards, all of them cards that can
const moves = (boss, lv) => {
    const setup = bossSetup(boss, lv), anim = bossAnimated(boss, setup);
    assert.ok(anim.length > 1 && anim.length === new Set(anim).size && anim.every(id => CARD_CATALOG[id].artFx), `${boss.name}: ${anim}`);
    if (CARD_CATALOG[setup.leader].artFx) assert.ok(anim.includes(setup.leader), `${boss.name}'s leader moves`);
    for (const id of setup.deck) if ((CARD_CATALOG[id].rarity || 1) >= 4 && CARD_CATALOG[id].artFx) assert.ok(anim.includes(id));
    assert.ok(anim.length < new Set([...setup.deck, ...setup.hideout]).size, 'not everything they have');
};
for (const b of BOSSES) for (const lv of b.levels) moves(b, lv);
let n = 0;
for (const c of STORY.campaigns) for (const ch of c.chapters) for (const mode of ['solo', 'coop']) {
    const got = chapterFight(c.clan, c.chapters.indexOf(ch) + 1, mode);
    if (got) { moves(got.boss, got.lv); n++; }
}
assert.ok(n > 40);
console.log(`cpu decks: ok (${n} missions)`);
