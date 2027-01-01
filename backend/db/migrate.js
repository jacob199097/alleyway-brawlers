'use strict';

/**
 * Brings the database up to date when the server starts. Each file only adds what's missing
 * (ADD COLUMN IF NOT EXISTS, CREATE TABLE IF NOT EXISTS), so running it every start is safe.
 * Add new files to the end of the list.
 */

const fs = require('fs');
const path = require('path');

const FILES = ['migrate_progression.sql', 'migrate_retire_classic_back.sql', 'migrate_level_rewards.sql', 'migrate_card_avatars.sql', 'migrate_mastery_challenge.sql', 'migrate_last_played.sql', 'migrate_daily.sql', 'migrate_deck_hideout.sql', 'migrate_account_deletion.sql', 'migrate_turf.sql', 'migrate_steam.sql', 'migrate_avatar_gifts.sql', 'migrate_veterans_territory.sql', 'migrate_starter_grants.sql', 'migrate_auction.sql', 'migrate_seasons.sql', 'migrate_site_visits.sql', 'migrate_deck_size.sql', 'migrate_push.sql', 'migrate_news.sql', 'migrate_contracts.sql', 'migrate_animated_cards.sql', 'migrate_showcase.sql', 'migrate_veteran_quests.sql', 'migrate_season_honours.sql', 'migrate_story.sql', 'migrate_story_routes.sql', 'migrate_crews.sql', 'migrate_puzzles.sql', 'migrate_ghosts.sql', 'migrate_deck_records.sql', 'migrate_variants.sql', 'migrate_crew_battles.sql', 'migrate_cover_sales.sql', 'migrate_showcase_looks.sql', 'migrate_dealers.sql', 'migrate_banner.sql', 'migrate_new_cards.sql', 'migrate_events.sql', 'migrate_live_matches.sql', 'migrate_sessions.sql', 'migrate_story_prizes.sql', 'migrate_wanted.sql', 'migrate_starter_versions.sql', 'migrate_story_leaders.sql'];

async function migrate(pool) {
    for (const f of FILES) {
        await pool.query(fs.readFileSync(path.join(__dirname, f), 'utf8'));
    }
}

/** Is it only that the database isn't up: starting, stopping, or restarting (an update of the machine)? */
const NOT_UP = new Set(['57P01', '57P02', '57P03', 'ECONNREFUSED', 'ECONNRESET', 'ENOENT', 'ETIMEDOUT', 'EAI_AGAIN', 'ENOTFOUND']);
const notUp = (err) => (NOT_UP.has(err && err.code) && err.syscall !== 'open') || /connection terminated|timeout exceeded when trying to connect/i.test((err && err.message) || '');

/** migrate(), but a database that isn't up yet is waited for, as long as it takes. Anything else that's wrong is thrown. */
async function migrateWhenUp(pool, { every = 2000, log = console } = {}) {
    for (let waited = 0; ; waited += every) {
        try {
            await migrate(pool);
            if (waited) log.log(`[Server] The database is up (after about ${Math.round(waited / 1000)} s).`);
            return;
        } catch (err) {
            if (!notUp(err)) throw err;
            if (!waited) log.error(`[Server] The database isn't up yet, waiting for it: ${err.message}`);
            await new Promise((done) => setTimeout(done, every));
        }
    }
}

module.exports = { migrate, migrateWhenUp };
