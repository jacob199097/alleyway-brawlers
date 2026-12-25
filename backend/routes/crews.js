'use strict';

/**
 * CREWS (economy/crews.js)
 *   GET    /api/crews                    {crew (yours, or null), battle (the week's in short), invites, asked, reward, endsAt, goals, minOwn, topKarat, max, shapes}
 *   GET    /api/crews/search?q=          crews to join, this week's best first
 *   GET    /api/crews/battle             this week's crew battle (economy/crewBattles.js): both sides, who can be attacked, pay waiting
 *   POST   /api/crews/battle/claim       pays battles that are over → {karat, newKarat, won}   (an attack is mp:crew: socket/onlineMatch.js)
 *   GET    /api/crews/:id                one crew: its badge, members and this week
 *   POST   /api/crews                    {name, tag, color, shape, open} makes one
 *   PATCH  /api/crews                    {color, shape, open} (the boss)
 *   POST   /api/crews/claim              pays finished weeks → {karat, newKarat}
 *   POST   /api/crews/leave              → {karat, newKarat} (what was still waiting)
 *   POST   /api/crews/invite             {username} → {joined}
 *   POST   /api/crews/requests/:player   {yes} lets someone in, or not (or takes back an invite)
 *   POST   /api/crews/members/:player    {role} | {kick: true}
 *   POST   /api/crews/:id/join           → {joined} (false: asked)
 *   POST   /api/crews/:id/decline        turns down an invite, or takes back a request
 */

const express = require('express');
const { requireAuth } = require('./middleware');
const crews = require('../economy/crews');
const battles = require('../economy/crewBattles');
const { checkAndAnnounce } = require('../economy/achievements');

const router = express.Router();

/** A route: what the work gives, or the player's mistake in words (err.status), or ours. */
const route = (work) => async (req, res) => {
    try {
        const out = await work(req);
        if (out == null) return res.status(404).json({ error: 'That crew is gone.' });
        res.json(out);
    } catch (err) {
        if (err.status) return res.status(err.status).json({ error: err.message });
        console.error('[Crews]', err.message);
        res.status(500).json({ error: 'Something went wrong with that. Try again in a moment.' });
    }
};

router.use(requireAuth);
router.get('/', route(async (req) => ({ ...await crews.overview(req.playerId),
    battle: await battles.brief(req.playerId).catch(err => { console.error('[Crews] battle', err.message); return null; }) })));
router.get('/search', route(req => crews.search(req.query.q)));
router.get('/battle', route(req => battles.overview(req.playerId)));
router.post('/battle/claim', route(async (req) => {
    const paid = await battles.claim(req.playerId);
    if (paid.won) checkAndAnnounce(req.playerId);
    return paid;
}));
router.get('/:id', route(req => crews.view(req.params.id)));
router.post('/', route(req => crews.create(req.playerId, req.body || {})));
router.patch('/', route(req => crews.edit(req.playerId, req.body || {})));
router.post('/claim', route(req => crews.claim(req.playerId)));
router.post('/leave', route(req => crews.leave(req.playerId)));
router.post('/invite', route(req => crews.invite(req.playerId, req.body?.username)));
router.post('/requests/:player', route(req => crews.answer(req.playerId, req.params.player, !!req.body?.yes)));
router.post('/members/:player', route(req => req.body?.kick
    ? crews.kick(req.playerId, req.params.player) : crews.setRole(req.playerId, req.params.player, req.body?.role)));
router.post('/:id/join', route(req => crews.join(req.playerId, req.params.id)));
router.post('/:id/decline', route(req => crews.decline(req.playerId, req.params.id)));

module.exports = router;
