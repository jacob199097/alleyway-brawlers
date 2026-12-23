-- Story Mode (economy/story.js): each player's attempts and clears of each chapter
CREATE TABLE IF NOT EXISTS story_progress (
    player_id        UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    clan             TEXT        NOT NULL,              -- the campaign (godot/data/story.json)
    chapter          SMALLINT    NOT NULL,
    clears           INTEGER     NOT NULL DEFAULT 0,
    attempts         INTEGER     NOT NULL DEFAULT 0,
    first_cleared_at TIMESTAMPTZ,
    PRIMARY KEY (player_id, clan, chapter)
);
