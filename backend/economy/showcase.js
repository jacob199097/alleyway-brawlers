'use strict';

/**
 * PROFILE SHOWCASE
 * Up to SIZE cards a player picks to show off (their "pride cards"): on their profile, to friends viewing it, and
 * under their leader in the match intro. Stored as game card ids in order (players.showcase). Only cards the
 * player owns: checked when it's saved, and again when it's read (a card sold or scrapped since drops out).
 * How each is shown is theirs to pick too (players.showcase_looks): animated or still, and in which of the covers they
 * have, whatever their copy wears otherwise. What they don't own is never shown; a card with nothing picked looks as
 * their copy does.
 */

const { pool } = require('../db/pool');
const animated = require('./animated');
const variants = require('./variants');

const SIZE = 3;

class ShowcaseError extends Error {}

const validId = (id) => typeof id === 'string' && /^[a-z0-9_]{1,64}$/.test(id);

/** Of these game card ids, the ones the player owns (at least one copy), in the order given. */
async function ownedOf(playerId, ids, db = pool) {
    if (!ids.length) return [];
    const { rows } = await db.query(
        `SELECT DISTINCT c.art_url FROM player_inventory pi JOIN cards c ON c.id = pi.card_id
         WHERE pi.player_id = $1 AND pi.quantity > 0 AND c.art_url = ANY($2::text[])`, [playerId, ids]);
    const have = new Set(rows.map(r => r.art_url));
    return ids.filter(id => have.has(id));
}

/** The player's showcase: [gameId] (only what they still own). */
async function get(playerId) {
    if (!playerId) return [];
    const { rows } = await pool.query('SELECT showcase FROM players WHERE id = $1', [playerId]);
    const ids = (rows[0]?.showcase || []).filter(validId).slice(0, SIZE);
    return ownedOf(playerId, ids);
}

/** How the showcase's cards are shown: {gameId: {anim: true|false, cover: style or ''}} (only what the player owns). */
async function looks(playerId, cards = null) {
    if (!playerId) return {};
    const ids = cards || await get(playerId);
    if (!ids.length) return {};
    const [{ rows }, anims, worn, styles] = await Promise.all([
        pool.query('SELECT showcase_looks FROM players WHERE id = $1', [playerId]),
        animated.owned(playerId, ids), variants.worn(playerId, ids), variants.stylesOf(playerId, ids)]);
    const picked = rows[0]?.showcase_looks || {};
    return Object.fromEntries(ids.map((id) => {
        const p = Object.hasOwn(picked, id) && picked[id] && typeof picked[id] === 'object' ? picked[id] : {};
        const cover = typeof p.cover === 'string' && (p.cover === '' || (styles[id] || []).includes(p.cover)) ? p.cover : worn[id] || '';
        return [id, { anim: anims.includes(id) && p.anim !== false, cover }];
    }));
}

/** What was asked for as looks, cleaned: only these cards, only the two settings; null: nothing asked. */
function cleanLooks(want, cards) {
    if (!want || typeof want !== 'object' || Array.isArray(want)) return null;
    const out = {};
    for (const id of cards) {
        const w = Object.hasOwn(want, id) ? want[id] : null;
        if (!w || typeof w !== 'object') continue;
        out[id] = {};
        if (typeof w.anim === 'boolean') out[id].anim = w.anim;
        if (typeof w.cover === 'string' && /^[a-z0-9_]{0,40}$/.test(w.cover)) out[id].cover = w.cover;
    }
    return out;
}

/** Save the showcase: up to SIZE different cards the player owns, in order, and how they're shown ({gameId: {anim, cover}};
 *  left out: as it was). A cover they don't have is refused. → [gameId] */
async function set(playerId, cards, want = null) {
    if (!Array.isArray(cards) || cards.length > SIZE) throw new ShowcaseError(`Pick up to ${SIZE} cards.`);
    if (!cards.every(validId)) throw new ShowcaseError('Unknown card.');
    if (new Set(cards).size !== cards.length) throw new ShowcaseError('Each card can be shown once.');
    const owned = await ownedOf(playerId, cards);
    if (owned.length !== cards.length) throw new ShowcaseError('You can only show cards you own.');
    const clean = cleanLooks(want, cards);
    if (clean) {
        const have = await variants.stylesOf(playerId, cards);
        for (const id of cards) if (clean[id]?.cover && !have[id].includes(clean[id].cover)) throw new ShowcaseError("You don't have that cover for this card.");
        await pool.query('UPDATE players SET showcase = $1, showcase_looks = $3 WHERE id = $2', [cards, playerId, JSON.stringify(clean)]);
    } else await pool.query('UPDATE players SET showcase = $1 WHERE id = $2', [cards, playerId]);
    return cards;
}

module.exports = { get, set, looks, ownedOf, SIZE, ShowcaseError };
