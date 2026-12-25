-- Deck records (economy/deckRecords.js): draws, the last results in order ('W', 'L', 'D', the newest last), since when
-- (a record can be started again), and how each deck does against each clan, players and CPUs apart.
ALTER TABLE decks ADD COLUMN IF NOT EXISTS draws INTEGER NOT NULL DEFAULT 0;
ALTER TABLE decks ADD COLUMN IF NOT EXISTS recent TEXT NOT NULL DEFAULT '';
ALTER TABLE decks ADD COLUMN IF NOT EXISTS record_since TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS deck_matchups (
    deck_id     UUID        NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
    clan        TEXT        NOT NULL,
    kind        TEXT        NOT NULL CHECK (kind IN ('players', 'cpu')),
    games       INTEGER     NOT NULL DEFAULT 0,
    wins        INTEGER     NOT NULL DEFAULT 0,
    draws       INTEGER     NOT NULL DEFAULT 0,
    PRIMARY KEY (deck_id, clan, kind)
);
