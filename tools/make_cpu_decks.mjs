// Writes godot/data/cpu_decks.json: the decks CPU opponents play besides their clan's starter (1v1, the turf map's local
// gangs, a free-for-all's empty seats, crew battles' street gangs, and the game by itself with no server). Between them a
// clan's decks hold every one of its cards that can go in a deck, and all the decks together every Neutral card, so a new
// card turns up against CPUs as soon as it's in the game. Run by tools/import_forge.mjs after new cards; run it yourself after changing a starter (shared/clans.js):
//   node tools/make_cpu_decks.mjs           write it
//   node tools/make_cpu_decks.mjs --check   fail if it's out of date (the tests)
//   node tools/make_cpu_decks.mjs --odds    how often each wins against the clans' starters, normal CPUs on both sides (a minute)
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { CARD_CATALOG } from '../shared/cards.js';
import { NEUTRAL, pickableClans, starterRecipe, expand } from '../shared/clans.js';
import { prizeCardIds } from '../shared/turf.js';

const FILE = new URL('../godot/data/cpu_decks.json', import.meta.url);
const SIZE = 40, OWN = 17, HEAVIES = 4, EFFECTS = 11;   // a deck; how many of its cards aren't the starter's; at most this many Heavies, Hustles and Ambushes
const card = (id) => CARD_CATALOG[id], num = (v) => Math.trunc(Number(v) || 0);
const copies = (c) => (num(c.rarity) >= 4 || c.subtype === 'heavy' ? 1 : 2);
const unit = (c) => c.cardType === 'gang_member';
const kind = (c) => (c.subtype === 'striver' ? 0 : c.subtype === 'heavy' ? 1 : unit(c) ? 2 : 3);
/** Every level a Striver promotes into, after it. */
const ups = (id) => { const out = []; for (let c = card(id); c?.promotesTo && card(c.promotesTo); c = card(c.promotesTo)) out.push(c.promotesTo); return out; };

/** A clan's (or Neutral's) cards that can go in a deck and aren't in `has`, each kind in turn and by cost. */
function cardsOf(clan, has) {
    const prizes = prizeCardIds();
    return Object.values(CARD_CATALOG).filter(c => c.clan === clan && !c.token && c.cardType !== 'leader' && !prizes.has(c.id)
        && !(unit(c) && num(c.level) > 1) && !has.has(c.id))
        .sort((a, b) => kind(a) - kind(b) || num(a.authority) - num(b.authority) || a.id.localeCompare(b.id));
}

/** The clan's leaders, the starter's first: its CPU decks go round them, so each turns up (those won in Story Mode too: seen in front of a CPU first). */
const leadersOf = (clan, first) => [first, ...Object.values(CARD_CATALOG).filter(c => c.clan === clan && c.cardType === 'leader' && !c.token && c.id !== first).map(c => c.id).sort()];

/** How many decks a clan has: enough to hold every card its starter hasn't got. */
const decksFor = (clan) => {
    const n = cardsOf(clan, new Map(starterRecipe(clan).deck)).reduce((t, c) => t + copies(c), 0);
    return n ? Math.max(2, Math.ceil(n / OWN)) : 0;
};

/** `street`: the Neutral cards each of its decks gets (a list per deck). */
function decksOf(clan, street) {
    const starter = starterRecipe(clan), leaders = leadersOf(clan, starter.leader), rest = cardsOf(clan, new Map(starter.deck));
    if (!rest.length) return [];
    // The cards the starter hasn't got, dealt round the table, so every deck gets some of each kind
    const slots = (c) => copies(c), hands = Array.from({ length: decksFor(clan) }, () => []);
    const held = (h) => h.reduce((n, c) => n + slots(c), 0);
    for (const c of rest) {   // (to whoever has the fewest of its kind, then the fewest cards)
        const same = (h) => h.filter(x => kind(x) === kind(c)).reduce((n, x) => n + slots(x), 0);
        hands.map((h, i) => [h, i]).sort((a, b) => same(a[0]) - same(b[0]) || held(a[0]) - held(b[0]) || a[1] - b[1])[0][0].push(c);
    }
    // ...and the rest of each deck from the starter: its Strivers, then its characters from the cheapest, then its effects,
    // up to how many of each a deck wants
    const theirs = starter.deck.map(([id, n]) => [card(id), n]);
    const order = [...theirs].sort((a, b) => kind(a[0]) - kind(b[0]) || num(a[0].authority) - num(b[0].authority) || a[0].id.localeCompare(b[0].id));
    return hands.map((h, i) => {
        const deck = new Map([...h, ...(street[i] || [])].map(c => [c.id, copies(c)]));
        const count = (test) => [...deck].reduce((n, [id, k]) => n + (test(card(id)) ? k : 0), 0);
        const size = () => count(() => true);
        const take = (list, test, limit) => {   // (one copy of each at a time, so a full deck still has all of them)
            for (let round = 1; round <= 3; round++) {
                for (const [c, n] of list) if (n >= round && (deck.get(c.id) || 0) < 3 && test(c) && size() < SIZE && count(test) < limit) deck.set(c.id, (deck.get(c.id) || 0) + 1);
            }
        };
        take(order, c => c.subtype === 'striver', SIZE);
        take(order, c => !unit(c), EFFECTS);
        take(order, c => c.subtype === 'heavy', HEAVIES);
        take(order, c => unit(c) && c.subtype !== 'striver' && c.subtype !== 'heavy', SIZE);
        take(order, () => true, SIZE);
        const list = [...deck].sort((a, b) => kind(card(a[0])) - kind(card(b[0])) || num(card(a[0]).authority) - num(card(b[0]).authority) || a[0].localeCompare(b[0]));
        return { leader: leaders[(i + 1) % leaders.length], deck: list, hideout: [...new Set(list.flatMap(([id]) => ups(id)))].map(id => [id, 3]) };
    });
}

// The Neutral cards, dealt round every clan's decks, a few in each
const seats = pickableClans().flatMap(({ id }) => Array.from({ length: decksFor(id) }, (_, i) => ({ id, i, cards: [] })));
cardsOf(NEUTRAL, new Map()).forEach((c, k) => { if (seats.length) seats[k % seats.length].cards.push(c); });
const out = Object.fromEntries(pickableClans().map(({ id }) => [id, decksOf(id, seats.filter(s => s.id === id).map(s => s.cards))]));
for (const [clan, decks] of Object.entries(out)) {
    decks.forEach((d, i) => {
        const n = expand(d.deck).length;
        if (n !== SIZE || d.deck.some(([, k]) => k > 3)) { console.error(`${clan} ${i + 1}: ${n} cards, or more than 3 of one`); process.exit(1); }
    });
}
const text = `{\n${Object.entries(out).map(([id, l]) => `    ${JSON.stringify(id)}: [\n${l.map(d => `        ${JSON.stringify(d)}`).join(',\n')}\n    ]`).join(',\n')}\n}\n`;
if (process.argv.includes('--check')) {
    if (!existsSync(FILE) || readFileSync(FILE, 'utf8').replace(/\r\n/g, '\n') !== text) {
        console.error('godot/data/cpu_decks.json is out of date: run node tools/make_cpu_decks.mjs');
        process.exit(1);
    }
    console.log(`CPU decks up to date (${Object.values(out).flat().length} for ${Object.keys(out).length} clans)`);
} else if (process.argv.includes('--odds')) {
    const { DuelState, choose } = await import('../shared/duel/DuelAI.js');
    const clans = Object.keys(out), all = clans.flatMap(c => out[c].map((d, i) => [`${c} ${i + 1}`, d]));
    for (const [name, d] of all) {
        let won = 0;
        const games = 60;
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
        console.log(name.padEnd(16), `${Math.round(100 * won / games)}%`);
    }
} else {
    writeFileSync(FILE, text);
    console.log(`Wrote ${Object.values(out).flat().length} CPU decks to godot/data/cpu_decks.json`);
}
