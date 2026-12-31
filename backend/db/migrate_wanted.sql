-- The cards a player is after (economy/wanted.js): game card ids, the last one asked for first.
ALTER TABLE players ADD COLUMN IF NOT EXISTS wanted TEXT[] NOT NULL DEFAULT '{}';
