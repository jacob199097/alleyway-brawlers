-- The Daily Puzzle (economy/puzzle.js): each player's days: which puzzle, the tries it took, when they solved it
CREATE TABLE IF NOT EXISTS player_puzzles (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    day        DATE        NOT NULL,              -- UTC
    puzzle     INTEGER     NOT NULL,              -- its id in shared/puzzles.json
    tries      INTEGER     NOT NULL DEFAULT 0,    -- turns that ended without the win
    moves      INTEGER,                           -- how many the winning turn took
    solved_at  TIMESTAMPTZ,
    PRIMARY KEY (player_id, day)
);
CREATE INDEX IF NOT EXISTS player_puzzles_day ON player_puzzles (day);
