-- The auction house's dealers (economy/dealers.js): made-up sellers whose lots come every day. dealer: the name one goes by (no
-- seller_id then); anim: the card comes with its animated version.
ALTER TABLE auctions ADD COLUMN IF NOT EXISTS dealer TEXT;
ALTER TABLE auctions ADD COLUMN IF NOT EXISTS anim BOOLEAN NOT NULL DEFAULT FALSE;

-- The days (UTC) whose lots have been put up, so each day's come once however often the server starts.
CREATE TABLE IF NOT EXISTS auction_dealer_days (
    day   DATE     PRIMARY KEY,
    lots  INTEGER  NOT NULL DEFAULT 0
);
