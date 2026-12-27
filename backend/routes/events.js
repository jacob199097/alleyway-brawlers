'use strict';

/**
 * WHAT'S ON (economy/events.js): the time of the year and the season, as events
 *   GET  /api/events         {events: [{key, id, kind, ends, waiting, ...}]}
 *   POST /api/events/claim   {event: key, what: 'gift' | 'prize' | a quest's id | 't5' | 'track'}
 *                            → {rewards: [...], event, karat, dust, contraband, free_packs}
 */

const express = require('express');
const { requireAuth } = require('./middleware');
const events = require('../economy/events');

const router = express.Router();

router.get('/', requireAuth, async (req, res) => {
    try {
        const list = await events.overview(req.playerId);
        if (!list) return res.status(404).json({ error: 'Player not found.' });
        res.json({ events: list });
    } catch (err) {
        console.error('[Events]', err.message);
        res.status(500).json({ error: "Could not load what's on." });
    }
});

router.post('/claim', requireAuth, async (req, res) => {
    try {
        const { event, what } = req.body || {};
        if (typeof event !== 'string' || typeof what !== 'string' || event.length > 40 || what.length > 40) return res.status(400).json({ error: 'Nothing to claim.' });
        const r = await events.claim(req.playerId, event, what);
        if (r.error) return res.status(409).json({ error: r.error });
        res.json(r);
    } catch (err) {
        console.error('[Events]', err.message);
        res.status(500).json({ error: 'Could not claim that.' });
    }
});

module.exports = router;
