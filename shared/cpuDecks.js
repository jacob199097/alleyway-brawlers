// The decks the server's CPU opponents play (1v1, the turf map's local gangs, a free-for-all's empty seats, crew battles' street
// gangs): their clan's starter (shared/clans.js) or one of its two dozen others, godot/data/cpu_decks.json, which between them hold
// every card of the clan that can go in a deck (written by tools/make_cpu_decks.mjs; the game by itself reads the same file). They're
// dealt like a shuffled pack: none comes again until the clan's others have. Bosses and Story Mode's foes have set decks of
// their own (turf.js, story.js).
import fs from 'node:fs';
import { CARD_CATALOG } from './cards.js';
import { expand, pickableClans } from './clans.js';
import { cpuSetup } from './duel/DuelAI.js';

const FILE = new URL('../godot/data/cpu_decks.json', import.meta.url);
const DECKS = fs.existsSync(FILE) ? JSON.parse(fs.readFileSync(FILE, 'utf8')) : {};

/** A clan's decks besides its starter: [{deck, hideout, leader, clan}] (one with a card that's gone from the game is left out). */
export function otherDecks(clan) {
    return (DECKS[clan] || []).filter(d => CARD_CATALOG[d.leader] && [...d.deck, ...d.hideout].every(([id]) => CARD_CATALOG[id]))
        .map(d => ({ deck: expand(d.deck), hideout: expand(d.hideout), leader: d.leader, clan }));
}

const packs = new Map();   // clan -> which of its decks are still to come, in no order

/** A deck for a CPU of this clan ('': the clan cpuSetup picks): any of those that haven't been out since the last time round. */
export function cpuDeck(clan = '', rand = Math.random) {
    const starter = cpuSetup(clan), all = [starter, ...(starter.clan ? otherDecks(starter.clan) : [])];
    if (!packs.get(starter.clan)?.length) packs.set(starter.clan, all.map((_, i) => i));
    const pack = packs.get(starter.clan);
    return all[pack.splice(Math.floor(rand() * pack.length), 1)[0]] || starter;
}

/** This many clans for CPUs that play each other, no two the same while there are enough. */
export function cpuClans(n, rand = Math.random) {
    const out = [];
    for (let left = []; out.length < n;) {
        if (!left.length) left = pickableClans().map(c => c.id);
        if (!left.length) return Array(n).fill('');
        out.push(left.splice(Math.floor(rand() * left.length), 1)[0]);
    }
    return out;
}
