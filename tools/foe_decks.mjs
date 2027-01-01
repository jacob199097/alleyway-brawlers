// Puts newer cards into the set decks of Story Mode's foes (godot/data/story.json "decks") and of Turf Defense's bosses (bosses.json, a deck a
// level), each where it suits: like for like (a Striver for a Striver, about the same Authority and strength), and by what the deck is about,
// read from its cards' effects and words and from its "style". A foe's own card, those they have a line about, those the style speaks of and
// the ones their deck does best with always stay. For when new cards have come out:
//   node tools/foe_decks.mjs --since <git commit>            say what it would change (new: every card that commit hadn't got)
//   node tools/foe_decks.mjs --since <git commit> --write    change godot/data/story.json
//   ... --bosses                 Turf Defense's bosses instead (godot/data/bosses.json; each level by itself: archon:1)
//   ... --share 40 --more 50     how much of a deck should be new cards, in percent, and of what it brings only against two (more)
//   ... --only vael,rex --mix 3  only these foes' decks, and another choice of cards that suit about as well (a number: which)
// Then play the fights out again (tools/foe_odds.mjs): a foe with other cards is stronger or weaker than it was.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { CARD_CATALOG } from '../shared/cards.js';
import { NEUTRAL } from '../shared/clans.js';
import { prizeCardIds } from '../shared/turf.js';

const args = process.argv.slice(2), opt = (name, or) => (args.includes(name) ? args[args.indexOf(name) + 1] : or);
const since = opt('--since', '');
if (!/^[\w.~^-]+$/.test(since)) { console.error('usage: node tools/foe_decks.mjs --since <git commit> [--bosses] [--write] [--share 40] [--more 50]'); process.exit(2); }
const SHARE = Number(opt('--share', 40)) / 100, MORE = Number(opt('--more', 50)) / 100;
const only = opt('--only', '').split(',').filter(Boolean), mix = Number(opt('--mix', 0));
const chance = (text) => { let h = 2166136261 ^ mix; for (const c of text) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 15; return ((Math.imul(h, 2246822519) >>> 8) & 0xffff) / 0xffff; };
const BOSSES = args.includes('--bosses'), FILE = new URL(BOSSES ? '../godot/data/bosses.json' : '../godot/data/story.json', import.meta.url), raw = readFileSync(FILE, 'utf8'), data = JSON.parse(raw);
const git = (path) => execFileSync('git', ['show', `${since}:${path}`], { cwd: new URL('..', import.meta.url), maxBuffer: 1e9 }).toString();
const before = new Set([...(git('shared/cards_forge.js') + git('shared/cards.js')).matchAll(/card_[a-z]+_\d+/g)].map(m => m[0]));
const odds = JSON.parse(readFileSync(new URL('./card_odds.json', import.meta.url), 'utf8'));

const does = (id) => odds[id] ?? 0, BEST = 5;   // how many more games in a hundred a card wins; from here on it's what makes a deck go: it stays, and none so much better comes in
const card = (id) => CARD_CATALOG[id], num = (v) => Number(v) || 0, unit = (c) => c.cardType === 'gang_member';
const kind = (c) => (!unit(c) ? c.cardType : ['striver', 'heavy'].includes(c.subtype) ? c.subtype : 'brawler');
const most = (c) => (num(c.rarity) >= 4 || c.subtype === 'heavy' ? 1 : c.subtype === 'striver' ? 3 : 2);
const line = (id) => { const out = []; for (let c = card(id); c && !out.includes(c); c = card(c.promotesTo)) out.push(c); return out; };

/** What a card (and every level it goes up to) does, in words: its effects' parts and the keywords on it. */
const known = new Map();
function words(id) {
    if (!known.has(id)) {
        const out = new Set();
        for (const c of line(id)) {
            for (const e of c.effects || []) {
                if (e.do && e.do !== 'promote') out.add('do:' + e.do).add('do:' + e.do + '>' + (e.target || ''));
                if (e.when && e.when !== 'passive') out.add('on:' + e.when);
                for (const k of ['if', 'if2', 'only', 'per', 'cost']) if (e[k]) out.add(k + ':' + e[k]);
            }
            for (const [w] of String(c.effectText || '').matchAll(/\b[A-Z]{4,}\b/g)) if (w !== 'PROMOTE') out.add(w);
        }
        known.set(id, out);
    }
    return known.get(id);
}
const everyone = Object.values(CARD_CATALOG).filter(c => !c.token), seen = {};
for (const c of everyone) for (const w of words(c.id)) seen[w] = (seen[w] || 0) + 1;
const rare = (w) => Math.log(everyone.length / (seen[w] || everyone.length));   // (a word few cards have says more)
const alike = (a, b) => {   // (two bags of words, each with how much they count)
    let both = 0, x = 0, y = 0;
    for (const [w, n] of a) { x += n * n; both += n * (b.get(w) || 0); }
    for (const n of b.values()) y += n * n;
    return x && y ? both / Math.sqrt(x * y) : 0;
};
const bag = (id) => new Map([...words(id)].map(w => [w, rare(w)]));
const about = (cards, style) => {   // what a whole deck is about
    const out = new Map();
    for (const [id, n] of cards) for (const w of words(id)) out.set(w, (out.get(w) || 0) + rare(w) * Math.sqrt(n));
    for (const [w] of style.matchAll(/\b[A-Z]{4,}\b/g)) out.set(w, (out.get(w) || 0) + 6 * rare(w));
    return out;
};

/** Every set deck in the file: whose, the clan, the cards that are theirs (own), and the deck itself (d: style, deck, more). */
const fights = BOSSES ? [] : data.campaigns.flatMap(c => c.chapters);
const sets = BOSSES
    ? data.bosses.flatMap(b => b.levels.map(d => ({ who: `${b.id}:${d.level}`, clan: b.clan, own: [b.portrait, b.leader, b.prize, ...Object.keys(b.lines?.chat?.cards || {})], d })))
    : Object.entries(data.decks).map(([who, d]) => {
        const mine = fights.filter(ch => (ch.foe.deck || ch.foe.who) === who);
        return { who, clan: mine[0].foe.clan, own: mine.flatMap(ch => [data.cast[ch.foe.who][0], ...Object.keys(ch.lines?.chat?.cards || {})]), d };
    });
/** The cards of a deck its style speaks of by name ("Mick's truck", "the hearse"). */
const plain = (text) => new Set((String(text).toLowerCase().replace(/['’]s?\b/g, '').match(/[a-zà-ÿ0-9-]{4,}/g) || []).map(w => w.replace(/s$/, '')));
const spoken = ({ d }) => { const said = plain(d.style); return d.deck.map(([id]) => id).filter(id => line(id).some(c => [...plain(c.name)].some(w => said.has(w)))); };
const prizes = prizeCardIds(), inDecks = {};
for (const { d } of sets) for (const [id] of [...d.deck, ...(d.more || [])]) inDecks[id] = (inDecks[id] || 0) + 1;
const fresh = everyone.filter(c => !before.has(c.id) && c.cardType !== 'leader' && !prizes.has(c.id) && !(unit(c) && num(c.level) > 1));
const name = (id) => `${card(id).name.split(',')[0]} (${kind(card(id))[0]}${num(card(id).authority)})`;
const share = (cards) => cards.reduce((n, [id, k]) => n + (before.has(id) ? 0 : k), 0) / cards.reduce((n, [, k]) => n + k, 0);

for (const set of sets) {
    const { who, clan, own, d } = set;
    if (only.length && !only.includes(who)) continue;
    const stays = new Set([...own, ...spoken(set)].flatMap(id => everyone.filter(c => line(c.id).some(x => x.id === id)).map(c => c.id)));
    const theme = about([...d.deck, ...(d.more || [])], d.style), fits = (id) => alike(bag(id), theme), swaps = [], keeps = (cards) => cards.reduce((n, [id, k]) => n + k * fits(id), 0) / cards.reduce((n, [, k]) => n + k, 0), all = () => [...d.deck, ...(d.more || [])], style = keeps(all()), was = [share(d.deck), d.more ? share(d.more) : 0];
    for (const [part, want] of [['deck', SHARE], ['more', MORE]]) {
        const cards = d[part];
        while (cards && share(cards) < want) {
            const held = (id) => [...d.deck, ...(d.more || [])].reduce((n, [x, k]) => n + (x === id ? k : 0), 0);
            let best = null, top = -Infinity;
            for (const row of cards) {
                const [old, k] = row, o = card(old);
                if (!before.has(old) || stays.has(old) || does(old) >= BEST) continue;
                for (const n of fresh) {
                    if (n.clan !== clan && n.clan !== NEUTRAL || kind(n) !== kind(o) || held(n.id)) continue;
                    const far = Math.abs(num(n.authority) - num(o.authority));
                    if (far > (kind(n) === 'heavy' ? 2 : 1) || does(n.id) - does(old) > BEST) continue;
                    const s = 2.4 * fits(n.id) - 1.6 * fits(old) + 0.6 * alike(bag(n.id), bag(old)) - 0.2 * far
                        - 0.15 * Math.abs(num(n.attack) + num(n.defense) - num(o.attack) - num(o.defense)) / 1000
                        - 0.05 * Math.abs(does(n.id) - does(old)) - 0.16 * (inDecks[n.id] || 0) + (n.clan === clan ? 0.05 : 0) + (k > most(n) ? -0.1 : 0) + (mix ? 0.5 * chance(old + n.id) : 0);
                    if (s > top) { top = s; best = [row, n]; }
                }
            }
            if (!best) break;
            const [row, n] = best, k = Math.min(row[1], most(n));
            cards.splice(cards.indexOf(row) + 1, 0, [n.id, k]);
            row[1] -= k;
            if (!row[1]) cards.splice(cards.indexOf(row), 1);
            inDecks[n.id] = (inDecks[n.id] || 0) + 1;
            swaps.push(`${part === 'more' ? '+' : ' '} ${name(row[0])} -> ${k} ${name(n.id)}: ${(card(n.id).effectText || '').replace(/\s+/g, ' ').slice(0, 110)}`);
        }
    }
    console.log(`\n${who} (${clan}) ${d.style}\n  new cards ${Math.round(100 * was[0])}% -> ${Math.round(100 * share(d.deck))}%${d.more ? `, with a partner's ${Math.round(100 * was[1])}% -> ${Math.round(100 * share(d.more))}%` : ''}; as much about its style as it was: ${Math.round(100 * keeps(all()) / style)}%`);
    if (args.includes('--list')) console.log(swaps.map(s => '  ' + s).join('\n'));
}
const used = new Set(sets.flatMap(({ d }) => [...d.deck, ...(d.more || [])].map(([id]) => id)));
console.log(`\nNew cards in the ${BOSSES ? 'bosses\' decks' : 'campaigns'}: ${fresh.filter(c => used.has(c.id)).length} of ${fresh.length}; the one in most decks is in ${Math.max(...fresh.map(c => inDecks[c.id] || 0))}`);
if (args.includes('--write')) {
    // (only the decks' own lines change: the file is laid out by hand)
    let text = raw, level = -1;
    for (const { who, d } of sets) {
        level = BOSSES ? text.indexOf('"level":', level + 1) : text.indexOf(`"${who}": {`, text.indexOf('"decks": {'));
        for (const part of ['deck', 'more']) {
            if (!d[part]) continue;
            const from = text.indexOf('[', text.indexOf(`"${part}"`, level));
            let to = from, depth = 0;
            do depth += text[to] === '[' ? 1 : text[to] === ']' ? -1 : 0; while (to++ >= 0 && depth);
            text = text.slice(0, from) + `[${d[part].map(([id, k]) => `["${id}", ${k}]`).join(', ')}]` + text.slice(to);
        }
    }
    if (JSON.stringify(JSON.parse(text)) !== JSON.stringify(data)) throw new Error('Something else would change.');
    writeFileSync(FILE, text);
    console.log('Written. Now play them out: node tools/foe_odds.mjs' + (BOSSES ? ' 200 turf' : ''));
}
