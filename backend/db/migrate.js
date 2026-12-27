'use strict';

/**
 * Brings the database up to date when the server starts. Each file only adds what's missing
 * (ADD COLUMN IF NOT EXISTS, CREATE TABLE IF NOT EXISTS), so running it every start is safe.
 * Add new files to the end of the list.
 */

const fs = require('fs');
const path = require('path');

const FILES = ['migrate_progression.sql', 'migrate_retire_classic_back.sql', 'migrate_level_rewards.sql', 'migrate_card_avatars.sql', 'migrate_mastery_challenge.sql', 'migrate_last_played.sql', 'migrate_daily.sql', 'migrate_deck_hideout.sql', 'migrate_account_deletion.sql', 'migrate_turf.sql', 'migrate_steam.sql', 'migrate_avatar_gifts.sql', 'migrate_veterans_territory.sql', 'migrate_starter_grants.sql', 'migrate_auction.sql', 'migrate_seasons.sql', 'migrate_site_visits.sql', 'migrate_deck_size.sql', 'migrate_push.sql', 'migrate_news.sql', 'migrate_contracts.sql', 'migrate_animated_cards.sql', 'migrate_showcase.sql', 'migrate_veteran_quests.sql', 'migrate_season_honours.sql', 'migrate_story.sql', 'migrate_story_routes.sql', 'migrate_crews.sql', 'migrate_puzzles.sql', 'migrate_ghosts.sql', 'migrate_deck_records.sql', 'migrate_variants.sql', 'migrate_crew_battles.sql', 'migrate_cover_sales.sql', 'migrate_showcase_looks.sql', 'migrate_dealers.sql', 'migrate_banner.sql', 'migrate_new_cards.sql', 'migrate_events.sql'];

async function migrate(pool) {
    for (const f of FILES) {
        await pool.query(fs.readFileSync(path.join(__dirname, f), 'utf8'));
    }
}

module.exports = { migrate };
