'use strict';

/**
 * DECK RECORDS: how each deck has done (the Deck Builder and the profile's DECKS).
 *
 * Every match a player's own deck plays counts for its games, wins and draws and its last RECENT results
 * (decks.recent, the newest last). A 1v1 match also counts against the clan it met (deck_matchups), players apart
 * from CPUs: a free-for-all, Turf Defense or Story Mode foe isn't a clan's deck, so those only count for the totals.
 * A player who has rebuilt a deck can start its record again (reset).
 */

const db = () => require('../db/pool').pool;

const RECENT = 10;

/** A finished match. foe: the clan it was against (1v1), mode as onlineMatch names it. */
async function record(deckId, outcome, { foe = null, mode = '' } = {}) {
    const won = outcome === 'win' ? 1 : 0, drew = outcome === 'draw' ? 1 : 0;
    const { rowCount } = await db().query(
        `UPDATE decks SET games = games + 1, wins = wins + $2, draws = draws + $3, recent = RIGHT(recent || $4, ${RECENT}) WHERE id = $1`,
        [deckId, won, drew, won ? 'W' : drew ? 'D' : 'L']);
    if (!rowCount || !foe) return;   // (the deck was deleted meanwhile)
    await db().query(
        `INSERT INTO deck_matchups (deck_id, clan, kind, games, wins, draws) VALUES ($1, $2, $3, 1, $4, $5)
         ON CONFLICT (deck_id, clan, kind) DO UPDATE SET games = deck_matchups.games + 1,
             wins = deck_matchups.wins + EXCLUDED.wins, draws = deck_matchups.draws + EXCLUDED.draws`,
        [deckId, foe, String(mode).startsWith('cpu') ? 'cpu' : 'players', won, drew]);
}

/** Each of a player's decks against each clan → Map deckId → [{ clan, kind, games, wins, draws }]. */
async function matchups(playerId) {
    const { rows } = await db().query(
        `SELECT m.deck_id, m.clan, m.kind, m.games, m.wins, m.draws FROM deck_matchups m
         JOIN decks d ON d.id = m.deck_id WHERE d.player_id = $1 ORDER BY m.games DESC, m.clan`, [playerId]);
    const out = new Map();
    for (const { deck_id, ...m } of rows) out.set(deck_id, [...(out.get(deck_id) || []), m]);
    return out;
}

/** Start a deck's record again. Clan mastery, the player's own record and everything else stay. */
async function reset(playerId, deckId) {
    const { rowCount } = await db().query(
        `UPDATE decks SET games = 0, wins = 0, draws = 0, recent = '', record_since = NOW() WHERE id = $1 AND player_id = $2`, [deckId, playerId]);
    if (rowCount) await db().query('DELETE FROM deck_matchups WHERE deck_id = $1', [deckId]);
    return rowCount > 0;
}

module.exports = { RECENT, record, matchups, reset };
