-- Variant covers (economy/variants.js): a card's picture printed another way (noir, pencils, newsprint..., the styles in
-- godot/data/variants.json), owned by a player: bought for Contraband, or a free one from an achievement or a clan mastery level
-- (source 'token:<which>', used once). One of a card's covers can be worn at a time.
CREATE TABLE IF NOT EXISTS variant_cards (
    player_id    UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    card_id      TEXT        NOT NULL,
    style        TEXT        NOT NULL,
    source       TEXT        NOT NULL,
    worn         BOOLEAN     NOT NULL DEFAULT FALSE,
    acquired_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, card_id, style)
);
CREATE UNIQUE INDEX IF NOT EXISTS variant_cards_token ON variant_cards (player_id, source) WHERE source LIKE 'token:%';
CREATE UNIQUE INDEX IF NOT EXISTS variant_cards_worn ON variant_cards (player_id, card_id) WHERE worn;
