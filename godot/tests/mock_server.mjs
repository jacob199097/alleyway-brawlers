// A fake game server for testing the Godot menus without the real backend or a database.
// Same routes and response shapes as backend/routes/*; state lives in memory only.
//   node godot/tests/mock_server.mjs [port]      (default 3999)
// Then set Settings → Server → http://127.0.0.1:3999 and log in with any email/password
// (each email is its own account). Online matches run on the real backend/socket/onlineMatch.js.
import http from 'node:http';
import fs from 'node:fs';
import { randomUUID } from 'node:crypto';
import { createRequire } from 'node:module';
import { CARD_CATALOG } from '../../shared/cards.js';
import { pickableClans, starterRecipe, freeAvatars, clanBlurb } from '../../shared/clans.js';

/** EXTRA_CLANS=8: that many made-up clans too (to see the screens with 10 clans). */
function extraClans() {
    const names = ['Syndicate', 'Ronin', 'Voodoo', 'Chrome', 'Lucky Sevens', 'Tide', 'Ember', 'Phantom', 'Iron', 'Jade'];
    const colors = ['#e05252', '#e0a052', '#52e0a0', '#52a0e0', '#f2c14e', '#4fc3ff', '#ff7a3d', '#b8b4cc', '#9aa4b2', '#52e07a'];
    return Array.from({ length: Number(process.env.EXTRA_CLANS || 0) }, (_, i) => ({
        id: names[i].toLowerCase().replace(/ /g, '_'), name: names[i], color: colors[i], cards: 30, blurb: 'A made-up clan for the screenshots.' }));
}

const port = Number(process.argv[2] || 3999);
const PUZZLES = await import('../../shared/puzzles.js');
const riddle = { tries: 0, solved: false, moves: null, streak: Number(process.env.PUZZLE_STREAK || 2) };   // the Daily Puzzle (backend/economy/puzzle.js)
const puzzleDay = process.env.PUZZLE_DAY || new Date().toISOString().slice(0, 10);
const puzzlePay = (n) => ({ karat: { easy: 50, medium: 75, hard: 125 }[PUZZLES.puzzleOf(puzzleDay).level], ...(n % 7 === 0 ? { free_packs: 1 } : {}) });
const TURF = await import('../../shared/turf.js');
const turfClears = new Map();   // player id → {bossId: {level: {clears, attempts, best_turns}}}
// Veteran cards (backend/economy/veterans.js shape): a few of the catalogue's cards at each tier
const VET_TIERS = [{ tier: 1, xp: 15, name: 'Seasoned' }, { tier: 2, xp: 45, name: 'Battle-Scarred' }, { tier: 3, xp: 120, name: 'Street Legend' }];
const vetWins = (i) => [42, 17, 16, 6, 5, 3][i] ?? 0;
const vetXp = (i) => vetWins(i) * 3 + 4;   // (4 losses each)
const vetTier = (xp) => VET_TIERS.filter(t => xp >= t.xp).length;
// The turf map (backend/economy/territory.js overview shape): made-up standings over the real arenas
const ARENA_LIST = JSON.parse(fs.readFileSync(new URL('../data/arenas.json', import.meta.url), 'utf8'));
const CREWS = [['Night Shift', 'NS', '#3f8cff', 0], ['Dockside Kings', 'DOCK', '#ff8a2a', 1], ['Neon Saints', 'NEON', '#ff5fb0', 2], ['Brickyard', 'BRK', '#e23b3b', 4], ['The Quiet Ones', 'Q1', '#4fd06a', 5]]
    .map(([name, tag, color, shape], i) => ({ id: 'crew-' + i, name, tag, color, shape }));
const crewOf = (c) => ({ id: c.id, name: c.name, tag: String(c.tag).toUpperCase(), color: c.color, shape: c.shape, open: c.open ?? true, role: 'boss', points: 118, rank: 2, crews: 5, runs: ['The Docks', 'Neon Rooftop'],
    members: [['me', player.username, 'boss', 41, true], ['m1', 'AlleyCat', 'captain', 38, true], ['m2', 'Brickhouse', 'member', 27, false], ['m3', 'Lucky', 'member', 9, false], ['m4', 'NewKid', 'member', 3, true]]
        .map(([id, username, role, points, on], i) => ({ id: i ? id : player.id, username, avatar: i ? 'level:' + (i * 5) : player.avatar_url, level: 4 + i * 6, online: on, role, points })),
    requests: [{ id: 'r1', username: 'Knuckles', avatar: 'level:10', level: 12, kind: 'request' }], invites: [{ id: 'r2', username: 'Sparrow', avatar: null, level: 7, kind: 'invite' }] });
let myCrew = null, crewClaimed = false;
// This week's crew battle (backend/economy/crewBattles.js overview shape): two attacks made, last week's not paid yet
let battlePaid = false;
const battleStars = { us: 14, them: 11 };
const battleSide = (c, stars) => ({ name: c.name, tag: c.tag, color: c.color, shape: c.shape, stars });
function crewBattle() {
    const faces = Object.values(CARD_CATALOG).filter(c => c.cardType === 'gang_member' && (c.rarity || 1) >= 3);
    const heads = Object.values(CARD_CATALOG).filter(c => c.cardType === 'leader');
    const theirs = ['Vex', 'Mister Midnight', 'Ratchet', 'Saint Nine', 'Big Dolores', 'Cobble', 'Wire'].map((username, i) => {
        const l = heads[(i * 5 + 2) % heads.length], own = i !== 3 && i !== 6;
        return { id: i === 6 ? 'gang:6' : 'foe-' + i, username, avatar: 'card:' + faces[(i * 11 + 4) % faces.length].id, level: i === 6 ? null : 31 - i * 4, leader: own ? l.id : null, clan: l.clan, standin: !own, hired: i === 6,
            best: [3, 2, 0, 1, 0, 3, 0][i], tries: [2, 1, 1, 2, 0, 1, 0][i], mine: [3, null, 0, null, null, null, null][i] };
    });
    const ago = (h) => new Date(Date.now() - h * 3600e3).toISOString();
    return { attacks: 3, starMorale: [2000, 4000], streetMax: 3, pays: { win: 200, draw: 120, loss: 75 },
        reward: battlePaid ? null : { karat: 200, weeks: [{ week: '2026-12-14', karat: 200, result: 'win', us: battleSide(myCrew || CREWS[0], 19), them: battleSide(CREWS[3], 12) }] },
        battle: myCrew && { endsAt: new Date(Date.now() + 2 * 86400e3 + 5 * 3600e3).toISOString(), counted: 15, gang: false, left: 1,
            us: { ...battleSide(myCrew, battleStars.us), made: 8, members: myCrew.members.map((m, i) => ({ id: m.id, username: m.username, avatar: m.avatar, level: m.level, made: [2, 3, 2, 1, 0][i] ?? 0, stars: [3, 6, 4, 1, 0][i] ?? 0 })) },
            them: { ...battleSide(CREWS[1].id === myCrew.id ? CREWS[2] : CREWS[1], battleStars.them), made: 6, members: theirs },
            log: [['us', 'raid', 3, 'AlleyCat', 'Vex', 0.4], ['them', 'raid', 2, 'Ratchet', 'Lucky', 1.2], ['us', 'street', 1, 'Brickhouse', 'Saint Nine', 3], ['us', 'raid', 0, player.username, 'Ratchet', 5], ['them', 'raid', 0, 'Vex', 'AlleyCat', 7], ['us', 'raid', 3, player.username, 'Vex', 9], ['them', 'raid', 3, 'Big Dolores', 'NewKid', 26]]
                .map(([side, kind, stars, who, target, h]) => ({ side, kind, stars, who, target, at: ago(h) })),
            record: { wins: 3, losses: 1, draws: 0, last: null } } };
}
let turfClaimed = false;

const cards = Object.values(CARD_CATALOG).map(c => ({
    id: randomUUID(), name: c.name, clan: c.clan, clan_tag: c.clanTag, card_type: c.cardType,
    subtype: c.subtype ?? null, level: c.level ?? 1, authority: c.authority ?? 0,
    attack: c.attack ?? null, defense: c.defense ?? null, rarity: c.rarity ?? 1,
    art_url: c.id, effect_text: c.effectText ?? '', flavour_text: c.flavourText ?? null,
}));
const byId = new Map(cards.map(c => [c.id, c]));
const inventory = new Map(cards.map(c => [c.id, 3]));
const freshCards = new Set(process.env.MOCK_NEW ? cards.filter((c, i) => i % 13 === 4).map(c => c.art_url) : []);   // (NEW! ones: MOCK_NEW=1)
// For packs: the cards this player had before (every fifth one is missing, so packs can show NEW)
const collected = new Set(cards.filter((c, i) => i % 5 !== 0).map(c => c.id));
let packsOpened = 0;
cards.filter(c => c.rarity <= 2).slice(0, 4).forEach(c => inventory.set(c.id, 5));   // a few extras to scrap
if (process.env.MOCK_LACKS) cards.forEach((c, i) => { if (i % 3 === 0) inventory.delete(c.id); });   // (a third of the cards not owned: --deck-only's pasted codes)

// Crafting and achievements use the real definitions (backend/economy/*.js; nothing there connects to a database)
const _require = createRequire(import.meta.url);
const { VALUES: CRAFT_VALUES } = _require('../../backend/economy/crafting.js');
const achievementDefs = await _require('../../backend/economy/achievements.js').definitions();
const unlocked = new Map(achievementDefs.filter((a, i) => i % 3 === 0).map((a, i) => [a.id, new Date(Date.now() - i * 86400e3).toISOString()]));
const craftSummary = (p) => {
    let extras = 0, extrasDust = 0;
    for (const c of cards) {
        const n = Math.max(0, (inventory.get(c.id) || 0) - (c.card_type === 'leader' ? 1 : 3));
        extras += n; extrasDust += n * CRAFT_VALUES[c.rarity].scrap;
    }
    return { dust: p.dust, values: CRAFT_VALUES, maxCopies: 3, extras, extrasDust, seasonPrizes: { card_pira_038: 0 } };
};
const looks = () => {
    const got = achievementDefs.filter(a => unlocked.has(a.id));
    return { avatars: [...freeAvatars(), ...got.map(a => a.reward.avatar).filter(Boolean)],
        titles: got.filter(a => a.reward.title).map(a => ({ id: a.id, text: a.reward.title })),
        backs: got.map(a => a.reward.back).filter(Boolean) };
};

// One account per email; the token names the account. `player` is whoever made the request.
const players = new Map();   // token → player
function loginAs(email) {
    const token = `mock-token:${email}`;
    if (!players.has(token)) {
        const name = email.split('@')[0];
        players.set(token, {
            id: randomUUID(), username: name.charAt(0).toUpperCase() + name.slice(1), email, karat: 1200,
            contraband: 300, level: 6, xp: 3300, rank: 'enforcer', rank_points: 640, rank_next: { tier: 'underboss', min: 1000, from: 500 }, most_played: { clan: pickableClans()[2]?.id, name: pickableClans()[2]?.name, level: 4 }, last_played_at: new Date(Date.now() - 3 * 3600e3).toISOString(), wins: 12, losses: 7, draws: 0,
            avatar_url: null, profile_bio: 'Running these streets.', first_win_ready: true, ghost: { on: true, wins: 12, losses: 8, news: process.env.MOCK_QUIET ? { wins: 0, losses: 0 } : { wins: 3, losses: 1 } }, chosen_clan: pickableClans()[0]?.id ?? null,
            created_at: new Date().toISOString(), collection_pct: 100, token, dust: 1850, title: null, title_id: null, card_back: null, free_packs: 2,
        });
    }
    return players.get(token);
}
let player = loginAs('test@example.com');
const byPlayerId = (id) => [...players.values()].find(p => p.id === id);

// Starter deck: Lv.1 characters and effects, up to 40 cards, King Roan as leader
const deckCards = new Map();
let total = 0;
for (const c of cards) {
    if (c.card_type === 'leader' || (c.card_type === 'gang_member' && c.level > 1)) continue;
    const n = Math.min(2, 40 - total);
    if (n > 0) { deckCards.set(c.id, n); total += n; }
}
const leader = cards.find(c => c.card_type === 'leader');
const decks = [
    { id: randomUUID(), name: 'Nebula Starter', is_active: true, leader_card_id: leader.id, cards: deckCards, updated_at: new Date().toISOString() },
    { id: randomUUID(), name: 'Half Built', is_active: false, leader_card_id: null, cards: new Map([...deckCards].slice(0, 6)), updated_at: new Date().toISOString() },
];

const mail = [
    { id: randomUUID(), sender: 'System', subject: 'Welcome to the Nebula', body: 'Your starter inventory and a 40-card Nebula deck have been added to your account.\n\nOpen the Deck Editor to customise it.', read_at: null, created_at: new Date().toISOString() },
    { id: randomUUID(), sender: 'Daily Quests', subject: 'Reward delivered', body: '+50 Karat for winning a match today.', read_at: new Date().toISOString(), created_at: new Date(Date.now() - 86400e3).toISOString() },
];
const friends = [
    { friendship_id: randomUUID(), status: 'accepted', friend_id: randomUUID(), friend_username: 'AlleyCat', friend_avatar: 'level:5', is_online: true, level: 9 },
    { friendship_id: randomUUID(), status: 'accepted', friend_id: randomUUID(), friend_username: 'Brickhouse', friend_avatar: null, is_online: false, level: 3 },
    { friendship_id: randomUUID(), status: 'pending', friend_id: randomUUID(), friend_username: 'NewKid', friend_avatar: null, is_online: false, level: 1 },
];
// What's on (backend/economy/events.js; MOCK_EVENTS=1, or a holiday's id: that one): a few presents opened, jobs done, half the track walked
const EVENTS = createRequire(import.meta.url)('../../backend/economy/events.js');
const eventsOn = !process.env.MOCK_EVENTS ? [] : [[process.env.MOCK_EVENTS === '1' ? 'winter' : process.env.MOCK_EVENTS, 'holiday'], ['0', 'season']].map(([id, kind]) => ({
    key: kind === 'season' ? `season:${id}` : `${id}:2026`, id, kind, ends: kind === 'season' ? null : Math.floor(Date.now() / 1000) + 10.4 * 86400, about: EVENTS.DATA[kind === 'season' ? 'seasons' : 'holidays'][id],
    ...(kind === 'season' ? { name: 'Season 0', card: 'card_pira_038' } : {}) }));
const eventRows = new Map(eventsOn.map((e) => [e.key, { base: {}, gifts: 3, today: false, taken: e.kind === 'season' ? ['t1', 't2', 't3', 't4', 't5', 't6'] : ['play'] }]));
const eventNow = { xp: 5180, matches: 8, wins: 5, kos: 17, promotes: 5, awakens: 3, hype_a: 1, packs: process.env.MOCK_EVENTS_DONE ? 3 : 1, ...(process.env.MOCK_EVENTS_DONE ? { kos: 40, hype_a: 2 } : {}) };
const eventView = (e) => EVENTS.view(e, eventRows.get(e.key), eventNow);
function eventClaim({ event, what }) {
    const e = eventsOn.find((x) => x.key === event), row = eventRows.get(event), v = e && eventView(e);
    if (!e) return [409, { error: "That's over." }];
    const ids = what === 'track' ? v.track.map((t, i) => (t.reached && !t.claimed ? `t${i + 1}` : null)).filter(Boolean) : [what];
    const rewards = e.kind === 'season' ? ids.map((t) => v.track[Number(t.slice(1)) - 1].reward) : what === 'gift' ? [v.gifts.list[v.gifts.taken]] : what === 'prize' ? [v.prize.reward] : [v.quests.find((q) => q.id === what).reward];
    if (what === 'gift') { row.gifts++; row.today = true; } else row.taken.push(...ids);
    for (const r of rewards) for (const [k, to] of [['karat', 'karat'], ['dust', 'dust'], ['contraband', 'contraband'], ['packs', 'free_packs']]) player[to] = (player[to] ?? 0) + (r[k] ?? 0);
    return [200, { rewards, event: eventView(e), karat: player.karat, dust: player.dust ?? 0, contraband: player.contraband, free_packs: player.free_packs ?? 0 }];
}
// Variant covers: each player's, as the server would say them
const VARIANTS = createRequire(import.meta.url)('../../backend/economy/variants.js');
const coverBoxes = new Map();
function coverBox(p = player) {
    if (!coverBoxes.has(p.id)) {
        const mine = [...deckCards.keys()].map(id => cards.find(c => c.id === id)).sort((a, b) => b.rarity - a.rarity).map(c => c.art_url);
        const styles = Object.keys(VARIANTS.STYLES);
        coverBoxes.set(p.id, !process.env.MOCK_COVERS ? { owned: [], tokens: [] } : {
            owned: mine.slice(0, 10).map((card, i) => ({ card, style: styles[i % styles.length], worn: true })),
            tokens: [{ source: 'token:flawless', style: 'noir', clan: null, name: 'Untouchable' }, { source: 'token:mastery:nebula:4', style: 'newsprint', clan: 'nebula', name: 'Nebula Mastery 4' },
                { source: 'token:wins_100', style: 'foil', clan: null, name: 'King of the Alley' }] });
    }
    return coverBoxes.get(p.id);
}
async function coverState() {
    return { ...coverBox(), featured: VARIANTS.featured(await VARIANTS.coverable()), resetsIn: 11 * 3600 + 420,
        ways: [{ style: 'foil', clan: null, name: 'The Whole Story', desc: '' }, { style: 'newsprint', clan: null, name: 'Street Fighter', desc: '' },
            { style: 'blacklight', clan: null, name: 'The Main Event', desc: '' }, { style: 'sketch', clan: null, name: 'Archivist', desc: '' }, { style: 'comic', clan: null, name: 'Card Shark', desc: '' }, { style: 'prism', clan: null, name: 'The Long Box', desc: '' }] };
}
async function coverGot(card, style, spent) {
    for (const o of coverBox().owned) if (o.card === card) o.worn = false;
    coverBox().owned.push({ card, style, worn: true });
    return [200, { ...await coverState(), got: { card, style, spent, contraband: player.contraband }, contraband: player.contraband }];
}
const quests = {
    daily: [
        { id: 'daily_win_1', label: 'Win 1 Match', target: 1, rewardKarat: 50, rewardContraband: 0, progress: 1, claimed: false },
        { id: 'daily_win_3', label: 'Win 3 Matches', target: 3, rewardKarat: 150, rewardContraband: 0, progress: 1, claimed: false },
        { id: 'daily_play_10', label: 'Play 10 Cards', target: 10, rewardKarat: 50, rewardContraband: 0, progress: 6, claimed: false },
        { id: 'daily_pack', label: 'Open a Crew Pack', target: 1, rewardKarat: 0, rewardContraband: 15, progress: 0, claimed: false },
    ],
    main: [
        { id: 'wins_10', label: 'Win 10 Matches', target: 10, rewardKarat: 200, progress: 10, claimed: false },
        { id: 'wins_50', label: 'Win 50 Matches', target: 50, rewardKarat: 500, progress: 12, claimed: false },
        { id: 'reach_lv10', label: 'Reach Level 10', target: 10, rewardKarat: 300, progress: 6, claimed: false },
    ],
};
// A new player (MOCK_NEW=1): no matches yet, their first steps (backend/economy/first_steps.js) still to do
const { STEPS: FIRST_STEPS } = createRequire(import.meta.url)('../../backend/economy/first_steps.js');
const firstSteps = process.env.MOCK_NEW ? FIRST_STEPS.map(s => ({ id: s.id, label: s.label, target: s.target, go: s.go, reward: s.reward, progress: 0, claimed: false })) : [];
const firstDone = (id) => { const s = firstSteps.find(x => x.id === id); if (s) s.progress = s.target; };
const firstClaim = (id) => {
    const s = firstSteps.find(x => x.id === id);
    if (!s || s.claimed || s.progress < s.target) return [400, { error: 'Quest not yet complete.' }];
    s.claimed = true;
    player.karat += s.reward.karat || 0; player.dust += s.reward.dust || 0; player.free_packs += s.reward.packs || 0;
    return [200, { success: true, reward: s.reward, karat: player.karat, dust: player.dust, contraband: player.contraband, free_packs: player.free_packs }];
};
if (process.env.MOCK_CLAN) player.chosen_clan = process.env.MOCK_CLAN;
if (process.env.MOCK_NEW) Object.assign(player, { level: 1, xp: 0, wins: 0, losses: 0, rank: 'rookie', rank_points: 0, karat: 500, contraband: 0, dust: 0, free_packs: 0 });
const matches = new Map();

function deckSummary(d) {
    const all = pickableClans().map(c => c.id), n = decks.indexOf(d);   // (made-up records: the first deck met every clan but one, the second one clan, the rest nothing yet)
    const met = d.reset || n > 1 ? [] : all.filter((c, i) => (n ? i === 1 : i !== 3)).flatMap((clan, i) => [
        { clan, kind: 'players', games: [5, 3, 8, 4, 2, 3][i] ?? 2, wins: [4, 0, 5, 2, 1, 3][i] ?? 1, draws: i === 2 ? 1 : 0 }, { clan, kind: 'cpu', games: 3 + i, wins: [3, 1, 4, 5, 4, 2][i] ?? 2, draws: 0 }]);
    const sum = (k) => met.reduce((s, m) => s + m[k], 0);
    return { id: d.id, name: d.name, is_active: d.is_active, updated_at: d.updated_at, games: d.games ?? sum('games'), wins: d.wins ?? sum('wins'), draws: d.draws ?? sum('draws'),
        recent: met.length ? (n ? 'LWWDW' : 'WLLWWLDWWW') : '', record_since: null, matchups: met, leader: d.leader_card_id ? byId.get(d.leader_card_id)?.art_url : null,
        card_count: [...d.cards.values()].reduce((s, n) => s + n, 0) };
}

// Auctions: twelve lots from all over the catalogue (one yours, one you lead, a few with Buy Now), ending minutes and hours apart
const AUCTION = _require('../../backend/economy/auction_settings.js');
const lots = [...cards].sort((a, b) => b.rarity - a.rarity).filter((c, i) => i % 23 === 0).slice(0, 12).map((c, i) => {
    const { min, max } = AUCTION.PRICES[c.rarity], bids = [4, 0, 7, 1, 0, 2, 0, 3, 0, 0, 5, 1][i] ?? 0, high = bids ? Math.min(max, min + 25 * bids) : null;
    return { id: i + 1, card: c.art_url, name: c.name, rarity: c.rarity, cover: process.env.MOCK_COVERS ? [null, 'noir', null, 'blacklight', null, null, 'newsprint', 'sketch'][i] ?? null : null, seller: ['AlleyCat', 'Brickhouse', 'Lucky', 'NewKid'][i % 4], mine: i === 5, startPrice: min, highBid: high, bids,
        minBid: high ? Math.min(max, high + AUCTION.MIN_RAISE) : min, buyNow: i % 3 === 1 ? max - 10 : null, canBuyNow: i % 3 === 1 && !bids, maxPrice: max, leading: i === 2,
        status: 'active', endsAt: new Date(Date.now() + [4, 38, 95, 170, 240, 300, 420, 560, 700, 860, 1100, 1380][i] * 60e3).toISOString(), settledAt: null, saleFee: null };
});
// (and three of the dealers', backend/economy/dealers.js: one of them animated, one in a cover)
for (const [i, [id, dealer, anim, cover]] of [['card_unde_034', 'Slick Marge', true, null], ['card_mili_044', 'Otis the Fence', false, 'glass'], ['card_arso_012', 'Lucky Pearl', false, null]].entries()) {
    const c = cards.find(c => c.art_url === id), min = AUCTION.DEALERS.RESERVE[c.rarity][0] * (anim ? 2.5 : cover ? 2 : 1);
    lots.push({ ...lots[4], id: 100 + i, card: id, name: c.name, rarity: c.rarity, cover, anim, seller: dealer, dealer: true, startPrice: min, highBid: null, bids: 0, minBid: min, leading: false, mine: false,
        buyNow: i === 1 ? min * 2 : null, canBuyNow: i === 1, endsAt: new Date(Date.now() + [22, 23, 21][i] * 3600e3).toISOString() });
}
const auctionInfo = () => ({ dealers: { lots: AUCTION.DEALERS.LOTS, nextIn: 19000 }, eligible: true, reasons: [], karat: player.karat, limits: { ...AUCTION.LIMITS.regular, activeUsed: 1, todayUsed: 1, leadingBids: AUCTION.MAX_LEADING_BIDS },
    rules: { minLevel: AUCTION.MIN_LEVEL, minAccountDays: AUCTION.MIN_ACCOUNT_DAYS, durationHours: AUCTION.DURATION_HOURS, snipeSeconds: AUCTION.SNIPE_SECONDS, prices: AUCTION.PRICES, coverPrice: AUCTION.COVER_PRICE,
        listingFeePct: AUCTION.LISTING_FEE_PCT, listingFeeMin: AUCTION.LISTING_FEE_MIN, saleFeePct: AUCTION.SALE_FEE_PCT }, prizes: [] });

const routes = {
    'GET /health': () => [200, { status: 'ok' }],
    'POST /api/auth/login': (b) => {
        if (!b.email || !b.password) return [400, { error: 'email and password are required.' }];
        const p = loginAs(String(b.email).toLowerCase());
        return [200, { token: p.token, player: p }];
    },
    'POST /api/auth/renew': () => [200, { token: player.token }],
    'POST /api/auth/register': () => [201, { pending: true, message: 'Account created.' }],
    // Steam (backend/routes/steam.js): any real-looking ticket is "Steam account 1" (the real server asks Valve).
    // STEAM_NEW=1: that Steam account has no player until "create"
    'GET /api/steam/status': () => [200, { appId: '480', login: true, purchases: true, sandbox: true }],
    'POST /api/steam/login': (b) => {
        if (!/^[0-9a-f]{16,}$/i.test(String(b.ticket || ''))) return [401, { error: "Steam didn't accept the ticket." }];
        const known = [...players.values()].find(x => x.steam_linked);
        if (!known && process.env.STEAM_NEW && !b.create) return [404, { error: 'No player for this Steam account yet.', code: 'no_account' }];
        const p = known || loginAs('steam-player@steam');
        p.steam_linked = true;
        p.has_password = !!known && known.email !== 'steam-player@steam';
        if (!known) p.chosen_clan = null;
        console.log('STEAM LOGIN', p.username, 'ticket', String(b.ticket).length / 2, 'bytes');
        return [known ? 200 : 201, { token: p.token, player: p, created: !known }];
    },
    'POST /api/steam/link': (b) => {
        if (!/^[0-9a-f]{16,}$/i.test(String(b.ticket || ''))) return [401, { error: "Steam didn't accept the ticket." }];
        player.steam_linked = true;
        return [200, { linked: true }];
    },
    'POST /api/auth/forgot-password': () => [200, { success: true }],
    'GET /api/profile/me': () => [200, player],
    'PATCH /api/profile/me': (b) => { if (b.avatarUrl) player.avatar_url = b.avatarUrl; return [200, { success: true }]; },
    'GET /api/craft': () => [200, craftSummary(player)],
    'POST /api/craft/scrap': (b) => {
        const c = cards.find(x => x.art_url === b.card);
        if (!c || !inventory.get(c.id)) return [400, { error: "You don't own that card." }];
        inventory.set(c.id, inventory.get(c.id) - 1);
        player.dust += CRAFT_VALUES[c.rarity].scrap;
        return [200, { dust: player.dust, quantity: inventory.get(c.id), gained: CRAFT_VALUES[c.rarity].scrap }];
    },
    'POST /api/craft/make': (b) => {
        const c = cards.find(x => x.art_url === b.card);
        if (!c) return [400, { error: "That card can't be crafted." }];
        const cost = CRAFT_VALUES[c.rarity].craft;
        if ((inventory.get(c.id) || 0) >= (c.card_type === 'leader' ? 1 : 3)) return [400, { error: 'You already have all a deck can use.' }];
        if (player.dust < cost) return [400, { error: `You need ${cost} Dust to craft ${c.name}.` }];
        player.dust -= cost;
        inventory.set(c.id, (inventory.get(c.id) || 0) + 1);
        return [200, { dust: player.dust, quantity: inventory.get(c.id), spent: cost }];
    },
    'POST /api/craft/extras': () => {
        const { extras, extrasDust } = craftSummary(player);
        for (const c of cards) inventory.set(c.id, Math.min(inventory.get(c.id) || 0, c.card_type === 'leader' ? 1 : 3));
        player.dust += extrasDust;
        return [200, { dust: player.dust, gained: extrasDust, scrapped: extras }];
    },
    'GET /api/achievements': () => [200, {
        achievements: achievementDefs.map(a => ({ id: a.id, name: a.name, desc: a.desc, reward: a.reward, clan: a.clan || null,
            target: a.target, progress: unlocked.has(a.id) ? a.target : Math.floor(a.target * 0.6),
            unlocked: unlocked.has(a.id), unlockedAt: unlocked.get(a.id) || null })),
        cosmetics: looks(),
        equipped: { avatar: player.avatar_url, title: player.title_id, back: player.card_back, banner: player.banner ?? null },
        // Clan mastery (backend/economy/mastery.js shape)
        mastery: [
            { clan: 'militia', name: 'Militia', color: '#9be655', level: 2, max: 10, xp: 420, floor: 300, next: 700, games: 6, wins: 3,
                rewards: [{ level: 3, reward: { avatar: 'card:card_mili_014' } }, { level: 4, reward: { title: 'Militia Veteran' } }] },
            { clan: 'nebula', name: 'Nebula', color: '#9b7bff', level: 5, max: 10, xp: 1950, floor: 1800, next: 2500, games: 25, wins: 15,
                rewards: [{ level: 6, reward: { avatar: 'card:card_nebu_035' } }] },
        ],
    }],
    // The weekly challenge (backend/routes/challenge.js shape)
    'GET /api/challenge': () => [200, { week: 2905, id: 'war_chest', name: 'War Chest', text: 'Both players start with 3 Authority.',
        ends_at: '2026-10-19T00:00:00.000Z', reward: { karat: 300, free_packs: 1 }, won: false }],
    'GET /api/puzzle': () => {
        const { answer, share, ...puzzle } = PUZZLES.puzzleOf(puzzleDay);
        return [200, { day: puzzleDay, puzzle, level: puzzle.level, tries: riddle.tries, solved: riddle.solved, moves: riddle.moves, streak: riddle.streak, streak_days: 7,
            reward: puzzlePay(riddle.streak + (riddle.solved ? 0 : 1)), hint_after: 3, seconds_left: 18720, played: 131, solvers: 48 }];
    },
    'POST /api/puzzle/try': () => [200, { tries: ++riddle.tries }],
    'POST /api/puzzle/hint': () => [200, { hint: PUZZLES.puzzleOf(puzzleDay).answer.find(a => a.kind !== 'next') }],
    'POST /api/puzzle/solve': (b) => {
        const p = PUZZLES.puzzleOf(puzzleDay);
        const r = PUZZLES.replay(p, b.moves);
        if (!r.won) return [422, { error: "Those moves don't win it on the server's rules." }];
        const first = !riddle.solved;
        if (first) riddle.streak++;
        const reward = first ? puzzlePay(riddle.streak) : {};
        Object.assign(riddle, { solved: true, moves: r.moves });
        player.karat += reward.karat || 0;
        return [200, { solved: true, first, moves: r.moves, best: Math.min(p.moves, r.moves), tries: first ? riddle.tries : null, reward, streak: riddle.streak, karat: player.karat, free_packs: player.free_packs, played: 132, solvers: 49 }];
    },
    // (for the tour: the day's answer, which the real server never tells)
    'GET /api/puzzle/answer': () => [200, PUZZLES.puzzleOf(puzzleDay).answer],
    'POST /api/achievements/equip': (b) => {
        if (b.avatar !== undefined) player.avatar_url = b.avatar;
        if (b.title !== undefined) { player.title_id = b.title; player.title = looks().titles.find(t => t.id === b.title)?.text ?? null; }
        if (b.back !== undefined) player.card_back = b.back;
        if (b.banner !== undefined) player.banner = b.banner;
        return [200, { ok: true }];
    },
    // The daily reward (backend/economy/daily.js shape): taken already, so the tour isn't held up
    // Turf Defense (backend/economy/turf.js status, with clears kept in memory)
    'GET /api/story': () => [200, storyStatus()],
    'POST /api/story/choice': (b) => storyChoice(b),
    'GET /api/turf': () => {
        const clears = turfClears.get(player.id) || {};
        const open = (b, n) => n <= 1 || (clears[b]?.[n - 1]?.clears || 0) > 0;
        return [200, { loss: TURF.BOSS_DATA.loss || {}, waiting: coop?.waiting() || {}, bosses: TURF.BOSSES.map(b => ({
            ...TURF.bossInfo(b, b.levels[0]), prize_won: (clears[b.id]?.[1]?.clears || 0) > 0,
            levels: b.levels.map(l => ({ level: l.level, name: l.name, morale: l.morale, draw: l.draw || 0, authority: l.authority || 0,
                style: l.style || '', intro: (l.intro || b.lines.intro || [])[0] || '',
                phases: (l.phases || []).map(p => ({ below: p.below, label: p.label })), first_clear: l.first_clear || {}, clear: l.clear || {},
                unlocked: open(b.id, l.level), clears: clears[b.id]?.[l.level]?.clears || 0, attempts: clears[b.id]?.[l.level]?.attempts || 0,
                best_turns: clears[b.id]?.[l.level]?.best_turns ?? null })) })) }];
    },
    'GET /api/veterans': () => {
        const ids = [...deckCards.keys()].map(id => byId.get(id)?.art_url).filter(Boolean);   // (the catalogue's ids, as matches record them)
        const pool = [...new Set(ids.length ? ids : cards.map(c => c.id))].slice(0, 6);
        return [200, { tiers: VET_TIERS, cards: Object.fromEntries(pool.map((id, i) => [id, { wins: vetWins(i), plays: vetWins(i) + 4, xp: vetXp(i), tier: vetTier(vetXp(i)), kos: [118, 41, 24, 8, 3, 0][i] ?? 0 }])) }];
    },
    // Variant covers (backend/economy/variants.js; MOCK_COVERS=1: some got already, and free ones to use)
    'GET /api/variants': async () => [200, await coverState()],
    'POST /api/variants/buy': async (b) => {
        const s = await coverState();
        const f = s.featured.find(x => x.card === b.card && x.style === b.style);
        const cost = f ? f.price : VARIANTS.priceOf((await VARIANTS.coverable())[b.card].rarity);
        if ((player.contraband ?? 0) < cost) return [400, { error: `You need ${cost} Contraband for it.` }];
        player.contraband -= cost;
        return coverGot(b.card, b.style, cost);
    },
    'POST /api/variants/claim': (b) => {
        const t = coverBox().tokens.find(x => x.source === b.token);
        coverBox().tokens = coverBox().tokens.filter(x => x !== t);
        return coverGot(b.card, t.style, 0);
    },
    'POST /api/variants/wear': async (b) => {
        for (const o of coverBox().owned) if (o.card === b.card) o.worn = o.style === b.style;
        return [200, { ...await coverState(), got: { card: b.card, style: b.style ?? null } }];
    },
    // Crews (backend/economy/crews.js): five made-up ones; the player starts in none, invited by one (POST /api/crews/crew-0/join: its boss)
    'GET /api/crews': () => [200, { crew: myCrew, battle: myCrew && { us: battleSide(myCrew, battleStars.us), them: battleSide(CREWS[1], battleStars.them), left: 1, reward: battlePaid ? 0 : 200 }, invites: myCrew ? [] : [{ ...CREWS[1], members: 7 }], asked: [], goals: [{ at: 40, karat: 50 }, { at: 100, karat: 100 }, { at: 200, karat: 200 }],
        reward: myCrew && !crewClaimed ? { karat: 150, weeks: [] } : null, endsAt: new Date(Date.now() + 3 * 86400e3 + 5 * 3600e3).toISOString(), minOwn: 5, topKarat: 50, max: 20, shapes: 6 }],
    'GET /api/crews/battle': () => [200, crewBattle()],
    'POST /api/crews/battle/claim': () => { battlePaid = true; player.karat += 200; return [200, { karat: 200, newKarat: player.karat, won: 1 }]; },
    'GET /api/crews/search': () => [200, CREWS.map((c, i) => ({ ...c, open: i % 2 === 0, members: 20 - i * 4, full: i === 0, points: 131 - i * 24 }))],
    'POST /api/crews': (b) => { if (!b.name || !b.tag) return [400, { error: 'A crew name is 3 to 20 letters or digits.' }]; myCrew = crewOf({ ...b, id: 'crew-mine' }); return [200, {}]; },
    'PATCH /api/crews': (b) => { Object.assign(myCrew, b); return [200, { ok: true }]; },
    'POST /api/crews/claim': () => { crewClaimed = true; player.karat += 150; return [200, { karat: 150, newKarat: player.karat }]; },
    'POST /api/crews/leave': () => { myCrew = null; return [200, { karat: 0, newKarat: player.karat }]; },
    'POST /api/crews/invite': (b) => { (myCrew.invites ??= []).push({ id: 'i-' + b.username, username: b.username, avatar: null, level: 4, kind: 'invite' }); return [200, { joined: false }]; },
    'POST /api/crews/requests/:id': (b, id) => {
        const r = myCrew.requests.find(x => x.id === id);
        for (const k of ['requests', 'invites']) myCrew[k] = myCrew[k].filter(x => x.id !== id);
        if (r && b.yes) myCrew.members.push({ ...r, role: 'member', points: 0, online: true });
        return [200, { ok: true }];
    },
    'POST /api/crews/members/:id': (b, id) => { if (b.kick) myCrew.members = myCrew.members.filter(m => m.id !== id); else myCrew.members.find(m => m.id === id).role = b.role; return [200, { ok: true }]; },
    'POST /api/crews/:id/join': (_b, id) => { myCrew = crewOf(CREWS.find(c => c.id === id)); return [200, { joined: true }]; },
    'POST /api/crews/:id/decline': () => [200, { ok: true }],
    'GET /api/territory': () => {
        const clans = pickableClans();
        const gangs = ['The Rust Jackals', 'The Neon Saints', 'The Bone Hounds', 'The Glass Vipers', 'The Ash Crows'];
        const districts = ARENA_LIST.map((a, i) => {
            const standings = clans.slice(0, 3).map((c, k) => ({ clan: c.id, points: (i * 7 + k * 5) % 13 })).filter(x => x.points > 0).sort((x, y) => y.points - x.points);
            const strength = 3 + (i * 5) % 6;
            const holder = standings[0] && standings[0].points > strength && standings[0].points !== standings[1]?.points ? standings[0].clan : '';
            return { id: a.id, name: a.name, image: a.image, locals: { name: gangs[i % gangs.length], strength, stars: 1 + i % 5 }, clans: standings, holder,
                boss: holder ? { username: i % 2 ? 'AlleyCat' : player.username, points: standings[0].points - 2 } : null,
                mine: i % 3 === 0 && standings[0] ? { [standings[0].clan]: 3 + (i % 4) } : {}, lastHolder: i % 4 === 0 ? clans[i % clans.length].id : '',
                crew: i % 3 === 0 ? { ...CREWS[i % CREWS.length], points: 12 + i } : null };
        });
        const ends = new Date(Date.now() + 3 * 86400e3 + 5 * 3600e3).toISOString().slice(0, 19) + 'Z';
        return [200, { week: '2026-10-26', endsAt: ends, clans: clans.map(c => ({ id: c.id, name: c.name, color: c.color })), districts,
            reward: turfClaimed ? null : { karat: 150, weeks: [{ week: '2026-10-19', karat: 150, districts: [{ id: districts[0].id, name: districts[0].name, clan: clans[0].id, boss: true }, { id: districts[3].id, name: districts[3].name, clan: clans[0].id, boss: false }] }] },
            crews: { top: CREWS.map((c, i) => ({ ...c, rank: i + 1, points: 131 - i * 24, runs: [] })), mine: myCrew && { ...myCrew, members: undefined } },
            karat: { district: 50, boss: 50 }, points: {} }];
    },
    'POST /api/territory/claim': () => {
        const p = player;
        const k = turfClaimed ? 0 : 150;
        turfClaimed = true;
        p.karat += k;
        return [200, { karat: k, newKarat: p.karat }];
    },
    'GET /api/replays': () => [200, [['AlleyCat', 'casual', 'win', 12], ['CPU', 'cpu_ranked', 'loss', 9], ['Brickhouse', 'friendly', 'win', 15]].map(([u, mode, result, turns], i) => ({
        id: '00000000-0000-4000-8000-00000000000' + i, created_at: new Date(Date.now() - i * 86400e3).toISOString(), mode, opponent: { username: u }, result, reason: 'morale', turns }))],
    // Ranked seasons (backend/economy/seasons.js shape). SEASON_DONE=1: a finished season's reward waits to be claimed
    'GET /api/seasons': () => [200, {
        season: { id: 0, name: 'Season 0', subtitle: '', started_at: '2026-11-11T00:00:00.000Z', ends_at: null },
        tiers: [['rookie', 'Rookie', 0, 100, 0], ['street_tough', 'Street Tough', 200, 250, 1], ['enforcer', 'Enforcer', 500, 400, 2],
            ['underboss', 'Underboss', 1000, 600, 3], ['kingpin', 'Kingpin', 1800, 800, 4], ['legend', 'Legend', 3000, 1000, 5]]
            .map(([tier, name, min, karat, free_packs]) => ({ tier, name, min, reward: { karat, free_packs, cards: [], ...(tier === 'legend' ? { prize: true } : {}) } })),
        me: { points: player.rank_points ?? 520, tier: 'enforcer', ranked: 14, peak_points: 1040, peak_tier: 'underboss' },
        unclaimed: process.env.SEASON_DONE ? [{ season: 0, name: 'Season 0', peak_tier: 'kingpin', peak_tier_name: 'Kingpin', peak_points: 1920, ranked_games: 37, reward: { karat: 800, free_packs: 4, cards: [] } }] : [],
        soft_reset_tiers: 2,
    }],
    'POST /api/seasons/claim': () => { player.karat += 800; return [200, { season: 0, name: 'Season 0', peak_tier: 'kingpin', reward: { karat: 800, free_packs: 4, cards: [] }, karat: player.karat, free_packs: 4 }]; },
    'GET /api/events': () => [200, { events: eventsOn.map(eventView) }],
    'POST /api/events/claim': (b) => eventClaim(b),
    'GET /api/daily': () => [200, { day: 3, claimed: true, streak: 3, rewards: [{ karat: 100 }, { dust: 50 }, { karat: 150 }, { dust: 100 }, { karat: 200 }, { dust: 150 }, { karat: 300, free_packs: 1 }] }],
    'POST /api/daily/claim': () => { player.karat += 150; return [200, { day: 3, reward: { karat: 150 }, karat: player.karat, dust: player.dust ?? 0, free_packs: player.free_packs ?? 0 }]; },
    // The leaderboard (backend/economy/leaderboard.js shape): a few rivals around the player
    'GET /api/profile/leaderboard': () => {
        const names = [['Kingpin_Vex', 'kingpin', 2140, 'Legend of the Alley'], ['AlleyCat', 'enforcer', 820, 'Collector'], ['Brickhouse', 'enforcer', 610, null],
            ['NeonDrifter', 'street_tough', 410, null], ['RustBucket', 'street_tough', 300, null], ['Static', 'rookie', 120, null], ['NewKid', 'rookie', 40, null]];
        const clans = pickableClans().map(c => c.id);
        const rows = names.map(([username, rank, rp, title], i) => ({ id: '00000000-0000-0000-0000-00000000010' + i, username, rank, rank_points: rp, title,
            level: 20 - i * 2, wins: 60 - i * 7, losses: 20 + i, avatar_url: 'level:' + (5 * ((i % 3) + 1)), chosen_clan: clans[i % clans.length] ?? null }));
        rows.push({ ...player, rank_points: player.rank_points ?? 240 });
        rows.sort((a, b) => (b.rank_points ?? 0) - (a.rank_points ?? 0) || (b.wins ?? 0) - (a.wins ?? 0));
        rows.forEach((r, i) => { r.place = i + 1; });
        return [200, { top: rows, me: rows.find(r => r.id === player.id), total: rows.length }];
    },
    'GET /api/profile/player/:id': (_b, id) => [200, { id, username: 'AlleyCat', level: 9, xp: 400, rank: 'enforcer', rank_points: 820, rank_next: { tier: 'underboss', min: 1000, from: 500 }, showcase: cards.filter(c => c.rarity >= 5).slice(3, 6).map(c => c.art_url), showcase_looks: Object.fromEntries(cards.filter(c => c.rarity >= 5).slice(3, 6).map((c, i) => [c.art_url, { anim: i !== 1, cover: ['', 'noir', 'glass'][i] }])), most_played: { clan: pickableClans()[1]?.id, name: pickableClans()[1]?.name, level: 7 }, last_played_at: new Date(Date.now() - 2 * 86400e3).toISOString(),
        wins: 41, losses: 22, draws: 2, avatar_url: 'level:5', profile_bio: 'Never lost on my home turf.', chosen_clan: pickableClans()[0]?.id ?? null,
        created_at: '2026-09-02T10:00:00Z', title: 'Collector', achievements: 7, collection_pct: 38.5, is_online: true }],
    'POST /api/profile/inventory/seen': (b) => { for (const id of b.cards || []) freshCards.delete(id); return [200, { seen: (b.cards || []).length }]; },
    'GET /api/profile/inventory': () => [200, cards.map(c => ({ ...c, quantity: inventory.get(c.id), fresh: freshCards.has(c.art_url) })).filter(c => c.quantity > 0)
        .sort((a, b) => b.rarity - a.rarity || a.name.localeCompare(b.name))],
    'GET /api/deck': () => [200, decks.map(deckSummary)],
    'POST /api/deck': (b) => {
        const d = { id: randomUUID(), name: b.name || 'New Deck', is_active: false, leader_card_id: null, cards: new Map(), updated_at: new Date().toISOString() };
        decks.push(d);
        return [201, { id: d.id, name: d.name, is_active: false }];
    },
    'PUT /api/profile/wanted': (b) => {   // (backend/economy/wanted.js)
        player.wanted = (player.wanted || []).filter(id => id !== b.card);
        if (b.on === true) player.wanted.unshift(b.card);
        return [200, { wanted: player.wanted }];
    },
    'PUT /api/profile/showcase': (b) => { player.showcase = b.cards; player.showcase_looks = b.looks || {}; return [200, { showcase: b.cards, showcase_looks: player.showcase_looks }]; },
    'PUT /api/profile/ghost': (b) => { player.ghost = { ...player.ghost, on: b.on === true }; return [200, { ghost: player.ghost }]; },
    'POST /api/profile/ghost/told': () => { player.ghost.news = { wins: 0, losses: 0 }; return [200, { success: true }]; },
    'POST /api/deck/:id/record/reset': (_b, id) => { decks.find(x => x.id === id).reset = true; return [200, { success: true }]; },
    'GET /api/deck/:id': (_b, id) => {
        const d = decks.find(x => x.id === id);
        if (!d) return [404, { error: 'Deck not found.' }];
        return [200, { ...deckSummary(d), cards: [...d.cards].map(([cid, copies]) => ({ ...byId.get(cid), copies })),
            leader: d.leader_card_id ? byId.get(d.leader_card_id) : null,
            hideout: [...(d.hideout || new Map())].map(([cid, copies]) => ({ ...byId.get(cid), copies })) }];
    },
    'PUT /api/deck/:id/cards': (b, id) => {
        const d = decks.find(x => x.id === id);
        const n = (b.cards || []).reduce((s, c) => s + c.copies, 0);
        if (n !== 40) return [400, { error: `Deck must be exactly 40 cards (currently ${n}).` }];
        d.cards = new Map(b.cards.map(c => [c.cardId, c.copies]));
        if (b.leaderCardId !== undefined) d.leader_card_id = b.leaderCardId;
        if (b.hideout !== undefined) d.hideout = new Map(b.hideout.map(c => [c.cardId, c.copies]));
        return [200, { success: true, totalCopies: n }];
    },
    'PATCH /api/deck/:id/activate': (_b, id) => { decks.forEach(d => d.is_active = d.id === id); return [200, { success: true }]; },
    'GET /api/shop/contraband': () => [200, { open: !process.env.CB_CLOSED, message: process.env.CB_CLOSED ? 'Contraband goes on sale when the game is released.' : '',
        bundles: [[500, 499], [1200, 999], [2500, 1999], [7000, 4999], [15000, 9999]].map(([n, c]) => ({ id: `cb_${n}`, contraband: n, priceCents: c })) }],
    'GET /api/shop/packs': () => [200, { karat: player.karat, freePacks: player.free_packs, contrabandOpen: !process.env.CB_CLOSED, packs: [...new Set(cards.filter(c => c.clan).map(c => c.clan))]
        .map(id => ({ id, name: id, cost: 200, cards: 3, odds: { 3: 1, 4: 0.504, 5: 0.134 } })).concat(extraClans().map(c => ({ id: c.id, name: c.name, cost: 200, cards: 3 }))) }],
    'GET /api/shop/starters': () => [200, { cost: { karat: 800, contraband: 400 }, starters: pickableClans().map(c => ({ id: c.id, name: c.name, leader: starterRecipe(c.id).leader, blurb: clanBlurb(c.id) })) }],
    'POST /api/shop/starter': (b) => {
        const field = b.currency === 'contraband' ? 'contraband' : 'karat', cost = field === 'karat' ? 800 : 400;
        if (player[field] < cost) return [402, { error: 'Not enough.' }];
        player[field] -= cost;
        return [200, { deckName: (pickableClans().find(c => c.id === b.clan)?.name ?? b.clan) + ' Starter 2', newKarat: player.karat, newContraband: player.contraband }];
    },
    'POST /api/shop/open': (b) => {
        const cost = b.currency === 'contraband' ? 100 : b.currency === 'free' ? 1 : 200;
        const field = b.currency === 'contraband' ? 'contraband' : b.currency === 'free' ? 'free_packs' : 'karat';
        if (player[field] < cost) return [400, { error: `Not enough .` }];
        player[field] -= cost;
        // The pack's clan only, like the real one; the first pack has an Epic (the screen tour shows its reveal)
        const pool = cards.filter(c => c.card_type !== 'leader' && (!b.packType || c.clan === b.packType));
        const pick = (list) => list[Math.floor(Math.random() * list.length)];
        const got = [pick(pool.filter(c => c.rarity <= 2)), pick(pool.filter(c => c.rarity === 3)),
            (packsOpened === 0 && pool.find(c => c.art_url === process.env.MOCK_PACK_CARD)) || pick(pool.filter(c => c.rarity >= (packsOpened === 0 ? 4 : 1)))].map((c, i) => c || pool[i]);
        packsOpened += 1;
        const fresh = got.map(c => !collected.has(c.id));
        got.forEach(c => { inventory.set(c.id, (inventory.get(c.id) || 0) + 1); collected.add(c.id); });
        quests.daily[3].progress = 1;
        firstDone('first_pack');
        const clanCards = cards.filter(c => c.clan === got[0].clan);
        return [200, { cardsReceived: got.map((c, i) => ({ ...c, cardId: c.art_url, cardType: c.card_type, clanTag: c.clan_tag,
                isNew: fresh[i], owned: fresh[i] ? 1 : inventory.get(c.id) })),
            collection: { owned: clanCards.filter(c => collected.has(c.id)).length, total: clanCards.length },
            newKarat: player.karat, newContraband: player.contraband, freePacks: player.free_packs }];
    },
    'POST /api/shop/contraband/purchase': (b) => {
        if (process.env.CB_CLOSED) return [403, { error: 'Contraband goes on sale when the game is released.', code: 'sales_closed' }];
        const amounts = { cb_500: 500, cb_1200: 1200, cb_2500: 2500, cb_7000: 7000, cb_15000: 15000 };
        if (!amounts[b.bundleId]) return [400, { error: 'Invalid bundle.' }];
        player.contraband += amounts[b.bundleId];
        return [200, { success: true, contrabandGranted: amounts[b.bundleId], newContraband: player.contraband }];
    },
    'GET /api/quests': () => [200, { ...quests, first: firstSteps.every(s => s.claimed) ? [] : firstSteps }],
    'POST /api/onboarding/tutorial': () => { firstDone('first_tutorial'); const [code, r] = firstClaim('first_tutorial'); return [200, code === 200 ? r : { error: r.error }]; },
    'POST /api/quests/claim/:id': (_b, id) => {
        if (id.startsWith('first_')) return firstClaim(id);
        const q = [...quests.daily, ...quests.main].find(x => x.id === id);
        if (!q || q.claimed || q.progress < q.target) return [400, { error: 'Quest not complete.' }];
        q.claimed = true;
        player.karat += q.rewardKarat || 0;
        player.contraband += q.rewardContraband || 0;
        return [200, { success: true, karat: player.karat, contraband: player.contraband }];
    },
    // The auction house (backend/economy/auction.js shapes): something to look at, and bids that count here only
    'GET /api/auction': () => [200, auctionInfo()],
    'GET /api/auction/browse': (b, q) => [200, { auctions: lots.filter(l => !l.mine && (!q?.get?.('covers') || l.cover || l.anim))
        .sort((a, b) => ((player.wanted || []).includes(b.card) ? 1 : 0) - ((player.wanted || []).includes(a.card) ? 1 : 0)) }],
    'GET /api/auction/mine': () => [200, { selling: lots.filter(l => l.mine), bidding: lots.filter(l => l.leading) }],
    'GET /api/mail': () => [200, { messages: mail, unread: mail.filter(m => !m.read_at).length }],
    'POST /api/mail/read-all': () => { mail.forEach(m => m.read_at ??= new Date().toISOString()); return [200, { success: true }]; },
    'POST /api/mail/:id/read': (_b, id) => { const m = mail.find(x => x.id === id); if (m) m.read_at ??= new Date().toISOString(); return [200, { success: true }]; },
    'DELETE /api/mail/:id': (_b, id) => { const i = mail.findIndex(x => x.id === id); if (i >= 0) mail.splice(i, 1); return [200, { success: true }]; },
    // Every other account that has logged in is a friend too, so challenges can be tested
    'GET /api/social/friends': () => [200, [
        ...[...players.values()].filter(p => p.id !== player.id).map(p => ({
            friendship_id: `f-${p.id}`, status: 'accepted', friend_id: p.id, friend_username: p.username,
            friend_avatar: p.avatar_url, is_online: online.has(p.id), level: p.level,
            in_match: online.has(p.id) && service.isInMatch(p.id), incoming: false,
        })),
        ...friends,
    ]],
    'POST /api/social/friends/request': (b) => b.targetUsername === 'nobody' ? [404, { error: 'Player not found.' }] : [200, { success: true }],
    'PATCH /api/social/friends/:id/accept': (_b, id) => { const f = friends.find(x => x.friendship_id === id); if (f) f.status = 'accepted'; return [200, { success: true }]; },
    // Messages AlleyCat sent while the player was away (the chat tab's count and its pop-up)
    'GET /api/social/unread': () => [200, process.env.MOCK_QUIET ? [] : [{ friend_id: friends[0].friend_id, username: 'AlleyCat', avatar_url: 'level:5', count: 2, last: 'GG! Rematch tonight?' }]],
    'GET /api/social/messages/:id': (_b, id) => [200, [
        { sender_id: id, body: 'You up for a brawl later?' }, { sender_id: player.id, body: 'Always. Bring your best deck.' }]],
    'GET /api/onboarding/clans': () => [200, [...pickableClans().map(c => ({ ...c, leader: starterRecipe(c.id).leader, blurb: clanBlurb(c.id) })), ...extraClans()]],
    'POST /api/onboarding/start-clan': (b) => { player.chosen_clan = b.clan; return [200, { success: true, clan: b.clan }]; },
    'POST /api/match/start': () => { const id = randomUUID(); matches.set(id, Date.now()); return [200, { matchId: id }]; },
    'POST /api/match/complete': (b) => {
        if (!matches.has(b.matchId)) return [404, { error: 'Match not found.' }];
        matches.delete(b.matchId);
        const win = b.result === 'win';
        const xp = win ? 60 : 25;
        player.xp += xp; player.karat += win ? 40 : 10; player[win ? 'wins' : 'losses']++;
        return [200, { ok: true, rewards: { outcome: b.result, karatEarned: win ? 40 : 10, xpEarned: xp, firstWinBonus: win,
            newKarat: player.karat, newXp: player.xp, newLevel: player.level, leveledUp: false,
            newRank: player.rank, rankChanged: false, rankPointDelta: win ? 15 : -5 } }];
    },
};

function route(method, path) {
    for (const [key, fn] of Object.entries(routes)) {
        const [m, pattern] = key.split(' ');
        if (m !== method) continue;
        const re = new RegExp('^' + pattern.replace(/:id/g, '([^/]+)') + '$');
        const hit = re.exec(path);
        if (hit) return (body) => fn(body, ...hit.slice(1));
    }
    return null;
}

let contentApp = null;   // the real backend/routes/content.js (card data and art downloads)
const server = http.createServer((req, res) => {
    if (down) return res.writeHead(503).end();
    if (req.url.startsWith('/mock/restart')) {   // (as an update restarts the real one: tests/online_bot.gd --restart)
        restart(new URL(req.url, 'http://x').searchParams.get('spoil') === '1');
        return res.writeHead(200, { 'Content-Type': 'application/json' }).end('{}');
    }
    if (req.url.startsWith('/api/content/')) {
        if (!contentApp) {
            contentApp = require('../../backend/node_modules/express')();
            contentApp.use('/api/content', require('../../backend/routes/content.js'));
        }
        console.log(req.method, req.url.split('?')[0]);
        return contentApp(req, res);
    }
    let raw = '';
    req.on('data', d => raw += d);
    req.on('end', async () => {
        const path = req.url.split('?')[0];
        const handler = route(req.method, path);
        let body = {};
        try { body = raw ? JSON.parse(raw) : {}; } catch { /* ignore */ }
        const me = players.get(String(req.headers.authorization || '').replace(/^Bearer /, ''));
        if (me) player = me;
        const authed = path.startsWith('/api/auth') || path === '/api/steam/login' || path === '/api/steam/status' || path === '/health' || !!me;
        const broken = process.env.MOCK_BROKEN && !/^\/(api\/(auth|steam|profile\/me$)|health|mock)/.test(path);   // (everything but signing in fails: screens_tour.gd --broken)
        const [code, data] = broken ? [500, { error: 'Something went wrong on the server.' }] : !handler ? [404, { error: 'Not found.' }] : !authed ? [401, { error: 'Your login has run out. Log in again.', code: 'signed_out' }] : await handler(body, new URL(req.url, 'http://x').searchParams);
        res.writeHead(code, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify(data));
        console.log(req.method, path, code);
    });
});

// ── Realtime: the real online-match service, with in-memory data instead of Postgres ──
const require = createRequire(import.meta.url);
const { Server } = require('../../backend/node_modules/socket.io');
const { createOnlineService } = require('../../backend/socket/onlineMatch.js');
const { createFfaService } = require('../../backend/socket/ffaMatch.js');
const { createCoopService } = require('../../backend/socket/coopMatch.js');
const { nextForm } = await import('../../shared/duel/DuelState.js');

let down = false;   // (between stopping and starting again)
const io = new Server(server, { cors: { origin: '*' }, allowRequest: (_req, cb) => cb(null, !down) });
const online = new Set();   // player ids with a socket
io.use((socket, next) => {
    const p = players.get(socket.handshake.auth?.token);
    if (!p) return next(new Error('Invalid or expired token.'));
    socket.playerData = { playerId: p.id, username: p.username };
    next();
});

const spec = (c) => ({ id: c.art_url, name: c.name, authority: c.authority, attack: c.attack ?? 0, defense: c.defense ?? 0, rarity: c.rarity });
const GHOSTS = [{ name: 'Brickhouse', level: 14, avatar: 'level:10', title: 'Turf Brawler', border: 'enforcer', mastery: 6, won: 12, lost: 8 },
    { name: 'NeonSaint', level: 9, avatar: 'level:15', title: 'Corner Hustler', border: null, mastery: 3, won: 4, lost: 5 },
    { name: 'TheQuietOne', level: 22, avatar: 'level:20', title: 'Alley Legend', border: 'kingpin', mastery: 9, won: 0, lost: 0 }];
const { cpuSetup: ghostSetup } = await import('../../shared/duel/DuelAI.js');
let ffa = null;   // the free-for-all lobby and matches (backend/socket/ffaMatch.js)
// Story Mode (backend/economy/story.js), with progress in memory. STORY_CLEARED=<clan>:<missions won, in order, by a dash>,... starts
// some of it played (pirates:1-6-7)
const STORY = await import('../../shared/story.js');
const { prizeCardIds } = await import('../../shared/turf.js');
for (const c of cards) if (c.card_type === 'leader' && prizeCardIds().has(c.art_url)) inventory.delete(c.id);   // (the leaders only an ending wins: not won yet)
const storyOf = Object.fromEntries(STORY.CAMPAIGNS.map(c => [c.clan, { cleared: new Set(), seen: new Set(), run: { path: [], next: null, ending: null, runs: 0 } }]));
for (const x of (process.env.STORY_CLEARED || '').split(',').filter(Boolean)) {
    const [clan, way] = x.split(':');
    for (const n of way.split('-').map(Number)) { storyOf[clan].cleared.add(n); storyOf[clan].run.path = STORY.wayTo(clan, n, storyOf[clan].run.path, storyOf[clan].cleared); }
}
const storyPercent = (clan) => STORY.percent(clan, storyOf[clan].cleared, storyOf[clan].seen);
const storyStatus = () => ({ waiting: {}, percent: Math.floor(STORY.CAMPAIGNS.reduce((s, c) => s + storyPercent(c.clan), 0) / STORY.CAMPAIGNS.length),
    campaigns: STORY.CAMPAIGNS.map(c => { const me = storyOf[c.clan]; return { clan: c.clan, night: c.night, percent: storyPercent(c.clan), run: me.run, prize: STORY.storyPrize(c.clan),
        finished: [...me.cleared].some(n => STORY.isLast(c.clan, n)), endings: Object.entries(c.endings).map(([id, title]) => ({ id, title, seen: me.seen.has(id), leader: STORY.storyLeader(c.clan, id) })),
        chapters: c.chapters.map((ch, i) => {
            const f = (mode) => { const { lv } = STORY.chapterFight(c.clan, i + 1, mode); return { morale: lv.morale, authority: lv.authority || 0, draw: lv.draw || 0, ai: lv.ai }; };
            const done = me.cleared.has(i + 1);
            return { chapter: i + 1, step: ch.step, from: ch.from, unlocked: STORY.isOpen(c.clan, i + 1, me.cleared), clears: done ? 1 : 0, attempts: done ? 2 : 0,
                reward: { ...STORY.STORY.rewards[ch.step - 1], ...(STORY.isLast(c.clan, i + 1) ? STORY.STORY.finish : {}) }, solo: f('solo'), coop: f('coop') };
        }) }; }) });
const storyChoice = ({ clan, chapter, pick }) => {
    const me = storyOf[clan], can = STORY.choices(clan, chapter), ends = can.ending.includes(pick);
    if (!me?.cleared.has(chapter) || !ends && !can.go.includes(pick)) return [400, { error: "That isn't one of the choices." }];
    me.run = { ...me.run, path: STORY.wayTo(clan, chapter, me.run.path, me.cleared), next: ends ? null : pick, ending: ends ? pick : null };
    const fresh = ends && !me.seen.has(pick);
    if (ends) me.seen.add(pick);
    const leader = fresh ? STORY.storyLeader(clan, pick) : null;   // (an ending's leader, the first time it's seen)
    const won = leader && cards.find(x => x.art_url === leader);
    if (won) { inventory.set(won.id, (inventory.get(won.id) || 0) + 1); freshCards.add(leader); console.log(`STORY LEADER ${won.name}`); }
    console.log(`STORY CHOICE ${clan} ${chapter} -> ${pick} (${storyPercent(clan)}%)`);
    return [200, { run: me.run, percent: storyPercent(clan), full: false, seen: ends, leader, achievements: [] }];
};
const storyDeps = {
    storyEntry: async (id, clan, n, guest) => (STORY.isOpen(clan, n, storyOf[clan]?.cleared) || guest ? { open: true } : { error: "That mission isn't open yet." }),
    async resolveStory({ playerId, clan, chapter, won }) {
        const p = byPlayerId(playerId), me = storyOf[clan], last = STORY.isLast(clan, chapter), first = won && !me.cleared.has(chapter);
        if (won) {
            me.run = { path: STORY.wayTo(clan, chapter, me.run.path, me.cleared), next: null, ending: null, runs: me.run.runs + (chapter === 1 ? 1 : 0) };
            me.cleared.add(chapter);
        }
        const pay = first ? { ...STORY.STORY.rewards[STORY.stepOf(clan, chapter) - 1], ...(last ? STORY.STORY.finish : {}) } : { karat: won ? 50 : 10, xp: won ? 100 : 20 };
        p.xp += pay.xp; p.karat += pay.karat;
        console.log(`STORY OVER ${p.username} ${clan} ${chapter} ${won ? 'won' : 'lost'}${first ? ' (first clear)' : ''}`);
        return { outcome: won ? 'win' : 'loss', won, story: clan, chapter, first, finished: first && last, percent: storyPercent(clan), prize: first && last ? STORY.storyPrize(clan) : null, karatEarned: pay.karat, xpEarned: pay.xp,
            packs: pay.packs || 0, newKarat: p.karat, newXp: p.xp, newLevel: p.level, leveledUp: false, packsEarned: 0, avatarsUnlocked: [] };
    },
};
let coop = null;  // Turf Defense (backend/socket/coopMatch.js)
const serviceDeps = {
    ...storyDeps,
    districtGang: (id) => require("../../backend/economy/territory.js").gangOf(id),   // (turf map fights: the gang running the district)
    isBusyElsewhere: (id) => !!ffa?.isBusy(id),
    onAction(match, seat, action, ok) {
        const st = match.state;
        console.log(`ACT t${st.turn} ${seat} ${JSON.stringify(action)} ${ok ? 'ok' : 'REFUSED'} morale ${st.sides.player.morale}/${st.sides.opponent.morale}`);
    },
    ghostSecs: Number(process.env.GHOST_SECS || 12),   // (ghosts: three made-up players', with the CPU's own decks)
    ghosts: async () => GHOSTS.map((g, i) => ({ id: 'ghost-' + i, wins: g.won, losses: g.lost })),
    masteryLevel: async (id) => GHOSTS[String(id).split('-')[1]]?.mastery ?? 3,
    recordGhost: async (id, outcome) => console.log('GHOST', id, outcome),
    async loadSetup(id) {
        if (String(id).startsWith('ghost-')) { const c = pickableClans().map(c => c.id); return ghostSetup(c[(Number(id.slice(6)) * 2 + 1) % c.length]); }
        const d = decks.find(x => x.is_active) || decks[0];
        const deck = [];
        for (const [cid, copies] of d.cards) for (let i = 0; i < copies; i++) deck.push(spec(byId.get(cid)));
        if (deck.length !== 40) return { error: 'You need a complete 40-card deck to play online.' };
        const hideout = [];
        const seen = new Set();
        for (const [cid] of d.cards) {
            let next = nextForm(byId.get(cid).art_url);
            while (next && !seen.has(next)) {
                seen.add(next);
                const owned = cards.find(c => c.art_url === next);
                if (owned) for (let i = 0; i < 3; i++) hideout.push(spec(owned));
                next = nextForm(next);
            }
        }
        return { deck, hideout, leader: d.leader_card_id ? byId.get(d.leader_card_id).art_url : '' };
    },
    async loadProfile(playerId) {
        if (String(playerId).startsWith('ghost-')) { const g = GHOSTS[playerId.slice(6)]; return { username: g.name, level: g.level, avatar_url: g.avatar, title: g.title, border_tier: g.border, rank: 'enforcer', showcase: [] }; }
        const p = byPlayerId(playerId);
        return { username: p.username, level: p.level, avatar_url: p.avatar_url, title: p.title, card_back: p.card_back };
    },
    async resolveMatch({ winnerId, p1Id, p2Id }) {
        const out = {};
        for (const id of [p1Id, p2Id]) {
            const p = byPlayerId(id);
            const win = id === winnerId;
            p.xp += win ? 100 : 20; p.karat += win ? 50 : 10; p[win ? 'wins' : 'losses']++;
            out[id] = { outcome: win ? 'win' : 'loss', karatEarned: win ? 50 : 10, xpEarned: win ? 100 : 20,
                firstWinBonus: false, newKarat: p.karat, newXp: p.xp, newLevel: p.level, leveledUp: false,
                newRank: p.rank, rankChanged: false, rankPointDelta: 0 };
        }
        console.log('MATCH OVER winner', byPlayerId(winnerId)?.username ?? 'none');
        return out;
    },
    async settleHype(playerId, t, { pays, cpu }) {   // (the crowd: backend/economy/hype.js, with no database)
        const r = require('../../backend/economy/hype.js').result(t, !pays ? 0 : cpu ? require('../../backend/economy/postMatch.js').cpuShare(cpu) : 1);
        if (r) byPlayerId(playerId).karat += r.karat;
        console.log('CROWD', byPlayerId(playerId)?.username, JSON.stringify(r));
        return r;
    },
    async veteranTiers(playerId, ids) {
        return Object.fromEntries(ids.map((id, i) => [id, [3, 2, 1][i % 3]]));
    },
    recordMatch: process.env.MOCK_RECORD ? async () => [] : undefined,   // (MOCK_RECORD=1: what follows a match is recorded, veterans too)
    covers: async (playerId, ids) => Object.fromEntries(coverBox(byPlayerId(playerId)).owned.filter(o => o.worn && ids.includes(o.card)).map(o => [o.card, o.style])),
    animatedCards: async (playerId, ids) => (process.env.MOCK_ANIMATED ? ids : []),   // (MOCK_ANIMATED=1: every card in a match moves)
    async veteranKos(playerId, ids) {
        return Object.fromEntries(ids.map((id, i) => [id, [118, 41, 9][i % 3]]));
    },
    async recordVeterans(playerId, ids, won, t) {
        console.log('VETERAN KOS', byPlayerId(playerId)?.username, JSON.stringify(Object.fromEntries(Object.entries(t?.cards || {}).filter(([, c]) => c.kos).map(([id, c]) => [id, c.kos]))));
        return won && ids[0] ? [{ id: ids[0], tier: 2, name: 'Battle-Scarred' }] : [];
    },
    async recordInfluence({ district, clan, outcome }) {
        const a = ARENA_LIST.find(x => x.id === district);
        return a && clan ? { district, name: a.name, clan, points: outcome === 'win' ? 2 : 1 } : null;
    },
    async resolveCpuMatch({ playerId, outcome, ranked }) {
        const p = byPlayerId(playerId);
        const win = outcome === 'win';
        p.xp += win ? 100 : 20; p.karat += win ? 50 : 10; p[win ? 'wins' : 'losses']++;
        if (win) firstDone('first_match');
        console.log(`CPU MATCH OVER ${p.username} ${outcome}${ranked ? ' (ranked)' : ''}`);
        return { outcome, karatEarned: win ? 50 : 10, xpEarned: win ? 100 : 20, firstWinBonus: false,
            newKarat: p.karat, newXp: p.xp, newLevel: p.level, leveledUp: false, newRank: p.rank,
            rankChanged: false, rankPointDelta: ranked ? (win ? 25 : -10) : 0 };
    },
};
// An attack in the crew battle, with the server's own stars
const { starsOf } = require('../../backend/economy/crewBattles.js');
Object.assign(serviceDeps, {
    async beginRaid(_id, target) {
        const foe = crewBattle().battle?.them.members.find(m => m.id === target);
        if (!foe) throw Object.assign(new Error("They're not in that crew any more. Pick another rival."), { status: 400 });
        const { name, tag, color, shape } = crewBattle().battle.them;
        return { id: 'raid-1', owner: null, clan: foe.clan, name: foe.username, avatar: foe.avatar, level: foe.level, crew: { name, tag, color, shape } };
    },
    undoRaid: async () => console.log('RAID UNDONE'),
    async finishRaid(_id, { outcome, morale }) {
        const stars = starsOf(outcome, morale), b = crewBattle().battle;
        battleStars.us += stars;
        console.log(`RAID OVER ${outcome} morale ${morale} stars ${stars}`);
        return { kind: 'raid', stars, target: 'Vex', us: battleSide(b.us, battleStars.us), them: battleSide(b.them, battleStars.them), left: 0 };
    },
});
let service = createOnlineService(io, serviceDeps);
const ffaDeps = {
    loadSetup: serviceDeps.loadSetup,
    loadProfile: serviceDeps.loadProfile,
    isBusyElsewhere: (id) => service.isBusyHere(id),
    leaveOtherQueue: (id) => service.leaveQueue(id),
    lobbySecs: Number(process.env.FFA_LOBBY_SECS || 20),
    turnSecs: Number(process.env.FFA_TURN_SECS || 90),   // (short: the server plays for an idle player)
    awaySecs: Number(process.env.FFA_AWAY_SECS || 15),   // (then after 8 moves played for them, they're out)
    arena: process.env.FFA_ARENA || undefined,
    fillTo: process.env.FFA_FILL ? Number(process.env.FFA_FILL) : undefined,   // (3: a table of 3; default 4)
    async resolveFfa({ playerId, place }) {
        const p = byPlayerId(playerId);
        const win = place === 1;
        const xp = win ? 100 : place === 2 ? 60 : 20, karat = win ? 50 : place === 2 ? 30 : 10;
        p.xp += xp; p.karat += karat; p[win ? 'wins' : 'losses']++;
        console.log(`FFA OVER ${p.username} place ${place}`);
        return { outcome: win ? 'win' : 'loss', place, karatEarned: karat, xpEarned: xp, firstWinBonus: false,
            newKarat: p.karat, newXp: p.xp, newLevel: p.level, leveledUp: false, newRank: p.rank, rankChanged: false, rankPointDelta: 0 };
    },
};
ffa = createFfaService(io, ffaDeps);
// Turf Defense: the real quick match and matches (backend/socket/coopMatch.js); rewards in memory.
// TURF_CLEARED=1: every level starts open (to look at Hard and Nightmare)
const coopDeps = {
    ...storyDeps,
    loadSetup: serviceDeps.loadSetup,
    loadProfile: serviceDeps.loadProfile,
    loadClears: async (id) => turfClears.get(id) || {},
    isBusyElsewhere: (id) => service.isBusyHere(id) || ffa.isBusy(id),
    leaveOtherQueue: (id) => service.leaveQueue(id),
    turnSecs: Number(process.env.FFA_TURN_SECS || 90),
    async resolveTurf({ playerId, bossId, level, won, turns }) {
        const p = byPlayerId(playerId);
        const boss = TURF.findBoss(bossId), lv = TURF.bossLevel(boss, level);
        const mine = turfClears.get(playerId) || {};
        turfClears.set(playerId, mine);
        const row = (mine[bossId] = mine[bossId] || {})[level] = mine[bossId]?.[level] || { clears: 0, attempts: 0, best_turns: null };
        const first = won && row.clears === 0;
        row.attempts += 1;
        if (won) { row.clears += 1; row.best_turns = Math.min(row.best_turns ?? turns, turns); }
        const pay = won ? (first ? lv.first_clear : lv.clear) : TURF.BOSS_DATA.loss;
        p.xp += pay.xp || 0; p.karat += pay.karat || 0;
        console.log(`TURF OVER ${p.username} ${bossId} ${level} ${won ? 'won' : 'lost'}${first ? ' (first clear)' : ''}`);
        return { outcome: won ? 'win' : 'loss', won, first, bossId, level, karatEarned: pay.karat || 0, xpEarned: pay.xp || 0, packs: pay.packs || 0,
            prize: first && level === 1 ? boss.prize : null, newKarat: p.karat, newXp: p.xp, newLevel: p.level, leveledUp: false,
            packsEarned: 0, avatarsUnlocked: [], unlockedNext: first && !!TURF.bossLevel(boss, level + 1) };
    },
};
coop = createCoopService(io, coopDeps);

/** The server restarted for an update, the real way (backend/socket/keep.js): the matches written down, everyone's connection gone, and
 *  a few seconds later all of it back. spoil: as if the update had changed something in them, so they can't go on. */
async function restart(spoil) {
    const keep = require('../../backend/socket/keep.js');
    let rows = [];
    const pool = { query: async (sql, p) => {
        if (/^INSERT/.test(sql)) return rows.push({ kind: p[1], data: JSON.parse(p[2]), saved_at: new Date() });
        const out = rows;
        rows = [];
        return { rows: out };
    } };
    io.emit('server:restart', {});
    console.log(`RESTART: ${await keep.save(pool, { online: service, ffa, coop })} kept`);
    if (spoil) for (const r of rows) r.data.record.actions.pop();
    await new Promise(done => setTimeout(done, 200));
    down = true;
    for (const s of [...io.sockets.sockets.values()]) s.conn.close();
    await new Promise(done => setTimeout(done, 2500));
    service = createOnlineService(io, serviceDeps);
    ffa = createFfaService(io, ffaDeps);
    coop = createCoopService(io, coopDeps);
    const { back, lost } = await keep.restore(pool, { online: service, ffa, coop });
    down = false;
    console.log(`RESTART: ${back} back, ${lost} called off`);
}

io.on('connection', (socket) => {
    const { playerId, username } = socket.playerData;
    online.add(playerId);
    console.log('socket connected', username);
    socket.onAny((name, data) => /:resync$/.test(name) && console.log(name.toUpperCase(), username, data?.matchId || '(any)'));
    service.register(socket, socket.playerData);
    ffa.register(socket, socket.playerData);
    coop.register(socket, socket.playerData);
    if (process.env.TURF_CLEARED && !turfClears.has(playerId)) {
        turfClears.set(playerId, Object.fromEntries(TURF.BOSSES.map(b => [b.id, { 1: { clears: 1, attempts: 2, best_turns: 21 }, 2: { clears: 1, attempts: 3, best_turns: 26 } }])));
    }
    socket.on('chat:message', ({ toPlayerId, body } = {}) => {
        for (const s of io.sockets.sockets.values()) {
            if (s.playerData.playerId === toPlayerId) s.emit('chat:message', { fromPlayerId: playerId, fromUsername: username, body });
        }
    });
    socket.on('disconnect', () => {
        if (![...io.sockets.sockets.values()].some(s => s.playerData.playerId === playerId)) online.delete(playerId);
    });
});

server.listen(port, () => console.log(`Mock server on http://127.0.0.1:${port}`));
