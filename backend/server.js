'use strict';

/**
 * TURF WAR TACTICS — Main Server
 * Express + Socket.io on a single Node.js process.
 * Designed to run directly on the Linux server.
 *
 * Start: node server.js
 * Prod:  pm2 start server.js --name turf-war
 */

require('dotenv').config({ path: require('path').join(__dirname, '.env') });

// Refuse to boot without a real signing secret — a guessable fallback would let
// anyone forge a login token for any account.
if (!process.env.JWT_SECRET || process.env.JWT_SECRET === 'change_me_in_production') {
    console.error('[Server] JWT_SECRET is missing or still the placeholder — set it in backend/.env');
    process.exit(1);
}

const express      = require('express');
const http         = require('http');
const { Server }   = require('socket.io');
const cors         = require('cors');
const { allowedOrigins, originAllowed, refuseOtherSites } = require('./utils/origins');

const { pool }                  = require('./db/pool');
const { createOnlineService, loadSetupFromDb, loadProfileFromDb, replaySteps } = require('./socket/onlineMatch');
const { resolveMatch, resolveCpuMatch, cpuShare, resolveFfaMatch } = require('./economy/postMatch');
const { createFfaService } = require('./socket/ffaMatch');
const { createCoopService } = require('./socket/coopMatch');
const turf = require('./economy/turf');
const { incrementDailyQuest, recordDailyWin } = require('./routes/quests');
const achievements = require('./economy/achievements');
const veterans = require('./economy/veterans');
const territory = require('./economy/territory');
const ghosts = require('./economy/ghosts');
const deckRecords = require('./economy/deckRecords');
const { migrateWhenUp } = require('./db/migrate');
const sessions = require('./utils/sessions');
const keep = require('./socket/keep');   // (matches through a restart)

// ── REST routes ───────────────────────────────────────────────────────────────
const authRoutes    = require('./routes/auth');
const shopRoutes    = require('./routes/shop');
const profileRoutes = require('./routes/profile');
const deckRoutes    = require('./routes/deck');
const socialRoutes  = require('./routes/social');
const matchRoutes   = require('./routes/match');
const contentRoutes = require('./routes/content');
const { router: downloadRoutes } = require('./routes/download');
const site = require('./routes/site');
const telemetryRoutes = require('./routes/telemetry');
const { saveReplay, createReplayRoutes } = require('./routes/replays');
const { router: questRoutes } = require('./routes/quests');
const onboardingRoutes = require('./routes/onboarding');
const { router: mailRoutes } = require('./routes/mail');
const craftRoutes = require('./routes/craft');
const achievementRoutes = require('./routes/achievements');
const dailyRoutes = require('./routes/daily');

// ── App setup ─────────────────────────────────────────────────────────────────
// Only the game (no Origin header) and the server's own pages may call in (utils/origins.js)
const ORIGINS = allowedOrigins();
const app    = express();
const server = http.createServer(app);
const io     = new Server(server, {
    cors: { origin: (origin, cb) => cb(null, originAllowed(origin, ORIGINS)), methods: ['GET', 'POST'] },
    allowRequest: (req, cb) => cb(null, originAllowed(req.headers.origin, ORIGINS)),   // (websockets skip CORS: checked here)
    pingTimeout:  60_000,
    pingInterval: 25_000,
});

const PORT = process.env.PORT || 3000;

// ── Middleware ────────────────────────────────────────────────────────────────
app.use(refuseOtherSites(ORIGINS));
app.use(cors({ origin: (origin, cb) => cb(null, originAllowed(origin, ORIGINS)) }));
app.use(express.json());
app.use(require('./utils/squeeze').squeeze);   // long JSON answers gzipped

// ── REST API routes ───────────────────────────────────────────────────────────
app.use('/api/auth',    authRoutes);
app.use('/api/shop',    shopRoutes);
app.use('/api/profile', profileRoutes);
app.use('/api/deck',    deckRoutes);
app.use('/api/social',  socialRoutes);
app.use('/api/match',   matchRoutes);
app.use('/api/content', contentRoutes);   // card data and art for the desktop client
app.use('/download',    downloadRoutes);  // Windows builds (downloads/ folder on the server)
app.use('/api/telemetry', telemetryRoutes); // error reports from the game
app.use('/api/replays', createReplayRoutes(replaySteps));
app.use('/api/quests',  questRoutes);
app.use('/api/onboarding', onboardingRoutes);
app.use('/api/daily', dailyRoutes);   // the daily reward
app.use('/api/puzzle', require('./routes/puzzle'));   // the Daily Puzzle (economy/puzzle.js)
app.use('/api/mail',    mailRoutes);
app.use('/api/craft',   craftRoutes);
app.use('/api/achievements', achievementRoutes);
app.use('/api/challenge', require('./routes/challenge'));   // this week's challenge (economy/challenge.js)
app.use('/api/account', require('./routes/account'));   // account deletion
app.use('/api/story', require('./routes/story'));   // Story Mode chapters and progress (economy/story.js)
app.use('/api/turf', require('./routes/turf'));   // Turf Defense bosses and progress (economy/turf.js)
app.use('/api/steam', require('./routes/steam'));   // Steam sign-in, linking and purchases (utils/steam.js)
app.use('/api/crews',     require('./routes/crews'));       // crews (economy/crews.js)
app.use('/api/territory', require('./routes/territory'));   // the turf map (economy/territory.js)
app.use('/api/veterans', require('./routes/veterans'));   // veteran cards (economy/veterans.js)
app.use('/api/auction', require('./routes/auction'));   // the auction house (economy/auction.js)
app.use('/api/events', require('./routes/events'));   // what's on: winter, Halloween, the season's track (economy/events.js)
app.use('/api/seasons', require('./routes/seasons'));   // ranked seasons and their rewards (economy/seasons.js)
app.use('/api/push', require('./routes/push'));   // phone notifications (utils/push.js)
app.use('/api/news', require('./routes/news').api);   // news emails on or off (utils/news.js)
app.use('/api/contracts', require('./routes/contracts'));   // contracts in the shop (economy/contracts.js)
app.use('/api/variants', require('./routes/variants'));   // variant covers: a card's picture printed another way (economy/variants.js)
app.use('/api/animated', require('./routes/animated'));   // animated cards: crafted for Dust, bought for Contraband (economy/animated.js)
app.use('/news', require('./routes/news').pages);   // a news email's unsubscribe link
app.use('/', require('./routes/legal'));   // /privacy, /terms, /delete-account
app.use('/', site.router);   // the website: /, /clans, /cards, /how-to-play, /news (site/pages.js)

app.get('/health', (_req, res) => res.json({ status: 'ok', uptime: process.uptime() }));
app.use(site.notFound);   // (a browser on a page that isn't there gets the website's "Dead end" page)

// ── Socket.io JWT Middleware ──────────────────────────────────────────────────
io.use((socket, next) => {
    const token = socket.handshake.auth?.token;
    if (!token) return next(new Error('Authentication token required.'));

    try {
        const decoded = sessions.check(token);
        socket.playerData = {
            playerId:  decoded.sub,
            username:  decoded.username,
            avatarUrl: decoded.avatarUrl || null,
            deckId:    decoded.deckId    || null,
        };
        next();
    } catch {
        next(new Error('Invalid or expired token.'));
    }
});

// A new password ends the account's other logins (utils/sessions.js): anybody on it now is cut off, and the game asks them to log in
sessions.onEnd((playerId) => {
    for (const s of io.of('/').sockets.values()) if (String(s.playerData?.playerId) === playerId) s.disconnect(true);
});

// ── Online matches (server-authoritative rules, socket/onlineMatch.js) ───────
/** Whether two players are friends (watching a match, inviting to Turf Defense). */
const areFriends = async (a, b) => (await pool.query(
    `SELECT 1 FROM friendships WHERE status = 'accepted'
     AND ((requester_id = $1 AND addressee_id = $2) OR (requester_id = $2 AND addressee_id = $1))`, [a, b])).rowCount > 0;
let ffa = null;    // free-for-all lobbies and matches (below)
let coop = null;   // Turf Defense quick match and matches (below)
const online = createOnlineService(io, {
    isBusyElsewhere: (playerId) => !!ffa?.isBusy(playerId) || !!coop?.isBusy(playerId),
    loadSetup:   (playerId) => loadSetupFromDb(pool, playerId),
    loadProfile: (playerId) => loadProfileFromDb(pool, playerId),
    resolveMatch,
    storyEntry: (playerId, clan, chapter) => require('./economy/story').entry(playerId, clan, chapter),
    resolveStory: (m) => require('./economy/story').resolve(m),
    checkAchievements: achievements.check,
    rivalry: (a, b) => require('./economy/rivalry').record(pool, a, b),
    masteryLevel: (playerId, clan) => require('./economy/mastery').level(playerId, clan),   // (a player's plate: their deck's clan mastery)
    resolveCpuMatch,
    // (cpu: a CPU match's {difficulty, ranked, stars}; pays false: counted for quests and achievements only)
    settleHype: (playerId, t, { pays, cpu }) => require('./economy/hype').settle(playerId, t, !pays ? 0 : cpu ? cpuShare(cpu) : 1),
    veteranTiers: (playerId, ids) => veterans.tiers(playerId, ids),
    animatedCards: (playerId, ids) => require('./economy/animated').owned(playerId, ids),
    covers: (playerId, ids) => require('./economy/variants').worn(playerId, ids),
    veteranXp: (playerId, ids) => veterans.xpByCard(playerId, ids),
    veteranKos: (playerId, ids) => veterans.kosByCard(playerId, ids),
    recordVeterans: veterans.record,
    recordInfluence: territory.record,
    districtGang: territory.gangOf,
    ghosts: ghosts.candidates,   // (nobody in the queue: whose decks could stand in: economy/ghosts.js)
    recordGhost: ghosts.record,
    beginRaid: (playerId, target) => require('./economy/crewBattles').begin(playerId, target),   // (crew battles: an attack, how it went, a rival met online)
    undoRaid: (id) => require('./economy/crewBattles').undo(id),
    finishRaid: (id, how) => require('./economy/crewBattles').finish(id, how),
    crewStreet: (winnerId, loserId) => require('./economy/crewBattles').street(winnerId, loserId),
    incrementDailyQuest,
    recordDailyWin,
    saveReplay,
    recordMatch: achievements.recordMatch,
    masteryProgress: require('./economy/mastery').progress,
    recordDeck: deckRecords.record,
    recordStats: (row) => pool.query(
        'INSERT INTO match_stats (id, mode, version, data) VALUES ($1, $2, $3, $4) ON CONFLICT (id) DO NOTHING',
        [row.id, row.mode, row.version, JSON.stringify(row.data)]),
    claimChallenge: (playerId, week) => require('./economy/challenge').claim(playerId, week),
    areFriends,
    activeContract: (playerId) => require('./economy/contracts').activeFor(playerId),
    completeContract: (playerId, id) => require('./economy/contracts').complete(playerId, id),
    contractMatchPlayed: (playerId, id) => require('./economy/contracts').matchPlayed(playerId, id),
});
app.locals.online = online;   // routes/social.js: which friends are in a match

// ── Free-for-all: 3-4 players, lobby with ready-up (socket/ffaMatch.js) ──────
ffa = createFfaService(io, {
    loadSetup:   (playerId) => loadSetupFromDb(pool, playerId),
    loadProfile: (playerId) => loadProfileFromDb(pool, playerId),
    isBusyElsewhere: (playerId) => online.isBusyHere(playerId) || !!coop?.isBusy(playerId),
    leaveOtherQueue: (playerId) => { online.leaveQueue(playerId); coop?.leaveQueue(playerId); },
    resolveFfa: resolveFfaMatch,
    recordMatch: achievements.recordMatch,
    masteryProgress: require('./economy/mastery').progress,
    recordDeck: deckRecords.record,
    incrementDailyQuest,
    recordDailyWin,
});
// ── Turf Defense: two players against a boss, quick match (socket/coopMatch.js) ──
coop = createCoopService(io, {
    loadSetup:   (playerId) => loadSetupFromDb(pool, playerId),
    loadProfile: (playerId) => loadProfileFromDb(pool, playerId),
    loadClears:  (playerId) => turf.clearsOf(pool, playerId),
    resolveTurf: turf.resolve,
    storyEntry: (playerId, clan, chapter, guest) => require('./economy/story').entry(playerId, clan, chapter, guest),
    resolveStory: (m) => require('./economy/story').resolve(m),
    checkAchievements: achievements.check,
    veteranTiers: (playerId, ids) => veterans.tiers(playerId, ids),
    animatedCards: (playerId, ids) => require('./economy/animated').owned(playerId, ids),
    covers: (playerId, ids) => require('./economy/variants').worn(playerId, ids),
    veteranXp: (playerId, ids) => veterans.xpByCard(playerId, ids),
    veteranKos: (playerId, ids) => veterans.kosByCard(playerId, ids),
    recordVeterans: veterans.record,
    recordInfluence: territory.record,
    isBusyElsewhere: (playerId) => online.isBusyHere(playerId) || ffa.isBusy(playerId),
    leaveOtherQueue: (playerId) => online.leaveQueue(playerId),
    areFriends,
    recordMatch: achievements.recordMatch,
    masteryProgress: require('./economy/mastery').progress,
    recordDeck: deckRecords.record,
    incrementDailyQuest,
});
app.locals.coop = coop;   // routes/turf.js: who's waiting for a partner
achievements.setNotifier(online.notify);   // unlocks outside matches reach the player's game

// ── Socket connections ────────────────────────────────────────────────────────
// When each player last went offline: a reconnect soon after (a network blip, a patch restart)
// doesn't tell their friends they came online again
const wentOffline = new Map();
const QUIET_RECONNECT_MS = 2 * 60 * 1000;

/** A player came online: their online friends' games show a pop-up (net.gd "friend:online"). */
async function announceOnline(playerId) {
    const { rows: [me] } = await pool.query('SELECT username, avatar_url, level FROM players WHERE id = $1', [playerId]);
    if (!me) return;
    const { rows: friends } = await pool.query(
        `SELECT p.socket_id FROM friendships f
         JOIN players p ON p.id = CASE WHEN f.requester_id = $1 THEN f.addressee_id ELSE f.requester_id END
         WHERE f.status = 'accepted' AND (f.requester_id = $1 OR f.addressee_id = $1)
           AND p.is_online AND p.socket_id IS NOT NULL`, [playerId]);
    for (const f of friends) {
        io.to(f.socket_id).emit('friend:online', { playerId, username: me.username, avatar: me.avatar_url, level: me.level });
    }
}

io.on('connection', (socket) => {
    const { playerData } = socket;
    console.log(`[Socket] Connected: ${playerData.username} (${socket.id})`);

    // Mark player online in DB, then tell their friends (unless they were only away a moment)
    const away = Date.now() - (wentOffline.get(playerData.playerId) || 0);
    pool.query(
        'UPDATE players SET is_online = TRUE, socket_id = $1, last_login = NOW() WHERE id = $2',
        [socket.id, playerData.playerId]
    ).then(() => (away > QUIET_RECONNECT_MS ? announceOnline(playerData.playerId) : null))
        .catch(err => console.error('[Socket] Online update failed:', err.message));

    // Matches, the queue and friend challenges (socket/onlineMatch.js); free-for-all (socket/ffaMatch.js)
    online.register(socket, playerData);
    ffa.register(socket, playerData);
    coop.register(socket, playerData);

    // ── Chat ─────────────────────────────────────────────────────────────────
    // Friends only. A friend who isn't online gets it as unread (GET /api/social/unread) next time.
    socket.on('chat:message', async ({ toPlayerId, body } = {}) => {
        if (typeof body !== 'string' || typeof toPlayerId !== 'string') return;
        if (!body.trim() || body.length > 500) return;
        try {
            const { rows: friends } = await pool.query(
                `SELECT 1 FROM friendships WHERE status = 'accepted'
                   AND ((requester_id = $1 AND addressee_id = $2) OR (requester_id = $2 AND addressee_id = $1))`,
                [playerData.playerId, toPlayerId]);
            if (!friends.length) return;
            const { rows } = await pool.query(
                `INSERT INTO messages (sender_id, receiver_id, body) VALUES ($1,$2,$3) RETURNING id, sent_at`,
                [playerData.playerId, toPlayerId, body.trim()]);
            const { rows: targets } = await pool.query('SELECT socket_id FROM players WHERE id = $1', [toPlayerId]);
            const { rows: [me] } = await pool.query('SELECT avatar_url FROM players WHERE id = $1', [playerData.playerId]);
            if (targets[0]?.socket_id) {
                io.to(targets[0].socket_id).emit('chat:message', {
                    messageId:    rows[0].id,
                    fromPlayerId: playerData.playerId,
                    fromUsername: playerData.username,
                    fromAvatar:   me?.avatar_url ?? null,
                    body:         body.trim(),
                    sentAt:       rows[0].sent_at,
                });
            }
        } catch (err) {
            console.error('[Chat] Failed:', err.message);
        }
    });
    // The player has read what a friend sent (their chat with them is open)
    socket.on('chat:read', ({ friendId } = {}) => {
        if (typeof friendId !== 'string') return;
        pool.query('UPDATE messages SET read = TRUE WHERE receiver_id = $1 AND sender_id = $2 AND read = FALSE',
            [playerData.playerId, friendId]).catch(err => console.error('[Chat] Read failed:', err.message));
    });

    // A phone minimizing the game or bringing it back: an invite then also goes to the phone as a
    // notification (utils/push.js; a minimized game is frozen and can't show it)
    socket.on('app:state', ({ background } = {}) => { socket.data.background = background === true; });

    // ── Disconnect ───────────────────────────────────────────────────────────
    socket.on('disconnect', () => {
        console.log(`[Socket] Disconnected: ${playerData.username}`);
        wentOffline.set(playerData.playerId, Date.now());
        pool.query(
            'UPDATE players SET is_online = FALSE, socket_id = NULL WHERE id = $1',
            [playerData.playerId]
        ).catch(err => console.error('[Socket] Offline update failed:', err.message));
    });
});

// ── Start ─────────────────────────────────────────────────────────────────────
// The database gets any new tables and columns first (db/migrate.js). One that isn't up yet (it's restarting too) is waited for; after a
// minute the server starts all the same, for the website, and the tables follow when it is.
const upToDate = migrateWhenUp(pool).catch(err => console.error('[Server] Database migration failed:', err.message));
// Then, before anybody can connect: nobody is online yet, whatever was true as the server stopped, and the matches it was in the
// middle of come back (socket/keep.js)
const ready = upToDate
    .then(() => sessions.load(pool).catch(err => console.error('[Server] Ended logins not read:', err.message)))
    .then(() => pool.query('UPDATE players SET is_online = FALSE, socket_id = NULL WHERE is_online OR socket_id IS NOT NULL'))
    .then(() => keep.restore(pool, { online, ffa, coop }))
    .catch(err => console.error('[Server] Matches from before the restart are lost:', err.message));
Promise.race([ready, new Promise(done => setTimeout(done, 60 * 1000).unref())])
    .then(() => server.listen(PORT, '0.0.0.0', () => {
        console.log(`[Server] AlleyWay Brawlers running on port ${PORT}`);
        // Pre-launch: everyone gets every clan's starter deck (routes/onboarding.js GIVE_ALL_STARTERS)
        // ...and those who have a starter that has changed since get the change (economy/starters.js)
        upToDate.then(() => onboardingRoutes.grantStartersToEveryone()).then(() => require('./economy/starters').refreshEveryone())
            .catch(err => console.error('[Onboarding] starters:', err.message));
        require('./utils/push').start();   // phone notifications: reminders and news (FCM_SERVICE_ACCOUNT)
        require('./utils/news').start();   // news emails: new seasons and cards, to players who asked (utils/news.js)
        // The auction house: finish auctions as their time runs out, the dealers' new lots each day (economy/dealers.js), and
        // forget old ones once a day
        const auction = require('./economy/auction');
        const dealers = require('./economy/dealers');
        const restock = () => dealers.restock().catch(err => console.error('[Auction] dealers:', err.message));
        // Campaigns finished before they had a prize card (economy/story.js)
        upToDate.then(() => require('./economy/story').settlePrizes()).catch(err => console.error('[Story] prizes:', err.message));
        // What was won in a time of the year and never taken, once it's over (economy/events.js)
        const events = require('./economy/events');
        const settleEvents = () => events.settleOver().catch(err => console.error('[Events] settling:', err.message));
        restock();
        upToDate.then(settleEvents);
        setInterval(() => {
            auction.settleDue().catch(err => console.error('[Auction] settle:', err.message));
            restock();
            settleEvents();
        }, 30 * 1000);
        setInterval(() => auction.cleanup().catch(err => console.error('[Auction] cleanup:', err.message)), 24 * 3600 * 1000);
        auction.cleanup().catch(() => {});
        // The website's visit counter: saves its counts every half a minute (site/visits.js)
        site.visits.start();
    }));

// A restart (systemd stops the server first): the matches being played are written down, to go on once it's back (socket/keep.js),
// and so are the visit counts still waiting. The games are told, so they say it's an update and not the player's connection.
process.on('SIGTERM', () => {
    const stop = setTimeout(() => process.exit(0), 8000);
    io.emit('server:restart', {});
    Promise.allSettled([
        keep.save(pool, { online, ffa, coop }).then(n => n && console.log(`[Server] Stopping: ${n} match${n === 1 ? '' : 'es'} kept for after the restart.`))
            .catch(err => console.error('[Server] Could not keep the matches:', err.message)),
        site.visits.flush(),
    ]).finally(() => { clearTimeout(stop); process.exit(0); });
});

module.exports = { app, io };
