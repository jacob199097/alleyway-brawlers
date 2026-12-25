-- Ghosts (economy/ghosts.js): a player's own deck, played by the CPU against someone the queue has nobody for.
-- Whether they let theirs be used, how it has done, and what it did since they last looked.
ALTER TABLE players ADD COLUMN IF NOT EXISTS ghost_on BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE players ADD COLUMN IF NOT EXISTS ghost_wins INTEGER NOT NULL DEFAULT 0;
ALTER TABLE players ADD COLUMN IF NOT EXISTS ghost_losses INTEGER NOT NULL DEFAULT 0;
ALTER TABLE players ADD COLUMN IF NOT EXISTS ghost_new_wins INTEGER NOT NULL DEFAULT 0;
ALTER TABLE players ADD COLUMN IF NOT EXISTS ghost_new_losses INTEGER NOT NULL DEFAULT 0;
