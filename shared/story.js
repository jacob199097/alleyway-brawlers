// Story Mode: six campaigns (one a clan) of eight missions, played alone against the CPU or with a friend. One time
// through is five of them: the questions between them pick the road, and the end has two ways to go. The story, its
// fights and what they pay are in godot/data/story.json (the game reads the same file); this says which missions are
// open, which way a player went and how much of it they've seen, and turns a mission (its number is called "chapter"
// here, "level" in co-op) into the "boss" the matches already know how to run: alone on the 1v1 board
// (backend/socket/onlineMatch.js, soloRules), together as Turf Defense does (backend/socket/coopMatch.js, turfRules).
// Progress and rewards: backend/economy/story.js.

import fs from 'fs';
import { CARD_CATALOG } from './cards.js';
import { clanList, starterRecipe } from './clans.js';
import { cpuSetup } from './duel/DuelAI.js';
import { twistRules } from './turf.js';

export const STORY = JSON.parse(fs.readFileSync(new URL('../godot/data/story.json', import.meta.url), 'utf8'));
// (a campaign needs its clan and every foe's clan to have a starter deck)
export const CAMPAIGNS = STORY.campaigns.filter(c => [c.clan, ...c.chapters.map(x => x.foe.clan)].every(id => starterRecipe(id)));
const PREFIX = 'story-';

export const findCampaign = (clan) => CAMPAIGNS.find(c => c.clan === clan) || null;
export const findChapter = (clan, n) => findCampaign(clan)?.chapters[Number(n) - 1] || null;
export const STEPS = STORY.rewards.length;   // how many missions one time through is
export const stepOf = (clan, n) => findChapter(clan, n)?.step || 0;
export const isLast = (clan, n) => stepOf(clan, n) === STEPS;

/** Whether a mission is open: the first always, the others once they or any mission leading to them is cleared (a Set). */
export function isOpen(clan, n, cleared) {
    const from = findChapter(clan, n)?.from;
    return !!from && (!from.length || cleared.has(Number(n)) || from.some(p => cleared.has(p)));
}

/** The missions a mission leads to. */
export const leadsTo = (clan, n) => (findCampaign(clan)?.chapters || []).map((_, i) => i + 1).filter(k => findChapter(clan, k).from.includes(Number(n)));

/** The way to mission n (it's the last one in it): the way the player has come so far, turned off to it, else
 *  through missions they've cleared (someone who joined a friend part-way starts there). */
export function wayTo(clan, n, path = [], cleared = new Set()) {
    const from = findChapter(clan, n)?.from || [];
    if (!from.length) return [n];
    const came = path.findLastIndex(p => from.includes(p));
    if (came >= 0) return [...path.slice(0, came + 1), n];
    const via = from.find(p => cleared.has(p));
    return via ? [...wayTo(clan, via, path, cleared), n] : [n];
}

/** How much of a campaign is done, 0-100: every mission cleared and every ending seen counts the same. */
export function percent(clan, cleared, endings) {
    const c = findCampaign(clan), ends = Object.keys(c.endings);
    const got = c.chapters.filter((_, i) => cleared.has(i + 1)).length + ends.filter(e => endings.has(e)).length;
    return Math.floor(100 * got / (c.chapters.length + ends.length));
}

/** What a mission's closing question offers: { go: [missions], ending: [ids] }. */
export function choices(clan, n) {
    const options = (findChapter(clan, n)?.after || []).flatMap(x => (typeof x === 'object' && x.options) || []);
    return { go: options.map(o => o.go).filter(Boolean), ending: options.map(o => o.ending).filter(Boolean) };
}
export const isStory = (id) => typeof id === 'string' && id.startsWith(PREFIX);
export const storyId = (clan) => PREFIX + clan;

/** A chapter as a boss with one level (shared/turf.js's shape), or null. mode: 'solo' | 'coop'. */
export function chapterFight(clan, n, mode = 'solo') {
    const c = findCampaign(clan), ch = findChapter(clan, n);
    if (!ch || !Number.isInteger(Number(n))) return null;
    const [card, castName] = STORY.cast[ch.foe.who], cards = STORY.decks[ch.foe.deck || ch.foe.who] || {};
    const lv = {
        level: Number(n), name: ch.title, ...STORY.tiers[mode][ch.step - 1], ...(ch[mode] || {}),
        phases: mode === 'coop' ? [] : ch.phases || [],   // (together it's a straight fight, only far harder: the phases are Turf Defense's)
        deck: cards.deck, more: mode === 'coop' ? cards.more : null, style: cards.style || '', twist: ch.twist || null,
    };
    const boss = {
        id: storyId(clan), story: clan, chapter: Number(n), clan: ch.foe.clan, arena: ch.arena,
        name: ch.foe.name || CARD_CATALOG[card]?.name || castName, short: castName, title: ch.foe.title || '',
        color: clanList().find(x => x.id === (CARD_CATALOG[card]?.clan || ch.foe.clan))?.color || '#ff4da0',
        ...(cards.leader && CARD_CATALOG[cards.leader] ? { leader: cards.leader } : {}),
        portrait: card, lines: { intro: [], ...(ch.lines || {}) }, levels: [lv],
    };
    return { boss, lv, campaign: c, chapter: ch };
}

/** The 1v1 rules for a chapter played alone: the foe is the opponent. */
export function soloRules(boss, lv) {
    return {
        morale: { opponent: lv.morale },
        ...(lv.influence ? { leader_influence: { opponent: lv.influence } } : {}),
        ...twistRules(lv, 'opponent'),
        boss: { seat: 'opponent', name: boss.name, draw: lv.draw || 0, authority: lv.authority || 0, phases: lv.phases || [] },
    };
}

/** The deck lent for a campaign: its clan's starter. No veterans, records or mastery come from it (no deckId). */
export function storyDeck(clan) {
    const { deck, hideout, leader } = cpuSetup(clan);
    return { deck: deck.map(id => ({ id })), hideout: hideout.map(id => ({ id })), leader, lent: true };
}
