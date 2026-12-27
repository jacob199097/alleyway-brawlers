// The decks the server's CPU opponents play (1v1, the turf map's local gangs, a free-for-all's empty seats, crew battles' street
// gangs): their clan's starter (shared/clans.js) or one of its others, godot/data/cpu_decks.json, which between them hold every
// card of the clan that can go in a deck (written by tools/make_cpu_decks.mjs; the game by itself reads the same file). Bosses and
// Story Mode's foes have decks of their own (turf.js, story.js).
import fs from 'node:fs';
import { CARD_CATALOG } from './cards.js';
import { expand } from './clans.js';
import { cpuSetup } from './duel/DuelAI.js';

const FILE = new URL('../godot/data/cpu_decks.json', import.meta.url);
const DECKS = fs.existsSync(FILE) ? JSON.parse(fs.readFileSync(FILE, 'utf8')) : {};

/** A clan's decks besides its starter: [{deck, hideout, leader, clan}] (one with a card that's gone from the game is left out). */
export function otherDecks(clan) {
    return (DECKS[clan] || []).filter(d => CARD_CATALOG[d.leader] && [...d.deck, ...d.hideout].every(([id]) => CARD_CATALOG[id]))
        .map(d => ({ deck: expand(d.deck), hideout: expand(d.hideout), leader: d.leader, clan }));
}

/** A deck for a CPU of this clan ('': the clan cpuSetup picks), any of them as likely. */
export function cpuDeck(clan = '', rand = Math.random) {
    const starter = cpuSetup(clan), others = starter.clan ? otherDecks(starter.clan) : [];
    return [starter, ...others][Math.floor(rand() * (1 + others.length))];
}
