'use strict';

/**
 * THE DAILY PUZZLE: one board a (UTC) day, the same for everyone, and one turn to win it in (shared/puzzles.js). The
 * game plays it on its own and sends the winning moves; they're played over here on the server's rules before anything is
 * paid. Solving it pays once a day, more the harder it is, and every seventh day in a row a free pack too. Trying again is
 * free, as often as you like; after a few tries the first step of an answer can be had.
 */

const { bump, best } = require('./counters');

const KARAT = { easy: 50, medium: 75, hard: 125 };
const STREAK = 7;          // every so many days in a row
const STREAK_PACKS = 1;    // pay this many free packs on top
const HINT_AFTER = 3;      // tries before the hint can be had

const db = () => require('../db/pool').pool;
const rules = () => import('../../shared/puzzles.js');
const today = (at = Date.now()) => new Date(at).toISOString().slice(0, 10);
const before = (day, n = 1) => new Date(Date.parse(`${day}T00:00:00Z`) - n * 86400000).toISOString().slice(0, 10);
const DAY = "to_char(day, 'YYYY-MM-DD')";

/** Days in a row solved up to `day` (today's not solved yet: up to yesterday). */
async function streakOf(client, playerId, day) {
    const { rows } = await client.query(
        `SELECT ${DAY} AS day FROM player_puzzles WHERE player_id = $1 AND solved_at IS NOT NULL AND day <= $2 ORDER BY player_puzzles.day DESC LIMIT 400`, [playerId, day]);
    let at = rows[0]?.day === day ? day : before(day);
    let n = 0;
    for (const r of rows) {
        if (r.day !== at) break;
        n++;
        at = before(at);
    }
    return n;
}

const rewardFor = (level, streak) => ({ karat: KARAT[level] || KARAT.easy, ...(streak > 0 && streak % STREAK === 0 ? { free_packs: STREAK_PACKS } : {}) });

/** Today's puzzle for this player: { day, puzzle: the board, level, tries, solved, moves, streak, reward, hint_after, seconds_left,
 *  played, solvers } (reward: what solving it now pays; played / solvers: how many players tried and solved it). null: there is none. */
async function status(playerId, client = db(), day = today()) {
    const p = (await rules()).puzzleOf(day);
    if (!p) return null;
    const { answer, share, ...board } = p;
    const { rows: [mine] } = await client.query('SELECT tries, moves, solved_at FROM player_puzzles WHERE player_id = $1 AND day = $2', [playerId, day]);
    const { rows: [all] } = await client.query('SELECT COUNT(*)::int AS played, COUNT(solved_at)::int AS solvers FROM player_puzzles WHERE day = $1', [day]);
    const streak = await streakOf(client, playerId, day);
    const solved = !!mine?.solved_at;
    return { day, puzzle: board, level: p.level, tries: mine?.tries || 0, solved, moves: mine?.moves ?? null, streak,
        streak_days: STREAK, reward: rewardFor(p.level, solved ? streak : streak + 1), hint_after: HINT_AFTER,
        seconds_left: Math.max(1, Math.round((Date.parse(`${day}T00:00:00Z`) + 86400000 - Date.now()) / 1000)), played: all.played, solvers: all.solvers };
}

/** Whether a day's puzzle can still be sent in: today's, and yesterday's for an hour (begun just before midnight). */
const open = (day) => day === today() || day === today(Date.now() - 3600000);

/** A turn that ended without the win → { tries }, or { error }. */
async function tried(playerId, day) {
    const p = open(day) && (await rules()).puzzleOf(day);
    if (!p) return { error: "That puzzle's day is over." };
    const { rows: [r] } = await db().query(
        `INSERT INTO player_puzzles (player_id, day, puzzle, tries) VALUES ($1, $2, $3, 1)
         ON CONFLICT (player_id, day) DO UPDATE SET tries = player_puzzles.tries + CASE WHEN player_puzzles.solved_at IS NULL THEN 1 ELSE 0 END
         RETURNING tries`, [playerId, day, p.id]);
    return { tries: r.tries };
}

/** The winning moves → { solved, moves, best, first: whether this is what solved it, reward, streak, karat, free_packs, played, solvers },
 *  or { error } (they don't win it, or its day is over). best: the fewest moves the puzzle is known to take. */
async function solve(playerId, day, moves) {
    const { puzzleOf, replay } = await rules();
    const p = open(day) && puzzleOf(day);
    if (!p) return { error: "That puzzle's day is over." };
    const r = replay(p, moves);
    if (!r.won) return { error: "Those moves don't win it on the server's rules." };
    const client = await db().connect();
    try {
        await client.query('BEGIN');
        await client.query('SELECT 1 FROM players WHERE id = $1 FOR UPDATE', [playerId]);
        const { rows: [done] } = await client.query(
            `INSERT INTO player_puzzles (player_id, day, puzzle, moves, solved_at) VALUES ($1, $2, $3, $4, now())
             ON CONFLICT (player_id, day) DO UPDATE SET solved_at = now(), moves = EXCLUDED.moves WHERE player_puzzles.solved_at IS NULL
             RETURNING tries`, [playerId, day, p.id, r.moves]);
        if (!done) await client.query('UPDATE player_puzzles SET moves = LEAST(moves, $3) WHERE player_id = $1 AND day = $2', [playerId, day, r.moves]);
        const streak = await streakOf(client, playerId, day);
        const reward = done ? rewardFor(p.level, streak) : {};
        const { rows: [me] } = await client.query('UPDATE players SET karat = karat + $2, free_packs = free_packs + $3 WHERE id = $1 RETURNING karat, free_packs',
            [playerId, reward.karat || 0, reward.free_packs || 0]);
        if (done) {
            await bump(client, playerId, 'puzzles', 1);
            await best(client, playerId, 'puzzle_streak', streak);
        }
        await client.query('COMMIT');
        const { rows: [all] } = await client.query('SELECT COUNT(*)::int AS played, COUNT(solved_at)::int AS solvers FROM player_puzzles WHERE day = $1', [day]);
        return { solved: true, first: !!done, moves: r.moves, best: Math.min(p.moves, r.moves), tries: done?.tries ?? null, reward, streak, karat: me.karat, free_packs: me.free_packs, ...all };
    } catch (err) {
        await client.query('ROLLBACK');
        throw err;
    } finally {
        client.release();
    }
}

/** The first thing to do (its answer's first move), once they've tried a few times → { hint: the move }, or { error }. */
async function hint(playerId, day) {
    const p = open(day) && (await rules()).puzzleOf(day);
    if (!p) return { error: "That puzzle's day is over." };
    const { rows: [mine] } = await db().query('SELECT tries, solved_at FROM player_puzzles WHERE player_id = $1 AND day = $2', [playerId, day]);
    if (!mine?.solved_at && (mine?.tries || 0) < HINT_AFTER) return { error: `Try it ${HINT_AFTER} times first.` };
    return { hint: p.answer.find(a => a.kind !== 'next') };
}

module.exports = { KARAT, STREAK, STREAK_PACKS, HINT_AFTER, status, tried, solve, hint, today, before };
