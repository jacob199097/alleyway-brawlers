'use strict';

/**
 * GHOSTS: somebody to play when nobody's about.
 *
 * A player who has waited in the queue (Casual or Ranked) for AFTER_SECS with nobody there is shown a few other
 * players' ghosts: their real deck, as it is now, with their name, picture and cards' looks, played by the server CPU
 * (socket/onlineMatch.js offerGhosts, startGhost). They keep their place in the queue until they pick one. A ghost
 * always says the CPU plays it, it pays less than an online match (postMatch.js GHOST_REWARD_SCALE, within the day's
 * CPU matches), and it never moves Rank Points.
 *
 * Whose: anyone with a deck that can be played who hasn't turned theirs off (their profile, DECKS) and has been
 * here in the last ACTIVE_DAYS; not someone either of them has blocked. Near the player's level and with a deck that
 * has been played comes first. Its owner loses nothing: how it did is kept for them, and told once (`news`).
 */

const db = () => require('../db/pool').pool;   // (looked up when needed: the match tests load this without a database)

const AFTER_SECS  = 12;    // in the queue this long with nobody there: the ghosts are offered
const OFFERED     = 3;     // how many to pick from
const ACTIVE_DAYS = 120;   // players who haven't been here for longer don't haunt anyone
const NEW_LEVEL   = 5;     // below this level a ghost plays like the Normal CPU, from it on like the Hard one
const LOOK_AT     = 24;    // how many decks are looked through for OFFERED that can be played

/** How well a ghost plays for a player of this level. */
const levelFor = (playerLevel) => (Number(playerLevel || 1) < NEW_LEVEL ? 'normal' : 'hard');

/** Players whose ghosts could meet this one, the best fits first → [{ id, wins, losses }]. */
async function candidates(playerId, level = 1) {
    const { rows } = await db().query(
        `SELECT p.id, p.ghost_wins AS wins, p.ghost_losses AS losses
         FROM   players p
         JOIN   LATERAL (SELECT id, games FROM decks WHERE player_id = p.id ORDER BY is_active DESC, updated_at DESC LIMIT 1) d ON TRUE
         WHERE  p.id <> $1 AND p.ghost_on AND p.last_login > NOW() - make_interval(days => $3)
           AND  (SELECT COALESCE(SUM(copies), 0) FROM deck_cards WHERE deck_id = d.id) BETWEEN 40 AND 60
           AND  NOT EXISTS (SELECT 1 FROM friendships f WHERE f.status = 'blocked'
                             AND ((f.requester_id = $1 AND f.addressee_id = p.id) OR (f.requester_id = p.id AND f.addressee_id = $1)))
         ORDER  BY (d.games > 0) DESC, ABS(p.level - $2) / 5, RANDOM()
         LIMIT  $4`, [playerId, Number(level) || 1, ACTIVE_DAYS, LOOK_AT]);
    return rows;
}

/** A ghost's match is over: its owner's count, and what they'll be told. A draw counts as neither. */
async function record(ownerId, outcome) {
    const col = { win: 'wins', loss: 'losses' }[outcome];
    if (!col) return;
    await db().query(`UPDATE players SET ghost_${col} = ghost_${col} + 1, ghost_new_${col} = ghost_new_${col} + 1 WHERE id = $1`, [ownerId]);
}

/** A player's own ghost: { on, wins, losses, news: { wins, losses } } (news: since they were last told). */
async function mine(playerId) {
    const { rows: [p] } = await db().query(
        'SELECT ghost_on, ghost_wins, ghost_losses, ghost_new_wins, ghost_new_losses FROM players WHERE id = $1', [playerId]);
    return p ? { on: p.ghost_on, wins: p.ghost_wins, losses: p.ghost_losses, news: { wins: p.ghost_new_wins, losses: p.ghost_new_losses } } : null;
}

/** Let it be used, or not. */
async function allow(playerId, on) {
    await db().query('UPDATE players SET ghost_on = $2 WHERE id = $1', [playerId, on === true]);
    return mine(playerId);
}

/** They've been told these results (what's come in since stays for next time). */
async function told(playerId, { wins = 0, losses = 0 } = {}) {
    const n = (v) => Math.max(0, Math.min(1e6, Math.trunc(Number(v) || 0)));
    await db().query(
        `UPDATE players SET ghost_new_wins = GREATEST(0, ghost_new_wins - $2), ghost_new_losses = GREATEST(0, ghost_new_losses - $3)
         WHERE id = $1`, [playerId, n(wins), n(losses)]);
}

module.exports = { AFTER_SECS, OFFERED, levelFor, candidates, record, mine, allow, told };
