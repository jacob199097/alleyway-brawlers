// Run: node backend/socket/story.test.cjs
// Story Mode matches: a chapter alone (mp:cpu {story}, socket/onlineMatch.js) and with a friend (boss 'story-<clan>',
// socket/coopMatch.js): locked chapters refused, the lent deck or your own (that clan's only), the foe's info, a lent
// deck earning no records, a friend helping with a chapter that isn't open to them, and both paid at the end.
const path = require('path');
const { createOnlineService } = require(path.join(__dirname, 'onlineMatch.js'));
const { createCoopService } = require(path.join(__dirname, 'coopMatch.js'));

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

(async () => {
    const { cpuSetup } = await import('file:///' + path.join(__dirname, '../../shared/duel/DuelAI.js').replace(/\\/g, '/'));
    const { STORY, chapterFight } = await import('file:///' + path.join(__dirname, '../../shared/story.js').replace(/\\/g, '/'));
    let bad = 0;
    const check = (ok, what) => { console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`); if (!ok) bad++; };
    const paid = [], records = [];
    const rec = (name) => async (...a) => { records.push([name, ...a]); return null; };
    const own = cpuSetup('militia');
    const deps = {
        loadSetup: async () => ({ ...own, deck: own.deck.map(id => ({ id })), hideout: own.hideout.map(id => ({ id })), deckId: 'deck1' }),
        loadProfile: async (id) => ({ username: id, level: 1, avatar_url: 'profile_001', champion: ['militia'] }),
        storyEntry: async (id, clan, n, guest) => (n <= 2 || guest ? { open: n <= 2 } : { error: 'Win another mission first.' }),
        resolveStory: async (m) => { paid.push(m); return { won: m.won, story: m.clan, chapter: m.chapter, karatEarned: 60 }; },
        resolveCpuMatch: rec('cpu'), resolveTurf: rec('turf'), resolveMatch: async () => ({}), loadClears: async () => ({}),
        recordDeck: rec('deck'), recordMatch: async (m) => { records.push(['match', m]); return []; }, recordVeterans: rec('veterans'),
        recordInfluence: rec('influence'), masteryProgress: rec('mastery'), checkAchievements: async () => [{ id: 'story_1' }],
        areFriends: async () => true, turnSecs: 5, awaySecs: 1, botMoveMs: 1, botEventMs: 0,
    };

    // ── Alone ──
    const online = createOnlineService(null, deps);
    const a = fakeSocket();
    online.register(a, { playerId: 'ann', username: 'ann' });
    for (const [story, why] of [[{ campaign: 'pirates', chapter: 3 }, /mission first/], [{ campaign: 'pirates', chapter: 9 }, /isn't in the story/],
        [{ campaign: 'nobody', chapter: 1 }, /isn't in the story/], [{}, /isn't in the story/], [{ campaign: 'pirates', chapter: 1, deck: 'mine' }, /Pirates cards/]]) {
        a.got.length = 0;
        await a.handlers['mp:cpu']({ story });
        check(why.test(last(a, 'mp:error')?.message || '') && !last(a, 'mp:start'), `refused: ${JSON.stringify(story)}`);
    }
    await a.handlers['mp:cpu']({ story: { campaign: 'pirates', chapter: 2 } });
    let st = last(a, 'mp:start');
    const want = chapterFight('pirates', 2, 'solo');
    check(st?.mode === 'cpu_story' && st.story.campaign === 'pirates' && st.story.chapter === 2, 'chapter 2 starts');
    check(st.arena === want.boss.arena && st.opponent.username === want.boss.name && st.opponent.avatar_url === `card:${want.boss.portrait}`, 'in its arena, against its foe');
    check(st.view.sides.opponent.morale === want.lv.morale && st.view.sides.player.morale === 6000, "the foe's Morale");
    check(st.view.active === 'player', 'you go first');
    check(st.story.foe.lines.defeat && !st.story.foe.levels && !JSON.stringify(st.story).includes('"fx"'), "the foe's lines, not how it's built");
    check(st.view.sides.player.leader.clan === 'pirates', 'with the deck lent for the campaign');
    check(st.you.champion.includes('militia'), 'the champion list is in the profile');
    a.handlers['mp:concede']({ matchId: st.matchId });
    check(await until(() => last(a, 'mp:over')), 'it ends');
    check(paid.length === 1 && paid[0].clan === 'pirates' && paid[0].chapter === 2 && paid[0].won === false, 'paid as a story chapter');
    check(last(a, 'mp:over').achievements[0]?.id === 'story_1' && records.length === 0, `a lent deck earns no records (${records.map(r => r[0])})`);
    // Your own deck, that clan's
    a.got.length = 0;
    await a.handlers['mp:cpu']({ story: { campaign: 'militia', chapter: 1, deck: 'mine' } });
    st = last(a, 'mp:start');
    check(st?.story.campaign === 'militia', 'your own deck, in its own campaign');
    a.handlers['mp:concede']({ matchId: st.matchId });
    check(await until(() => last(a, 'mp:over')), 'it ends');
    const kinds = new Set(records.map(r => r[0]));
    check(kinds.has('match') && kinds.has('deck') && !kinds.has('influence') && !kinds.has('cpu'), 'your own deck keeps its records; no turf map influence');

    // ── With a friend ──
    records.length = 0; paid.length = 0;
    const coop = createCoopService(null, deps);
    const [b, c] = ['ben', 'cat'].map(id => { const s = fakeSocket(); coop.register(s, { playerId: id, username: id }); return s; });
    await b.handlers['coop:queue']({ boss: 'story-pirates', level: 3 });
    check(/mission first/.test(last(b, 'coop:error')?.message || ''), 'a locked chapter is refused in the queue');
    await b.handlers['coop:queue']({ boss: 'story-nobody', level: 1 });
    check(/streets/.test(last(b, 'coop:error').message), 'an unknown campaign too');
    await b.handlers['coop:queue']({ boss: 'story-pirates', level: 1 });
    check(coop.waiting()['story-pirates:1'] === 1 && last(c, 'coop:looking')?.boss === 'story-pirates', 'waiting for a partner; the others hear');
    b.handlers['coop:resync']();
    check(last(b, 'coop:queue')?.boss === 'story-pirates', 'back in the queue after a reconnect');
    b.handlers['coop:leave']();
    await b.handlers['coop:invite']({ targetPlayerId: 'cat', boss: 'story-pirates', level: 2 });
    check(last(c, 'coop:invite')?.story === 'pirates', 'a friend is invited');
    await c.handlers['coop:invite_accept']({ fromPlayerId: 'ben' });
    check(await until(() => last(b, 'coop:start') && last(c, 'coop:start')), 'the chapter starts for both');
    st = last(b, 'coop:start');
    check(st.boss.story === 'pirates' && st.boss.chapter === 2 && st.boss.morale === chapterFight('pirates', 2, 'coop').lv.morale && st.arena === 'frozen', "the chapter's foe, Morale and arena");
    for (const s of [b, c]) s.handlers['coop:concede']({ matchId: st.matchId });
    check(await until(() => last(b, 'coop:over') && last(c, 'coop:over')), 'it ends for both');
    check(paid.length === 2 && paid.every(p => p.clan === 'pirates' && p.chapter === 2) && last(b, 'coop:over').rewards.karatEarned === 60, 'both are paid by the story');
    check(records.length === 0, `lent decks earn no records (${records.map(r => r[0])})`);
    check(STORY.campaigns.length === 6, 'six campaigns');
    console.log(bad ? `${bad} problem(s)` : 'all good');
    process.exit(bad ? 1 : 0);
})();
