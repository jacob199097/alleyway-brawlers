-- Crews (economy/crews.js): players who run together. Their members, who's invited or asking to join, the
-- influence each member won for their crew in each district each week, and the weekly payouts claimed.
CREATE TABLE IF NOT EXISTS crews (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name       TEXT        NOT NULL,
    tag        TEXT        NOT NULL,                  -- 2 to 4 letters or digits, on its badge
    color      TEXT        NOT NULL,                  -- its badge's colour, '#rrggbb'
    shape      SMALLINT    NOT NULL DEFAULT 0,        -- its badge's shape
    open       BOOLEAN     NOT NULL DEFAULT TRUE,     -- anyone can join (else they ask)
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS crews_name_key ON crews (LOWER(name));
CREATE UNIQUE INDEX IF NOT EXISTS crews_tag_key ON crews (tag);
CREATE TABLE IF NOT EXISTS crew_members (
    player_id  UUID        PRIMARY KEY REFERENCES players(id) ON DELETE CASCADE,   -- (one crew at a time)
    crew_id    UUID        NOT NULL REFERENCES crews(id) ON DELETE CASCADE,
    role       TEXT        NOT NULL DEFAULT 'member' CHECK (role IN ('boss', 'captain', 'member')),
    joined_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS crew_members_crew ON crew_members (crew_id);
CREATE TABLE IF NOT EXISTS crew_requests (
    crew_id    UUID        NOT NULL REFERENCES crews(id) ON DELETE CASCADE,
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    kind       TEXT        NOT NULL CHECK (kind IN ('invite', 'request')),   -- the crew asked them, or they asked the crew
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (crew_id, player_id)
);
CREATE INDEX IF NOT EXISTS crew_requests_player ON crew_requests (player_id);
CREATE TABLE IF NOT EXISTS crew_influence (
    week       DATE        NOT NULL,                  -- the Monday it starts (UTC), as territory_influence
    crew_id    UUID        NOT NULL REFERENCES crews(id) ON DELETE CASCADE,
    district   TEXT        NOT NULL,
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    points     INTEGER     NOT NULL DEFAULT 0,
    PRIMARY KEY (week, crew_id, district, player_id)
);
CREATE INDEX IF NOT EXISTS crew_influence_player ON crew_influence (player_id, week);
CREATE TABLE IF NOT EXISTS crew_claims (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    week       DATE        NOT NULL,
    karat      INTEGER     NOT NULL,
    claimed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, week)
);
