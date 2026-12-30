// The story as it's written (godot/data/story.json; how its missions work: shared/story.js), and the card each campaign gives
// a player who finishes it: its "prize" there. Like the Turf Defense bosses' prizes (shared/turf.js), it's never in packs, never
// crafted, scrapped or sold: finishing the campaign is the only way to get it. (Apart from story.js because turf.js asks for these.)

import fs from 'fs';
import { CARD_CATALOG } from './cards.js';

export const STORY = JSON.parse(fs.readFileSync(new URL('../godot/data/story.json', import.meta.url), 'utf8'));

/** The card a clan's campaign gives, or null (none set, or it isn't in the game yet). */
export function storyPrize(clan) {
    const id = STORY.campaigns.find(c => c.clan === clan)?.prize;
    return id && CARD_CATALOG[id] ? id : null;
}

/** The campaign a card is the prize of, or null. */
export const campaignOf = (id) => STORY.campaigns.find(c => c.prize === id && CARD_CATALOG[id]) || null;

/** Every campaign's prize card. */
export const storyPrizeCardIds = () => new Set(STORY.campaigns.map(c => storyPrize(c.clan)).filter(Boolean));
