'use strict';

/**
 * STORY MODE (economy/story.js; the matches: socket/onlineMatch.js alone, socket/coopMatch.js with a friend)
 *   GET /api/story          {percent, campaigns: [{clan, night, finished, percent, endings: [{id, title, seen}],
 *                           run: {path, next, ending, runs}, chapters: [{chapter, step, from, unlocked, clears, attempts,
 *                           reward, solo: {morale, authority, ai}, coop: {...}}]}], waiting: {"clan:chapter": n}}
 *   POST /api/story/choice  {clan, chapter, pick: the mission chosen or an ending's id} → {run, percent, full, seen, leader, achievements}
 */

const express = require('express');
const { requireAuth } = require('./middleware');
const story = require('../economy/story');
const achievements = require('../economy/achievements');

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

router.post('/choice', requireAuth, async (req, res) => {
    try {
        const { clan, chapter, pick } = req.body || {};
        const r = await story.choose(req.playerId, String(clan), chapter, typeof pick === 'string' ? pick : Number(pick));
        if (r.error) return res.status(400).json(r);
        res.json({ ...r, achievements: r.full ? await achievements.check(req.playerId).catch(() => []) : [] });
    } catch (err) {
        console.error('[Story]', err.message);
        res.status(500).json({ error: 'Could not save your choice.' });
    }
});

module.exports = router;
