'use strict';

/**
 * LOGINS
 *
 * A login is a signed token the game keeps. It lasts JWT_EXPIRES (7 days) from when it was given, and the game asks for a
 * fresh one each time it starts (POST /api/auth/renew), so it runs out that long after the player last played, not after
 * they last typed their password.
 *
 * Choosing a new password ends every login the account had (players.sessions_from): whoever was on it is off it.
 *
 * Every place that needs to know who's asking goes through check(). There's one server, so what has been ended is kept in
 * memory, read from the database when it starts (load).
 */

const jwt = require('jsonwebtoken');

const expires = () => process.env.JWT_EXPIRES || '7d';
const ended = new Map();        // player id → logins given before this second don't count any more
const listeners = [];

/** A login for this player ({id, username, avatar_url}). */
function sign(player) {
    return jwt.sign({ sub: player.id, username: player.username, avatarUrl: player.avatar_url || null },
        process.env.JWT_SECRET, { expiresIn: expires() });
}

/** What the token says ({sub, username, avatarUrl, iat, exp}); throws if it isn't good (any more). */
function check(token) {
    const said = jwt.verify(String(token || ''), process.env.JWT_SECRET, { algorithms: ['HS256'] });
    if ((said.iat || 0) < (ended.get(String(said.sub)) || 0)) throw new Error('This login has been ended.');
    return said;
}

/** The player a request comes from (its Authorization header), or null. */
function playerOf(req) {
    const header = (req.headers && req.headers.authorization) || '';
    if (!header.startsWith('Bearer ')) return null;
    try {
        return check(header.slice(7)).sub;
    } catch {
        return null;
    }
}

/** The second a login given now carries. */
const now = () => Math.floor(Date.now() / 1000);

/** Ends every login a player was given before that second (the caller has put it in the database: players.sessions_from). */
function end(playerId, second) {
    ended.set(String(playerId), second);
    for (const f of listeners) f(String(playerId));
}

/** f(playerId) runs when a player's logins are ended (server.js closes their connections). */
const onEnd = (f) => { listeners.push(f); };

/** What was ended before the server started. */
async function load(pool) {
    const { rows } = await pool.query('SELECT id, FLOOR(EXTRACT(EPOCH FROM sessions_from))::bigint AS second FROM players WHERE sessions_from IS NOT NULL');
    for (const r of rows) ended.set(String(r.id), Number(r.second));
    return rows.length;
}

module.exports = { sign, check, playerOf, now, end, onEnd, load };
