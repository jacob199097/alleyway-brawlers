// The story as it's written (godot/data/story.json; how its missions work: shared/story.js), and the cards each campaign gives:
// its "prize", for finishing it, and its "leaders", one for each of its two endings. Like the Turf Defense bosses' prizes
// (shared/turf.js), they're never in packs, never crafted, scrapped or sold: the campaign is the only way to get them, but for the
// few leaders packs have too ("also_in_packs"). (Apart from story.js because turf.js asks for these.)

import fs from 'fs';
import { CARD_CATALOG } from './cards.js';

export const STORY = JSON.parse(fs.readFileSync(new URL('../godot/data/story.json', import.meta.url), 'utf8'));

/** The card a clan's campaign gives, or null (none set, or it isn't in the game yet). */
export function storyPrize(clan) {
    const id = STORY.campaigns.find(c => c.clan === clan)?.prize;
    return id && CARD_CATALOG[id] ? id : null;
}

/** The leader an ending of a clan's campaign gives, or null (none set, or it isn't in the game yet). */
export function storyLeader(clan, ending) {
    const all = STORY.campaigns.find(c => c.clan === clan)?.leaders || {}, id = Object.hasOwn(all, ending) ? all[ending] : null;
    return id && CARD_CATALOG[id] ? id : null;
}

const inPacks = new Set(STORY.also_in_packs || []);

/** The campaign that's the only way to get a card (its prize, or the leader of one of its endings), or null. */
export const campaignOf = (id) => CARD_CATALOG[id] && !inPacks.has(id)
    && STORY.campaigns.find(c => c.prize === id || Object.values(c.leaders || {}).includes(id)) || null;

/** Every card only a campaign gives: the prizes, and the endings' leaders. */
export const storyPrizeCardIds = () => new Set(STORY.campaigns.flatMap(c => [c.prize, ...Object.values(c.leaders || {})]).filter(campaignOf));
