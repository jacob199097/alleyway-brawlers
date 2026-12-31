'use strict';

const router          = require('express').Router();
const { requireAuth } = require('./middleware');
const { pool }        = require('../db/pool');
const achievements    = require('../economy/achievements');
const { leaderboard } = require('../economy/leaderboard');
const mastery         = require('../economy/mastery');
const veterans        = require('../economy/veterans');
const seasons         = require('../economy/seasons');   // (a season border's rank)
const showcase        = require('../economy/showcase');
const wanted          = require('../economy/wanted');
const variants        = require('../economy/variants');
const crews           = require('../economy/crews');
const ghosts          = require('../economy/ghosts');

// ── GET /api/profile/me ───────────────────────────────────────────────────────
router.get('/me', requireAuth, async (req, res) => {
    try {
        const { rows } = await pool.query(
            `SELECT p.id, p.username, p.email, p.karat, p.contraband, p.level, p.xp,
                    p.rank, p.rank_points, p.wins, p.losses, p.draws,
                    p.avatar_url, p.profile_bio, p.chosen_clan, p.created_at, p.last_played_at,
                    p.dust, p.title AS title_id, p.card_back, p.border, p.banner, p.free_packs, p.first_win_date,
                    p.steam_id IS NOT NULL AS steam_linked, p.password_hash IS NOT NULL AS has_password,
                    -- Collection completion %
                    (
                        SELECT COUNT(DISTINCT pi.card_id)::float /
                               NULLIF((SELECT COUNT(*) FROM cards), 0) * 100
                        FROM player_inventory pi
                        WHERE pi.player_id = p.id
                    ) AS collection_pct
             FROM players p WHERE p.id = $1`,
            [req.playerId]
        );
        if (!rows.length) return res.status(404).json({ error: 'Player not found.' });
        // Whether today's first-win bonus is still there (decided as economy/postMatch.js does)
        const { first_win_date: fw, ...me } = rows[0];
        const firstWinReady = (fw ? fw.toISOString().slice(0, 10) : null) !== new Date().toISOString().slice(0, 10);
        res.json({ ...me, first_win_ready: firstWinReady, first_win_xp: require('../economy/postMatch').FIRST_WIN_BONUS_XP,
            rank_next: require('../economy/postMatch').rankNext(me.rank_points), title: await achievements.titleText(me.title_id, req.playerId),
            border_tier: await seasons.borderTier(req.playerId, me.border).catch(() => null),
            crew: await crews.badge(req.playerId).catch(() => null), wanted: await wanted.get(req.playerId).catch(() => []),
            ghost: await ghosts.mine(req.playerId).catch(() => null),
            most_played: await mastery.mostPlayed(req.playerId).catch(() => null), showcase: await showcase.get(req.playerId).catch(() => []),
            showcase_looks: await showcase.looks(req.playerId).catch(() => ({})) });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// ── GET /api/profile/leaderboard — the top 50 by Rank Points, and where you stand ─────────────────
router.get('/leaderboard', requireAuth, async (req, res) => {
    try {
        res.json(await leaderboard(req.playerId, 50));
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// ── GET /api/profile/player/:id — a friend's profile (only what anyone may see: no currencies) ──
router.get('/player/:id', requireAuth, async (req, res) => {
    const id = String(req.params.id || '');
    if (!/^[0-9a-f-]{36}$/i.test(id)) return res.status(400).json({ error: 'Unknown player.' });
    try {
        if (id !== req.playerId) {
            const { rowCount } = await pool.query(
                `SELECT 1 FROM friendships WHERE status = 'accepted'
                   AND ((requester_id = $1 AND addressee_id = $2) OR (requester_id = $2 AND addressee_id = $1))`,
                [req.playerId, id]);
            if (!rowCount && !await crews.together(req.playerId, id)) return res.status(403).json({ error: "You can only see your friends' and crewmates' profiles." });
        }
        const { rows } = await pool.query(
            `SELECT p.id, p.username, p.level, p.xp, p.rank, p.rank_points, p.wins, p.losses, p.draws,
                    p.avatar_url, p.profile_bio, p.chosen_clan, p.created_at, p.title AS title_id, p.border,
                    p.card_back, p.banner, p.is_online, p.last_played_at,
                    (SELECT COUNT(*)::int FROM player_achievements pa WHERE pa.player_id = p.id) AS achievements,
                    (
                        SELECT COUNT(DISTINCT pi.card_id)::float /
                               NULLIF((SELECT COUNT(*) FROM cards), 0) * 100
                        FROM player_inventory pi
                        WHERE pi.player_id = p.id
                    ) AS collection_pct
             FROM players p WHERE p.id = $1`, [id]);
        if (!rows.length) return res.status(404).json({ error: 'Player not found.' });
        // Their clan mastery (no reward lists), their best cards (most card XP: economy/veterans.js) and
        // the clan they play most
        const ms = (await mastery.overview(id).catch(() => [])).map(m => ({ clan: m.clan, name: m.name, color: m.color, level: m.level,
            max: m.max, xp: m.xp, floor: m.floor, next: m.next, games: m.games, wins: m.wins }));
        const vet = await veterans.overview(id).catch(() => ({ cards: {} }));
        const best = Object.entries(vet.cards).sort((a, b) => b[1].xp - a[1].xp).slice(0, 5)
            .map(([cardId, v]) => ({ id: cardId, plays: v.plays, wins: v.wins, tier: v.tier }));
        res.json({ ...rows[0], title: await achievements.titleText(rows[0].title_id, id), border_tier: await seasons.borderTier(id, rows[0].border).catch(() => null),
            rank_next: require('../economy/postMatch').rankNext(rows[0].rank_points), mastery: ms, best_cards: best, crew: await crews.badge(id).catch(() => null),
            most_played: await mastery.mostPlayed(id).catch(() => null), showcase: await showcase.get(id).catch(() => []), showcase_looks: await showcase.looks(id).catch(() => ({})),
            covers: await variants.worn(id).catch(() => ({})) });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// ── PATCH /api/profile/me — update bio / avatar ───────────────────────────────
router.patch('/me', requireAuth, async (req, res) => {
    const { bio, avatarUrl } = req.body;
    const updates = [];
    const params  = [];

    if (bio !== undefined) {
        if (bio.length > 200) return res.status(400).json({ error: 'Bio max 200 chars.' });
        params.push(bio);
        updates.push(`profile_bio = $${params.length}`);
    }
    if (avatarUrl !== undefined) {
        // Avatars are unlocked by achievements, so the check lives there
        try {
            const r = await achievements.equip(req.playerId, { avatar: avatarUrl });
            if (r.error) return res.status(400).json(r);
        } catch (err) {
            return res.status(500).json({ error: err.message });
        }
        if (bio === undefined) return res.json({ success: true });
    }
    if (!updates.length) return res.status(400).json({ error: 'Nothing to update.' });

    params.push(req.playerId);
    try {
        await pool.query(
            `UPDATE players SET ${updates.join(', ')} WHERE id = $${params.length}`,
            params
        );
        res.json({ success: true });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

// ── PUT /api/profile/showcase — the cards shown off on your profile and in the match intro ─────────────
//   { cards: [gameId, ...], looks: {gameId: {anim, cover}} } (up to 3, cards you own; looks: animated or still, which of your covers)
//   → { showcase: [gameId, ...], showcase_looks: {gameId: {anim, cover}} }
router.put('/showcase', requireAuth, async (req, res) => {
    try {
        const { cards, looks } = req.body || {};
        const saved = await showcase.set(req.playerId, cards, looks);
        res.json({ showcase: saved, showcase_looks: await showcase.looks(req.playerId, saved) });
    } catch (err) {
        if (err instanceof showcase.ShowcaseError) return res.status(400).json({ error: err.message });
        res.status(500).json({ error: 'Something went wrong. Try again.' });
    }
});

// ── PUT /api/profile/wanted — a card you're after, or not any more: { card, on } → { wanted: [gameId, ...] } ──────
router.put('/wanted', requireAuth, async (req, res) => {
    try {
        const { card, on } = req.body || {};
        res.json({ wanted: await wanted.set(req.playerId, card, on) });
    } catch (err) {
        if (err instanceof wanted.WantedError) return res.status(400).json({ error: err.message });
        res.status(500).json({ error: 'Something went wrong. Try again.' });
    }
});

// ── PUT /api/profile/ghost — let your deck stand in when nobody's in the queue, or not: { on } → { ghost } ────
router.put('/ghost', requireAuth, async (req, res) => {
    try {
        res.json({ ghost: await ghosts.allow(req.playerId, (req.body || {}).on) });
    } catch (err) {
        res.status(500).json({ error: 'Something went wrong. Try again.' });
    }
});

// ── POST /api/profile/ghost/told — the game has shown how it did: { wins, losses } ────────────────────
router.post('/ghost/told', requireAuth, async (req, res) => {
    try {
        await ghosts.told(req.playerId, req.body || {});
        res.json({ success: true });
    } catch (err) {
        res.status(500).json({ error: 'Something went wrong. Try again.' });
    }
});

// ── GET /api/profile/inventory ────────────────────────────────────────────────
router.get('/inventory', requireAuth, async (req, res) => {
    try {
        const { rows } = await pool.query(
            `SELECT c.id, c.name, c.clan, c.clan_tag, c.card_type, c.subtype, c.level,
                    c.authority, c.attack, c.defense, c.rarity, c.art_url,
                    c.effect_text, c.flavour_text,
                    pi.quantity, NOT pi.seen AS fresh
             FROM   player_inventory pi
             JOIN   cards c ON c.id = pi.card_id
             WHERE  pi.player_id = $1
             ORDER  BY c.rarity DESC, c.name`,
            [req.playerId]
        );
        res.json(rows);
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

/** The player has looked at these cards (game IDs): no longer NEW! → how many that changed */
async function markSeen(playerId, cards) {
    const ids = [...new Set((Array.isArray(cards) ? cards : []).filter(c => typeof c === 'string' && c.length <= 64))].slice(0, 1000);
    if (!ids.length) return 0;
    const { rowCount } = await pool.query(
        `UPDATE player_inventory pi SET seen = TRUE FROM cards c
         WHERE c.id = pi.card_id AND pi.player_id = $1 AND NOT pi.seen AND c.art_url = ANY($2::text[])`, [playerId, ids]);
    return rowCount;
}

// ── POST /api/profile/inventory/seen {cards: [gameId]} — the NEW! ones the player has now looked at ───────────
router.post('/inventory/seen', requireAuth, async (req, res) => {
    try {
        res.json({ seen: await markSeen(req.playerId, (req.body || {}).cards) });
    } catch (err) {
        res.status(500).json({ error: err.message });
    }
});

module.exports = router;
module.exports.markSeen = markSeen;
