// Run: node backend/socket/keep.test.cjs
// Matches through a restart of the server (socket/keep.js), of every kind: written down as it stops, played back in as it starts, exactly
// as they were, and on to the end with everything counted once. One nobody comes back to, or that an update changed, counts for nobody.
// And results that wait for a player who was away when their match ended.
const path = require('path');
const keep = require('./keep');
const { createOnlineService } = require('./onlineMatch');
const { createFfaService } = require('./ffaMatch');
const { createCoopService } = require('./coopMatch');

function fakeSocket() {
    const handlers = {}, got = [];
    return { handlers, got, connected: true, on: (ev, fn) => { handlers[ev] = fn; },
        emit: (ev, data) => got.push([ev, JSON.parse(JSON.stringify(data))]) };
}
const wait = (ms) => new Promise(r => setTimeout(r, ms));
async function until(fn, ms = 30000) {
    const t = Date.now();
    while (!fn()) { if (Date.now() - t > ms) return false; await wait(10); }
    return true;
}
const last = (s, ev) => [...s.got].reverse().find(([e]) => e === ev)?.[1];
let bad = 0;
const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) bad++; };

/** Just enough of a database for the live_matches table: what goes in comes out as JSON. */
function fakePool() {
    let rows = [];
    return { rows: () => rows, query: async (sql, p) => {
        if (/^INSERT/.test(sql)) { rows.push({ id: p[0], kind: p[1], data: JSON.parse(p[2]), saved_at: new Date() }); return { rowCount: 1 }; }
        if (/^DELETE/.test(sql)) { const out = rows; rows = []; return { rows: out }; }
        throw new Error(sql);
    } };
}
const quiet = { log: () => {} };

(async () => {
    const { cpuSetup, choose } = await import('../../shared/duel/DuelAI.js');
    const paid = [], undone = [], contractsDone = [], recorded = [];
    const base = {
        loadSetup: async () => ({ ...cpuSetup('militia'), deckId: 'd1' }),
        loadProfile: async (id) => ({ username: id, level: 1, avatar_url: 'profile_001' }),
        turnSecs: 60, awaySecs: 60, botMoveMs: 1, botEventMs: 0,
    };
    const online = (more = {}) => createOnlineService(null, { ...base,
        resolveMatch: async (m) => { paid.push(m); return { [m.p1Id]: { karatEarned: 1 }, [m.p2Id]: { karatEarned: 2 } }; },
        resolveCpuMatch: async (m) => { paid.push(m); return { karatEarned: 3 }; },
        recordMatch: async (m) => { recorded.push(m); return []; },
        undoRaid: async (id) => undone.push(id),
        activeContract: async (id) => (id === 'cy' ? { id: 'c1', goal: 'ko_3', text: 'Knock out 3', payout: 50, matches_left: 2, price: 10 } : null),
        completeContract: async (id, c) => { await wait(25); contractsDone.push([id, c]); }, contractMatchPlayed: async () => ({ status: 'active', matches_left: 1 }),
        ...more });
    const ffaService = (more = {}) => createFfaService(null, { ...base, lobbySecs: 60, resolveFfa: async (m) => { paid.push(m); return { karatEarned: 5 }; }, ...more });
    const coopService = (more = {}) => createCoopService(null, { ...base, loadClears: async () => ({}),
        resolveTurf: async (m) => { paid.push(m); return { won: m.won, karatEarned: 7 }; }, ...more });
    const join = (svc, id) => {
        const s = fakeSocket();
        svc.register(s, { playerId: id, username: id });
        return s;
    };
    const toAct = (st) => (st.pending && st.pending.side ? st.pending.side : st.active);
    /** Plays a match's people with the CPU's own choices, through their sockets, for `moves` moves (or to the end). */
    async function play(match, socks, ev, moves, name = (a) => a) {
        for (let n = 0; n < moves && !match.over && !match.state.winner;) {
            const seat = toAct(match.state), s = match.seats[seat];
            if (s.bot) { await wait(1); continue; }
            let a = choose(match.state, seat, 'normal');
            if (!Object.keys(a).length) a = { kind: 'next' };
            const before = match.record.actions.length;
            socks[s.playerId].handlers[ev]({ matchId: match.id, action: name(a, match, seat) });
            if (match.record.actions.length === before) socks[s.playerId].handlers[ev]({ matchId: match.id, action: { kind: 'next' } });
            n++;
            if (n % 20 === 0) await wait(0);
        }
    }

    // ── 1. Two players, stopped mid-match ──
    async function pair(svc, x, y) {
        const xs = join(svc, x), ys = join(svc, y);
        await xs.handlers['mp:queue']({});
        await ys.handlers['mp:queue']({});
        await until(() => last(xs, 'mp:rps') && last(ys, 'mp:rps'));
        const id = last(xs, 'mp:rps').rpsId;
        xs.handlers['mp:rps_pick']({ rpsId: id, pick: 'paper' });
        ys.handlers['mp:rps_pick']({ rpsId: id, pick: 'rock' });
        await until(() => last(xs, 'mp:rps_choose'));
        xs.handlers['mp:rps_first']({ rpsId: id, goFirst: true });
        await until(() => last(ys, 'mp:start'));
        return { [x]: xs, [y]: ys };
    }
    let svc, socks, m;
    for (let tries = 0; tries < 20; tries++) {   // (now and then one is over sooner than that: another, then)
        svc = online();
        paid.length = recorded.length = 0;
        socks = await pair(svc, 'ann', 'ben');
        m = [...svc._matches.values()][0];
        await play(m, socks, 'mp:action', 60);
        if (!m.over && !m.state.winner) break;
        await wait(100);   // (what the one that's over pays comes in a moment later: not into the next one's count)
    }
    const was = { turn: m.state.turn, kos: m.seats.player.kos, played: [...m.seats.player.played], hype: JSON.stringify(m.seats.player.hype), vet: JSON.stringify(m.seats.player.vet), n: m.record.actions.length };
    const db = fakePool();
    check(await keep.save(db, { online: svc }) === 1 && db.rows().length === 1, 'the server stops: the match is written down');
    const n = m.record.actions.length;
    socks.ann.handlers['mp:action']({ matchId: m.id, action: { kind: 'next' } });
    socks.ann.handlers['mp:concede']({ matchId: m.id });
    check(m.record.actions.length === n && !m.over, 'nothing moves any more');

    svc = online({ backSecs: 5 });
    const back = await keep.restore(db, { online: svc }, quiet);
    check(back.back === 1 && back.lost === 0 && !db.rows().length, 'it starts again: the match is back, and out of the table');
    let m2 = [...svc._matches.values()][0];
    check(m2.id === m.id && m2.state.turn === was.turn && m2.record.actions.length === was.n, 'the same match, on the same turn');
    check(m2.seats.player.kos === was.kos && JSON.stringify([...m2.seats.player.played]) === JSON.stringify(was.played)
        && JSON.stringify(m2.seats.player.hype) === was.hype && JSON.stringify(m2.seats.player.vet) === was.vet, 'with everything counted as it was');
    const a = join(svc, 'ann');
    check(svc.isInMatch('ann') && svc.isInMatch('ben'), 'both are in it');
    await a.handlers['mp:resync']({ matchId: m.id });
    let st = last(a, 'mp:start');
    check(st?.resync && st.matchId === m.id && st.opponentGone > 0, "the first one back sees the board, and that the other isn't here yet");
    const b = join(svc, 'ben');
    await b.handlers['mp:resync']({ matchId: m.id });
    check(last(b, 'mp:start')?.view && last(a, 'mp:opponent')?.status === 'back', 'then the other one is');
    socks = { ann: a, ben: b };
    await play(m2, socks, 'mp:action', 5000);
    check(await until(() => last(a, 'mp:over') && last(b, 'mp:over')), 'they play it to its end');
    check(paid.length === 1 && recorded.length === 2 && !last(a, 'mp:over').late, 'paid once, recorded once each');
    check(!svc.isInMatch('ann') && svc._matches.size === 0, 'and nothing is left of it');

    // ── 2. Nobody comes back: it counts for nobody. One does: they win ──
    paid.length = 0;
    svc = online();
    await pair(svc, 'ann', 'ben');
    await keep.save(db, { online: svc });
    svc = online({ backSecs: 0.2 });
    await keep.restore(db, { online: svc }, quiet);
    m = [...svc._matches.values()][0];
    check(await until(() => m.over, 3000) && !paid.length && !svc.isInMatch('ann'), 'nobody comes back: called off, nobody is paid or beaten');
    const late = join(svc, 'ann');
    await late.handlers['mp:resync']({ matchId: m.id });
    check(last(late, 'mp:none')?.calledOff === true, '... and one who comes back too late is told so');
    await late.handlers['mp:resync']({});
    check(last(late, 'mp:none')?.calledOff === false, '(not when no match is asked for)');
    svc = online();
    await pair(svc, 'ann', 'ben');
    await keep.save(db, { online: svc });
    svc = online({ backSecs: 0.3 });
    await keep.restore(db, { online: svc }, quiet);
    const only = join(svc, 'ann');
    await only.handlers['mp:resync']({});
    check(await until(() => last(only, 'mp:over')) && last(only, 'mp:over').result === 'win' && last(only, 'mp:over').reason === 'disconnect', 'only one comes back: the usual rule, they win');

    svc = online();
    socks = await pair(svc, 'ann', 'ben');
    socks.ben.data = { background: true };   // (a phone, minimized, that the server still thinks is there)
    await keep.save(db, { online: svc });
    svc = online({ backSecs: 0.2, turnSecs: 0.4, awaySecs: 0.4 });
    await keep.restore(db, { online: svc }, quiet);
    m = [...svc._matches.values()][0];
    const waiting = join(svc, 'ann');
    await waiting.handlers['mp:resync']({});
    await wait(300);
    check(!m.over && last(waiting, 'mp:start').opponentGone === 0, "a phone that was minimized doesn't lose for not coming back by itself");
    const phone = join(svc, 'ben');
    await phone.handlers['mp:resync']({});
    check(last(phone, 'mp:start')?.resync && m.seats.opponent.connected && m.seats.player.connected, '... and gets back in when it does');
    waiting.handlers['mp:concede']({ matchId: m.id });
    await until(() => last(phone, 'mp:over'));

    // ── 3. A CPU match with a contract, and one the update changed ──
    let c;
    for (let tries = 0; tries < 20; tries++) {   // (now and then one is over sooner than that)
        svc = online();
        c = join(svc, 'cy');
        contractsDone.length = 0;
        await c.handlers['mp:cpu']({ difficulty: 'normal' });
        m = [...svc._matches.values()][0];
        for (let n = 0; n < 25 && !m.seats.player.contract.done; n++) await play(m, { cy: c }, 'mp:action', 1);
        if (!m.over) break;
    }
    check(!m.over && m.seats.player.contract, 'a CPU match with a contract is on');
    {
        await keep.save(db, { online: svc });   // (the contract done on the move just before, most times)
        const doneThen = m.seats.player.contract.done ? 1 : 0;
        check(contractsDone.length === doneThen, 'a contract done just then is paid before the server stops');
        const row = structuredClone(db.rows()[0]);
        svc = online();
        await keep.restore(db, { online: svc }, quiet);
        m2 = [...svc._matches.values()][0];
        const moves = m2.record.actions.length;
        await wait(60);
        check(m2.record.actions.length === moves, "the CPU doesn't play on while its opponent is away");
        const t1 = m.seats.player.contract, t2 = m2.seats.player.contract;
        check(t1.n === t2.n && t1.done === t2.done && contractsDone.length === doneThen, `a contract is as far as it was (${t2.n}, ${t2.done ? 'done' : 'not done'}), and not paid again`);
        c = join(svc, 'cy');
        await c.handlers['mp:resync']({});
        await play(m2, { cy: c }, 'mp:action', 5000);
        check(await until(() => last(c, 'mp:over')?.rewards?.karatEarned === 3), 'the CPU match goes on to its end');
        // The update changed something: the board doesn't come out the same
        row.data.seats.opponent.raid = { id: 'r9' };
        row.data.record.actions.length -= 1;
        svc = online();
        await db.query('INSERT', [row.id, row.kind, JSON.stringify(row.data)]);
        const lost = await keep.restore(db, { online: svc }, quiet);
        check(lost.lost === 1 && lost.back === 0 && !svc.isInMatch('cy'), "a match that doesn't come out the same is called off");
        check(undone.includes('r9'), "... and a crew battle's attack is given back");
        c = join(svc, 'cy');
        await c.handlers['mp:resync']({ matchId: row.id });
        check(last(c, 'mp:none')?.calledOff === true, '... and its player told');
    }
    // One from a server that was down for hours
    await db.query('INSERT', ['old', 'online', JSON.stringify({})]);
    db.rows()[0].saved_at = new Date(Date.now() - 3600 * 1000);
    check((await keep.restore(db, { online: online() }, quiet)).lost === 1, 'one from hours ago is let go');

    // ── 4. A match that ended while a player was away: its result waits for them ──
    svc = online();
    socks = await pair(svc, 'ann', 'ben');
    m = [...svc._matches.values()][0];
    socks.ben.handlers.disconnect('ping timeout');   // (a phone with the game minimized)
    socks.ann.handlers['mp:concede']({ matchId: m.id });
    await until(() => last(socks.ann, 'mp:over'));
    const ben = join(svc, 'ben');
    await ben.handlers['mp:resync']({ matchId: m.id });
    check(last(ben, 'mp:over')?.late === true && last(ben, 'mp:over').result === 'win' && last(ben, 'mp:over').rewards.karatEarned === 2, 'back too late: they get the result, and what it paid');
    ben.got.length = 0;
    await ben.handlers['mp:resync']({ matchId: m.id });
    check(!last(ben, 'mp:over') && last(ben, 'mp:none'), '... once');

    // ── 5. A free-for-all, with one player already out ──
    const { namesFor } = require('./ffaMatch');
    const inTheirNames = (act, match, seat) => {
        const names = namesFor(match.state.seats, seat);
        const out = { ...act };
        if (names[out.foe]) out.foe = names[out.foe];
        if (names[out.option]) out.option = names[out.option];
        return out;
    };
    let ffa;
    const four = ['ann', 'ben', 'cat', 'dan'];
    for (let tries = 0; tries < 20; tries++) {
        ffa = ffaService();
        socks = Object.fromEntries(four.map(id => [id, join(ffa, id)]));
        for (const id of four) await socks[id].handlers['ffa:queue']();
        for (const id of four) socks[id].handlers['ffa:ready']({ ready: true });
        await until(() => ffa._matches.size);
        m = [...ffa._matches.values()][0];
        paid.length = 0;
        await play(m, socks, 'ffa:action', 40, inTheirNames);
        if (!m.over && !paid.some(p => p.playerId === 'dan') && paid.length < 2) break;   // (nobody's won it yet, and it isn't one player short of it)
        await wait(100);
    }
    socks.dan.handlers['ffa:concede']({ matchId: m.id });
    await until(() => last(socks.dan, 'ffa:out'));
    await keep.save(db, { ffa });
    ffa = ffaService();
    check((await keep.restore(db, { ffa }, quiet)).back === 1, 'a free-for-all comes back');
    m2 = [...ffa._matches.values()][0];
    check(m2.state.turn === m.state.turn && !ffa.isBusy('dan'), 'with the one who was out still out');
    const still = four.filter(id => id !== 'dan' && !paid.some(p => p.playerId === id));   // (somebody may have been knocked out by then)
    socks = Object.fromEntries(four.map(id => [id, join(ffa, id)]));
    for (const id of still) await socks[id].handlers['ffa:resync']({ matchId: m.id });
    check(still.length >= 2 && still.every(id => last(socks[id], 'ffa:start')?.resync), 'the others see their boards');
    await play(m2, socks, 'ffa:action', 30, inTheirNames);
    for (const id of still) if (!m2.over) socks[id].handlers['ffa:concede']({ matchId: m.id });
    await until(() => m2.over && paid.length >= 4);
    await wait(30);
    check(paid.map(p => p.playerId).sort().join() === 'ann,ben,cat,dan', 'everyone is paid once');

    // ── 6. Turf Defense ──
    let coop;
    const { namesFor: coopNames } = require('./coopMatch');
    const inCoopNames = (act, match, seat) => {
        const names = coopNames(seat), out = { ...act };
        if (names[out.foe]) out.foe = names[out.foe];
        if (names[out.option]) out.option = names[out.option];
        return out;
    };
    for (let tries = 0; tries < 20; tries++) {
        coop = coopService();
        socks = { ann: join(coop, 'ann'), ben: join(coop, 'ben') };
        await socks.ann.handlers['coop:queue']({ boss: 'archon', level: 1 });
        await socks.ben.handlers['coop:queue']({ boss: 'archon', level: 1 });
        await until(() => coop._matches.size);
        m = [...coop._matches.values()][0];
        await play(m, socks, 'coop:action', 40, inCoopNames);
        await until(() => m.over || !m.seats[toAct(m.state)].bot);
        if (!m.over) break;
    }
    paid.length = 0;
    await keep.save(db, { coop });
    coop = coopService({ turnSecs: 0.03, awaySecs: 0.03 });   // (whoever doesn't move is soon out)
    check((await keep.restore(db, { coop }, quiet)).back === 1, 'a boss fight comes back');
    m2 = [...coop._matches.values()][0];
    check(m2.state.sides.boss.morale === m.state.sides.boss.morale && m2.state.turn === m.state.turn, "the boss's Morale is where it was");
    socks = { ann: join(coop, 'ann'), ben: join(coop, 'ben') };
    await socks.ann.handlers['coop:resync']({ matchId: m.id });
    check(last(socks.ann, 'coop:start')?.resync && last(socks.ann, 'coop:start').boss?.id === 'archon', 'its players are let back in');
    socks.ann.handlers.disconnect('ping timeout');
    await socks.ben.handlers['coop:resync']({ matchId: m.id });
    socks.ben.handlers['coop:concede']({ matchId: m.id });
    check(await until(() => last(socks.ben, 'coop:over')) && !last(socks.ann, 'coop:over'), 'it ends while one of them is away');
    const ann = join(coop, 'ann');
    await ann.handlers['coop:resync']({ matchId: m.id });
    check(last(ann, 'coop:over')?.late === true && last(ann, 'coop:over').rewards.karatEarned === 7 && paid.length === 2, '... and gets the result as they come back');

    console.log(bad ? `${bad} FAILED` : 'All kept.');
    process.exit(bad ? 1 : 0);
})().catch(err => { console.error(err); process.exit(1); });
