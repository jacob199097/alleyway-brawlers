// Story Mode (godot/data/story.json through shared/story.js): every chapter's cast, arena, words and stage directions
// are real, and every fight plays through to a winner, alone and with a friend.
//   node shared/story.test.mjs            (all of it)
//   node shared/story.test.mjs --odds 40  (instead: how often a Hard CPU with the lent deck wins each chapter, for tuning)
import assert from 'node:assert';
import fs from 'node:fs';
import { CARD_CATALOG } from './cards.js';
import { clanList } from './clans.js';
import { bossSetup, turfRules } from './turf.js';
import { DuelState, choose } from './duel/DuelAI.js';
import { STORY, CAMPAIGNS, chapterFight, soloRules, storyDeck, isStory, storyId } from './story.js';

function play(clan, n, mode, seed, level = 'hard') {
    const { boss, lv } = chapterFight(clan, n, mode);
    const mine = storyDeck(clan), foe = bossSetup(boss, lv);
    const seats = mode === 'solo' ? { player: mine, opponent: foe } : { p1: mine, p2: storyDeck(clan), boss: foe };
    const pick = (k) => Object.fromEntries(Object.entries(seats).map(([s, x]) => [s, x[k]]));
    const st = new DuelState(pick('deck'), pick('hideout'), pick('leader'), Object.keys(seats)[0], seed,
        mode === 'solo' ? soloRules(boss, lv) : turfRules(boss, lv));
    st.start();
    st.takeEvents();
    const phases = [];
    for (let i = 0; i < 6000 && st.winner === ''; i++) {
        const seat = st.pending?.side || st.active;
        const a = choose(st, seat, seat === 'opponent' || seat === 'boss' ? lv.ai : level);
        if (!Object.keys(a).length || !st.doAction(seat, a)) st.doAction(seat, { kind: 'next' });
        for (const e of st.takeEvents()) if (e.type === 'boss_phase') phases.push(e.phase);
    }
    return { won: st.winner !== '' && !['opponent', 'boss'].includes(st.winner), winner: st.winner, turns: st.turn, phases };
}

const odds = process.argv.indexOf('--odds');
if (odds > 0) {
    const games = Number(process.argv[odds + 1]) || 40, only = process.argv[odds + 2], modes = process.argv[odds + 3] ? [process.argv[odds + 3]] : ['solo', 'coop'];
    for (const c of CAMPAIGNS.filter(x => !only || only.split(',').includes(x.clan))) for (const mode of modes) {
        const row = c.chapters.map((_, i) => {
            let won = 0, turns = 0;
            for (let g = 0; g < games; g++) { const r = play(c.clan, i + 1, mode, 1000 + g * 77 + i); won += r.won ? 1 : 0; turns += r.turns; }
            return `${String(Math.round(100 * won / games)).padStart(3)}% (${Math.round(turns / games)}t)`;
        });
        console.log(c.clan.padEnd(11), mode, row.join('  '));
    }
    process.exit(0);
}

// The data
const arenas = new Set(JSON.parse(fs.readFileSync(new URL('../godot/data/arenas.json', import.meta.url), 'utf8')).map(a => a.id));
const clans = new Set(clanList().map(c => c.id));
const STAGE = JSON.parse(fs.readFileSync(new URL('../godot/data/stage.json', import.meta.url), 'utf8'));
// (a place is an arena, or a set of its own with the arena that stands in for it where there are no sets)
const place = v => arenas.has(v) || arenas.has(STAGE.places[v]?.like);
for (const key of Object.keys(STAGE.cast)) assert.ok(STORY.cast[key], `stage.json's ${key} is in the story`);
assert.deepEqual(new Set(CAMPAIGNS.map(c => c.clan)), clans, 'every clan has a campaign');
assert.deepEqual(CAMPAIGNS.map(c => c.night), [1, 2, 3, 4, 5, 6], 'one night each, in order');
for (const [key, [card]] of Object.entries(STORY.cast)) assert.ok(CARD_CATALOG[card], `${key}'s card ${card}`);
const DIRECTIONS = { bg: place, cut: place, light: v => clans.has(v), with: v => STORY.cast[v], city: v => v === 'all' || clans.has(v), dark: v => !v, lights: v => !v, totem: v => clans.has(v),
    show: v => STORY.cast[v], shake: v => !v, flash: v => !v, sfx: v => v, music: v => v, title: v => v };
for (const c of CAMPAIGNS) {
    assert.ok(STORY.cast[c.lead] && CARD_CATALOG[STORY.cast[c.lead][0]].clan === c.clan, `${c.clan}'s lead is one of its own`);
    assert.equal(c.chapters.length, STORY.rewards.length);
    for (const [i, ch] of c.chapters.entries()) {
        const at = `${c.clan} ${i + 1}`;
        assert.ok(arenas.has(ch.arena) && clans.has(ch.foe.clan) && STORY.cast[ch.foe.who], `${at}: its arena and foe`);
        for (const k of ['low', 'defeat', 'victory']) assert.ok(ch.lines[k], `${at}: the foe's "${k}" line`);
        for (const p of (ch.phases || []).keys()) assert.ok(ch.lines.phase?.[p + 1], `${at}: phase ${p + 1}'s line`);
        for (const line of [...ch.before, ...ch.after]) {
            if (line.startsWith('@')) {
                const [d, ...rest] = line.slice(1).split(' ');
                assert.ok(DIRECTIONS[d]?.(rest.join(' ')), `${at}: the direction "${line}"`);
            } else if (!line.startsWith('> ')) {
                const m = line.match(/^(\w+): \S/);
                assert.ok(m && STORY.cast[m[1]], `${at}: who says "${line}"`);
            }
            assert.ok(line.length <= 260, `${at}: too long for the screen: "${line}"`);
        }
        for (const mode of ['solo', 'coop']) {
            const { boss, lv } = chapterFight(c.clan, i + 1, mode);
            const below = lv.phases.map(p => p.below);
            assert.ok(below.every((b, k) => b < (k ? below[k - 1] : lv.morale)), `${at} ${mode}: its phases come one after another`);
            assert.ok(isStory(boss.id) && boss.id === storyId(c.clan));
        }
    }
}
assert.equal(chapterFight('arsonists', 6), null);
assert.equal(chapterFight('arsonists', 1.5), null);
assert.equal(chapterFight('nobody', 1), null);

// The fights: each to a winner; a Story Mode foe's phases run in 1v1 too, and nobody attacks on turn 1 there
let phases = 0;
for (const c of CAMPAIGNS) for (let n = 1; n <= 5; n++) for (const mode of ['solo', 'coop']) {
    const r = play(c.clan, n, mode, 7 + n);
    assert.ok(r.winner, `${c.clan} ${n} ${mode} ends`);
    phases += r.phases.length;
}
assert.ok(phases > 20, `phases fire (${phases})`);
const { boss, lv } = chapterFight('arsonists', 1);
const st = new DuelState({ player: storyDeck('arsonists').deck, opponent: bossSetup(boss, lv).deck }, {}, {}, 'player', 5, soloRules(boss, lv));
st.start();
assert.ok(st.noAttacksYet(), 'no attacks on turn 1 of a 1v1 chapter');
assert.equal(st.sides.opponent.morale, lv.morale);
console.log(`story: all good (${CAMPAIGNS.length} campaigns, ${phases} phases seen)`);
