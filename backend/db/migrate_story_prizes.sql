-- Story Mode's prize cards (economy/story.js givePrize): when a player got the card for finishing a campaign, on the row of
-- its last mission. Empty: not yet (they haven't won it, or won it before there was a card: settlePrizes).
ALTER TABLE story_progress ADD COLUMN IF NOT EXISTS prize_at TIMESTAMPTZ;
