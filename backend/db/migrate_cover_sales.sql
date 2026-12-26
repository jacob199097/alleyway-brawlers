-- A card sold in the auction house may take one of its covers along (economy/auction.js): the auction holds the cover meanwhile
-- (its style, and how the seller got it, so it goes back as it was when nobody buys it).
ALTER TABLE auctions ADD COLUMN IF NOT EXISTS cover TEXT;
ALTER TABLE auctions ADD COLUMN IF NOT EXISTS cover_source TEXT;

-- The free covers a player has used (economy/variants.js). Kept apart from the covers themselves: selling one mustn't
-- give the free one back.
CREATE TABLE IF NOT EXISTS variant_tokens_used (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    source     TEXT        NOT NULL,
    used_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, source)
);
INSERT INTO variant_tokens_used (player_id, source, used_at)
    SELECT player_id, source, acquired_at FROM variant_cards WHERE source LIKE 'token:%'
    ON CONFLICT DO NOTHING;
