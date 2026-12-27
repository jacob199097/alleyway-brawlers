-- Matches being played while the server restarts (socket/keep.js): written as it stops, played back in and deleted as it starts.
-- JSON, not JSONB: a match is played back exactly as it went, so nothing in it may change order.
CREATE TABLE IF NOT EXISTS live_matches (
    id       TEXT PRIMARY KEY,
    kind     TEXT NOT NULL,          -- which service it's from: online, ffa, coop
    data     JSON NOT NULL,
    saved_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
