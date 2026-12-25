// The Daily Puzzle: a board in the middle of a match, and you have to win this turn. One a day, the same for everyone:
// easy at the start of the week, hard at its end. The boards and their answers are in puzzles.json, made and checked by
// tools/make_puzzles.mjs. The game plays it on its own rules (duel_state.gd load_board) and sends its moves; the server plays
// them over here (replay) and pays the first time a day's is solved: backend/economy/puzzle.js.

import fs from 'fs';
import { DuelState } from './duel/DuelState.js';
import { choose } from './duel/DuelAI.js';

export const LEVELS = ['easy', 'medium', 'hard'];
const WEEK = ['hard', 'easy', 'easy', 'medium', 'medium', 'medium', 'hard'];   // Sunday first (Date.getUTCDay)
const MAX_MOVES = 80;

let _all = null;
export function puzzles() {
    if (!_all) _all = JSON.parse(fs.readFileSync(new URL('./puzzles.json', import.meta.url), 'utf8')).puzzles;
    return _all;
}

/** The puzzle's board, ready to play. */
export function board(p) {
    const d = new DuelState({ player: [], opponent: [] }, {}, {}, 'opponent', -1);
    d.loadBoard(p);
    d.takeEvents();
    return d;
}

/** Plays the player's moves on the puzzle's board (whatever it asks the rival, the CPU answers, as in the game)
 *  → { won, moves: how many they made, next not counted }. Won: the rival's Morale is gone before the turn is over. */
export function replay(p, moves) {
    const d = board(p);
    let made = 0;
    if (!Array.isArray(moves) || moves.length > MAX_MOVES) return { won: false, moves: 0 };
    const rival = () => {
        for (let i = 0; i < 50 && d.winner === '' && d.pending?.side === 'opponent'; i++) {
            if (!d.doAction('opponent', choose(d, 'opponent', 'hard'))) return;
        }
    };
    for (const a of moves) {
        rival();
        if (d.winner !== '' || d.active !== 'player' || (a?.kind === 'next' && d.phase === 'regroup')) break;
        if (!a || typeof a !== 'object' || !d.doAction('player', a)) return { won: false, moves: made };
        if (a.kind !== 'next' && a.kind !== 'choose' && a.kind !== 'discard') made++;
    }
    rival();
    return { won: d.winner === 'player', moves: made };
}

/** The puzzle of a day (YYYY-MM-DD). One whose cards have changed so that its answer no longer wins is passed over. */
export function puzzleOf(day) {
    const t = new Date(`${day}T00:00:00Z`);
    const n = Math.floor(t.getTime() / 86400000);
    const level = WEEK[t.getUTCDay()];
    const list = puzzles().filter(p => p.level === level);
    if (!list.length) return null;
    // How many days of this level there have been up to this one: each gets the next puzzle
    const week = Math.floor((n + 4) / 7);   // (1 January 1970 was a Thursday: weeks start on Sunday)
    const per = WEEK.filter(l => l === level).length;
    const k = week * per + WEEK.slice(0, t.getUTCDay()).filter(l => l === level).length;
    for (let i = 0; i < list.length; i++) {
        const p = list[(k + i) % list.length];
        if (replay(p, p.answer).won) return p;
    }
    return null;
}
