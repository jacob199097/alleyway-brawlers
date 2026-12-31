'use strict';

/**
 * STARTER DECKS THAT CHANGE: when a clan's starter (shared/clans.js) isn't what it was, everyone who was given it gets the change,
 * as the server starts (server.js), once for each version (player_starter_grants.version):
 *   - the cards the new one needs, topped up in their collection: nobody loses a card, nobody gets more than the deck holds;
 *   - a starter they've never changed (its cards are exactly one we gave out: shared/starters_given.json) becomes the new one: the same
 *     deck, so its record, its name, its leader and being the active one all stay;
 *   - one they've made their own isn't touched: the new one is put beside it ("Nebula Starter 2");
 *   - one they've deleted stays deleted: only the cards;
 *   - a mail says so.
 * A starter whose cards aren't in the database yet (scripts/sync_cards.mjs hasn't run) waits for the next start.
 */

const { pool } = require('../db/pool');

const lib = Promise.all([import('../../shared/clans.js'), import('../../shared/startersGiven.js')])
    .then(([clans, given]) => ({ ...clans, ...given }));

/** Writes down that a player has been given a clan's starter as it is now. */
async function record(client, playerId, recipe) {
    const { starterVersion } = await lib;
    await client.query(
        `INSERT INTO player_starter_grants (player_id, clan, version) VALUES ($1, $2, $3)
         ON CONFLICT (player_id, clan) DO UPDATE SET version = EXCLUDED.version`,
        [playerId, recipe.clan, starterVersion(recipe)]);
}

/** The recipe's cards in the database ({game id: database id}), or null while some aren't there yet. */
async function cardIds(client, recipe) {
    const ids = [...new Set([recipe.leader, ...recipe.deck.map(([id]) => id), ...recipe.hideout.map(([id]) => id)].filter(Boolean))];
    const { rows } = await client.query('SELECT id, art_url FROM cards WHERE art_url = ANY($1::text[])', [ids]);
    return new Set(rows.map(r => r.art_url)).size === ids.length ? Object.fromEntries(rows.map(r => [r.art_url, r.id])) : null;
}

/** A deck's cards and Hideout set to the recipe's. */
async function fill(client, deckId, recipe, dbId) {
    await client.query('DELETE FROM deck_cards WHERE deck_id = $1', [deckId]);
    await client.query('DELETE FROM deck_hideout WHERE deck_id = $1', [deckId]);
    for (const [id, copies] of recipe.deck) {
        await client.query('INSERT INTO deck_cards (deck_id, card_id, copies) VALUES ($1, $2, $3)', [deckId, dbId[id], copies]);
    }
    for (const [id, copies] of recipe.hideout) {
        await client.query('INSERT INTO deck_hideout (deck_id, card_id, copies) VALUES ($1, $2, $3)', [deckId, dbId[id], Math.min(3, copies)]);
    }
}

/** One player's starters brought up to date: [{clan, name, cards: copies they got, updated: [deck names], added: the new deck's name}]. */
async function refresh(playerId, { given = null } = {}) {
    const { pickableClans, starterRecipe, starterVersion, deckMark, readGiven } = await lib;
    given = given || readGiven();
    const news = [];
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        const { rows: grants } = await client.query('SELECT clan, version FROM player_starter_grants WHERE player_id = $1 FOR UPDATE', [playerId]);
        const old = pickableClans().filter(c => grants.some(g => g.clan === c.id && g.version !== starterVersion(starterRecipe(c.id))));
        if (!old.length) { await client.query('ROLLBACK'); return news; }
        const { rows: decks } = await client.query(
            `SELECT d.id, d.name, d.leader_card_id, COALESCE(json_agg(json_build_array(c.art_url, dc.copies)) FILTER (WHERE c.id IS NOT NULL), '[]') AS cards
             FROM decks d LEFT JOIN deck_cards dc ON dc.deck_id = d.id LEFT JOIN cards c ON c.id = dc.card_id
             WHERE d.player_id = $1 GROUP BY d.id ORDER BY d.created_at`, [playerId]);
        for (const deck of decks) deck.mark = deckMark(deck.cards);
        const taken = new Set(decks.map(d => d.name));
        for (const clan of old) {
            const recipe = starterRecipe(clan.id), dbId = await cardIds(client, recipe);
            if (!dbId) continue;   // (its cards aren't there yet: the next start)
            const did = { clan: clan.id, name: clan.name, cards: 0, updated: [], added: '' };

            const needs = new Map();
            for (const [id, n] of [...recipe.deck, ...recipe.hideout, ...(recipe.leader ? [[recipe.leader, 1]] : [])]) needs.set(id, Math.max(n, needs.get(id) || 0));
            const { rows: own } = await client.query('SELECT card_id, quantity FROM player_inventory WHERE player_id = $1', [playerId]);
            const have = Object.fromEntries(own.map(r => [r.card_id, r.quantity]));
            for (const [id, n] of needs) {
                const short = n - (have[dbId[id]] || 0);
                if (short <= 0) continue;
                did.cards += short;
                await client.query(   // (a card they never had is NEW! to them)
                    `INSERT INTO player_inventory (player_id, card_id, quantity, seen) VALUES ($1, $2, $3, FALSE)
                     ON CONFLICT (player_id, card_id) DO UPDATE SET quantity = GREATEST(player_inventory.quantity, EXCLUDED.quantity)`,
                    [playerId, dbId[id], n]);
            }

            const now = deckMark(recipe.deck), before = new Set(given[clan.id] || []);
            const same = decks.filter(d => d.mark === now || before.has(d.mark));
            for (const deck of same) {
                await fill(client, deck.id, recipe, dbId);
                await client.query(
                    'UPDATE decks SET leader_card_id = COALESCE(leader_card_id, $2), hideout_set = TRUE, updated_at = NOW() WHERE id = $1',
                    [deck.id, recipe.leader ? dbId[recipe.leader] : null]);
                if (deck.mark !== now) did.updated.push(deck.name);
            }
            const starter = `${clan.name} Starter`;
            if (!same.length && taken.has(starter)) {
                let name = starter;
                for (let k = 2; taken.has(name); k++) name = `${starter} ${k}`;
                const { rows: [deck] } = await client.query(
                    'INSERT INTO decks (player_id, name, is_active, leader_card_id, hideout_set) VALUES ($1, $2, FALSE, $3, TRUE) RETURNING id',
                    [playerId, name, recipe.leader ? dbId[recipe.leader] : null]);
                await fill(client, deck.id, recipe, dbId);
                taken.add(name);
                did.added = name;
            }
            await record(client, playerId, recipe);
            if (did.cards || did.updated.length || did.added) news.push(did);
        }
        await client.query('COMMIT');
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        throw err;
    } finally {
        client.release();
    }
    return news;
}

/** The mail about it. */
function letter(news) {
    const lines = news.map(({ name, cards, updated, added }) => {
        const said = [];
        if (updated.length) said.push(`${updated.join(' and ')} ${updated.length === 1 ? 'is' : 'are'} the new version now`);
        if (added) said.push(`you've changed yours, so it stays just as it is, and the new version is beside it as ${added}`);
        if (cards) said.push(`${cards} new ${cards === 1 ? 'card' : 'cards'} for your collection`);
        return `• ${name}: ${said.join('; ')}.`;
    });
    return {
        subject: 'Your starter decks have new cards',
        body: `The starter decks have changed, and yours change with them. You keep every card you had.\n\n${lines.join('\n')}\n\n` +
              'Decks keep their records, and the deck you play with is still the one you picked. Have a look in the Deck Builder.',
    };
}

/** As the server starts: everyone whose starters are older than today's. Returns how many players had something changed. */
async function refreshEveryone() {
    const { sendMail } = require('../routes/mail');
    const { pickableClans, starterRecipe, starterVersion } = await lib;
    const today = pickableClans().map(c => `${c.id}:${starterVersion(starterRecipe(c.id))}`);
    const { rows } = await pool.query(
        `SELECT DISTINCT player_id AS id FROM player_starter_grants
         WHERE clan = ANY($1::text[]) AND NOT (clan || ':' || COALESCE(version, '') = ANY($2::text[]))`,
        [pickableClans().map(c => c.id), today]);
    let players = 0;
    for (const { id } of rows) {
        try {
            const news = await refresh(id);
            if (!news.length) continue;
            players += 1;
            await sendMail(id, letter(news));
        } catch (err) {
            console.error(`[Starters] bringing ${id}'s up to date:`, err.message);
        }
    }
    if (players) console.log(`[Starters] The new starter decks went to ${players} player${players === 1 ? '' : 's'}`);
    return players;
}

module.exports = { record, refresh, refreshEveryone, letter };
