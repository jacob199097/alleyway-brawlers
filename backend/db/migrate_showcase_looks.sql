-- How each card in the profile showcase is shown (economy/showcase.js): {game card id: {"anim": true|false, "cover": style or ""}}.
-- A card that isn't in it is shown as its owner's copy looks: animated if they own that, in the cover it wears.
ALTER TABLE players ADD COLUMN IF NOT EXISTS showcase_looks JSONB NOT NULL DEFAULT '{}';
