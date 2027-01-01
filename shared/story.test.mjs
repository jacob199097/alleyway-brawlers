// Story Mode (godot/data/story.json through shared/story.js): every mission's cast, arena, words, pictures and
// questions are real, every road goes from the first mission to an ending, and every fight plays through to a winner, alone and with a friend.
//   node shared/story.test.mjs
// Each foe's deck is legal and its own, each mission has its own twist, and what they say names cards they play.
//   (how hard each fight is: node tools/foe_odds.mjs)
import assert from 'node:assert';
import fs from 'node:fs';
import { CARD_CATALOG } from './cards.js';
import { clanList } from './clans.js';
import { BOSSES, bossSetup, prizeCardIds, turfRules } from './turf.js';
import { DuelState, choose } from './duel/DuelAI.js';
import { STORY, CAMPAIGNS, STEPS, chapterFight, soloRules, storyDeck, isStory, storyId, storyPrize, storyLeader, isOpen, isLast, leadsTo, wayTo, percent, choices } from './story.js';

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
// Its prize card: a Legendary of the campaign's own clan, that only finishing it gives (as the bosses' and the seasons')
for (const c of CAMPAIGNS) {
    const p = CARD_CATALOG[c.prize];
    assert.ok(p && p.clan === c.clan && p.rarity === 5 && p.cardType !== 'leader', `${c.clan}: its prize card`);
    assert.ok(storyPrize(c.clan) === c.prize && prizeCardIds().has(c.prize) && !BOSSES.some(b => b.prize === c.prize), `${c.clan}: its prize is only its own`);
}
// The leaders its endings give: one each, different, of the campaign's own clan, that nothing else gives (but those in packs as well)
for (const c of CAMPAIGNS) {
    const all = Object.keys(c.endings).map(e => storyLeader(c.clan, e));
    assert.ok(new Set(all).size === all.length && Object.keys(c.leaders).every(e => c.endings[e]), `${c.clan}: a leader for each ending`);
    for (const id of all) {
        const l = CARD_CATALOG[id];
        assert.ok(l && l.clan === c.clan && l.cardType === 'leader' && id !== c.prize, `${c.clan}: ${id} leads it`);
        assert.equal(prizeCardIds().has(id), !STORY.also_in_packs.includes(id), `${l.name}: only an ending gives it`);
    }
    assert.equal(storyLeader(c.clan, 'nope'), null);
}
// The foes' decks: 40 cards of their own clan (and Neutral), as anyone could build them; together, 20 more
const prizes = prizeCardIds(), known = {};
const count = d => d.reduce((n, [, k]) => n + k, 0);
function legal(at, clan, deck, more = [], own = '') {     // own: the campaign's prize, for its last foe to play before it's won
    assert.equal(count(deck), 40, `${at}: 40 cards`);
    if (more.length) assert.equal(count(more), 20, `${at}: 20 more together`);
    for (const list of [deck, more]) for (const [id, n] of list) {
        const c = CARD_CATALOG[id];
        assert.ok(c, `${at}: ${id} is a card`);
        assert.ok(c.clan === clan || c.clan === 'neutral', `${at}: ${c.name} is ${clan}'s or Neutral`);
        assert.ok(c.cardType !== 'leader' && (c.level || 1) === 1 && !c.token, `${at}: ${c.name} goes in a deck`);
        assert.ok(n >= 1 && n <= 3 && list.filter(x => x[0] === id).length === 1, `${at}: up to 3 of ${c.name}`);
        assert.ok(list === more || !prizes.has(id) || STORY.cast[at]?.[0] === id || id === own, `${at}: ${c.name} is a prize`);   // (but their own card; together they bring everything)
    }
    known[at] = Object.fromEntries(deck);
}
const twists = new Set();
/** What a foe says during the fight ("chat"): each kind of line there, short enough for its balloon, about cards they have. */
function talks(at, chat, cards) {
    for (const k of ['me', 'lose', 'finish']) assert.ok(typeof chat?.[k] === 'string', `${at}: "${k}"`);
    for (const k of ['ko', 'lost', 'hit', 'hurt', 'win', 'idle']) assert.ok(chat[k]?.length >= 2, `${at}: "${k}" lines`);
    for (const id of Object.keys(chat.cards)) assert.ok(cards.has(id), `${at}: a line about ${CARD_CATALOG[id]?.name || id}, which isn't in the deck`);
    const all = Object.values(chat).flatMap(v => typeof v === 'string' ? [v] : Object.values(v));
    assert.equal(new Set(all).size, all.length, `${at}: says something twice`);
    for (const l of all) assert.ok(l.length >= 2 && l.length <= 95, `${at}: too long for a balloon: "${l}"`);
}
for (const c of CAMPAIGNS) for (const [i, ch] of c.chapters.entries()) {
    const at = `${c.clan} ${i + 1}`, key = ch.foe.deck || ch.foe.who, d = STORY.decks[key];
    assert.ok(d?.style && !known[key], `${at}: a deck of its own (${key}), and a line on how it plays`);
    legal(key, ch.foe.clan, d.deck, d.more, ch.step === 5 ? c.prize : '');
    assert.ok(ch.twist?.name && ch.twist.text && !twists.has(ch.twist.name) && ch.twist.name !== ch.title, `${at}: a twist of its own`);
    assert.ok(ch.twist.events?.length || ch.twist.bonus || ch.twist.rules, `${at}: its twist does something`);
    twists.add(ch.twist.name);
    assert.equal(ch.lines.intro.length, 2, `${at}: two lines to open with`);
    assert.ok(ch.lines.chat.twist?.length, `${at}: something to say of its twist`);
    for (const mode of ['solo', 'coop']) assert.ok(ch[mode]?.morale >= 1000 && ch[mode].ai, `${at}: how strong they are ${mode}`);
    // (their Strivers are in it at every level: a line can be about the third)
    const setup = bossSetup(chapterFight(c.clan, i + 1, 'coop').boss, chapterFight(c.clan, i + 1, 'coop').lv);
    talks(at, ch.lines.chat, new Set([...setup.deck, ...setup.hideout, setup.leader]));
}
for (const b of BOSSES) {
    const cards = new Set();
    for (const l of b.levels) {
        legal(`${b.id}${l.level}`, b.clan, l.deck, [], l.level === 3 ? storyPrize(b.clan) : '');     // (a Nightmare boss brings their clan's Story Mode prize)
        assert.ok(l.style, `${b.id} ${l.level}: a line on how it plays`);
        const s = bossSetup(b, l);
        for (const id of [...s.deck, ...s.hideout, s.leader]) cards.add(id);
    }
    talks(b.id, b.lines.chat, cards);
}
// No two of them bring much the same deck
const keys = Object.keys(known);
for (const [i, a] of keys.entries()) for (const b of keys.slice(i + 1)) {
    const same = Object.entries(known[a]).reduce((n, [id, k]) => n + Math.min(k, known[b][id] || 0), 0);
    assert.ok(same <= 32, `${a} and ${b}: ${same} of 40 cards the same`);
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
console.log(`story: all good (${CAMPAIGNS.length} campaigns, ${keys.length} foes' decks, ${twists.size} twists, ${phases} phases seen)`);
