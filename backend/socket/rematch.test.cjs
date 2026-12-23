// Run: node backend/socket/rematch.test.cjs
// Rematches after a match against a player (both must ask; a decline or leaving tells the other),
// and the move clock for a player who has stopped playing (shorter clock, then they lose).
const path = require('path');
const { createOnlineService } = require(path.join(__dirname, 'onlineMatch.js'));

function fakeSocket() {
    const handlers = {}, got = [];
    return { handlers, got, connected: true, on: (ev, fn) => { handlers[ev] = fn; },
        emit: (ev, data) => got.push([ev, JSON.parse(JSON.stringify(data))]) };
}
const wait = (ms) => new Promise(r => setTimeout(r, ms));
async function until(fn, ms = 10000) {
    const t = Date.now();
    while (!fn()) { if (Date.now() - t > ms) return false; await wait(20); }
    return true;
}
const last = (s, ev) => [...s.got].reverse().find(([e]) => e === ev)?.[1];
const count = (s, ev) => s.got.filter(([e]) => e === ev).length;

(async () => {
    const { cpuSetup } = await import('file:///' + path.join(__dirname, '../../shared/duel/DuelAI.js').replace(/\\/g, '/'));
    const svc = createOnlineService(null, {
        loadSetup: async () => cpuSetup(),
        loadProfile: async (id) => ({ username: id, level: 1, avatar_url: 'profile_001' }),
        resolveMatch: async () => ({}),
        rivalry: async (x) => require('../economy/rivalry').view({ wins: x === 'alice' ? 1 : 0, losses: x === 'alice' ? 3 : 0, draws: 0, streak: x === 'alice' ? -2 : 0, playedToday: false }),
        turnSecs: 0.3, awaySecs: 0.1,
    });
    let bad = 0;
    const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) bad++; };

    // Challenge → Scissors Paper Rock → match
    async function startPair(x, y, xs, ys) {
        xs.handlers['mp:challenge']({ targetPlayerId: y });
        await ys.handlers['mp:accept']({ fromPlayerId: x });
        await playRps(xs, ys);
    }
    async function playRps(xs, ys) {
        const before = count(xs, 'mp:start');
        await until(() => last(xs, 'mp:rps') && last(ys, 'mp:rps'));
        const id = last(xs, 'mp:rps').rpsId;
        xs.handlers['mp:rps_pick']({ rpsId: id, pick: 'paper' });
        ys.handlers['mp:rps_pick']({ rpsId: id, pick: 'rock' });
        await until(() => last(xs, 'mp:rps_choose')?.rpsId === id);
        xs.handlers['mp:rps_first']({ rpsId: id, goFirst: true });
        return until(() => count(xs, 'mp:start') > before);
    }

    // 1. A rematch needs both players
    const a = fakeSocket(), b = fakeSocket();
    svc.register(a, { playerId: 'alice', username: 'alice' });
    svc.register(b, { playerId: 'bob', username: 'bob' });
    await startPair('alice', 'bob', a, b);
    check(!!last(a, 'mp:start'), 'the first match starts');
    const ra = last(a, 'mp:start').rivalry, rb = last(b, 'mp:start').rivalry;
    check(ra?.tier === 'RIVALS' && ra.grudge && ra.losses === 3 && rb.wins === 3 && !rb.grudge && last(a, 'mp:rps').rivalry?.games === 4,
        'each sees their record against the other, from their own side');
    check(ra.stake === 0, 'no extra XP at stake in a friendly challenge');
    check(last(a, 'mp:start').clock > 0, 'mp:start says how long the move clock is');
    a.handlers['mp:concede']({ matchId: last(a, 'mp:start').matchId });
    check(await until(() => last(a, 'mp:over') && last(b, 'mp:over')), 'alice concedes, the match ends');
    check(last(a, 'mp:over').rivalry.losses === 4 && last(b, 'mp:over').rivalry.wins === 4, 'the result carries the new record');
    a.got.length = 0; b.got.length = 0;
    await a.handlers['mp:rematch']();
    check(!!last(a, 'mp:rematch_sent'), 'alice asks for a rematch');
    check(last(b, 'mp:rematch_offer')?.fromUsername === 'alice', 'bob is offered it');
    check(!last(a, 'mp:rps'), 'nothing starts until bob agrees');
    await b.handlers['mp:rematch']();
    check(await playRps(a, b), 'bob agrees: Scissors Paper Rock again, then the rematch starts');

    // 2. Declining: the other is told, and can't ask again
    a.handlers['mp:concede']({ matchId: last(a, 'mp:start').matchId });
    await until(() => count(b, 'mp:over') >= 2);
    a.got.length = 0; b.got.length = 0;
    await b.handlers['mp:rematch']();
    a.handlers['mp:rematch_decline']();
    check(last(b, 'mp:rematch_declined')?.message === 'Your opponent left.', 'bob hears alice left');
    await b.handlers['mp:rematch']();
    check(!last(a, 'mp:rematch_offer') || count(a, 'mp:rematch_offer') === 1, 'no new offer after the decline');
    check(/expired/.test(last(b, 'mp:rematch_declined').message), 'asking again says the offer is over');

    // 3. A player who stops playing: shorter clock once auto-played, then they lose
    const c = fakeSocket(), d = fakeSocket();
    svc.register(c, { playerId: 'carol', username: 'carol' });
    svc.register(d, { playerId: 'dave', username: 'dave' });
    await startPair('carol', 'dave', c, d);
    // carol went first; nobody acts at all
    check(await until(() => c.got.some(([e, m]) => e === 'mp:update' && m.away === true)), 'after an auto-played move the update says the player is away');
    check(await until(() => last(c, 'mp:over'), 15000), 'an idle player eventually loses');
    const over = last(c, 'mp:over');
    check(over?.reason === 'afk', `the reason is afk (got ${over?.reason})`);
    const overD = last(d, 'mp:over');
    check(overD && overD.result !== over.result, 'one wins, one loses');

    // 4. A player drops mid-match: the other is told how long they have (60 s), their clock waits
    //    (nothing is played for them), and they come back into the same match
    const e = fakeSocket(), f = fakeSocket();
    svc.register(e, { playerId: 'erin', username: 'erin' });
    svc.register(f, { playerId: 'frank', username: 'frank' });
    await startPair('erin', 'frank', e, f);   // (erin goes first)
    const matchId = last(e, 'mp:start').matchId;
    e.handlers['disconnect']();
    check(last(f, 'mp:opponent')?.status === 'disconnected' && last(f, 'mp:opponent').graceSecs === 60, 'frank hears erin dropped, with 60 seconds');
    const updates = count(f, 'mp:update');
    await wait(900);   // (three move clocks)
    check(count(f, 'mp:update') === updates, "erin's clock waits: no move is played for her");
    await f.handlers['mp:resync']();
    check(last(f, 'mp:start')?.opponentGone > 50, 'frank, rejoining meanwhile, still sees the countdown');
    const e2 = fakeSocket();
    svc.register(e2, { playerId: 'erin', username: 'erin' });
    await e2.handlers['mp:resync']();
    check(last(e2, 'mp:start')?.matchId === matchId, 'erin reconnects into the same match');
    check(last(f, 'mp:opponent')?.status === 'back', 'frank hears she is back');
    check(await until(() => count(f, 'mp:update') > updates, 3000), 'her clock runs again');
    f.handlers['mp:concede']({ matchId });

    // 5. A phone with the game minimized: it freezes, so its connection times out ("ping timeout"). That's
    //    away, not gone: no countdown for the other player, the match goes on with its moves played for it,
    //    and it comes back into the same match. Closing the game (its connection ends at once: "transport
    //    close") is gone: the countdown, as in 4.
    for (const why of ['ping timeout', 'transport close']) {
        const g = fakeSocket(), h = fakeSocket();
        svc.register(g, { playerId: 'gina', username: 'gina' });
        svc.register(h, { playerId: 'hugo', username: 'hugo' });
        await startPair('gina', 'hugo', g, h);   // (gina goes first)
        const id = last(g, 'mp:start').matchId;
        h.got.length = 0;
        g.handlers['disconnect'](why);
        const away = why === 'ping timeout';
        check(h.got.some(([ev, d]) => ev === 'mp:opponent' && d.status === 'disconnected') === !away,
            away ? 'minimized (ping timeout): hugo gets no countdown' : 'closed (transport close): hugo gets the countdown');
        if (away) check(await until(() => count(h, 'mp:update') > 0, 3000), 'her moves are played for her');
        const g2 = fakeSocket();
        svc.register(g2, { playerId: 'gina', username: 'gina' });
        await g2.handlers['mp:resync']();
        check(last(g2, 'mp:start')?.matchId === id, 'she comes back into the same match');
        h.handlers['mp:concede']({ matchId: id });
        await until(() => last(h, 'mp:over'));
    }

    console.log(bad ? `${bad} problem(s)` : 'all good');
    process.exit(bad ? 1 : 0);
})();
