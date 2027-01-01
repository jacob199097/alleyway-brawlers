// The CPU's decks (shared/cpuDecks.js, godot/data/cpu_decks.json): each can be played, and between them a clan's hold all its cards.
//   node shared/cpuDecks.test.mjs
import assert from 'node:assert';
import { cpuDeck, otherDecks } from './cpuDecks.js';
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
    // Any of them, as chance has it; and it can be played
    const picks = new Set(Array.from({ length: all.length }, (_, i) => cpuDeck(clan, () => (i + 0.5) / all.length).deck.join()));
    assert.equal(picks.size, all.length);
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
