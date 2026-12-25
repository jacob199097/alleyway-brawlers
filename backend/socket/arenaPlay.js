// Playing with the arena in a match: throwing its loose things about, clicking its bells and mushrooms
// (godot/scripts/duel/arena_loose.gd, arena_touch.gd). Only for show, so the server only passes it on to the other
// player: this says what may be passed on, cleaned up, and how often. Nearby matches do the same in near_match.gd.
//   {do: 'hold', i, p}      thing i (0-3 the player's own, 4-7 the other's) is carried here: p = [across, along, up]
//   {do: 'throw', i, p, v}  it's let go here, going this fast
//   {do: 'poke', on, n}     part n of the scenery was clicked (on: mark, part, prop or folk)
const THINGS = 8;
const FAR = 1200;             // (board places are within this)
const FASTEST = 4000;
const GAPS = { hold: 50, throw: 120, poke: 180 };      // ms between two of a kind
const MOST = 6000;            // in one match
const ON = ['mark', 'part', 'prop', 'folk'];

const three = (a, most) => Array.isArray(a) && a.length === 3 && a.every((x) => Number.isFinite(x) && Math.abs(x) <= most)
    ? a.map((x) => Math.round(x * 100) / 100) : null;
const upTo = (n, most) => Number.isInteger(n) && n >= 0 && n < most;

/** seat: the player's own seat (it keeps count); only: which kinds are allowed. The message to pass on, or null. */
function arenaPlay(seat, data, only = ['hold', 'throw', 'poke'], now = Date.now()) {
    if (!data || typeof data !== 'object' || !only.includes(data.do)) return null;
    let out;
    if (data.do === 'poke') {
        if (!ON.includes(data.on) || !upTo(data.n, 200)) return null;
        out = { do: 'poke', on: data.on, n: data.n };
    } else {
        const p = three(data.p, FAR);
        const v = data.do === 'throw' ? three(data.v, FASTEST) : null;
        if (!upTo(data.i, THINGS) || !p || (data.do === 'throw' && !v)) return null;
        out = { do: data.do, i: data.i, p, ...(v ? { v } : {}) };
    }
    const played = (seat.played ||= { n: 0 });
    if (now - (played[data.do] || 0) < GAPS[data.do] || played.n >= MOST) return null;
    played[data.do] = now;
    played.n++;
    return out;
}

module.exports = { arenaPlay };
