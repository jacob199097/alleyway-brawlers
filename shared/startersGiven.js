/**
 * Every starter deck ever given out, by its fingerprint (starters_given.json; tools/make_starters.mjs adds today's), so the server
 * can tell a starter a player has never changed from one they've made their own (backend/economy/starters.js).
 */
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const sum = (text) => createHash('sha1').update(text).digest('hex').slice(0, 12);
const listed = (pairs) => pairs.filter(([, n]) => n > 0).map(([id, n]) => `${id}x${n}`).sort().join(' ');

/** Which cards, how many of each ([[id, copies], ...], in any order). */
export const deckMark = (pairs) => sum(listed(pairs));

/** The whole starter: its deck, its Hideout and its leader (shared/clans.js starterRecipe). */
export const starterVersion = (r) => sum([r.leader, listed(r.deck), listed(r.hideout)].join('|'));

export const GIVEN_FILE = new URL('./starters_given.json', import.meta.url);

/** {clan: [deckMark, ...]}, the oldest first. */
export const readGiven = () => JSON.parse(readFileSync(GIVEN_FILE, 'utf8'));
