'use strict';

/**
 * THE AUCTION HOUSE'S DEALERS
 * Made-up street sellers who put cards of their own on the block, so there's always something to bid on: a new batch every day
 * (UTC), each card drawn at random, some animated and some in a variant cover, sold by a random name. The game marks them
 * DEALER, so nobody takes one for a player. The numbers are in economy/auction_settings.js (DEALERS); everything else about their
 * lots is any auction's (economy/auction.js), only that the price goes to nobody: it leaves the game.
 */

const { pool } = require('../db/pool');
const S = require('./auction_settings');
const D = S.DEALERS;

// What they go by: "Slick Marge", "Otis the Fence" (never a player's name: restock looks)
const FIRST = ['Vinnie', 'Marge', 'Otis', 'Rosie', 'Hank', 'Pearl', 'Moe', 'Trixie', 'Gus', 'Nell', 'Earl', 'Dolores', 'Ziggy', 'Bea', 'Rufus',
    'Mags', 'Leon', 'Fritz', 'Dottie', 'Clyde', 'Wanda', 'Iggy', 'Lou', 'Birdie', 'Chester', 'Fern', 'Mickey', 'Opal', 'Rocco', 'Stella'];
const NICK = ['Lucky', 'Slick', 'Two-Tone', 'Crooked', 'Old', 'Sly', 'Quiet', 'Big', 'Little', 'Fast', 'Rusty', 'Dusty', 'Velvet', 'Smiling',
    'Sleepy', 'Gold-Tooth', 'Shady', 'Cash', 'Smooth', 'Backdoor'];
const TRADE = ['Fence', 'Magpie', 'Broker', 'Haggler', 'Collector', 'Shark', 'Pigeon', 'Hustler', 'Night Owl', 'Peddler'];

const dayOf = (now = Date.now()) => new Date(now).toISOString().slice(0, 10);
/** Seconds until the next batch (midnight UTC). */
const nextIn = (now = Date.now()) => Math.ceil((86400000 - (now % 86400000)) / 1000);

const pickOf = (list, rand) => list[Math.floor(rand() * list.length)];
const between = ([lo, hi], rand) => lo + (hi - lo) * rand();

const NAMES = [...NICK.flatMap(n => FIRST.map(f => `${n} ${f}`)), ...FIRST.flatMap(f => TRADE.map(t => `${f} the ${t}`))];

/** A name nobody in `used` has (a Set, added to). */
function nameOf(used, rand = Math.random) {
    const free = NAMES.filter(n => !used.has(n));
    const name = pickOf(free.length ? free : NAMES, rand);
    used.add(name);
    return name;
}

/** A rarity by DEALERS.RARITY's odds. */
function rarityOf(rand = Math.random) {
    const odds = Object.entries(D.RARITY);
    let at = rand() * odds.reduce((n, [, w]) => n + w, 0);
    for (const [rarity, w] of odds) if ((at -= w) < 0) return Number(rarity);
    return Number(odds[0][0]);
}

/**
 * A day's lots: [{card, rarity, dealer, anim, cover, start, buyNow, hours}].
 * cards: [{id, rarity, line, anim}] (line: what a Striver's levels share, so a batch has one of them; anim: it can be animated).
 * taken: names no dealer may go by.
 */
function batch(cards, styles, rand = Math.random, taken = []) {
    const { priceRange } = require('./auction');
    const names = new Set(taken), lines = new Set(), out = [];
    while (out.length < D.LOTS) {
        const left = cards.filter(c => !lines.has(c.line));
        if (!left.length) break;
        const want = rarityOf(rand);
        const some = left.filter(c => c.rarity === want);
        const card = pickOf(some.length ? some : left, rand);
        lines.add(card.line);
        const luck = rand();   // (animated, or in a cover: never both)
        const anim = card.anim && luck < D.ANIMATED;
        const cover = !anim && styles.length && luck < D.ANIMATED + D.COVER ? pickOf(styles, rand) : null;
        const { min, max } = priceRange(card.rarity, cover, anim);
        const round = (n) => { const step = n < 200 ? 5 : n < 1000 ? 10 : 50; return Math.min(max, Math.max(min, Math.round(n / step) * step)); };
        const start = round(between(D.RESERVE[card.rarity], rand) * (anim ? D.ANIMATED_TIMES : cover ? D.COVER_TIMES : 1));
        const now = rand() < D.BUY_NOW ? round(start * between(D.BUY_NOW_TIMES, rand)) : null;
        out.push({ card: card.id, rarity: card.rarity, dealer: nameOf(names, rand), anim, cover, start, buyNow: now > start ? now : null,
            hours: S.DURATION_HOURS - rand() * D.SPREAD_HOURS });
    }
    return out;
}

/** The cards a dealer may bring: any that packs can give (no tokens, no prizes). */
async function stock(client) {
    const { CARD_CATALOG } = await import('../../shared/cards.js');
    const { lineOf } = require('./variants');
    const { rows } = await client.query('SELECT art_url, rarity FROM cards WHERE art_url = ANY($1)', [await require('./packOpener').packCardIds()]);
    const out = [];
    for (const { art_url: id, rarity } of rows) out.push({ id, rarity: Number(rarity) || 1, line: (await lineOf(id))[0], anim: !!CARD_CATALOG[id]?.artFx });
    return out;
}

let last = null;   // (the day this server knows is done: no asking the database again until the next)

/** Put today's lots up, unless they are already. → how many */
async function restock(now = Date.now()) {
    const day = dayOf(now);
    if (last === day || !D.LOTS) return 0;
    const { STYLES } = require('./variants');
    const client = await pool.connect();
    try {
        await client.query('BEGIN');
        const { rowCount } = await client.query('INSERT INTO auction_dealer_days (day) VALUES ($1) ON CONFLICT DO NOTHING', [day]);
        if (!rowCount) {
            await client.query('COMMIT');
            last = day;
            return 0;
        }
        const { rows: players } = await client.query('SELECT username FROM players WHERE username = ANY($1)', [NAMES]);
        const lots = batch(await stock(client), Object.keys(STYLES).filter(k => STYLES[k].buy), Math.random, players.map(p => p.username));
        for (const l of lots) {
            await client.query(
                `INSERT INTO auctions (dealer, card_id, rarity, start_price, buy_now, listing_fee, ends_at, cover, anim)
                 SELECT $1, id, $2, $3, $4, 0, NOW() + make_interval(secs => $5), $6, $7 FROM cards WHERE art_url = $8`,
                [l.dealer, l.rarity, l.start, l.buyNow, Math.round(l.hours * 3600), l.cover, l.anim, l.card]);
        }
        await client.query('UPDATE auction_dealer_days SET lots = $1 WHERE day = $2', [lots.length, day]);
        await client.query('COMMIT');
        last = day;
        if (lots.length) console.log(`[Auction] the dealers brought ${lots.length} lots`);
        return lots.length;
    } catch (err) {
        await client.query('ROLLBACK').catch(() => {});
        throw err;
    } finally {
        client.release();
    }
}

module.exports = { restock, batch, stock, nameOf, nextIn };
