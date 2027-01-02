// Writes godot/data/cpu_decks.json: the decks CPU opponents play besides their clan's starter (1v1, the turf map's local
// gangs, a free-for-all's empty seats, crew battles' street gangs, and the game by itself with no server). Each is a deck of its
// own, built a card at a time as AUTO-FILL does it (godot/scripts/ui/deck_maker.gd: how many of each Authority, what works
// together), by how each card does in CPU games (tools/card_odds.json) and how few decks it has been in so far: so they're a fair
// match for a starter, two of a clan's have about a fifth of their cards in common, between them they hold every card of its own
// that can go in one, all the decks together every Neutral card, and a new card turns up against CPUs as soon as it's in the game.
// The same cards always give the same decks.
// Each has somebody who plays it (rival): a character of the clan who isn't in it, nobody twice; their name, their picture and what they
// say as the match starts are their card's (shared/cpuDecks.js rivalProfile). The starters' are in "starter_rivals".
// Run by tools/import_forge.mjs after new cards; run it yourself after changing a starter (shared/clans.js):
//   node tools/make_cpu_decks.mjs           write it
//   node tools/make_cpu_decks.mjs --learn <folder>/one/game_cards.json   first take how the cards do from the Forge's fresh
//                                           games (build_forge.mjs writes that file), for new cards to be judged by more than their numbers
//   node tools/make_cpu_decks.mjs --check   fail if it's out of date (the tests)
//   node tools/make_cpu_decks.mjs --odds    how often each wins against the clans' starters, normal CPUs on both sides (half a minute)
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import { Worker, isMainThread, parentPort } from 'node:worker_threads';
import { CARD_CATALOG } from '../shared/cards.js';
import { NEUTRAL, pickableClans, starterRecipe, expand } from '../shared/clans.js';
import { BOSSES, prizeCardIds } from '../shared/turf.js';
import { rivalName } from '../shared/cpuDecks.js';

const FILE = new URL('../godot/data/cpu_decks.json', import.meta.url), ODDS = new URL('./card_odds.json', import.meta.url);
const SIZE = 40, DECKS = 24;   // a deck; how many each clan has
// As deck_maker.gd has them: characters of each Authority (the last: 7 and up), Hustles and Ambushes a deck wants, ATK + DEF usual for each Authority
const UNITS = [0, 11, 7, 6, 4, 2, 0, 1], EFFECTS = { hustle: 4, ambush: 5 }, FAIR = [0, 900, 1600, 2370, 2750, 3500, 4400, 6200];
const AGAIN = 4.5, NEUTRALS = 8, STRIVERS = 5;   // how much a card would lose for being in every deck so far (in half of them: half of it); at most this many Neutral cards, and different Strivers
const FRESH = 1;   // how much the newest card is ahead of the oldest
const STATUSES = ['burn', 'shock', 'poison', 'bleed', 'freeze', 'stasis', 'stun', 'blind', 'confuse', 'corrode', 'suppress', 'brittle', 'charm'];
const AWAKENS = { gutter: 'gutter', hustles: 'hustle', promoted: 'striver', chars: 'crowd', plunder: 'plunder', luck: 'luck', rescues: 'rescue' };

const card = (id) => CARD_CATALOG[id], num = (v) => Math.trunc(Number(v) || 0), clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const unit = (c) => c.cardType === 'gang_member', cost = (c) => clamp(num(c.authority), 0, 7);
const copies = (c) => (num(c.rarity) >= 4 || c.subtype === 'heavy' ? 1 : c.subtype === 'striver' ? 3 : 2);
const kind = (c) => (c.subtype === 'striver' ? 0 : c.subtype === 'heavy' ? 1 : unit(c) ? 2 : 3);
/** Every level a Striver promotes into, after it. */
const ups = (id) => { const out = []; for (let c = card(id); c?.promotesTo && card(c.promotesTo); c = card(c.promotesTo)) out.push(c.promotesTo); return out; };

/** A clan's (or Neutral's) cards that can go in a deck. */
function cardsOf(clan) {
    const prizes = prizeCardIds();
    return Object.values(CARD_CATALOG).filter(c => c.clan === clan && !c.token && c.cardType !== 'leader' && !prizes.has(c.id) && !(unit(c) && num(c.level) > 1))
        .sort((a, b) => kind(a) - kind(b) || num(a.authority) - num(b.authority) || a.id.localeCompare(b.id));
}

/** The clan's leaders, the starter's first: its CPU decks go round them, so each turns up (those won in Story Mode too: seen in front of a CPU first). */
const leadersOf = (clan, first) => [first, ...Object.values(CARD_CATALOG).filter(c => c.clan === clan && c.cardType === 'leader' && !c.token && c.id !== first).map(c => c.id).sort()];

/** What a card does that others ask for, and what it asks for itself: deck_maker.gd's tags(). */
const known = new Map();
function tags(c) {
    if (known.has(c.id)) return known.get(c.id);
    const gives = new Set(), wants = new Set();
    if (c.cardType === 'hustle') gives.add('hustle');
    if (unit(c) && num(c.authority) <= 2 && c.subtype !== 'heavy') gives.add('crowd');
    if (c.subtype === 'striver') gives.add('striver');
    for (const k of Object.keys(c.awakenCondition || {})) if (AWAKENS[k]) wants.add(AWAKENS[k]);
    for (const e of c.effects || []) {
        if (e.luck) gives.add('luck');
        if (STATUSES.includes(e.do)) gives.add('st:' + e.do).add('st:any');
        if (['mill_self', 'loot', 'discard_self'].includes(e.do) || e.cost === 'discard') gives.add('gutter');
        if (['token', 'call', 'revive'].includes(e.do)) gives.add('crowd');
        if (['down', 'plunder'].includes(e.do)) gives.add(e.do);
        if (['draw', 'search'].includes(e.do)) gives.add('hand');
        if (e.cost === 'sacrifice') gives.add('dead');
        if (['self_ko', 'ally_ko'].includes(e.when)) wants.add('dead');
        if (['recover', 'revive'].includes(e.do) || e.cost === 'exile_gutter' || e.per === 'gutter' || ['gutter', 'self_gutter'].includes(e.when)) wants.add('gutter');
        if (['hustle_played', 'dormant_hustle'].includes(e.when) || e.kind === 'hustle') wants.add('hustle');
        if (e.do === 'stand' || (e.when === 'ally_attacked' && ['attacked', 'attacker'].includes(e.target))) gives.add('rescue');   // (kept standing, or stood back up)
        if (['rescue', 'dormant_rescue'].includes(e.when) || e.per === 'rescues') wants.add('rescue');
        if (e.when === 'foe_burned') wants.add('st:burn');
        if (e.per === 'allies' || (e.do === 'buff' && ['allies', 'neighbors'].includes(e.target))) wants.add('crowd');
        if (e.per === 'hand') wants.add('hand');
        for (const x of [e.if, e.if2, e.only, e.per].map(v => String(v ?? ''))) {
            const asks = { gutter_ge: 'gutter', allies: 'crowd', hustles_ge: 'hustle', plundered_ge: 'plunder', rescued_ge: 'rescue', foe_downed: 'down', hand_ge: 'hand', foe_statused: 'st:any' }[x];
            const s = x.replace(/^foe_/, '').replace(/^vs_/, '');
            if (asks) wants.add(asks);
            else if (['burning', 'burned', 'st_burning', 'st_burned'].includes(s)) wants.add('st:burn');
            else if (s.startsWith('st_')) wants.add('st:' + s.slice(3));
        }
    }
    known.set(c.id, { gives: [...gives], wants: [...wants] });
    return known.get(c.id);
}

/** How the cards do in CPU games: card id -> how many more games in a hundred its side wins once it's drawn (--learn). */
function learn(file) {
    const [head, ...cards] = JSON.parse(readFileSync(file, 'utf8')), out = {};
    for (const c of cards) {
        if (!c.sim) continue;
        const usual = c.clan === NEUTRAL ? 0.5 : head.clans[c.clan].wins / head.clans[c.clan].games, [drawn, won] = c.sim;
        out[c.id] = Math.round(1000 * ((won + 150 * usual) / (drawn + 150) - usual)) / 10;   // (a card seen in few games counts for less)
    }
    writeFileSync(ODDS, JSON.stringify(out).replace(/,/g, ',\n') + '\n');
    console.log('How ' + Object.keys(out).length + ' cards do, from ' + head.games + ' CPU games: tools/card_odds.json');
}
const odds = () => (known.odds ??= existsSync(ODDS) ? JSON.parse(readFileSync(ODDS, 'utf8')) : {});
/** That, or for a card nobody has played out yet a guess by its ATK and DEF. */
const does = (c) => odds()[c.id] ?? (unit(c) ? 3 * clamp((num(c.attack) + num(c.defense) - FAIR[cost(c)]) / 1000, -1, 1) : 0);
/** How new it is, 0 to 1: a clan's cards are numbered as they're made. */
const last = {};
const fresh = (c) => {
    const no = (x) => num(/(\d+)$/.exec(x.id)?.[1]);
    last[c.clan] ??= Math.max(1, ...Object.values(CARD_CATALOG).filter(x => x.clan === c.clan).map(no));
    return no(c) / last[c.clan];
};
/** How good it is whatever the deck (the newer ones a little ahead: they're what players have seen the least of). */
const worth = (c, clan) => 0.3 * does(c) + FRESH * fresh(c) + (c.clan === clan ? 0.3 : 0) + (c.subtype === 'striver' ? 0.8 : 0);

/** One deck: what's dealt to it first (must), then the best for it of what has been in few decks. used: card id -> how many it has been in; made: how
 *  many the clan has so far. */
function build(clan, leader, must, pool, used, made) {
    const deck = new Map(), units = Array(8).fill(0), effects = { hustle: 0, ambush: 0 }, gives = {}, wants = {};
    let size = 0, neutral = 0, strivers = 0;
    const count = (c, times) => { const t = tags(c); for (const g of t.gives) gives[g] = (gives[g] || 0) + times; for (const w of t.wants) wants[w] = (wants[w] || 0) + times; };
    const put = (c) => {
        for (let k = Math.min(copies(c), SIZE - size); k > 0; k--) {
            deck.set(c.id, (deck.get(c.id) || 0) + 1);
            size++;
            if (c.clan === NEUTRAL) neutral++;
            if (unit(c)) units[cost(c)]++; else effects[c.cardType]++;
            count(c, 1);
        }
        if (c.subtype === 'striver') strivers++;
    };
    const room = (c) => {
        const want = unit(c) ? UNITS[cost(c)] : EFFECTS[c.cardType] || 0, got = unit(c) ? units[cost(c)] : effects[c.cardType] || 0, share = Math.max(want, 3);
        return got < want ? 0.9 * (want - got) / share : -(got - want + 1) / share - 0.3;
    };
    const fits = (c) => {
        const t = tags(c);
        return clamp(t.wants.reduce((n, w) => n + ((gives[w] || 0) >= 2 ? 0.07 * Math.min(6, gives[w]) : -0.35), 0) + t.gives.reduce((n, g) => n + 0.08 * Math.min(4, wants[g] || 0), 0), -0.6, 0.9);
    };
    count(card(leader), 3);
    for (const c of must) put(c);
    const value = new Map(pool.map(c => [c, worth(c, clan) - AGAIN * (used.get(c.id) || 0) / (c.clan === clan ? made + 2 : made / 2 + 2)]));   // (a Neutral card has every clan's decks to be in)
    while (size < SIZE) {
        let best = null, top = -Infinity;
        for (const c of pool) {
            if (deck.has(c.id) || (c.clan === NEUTRAL && neutral + copies(c) > NEUTRALS) || (c.subtype === 'striver' && strivers >= STRIVERS)) continue;
            const s = value.get(c) + room(c) + 0.6 * fits(c);
            if (s > top) { top = s; best = c; }
        }
        put(best);
    }
    const list = [...deck].sort((a, b) => kind(card(a[0])) - kind(card(b[0])) || num(card(a[0]).authority) - num(card(b[0]).authority) || a[0].localeCompare(b[0]));
    return { leader, deck: list, hideout: [...new Set(list.flatMap(([id]) => ups(id)))].map(id => [id, 3]) };
}

function everyDeck() {
    const clans = pickableClans().map(c => c.id), street = cardsOf(NEUTRAL), used = new Map(), out = Object.fromEntries(clans.map(id => [id, []]));
    // Every card is dealt to one deck to begin with, so all of them turn up: a clan's round its own decks, the Neutral ones round everybody's
    const hands = Object.fromEntries(clans.map(id => [id, Array.from({ length: DECKS }, () => [])]));
    // (to and fro, the best of each kind first: nobody's left with all the poor ones)
    const deal = (k) => (Math.floor(k / DECKS) % 2 ? DECKS - 1 - (k % DECKS) : k % DECKS);
    for (const id of clans) [...cardsOf(id)].sort((a, b) => kind(a) - kind(b) || does(b) - does(a) || a.id.localeCompare(b.id)).forEach((c, k) => hands[id][deal(k)].push(c));
    street.forEach((c, k) => hands[clans[k % clans.length]][Math.floor(k / clans.length) % DECKS].push(c));
    for (let i = 0; i < DECKS; i++) {
        for (const id of clans) {
            const leaders = leadersOf(id, starterRecipe(id).leader), d = build(id, leaders[(i + 1) % leaders.length], hands[id][i], [...cardsOf(id), ...street], used, i);
            for (const [x] of d.deck) used.set(x, (used.get(x) || 0) + 1);
            out[id].push(d);
        }
    }
    return out;
}

/** Is a card's line said by them, and not about them ("She slept for nine thousand years")? */
const speaks = (c) => !!c.flavourText && (!/\b(it|its|it's|he|he's|him|his|she|she's|her|hers)\b/i.test(c.flavourText) || /\b(I|I['’]\w+|my|mine)\b/.test(c.flavourText));

/** Who plays each of a clan's decks: characters with a face to show, a name that fits their plate and something to say, the rarest first
 *  (Story Mode's foes and the bosses are met there). */
function rivalsFor(decks) {
    const faces = JSON.parse(readFileSync(new URL('../godot/data/comic.json', import.meta.url), 'utf8')).faces;
    const cast = JSON.parse(readFileSync(new URL('../godot/data/story.json', import.meta.url), 'utf8')).cast;
    const met = new Set([...BOSSES.map(b => b.portrait), ...Object.values(cast).map(([id]) => id)]);
    const could = Object.fromEntries(Object.keys(decks).map(id => [id, cardsOf(id).filter(c => unit(c) && faces[c.id]?.length === 3 && !met.has(c.id) && rivalName(c).length <= 14 && speaks(c))
        .sort((a, b) => num(b.rarity) - num(a.rarity) || a.id.localeCompare(b.id))]));
    const names = new Set();
    const one = (id, d) => {
        const c = could[id].find(x => !names.has(rivalName(x)) && !d.deck.some(([y]) => y === x.id));
        if (!c) throw new Error(id + ': nobody left to play a deck');
        names.add(rivalName(c));
        return c.id;
    };
    const starters = Object.fromEntries(Object.keys(decks).map(id => [id, one(id, starterRecipe(id))]));
    for (const [id, l] of Object.entries(decks)) for (const d of l) d.rival = one(id, d);
    return starters;
}

/** How often this deck wins, in percent, against the clans' starters. */
async function wins(d, games) {
    const { DuelState, choose } = await import('../shared/duel/DuelAI.js'), clans = pickableClans().map(c => c.id);
    let won = 0;
    for (let g = 0; g < games; g++) {
        const foe = starterRecipe(clans[g % clans.length]);
        const st = new DuelState({ player: expand(d.deck), opponent: expand(foe.deck) }, { player: expand(d.hideout), opponent: expand(foe.hideout) },
            { player: d.leader, opponent: foe.leader }, g % (clans.length * 2) < clans.length ? 'player' : 'opponent', 700 + g * 31, {});
        st.start();
        for (let k = 0; k < 4000 && st.winner === ''; k++) {
            const side = st.pending?.side || st.active, a = choose(st, side, 'normal');
            if (!Object.keys(a).length || !st.doAction(side, a)) st.doAction(side, { kind: 'next' });
            st.takeEvents();
        }
        won += st.winner === 'player';
    }
    return Math.round(100 * won / games);
}

if (!isMainThread) {
    parentPort.on('message', async ([k, d]) => parentPort.postMessage([k, await wins(d, 60)]));
} else {
    if (process.argv.includes('--learn')) learn(process.argv[process.argv.indexOf('--learn') + 1]);
    const out = everyDeck(), starters = rivalsFor(out);
    for (const [clan, decks] of Object.entries(out)) {
        decks.forEach((d, i) => {
            const n = expand(d.deck).length;
            if (n !== SIZE || d.deck.some(([, k]) => k > 3)) { console.error(clan + ' ' + (i + 1) + ': ' + n + ' cards, or more than 3 of one'); process.exit(1); }
        });
    }
    const text = '{\n' + Object.entries(out).map(([id, l]) => '    ' + JSON.stringify(id) + ': [\n' + l.map(d => '        ' + JSON.stringify(d)).join(',\n') + '\n    ]').join(',\n') + ',\n    "starter_rivals": ' + JSON.stringify(starters) + '\n}\n';
    const all = Object.entries(out).flatMap(([c, l]) => l.map((d, i) => [c, i + 1, d]));
    if (process.argv.includes('--check')) {
        if (!existsSync(FILE) || readFileSync(FILE, 'utf8').replace(/\r\n/g, '\n') !== text) {
            console.error('godot/data/cpu_decks.json is out of date: run node tools/make_cpu_decks.mjs');
            process.exit(1);
        }
        console.log('CPU decks up to date (' + all.length + ' for ' + Object.keys(out).length + ' clans)');
    } else if (process.argv.includes('--odds')) {
        const won = [], todo = all.map((_, k) => k);
        await Promise.all(Array.from({ length: Math.min(all.length, Math.max(1, os.cpus().length - 2)) }, () => new Promise((done, fail) => {
            const w = new Worker(new URL(import.meta.url));
            const next = () => (todo.length ? w.postMessage([todo[0], all[todo.shift()][2]]) : w.terminate().then(done));
            w.on('message', ([k, n]) => { won[k] = n; next(); });
            w.on('error', fail);
            next();
        })));
        for (const id of Object.keys(out)) {
            const mine = won.filter((_, k) => all[k][0] === id);
            console.log(id.padEnd(12), 'about', String(Math.round(mine.reduce((a, b) => a + b, 0) / mine.length)) + '%:', mine.join(' '));
        }
    } else {
        writeFileSync(FILE, text);
        console.log('Wrote ' + all.length + ' CPU decks to godot/data/cpu_decks.json');
    }
}
