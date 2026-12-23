'use strict';

/**
 * STORY MODE (economy/story.js; the matches: socket/onlineMatch.js alone, socket/coopMatch.js with a friend)
 *   GET /api/story   {campaigns: [{clan, night, finished, chapters: [{chapter, unlocked, clears, attempts, reward,
 *                    solo: {morale, authority, ai}, coop: {...}}]}], waiting: {"clan:chapter": n}}
 */

const express = require('express');
const { requireAuth } = require('./middleware');
const story = require('../economy/story');

const router = express.Router();

router.get('/', requireAuth, async (req, res) => {
    try {
        const all = req.app.locals.coop?.waiting() || {};
        const waiting = Object.fromEntries(Object.entries(all).filter(([k]) => k.startsWith('story-')).map(([k, n]) => [k.slice(6), n]));
        res.json({ ...await story.status(req.playerId), waiting });
    } catch (err) {
        console.error('[Story]', err.message);
        res.status(500).json({ error: 'Could not load Story Mode.' });
    }
});

module.exports = router;
