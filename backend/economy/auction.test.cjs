'use strict';

/**
 * The auction house against a real Postgres (economy/auction.js): listing, bidding, outbids, the end of an
 * auction, Buy Now, cancelling, the limits and requirements, the abuse flags and deleting an account mid-auction.
 * Like progression.test.cjs it builds a scratch database (DB_NAME, default turf_war_test):
 *
 *   DB_HOST=localhost DB_PORT=5432 DB_USER=postgres DB_PASS=... node backend/economy/auction.test.cjs
 */

process.env.DB_NAME = process.env.DB_NAME || 'turf_war_test';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { Client } = require('pg');

const DB = path.join(__dirname, '../db');
const conn = (database) => new Client({
    host: process.env.DB_HOST || 'localhost', port: Number(process.env.DB_PORT || 5432),
    user: process.env.DB_USER || 'turf_admin', password: process.env.DB_PASS || undefined, database,
});

async function freshDatabase() {
    const admin = conn('postgres');
    await admin.connect();
    await admin.query(`DROP DATABASE IF EXISTS ${process.env.DB_NAME}`);
    await admin.query(`CREATE DATABASE ${process.env.DB_NAME}`);
    await admin.end();
    const c = conn(process.env.DB_NAME);
    await c.connect();
    await c.query(fs.readFileSync(path.join(DB, 'schema.sql'), 'utf8'));
    await c.end();
}

async function rejects(promise, pattern) {
    try {
        await promise;
    } catch (err) {
        assert.match(err.message, pattern);
        return;
    }
    assert.fail(`expected an error matching ${pattern}`);
}

(async () => {
    await freshDatabase();
    const { pool } = require('../db/pool');
    const { migrate } = require('../db/migrate');
    await migrate(pool);
    await migrate(pool);   // running it again changes nothing
    require('child_process').execFileSync(process.execPath, [path.join(__dirname, '../scripts/sync_cards.mjs')], { stdio: 'inherit' });
    const auction = require('./auction');
    const S = auction.SETTINGS;
    const { deleteAccount } = require('../routes/account');
    const { prizeCardIds } = await import('../../shared/turf.js');

    const q = (sql, params) => pool.query(sql, params);
    // A player who may trade: level 12, 40 days old, email confirmed (a "regular" one: not newer)
    const player = async (name, { level = 12, days = 40, verified = true, karat = 10000, ip = null } = {}) => (await q(
        `INSERT INTO players (username, email, password_hash, level, created_at, email_verified, karat, signup_ip)
         VALUES ($1, $7, 'x', $2, NOW() - make_interval(days => $3), $4, $5, $6) RETURNING id`,
        [name, level, days, verified, karat, ip, name + '@x'])).rows[0].id;
    const cardId = async (gameId) => (await q('SELECT id FROM cards WHERE art_url = $1', [gameId])).rows[0].id;
    const give = async (id, gameId, n) => q(
        `INSERT INTO player_inventory (player_id, card_id, quantity) VALUES ($1, $2, $3)
         ON CONFLICT (player_id, card_id) DO UPDATE SET quantity = $3`, [id, await cardId(gameId), n]);
    const owned = async (id, gameId) => (await q(
        'SELECT quantity FROM player_inventory WHERE player_id = $1 AND card_id = $2', [id, await cardId(gameId)])).rows[0]?.quantity || 0;
    const karat = async (id) => (await q('SELECT karat FROM players WHERE id = $1', [id])).rows[0].karat;
    const mails = async (id) => (await q('SELECT subject FROM player_mail WHERE player_id = $1 ORDER BY created_at', [id])).rows.map(r => r.subject);
    const expire = (auctionId) => q(`UPDATE auctions SET ends_at = NOW() - INTERVAL '1 second' WHERE id = $1`, [auctionId]);
    const prizes = prizeCardIds();
    const pick = async (rarity, n = 1) => (await q(
        `SELECT art_url FROM cards WHERE rarity = $1 AND card_type <> 'leader' ORDER BY art_url`, [rarity])).rows
        .map(r => r.art_url).filter(id => !prizes.has(id)).slice(0, n);
    const [legend] = await pick(5);
    const commons = await pick(1, 8);
    const legendPrice = S.PRICES[5];

    const seller = await player('seller', { ip: 'ip-seller' });
    const buyer = await player('buyer', { ip: 'ip-buyer' });
    const rival = await player('rival', { ip: 'ip-rival' });

    // ── Who can use it ──
    const fresh = await player('fresh', { level: 1, days: 0, verified: false });
    let e = await auction.eligibility(fresh);
    assert.equal(e.ok, false);
    assert.equal(e.reasons.length, 3, 'level, account age and email: ' + e.reasons.join(' | '));
    assert.equal(e.newer, true);
    await give(fresh, commons[0], 2);
    await rejects(auction.list(fresh, commons[0], S.PRICES[1].min), /can't use the auction house yet/);
    const steamOnly = await player('steamy', { verified: false });
    await q(`UPDATE players SET steam_id = '7656' WHERE id = $1`, [steamOnly]);
    assert.equal((await auction.eligibility(steamOnly)).ok, true, 'an account made with Steam needs no email');
    assert.equal((await auction.eligibility(seller)).ok, true);

    // ── Listing ──
    await give(seller, legend, 2);
    await rejects(auction.list(seller, legend, legendPrice.min - 1), /reserve can be/);
    await rejects(auction.list(seller, legend, legendPrice.max + 1), /reserve can be/);
    await rejects(auction.list(seller, commons[7], S.PRICES[1].min), /don't own/);
    const prize = [...prizes][0];
    if (prize) await rejects(auction.list(seller, prize, 100), /prize card can't be sold/);
    // A deck using both copies protects them
    const { rows: [deck] } = await q(`INSERT INTO decks (player_id, name) VALUES ($1, 'd') RETURNING id`, [seller]);
    await q('INSERT INTO deck_cards (deck_id, card_id, copies) VALUES ($1, $2, 2)', [deck.id, await cardId(legend)]);
    await rejects(auction.list(seller, legend, legendPrice.min), /decks use all 2 copies/);
    await q('UPDATE deck_cards SET copies = 1 WHERE deck_id = $1', [deck.id]);
    const k0 = await karat(seller);
    let r = await auction.list(seller, legend, legendPrice.min, 'ip-seller-list');
    const fee = auction.listingFee(legendPrice.min);
    assert.equal(r.karat, k0 - fee, 'the listing fee is paid');
    assert.equal(await owned(seller, legend), 1, 'the card leaves the collection');
    assert.equal(r.auction.mine, true);
    assert.equal(r.auction.minBid, legendPrice.min);
    const big = r.auction.id;

    // ── Bidding ──
    await rejects(auction.bid(seller, big, legendPrice.min), /own auction/);
    await rejects(auction.bid(fresh, big, legendPrice.min), /can't use the auction house yet/);
    await rejects(auction.bid(buyer, big, legendPrice.min - 1), /at least/);
    await rejects(auction.bid(buyer, big, legendPrice.max + 1), /at most/);
    const poor = await player('poor', { karat: 10 });
    await rejects(auction.bid(poor, big, legendPrice.min), /need \d+ Karat/);
    const kb = await karat(buyer);
    r = await auction.bid(buyer, big, legendPrice.min);
    assert.equal(r.karat, kb - legendPrice.min, 'the bid is held from the balance');
    assert.equal(r.auction.leading, true);
    await rejects(auction.bid(buyer, big, legendPrice.min + 100), /already the top bidder/);
    const raise = auction.minBid({ rarity: 5, high_bid: legendPrice.min, start_price: legendPrice.min });
    assert.equal(raise, legendPrice.min + Math.max(S.MIN_RAISE, Math.ceil(legendPrice.min * S.MIN_RAISE_PCT / 100)));
    await rejects(auction.bid(rival, big, raise - 1), new RegExp(`at least ${raise}`));
    // A late bid pushes the end back
    await q(`UPDATE auctions SET ends_at = NOW() + INTERVAL '10 seconds' WHERE id = $1`, [big]);
    r = await auction.bid(rival, big, raise);
    assert.ok(new Date(r.auction.endsAt) - Date.now() > (S.SNIPE_SECONDS - 10) * 1000, 'a bid in the last minutes extends the auction');
    assert.equal(await karat(buyer), kb, 'the outbid Karat comes back');
    assert.ok((await mails(buyer)).some(s => /^Outbid/.test(s)));
    const browse = await auction.browse(buyer);
    const seen = browse.find(a => a.id === big);
    assert.equal(seen.highBid, raise);
    assert.equal(seen.leading, false);
    assert.equal(seen.seller, 'seller');
    assert.ok(!('highBidder' in seen) && !('high_bidder' in seen), "the top bidder's name isn't shown");
    assert.equal(seen.minBid, auction.minBid({ rarity: 5, high_bid: raise, start_price: legendPrice.min }));

    // ── The end: the card to the top bidder, the price less the fee to the seller ──
    const ks = await karat(seller);
    const kr = await karat(rival);
    await expire(big);
    assert.equal(await auction.settleDue(), 1);
    assert.equal(await owned(rival, legend), 1, 'the winner gets the card');
    assert.equal(await karat(seller), ks + raise - auction.saleFee(raise), 'the seller gets the price less the fee');
    assert.equal(await karat(rival), kr, 'the winning bid was already held');
    assert.ok((await mails(rival)).some(s => /^You won/.test(s)));
    assert.ok((await mails(seller)).some(s => /^Sold/.test(s)));
    await rejects(auction.bid(buyer, big, legendPrice.max), /has ended/);
    let mine = await auction.mine(rival);   // (and below)
    assert.ok(mine.bidding.find(a => a.id === big).won);

    // ── Buy Now: only above the reserve and up to the rarity's highest price; gone once someone bids ──
    await give(seller, commons[0], 3);
    const c1 = S.PRICES[1];
    await rejects(auction.list(seller, commons[0], c1.min, null, c1.min), /above the reserve/);
    await rejects(auction.list(seller, commons[0], c1.min, null, c1.max + 1), /above the reserve and at most/);
    r = await auction.list(seller, commons[0], c1.min, null, c1.min + 40);
    assert.equal(r.auction.buyNow, c1.min + 40);
    assert.equal(r.auction.canBuyNow, true);
    await rejects(auction.buyNow(seller, r.auction.id), /your own auction/);
    await rejects(auction.buyNow(poor, r.auction.id), /need \d+ Karat to buy it now/);
    let kBuy = await karat(buyer);
    let kSell = await karat(seller);
    const bought = await auction.buyNow(buyer, r.auction.id);
    assert.equal(bought.karat, kBuy - (c1.min + 40), 'Buy Now costs its price');
    assert.equal(bought.auction.status, 'sold');
    assert.equal(await karat(seller), kSell + c1.min + 40 - auction.saleFee(c1.min + 40), 'the seller is paid at once');
    assert.equal(await owned(buyer, commons[0]), 1, 'the card is the buyer\'s at once');
    assert.ok((await mails(buyer)).some(m => /^You won/.test(m)), 'the buyer gets the winner\'s mail');
    await rejects(auction.buyNow(rival, r.auction.id), /has ended/);
    mine = await auction.mine(buyer);
    assert.ok(mine.bidding.find(a => a.id === r.auction.id).won, 'it shows as won in My Auctions');
    // A bid takes Buy Now away: then it's a bidding war
    r = await auction.list(seller, commons[0], c1.min, null, c1.max);
    await auction.bid(buyer, r.auction.id, c1.min);
    await rejects(auction.buyNow(rival, r.auction.id), /Buy Now is gone/);
    assert.equal((await auction.browse(rival)).find(a => a.id === r.auction.id).canBuyNow, false);
    await auction.bid(rival, r.auction.id, auction.minBid({ rarity: 1, high_bid: c1.min, start_price: c1.min }));
    await expire(r.auction.id);
    await auction.settleDue();
    assert.ok((await mails(rival)).filter(m => /^You won/.test(m)).length >= 2, 'the bidding war\'s winner gets the winner\'s mail');
    await rejects(auction.buyNow(buyer, big), /has ended/);
    await q(`UPDATE auctions SET created_at = NOW() - INTERVAL '2 days' WHERE seller_id = $1`, [seller]);   // (these don't count against the limits below)

    // ── No bids: the card goes back. Cancelling only before the first bid ──
    await give(seller, commons[0], 3);
    r = await auction.list(seller, commons[0], S.PRICES[1].min);
    await expire(r.auction.id);
    await auction.settleDue();
    assert.equal(await owned(seller, commons[0]), 3, 'an unsold card comes back');
    assert.ok((await mails(seller)).some(s => /^No bids/.test(s)));
    r = await auction.list(seller, commons[0], S.PRICES[1].min);
    await auction.cancel(seller, r.auction.id);
    assert.equal(await owned(seller, commons[0]), 3, 'a cancelled card comes back');
    await rejects(auction.cancel(buyer, r.auction.id), /isn't yours/);

    // ── With a variant cover: it goes along with the card ──
    await q('INSERT INTO player_inventory (player_id, card_id, quantity) VALUES ($1, $2, 3) ON CONFLICT (player_id, card_id) DO UPDATE SET quantity = 3', [seller, await cardId(commons[0])]);
    await q('DELETE FROM player_inventory WHERE player_id = $1 AND card_id = $2', [buyer, await cardId(commons[0])]);
    await q(`UPDATE auctions SET created_at = NOW() - INTERVAL '2 days' WHERE seller_id = $1`, [seller]);
    await q('UPDATE players SET contraband = 5000 WHERE id = ANY($1)', [[seller, buyer, rival]]);
    const variants = require('./variants');
    const covers = async (id) => (await variants.overview(id)).owned.filter(o => o.card === commons[0]).map(o => o.style + (o.worn ? '*' : ''));
    const range = auction.priceRange(1, 'noir');
    assert.deepEqual(range, { min: c1.min * S.COVER_PRICE.min, max: c1.max * S.COVER_PRICE.max });
    await rejects(auction.list(seller, commons[0], range.min, null, null, 'noir'), /don't have the/);
    await rejects(auction.list(seller, commons[0], range.min, null, null, 'foil'), /never sold/);
    await rejects(auction.list(seller, commons[0], range.min, null, null, 'constructor'), /no such cover/);
    assert.equal(await owned(seller, commons[0]), 3, '(a refused listing takes nothing)');
    // A free cover (as if from an achievement) and a bought one
    await q("INSERT INTO player_achievements (player_id, achievement_id) VALUES ($1, 'flawless')", [seller]);
    const [free] = await variants.tokens(seller);
    await variants.acquire(seller, commons[0], null, { token: free.source });
    const styles = Object.keys(variants.STYLES).filter(s => variants.STYLES[s].buy && s !== free.style);
    await variants.acquire(seller, commons[0], styles[0]);
    assert.deepEqual(await covers(seller), [free.style, styles[0] + '*']);
    await rejects(auction.list(seller, commons[0], c1.min, null, null, styles[0]), /with its cover/);
    r = await auction.list(seller, commons[0], range.min, null, range.max, styles[0]);
    assert.equal(r.auction.cover, styles[0]);
    assert.equal(r.auction.maxPrice, range.max);
    assert.deepEqual(await covers(seller), [free.style], 'it leaves the seller with the card, whatever else they have');
    assert.deepEqual(await variants.worn(seller, [commons[0]]), {}, 'their other copies show their own picture');
    await rejects(variants.acquire(seller, commons[0], styles[0]), /is in the auction house/);
    await auction.cancel(seller, r.auction.id);
    assert.deepEqual(await covers(seller), [free.style, styles[0] + '*'], 'taken down: the cover comes back, and on');
    // Nobody bids: back too, the free one as a free one (its token stays used all along)
    if (variants.STYLES[free.style].buy) {
        r = await auction.list(seller, commons[0], range.min, null, null, free.style);
        assert.deepEqual(await variants.tokens(seller), [], 'a sold cover never gives its free one back');
        await expire(r.auction.id);
        await auction.settleDue();
        assert.deepEqual((await covers(seller)).sort(), [free.style, styles[0] + '*'].sort());
        assert.equal((await q('SELECT source FROM variant_cards WHERE player_id = $1 AND style = $2', [seller, free.style])).rows[0].source, free.source);
    }
    // Sold: the buyer has the card and its cover, the seller would have to get it again
    await q(`UPDATE auctions SET created_at = NOW() - INTERVAL '2 days' WHERE seller_id = $1`, [seller]);
    r = await auction.list(seller, commons[0], range.min, null, range.min + 50, styles[0]);
    const plain = await auction.list(seller, commons[0], c1.min);
    assert.equal(plain.auction.cover, null);
    assert.deepEqual((await auction.browse(buyer, { covers: true })).map(a => a.id), [r.auction.id], 'only the lots with a cover');
    await auction.bid(buyer, r.auction.id, range.min);
    await rejects(variants.acquire(buyer, commons[0], styles[0]), /first/, '(leading: see if you win it)');
    await give(rival, commons[0], 1);
    await variants.acquire(rival, commons[0], styles[0]);
    await rejects(auction.bid(rival, r.auction.id, range.max), /already have the/);
    await expire(r.auction.id);
    await auction.settleDue();
    assert.equal(await owned(buyer, commons[0]), 1);
    assert.deepEqual(await covers(buyer), [styles[0] + '*'], 'the winner has its cover, on the card');
    assert.deepEqual(await covers(seller), [free.style]);
    assert.ok((await mails(buyer)).some(m => m.startsWith('You won') && m.includes(variants.STYLES[styles[0]].name)));
    await variants.acquire(seller, commons[0], styles[0]);   // (they can get it again, for its price)
    // Bought outright, by someone who wears another one: theirs stays on
    r = await auction.list(seller, commons[0], range.min, null, range.min + 50, styles[0]);
    await rejects(auction.buyNow(buyer, r.auction.id), /already have the/);
    await q('DELETE FROM variant_cards WHERE player_id = $1', [rival]);
    await variants.acquire(rival, commons[0], styles[1]);
    await auction.buyNow(rival, r.auction.id);
    assert.deepEqual(await covers(rival), [styles[1] + '*', styles[0]]);
    await auction.cancel(seller, plain.auction.id);
    await q(`UPDATE auctions SET created_at = NOW() - INTERVAL '2 days' WHERE seller_id = $1`, [seller]);
    r = await auction.list(seller, commons[0], c1.min);   // (two today, as the limits below count)
    await auction.cancel(seller, r.auction.id);
    r = await auction.list(seller, commons[0], c1.min);
    await auction.cancel(seller, r.auction.id);

    // ── Limits: auctions per day, and running at once (newer accounts get fewer) ──
    const reg = S.LIMITS.regular;
    const today = (await auction.overview(seller)).limits.todayUsed;
    assert.equal(today, 2, 'every listing today counts, ended or not');
    await q(`UPDATE auctions SET created_at = NOW() - INTERVAL '2 days' WHERE seller_id = $1`, [seller]);
    for (let i = 0; i < reg.active; i++) {
        await give(seller, commons[1 + i], 1);
        await auction.list(seller, commons[1 + i], S.PRICES[1].min);
    }
    await give(seller, commons[6], 1);
    await rejects(auction.list(seller, commons[6], S.PRICES[1].min), new RegExp(`${reg.active} auctions running at once`));
    const newer = await player('newer', { level: 6, days: 10 });
    assert.equal((await auction.eligibility(newer)).limits.active, S.LIMITS.newer.active);
    for (let i = 0; i < S.LIMITS.newer.perDay; i++) {
        await give(newer, commons[i], 1);
        await auction.list(newer, commons[i], S.PRICES[1].min);
    }
    await give(newer, commons[5], 1);
    await rejects(auction.list(newer, commons[5], S.PRICES[1].min), /auctions (running at once|a day)/);

    // ── Leading on too many auctions at once ──
    const { rows: running } = await q(`SELECT id FROM auctions WHERE status = 'active' ORDER BY id`);
    assert.ok(running.length >= 2);
    const greedy = await player('greedy');
    await q('UPDATE auctions SET high_bidder = $1, high_bid = start_price WHERE id = $2', [greedy, running[0].id]);
    const leadCap = S.MAX_LEADING_BIDS;
    S.MAX_LEADING_BIDS = 1;   // (leading on one: the cap)
    await rejects(auction.bid(greedy, running[1].id, S.PRICES[1].min), /top bidder on 1 auctions/);
    S.MAX_LEADING_BIDS = leadCap;
    await q(`UPDATE auctions SET high_bidder = NULL, high_bid = NULL WHERE high_bidder = $1`, [greedy]);

    // ── Flags: the same IP address, the same two players again and again ──
    const twin = await player('twin', { ip: 'ip-seller' });   // made from the seller's connection
    await give(seller, commons[7], 3);
    await q(`UPDATE auctions SET status = 'cancelled', settled_at = NOW() WHERE seller_id = $1 AND status = 'active'`, [seller]);
    await q(`UPDATE auctions SET created_at = NOW() - INTERVAL '2 days' WHERE seller_id = $1`, [seller]);
    r = await auction.list(seller, commons[7], S.PRICES[1].min);
    await auction.bid(twin, r.auction.id, S.PRICES[1].min);
    await expire(r.auction.id);
    await auction.settleDue();
    let { rows: [sale] } = await q('SELECT flags FROM auctions WHERE id = $1', [r.auction.id]);
    assert.deepEqual(sale.flags, ['same_ip']);
    for (let i = 0; i < S.REPEAT_PAIR_SALES; i++) {   // (the first earlier sale was seller → rival; these are seller → buyer)
        r = await auction.list(seller, commons[7], S.PRICES[1].min);
        await auction.bid(buyer, r.auction.id, S.PRICES[1].min);
        await expire(r.auction.id);
        await auction.settleDue();
        await give(seller, commons[7], 3);
    }
    ({ rows: [sale] } = await q('SELECT flags FROM auctions WHERE id = $1', [r.auction.id]));
    assert.deepEqual(sale.flags, ['repeat_pair']);
    const rep = await auction.report(30);
    assert.ok(rep.flagged.length >= 2);
    assert.ok(rep.pairs.some(p => [p.a, p.b].includes('buyer') && p.sales >= S.REPEAT_PAIR_SALES));
    assert.ok(rep.sharedSignups.some(g => g.includes('seller') && g.includes('twin')));

    // ── Deleting an account mid-auction ──
    r = await auction.list(seller, commons[7], S.PRICES[1].min);
    const kbuyer = await karat(buyer);
    await auction.bid(buyer, r.auction.id, S.PRICES[1].min + 20);
    await deleteAccount(seller);
    assert.equal(await karat(buyer), kbuyer, "the seller left: the bid comes back");
    assert.ok((await mails(buyer)).some(s => /^Auction cancelled/.test(s)));
    ({ rows: [sale] } = await q('SELECT status FROM auctions WHERE id = $1', [r.auction.id]));
    assert.equal(sale.status, 'cancelled');
    await give(rival, commons[2], 2);
    r = await auction.list(rival, commons[2], S.PRICES[1].min);
    await auction.bid(buyer, r.auction.id, S.PRICES[1].min);
    await deleteAccount(buyer);
    ({ rows: [sale] } = await q('SELECT status, high_bidder, high_bid FROM auctions WHERE id = $1', [r.auction.id]));
    assert.equal(sale.status, 'active');
    assert.equal(sale.high_bidder, null, "the deleted top bidder's bid is gone");
    await expire(r.auction.id);
    await auction.settleDue();
    assert.equal(await owned(rival, commons[2]), 2, 'with no bid left it goes back to the seller');

    // ── The dealers' lots: a day's batch, once; animated ones and covers go to whoever wins them ──
    const dealers = require('./dealers');
    const cards = await dealers.stock(pool);
    assert.ok(cards.length > 300 && !cards.some(c => prizes.has(c.id)), 'dealers bring what packs give, no prizes');
    const sold = Object.keys(require('./variants').STYLES).filter(k => require('./variants').STYLES[k].buy);
    let anims = 0, inCovers = 0, nows = 0;
    for (let n = 0; n < 200; n++) {
        const day = dealers.batch(cards, sold, Math.random, ['Slick Vinnie']);
        assert.equal(day.length, S.DEALERS.LOTS);
        assert.equal(new Set(day.map(l => l.dealer)).size, day.length, 'each dealer goes by a name of their own');
        assert.equal(new Set(day.map(l => l.card)).size, day.length);
        for (const l of day) {
            const { min, max } = auction.priceRange(l.rarity, l.cover, l.anim);
            assert.ok(l.start >= min && l.start <= max && Number.isInteger(l.start), `${l.card}: ${l.start} is outside ${min}-${max}`);
            assert.ok(l.buyNow == null || (l.buyNow > l.start && l.buyNow <= max));
            assert.ok(!(l.anim && l.cover) && l.dealer !== 'Slick Vinnie' && l.hours <= S.DURATION_HOURS && l.hours >= S.DURATION_HOURS - S.DEALERS.SPREAD_HOURS);
            anims += l.anim; inCovers += !!l.cover; nows += l.buyNow != null;
        }
    }
    const lotsMade = 200 * S.DEALERS.LOTS;
    assert.ok(Math.abs(anims / lotsMade - S.DEALERS.ANIMATED) < 0.04 && Math.abs(inCovers / lotsMade - S.DEALERS.COVER) < 0.04 && nows > 0, `${anims} animated, ${inCovers} covers of ${lotsMade}`);
    assert.equal(await dealers.restock(), S.DEALERS.LOTS);
    assert.equal(await dealers.restock(), 0, 'once a day');
    delete require.cache[require.resolve('./dealers')];
    assert.equal(await require('./dealers').restock(), 0, 'nor again when the server restarts');
    const guest = await player('guest', { karat: 200000 });
    let shown = (await auction.browse(guest)).filter(a => a.dealer);
    assert.equal(shown.length, S.DEALERS.LOTS);
    assert.ok(shown.every(a => a.seller && !a.mine && a.minBid === a.startPrice));
    const some = commons[3];
    const dealt = async (anim, cover, buyNow = null) => (await q(
        `INSERT INTO auctions (dealer, card_id, rarity, start_price, buy_now, ends_at, cover, anim) VALUES ('Slick Vinnie', $1, 1, 60, $2, NOW() + INTERVAL '1 day', $3, $4) RETURNING id`,
        [await cardId(some), buyNow, cover, anim])).rows[0].id;
    let lot = await dealt(true, null);
    assert.ok((await auction.browse(guest, { covers: true })).some(a => a.id === Number(lot) && a.anim), 'animated ones are among the special lots');
    r = await auction.bid(guest, lot, 60);
    assert.equal(r.auction.maxPrice, S.PRICES[1].max * S.ANIMATED_PRICE.max);
    await rejects(auction.bid(guest, await dealt(true, null), 60), /already the top bidder for an animated/);
    await q('UPDATE players SET dust = 100000 WHERE id = $1', [guest]);
    await give(guest, some, 1);
    await rejects(require('./animated').acquire(guest, some, 'dust'), /top bidder for an animated/);
    await expire(lot);
    await auction.settleDue();
    assert.equal(await owned(guest, some), 2);
    assert.deepEqual(await require('./animated').owned(guest), [some], 'the winner has its animated version');
    assert.ok((await mails(guest)).some(m => /\(animated\)/.test(m)));
    await rejects(auction.buyNow(guest, await dealt(true, null, 90), 90), /already have the animated/);
    lot = await dealt(false, sold[0], 120);
    const kguest = await karat(guest);
    await auction.buyNow(guest, lot);
    assert.equal(await karat(guest), kguest - 120);
    assert.ok((await q('SELECT 1 FROM variant_cards WHERE player_id = $1 AND card_id = $2 AND style = $3', [guest, some, sold[0]])).rowCount, 'and its cover');
    lot = await dealt(false, null);
    await expire(lot);
    await auction.settleDue();
    assert.equal((await q('SELECT status FROM auctions WHERE id = $1', [lot])).rows[0].status, 'unsold', "nobody bid: it's gone");
    assert.equal((await auction.overview(guest)).dealers.lots, S.DEALERS.LOTS);

    // ── Old auctions are forgotten ──
    await q(`UPDATE auctions SET settled_at = NOW() - make_interval(days => $1) WHERE status <> 'active'`, [S.KEEP_DAYS + 1]);
    assert.ok(await auction.cleanup() > 0);
    assert.equal((await q(`SELECT COUNT(*)::int AS n FROM auctions WHERE status <> 'active'`)).rows[0].n, 0);

    const ov = await auction.overview(rival);
    assert.equal(ov.eligible, true);
    assert.equal(ov.rules.saleFeePct, S.SALE_FEE_PCT);
    mine = await auction.mine(rival);
    assert.ok(Array.isArray(mine.selling) && Array.isArray(mine.bidding));

    await pool.end();
    console.log('Auction house: ok');
})().catch(err => {
    console.error(err);
    process.exit(1);
});
