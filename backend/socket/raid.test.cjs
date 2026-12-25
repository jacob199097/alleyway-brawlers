// Run: node backend/socket/raid.test.cjs
// Crew battles in matches (onlineMatch.js with economy/crewBattles.js, whose own test is crewBattles.test.cjs): an attack is a match
// against a rival's deck played by the CPU, written down as it starts and told how it went; one that can't start is taken
// back; pressing twice makes one; and beating a rival crew's member online is told too, in Casual and Ranked only.
const path = require('path');
const { createOnlineService } = require(path.join(__dirname, 'onlineMatch.js'));

function fakeSocket() {
    const handlers = {}, got = [];
    return { handlers, got, connected: true, on: (ev, fn) => { handlers[ev] = fn; },
        emit: (ev, data) => got.push([ev, JSON.parse(JSON.stringify(data))]) };
}
const wait = (ms) => new Promise(r => setTimeout(r, ms));
async function until(fn, ms = 8000) {
    const t = Date.now();
    while (!fn()) { if (Date.now() - t > ms) return false; await wait(20); }
    return true;
}
const last = (s, ev) => [...s.got].reverse().find(([e]) => e === ev)?.[1];

(async () => {
    const { cpuSetup } = await import('file:///' + path.join(__dirname, '../../shared/duel/DuelAI.js').replace(/\\/g, '/'));
    const { pickableClans } = await import('file:///' + path.join(__dirname, '../../shared/clans.js').replace(/\\/g, '/'));
    const clans = pickableClans().map(c => c.id);
    const crew = { name: 'Dockside', tag: 'DOCK', color: '#ff8800', shape: 1 };
    const begun = [], undone = [], finished = [], street = [], paid = [];
    const rivals = { bea: { owner: 'bea', clan: clans[1], name: 'bea', level: 9 }, 'gang:0': { owner: null, clan: clans[2], name: 'Vex', avatar: 'card:x', level: null },
        broken: { owner: 'broken', clan: clans[1], name: 'broken', level: 4 } };
    const svc = createOnlineService(null, {
        loadSetup: async (id) => { if (id === 'broken' || id === 'nodeck') throw new Error('Pick a leader first.'); return cpuSetup(clans[0]); },
        loadProfile: async (id) => ({ username: id, level: 10, avatar_url: 'profile_001' }),
        resolveMatch: async () => ({}),
        resolveCpuMatch: async (how) => { paid.push(how); return {}; },
        botMoveMs: 0, botEventMs: 0,
        beginRaid: async (playerId, target) => {
            if (!rivals[target]) throw new Error("They're not in that crew any more. Pick another rival.");
            await wait(30);
            begun.push([playerId, target]);
            return { id: 'raid-' + begun.length, crew, ...rivals[target] };
        },
        undoRaid: async (id) => { undone.push(id); },
        finishRaid: async (id, how) => { finished.push([id, how]); return { kind: 'raid', stars: 0, target: 'bea', left: 2 }; },
        crewStreet: async (winner, loser) => { street.push([winner, loser]); return { kind: 'street', stars: 1, target: loser }; },
    });
    let bad = 0;
    const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) bad++; };
    const join = (id) => { const s = fakeSocket(); svc.register(s, { playerId: id, username: id }); return s; };

    // 1. A rival's own deck
    const a = join('ann');
    await Promise.all([a.handlers['mp:crew']({ target: 'bea' }), a.handlers['mp:crew']({ target: 'bea' })]);
    check(await until(() => last(a, 'mp:start')), 'the attack starts');
    check(begun.length === 1, 'pressed twice: one attack');
    const st = last(a, 'mp:start');
    check(st.mode === 'cpu_crew' && st.raid.crew.tag === 'DOCK' && st.raid.name === 'bea' && st.raid.stars.join() === '2000,4000', "the game's told whose it is, and what the stars take");
    check(st.opponent.username === "bea's ghost" && st.opponent.bot && st.opponent.ghost && /DOCKSIDE/.test(st.opponent.subtitle), "it's her ghost");
    await a.handlers['mp:crew']({ target: 'gang:0' });
    check(/already in a match/.test(last(a, 'mp:error')?.message || '') && begun.length === 1, 'not while in a match');
    a.handlers['mp:concede']({ matchId: st.matchId });
    check(await until(() => last(a, 'mp:over')), 'quit: it is over');
    check(finished.length === 1 && finished[0][0] === 'raid-1' && finished[0][1].outcome === 'loss' && typeof finished[0][1].morale === 'number', 'and lost');
    check(last(a, 'mp:over').crew_battle?.left === 2 && undone.length === 0, 'the results screen is told');
    check(paid.length === 1 && paid[0].ghost === true, "paid like a ghost's match");

    // 2. Somebody with no deck of their own to play: a starter, and a deck that's broken too
    for (const [who, target] of [['abe', 'gang:0'], ['ada', 'broken']]) {
        const s = join(who);
        await s.handlers['mp:crew']({ target });
        check(await until(() => last(s, 'mp:start')), `${target}: a starter deck stands in`);
        check(last(s, 'mp:start').opponent.username === rivals[target].name && !last(s, 'mp:start').opponent.ghost, '(under their own name)');
    }

    // 3. What can't start costs nothing
    const n = join('nodeck');
    await n.handlers['mp:crew']({ target: 'bea' });
    check(/leader/.test(last(n, 'mp:error')?.message || '') && begun.length === 3, "no deck to attack with: it isn't written down");
    const g = join('gus');
    await g.handlers['mp:crew']({ target: 'nobody' });
    check(/Pick another rival/.test(last(g, 'mp:error')?.message || '') && !last(g, 'mp:start'), 'somebody who left: told so');
    await g.handlers['mp:crew']({});
    check(!last(g, 'mp:start'), 'and nobody at all: nothing');

    // 4. Two players online
    const c = join('cat'), d = join('dan');
    await c.handlers['mp:queue']();
    await d.handlers['mp:queue']();
    check(await until(() => last(c, 'mp:rps') && last(d, 'mp:rps')), 'a Casual match');
    for (let i = 0; i < 40 && !last(c, 'mp:start'); i++) {
        for (const [s, pick] of [[c, 'rock'], [d, 'scissors']]) if (last(s, 'mp:rps')) s.handlers['mp:rps_pick']?.({ rpsId: last(s, 'mp:rps').rpsId, pick });
        await wait(100);
        for (const s of [c, d]) s.handlers['mp:rps_first']?.({ rpsId: last(s, 'mp:rps').rpsId, goFirst: true });
    }
    check(await until(() => last(c, 'mp:start') && last(d, 'mp:start')), 'starts');
    d.handlers['mp:concede']({ matchId: last(d, 'mp:start').matchId });
    check(await until(() => last(c, 'mp:over') && last(d, 'mp:over')), 'dan gives up');
    check(street.length === 1 && street[0].join() === 'cat,dan', 'the winner and the loser, once');
    check(last(c, 'mp:over').crew_battle?.kind === 'street' && !last(d, 'mp:over').crew_battle, 'a star for the winner only');
    check(finished.length === 1, "and it's no attack");

    console.log(bad ? `${bad} FAILED` : 'crew battle attacks: all passed');
    process.exit(bad ? 1 : 0);
})();
