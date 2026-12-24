// Story Mode (godot/data/story.json through shared/story.js): every mission's cast, arena, words, pictures and
// questions are real, every road goes from the first mission to an ending, and every fight plays through to a winner, alone and with a friend.
//   node shared/story.test.mjs            (all of it)
//   node shared/story.test.mjs --odds 40  (instead: how often a Hard CPU with the lent deck wins each chapter, for tuning)
import assert from 'node:assert';
import fs from 'node:fs';
import { CARD_CATALOG } from './cards.js';
import { clanList } from './clans.js';
import { bossSetup, turfRules } from './turf.js';
import { DuelState, choose } from './duel/DuelAI.js';
import { STORY, CAMPAIGNS, STEPS, chapterFight, soloRules, storyDeck, isStory, storyId, isOpen, isLast, leadsTo, wayTo, percent, choices } from './story.js';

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
const COMIC = JSON.parse(fs.readFileSync(new URL('../godot/data/comic.json', import.meta.url), 'utf8'));
// (a place is an arena, or one of the comic's own with pictures of it)
const place = v => arenas.has(v) || COMIC.places[v]?.length > 0;
const card = v => CARD_CATALOG[v];
for (const c of clans) assert.ok(COMIC.homes[c], `${c}'s part of the painted city`);
assert.deepEqual(new Set(CAMPAIGNS.map(c => c.clan)), clans, 'every clan has a campaign');
assert.deepEqual(CAMPAIGNS.map(c => c.night), [1, 2, 3, 4, 5, 6], 'one night each, in order');
for (const [key, [id]] of Object.entries(STORY.cast)) assert.ok(CARD_CATALOG[id] && COMIC.faces[id], `${key}'s card ${id}, and where its face is`);
const DIRECTIONS = { bg: place, cut: place, light: v => clans.has(v), pic: card, city: v => v === 'all' || clans.has(v), dark: v => !v, lights: v => !v, ending: v => !v,
    show: v => STORY.cast[v], shake: v => !v, flash: v => !v, sfx: v => v, music: v => v, title: v => v };
for (const c of CAMPAIGNS) {
    assert.ok(STORY.cast[c.lead] && CARD_CATALOG[STORY.cast[c.lead][0]].clan === c.clan, `${c.clan}'s lead is one of its own`);
    assert.equal(c.chapters.length, 8);
    assert.equal(Object.keys(c.endings).length, 2, `${c.clan}: two endings`);
    for (const [i, ch] of c.chapters.entries()) {
        const at = `${c.clan} ${i + 1}`;
        assert.ok(arenas.has(ch.arena) && clans.has(ch.foe.clan) && STORY.cast[ch.foe.who], `${at}: its arena and foe`);
        for (const k of ['low', 'defeat', 'victory']) assert.ok(ch.lines[k], `${at}: the foe's "${k}" line`);
        for (const p of (ch.phases || []).keys()) assert.ok(ch.lines.phase?.[p + 1], `${at}: phase ${p + 1}'s line`);
        const check = (line) => {
            if (typeof line === 'object') {
                if (line.if) {
                    assert.ok(Number.isInteger(line.if) && c.chapters[line.if - 1].step < ch.step && line.then.length, `${at}: "if" ${line.if}`);
                    return [...line.then, ...(line.else || [])].forEach(check);
                }
                assert.ok(line.ask && line.options?.length >= 2, `${at}: a question with answers`);
                for (const o of line.options) {
                    assert.ok(o.text && o.text.length <= 110, `${at}: the answer "${o.text}"`);
                    assert.ok(o.go || o.ending || o.lines?.length, `${at}: "${o.text}" leads somewhere`);
                    assert.ok(!o.pic || card(o.pic), `${at}: the picture ${o.pic}`);
                    (o.lines || []).forEach(check);
                }
                return;
            }
            if (line.startsWith('@')) {
                const [d, ...rest] = line.slice(1).split(' ');
                assert.ok(DIRECTIONS[d]?.(rest.join(' ')), `${at}: the direction "${line}"`);
            } else if (!line.startsWith('> ')) {
                const m = line.match(/^(\w+): \S/);
                assert.ok(m && STORY.cast[m[1]], `${at}: who says "${line}"`);
            }
            assert.ok(line.length <= 260, `${at}: too long for the screen: "${line}"`);
        };
        [...ch.before, ...ch.after].forEach(check);
        // Its closing question offers exactly the missions it leads to (none is asked when there's one), or every ending
        const can = choices(c.clan, i + 1), next = leadsTo(c.clan, i + 1);
        assert.ok(ch.step >= 1 && ch.from.every(p => c.chapters[p - 1].step === ch.step - 1) && !ch.from.length === (ch.step === 1), `${at}: a step on from what leads to it`);
        assert.deepEqual([...can.go].sort(), next.length > 1 ? next : [], `${at}: asks which way`);
        assert.deepEqual([...can.ending].sort(), isLast(c.clan, i + 1) ? Object.keys(c.endings).sort() : [], `${at}: asks how it ends`);
        assert.ok(isLast(c.clan, i + 1) || next.length, `${at}: not a dead end`);
        for (const mode of ['solo', 'coop']) {
            const { boss, lv } = chapterFight(c.clan, i + 1, mode);
            const below = lv.phases.map(p => p.below);
            assert.ok(below.every((b, k) => b < (k ? below[k - 1] : lv.morale)), `${at} ${mode}: its phases come one after another`);
            assert.ok(isStory(boss.id) && boss.id === storyId(c.clan));
        }
    }
}
// The roads, and how much of it is done
const none = new Set();
assert.deepEqual([1, 2, 5, 6].map(n => isOpen('pirates', n, none)), [true, false, false, false]);
assert.deepEqual([2, 3, 4, 6, 7, 8].filter(n => isOpen('pirates', n, new Set([1, 6]))), [2, 6, 7]);
assert.ok(isOpen('pirates', 5, new Set([8])) && isOpen('pirates', 5, new Set([4])) && !isOpen('pirates', 9, new Set([1])));
assert.deepEqual(wayTo('pirates', 8, [1, 6, 7], new Set([1, 6, 7])), [1, 6, 7, 8]);
assert.deepEqual(wayTo('pirates', 2, [1, 6, 7, 8, 5], new Set([1, 5, 6, 7, 8])), [1, 2], 'turning back takes the other road from there');
assert.deepEqual(wayTo('pirates', 1, [1, 2, 3], new Set([1, 2, 3])), [1]);
assert.deepEqual(wayTo('pirates', 5, [], new Set([1, 6, 7, 8])), [1, 6, 7, 8, 5]);
assert.equal(percent('pirates', none, none), 0);
assert.equal(percent('pirates', new Set([1, 2, 3, 4, 5]), new Set([Object.keys(CAMPAIGNS.find(c => c.clan === 'pirates').endings)[0]])), 60);
assert.equal(percent('pirates', new Set([1, 2, 3, 4, 5, 6, 7, 8]), new Set(Object.keys(CAMPAIGNS.find(c => c.clan === 'pirates').endings))), 100);
assert.equal(STEPS, STORY.tiers.solo.length);
assert.equal(chapterFight('arsonists', 9), null);
assert.equal(chapterFight('arsonists', 1.5), null);
assert.equal(chapterFight('nobody', 1), null);

// The fights: each to a winner; a Story Mode foe's phases run in 1v1 too, and nobody attacks on turn 1 there
let phases = 0;
for (const c of CAMPAIGNS) for (let n = 1; n <= 8; n++) for (const mode of ['solo', 'coop']) {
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
