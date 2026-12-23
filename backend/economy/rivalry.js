'use strict';

/**
 * RIVALRIES: two players' record against each other, counted from the matches table (every online 1v1:
 * Casual, Ranked and friendly challenges). It's shown to both in the match opening and on the result screen
 * (socket/onlineMatch.js: `rivalry` in mp:rps, mp:start and mp:over).
 *
 * The stake: the winner of a Casual or Ranked match gets a little more XP the more the two have met before.
 * Paid only on their first match of the day (UTC), so trading wins with a friend earns nothing extra.
 */

const XP_PER_MEETING = 10;
const XP_MAX         = 50;
const LOOK_BACK      = 60;   // meetings read for the streak

// Meetings before this one → what the opening calls it
const TIERS = [[25, 'BLOOD FEUD'], [10, 'NEMESIS'], [3, 'RIVALS'], [1, 'REMATCH']];

const stakeFor = (games) => Math.min(XP_MAX, Math.max(0, games) * XP_PER_MEETING);
const tierOf = (games) => (TIERS.find(([n]) => games >= n) || [0, ''])[1];

/** Everything the screens show, from one player's side. streak: above 0 your wins in a row, below 0 theirs. */
function view({ wins, losses, draws, streak, playedToday }) {
    const games = wins + losses + draws;
    return {
        games, wins, losses, draws, streak, tier: tierOf(games),
        grudge: streak <= -2,   // (they've beaten you at least twice running)
        playedToday, stake: playedToday ? 0 : stakeFor(games),
    };
}

/** `me`'s record against `foe`. */
async function record(db, me, foe) {
    const pair = `((player_one_id = $1 AND player_two_id = $2) OR (player_one_id = $2 AND player_two_id = $1))`;
    const { rows: [t] } = await db.query(
        `SELECT COUNT(*) FILTER (WHERE winner_id = $1)::int AS wins,
                COUNT(*) FILTER (WHERE winner_id = $2)::int AS losses,
                COUNT(*) FILTER (WHERE winner_id IS NULL)::int AS draws,
                COALESCE(BOOL_OR(played_at >= date_trunc('day', NOW() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'), FALSE) AS today
           FROM matches WHERE ${pair}`, [me, foe]);
    const { rows: last } = await db.query(
        `SELECT winner_id FROM matches WHERE ${pair} ORDER BY played_at DESC LIMIT ${LOOK_BACK}`, [me, foe]);
    let streak = 0;
    for (const { winner_id: w } of last) {
        if (!w || (streak > 0 && w !== me) || (streak < 0 && w !== foe)) break;
        streak += w === me ? 1 : -1;
    }
    return view({ wins: t.wins, losses: t.losses, draws: t.draws, streak, playedToday: t.today });
}

/** The same record once this match's result is in. */
function after(r, outcome) {
    const by = outcome === 'win' ? 1 : outcome === 'loss' ? -1 : 0;
    return view({
        wins: r.wins + (by > 0 ? 1 : 0), losses: r.losses + (by < 0 ? 1 : 0), draws: r.draws + (by === 0 ? 1 : 0),
        streak: by === 0 ? 0 : Math.sign(r.streak) === by ? r.streak + by : by, playedToday: true,
    });
}

/** The same record from the other player's side. */
function mirror(r) {
    return view({ wins: r.losses, losses: r.wins, draws: r.draws, streak: r.streak === 0 ? 0 : -r.streak, playedToday: r.playedToday });
}

module.exports = { record, after, mirror, view, stakeFor, tierOf, XP_MAX };
