'use strict';

// Variant covers (economy/variants.js): a card's picture printed another way, bought for Contraband or taken with a free cover.
// Every answer to a change says everything again, so the game never has to guess:
//   GET  /api/variants                    → { owned: [{card, style, worn}], tokens: [{source, style, clan, name}], ways: [{style, clan, name, desc}], featured: [{card, style, price, full}], resetsIn }
//   POST /api/variants/buy   {card, style}  → the same + { got: {card, style, spent}, contraband }
//   POST /api/variants/claim {card, token}  → the same (a free cover: its style is the token's)
//   POST /api/variants/wear  {card, style}  → the same (style null: the card's own picture)

const router = require('express').Router();
const { requireAuth } = require('./middleware');
const variants = require('../economy/variants');
const { checkAndAnnounce } = require('../economy/achievements');

const answer = (what) => async (req, res) => {
    try {
        const got = await what(req.playerId, req.body || {});
        res.json({ ...await variants.overview(req.playerId), ...(got ? { got, ...(got.contraband !== undefined ? { contraband: got.contraband } : {}) } : {}) });
        if (got?.spent !== undefined) checkAndAnnounce(req.playerId);
    } catch (err) {
        if (err instanceof variants.VariantError) return res.status(400).json({ error: err.message });
        console.error('[Variants]', err.message);
        res.status(500).json({ error: 'Something went wrong. Try again.' });
    }
};

router.get('/', requireAuth, answer(async () => null));
router.post('/buy', requireAuth, answer((id, b) => variants.acquire(id, b.card, b.style)));
router.post('/claim', requireAuth, answer((id, b) => {
    if (typeof b.token !== 'string') throw new variants.VariantError('Which free cover?');
    return variants.acquire(id, b.card, null, { token: b.token });
}));
router.post('/wear', requireAuth, answer((id, b) => variants.wear(id, b.card, b.style ?? null)));

module.exports = router;
