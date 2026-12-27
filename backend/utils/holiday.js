'use strict';

/**
 * The arenas at a time of the year (godot/data/holidays.json: winter, Halloween). While one is on, the game's manifest
 * (routes/content.js) names its packs: downloads/holiday/<id>_<pack>.pck, made by tools/make_holiday.mjs and copied here by
 * `node tools/deploy.mjs --holiday`. A pack is an arena's film, set and still, or "flat" (every still, for phones).
 * HOLIDAY=<id> in .env shows one at any time of the year, HOLIDAY=off none.
 */

const fs = require('fs');
const path = require('path');

const DIR = process.env.HOLIDAY_DIR || path.join(__dirname, '../../downloads/holiday');
const FILE = /^[a-z]+_[a-z0-9]+\.pck$/;
const { _about, ...HOLIDAYS } = JSON.parse(fs.readFileSync(path.join(__dirname, '../../godot/data/holidays.json'), 'utf8'));

const DAY = 86400000;
const at = (year, monthDay) => { const [m, d] = monthDay.split('-').map(Number); return Date.UTC(year, m - 1, d); };

/** The one that's on: {id, year (it began in), until (unix seconds)}, or null. */
function current(now = new Date(), forced = process.env.HOLIDAY || '') {
    const t = now.getTime(), year = now.getUTCFullYear();
    if (forced) {   // (forced early in a year, one that runs over New Year is still last year's)
        const h = HOLIDAYS[forced];
        return h ? { id: forced, year: h.to < h.from && t < at(year, h.to) + DAY ? year - 1 : year, until: Math.floor(t / 1000) + 2 * 86400 } : null;
    }
    for (const [id, h] of Object.entries(HOLIDAYS)) {
        for (const from of [at(year, h.from), at(year - 1, h.from)]) {   // (one that runs over New Year began last year)
            const began = new Date(from).getUTCFullYear();
            const end = at(h.to < h.from ? began + 1 : began, h.to) + DAY;
            if (t >= from && t < end) return { id, year: began, until: Math.floor(end / 1000) };
        }
    }
    return null;
}

/** When one that began in `year` is over (ms), whatever .env says, or null: there's no such one. */
function endOf(id, year) {
    const h = HOLIDAYS[id];
    return h && Number(year) ? at(h.to < h.from ? Number(year) + 1 : Number(year), h.to) + DAY : null;
}

module.exports = { current, endOf, HOLIDAYS, DIR, FILE };
