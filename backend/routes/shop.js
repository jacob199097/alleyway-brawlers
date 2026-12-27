'use strict';

const router          = require('express').Router();
const { requireAuth } = require('./middleware');
const { openPack, buyPack } = require('../economy/packOpener');
const { pool }        = require('../db/pool');
const Stripe          = require('stripe');
// Initialised lazily so the server starts even without a Stripe key configured yet
let _stripe = null;
function getStripe() {
    if (!_stripe) {
        if (!process.env.STRIPE_SECRET_KEY) {
            throw new Error('STRIPE_SECRET_KEY is not set in .env');
        }
        _stripe = Stripe(process.env.STRIPE_SECRET_KEY);
    }
    return _stripe;
}

// A pack for every clan with at least 3 collectable cards that are in the game (in
// shared/cards.js, which includes the Card Forge cards); retired cards left in the database
// don't count. New Forge clans appear after backend/scripts/sync_cards.mjs. Cached for a minute.
// Neutral cards have no pack: they drop from every clan's (economy/packOpener.js).
let _packs = { at: 0, list: [] };
async function validPacks() {
    if (Date.now() - _packs.at < 60_000) return _packs.list;
    try {
        const { packCardIds } = require('../economy/packOpener');
        const { rows } = await pool.query(
            `SELECT clan::text AS clan FROM cards WHERE card_type <> 'leader' AND art_url = ANY($1) AND clan::text <> 'neutral'
             GROUP BY clan HAVING COUNT(*) >= 3 ORDER BY MIN(created_at), clan`, [await packCardIds()]);
        _packs = { at: Date.now(), list: rows.map(r => r.clan) };
    } catch (err) {
        console.error('[Shop] Could not list packs:', err.message);
    }
    return _packs.list;
}

// ── GET /api/shop/packs — list available packs and player karat ───────────────
router.get('/packs', requireAuth, async (req, res) => {
    try {
        const { rows } = await pool.query(
            'SELECT karat, free_packs FROM players WHERE id = $1', [req.playerId]
        );
        res.json({
            karat: rows[0]?.karat ?? 0,
            freePacks: rows[0]?.free_packs ?? 0,
            contrabandOpen: contrabandSales,   // (false: the game crosses out PURCHASE CONTRABAND)
            packs: (await validPacks()).map(p => ({
                id:    p,
                name:  p.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase()),
                cost:  200,
                cards: 3,
                odds:  require('../economy/packOpener').packOdds(),   // {rarity: chance of one or better}
            })),
        });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// ── POST /api/shop/buy — purchase without opening ────────────────────────────
router.post('/buy', requireAuth, async (req, res) => {
    const { packType } = req.body;
    if (!(await validPacks()).includes(packType)) {
        return res.status(400).json({ error: 'Invalid pack type.' });
    }
    try {
        const result = await buyPack(req.playerId, packType);
        res.json(result);
    } catch (err) {
        const status = err.message.includes('Insufficient') ? 402 : 500;
        res.status(status).json({ error: err.message });
    }
});

// ── POST /api/shop/open — spend karat and open a pack immediately ─────────────
router.post('/open', requireAuth, async (req, res) => {
    const { packType, currency = 'karat' } = req.body;
    if (!(await validPacks()).includes(packType)) {
        return res.status(400).json({ error: 'Invalid pack type.' });
    }
    if (!['karat', 'contraband', 'free'].includes(currency)) {
        return res.status(400).json({ error: 'Invalid currency.' });
    }
    try {
        const result = await openPack(req.playerId, packType, currency);
        res.json(result);
    } catch (err) {
        const status = err.message.includes('Insufficient') ? 402 : 500;
        res.status(status).json({ error: err.message });
    }
});

// ── Starter decks: every clan's starter (shared/clans.js), its 40 cards, Hideout and leader ──
// Bought as often as you like: the cards go into the collection and a ready-made deck is added
// ("<Clan> Starter", or "<Clan> Starter 2", ... so a deck already there is never replaced).
const STARTER_COST = { karat: 800, contraband: 400 };
const clansLib = import('../../shared/clans.js');

router.get('/starters', requireAuth, async (_req, res) => {
    try {
        const { pickableClans, starterRecipe, clanBlurb } = await clansLib;
        res.json({ cost: STARTER_COST, starters: pickableClans().map(c => ({
            id: c.id, name: c.name, leader: starterRecipe(c.id).leader, blurb: clanBlurb(c.id) })) });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

router.post('/starter', requireAuth, async (req, res) => {
    const { clan, currency = 'karat' } = req.body || {};
    if (!['karat', 'contraband'].includes(currency)) return res.status(400).json({ error: 'Invalid currency.' });
    const { pickableClans, starterRecipe } = await clansLib;
    const info = pickableClans().find(c => c.id === clan);
    if (!info) return res.status(400).json({ error: 'There is no starter deck for that clan.' });
    const { seedStarter } = require('./onboarding');
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        const cost = STARTER_COST[currency];
        const { rows } = await client.query(
            `UPDATE players SET ${currency} = ${currency} - $1 WHERE id = $2 AND ${currency} >= $1 RETURNING karat, contraband`,
            [cost, req.playerId]);
        if (!rows.length) {
            await client.query('ROLLBACK');
            return res.status(402).json({ error: `Not enough ${currency === 'karat' ? 'Karat' : 'Contraband'}: a starter deck is ${cost}.` });
        }
        const { rows: decks } = await client.query('SELECT name FROM decks WHERE player_id = $1', [req.playerId]);
        const taken = new Set(decks.map(d => d.name));
        let name = `${info.name} Starter`;
        for (let k = 2; taken.has(name); k++) name = `${info.name} Starter ${k}`;
        await seedStarter(client, req.playerId, starterRecipe(info.id), info.name, false, name, true);
        await client.query('INSERT INTO player_starter_grants (player_id, clan) VALUES ($1, $2) ON CONFLICT DO NOTHING', [req.playerId, info.id]);
        await client.query('COMMIT');
        res.json({ deckName: name, newKarat: rows[0].karat, newContraband: rows[0].contraband });
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        console.error('[Shop] starter:', err.message);
        res.status(500).json({ error: 'Could not buy the starter deck.' });
    } finally {
        client.release();
    }
});

// ── Contraband bundles — the server is the only source of price and amount ───
// The client only ever names a bundleId; never trust an amount or price it sends.
const CONTRABAND_BUNDLES = {
    cb_500:   { contraband: 500,   priceCents: 499  },
    cb_1200:  { contraband: 1200,  priceCents: 999  },
    cb_2500:  { contraband: 2500,  priceCents: 1999 },
    cb_7000:  { contraband: 7000,  priceCents: 4999 },
    cb_15000: { contraband: 15000, priceCents: 9999 },
};

// Free grants without a real payment are only possible when explicitly opted
// into on a non-production server (local testing of the shop UI).
function devFreePurchases() {
    return process.env.NODE_ENV !== 'production' && process.env.DEV_FREE_PURCHASES === 'true';
}

// Buying Contraband with real money. Off until the game is released (docs/LAUNCH_CHECKLIST.md turns it
// on): the game shows the store crossed out, and every way to buy (card, Steam's wallet in routes/steam.js,
// the developer switch above) is refused here. Contraband a player already has spends as before.
let contrabandSales = false;
const SALES_CLOSED = 'Contraband goes on sale when the game is released.';

/** Is Contraband on sale? If not, and given the response, answers it with why. */
function salesOpen(res) {
    if (!contrabandSales && res) res.status(403).json({ error: SALES_CLOSED, code: 'sales_closed' });
    return contrabandSales;
}

// ── GET /api/shop/contraband — is Contraband on sale, and what's in each bundle? (the game's Contraband screen asks) ────
router.get('/contraband', requireAuth, (_req, res) => {
    res.json({
        open: contrabandSales, message: contrabandSales ? '' : SALES_CLOSED,
        bundles: Object.entries(CONTRABAND_BUNDLES).map(([id, b]) => ({ id, ...b })),   // (what the game writes on them)
    });
});

// ── POST /api/shop/contraband/create-intent — create Stripe PaymentIntent ────
router.post('/contraband/create-intent', requireAuth, async (req, res) => {
    if (!salesOpen(res)) return;
    const { bundleId } = req.body;
    const bundle = CONTRABAND_BUNDLES[bundleId];
    if (!bundle) return res.status(400).json({ error: 'Invalid bundle.' });
    try {
        const intent = await getStripe().paymentIntents.create({
            amount:   bundle.priceCents,
            currency: 'usd',
            metadata: { playerId: req.playerId, bundleId },
        });
        res.json({ clientSecret: intent.client_secret });
    } catch (err) {
        console.error('[shop/create-intent]', err.message);
        res.status(500).json({ error: 'Could not start payment.' });
    }
});

// ── POST /api/shop/contraband/purchase — verify payment, then grant once ─────
router.post('/contraband/purchase', requireAuth, async (req, res) => {
    if (!salesOpen(res)) return;
    const { paymentIntentId, bundleId } = req.body;

    let grantKey, grantBundleId;
    try {
        if (devFreePurchases()) {
            if (!CONTRABAND_BUNDLES[bundleId]) return res.status(400).json({ error: 'Invalid bundle.' });
            grantKey      = `dev_${req.playerId}_${Date.now()}_${Math.random().toString(36).slice(2)}`;
            grantBundleId = bundleId;
        } else {
            if (!process.env.STRIPE_SECRET_KEY) {
                return res.status(503).json({ error: 'Purchases are not available yet.' });
            }
            if (typeof paymentIntentId !== 'string' || !paymentIntentId) {
                return res.status(400).json({ error: 'Missing paymentIntentId.' });
            }
            const intent = await getStripe().paymentIntents.retrieve(paymentIntentId);
            const bundle = CONTRABAND_BUNDLES[intent.metadata?.bundleId];
            if (intent.status !== 'succeeded') {
                return res.status(402).json({ error: 'Payment not completed.' });
            }
            if (String(intent.metadata?.playerId) !== String(req.playerId)) {
                return res.status(403).json({ error: 'Payment does not belong to this account.' });
            }
            // Bundle comes from the intent the server created, and the amount
            // actually charged must match its price.
            if (!bundle || intent.amount_received !== bundle.priceCents || intent.currency !== 'usd') {
                return res.status(400).json({ error: 'Payment does not match a valid bundle.' });
            }
            grantKey      = intent.id;
            grantBundleId = intent.metadata.bundleId;
        }
    } catch (err) {
        console.error('[shop/purchase] verify', err.message);
        return res.status(500).json({ error: 'Could not verify payment.' });
    }

    try {
        const r = await grantContraband(grantKey, req.playerId, grantBundleId);
        if (!r) return res.status(409).json({ error: 'This payment has already been redeemed.' });
        res.json({ success: true, ...r, devMode: grantKey.startsWith('dev_') });
    } catch (err) {
        console.error('[shop/purchase] grant', err.message);
        res.status(500).json({ error: 'Purchase failed.' });
    }
});

/** Adds a bundle's Contraband once per payment (grantKey: a Stripe PaymentIntent, "steam:<order>"):
 *  → {contrabandGranted, newContraband}, or null if that payment was already granted. */
async function grantContraband(grantKey, playerId, bundleId) {
    const bundle = CONTRABAND_BUNDLES[bundleId];
    if (!bundle) throw new Error(`No bundle ${bundleId}`);
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        // One grant per payment: a replayed id inserts nothing
        const { rowCount } = await client.query(
            `INSERT INTO payment_grants (payment_intent_id, player_id, bundle_id, contraband)
             VALUES ($1, $2, $3, $4) ON CONFLICT (payment_intent_id) DO NOTHING`,
            [grantKey, playerId, bundleId, bundle.contraband]
        );
        if (!rowCount) {
            await client.query('ROLLBACK');
            return null;
        }
        const { rows } = await client.query(
            'UPDATE players SET contraband = contraband + $1 WHERE id = $2 RETURNING contraband',
            [bundle.contraband, playerId]
        );
        await client.query('COMMIT');
        return { contrabandGranted: bundle.contraband, newContraband: rows[0].contraband };
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        throw err;
    } finally {
        client.release();
    }
}

module.exports = router;
module.exports.CONTRABAND_BUNDLES = CONTRABAND_BUNDLES;
module.exports.grantContraband = grantContraband;
module.exports.salesOpen = salesOpen;
module.exports.setContrabandSales = (on) => { contrabandSales = !!on; };   // (tests)
