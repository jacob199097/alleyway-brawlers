-- The picture across a player's profile and along their panel in a match (economy/achievements.js equip): 'card:<game id>' of a card
-- they own, 'arena:<id>', one of their profile pictures' keys, or 'none'. NULL: their profile picture's card, as it always was.
ALTER TABLE players ADD COLUMN IF NOT EXISTS banner TEXT;
