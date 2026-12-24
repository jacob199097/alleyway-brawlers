-- Story Mode's roads (economy/story.js): the way each player's latest time through a campaign went, and the
-- endings they've seen. (story_progress keeps every mission they've ever cleared.)
CREATE TABLE IF NOT EXISTS story_runs (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    clan       TEXT        NOT NULL,                  -- the campaign (godot/data/story.json)
    path       SMALLINT[]  NOT NULL DEFAULT '{}',     -- the missions won this time, in order
    next       SMALLINT,                              -- the one they chose after it (null: not asked yet)
    ending     TEXT,                                  -- how it ended (null: it hasn't)
    runs       INTEGER     NOT NULL DEFAULT 1,        -- times through, this one included
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, clan)
);
CREATE TABLE IF NOT EXISTS story_endings (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    clan       TEXT        NOT NULL,
    ending     TEXT        NOT NULL,
    seen_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, clan, ending)
);
