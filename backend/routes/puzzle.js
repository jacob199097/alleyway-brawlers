'use strict';

/**
 * THE DAILY PUZZLE (economy/puzzle.js)
 *   GET  /api/puzzle          today's: the board, how you stand with it, what it pays
 *   POST /api/puzzle/try      {day}: a turn that ended without the win → {tries}
 *   POST /api/puzzle/solve    {day, moves}: the winning moves, played over here → what it paid; 422 if they don't win it
 *   POST /api/puzzle/hint     {day}: the first move of an answer, after a few tries; 409 before
 */

const express = require('express');
const { requireAuth } = require('./middleware');
const puzzle = require('../economy/puzzle');
const { checkAndAnnounce } = require('../economy/achievements');

const router = express.Router();
const dayOf = (req) => (/^\d{4}-\d{2}-\d{2}$/.test(String(req.body?.day)) ? req.body.day : '');
const failed = (res, err, what) => {
    console.error('[Puzzle]', err.message);
    res.status(500).json({ error: what });
};

router.get('/', requireAuth, async (req, res) => {
    try {
        const s = await puzzle.status(req.playerId);
        if (!s) return res.status(404).json({ error: 'There is no puzzle today.' });
        res.json(s);
    } catch (err) {
        failed(res, err, "Could not load today's puzzle.");
    }
});

router.post('/try', requireAuth, async (req, res) => {
    try {
        const r = await puzzle.tried(req.playerId, dayOf(req));
        res.status(r.error ? 409 : 200).json(r);
    } catch (err) {
        failed(res, err, 'Could not save that try.');
    }
});

router.post('/solve', requireAuth, async (req, res) => {
    try {
        const r = await puzzle.solve(req.playerId, dayOf(req), req.body?.moves);
        res.status(r.error ? 422 : 200).json(r);
        if (r.first) checkAndAnnounce(req.playerId);
    } catch (err) {
        failed(res, err, 'Could not check the puzzle.');
    }
});

router.post('/hint', requireAuth, async (req, res) => {
    try {
        const r = await puzzle.hint(req.playerId, dayOf(req));
        res.status(r.error ? 409 : 200).json(r);
    } catch (err) {
        failed(res, err, 'Could not get a hint.');
    }
});

module.exports = router;
