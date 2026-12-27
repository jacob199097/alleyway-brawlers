'use strict';

const sessions = require('../utils/sessions');

function requireAuth(req, res, next) {
    const header = req.headers.authorization;
    if (!header?.startsWith('Bearer ')) {
        return res.status(401).json({ error: 'Authorization header missing.', code: 'signed_out' });
    }
    try {
        const decoded = sessions.check(header.slice(7));
        req.playerId  = decoded.sub;
        req.username  = decoded.username;
        next();
    } catch {
        res.status(401).json({ error: 'Your login has run out. Log in again.', code: 'signed_out' });   // (the game asks them to: game.gd login_ended)
    }
}

module.exports = { requireAuth };
