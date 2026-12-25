-- Crew battles (economy/crewBattles.js): each week, two crews (or a crew and a street gang) against each other, the attacks
-- their members made, and who's been paid for them. A crew that's gone leaves its battle, with its badge, behind.
CREATE TABLE IF NOT EXISTS crew_battle_weeks (
    week       DATE        PRIMARY KEY,               -- the Monday it starts (UTC): this week's battles have been drawn
    drawn_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS crew_battles (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    week       DATE        NOT NULL,
    crew_a     UUID        REFERENCES crews(id) ON DELETE SET NULL,
    crew_b     UUID        REFERENCES crews(id) ON DELETE SET NULL,   -- (null: a street gang, or a crew that's gone)
    a          JSONB       NOT NULL,                  -- their badges as they were drawn: {name, tag, color, shape}
    b          JSONB       NOT NULL,
    size_a     SMALLINT    NOT NULL,                  -- members when it was drawn (the smaller side decides how many attacks count)
    size_b     SMALLINT    NOT NULL,
    gang       SMALLINT,                              -- a street gang: the stars it will have by the end
    result     TEXT        CHECK (result IN ('a', 'b', 'draw')),      -- once the week is over
    stars_a    INTEGER,
    stars_b    INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS crew_battles_a ON crew_battles (week, crew_a);
CREATE UNIQUE INDEX IF NOT EXISTS crew_battles_b ON crew_battles (week, crew_b);
CREATE TABLE IF NOT EXISTS crew_battle_attacks (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    battle_id   UUID        NOT NULL REFERENCES crew_battles(id) ON DELETE CASCADE,
    side        CHAR(1)     NOT NULL CHECK (side IN ('a', 'b')),
    player_id   UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    kind        TEXT        NOT NULL CHECK (kind IN ('raid', 'street')),   -- one of the week's attacks, or a rival met online
    target      TEXT        NOT NULL,                 -- the rival's player id, or 'gang:<n>'
    target_name TEXT        NOT NULL,
    stars       SMALLINT,                             -- null: still being fought
    morale      INTEGER,
    at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (battle_id, player_id, kind, target)
);
CREATE INDEX IF NOT EXISTS crew_battle_attacks_player ON crew_battle_attacks (player_id, at);
CREATE TABLE IF NOT EXISTS crew_battle_claims (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    week       DATE        NOT NULL,
    karat      INTEGER     NOT NULL,
    claimed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, week)
);
