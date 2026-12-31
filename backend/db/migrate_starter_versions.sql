-- Which version of a clan's starter deck a player was last given (shared/startersGiven.js starterVersion). When the starter
-- changes, economy/starters.js brings those who have an older one up to date. NULL: given before this was kept.
ALTER TABLE player_starter_grants ADD COLUMN IF NOT EXISTS version TEXT;
