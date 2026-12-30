// Turf Defense: two players against a clan's leader at full power. The bosses, their levels,
// lines and rewards are in godot/data/bosses.json (the game reads the same file); this builds a
// level's boss deck and the match rules for the shared engine (DuelState.js, rules.teams/boss).
// The server runs the matches (backend/socket/coopMatch.js) and pays the rewards (economy/turf.js).

import fs from 'fs';
import { CARD_CATALOG } from './cards.js';
import { starterRecipe, expand } from './clans.js';
import { seasonPrizeCardIds } from './seasons.js';
import { storyPrizeCardIds } from './storyData.js';

export const BOSS_DATA = JSON.parse(fs.readFileSync(new URL('../godot/data/bosses.json', import.meta.url), 'utf8'));
// A boss waits until its prize card is in the game (a new boss can ship before its prize's art is done:
// it appears once the card comes in from the Card Forge and backend/scripts/sync_cards.mjs runs)
export const BOSSES = BOSS_DATA.bosses.filter(b => CARD_CATALOG[b.prize]);
export const SEATS = ['p1', 'p2', 'boss'];

export const findBoss = (id) => BOSSES.find(b => b.id === id) || null;

/** A boss's prize: the card, and (a Striver) the levels it promotes into, so it can promote. */
export function prizeLine(id) {
    const out = [];
    for (let cur = id; cur && CARD_CATALOG[cur] && !out.includes(cur); cur = CARD_CATALOG[cur].promotesTo || '') out.push(cur);
    return out;
}

/** Every prize-only card: the bosses' prizes, the ranked seasons' (shared/seasons.js), with their levels, and the
 *  Story Mode campaigns' (shared/storyData.js). Never in packs, never crafted, scrapped or sold. */
export function prizeCardIds() {
    return new Set([...BOSSES.flatMap(b => prizeLine(b.prize)), ...seasonPrizeCardIds(), ...storyPrizeCardIds()]);
}
export const bossLevel = (boss, n) => (boss?.levels || []).find(l => l.level === Number(n)) || null;

export const BOSS_DECK = 60;

/** The boss's deck at a level: the level's own 40 cards (its clan's starter without them, or if one of them is gone from
 *  the game) and those it brings only against two (more), topped up to BOSS_DECK with another copy of each in their order,
 *  and in the Hideout every level its Strivers promote into. */
export function bossSetup(boss, level) {
    const recipe = starterRecipe(boss.clan);
    if (!recipe) throw new Error(`No starter deck for ${boss.clan}`);
    const lv = typeof level === 'object' ? level : bossLevel(boss, level);
    const there = (cards) => cards?.every(([id]) => CARD_CATALOG[id]);
    const own = there(lv?.deck) ? [...lv.deck, ...(there(lv.more) ? lv.more : [])] : null, cards = own || recipe.deck;
    const deck = expand(cards);
    for (let k = 0; deck.length < BOSS_DECK && k < cards.length * 3; k++) deck.push(cards[k % cards.length][0]);
    const hideout = own ? expand([...new Set(own.flatMap(([id]) => prizeLine(id).slice(1)))].map(up => [up, 3])) : expand(recipe.hideout);
    return { deck, hideout, leader: boss.leader || recipe.leader };
}

/** The cards a foe has animated (both players see them move): its leader and its own card, its prize, its rarest cards, and those it
 *  has a line about. For a boss of Turf Defense and a foe of Story Mode alike; setup: its deck (bossSetup). */
export function bossAnimated(boss, setup) {
    const has = [...new Set([...setup.deck, ...setup.hideout])];
    const said = Object.keys(boss.lines?.chat?.cards || {});
    return [...new Set([setup.leader, boss.portrait, ...prizeLine(boss.prize), ...has.filter(id => (Number(CARD_CATALOG[id]?.rarity) || 1) >= 4 || said.includes(id))])]
        .filter(id => CARD_CATALOG[id]?.artFx);
}

/** A mission's twist (Story Mode: lv.twist, godot/data/story.json) as match rules, for the foe in this seat: rules of its own
 *  (rules, as a weekly challenge's), an effect for every card in place of the arena's (bonus) and what happens on a schedule
 *  (events: DuelState._twist). */
export function twistRules(lv, seat) {
    const t = lv.twist;
    if (!t) return {};
    return { ...(t.rules || {}), ...(t.bonus ? { arena_bonus: { title: t.name.toUpperCase(), ...t.bonus } } : {}),
        ...(t.events ? { twist: { seat, label: t.name.toUpperCase(), events: t.events } } : {}) };
}

/** The match rules: both players, then the boss, in turn order; the boss's Morale, its extra draw and
 *  Authority each turn, and its phases. */
export function turfRules(boss, level) {
    const lv = typeof level === 'object' ? level : bossLevel(boss, level);
    return {
        order: SEATS,
        teams: { p1: 'crew', p2: 'crew', boss: 'boss' },
        morale: { boss: lv.morale },
        leader_influence: { boss: lv.influence || 1 },   // (its leader's Influence, times this)
        ...twistRules(lv, 'boss'),
        boss: { seat: 'boss', name: boss.name, draw: lv.draw || 0, authority: lv.authority || 0, phases: lv.phases || [] },
    };
}

/** What the game shows of a boss (the start of a match, the Turf Defense screen): no decks. */
export function bossInfo(boss, level) {
    const lv = typeof level === 'object' ? level : bossLevel(boss, level);
    return {
        id: boss.id, clan: boss.clan, name: boss.name, short: boss.short || boss.name, title: boss.title, color: boss.color, arena: boss.arena,
        portrait: boss.portrait, prize: boss.prize, lines: { ...boss.lines, ...(lv.intro ? { intro: lv.intro } : {}) }, style: lv.style || '',
        twist: lv.twist ? { name: lv.twist.name, text: lv.twist.text } : null,
        level: lv.level, level_name: lv.name, morale: lv.morale, draw: lv.draw || 0, authority: lv.authority || 0, influence: lv.influence || 1,
        phases: (lv.phases || []).map(p => ({ below: p.below, label: p.label })),
    };
}
