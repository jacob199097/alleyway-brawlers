'use strict';

/**
 * WANTED
 * The cards a player is after, up to MOST of them: marked in the Card Library, and pointed out when one is up in the
 * auction house (they come first there) or comes out of a pack. Stored as game card ids (players.wanted), the last one
 * asked for first. A card they have all a deck can use of drops out by itself, and prize cards can't be wanted: no pack
 * or auction ever has one.
 */

const { pool } = require('../db/pool');
const { packCardIds } = require('./packOpener');

const MOST = 20;

class WantedError extends Error {}

/** The player's wanted cards: [gameId] (without the ones they've all a deck can use of). */
async function get(playerId, db = pool) {
    if (!playerId) return [];
    const { rows } = await db.query(
        `SELECT w.id FROM players p CROSS JOIN LATERAL unnest(p.wanted) WITH ORDINALITY AS w(id, n)
         JOIN cards c ON c.art_url = w.id
         LEFT JOIN player_inventory pi ON pi.player_id = p.id AND pi.card_id = c.id
         WHERE p.id = $1 AND COALESCE(pi.quantity, 0) < CASE WHEN c.card_type = 'leader' THEN 1 ELSE 3 END
         ORDER BY w.n`, [playerId]);
    return rows.map(r => r.id);
}

/** Want a card (on: true), or not any more. → the list as it is now */
async function set(playerId, gameId, on) {
    if (typeof gameId !== 'string' || !/^[a-z0-9_]{1,64}$/.test(gameId)) throw new WantedError('Which card?');
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT id FROM players WHERE id = $1 FOR UPDATE', [playerId]);   // (two presses at once: one after the other)
        const now = (await get(playerId, client)).filter(id => id !== gameId);
        if (on === true) {
            if (!(await packCardIds()).includes(gameId)) throw new WantedError("That card can't be found in packs or auctions.");
            if (now.length >= MOST) throw new WantedError(`You can want ${MOST} cards at a time: take one off your list first.`);
            now.unshift(gameId);
        }
        await client.query('UPDATE players SET wanted = $1 WHERE id = $2', [now, playerId]);
        const list = await get(playerId, client);
        if (on === true && !list.includes(gameId)) throw new WantedError('You have all a deck can use of that card.');
        await client.query('COMMIT');
        return list;
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

module.exports = { get, set, WantedError, MOST };
