-- Cards a player has got but not looked at yet, marked NEW! in the deck builder and the Card Library until they are
-- (routes/profile.js inventory/seen). What everyone already had when this was added counts as seen; what comes after doesn't.
ALTER TABLE player_inventory ADD COLUMN IF NOT EXISTS seen BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE player_inventory ALTER COLUMN seen SET DEFAULT FALSE;
