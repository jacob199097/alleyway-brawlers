-- What's on (economy/events.js): each player's part in an event. event: 'winter:2026' (a time of the year) or 'season:0'.
-- base: their counts when they first saw it (quests and the season's XP count from there). gifts: how many of its daily gifts they've
-- opened, gift_on: the last day (UTC) they did. taken: what they've claimed: a quest ('play'), 'prize', a step of the season's track ('t5').
CREATE TABLE IF NOT EXISTS player_events (
    player_id  UUID        NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    event      TEXT        NOT NULL,
    base       JSONB       NOT NULL DEFAULT '{}',
    gifts      INTEGER     NOT NULL DEFAULT 0,
    gift_on    DATE,
    taken      TEXT[]      NOT NULL DEFAULT '{}',
    begun_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_id, event)
);
