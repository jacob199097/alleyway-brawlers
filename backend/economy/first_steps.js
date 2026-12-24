'use strict';

/**
 * FIRST STEPS: what a new player does first, one after another, each paid once: the tutorial, opening the pack it
 * gives, a first win, a first Story Mode mission, level 3. They take the top half of the main menu's quests until all are
 * claimed (GET /api/quests `first`; screens/main_menu.gd, whose GO button leads to each one), then the usual
 * goals show there. Claimed like quests (player_quest_claims, ids "first_...": the launch wipe clears them).
 * Players from before them (10 wins and none claimed) don't get them.
 */

const { counters, best } = require('./counters');

// go: where the menu's GO leads (main_menu.gd FIRST_GO)
const STEPS = [
    { id: 'first_tutorial', label: 'Play the Tutorial',        stat: 'tutorial_done',  target: 1, go: 'tutorial', reward: { packs: 1 } },
    { id: 'first_pack',     label: 'Open Your Free Pack',      stat: 'packs',          target: 1, go: 'shop',     reward: { karat: 100 } },
    { id: 'first_match',    label: 'Win a Match vs CPU',       stat: 'wins',           target: 1, go: 'cpu',      reward: { karat: 100 } },
    { id: 'first_story',    label: 'Win a Story Mode Mission', stat: 'story_chapters', target: 1, go: 'story',    reward: { karat: 100, dust: 100 } },
    { id: 'first_level',    label: 'Reach Level 3',            stat: 'level',          target: 3, go: 'fight',    reward: { packs: 1 } },
];
const OLD_HAND_WINS = 10;

const db = () => require('../db/pool').pool;
const isStep = (id) => STEPS.some(s => s.id === id);

/** Every step with where the player is at: [{id, label, target, go, reward, progress, claimed}], or [] once
 *  they're all claimed (or for a player from before them). */
async function overview(playerId, client = db()) {
    const { rows: [p] } = await client.query('SELECT wins, level FROM players WHERE id = $1', [playerId]);
    const totals = await counters(client, playerId);
    const { rows } = await client.query("SELECT quest_id FROM player_quest_claims WHERE player_id = $1 AND quest_id LIKE 'first\\_%'", [playerId]);
    const claimed = new Set(rows.map(r => r.quest_id));
    if (!p || STEPS.every(s => claimed.has(s.id)) || (!claimed.size && p.wins >= OLD_HAND_WINS)) return [];
    const at = { ...totals, wins: p.wins, level: p.level };
    return STEPS.map(s => ({ id: s.id, label: s.label, target: s.target, go: s.go, reward: s.reward,
        progress: Math.min(s.target, Number(at[s.stat]) || 0), claimed: claimed.has(s.id) }));
}

/** Pays a step that's done → { reward, karat, dust, contraband, free_packs }, or { error }. */
async function claim(playerId, id) {
    const client = await db().connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        const step = (await overview(playerId, client)).find(s => s.id === id);
        const error = !step ? 'Unknown quest.' : step.claimed ? 'Already claimed.' : step.progress < step.target ? 'Quest not yet complete.' : '';
        if (error) {
            await client.query('ROLLBACK');
            return { error };
        }
        await client.query('INSERT INTO player_quest_claims (player_id, quest_id) VALUES ($1, $2)', [playerId, id]);
        const { rows: [p] } = await client.query(
            `UPDATE players SET karat = karat + $2, dust = dust + $3, free_packs = free_packs + $4 WHERE id = $1
             RETURNING karat, dust, contraband, free_packs`,
            [playerId, step.reward.karat || 0, step.reward.dust || 0, step.reward.packs || 0]);
        await client.query('COMMIT');
        return { reward: step.reward, ...p };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

/** The tutorial, played to its end: remembered, and its step paid there and then → claim()'s answer (error: nothing to pay). */
async function tutorialDone(playerId) {
    await best(db(), playerId, 'tutorial_done', 1);
    return claim(playerId, 'first_tutorial');
}

module.exports = { STEPS, isStep, overview, claim, tutorialDone };
