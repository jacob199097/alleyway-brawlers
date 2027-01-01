-- Story Mode's leaders (economy/story.js giveLeader): when a player got the leader an ending of a campaign wins, on the row of
-- that ending. Empty: not yet (they saw it before there was a leader to win: settlePrizes).
ALTER TABLE story_endings ADD COLUMN IF NOT EXISTS leader_at TIMESTAMPTZ;
