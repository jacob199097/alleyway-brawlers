// Story Mode: six campaigns (one a clan) of five chapters, played alone against the CPU or with a friend. The
// story, its fights and what they pay are in godot/data/story.json (the game reads the same file); this turns a
// chapter into the "boss" the matches already know how to run: alone on the 1v1 board
// (backend/socket/onlineMatch.js, soloRules), together as Turf Defense does (backend/socket/coopMatch.js, turfRules).
// Progress and rewards: backend/economy/story.js.

import fs from 'fs';
import { CARD_CATALOG } from './cards.js';
import { clanList, starterRecipe } from './clans.js';
import { cpuSetup } from './duel/DuelAI.js';

export const STORY = JSON.parse(fs.readFileSync(new URL('../godot/data/story.json', import.meta.url), 'utf8'));
// (a campaign needs its clan and every foe's clan to have a starter deck)
export const CAMPAIGNS = STORY.campaigns.filter(c => [c.clan, ...c.chapters.map(x => x.foe.clan)].every(id => starterRecipe(id)));
const PREFIX = 'story-';

export const findCampaign = (clan) => CAMPAIGNS.find(c => c.clan === clan) || null;
export const findChapter = (clan, n) => findCampaign(clan)?.chapters[Number(n) - 1] || null;
export const isStory = (id) => typeof id === 'string' && id.startsWith(PREFIX);
export const storyId = (clan) => PREFIX + clan;

/** A chapter as a boss with one level (shared/turf.js's shape), or null. mode: 'solo' | 'coop'. */
export function chapterFight(clan, n, mode = 'solo') {
    const c = findCampaign(clan), ch = findChapter(clan, n);
    if (!ch || !Number.isInteger(Number(n))) return null;
    const [card, castName] = STORY.cast[ch.foe.who];
    const tier = STORY.tiers[mode][Number(n) - 1];
    const lv = {
        level: Number(n), name: ch.title, ...tier, ...(ch[mode] || {}),
        phases: ch.phases || [],
    };
    // (two players: more Morale, so its phases come at the same share of it, and what hits a player hits each)
    if (mode === 'coop') {
        const solo = { ...STORY.tiers.solo[Number(n) - 1], ...(ch.solo || {}) }.morale;
        lv.phases = lv.phases.map(p => ({ ...p, below: Math.round(p.below * lv.morale / solo / 100) * 100,
            fx: p.fx.map(e => (['damage', 'drain', 'discard', 'plunder'].includes(e.do) && !e.target ? { ...e, each_foe: true } : e)) }));
    }
    const boss = {
        id: storyId(clan), story: clan, chapter: Number(n), clan: ch.foe.clan, arena: ch.arena,
        name: ch.foe.name || CARD_CATALOG[card]?.name || castName, short: castName, title: ch.foe.title || '',
        color: clanList().find(x => x.id === (CARD_CATALOG[card]?.clan || ch.foe.clan))?.color || '#ff4da0',
        portrait: card, lines: { intro: [], ...(ch.lines || {}) }, levels: [lv],
    };
    return { boss, lv, campaign: c, chapter: ch };
}

/** The 1v1 rules for a chapter played alone: the foe is the opponent. */
export function soloRules(boss, lv) {
    return {
        morale: { opponent: lv.morale },
        ...(lv.influence ? { leader_influence: { opponent: lv.influence } } : {}),
        boss: { seat: 'opponent', name: boss.name, draw: lv.draw || 0, authority: lv.authority || 0, phases: lv.phases || [] },
    };
}

/** The deck lent for a campaign: its clan's starter. No veterans, records or mastery come from it (no deckId). */
export function storyDeck(clan) {
    const { deck, hideout, leader } = cpuSetup(clan);
    return { deck: deck.map(id => ({ id })), hideout: hideout.map(id => ({ id })), leader, lent: true };
}
