'use strict';

/**
 * VARIANT COVERS
 * A card's picture printed another way: a comic book, noir, pencils, stained glass, gold foil... The styles, their prices and which
 * mastery levels give one are in godot/data/variants.json, which the game reads too; the printing itself is a shader, so
 * every card (new ones too) can have every cover. A player's copies of a card wear the cover they put on it, in their
 * collection and in their matches (both players see it: the match profiles' `covers`). Only a look.
 *
 * Getting one, always for a card the player has:
 *   - for Contraband (price, by rarity), any style that's sold; a day's FEATURED ones cost less (UTC, the same for everyone);
 *   - with a free cover (a token): some achievements (reward.cover, economy/achievements.js), clan mastery levels
 *     (economy/mastery.js) and events (economy/events.js) each give one of a style, for a card of the player's choosing (of that
 *     clan, for a clan's).
 *     Tokens aren't stored: they're what the player has unlocked, less those used (variant_tokens_used: kept even when the
 *     cover is sold), so what was unlocked before there were covers counts, and none can be used twice;
 *   - with a card bought in the auction house (economy/auction.js). Only styles that are sold for Contraband can be: a seller's
 *     cover goes with the card, and they'd have to get it again. The earned-only ones are never sold.
 * A cover is never scrapped, and stays when copies of the card are scrapped or sold without it.
 *
 * A Striver's cover is its whole line's: got for one level, every level has it, wears it and loses it (sold) together, at one price
 * (the line's highest rarity's). It's stored once, under whichever level it was got for: `lines()` says who belongs together, and
 * everything the game is told is said for each level.
 */

const fs = require('fs');
const path = require('path');
const { pool } = require('../db/pool');
const { bump } = require('./counters');
const { featured: shuffled } = require('./animated');

const DATA = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/variants.json'), 'utf8'));
const STYLES = DATA.styles;
const SOLD = Object.keys(STYLES).filter(s => STYLES[s].buy);

const dayNumber = (now = Date.now()) => Math.floor(now / 86400000);
const secondsToNextDay = (now = Date.now()) => Math.ceil(((dayNumber(now) + 1) * 86400000 - now) / 1000);

class VariantError extends Error {}

const validId = (id) => typeof id === 'string' && /^[a-z0-9_]{1,64}$/.test(id);
const validStyle = (s) => typeof s === 'string' && Object.hasOwn(STYLES, s);
const priceOf = (rarity) => DATA.price[rarity] || DATA.price[1];

/** The cards that can wear a cover: every one but tokens. {gameId: {rarity (what its covers are priced by), clan, name, line}} */
async function coverable() {
    const { CARD_CATALOG } = await import('../../shared/cards.js');
    const lines = linesOf(CARD_CATALOG);
    const out = {};
    for (const [id, c] of Object.entries(CARD_CATALOG)) {
        if (c.token) continue;
        const line = lines.get(id) || [id];
        out[id] = { rarity: Math.max(...line.map(x => Number(CARD_CATALOG[x].rarity) || 1)), clan: c.clan, name: c.name, line };
    }
    return out;
}

/** The Striver lines of a catalogue: Map(card -> its line's cards, first level first), only for the cards that are in one. */
function linesOf(catalog) {
    const next = new Map(), later = new Set();
    for (const [id, c] of Object.entries(catalog)) {
        if (c.token || !c.promotesTo || !Object.hasOwn(catalog, c.promotesTo) || c.promotesTo === id) continue;
        next.set(id, c.promotesTo);
        later.add(c.promotesTo);
    }
    const out = new Map();
    for (const first of next.keys()) {
        if (later.has(first)) continue;
        const line = [first];
        while (next.has(line.at(-1)) && !line.includes(next.get(line.at(-1)))) line.push(next.get(line.at(-1)));
        for (const id of line) if (!out.has(id)) out.set(id, line);
    }
    return out;
}

let kept = null;
/** The cards a card shares its covers with, itself among them: a Striver's levels, else only itself. */
async function lineOf(card) {
    const { CARD_CATALOG } = await import('../../shared/cards.js');
    if (!kept || kept.of !== CARD_CATALOG) kept = { of: CARD_CATALOG, lines: linesOf(CARD_CATALOG) };
    return kept.lines.get(card) || [card];
}

/** A player's covers as stored, said for every level of a line: [{card, style, worn}], each once. */
async function spread(rows) {
    const out = new Map(), on = new Map();   // (on: line -> the style it wears; the newest, should two levels each have worn one)
    for (const r of rows) {
        const line = await lineOf(r.card);
        if (r.worn) on.set(line[0], r.style);
        for (const card of line) out.set(`${card} ${r.style}`, { card, style: r.style, first: line[0] });
    }
    return [...out.values()].map(({ card, style, first }) => ({ card, style, worn: on.get(first) === style }));
}

/** Today's covers in the shop, at less than their price: [{card, style, price, full}] (every sold style in turn, a line only once). */
function featured(cards, day = dayNumber()) {
    const seen = new Set();
    const picks = shuffled(Object.keys(cards), day * 7 + 3).filter((id) => {
        const first = cards[id].line?.[0] ?? id;
        return !seen.has(first) && seen.add(first);
    });
    return picks.slice(0, DATA.featured).map((card, i) => {
        const full = priceOf(cards[card].rarity);
        return { card, style: SOLD[(i + day) % SOLD.length], price: Math.ceil(full * (1 - DATA.off)), full };
    });
}

/** The free covers a player has earned and not used yet: [{source, style, clan, name}] (name: what earned it). */
async function tokens(playerId, client = pool) {
    const achievements = require('./achievements');
    const mastery = require('./mastery');
    const [defs, { rows: got }, { rows: levels }, { rows: used }] = [
        await achievements.definitions(),
        await client.query('SELECT achievement_id FROM player_achievements WHERE player_id = $1', [playerId]),
        await client.query('SELECT clan, xp FROM clan_mastery WHERE player_id = $1 ORDER BY clan', [playerId]),
        await client.query('SELECT source FROM variant_tokens_used WHERE player_id = $1', [playerId]),
    ];
    const have = new Set(got.map(r => r.achievement_id));
    const gone = new Set(used.map(r => r.source));
    const out = defs.filter(a => a.reward.cover && have.has(a.id))
        .map(a => ({ source: `token:${a.id}`, style: a.reward.cover, clan: a.clan || null, name: a.name }));
    for (const r of levels) out.push(...await mastery.covers(r.clan, r.xp));
    out.push(...(await require('./events').earned(playerId, client)).covers);
    return out.filter(t => validStyle(t.style) && !gone.has(t.source));
}

/** The achievements still to earn that give a free cover, and the events that do: [{style, clan, name, desc}] (the mastery levels that do are in the data). */
async function ways(playerId) {
    const { rows } = await pool.query('SELECT achievement_id FROM player_achievements WHERE player_id = $1', [playerId]);
    const have = new Set(rows.map(r => r.achievement_id));
    return [...(await require('./achievements').definitions()).filter(a => a.reward.cover && !have.has(a.id))
        .map(a => ({ style: a.reward.cover, clan: a.clan || null, name: a.name, desc: a.desc })), ...await require('./events').ways()];
}

/** GET /api/variants: the player's covers, the free ones they may still pick, how to earn more, and the shop's today. */
async function overview(playerId) {
    const [cards, { rows }, free, more] = [
        await coverable(),
        await pool.query('SELECT card_id AS card, style, worn FROM variant_cards WHERE player_id = $1 ORDER BY acquired_at', [playerId]),
        await tokens(playerId),
        await ways(playerId),
    ];
    return { owned: await spread(rows), tokens: free, ways: more, featured: featured(cards), resetsIn: secondsToNextDay() };
}

/** What a player's cards wear: {gameId: style} (all, or only these ids: a match's deck). */
async function worn(playerId, cardIds = null) {
    if (!playerId) return {};
    const { rows } = await pool.query('SELECT card_id AS card, style, worn FROM variant_cards WHERE player_id = $1 AND worn ORDER BY acquired_at', [playerId]);
    const only = cardIds ? new Set(cardIds) : null;
    return Object.fromEntries((await spread(rows)).filter(r => r.worn && validStyle(r.style) && (!only || only.has(r.card))).map(r => [r.card, r.style]));
}

/** Which covers a player has for these cards: {gameId: [style]}. */
async function stylesOf(playerId, cardIds) {
    if (!playerId || !cardIds.length) return {};
    const { rows } = await pool.query('SELECT card_id AS card, style, worn FROM variant_cards WHERE player_id = $1 ORDER BY acquired_at', [playerId]);
    const out = Object.fromEntries(cardIds.map(id => [id, []]));
    for (const r of await spread(rows)) if (Object.hasOwn(out, r.card) && validStyle(r.style)) out[r.card].push(r.style);
    return out;
}

/** Take a cover: how = {contraband: true} (its price today) or {token: source}. It goes on the card at once. */
async function acquire(playerId, card, style, { token = null } = {}) {
    const cards = await coverable();
    const about = validId(card) && Object.hasOwn(cards, card) ? cards[card] : null;
    if (!about) throw new VariantError("That card can't have a cover.");
    if (!token && !validStyle(style)) throw new VariantError("There's no such cover.");
    if (!token && !STYLES[style].buy) throw new VariantError(`${STYLES[style].name} covers are never sold: they're earned.`);
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        const { rows: [p0] } = await client.query('SELECT contraband FROM players WHERE id = $1 FOR UPDATE', [playerId]);   // (one at a time)
        if (!p0) throw new VariantError('Log in again.');
        let source = 'contraband', cost = 0;
        if (token) {
            const t = (await tokens(playerId, client)).find(x => x.source === token);
            if (!t) throw new VariantError("You've used that free cover already.");
            if (t.clan && t.clan !== about.clan) throw new VariantError("That free cover is for one of its own clan's cards.");
            style = t.style;
            source = t.source;
        } else {
            cost = featured(cards).find(f => about.line.includes(f.card) && f.style === style)?.price ?? priceOf(about.rarity);
        }
        const { rows: [own] } = await client.query(
            'SELECT 1 FROM player_inventory pi JOIN cards c ON c.id = pi.card_id WHERE pi.player_id = $1 AND c.art_url = ANY($2::text[]) AND pi.quantity > 0 LIMIT 1',
            [playerId, about.line]);
        if (!own) throw new VariantError(`Find or craft ${about.name} first: a cover is for a card you have.`);
        const { rows: [has] } = await client.query('SELECT 1 FROM variant_cards WHERE player_id = $1 AND card_id = ANY($2::text[]) AND style = $3', [playerId, about.line, style]);
        if (has) throw new VariantError(`You already have the ${STYLES[style].name} ${about.name}.`);
        const { rows: [lot] } = await client.query(
            `SELECT a.seller_id = $1 AS selling FROM auctions a JOIN cards c ON c.id = a.card_id
             WHERE a.status = 'active' AND (a.seller_id = $1 OR a.high_bidder = $1) AND c.art_url = ANY($2::text[]) AND a.cover = $3 LIMIT 1`, [playerId, about.line, style]);
        if (lot) {
            throw new VariantError(lot.selling
                ? `Your ${STYLES[style].name} ${about.name} is in the auction house: it comes back to you if nobody buys it.`
                : `You're the top bidder for a ${STYLES[style].name} ${about.name} in the auction house: see if you win it first.`);
        }
        if (cost > 0) {
            const { rows: [p] } = await client.query(
                'UPDATE players SET contraband = contraband - $1 WHERE id = $2 AND contraband >= $1 RETURNING contraband', [cost, playerId]);
            if (!p) throw new VariantError(`You need ${cost} Contraband for the ${STYLES[style].name} ${about.name}.`);
        }
        await client.query('UPDATE variant_cards SET worn = FALSE WHERE player_id = $1 AND card_id = ANY($2::text[]) AND worn', [playerId, about.line]);
        await client.query('INSERT INTO variant_cards (player_id, card_id, style, source, worn) VALUES ($1, $2, $3, $4, TRUE)', [playerId, card, style, source]);
        if (token) await client.query('INSERT INTO variant_tokens_used (player_id, source) VALUES ($1, $2)', [playerId, source]);
        await bump(client, playerId, 'covers', 1);
        const { rows: [now] } = await client.query('SELECT contraband FROM players WHERE id = $1', [playerId]);
        await client.query('COMMIT');
        return { card, style, spent: cost, contraband: now.contraband };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

/** Put one of the player's covers on its card (a Striver's: its whole line), or (style null) none: the card's own picture. */
async function wear(playerId, card, style = null) {
    if (!validId(card) || (style !== null && !validStyle(style))) throw new VariantError("There's no such cover.");
    const line = await lineOf(card);
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        await client.query('UPDATE variant_cards SET worn = FALSE WHERE player_id = $1 AND card_id = ANY($2::text[]) AND worn', [playerId, line]);
        if (style !== null) {
            const { rowCount } = await client.query('UPDATE variant_cards SET worn = TRUE WHERE player_id = $1 AND card_id = ANY($2::text[]) AND style = $3', [playerId, line, style]);
            if (!rowCount) throw new VariantError("You don't have that cover.");
        }
        await client.query('COMMIT');
        return { card, style };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

module.exports = { overview, tokens, worn, stylesOf, acquire, wear, featured, coverable, lineOf, linesOf, priceOf, VariantError, STYLES, DATA };
