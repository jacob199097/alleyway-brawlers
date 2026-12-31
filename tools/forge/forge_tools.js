// The Card Forge's second half: everything that looks at a card against the rest of the game. The Check panel (what's
// missing, how its cost and stats compare, what changed since it was exported), the CPU test, the Overview of a clan
// (costs, gaps, what to make next), undo, and Claude's review.
//
// index.html works without this file, and calls it through window.ForgeTools. What it knows of the game comes from
// game_cards.json (tools/build_forge.mjs): every card in it, from both Forges, with how it does in CPU games.
'use strict';
window.ForgeTools = (() => {

// ── small helpers ───────────────────────────────────────────────────────────
/** An element: mk('p', { class: 'note' }, 'words', another element). Words are always text, never HTML. */
function mk(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
    else if (k === 'vars') for (const [n, x] of Object.entries(v)) el.style.setProperty(n, x);
    else if (k in el && k !== 'list' && k !== 'role') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat(9).filter((x) => x != null && x !== false));
  return el;
}
const button = (label, fn, cls = 'ghost', title = '') => mk('button', { type: 'button', class: cls, title, on: { click: fn } }, label);
const pct = (a, b) => (b ? (100 * a) / b : NaN);
const signed0 = (v) => (Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? '−' : '') + Math.abs(Math.round(v));
const num = (v) => Math.trunc(Number(v) || 0);
const many = (n, one, more = one + 's') => `${n} ${n === 1 ? one : more}`;
const quantile = (list, p) => { const a = [...list].sort((x, y) => x - y), i = p * (a.length - 1), k = Math.floor(i); return a.length ? a[k] + ((a[k + 1] ?? a[k]) - a[k]) * (i - k) : NaN; };
const NEUTRAL = 'neutral';
const LASTING = { continuous: 'Continuous', equip: 'Equip' };

// ── the game's cards, and this library's on top of them ─────────────────────
const GAME = { cards: new Map(), meta: null, state: 'loading' };
async function loadGame() {
  try {
    const r = await fetch('game_cards.json');
    if (!r.ok) throw new Error(`game_cards.json: ${r.status}`);
    const [meta, ...rows] = await r.json();
    GAME.meta = meta;
    for (const c of rows) GAME.cards.set(c.id, { ...c, clanTag: c.clan });   // (the rules go by clanTag; it's always the clan, so the file leaves it out)
    GAME.state = 'ready';
  } catch (e) { console.warn('The game\'s cards could not be loaded', e); GAME.state = 'failed'; }
  renderList(); renderCheck();
  if (!$('#overview').hidden) renderOverview();
}
const gameClan = (key) => clanOf(key).gameClan || key || '';
/** The library's key for a clan of the game (the Forge may file it under another name), or ''. */
const forgeClan = (clan) => [...state.clans.keys()].find((k) => gameClan(k) === clan) || '';
const clanName = (clan) => { const k = forgeClan(clan); return k ? clanOf(k).name : ([...GAME.cards.values()].find((c) => c.clan === clan) || {}).clanName || clan; };
const clanColor = (clan) => { const k = forgeClan(clan); return (k && clanOf(k).color) || '#9aa4b1'; };
/** A card as these tools read it, from the library or the game. lib: its id in this library. */
function lite(c, lib = '') {
  const unit = c.cardType === 'gang_member' || c.cardType === 'leader';
  return {
    lib, id: lib ? c.gameId : c.id, code: c.code || '', name: c.name || 'Untitled', clan: lib ? gameClan(c.clan) : c.clan, cardType: c.cardType,
    subtype: c.cardType === 'gang_member' ? c.subtype || 'brawler' : '', lasting: unit ? '' : (lib ? c.lasting : LASTING[c.subtype] ? c.subtype : '') || '',
    level: c.cardType === 'gang_member' && c.subtype === 'striver' ? num(c.level) || 1 : 1, authority: num(c.authority),
    attack: unit && !c.varStats ? num(c.attack) : 0, defense: unit && !c.varStats ? num(c.defense) : 0, varStats: !!c.varStats, influence: num(c.influence ?? c.defense),
    tributes: c.subtype === 'heavy' ? Math.min(3, Math.max(1, num(c.tributeCost))) : 0, rarity: num(c.rarity) || 1, token: !!c.token,
    effects: Array.isArray(c.effects) ? c.effects : [], effectText: String(c.effectText || ''), promotesTo: c.promotesTo || '',
  };
}
/** Every card there is: the game's, with this library's as they are now over them. id → card */
function world() {
  const out = new Map(), mine = state.offline ? null : state.forge.key || '';
  const own = new Set();
  for (const id of state.cards.keys()) { const g = getCard(id).gameId; if (g) own.add(g); }
  if (state.sel && state.draft && state.draft.gameId) own.add(state.draft.gameId);
  // (one of this Forge's that isn't in its library any more was deleted here: the next full export takes it out of the game)
  for (const c of GAME.cards.values()) if (mine === null || (c.forge || '') !== mine) out.set(c.id, lite(c));
  for (const id of sortedIds()) { const c = getCard(id); if (c && c.gameId && c.cardType) out.set(c.gameId, lite(c, id)); }
  return out;
}
const isOtherForges = (g) => !state.offline && !!g && (g.forge || '') !== (state.forge.key || '');
/** The highest card number the game has for this prefix, from either Forge (0: none). */
function highest(prefix) {
  let max = 0;
  for (const c of GAME.cards.values()) { const m = /^([A-Z0-9]+)-(\d+)$/.exec(c.code || ''); if (m && m[1] === prefix) max = Math.max(max, Number(m[2])); }
  return max;
}
/** The other Forge's card in the game with this one's number, if there is one (exporting would put this one over it). */
function takenBy(c) { const g = GAME.cards.get(String(c.gameId || '').toLowerCase()); return isOtherForges(g) ? g : null; }

const group = (c) => c.token ? 'token' : c.cardType === 'leader' ? 'leader' : c.cardType === 'gang_member' ? c.subtype : c.lasting || c.cardType;
const GROUPS = { striver: ['Striver', 'Strivers'], brawler: ['Brawler', 'Brawlers'], heavy: ['Heavy', 'Heavies'], hustle: ['Hustle', 'Hustles'],
  ambush: ['Ambush', 'Ambushes'], continuous: ['Continuous card', 'Continuous cards'], equip: ['Equip', 'Equips'], leader: ['leader', 'leaders'], token: ['token', 'tokens'] };
function kindName(c) {
  if (c.token) return 'Token';
  if (c.cardType === 'gang_member') return c.subtype === 'striver' ? `Striver LV${c.level}` : c.subtype === 'heavy' ? `Heavy, ${many(c.tributes, 'sacrifice')}` : 'Brawler';
  return c.cardType === 'leader' ? 'Leader' : c.lasting === 'equip' ? 'Equip' : `${LASTING[c.lasting] ? 'Continuous ' : ''}${TYPES[c.cardType] || 'Card'}`;
}
const statLine = (c) => (isUnit(c) ? (c.varStats ? '? / ?' : `${c.attack} / ${c.defense}`) : '');
/** What goes in a 40-card deck: not leaders, tokens or a Striver's higher levels (they wait in the Hideout). */
const inDecks = (c) => c.cardType !== 'leader' && !c.token && !(c.cardType === 'gang_member' && c.level > 1);
/** A Striver's whole line, lowest level first, by "Promotes to". */
function line(c, w) {
  const all = [...w.values()], out = [c], seen = new Set([c.id]);
  for (let n = all.find((x) => x.promotesTo === c.id); n && !seen.has(n.id); n = all.find((x) => x.promotesTo === out[0].id)) { out.unshift(n); seen.add(n.id); }
  for (let n = w.get(c.promotesTo); n && !seen.has(n.id); n = w.get(n.promotesTo)) { out.push(n); seen.add(n.id); }
  return out;
}
/** The cards this one is measured against: the same kind at the same cost, from every clan (a little wider if there are few). */
function peers(c, w) {
  const own = new Set(line(c, w).map((x) => x.id)), g = group(c);
  const same = [...w.values()].filter((x) => group(x) === g && !own.has(x.id) && !x.varStats && (g !== 'striver' || x.level === c.level));
  const name = g === 'striver' ? `LV${c.level} Strivers` : GROUPS[g][1];
  if (g === 'leader') return { list: same, label: 'leaders' };
  if (g === 'heavy') {
    const exact = same.filter((x) => x.tributes === c.tributes && Math.abs(x.authority - c.authority) <= 1);
    if (exact.length >= 4) return { list: exact, label: `Heavies with ${many(c.tributes, 'sacrifice')} costing ${c.authority - 1} to ${c.authority + 1}` };
    return { list: same.filter((x) => Math.abs(x.authority - c.authority) <= 1), label: `Heavies costing ${c.authority - 1} to ${c.authority + 1}` };
  }
  const exact = same.filter((x) => x.authority === c.authority);
  if (exact.length >= 5) return { list: exact, label: `${name} costing ${c.authority}` };
  return { list: same.filter((x) => Math.abs(x.authority - c.authority) <= 1), label: `${name} costing ${Math.max(0, c.authority - 1)} to ${c.authority + 1}` };
}

// ── how a card does in the CPU games played for this file ───────────────────
/** { drawn, win, play, impact, err } of a deck card; { games, reach } of a promoted form; { games, win, awake } of a leader; or null */
function simOf(c, w) {
  const g = GAME.cards.get(c.id); if (!g) return null;
  if (g.sim && g.sim[0] >= 100) {
    const [drawn, wins, played, not, notWins] = g.sim, a = wins / drawn, b = not ? notWins / not : 0;
    return { kind: 'deck', drawn, win: 100 * a, play: pct(played, drawn), impact: 100 * (a - b), err: 200 * Math.sqrt(a * (1 - a) / drawn + (not ? b * (1 - b) / not : 0)) };
  }
  if (g.lead && g.lead[0] >= 100) return { kind: 'leader', games: g.lead[0], win: pct(g.lead[1], g.lead[0]), awake: pct(g.lead[2], g.lead[0]) };
  if (c.cardType === 'gang_member' && c.level > 1 && !c.token) {
    const first = GAME.cards.get(line(c, w)[0].id);
    if (first && first.sim && first.sim[0] >= 100) return { kind: 'form', of: first.name, reach: pct((g.form || [0])[0], first.sim[0]) };
  }
  return null;
}
const RARELY = { 2: 12, 3: 2.5, 4: 1 };   // a level reached in fewer than this % of the games its LV1 is drawn in
/** What those numbers say about it, if anything: [level, words] */
function simFlag(c, s) {
  if (!s) return null;
  if (s.kind === 'form') return s.reach < (RARELY[c.level] || 0) ? ['warn', `Hardly anyone gets here: ${s.reach < 1 ? 'under 1' : Math.round(s.reach)}% of the CPU games that draw ${s.of} reach this level. An easier PROMOTE below it would let players see it.`] : null;
  if (s.kind !== 'deck') return null;
  if (s.impact >= 8) return ['warn', `One of the strongest cards: in CPU games, drawing it adds ${Math.round(s.impact)} points to the win rate (over 8 looks too strong).`];
  if (s.play < 25) return ['warn', `Often stuck in hand: CPU games that draw it play it only ${Math.round(s.play)}% of the time.`];
  if (s.impact <= -5) return ['tip', `Drawing it lowers the win rate by ${Math.round(-s.impact)} points in CPU games.${isUnit(c) ? '' : ' (The CPU gets less out of Hustles and Ambushes than people do.)'}`];
  return null;
}

// ── what changed since the version in the game ──────────────────────────────
const SAID = { name: 'Name', code: 'Number', clan: 'Clan', cardType: 'Type', authority: 'Authority', attack: 'ATK', defense: 'DEF', influence: 'Influence', level: 'Level', subtype: 'Role',
  tributeCost: 'Sacrifices', rarity: 'Rarity', promotesTo: 'Promotes to', token: 'Token', varStats: '"?" stats', equip_to: 'Equips to', ambushClan: 'Sprung for', awakenCondition: 'Awakens when',
  effects: 'Effects', effectText: 'Effect text', flavourText: 'Flavour text' };
const canon = (v) => Array.isArray(v) ? `[${v.map(canon).join()}]` : v && typeof v === 'object' ? `{${Object.keys(v).filter((k) => v[k] != null && v[k] !== '' && v[k] !== false && k !== 'label').sort().map((k) => k + ':' + canon(v[k])).join()}}` : String(v ?? '').trim();
/** What the rules go by, as one string: two versions of a card that play the same have the same one. */
const rulesOf = (x) => canon([num(x.authority), num(x.attack), num(x.defense), num(x.influence), num(x.tributeCost), x.subtype, num(x.level), x.cardType, x.awakenCondition, x.effects, x.promotesTo, x.varStats, x.clan]);
/** [{ key, label, from, to }] against the game's version ([] the same, null: it isn't in the game) */
function changes(c) {
  const g = GAME.cards.get(c.gameId); if (!g || isOtherForges(g)) return null;
  const now = toCatalog(freshText(c)), out = [];
  for (const [key, label] of Object.entries(SAID)) {
    let a = g[key], b = now[key];
    if (key === 'tributeCost' || key === 'influence') { a = num(a); b = num(b); }
    if (canon(a) === canon(b)) continue;
    if (key === 'effects' && canon(g.effectText) !== canon(now.effectText)) continue;   // (the text says it better)
    out.push({ key, label, from: a, to: b });
  }
  return out;
}
/** Not touched since its last export, and the game has the same rules and words */
function asInGame(c) {
  if (GAME.state !== 'ready' || !c.exportSig || !c.exportedAt || !c.updatedAt || c.updatedAt > c.exportedAt) return false;
  const d = changes(c); return !!d && !d.length;
}
/** Exported as it is now, yet the game was built later with an older version: that export never reached it. */
function behind(c) {
  if (GAME.state !== 'ready' || c.tag !== 'done' || !c.exportedAt || !(c.exportedAt < Date.parse(GAME.meta.at)) || c.exportSig !== exportSig(c)) return false;
  const d = changes(c); return !!d && d.length > 0;
}
function sayValue(key, v) {
  if (v == null || v === '' || v === false) return 'none';
  if (key === 'rarity') return (RARITY[v] || {}).name || String(v);
  if (key === 'cardType') return TYPES[v] || String(v);
  if (key === 'clan') return clanName(v);
  if (key === 'promotesTo') return (GAME.cards.get(v) || {}).name || String(v);
  if (typeof v === 'object') return key === 'awakenCondition' ? Object.entries(v).map(([k, n]) => `${k} ${n}`).join(', ') : `${Object.keys(v).length} set`;
  return v === true ? 'yes' : String(v);
}
/** "NEBU-002 Kade LV2: ATK 1600 → 1700; ..." for patch notes */
function changeLine(c) {
  const d = changes(c), who = `${c.code} ${c.name}${c.cardType === 'gang_member' && c.subtype === 'striver' ? ' LV' + (c.level || 1) : ''}`;
  if (!d) return `${who}: new`;
  if (!d.length) return `${who}: new picture or frame`;
  return `${who}: ${d.map((x) => (x.key === 'effects' ? 'effects changed' : x.key === 'effectText' || x.key === 'flavourText' ? `${x.label.toLowerCase()} is now "${String(x.to || '').replace(/\s+/g, ' ')}"` : `${x.label} ${sayValue(x.key, x.from)} → ${sayValue(x.key, x.to)}`)).join('; ')}`;
}

// ── the checks ──────────────────────────────────────────────────────────────
const LEVELS = { stop: ['Fix', '!'], warn: ['Look at', '?'], tip: ['Idea', 'i'], ok: ['Good', '✓'] };
const IF_MOST = { allies: [5, 'there are only 5 lanes'], enemies_ge: [5, 'there are only 5 lanes'], hand_ge: [9, 'a hand holds 9 cards'], foe_hand_ge: [9, 'a hand holds 9 cards'], authority_ge: [15, 'Authority stops at 15'] };
const sameAs = (c) => JSON.stringify(c.effects.map((e) => [e.when, e.do, e.target, e.if, e.luck, e.only, e.per, e.cost, e.token, e.negate]));
/** Everything worth saying about a card: [{ level, text, fix: [label, function] }], worst first.
 *  deep: also what needs its text and the library's exact copy (slower: only for the card that's open). */
function checks(id, w, deep = false) {
  const c = getCard(id); if (!c) return [];
  const x = lite(c, id), out = [], say = (level, text, fix) => out.push({ level, text, fix });
  const unit = isUnit(c), all = [...w.values()], ed = id === state.sel && state.canWrite;
  const focus = (sel, pane = 'edit') => ['Go to it', () => { setPane(pane); const el = $(sel), d = el && el.closest('details'); if (d) d.open = true; if (el) { el.scrollIntoView({ block: 'center' }); el.focus({ preventScroll: true }); } }];
  // It couldn't go in the game, or would go wrong there
  const other = takenBy(c);
  if (other) say('stop', `${c.code} is ${other.name}'s number in the game (made in the other Forge). The game leaves this card out until it has a number of its own.`, ed && ['Use the next free number', () => setField('code', nextCode(c.clan))]);
  const twins = clashesWith(id); if (twins.length) say('stop', `${c.code} is also the number of ${twins.map((o) => getCard(o).name).join(', ')}.`, ed && ['Use the next free number', () => setField('code', nextCode(c.clan))]);
  if (!unit && !x.effects.length) say('stop', `A${/^[AEIOU]/.test(TYPES[c.cardType]) ? 'n' : ''} ${TYPES[c.cardType]} with no effects does nothing when it's played.`, ed && ['Add an effect', () => { setPane('edit'); $('#btnAddFx').click(); }]);
  const promotes = x.effects.some((e) => e.do === 'promote'), next = w.get(x.promotesTo), striver = x.cardType === 'gang_member' && x.subtype === 'striver' && !x.token;
  if (x.promotesTo && !next) say('stop', `It promotes into ${x.promotesTo}, which doesn't exist.`, ed && focus('#f-promotesTo'));
  if (promotes && !x.promotesTo) say('stop', 'An effect says PROMOTE, but it has no next level to PROMOTE into.', ed && striver && x.level < 4 && ['Make the next level', () => $('#btnNextLv').click()]);
  for (const e of x.effects) {
    if (e.when === 'combo' && x.cardType === 'gang_member' && x.token) say('stop', `Its COMBO never happens: that takes a card played from the hand or one that PROMOTES, and a token arrives by an effect. "When deployed" does happen then.`, ed && focus('#btnAddFx'));
    if (e.do === 'token' && !(e.token && w.get(e.token))) say('stop', 'An effect deploys a token card that doesn\'t exist.');
    for (const [cond, n] of [[e.if, e.n], [e.if2, e.n2]]) if (IF_MOST[cond] && num(n) > IF_MOST[cond][0]) say('stop', `"${FX.if[cond].replace(/\bN\b/, num(n))}" can never be true: ${IF_MOST[cond][1]}.`);
    if (e.if === 'allies' && num(e.n) === 5 && !e.if_clan) say('tip', 'An effect needs all 5 of your lanes full: that\'s rare in a match.');
  }
  // Its line
  if (striver) {
    const ln = line(x, w), at = ln.findIndex((y) => y.id === x.id), below = ln[at - 1];
    // (a line has two levels, three or four)
    if (x.level < 2 && !x.promotesTo) say('warn', 'A Striver needs at least two levels: this one stops at LV1.', ed && ['Make the next level', () => $('#btnNextLv').click()]);
    if (x.level === 2 && !x.promotesTo) say('tip', 'Its line stops at LV2: a short climb, so this is its last form. Give it an effect worth getting there for.', ed && ['Make the next level', () => $('#btnNextLv').click()]);
    if (x.promotesTo && !promotes) say('warn', 'It has a next level, but nothing on it says when it PROMOTES.', ed && focus('#btnAddFx'));
    if (x.level > 1 && !below) say('warn', `Nothing PROMOTES into this LV${x.level}, so it can't be played.`);
    if (below) {
      if (below.level !== x.level - 1) say('warn', `${below.name} LV${below.level} promotes straight into this LV${x.level}.`);
      if (!x.varStats && !below.varStats && x.attack + x.defense <= below.attack + below.defense) say('warn', `Its ATK + DEF (${x.attack + x.defense}) isn't higher than its LV${below.level}'s (${below.attack + below.defense}).`);
      if (x.rarity !== below.rarity) say('tip', `Its LV${below.level} is ${RARITY[below.rarity].name} and this is ${RARITY[x.rarity].name}. Every other line keeps one rarity.`);
      const last = x.level === 2 && !x.promotesTo;   // (the top of a two-level line costs a little more)
      if (x.authority !== below.authority + 3 && !(last && x.authority === below.authority + 4) && below.level === x.level - 1) say('tip', `A level usually costs ${last ? '3 or 4' : '3'} more than the one below (1-4-7, 2-5-8, 1-5 or 1-4-7-10): this one goes from ${below.authority} to ${x.authority}.`);
    }
  }
  // Cost and stats, against every card like it
  const p = peers(x, w);
  if (unit && !x.varStats && !x.token && p.list.length >= 4) {
    const sums = p.list.map((y) => y.attack + y.defense), sum = x.attack + x.defense, lo = quantile(sums, .25), hi = quantile(sums, .75), top = p.list.reduce((a, b) => (b.attack + b.defense > a.attack + a.defense ? b : a));
    const usual = `usually ${round100(lo)} to ${round100(hi)}`;
    if (sum > Math.max(...sums)) say('warn', `ATK + DEF is ${sum}, more than any other of the ${p.list.length} ${p.label} (${usual}; the highest is ${top.name}, ${top.attack + top.defense}).`, ed && focus('#f-attack'));
    else if (sum > hi + (hi - lo) * .75) say('tip', `ATK + DEF is ${sum}: on the high side for ${p.label} (${usual}).`);
    else if (sum < Math.min(...sums)) say('tip', `ATK + DEF is ${sum}, less than any other of the ${p.list.length} ${p.label} (${usual}). Fine if its effects make up for it.`);
    else if (deep) say('ok', `ATK + DEF of ${sum} fits ${p.label} (${usual}).`);
  }
  if (unit && !x.varStats && (x.attack % 50 || x.defense % 50)) say('tip', 'ATK and DEF usually go in steps of 100.');
  if (behind(c)) say('warn', 'It was exported, but the game still has the version before: export it again (Export changes includes it).', deep && ['See what differs', () => { setPane('check'); $('#ckDiff').scrollIntoView({ block: 'center' }); }]);
  // How it does
  const flag = simFlag(x, simOf(x, w));   // (not once its rules have changed: those games were with the old ones)
  if (flag && rulesOf(toCatalog(c)) === rulesOf(GAME.cards.get(c.gameId))) say(flag[0], flag[1], deep && ['See the numbers', () => { setPane('check'); $('#ckSim').scrollIntoView({ block: 'center' }); }]);
  // Too much on it
  const cap = [0, 3, 4, 4, 5, 5][x.rarity] || 5;
  if (x.effects.length > cap) say('tip', `${many(x.effects.length, 'effect')} is a lot for ${/^[AEIOU]/.test(RARITY[x.rarity].name) ? 'an' : 'a'} ${RARITY[x.rarity].name} card: people have to read it in a match.`);
  if (x.rarity === 5 && x.effects.length === 1) say('tip', 'Legendaries nearly always have two effects or more.');
  if (x.effectText.length > 240) say('tip', `Its effect text is long (${x.effectText.length} letters; 95% of cards have under 240), so it's drawn small.`);
  const copy = x.effects.length && all.find((y) => y.id !== x.id && y.clan === x.clan && group(y) === group(x) && y.authority === x.authority && y.level === x.level && sameAs(y) === sameAs(x));
  if (copy) say('tip', `It does the same as ${copy.name} (${copy.code}), at the same cost: change one so they feel different.`);
  const name2 = all.find((y) => y.id !== x.id && baseName(y.name).toLowerCase() === baseName(x.name).toLowerCase() && !(striver && y.subtype === 'striver' && line(x, w).some((z) => z.id === y.id)));
  if (name2 && baseName(x.name)) say('tip', `${name2.code} is called ${name2.name} too.`);
  // Still to do
  if (!baseName(c.name) || /^new card$/i.test(c.name.trim()) || / copy$/i.test(c.name)) say('warn', 'It needs a name.', ed && focus('#f-name'));
  if (!(c.art && c.art.id)) say('warn', 'No artwork yet.', ed && ['Write its art prompt', () => { setPane('edit'); $('#artPromptSec').open = true; $('#artPromptSec').scrollIntoView({ block: 'start' }); }]);
  if (!String(c.flavourText || '').trim() && !x.token) say('tip', 'No flavour text yet.', ed && focus('#f-flavourText'));
  if (deep && !c.autoText && x.effects.length && fxText(x.effects, fxKind(c), c) !== c.effectText) say('tip', 'Its effect text was written by hand: check it still says what the effects do.', ed && focus('#f-effectText'));
  const order = ['stop', 'warn', 'tip', 'ok'];
  out.sort((a, b) => order.indexOf(a.level) - order.indexOf(b.level));
  if (deep && ed && c.tag !== 'done' && !out.some((o) => o.level === 'stop' || o.level === 'warn')) say('ok', 'Nothing left to fix. Tag it Done and it goes in the next export.', ['Tag it Done', () => setField('tag', 'done')]);
  return out;
}
const round100 = (v) => Math.round(v / 100) * 100;
/** Change one of the open card's fields as if it had been typed. */
function setField(key, value) {
  const el = form.querySelector(`[data-f="${key}"]`); if (!el) return;
  el.value = value; el.dispatchEvent(new Event('input', { bubbles: true }));
  renderCheck();
}
/** The open card, changed by a button (several fields at once): saved, drawn and undoable. */
function change(fields) {
  if (!state.draft || !state.canWrite) return;
  Object.assign(state.draft, clone(fields));
  if (state.draft.autoText && (fields.effects || fields.clan)) state.draft.effectText = fxText(state.draft.effects || [], fxKind(state.draft), state.draft);
  fillForm(state.draft); renderPreview(); renderList(); renderProgress(); queueSave(); renderCheck();
}

// ── the Check panel ─────────────────────────────────────────────────────────
let checkTimer = 0;
/** The panel, a moment after the last change (typing a number shouldn't work it all out four times). */
function renderCheck(soon = false) {
  clearTimeout(checkTimer);
  if (soon) { checkTimer = setTimeout(renderCheck, 220); return; }
  const c = state.draft, box = $('#check'); if (!box) return;
  $('#ckBody').hidden = !c;
  if (!c) { $('#ckVerdict').textContent = 'Pick a card to check it.'; badge(0, false); return; }
  const w = world(), list = checks(state.sel, w, true), x = lite(c, state.sel);
  const stops = list.filter((o) => o.level === 'stop').length, warns = list.filter((o) => o.level === 'warn').length;
  const v = $('#ckVerdict'); v.className = 'ck-verdict ' + (stops ? 'stop' : warns ? 'warn' : 'ok'); v.textContent = '';
  v.append(mk('b', {}, stops ? `${many(stops, 'thing')} to fix` : warns ? `${many(warns, 'thing')} to look at` : 'Looks good'),
    mk('span', {}, `${x.code || 'No number'} · ${clanName(x.clan)} ${kindName(x)} · ${x.authority} Authority`));
  badge(stops + warns, !!stops);
  const ul = $('#ckNotes'); ul.textContent = '';
  for (const o of list) ul.append(noteRow(o));
  renderDiff(c); renderPeers(x, w); renderSim(x, w);
}
const noteRow = (o, before = null) => mk('li', { class: o.level }, mk('i', { title: LEVELS[o.level][0], 'aria-label': LEVELS[o.level][0] }, LEVELS[o.level][1]), mk('span', {}, before, o.text), o.fix ? button(o.fix[0], o.fix[1]) : null);
function badge(n, stop) {
  for (const el of document.querySelectorAll('.ck-count')) { el.hidden = !n; el.textContent = n; el.classList.toggle('stop', stop); }
}
function renderDiff(c) {
  const box = $('#ckDiff'); box.textContent = '';
  if (GAME.state !== 'ready') return;
  const d = changes(c), g = GAME.cards.get(c.gameId);
  if (d && !d.length) { box.append(mk('p', { class: 'note' }, c.exportSig && editedSince(c) ? 'Same rules as in the game: only its picture or frame has changed.' : `The same as in the game (version ${GAME.meta.version}).`)); return; }
  if (!d) { box.append(mk('p', { class: 'note' }, g ? '' : 'Not in the game yet.')); return; }
  box.append(mk('h4', {}, 'Changed since the version in the game'));
  const t = mk('dl', { class: 'ck-diff' });
  for (const x of d) {
    const long = x.key === 'effectText' || x.key === 'flavourText' || x.key === 'effects';
    t.append(mk('dt', {}, x.label), long ? mk('dd', {}, x.key === 'effects' ? 'Their settings changed (the text reads the same)' : mk('del', {}, sayValue(x.key, x.from)), x.key === 'effects' ? null : mk('ins', {}, sayValue(x.key, x.to)))
      : mk('dd', {}, mk('del', {}, sayValue(x.key, x.from)), ' → ', mk('ins', {}, sayValue(x.key, x.to))));
  }
  box.append(t);
}

/** Where its ATK and DEF fall among the cards like it: a dot each, this one in the clan's place on top. */
function renderPeers(x, w) {
  const box = $('#ckPeers'); box.textContent = '';
  const p = peers(x, w); if (!p.list.length || x.token) return;
  box.append(mk('h4', {}, `Against the other ${p.list.length} ${p.label}`));
  if (isUnit(x) && !x.varStats && p.list.length >= 4) {
    const top = Math.max(1000, ...p.list.flatMap((y) => [y.attack, y.defense]), x.attack, x.defense), at = (v) => `${(100 * v) / top}%`;
    const plot = mk('div', { class: 'strip', role: 'img', 'aria-label': ['attack', 'defense'].map((k) => `${k === 'attack' ? 'ATK' : 'DEF'} ${x[k]}, usually ${round100(quantile(p.list.map((y) => y[k]), .25))} to ${round100(quantile(p.list.map((y) => y[k]), .75))}`).join('; ') });
    for (const [key, label] of [['attack', 'ATK'], ['defense', 'DEF']]) {
      const vals = p.list.map((y) => y[key]), lo = quantile(vals, .25), hi = quantile(vals, .75), by = new Map();
      for (const y of p.list) by.set(y[key], [...(by.get(y[key]) || []), y]);
      const row = mk('div', { class: 'strip-row' }, mk('span', { class: 'strip-lbl' }, label));
      const track = mk('div', { class: 'strip-track' }, mk('i', { class: 'usual', vars: { left: at(lo), width: at(Math.max(hi - lo, top * .004)) } }));
      for (const [v, ys] of by) track.append(mk('button', { type: 'button', class: 'dot', tabIndex: -1, vars: { left: at(v), '--n': Math.min(3, Math.sqrt(ys.length)) }, 'data-tip': `${label} ${v}: ${ys.slice(0, 5).map((y) => y.name).join(', ')}${ys.length > 5 ? ` and ${ys.length - 5} more` : ''}` }));
      track.append(mk('i', { class: 'me', vars: { left: at(x[key]) } }));
      row.append(track, mk('b', { class: 'strip-val' }, String(x[key]))); plot.append(row);
    }
    plot.append(mk('p', { class: 'strip-key' }, mk('i', { class: 'me' }), 'this card ', mk('i', { class: 'dot' }), 'the others ', mk('i', { class: 'usual' }), 'the middle half'));
    box.append(plot);
  }
  // The nearest ones, to read next to it
  const far = (y) => (y.clan === x.clan ? 0 : 1) + Math.abs(y.authority - x.authority) * 2 + (isUnit(x) ? (Math.abs(y.attack - x.attack) + Math.abs(y.defense - x.defense)) / 800 : 0) - shared(x, y) * 1.5;
  const near = [...p.list].sort((a, b) => far(a) - far(b)).slice(0, 4);
  const ul = mk('ul', { class: 'near' });
  for (const y of near) {
    const s = simOf(y, w);
    const row = [mk('b', {}, y.name), mk('span', { class: 'meta' }, [clanName(y.clan), `${y.authority} Authority`, statLine(y), s && s.kind === 'deck' ? `drawn: ${signed0(s.impact)} to win rate` : ''].filter(Boolean).join(' · ')), mk('span', { class: 'say' }, y.effectText || 'No effect')];
    ul.append(mk('li', { vars: { '--clan': clanColor(y.clan) } }, y.lib ? mk('button', { type: 'button', class: 'near-row', title: 'Open this card', on: { click: () => select(y.lib) } }, ...row) : mk('div', { class: 'near-row' }, ...row)));
  }
  box.append(mk('p', { class: 'note' }, 'The closest to it:'), ul);
}
const shared = (a, b) => { const k = new Set(b.effects.map((e) => e.do)); return a.effects.filter((e) => k.has(e.do)).length / Math.max(1, a.effects.length, b.effects.length); };
function renderSim(x, w) {
  const box = $('#ckSim'); box.textContent = '';
  const s = simOf(x, w), m = GAME.meta; if (!s || !m) return;
  box.append(mk('h4', {}, 'In CPU games'));
  const tiles = s.kind === 'deck' ? [[signed0(s.impact), 'win rate when drawn', `±${Math.max(1, Math.round(s.err))} points`], [`${Math.round(s.play)}%`, 'played when drawn', 'or PROMOTED'], [`${Math.round(s.win)}%`, 'won when drawn', `${s.drawn.toLocaleString()} games`]]
    : s.kind === 'form' ? [[`${s.reach < 10 ? s.reach.toFixed(1) : Math.round(s.reach)}%`, 'reached', `of games ${s.of} is drawn in`]]
    : [[`${Math.round(s.awake)}%`, 'Awakens', 'of games'], [`${Math.round(s.win)}%`, 'won with it', `${s.games.toLocaleString()} games`]];
  box.append(tileRow(tiles), mk('p', { class: 'note' }, `From ${m.games.toLocaleString()} games between random decks, with every card as it is in the game (${m.version}). To see how your changes do, use Test it.`));
}
const tileRow = (tiles) => mk('div', { class: 'tiles' }, tiles.map(([v, label, sub, cls]) => mk('div', { class: cls || '' }, mk('b', {}, v), mk('span', {}, label), sub ? mk('small', {}, sub) : null)));

// ── Test this card: CPU games by the game's own rules (engine.js) ───────────
const TEST = { on: false, stop: false };
function rand32(seed) {
  return () => { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
/** Every card as the rules read it: the game's, with this library's as they are now (c in place of the open one). */
function catalogue(id, c) {
  const cat = {}, mine = state.forge.key || '';
  for (const g of GAME.cards.values()) if (state.offline || isOtherForges(g) || !state.loaded) { const { sim, form: f, lead, ...card } = g; cat[g.id] = clone(card); }
  for (const k of state.cards.keys()) { const x = k === id ? c : getCard(k); if (x && x.gameId) { try { const o = toCatalog(x); cat[o.id] = o; } catch (e) { /* skip a broken card */ } } }
  if (c && c.gameId && !cat[c.gameId]) { const o = toCatalog(c); cat[o.id] = o; }
  return cat;
}
/** CPU games with this card in one deck (three of it), against every clan in turn. The same seed gives the same decks
 *  and the same luck, so two versions of a card can be compared. */
async function play(cat, me, games, progress, without = false) {   // (without: the same decks with none of it, to compare with)
  const A = window.AWB, legal = (c) => c.cardType !== 'leader' && !c.token && !(c.cardType === 'gang_member' && (c.level || 1) > 1);
  for (const k of Object.keys(A.CARD_CATALOG)) delete A.CARD_CATALOG[k];
  Object.assign(A.CARD_CATALOG, clone(cat));
  const all = Object.values(cat), pools = {}, leaders = {};
  for (const c of all) { if (legal(c)) (pools[c.clan] ||= []).push(c.id); if (c.cardType === 'leader') (leaders[c.clan] ||= []).push(c.id); }
  const clans = Object.keys(pools).filter((k) => k !== NEUTRAL && pools[k].length >= 14);
  // What puts it in play: itself, the Striver line that promotes into it, or a card that makes it as a token
  let must = legal(me) ? me.id : '';
  if (!must && me.cardType === 'gang_member' && !me.token) { let n = me; for (let i = 0; n && !legal(n) && i < 4; i++) n = all.find((c) => c.promotesTo === n.id); must = n && legal(n) ? n.id : ''; }
  if (!must && me.token) must = (all.find((c) => legal(c) && (c.effects || []).some((e) => e.do === 'token' && e.token === me.id)) || {}).id || '';
  if (!must && me.cardType !== 'leader') throw new Error('Nothing can bring this card into play yet: no Striver promotes into it, and no card makes it as a token.');
  if (!clans.length) throw new Error('No clan has enough cards for a deck.');
  const rnd = rand32(7), pickOf = (l) => l[Math.floor(rnd() * l.length)];
  const deckOf = (clan, own, ban = '') => {
    const pool = pools[clan] || [], neutral = pools[NEUTRAL] || [], copies = new Map(), deck = [];
    const add = (id) => { copies.set(id, (copies.get(id) || 0) + 1); deck.push(id); };
    if (own) for (let i = 0; i < 3; i++) add(own);
    for (let guard = 0; deck.length < 40 && guard < 20000; guard++) {
      const from = pool.length * 3 < 40 ? Object.keys(cat).filter((k) => legal(cat[k])) : neutral.length && rnd() < .25 ? neutral : pool, id = pickOf(from);
      if (id !== ban && (copies.get(id) || 0) < 3) add(id);
    }
    const hideout = [];
    for (const id of copies.keys()) for (let n = cat[id].promotesTo, i = 0; n && cat[n] && i < 4; n = cat[n].promotesTo, i++) hideout.push(n, n, n);
    return { deck, hideout };
  };
  const form = me.cardType !== 'leader' && must !== me.id, from = form ? cat[must] : null;
  const r = { form, from: from ? from.name : '', games: 0, wins: 0, drawn: 0, drawnWins: 0, played: 0, fired: 0, firedGames: 0, turns: 0, errors: [], texts: {}, foes: {}, clan: me.clan };
  for (let g = 0; g < games && !TEST.stop; g++) {
    if (g % 8 === 0) { progress(g); await new Promise((res) => setTimeout(res)); }
    const home = me.clan === NEUTRAL || !me.clan ? clans[Math.floor(g / clans.length) % clans.length] : me.clan;
    const others = clans.filter((k) => k !== home), foe = others.length ? others[g % others.length] : home, side = g % 2 ? 'player' : 'opponent', other = side === 'player' ? 'opponent' : 'player';
    const mine = without ? deckOf(home, '', must) : deckOf(home, must), theirs = deckOf(foe, ''), lead = (k) => (leaders[k] ? pickOf(leaders[k]) : '');
    const first = rnd() < .5 ? 'player' : 'opponent', seed = 1 + Math.floor(rnd() * 2147483646), mineLead = lead(home), foeLead = lead(foe);
    let drawn = me.cardType === 'leader', played = false, fired = 0, d;
    const look = (events) => {
      for (const ev of events) {
        if (!ev.card || ev.side !== side) continue;
        if (form && ev.card.id === must) drawn = true;   // (a level or a token: drawn when what brings it into play is)
        if (ev.card.id !== me.id) continue;
        if (ev.type === 'draw') drawn = true;
        else if (['summon', 'set', 'hustle', 'lasting', 'promote', 'awaken'].includes(ev.type)) { played = true; drawn = true; }
        else if (ev.type === 'effect' || ev.type === 'ambush') { fired++; if (ev.text) { const t = ev.text.replace(/\d+/g, 'N'), x = (r.texts[t] ||= { n: 0, say: ev.text }); x.n++; } }
      }
    };
    try {
      d = new A.DuelState({ [side]: mine.deck, [other]: theirs.deck }, { [side]: mine.hideout, [other]: theirs.hideout }, { [side]: me.cardType === 'leader' ? me.id : mineLead, [other]: foeLead }, first, seed);
      d.start(); look(d.takeEvents());
      for (let n = 0; !d.winner && n < 1500; n++) {
        const who = d.pending && d.pending.side ? d.pending.side : d.active, a = A.choose(d, who, 'normal');
        if (!Object.keys(a).length || !d.doAction(who, a)) { if (!d.doAction(who, { kind: 'next' })) break; }
        look(d.takeEvents());
      }
    } catch (e) { if (r.errors.length < 3) r.errors.push(String((e && e.message) || e)); continue; }
    if (!d.winner) continue;
    const won = d.winner === side ? 1 : 0, f = (r.foes[foe] ||= { games: 0, wins: 0 });
    r.games++; r.wins += won; r.turns += d.turn; f.games++; f.wins += won;
    if (drawn) { r.drawn++; r.drawnWins += won; }
    if (played) r.played++;
    if (fired) { r.fired += fired; r.firedGames++; }
  }
  return r;
}
async function testCard() {
  const out = $('#testOut'), btn = $('#btnTest'), c = state.draft, id = state.sel;
  if (TEST.on) { TEST.stop = true; return; }
  setPane('check');
  out.textContent = '';
  if (!window.AWB) { out.textContent = "The game's rules couldn't be loaded here."; return; }
  if (!c || !c.gameId) { out.textContent = 'Give the card a number first.'; return; }
  const games = Number($('#testGames').value) || 600, now = clone(c), g = GAME.cards.get(c.gameId);
  const said = (label) => (n) => { out.textContent = `${label}: game ${n} of ${games}…`; };
  TEST.on = true; TEST.stop = false; btn.textContent = 'Stop';
  try {
    const cat = catalogue(id, now), me = cat[now.gameId];
    if (!me) throw new Error("This card can't be read yet.");
    // Before and after: the same games again with the card as the game has it, if its rules have changed
    let old = null; const edited = g && !isOtherForges(g) && rulesOf(g) !== rulesOf(me);
    const after = await play(cat, me, games, said(edited ? 'With your changes' : 'Playing'));
    if (!TEST.stop && edited) {
      const { sim, form: f, lead, ...card } = g;
      old = await play({ ...cat, [g.id]: clone(card) }, clone(card), games, said('As it is in the game'));
      if (TEST.stop) old = null;
    }
    let bare = null;
    if (!TEST.stop && !edited && me.cardType !== 'leader') { bare = await play(cat, me, games, said('The same decks without it'), true); if (TEST.stop) bare = null; }
    if (!after.games) { out.textContent = after.errors.length ? `The rules stopped on this card: ${after.errors.join(' · ')}` : 'Stopped.'; return; }
    renderTest(out, me, after, old, bare);
  } catch (e) { out.textContent = String((e && e.message) || e); }
  finally { TEST.on = false; TEST.stop = false; btn.textContent = 'Test this card'; }
}
/** r: with three of it · old: the same with the card as the game has it, if it's been changed · bare: the same decks without it, if it hasn't */
function renderTest(out, me, r, old, bare) {
  out.textContent = '';
  const win = pct(r.wins, r.games), margin = 200 * Math.sqrt(.25 / r.games), not = r.games - r.drawn, impact = !r.form && r.drawn && not > 20 ? pct(r.drawnWins, r.drawn) - pct(r.wins - r.drawnWins, not) : null;
  const imErr = impact == null ? 0 : 100 * Math.sqrt(1 / r.drawn + 1 / not), played = pct(r.played, r.drawn), fired = pct(r.firedGames, r.games), was = old && old.games ? pct(old.wins, old.games) : null;
  const base = bare && bare.games ? pct(bare.wins, bare.games) : null, leader = me.cardType === 'leader', side = old || bare;
  // One sentence first: what it means
  const say = [];
  if (r.errors.length) say.push(['stop', `The rules stopped on it: ${r.errors.join(' · ')}`]);
  if (was != null) { const d = win - was; say.push([Math.abs(d) <= margin * 1.4 ? 'ok' : 'warn', Math.abs(d) <= margin * 1.4 ? `Your changes make no clear difference: its deck won ${Math.round(was)}% before and ${Math.round(win)}% now.` : `Your changes make it ${d > 0 ? 'stronger' : 'weaker'}: its deck won ${Math.round(was)}% before and ${Math.round(win)}% now.`]); }
  if (base != null && Math.abs(win - base) > margin * 1.4) { const it = r.form ? r.from : 'it'; say.push([win > base ? 'ok' : 'warn', `Its deck won ${Math.round(win)}% with three of ${it} and ${Math.round(base)}% without: ${win > base ? 'it pulls its weight' : `it's better off without ${it}`}.`]); }
  if (impact != null && impact - imErr >= 8) say.push(['warn', `Looks too strong: drawing it adds ${Math.round(impact)} points to the win rate.`]);
  else if (impact != null && impact + imErr <= -5) say.push(['warn', `Looks too weak: drawing it takes ${Math.round(-impact)} points off the win rate.`]);
  if (r.form && r.drawn > 20 && played < 15) say.push(['warn', me.token ? `Hardly ever made: in ${Math.round(played)}% of the games ${r.from} is drawn in.` : `Hardly ever reached: in ${Math.round(played)}% of the games ${r.from} is drawn in.`]);
  else if (!leader && !r.form && r.drawn > 20 && played < 35) say.push(['warn', `Hard to play: it stays in hand in ${100 - Math.round(played)}% of the games it's drawn in.`]);
  if ((me.effects || []).length && !r.fired) say.push(['warn', 'Its effects never happened: check when they happen and what they need.']);
  if (!say.some(([level]) => level === 'warn' || level === 'stop') && was == null) say.push(['ok', r.form ? 'Looks fair, and it gets reached.' : leader ? 'Looks fair.' : 'Looks fair, and it gets played.']);
  out.append(mk('ul', { class: 'ck-notes' }, say.map(([level, text]) => noteRow({ level, text }))));
  out.append(tileRow([
    [`${Math.round(win)}%`, r.form ? `wins with 3 ${r.from}` : leader ? 'wins with it' : 'wins with 3 of it', `±${Math.round(margin)}${base != null ? ` · ${Math.round(base)}% without` : was != null ? ` · ${Math.round(was)}% before` : ''}`],
    impact == null ? null : [signed0(impact), 'win rate when drawn', `±${Math.round(imErr)}`],
    [`${Math.round(leader ? pct(r.played, r.games) : played)}%`, leader ? 'Awakens' : r.form ? (me.token ? 'made' : 'reached') : 'played when drawn', r.form ? `of games ${r.from} is drawn in` : ''],
    (me.effects || []).length ? [`${Math.round(fired)}%`, 'games its effects happen in', `${r.fired} times`] : null,
  ].filter(Boolean)));
  const rows = Object.entries(r.foes).sort((a, b) => pct(b[1].wins, b[1].games) - pct(a[1].wins, a[1].games));
  if (rows.length > 1) {
    const t = mk('div', { class: 'vs' }, mk('p', { class: 'note' }, `Win rate against each clan (about ${Math.round(r.games / rows.length)} games each)${old ? '; the mark is where it was before' : bare ? '; the mark is the same decks without it' : ''}`));
    for (const [k, f] of rows) {
      const v = pct(f.wins, f.games), o = side && side.foes[k] ? pct(side.foes[k].wins, side.foes[k].games) : null;
      t.append(mk('div', { class: 'vs-row', 'data-tip': `${clanName(k)}: won ${f.wins} of ${f.games}${o == null ? '' : `, ${Math.round(o)}% ${old ? 'before' : 'without it'}`}` }, mk('span', {}, clanName(k)), mk('div', { class: 'vs-track' }, mk('i', { class: 'won', vars: { width: `${v}%` } }), mk('i', { class: 'half' }), o == null ? null : mk('i', { class: 'was', vars: { left: `${o}%` } })), mk('b', {}, `${Math.round(v)}%`)));
    }
    out.append(t);
  }
  const top = Object.values(r.texts).sort((a, b) => b.n - a.n).slice(0, 3);
  if (top.length) out.append(mk('p', { class: 'note' }, 'What it did most, for example: ' + top.map((x) => `“${x.say}” ×${x.n}`).join(', ')));
  out.append(mk('p', { class: 'note' }, 'The CPU plays characters better than Hustles and Ambushes, so read those a little kindly.'));
}

// ── Overview: a whole clan at a glance ──────────────────────────────────────
const OV = { clan: '', ideas: new Map() };
const KIND3 = [['gang_member', 'Characters', 'k1', 'Character'], ['hustle', 'Hustles', 'k2', 'Hustle'], ['ambush', 'Ambushes', 'k3', 'Ambush']];
function openOverview(clan = '') {
  OV.clan = clan || OV.clan || (state.draft && gameClan(state.draft.clan)) || '';
  const sel = $('#ovClan'), w = world(), clans = [...new Set([...w.values()].map((c) => c.clan).filter(Boolean))].sort((a, b) => clanName(a).localeCompare(clanName(b)));
  sel.textContent = ''; for (const k of clans) sel.append(new Option(clanName(k), k)); sel.append(new Option('Every clan side by side', 'all'));
  if (![...sel.options].some((o) => o.value === OV.clan)) OV.clan = clans[0] || 'all';
  sel.value = OV.clan;
  $('#overview').hidden = false; renderOverview(); $('#ovClose').focus();
}
/** Counts of a clan's deck cards: by kind, by cost, by rarity */
function tally(list) {
  const t = { n: 0, group: {}, cost: {}, rarity: {}, cards: list };
  for (const c of list) { t.n++; t.group[group(c)] = (t.group[group(c)] || 0) + 1; t.cost[c.authority] = (t.cost[c.authority] || 0) + 1; t.rarity[c.rarity] = (t.rarity[c.rarity] || 0) + 1; }
  return t;
}
function clanTallies(w) {
  const by = {}; for (const c of w.values()) if (c.clan && inDecks(c)) (by[c.clan] ||= []).push(c);
  return Object.fromEntries(Object.entries(by).map(([k, l]) => [k, tally(l)]));
}
/** What the clan is short of next to the others: [{ title, why, idea, type, start }] */
function gaps(clan, w, tallies) {
  const me = tallies[clan] || tally([]), others = Object.entries(tallies).filter(([k]) => k !== clan && k !== NEUTRAL).map(([, t]) => t), out = [];
  if (!others.length) return out;
  const share = clan === NEUTRAL ? me.n / Math.max(1, others.reduce((a, t) => a + t.n, 0) / others.length) : 1;   // (Neutral has fewer cards on purpose)
  const avg = (f) => (share * others.reduce((a, t) => a + f(t), 0)) / others.length, say = (n) => (n < 1 ? 'about 1' : String(Math.round(n)));
  const kind = { striver: 'striver', brawler: 'character', heavy: 'heavy', hustle: 'hustle', ambush: 'ambush', continuous: 'lasting', equip: 'lasting' };
  for (const g of Object.keys(kind)) {
    const n = me.group[g] || 0, a = avg((t) => t.group[g] || 0);
    if (clan === NEUTRAL && g === 'striver') continue;   // (a Striver's levels belong to a clan)
    if (a - n < 1.5 && !(n === 0 && a >= .6)) continue;
    const cost = [1, 2, 3, 4, 5, 6, 7, 8].map((k) => [k, avg((t) => t.cards.filter((c) => group(c) === g && c.authority === k).length) - me.cards.filter((c) => group(c) === g && c.authority === k).length]).sort((x, y) => y[1] - x[1])[0][0];
    out.push({ weight: (a - n) / Math.max(1, a) + .3, title: n ? `More ${GROUPS[g][1]}` : `A first ${GROUPS[g][0]}`, why: `It has ${n || 'none'}; the other clans average ${say(a)}. The gap is widest at ${cost} Authority.`, type: kind[g], cost, group: g, idea: `a ${cost}-Authority ${GROUPS[g][0]}` });
  }
  for (let k = 1; k <= 8; k++) {
    const n = me.cost[k] || 0, a = avg((t) => t.cost[k] || 0); if (a - n < 1.8 && !(n === 0 && a >= 1)) continue;
    out.push({ weight: (a - n) / Math.max(1, a), title: `${n ? 'More' : 'Some'} ${k}-Authority cards`, why: `It has ${n || 'none'}; the other clans average ${say(a)}.${k <= 2 ? ' Cheap cards are what a deck opens with.' : k >= 6 ? ' Big turns late in a match come from these.' : ''}`, type: '', cost: k, group: k >= 6 ? 'heavy' : 'brawler', idea: `a card costing ${k} Authority` });
  }
  for (let r = 4; r <= 5; r++) {
    const n = me.rarity[r] || 0, a = avg((t) => t.rarity[r] || 0); if (a - n < 1.5) continue;
    out.push({ weight: (a - n) / Math.max(1, a) - .1, title: `More ${RARITY[r].name} cards`, why: `It has ${n || 'none'}; the other clans average ${say(a)}. They're what people open packs for.`, type: '', rarity: r, cost: r === 5 ? 6 : 4, group: 'brawler', idea: `${/^[AEIOU]/.test(RARITY[r].name) ? 'an' : 'a'} ${RARITY[r].name} card` });
  }
  return out.sort((a, b) => b.weight - a.weight);
}
/** Keywords in a card's text (the game's own list) */
const keywordsOf = (c) => new Set(kwTags(c.effectText.split(/\s+/)).filter(Boolean).map((k) => ({ JAMS: 'JAM', EXILES: 'EXILE' }[k] || k)));
function renderOverview() {
  const body = $('#ovBody'); body.textContent = '';
  const w = world(), tallies = clanTallies(w);
  if (GAME.state === 'failed') body.append(mk('p', { class: 'note' }, "The game's own cards couldn't be loaded, so this only counts the cards in this library."));
  if (OV.clan === 'all') { renderAllClans(body, w, tallies); return; }
  const clan = OV.clan, key = forgeClan(clan), t = tallies[clan] || tally([]), cards = [...w.values()].filter((c) => c.clan === clan), rec = GAME.meta && GAME.meta.clans[clan];
  const mine = cards.filter((c) => c.lib), found = mine.map((c) => [c, checks(c.lib, w).filter((o) => o.level !== 'tip')]).filter(([, l]) => l.length);
  const fixes = found.reduce((a, [, l]) => a + l.length, 0), lines = cards.filter((c) => group(c) === 'striver' && c.level === 1).length;
  body.style.setProperty('--clan', clanColor(clan));
  body.append(tileRow([[String(t.n), 'cards for decks', `${cards.length} with every level, leader and token`], [String(lines), 'Striver lines', ''], [t.n ? (t.cards.reduce((a, c) => a + c.authority, 0) / t.n).toFixed(1) : '0', 'average cost', 'Authority'],
    rec ? [`${Math.round(pct(rec.wins, rec.games))}%`, 'of CPU games won', 'random decks', pct(rec.wins, rec.games) > 56 || pct(rec.wins, rec.games) < 44 ? 'off' : ''] : null, [String(fixes), 'to look at', 'listed below']].filter(Boolean)));
  const two = mk('div', { class: 'ov-two' }); body.append(two);
  two.append(mk('div', {}, curve(clan, t, tallies), keywordPanel(clan, w)), nextUp(clan, key, w, tallies, rec));
  body.append(standouts(cards, w));
  // To fix, by card
  const sec = mk('section', {}, mk('h3', {}, 'To look at'));
  if (!mine.length) sec.append(mk('p', { class: 'note' }, `${clanName(clan)}'s cards are kept in the other Forge: open it to change them.`));
  else if (!found.length) sec.append(mk('p', { class: 'note' }, 'Nothing: every card here is complete.'));
  const ul = mk('ul', { class: 'ck-notes wide' });
  for (const [c, l] of found) for (const o of l) ul.append(noteRow({ level: o.level, text: o.text, fix: ['Open', () => { closeOverview(); select(c.lib); }] }, mk('b', {}, `${c.name}${c.subtype === 'striver' && c.cardType === 'gang_member' ? ' LV' + c.level : ''}: `)));
  if (found.length) sec.append(ul);
  body.append(sec);
}
function closeOverview() { $('#overview').hidden = true; if ($('#btnOverview')) $('#btnOverview').focus(); }

/** Deck cards by what they cost, against the other clans' average */
function curve(clan, t, tallies) {
  const others = Object.entries(tallies).filter(([k]) => k !== clan && k !== NEUTRAL).map(([, x]) => x), top = Math.max(9, ...Object.keys(t.cost).map(Number)), rows = [];
  const share = clan === NEUTRAL && others.length ? t.n / (others.reduce((a, x) => a + x.n, 0) / others.length) : 1;
  for (let k = 0; k <= top; k++) rows.push({ k, parts: KIND3.map(([type]) => t.cards.filter((c) => c.authority === k && c.cardType === type)), avg: others.length ? (share * others.reduce((a, x) => a + (x.cost[k] || 0), 0)) / others.length : 0 });
  if (rows[0].parts.every((p) => !p.length)) rows.shift();
  const max = Math.max(1, ...rows.map((r) => Math.max(r.avg, r.parts.flat().length)));
  const fig = mk('section', { class: 'curve' }, mk('h3', {}, 'What its cards cost'));
  const plot = mk('div', { class: 'cols' });
  for (const r of rows) {
    const n = r.parts.flat().length, col = mk('div', { class: 'col', tabIndex: 0, 'data-tip': `${r.k} Authority: ${KIND3.map(([, label, , one], i) => [r.parts[i].length, r.parts[i].length === 1 ? one : label]).filter(([x]) => x).map(([x, l]) => `${x} ${l}`).join(', ') || 'none'}. Other clans average ${r.avg.toFixed(1)}.` });
    const bar = mk('div', { class: 'stack' }); r.parts.forEach((p, i) => { if (p.length) bar.append(mk('i', { class: 'part ' + KIND3[i][2], vars: { height: `${(100 * p.length) / max}%` } })); });
    // (the number sits on the bar, or on the average's line when that's just above it)
    const on = r.avg >= n - max * .02 && r.avg - n < max * .1 ? r.avg : n;
    bar.append(mk('i', { class: 'avg', vars: { bottom: `${(100 * r.avg) / max}%` } }), mk('b', { vars: { bottom: `${(100 * on) / max}%` } }, n ? String(n) : ''));
    col.append(bar, mk('span', {}, String(r.k))); plot.append(col);
  }
  fig.append(plot, mk('p', { class: 'key' }, KIND3.map(([, label, cls]) => mk('span', {}, mk('i', { class: cls }), label)), mk('span', {}, mk('i', { class: 'avg' }), 'the other clans\' average')),
    mk('p', { class: 'note' }, 'Authority to play. A Striver counts once, as its LV1: the higher levels wait in the Hideout.'));
  return fig;
}
function nextUp(clan, key, w, tallies, rec) {
  const sec = mk('section', { class: 'next' }, mk('h3', {}, 'What to make next')), list = gaps(clan, w, tallies).slice(0, 5), ul = mk('ul', { class: 'gaps' });
  const p = GAME.meta && GAME.meta.pairs[clan];
  if (rec && p) {
    const rate = pct(rec.wins, rec.games), [foe, f] = Object.entries(p).sort((a, b) => pct(a[1].wins, a[1].games) - pct(b[1].wins, b[1].games))[0];
    if (rate < 46) ul.append(mk('li', {}, mk('b', {}, 'Something that helps it win'), mk('p', {}, `Its random decks win ${Math.round(rate)}% of CPU games, and only ${Math.round(pct(f.wins, f.games))}% against ${clanName(foe)}. An answer to what ${clanName(foe)} does, or a little more on its weakest cards, would even it out.`), acts({ idea: `a card that gives the clan a better chance against ${clanName(foe)}`, type: '', cost: 3, group: 'brawler' })));
    else if (rate > 56) ul.append(mk('li', {}, mk('b', {}, 'Nothing stronger for now'), mk('p', {}, `Its random decks already win ${Math.round(rate)}% of CPU games. New cards here should be sideways choices, not better ones.`)));
  }
  function acts(g) {
    if (!key || !state.canWrite) return null;
    return mk('div', { class: 'row' }, typeof ASST !== 'undefined' && ASST.sample ? button('Draft one with Claude', () => draft(key, g)) : null, button('Start one', () => start(key, clan, g, w)));
  }
  for (const g of list) ul.append(mk('li', {}, mk('b', {}, g.title), mk('p', {}, g.why), acts(g)));
  sec.append(ul.children.length ? ul : mk('p', { class: 'note' }, 'No gaps: it has about as many of everything as the other clans.'));
  if (key && state.canWrite && typeof ASST !== 'undefined' && ASST.sample) {
    const box = mk('div', { class: 'ideas', 'aria-live': 'polite' }), b = button('Ask Claude for four card ideas', () => askIdeas(clan, key, w, tallies, box, b), '');
    sec.append(mk('div', { class: 'row' }, b), box);
    if (OV.ideas.has(clan)) showIdeas(box, key, OV.ideas.get(clan));
  }
  return sec;
}
/** A blank card of that kind, with the stats cards like it usually have */
function start(key, clan, g, w) {
  const unit = ['brawler', 'heavy', 'striver'].includes(g.group), cost = g.cost || 2, like = [...w.values()].filter((c) => group(c) === g.group && c.level === 1 && !c.varStats && c.authority === cost);
  const mid = (k, d) => (like.length ? round100(quantile(like.map((c) => c[k]), .5)) : d);
  closeOverview();
  createCard({ name: 'New Card', clan: key, cardType: unit ? 'gang_member' : g.group === 'ambush' ? 'ambush' : 'hustle', subtype: unit ? g.group : 'brawler', lasting: LASTING[g.group] ? g.group : '', authority: cost,
    attack: unit ? mid('attack', 1000) : 0, defense: unit ? mid('defense', 1000) : 0, tributeCost: g.group === 'heavy' ? 1 : 0, rarity: g.rarity || 1, level: 1, effectText: '', flavourText: '', flavourBy: '', subtitle: '', effectKey: '', promotesTo: '', art: null, effects: [], autoText: true, tag: 'idea' }, true, key);
  status(`Started: ${unit ? 'its ATK and DEF are the middle of the cards like it' : 'add its effects next'}.`, false, true);
}
function draft(key, g) {
  closeOverview(); $('#btnAsst').click();
  $('#asstClan').value = key; $('#asstType').value = g.type || ''; $('#asstRarity').value = g.rarity ? String(g.rarity) : ''; $('#asstIdea').value = g.idea;
  $('#asstIdea').focus(); $('#asstState').textContent = 'Add anything you want it to do, then press Draft card.';
}
/** The cards that stand out in CPU games, both ways */
function standouts(cards, w) {
  const rows = cards.map((c) => [c, simOf(c, w)]).filter(([, s]) => s && s.kind === 'deck'), sec = mk('section', {}, mk('h3', {}, 'How its cards do in CPU games'));
  if (rows.length < 6) return mk('section');
  rows.sort((a, b) => b[1].impact - a[1].impact);
  const table = (title, list) => mk('div', { class: 'scroll' }, mk('table', {}, mk('caption', {}, title), mk('thead', {}, mk('tr', {}, ['Card', 'Cost', 'When drawn', 'Played'].map((x, i) => mk('th', { scope: 'col', class: i ? 'n' : '' }, x)))),
    mk('tbody', {}, list.map(([c, s]) => mk('tr', {}, mk('th', { scope: 'row' }, c.lib ? mk('button', { type: 'button', class: 'link', on: { click: () => { closeOverview(); select(c.lib); } } }, c.name) : c.name), mk('td', { class: 'n' }, String(c.authority)),
      mk('td', { class: 'n ' + (s.impact >= 8 || s.impact <= -5 ? 'off' : '') }, signed0(s.impact)), mk('td', { class: 'n ' + (s.play < 25 ? 'off' : '') }, `${Math.round(s.play)}%`))))));
  const stuck = [...rows].sort((a, b) => a[1].play - b[1].play), forms = cards.map((c) => [c, simOf(c, w)]).filter(([c, s]) => s && s.kind === 'form' && s.reach < (RARELY[c.level] || 0));
  sec.append(mk('div', { class: 'ov-three' }, table('Win the most when drawn', rows.slice(0, 6)), table('Win the least when drawn', rows.slice(-6).reverse()), table('Most often stuck in hand', stuck.slice(0, 6))));
  if (forms.length) sec.append(mk('p', { class: 'note' }, 'Levels hardly anyone reaches (an easier PROMOTE below them would help): ', forms.map(([c, s], i) => [i ? ', ' : '', c.lib ? mk('button', { type: 'button', class: 'link', on: { click: () => { closeOverview(); select(c.lib); } } }, `${c.name} LV${c.level}`) : `${c.name} LV${c.level}`, ` (${s.reach < 1 ? 'under 1' : Math.round(s.reach)}% of games)`]), '.'));
  sec.append(mk('p', { class: 'note' }, `“When drawn” is how many points drawing the card adds to the win rate: over 8 looks too strong, under −5 too weak. ${GAME.meta.games.toLocaleString()} games between random decks; the CPU gets less out of Hustles and Ambushes than people do.`));
  return sec;
}
function keywordPanel(clan, w) {
  const by = {}; for (const c of w.values()) for (const k of keywordsOf(c)) ((by[k] ||= {})[c.clan] ||= []).push(c);
  const used = Object.entries(by).filter(([, m]) => m[clan]).sort((a, b) => b[1][clan].length - a[1][clan].length), not = Object.entries(by).filter(([, m]) => !m[clan] && Object.keys(m).length >= 3).sort((a, b) => Object.keys(b[1]).length - Object.keys(a[1]).length);
  const chip = (k, n, tip) => mk('span', { class: 'kw', vars: { '--kc': EFFECT_KEYWORDS[k][0] }, tabIndex: 0, 'data-tip': tip }, kwName(k), n ? mk('small', {}, String(n)) : null);
  const sec = mk('section', {}, mk('h3', {}, 'Its keywords'), mk('div', { class: 'kws' }, used.map(([k, m]) => chip(k, m[clan].length, `${kwName(k)}: ${m[clan].slice(0, 6).map((c) => c.name).join(', ')}${m[clan].length > 6 ? ` and ${m[clan].length - 6} more` : ''}`))));
  if (not.length) sec.append(mk('p', { class: 'note' }, 'Not used here yet, though most clans have them:'), mk('div', { class: 'kws faint' }, not.slice(0, 14).map(([k, m]) => chip(k, 0, `${kwName(k)}: ${Object.keys(m).map(clanName).join(', ')}`))));
  return sec;
}
/** Every clan next to the others: how many of each kind, and who beats whom */
function renderAllClans(body, w, tallies) {
  const clans = Object.keys(tallies).sort((a, b) => clanName(a).localeCompare(clanName(b))), groups = ['striver', 'brawler', 'heavy', 'hustle', 'ambush', 'continuous', 'equip'];
  const head = (list) => mk('thead', {}, mk('tr', {}, mk('th', {}, ''), list.map((x) => mk('th', { scope: 'col', class: 'n' }, x)))), name = (k) => mk('th', { scope: 'row', vars: { '--clan': clanColor(k) }, class: 'cl' }, clanName(k));
  const max = Math.max(1, ...clans.flatMap((k) => groups.map((g) => tallies[k].group[g] || 0)));
  body.append(mk('section', {}, mk('h3', {}, 'What each clan has'), mk('div', { class: 'scroll' }, mk('table', { class: 'grid' }, head(['Cards', 'Striver lines', ...groups.slice(1).map((g) => GROUPS[g][1].replace(' cards', '')), 'Epic', 'Legendary']),
    mk('tbody', {}, clans.map((k) => mk('tr', {}, name(k), mk('td', { class: 'n' }, String(tallies[k].n)), groups.map((g) => { const n = tallies[k].group[g] || 0; return mk('td', { class: 'n heat', vars: { '--h': n / max } }, String(n)); }), [4, 5].map((r) => mk('td', { class: 'n' }, String(tallies[k].rarity[r] || 0)))))))), mk('p', { class: 'note' }, 'Cards that go in decks. Brighter squares hold more.')));
  const m = GAME.meta; if (!m) return;
  const foes = clans.filter((k) => m.clans[k]);
  body.append(mk('section', {}, mk('h3', {}, 'Who beats whom'), mk('div', { class: 'scroll' }, mk('table', { class: 'grid pairs' }, head(['Overall', ...foes.map(clanName)]),
    mk('tbody', {}, foes.map((k) => mk('tr', {}, name(k), mk('td', { class: 'n' }, `${Math.round(pct(m.clans[k].wins, m.clans[k].games))}%`), foes.map((f) => { const p = (m.pairs[k] || {})[f], v = p ? pct(p.wins, p.games) : null; return v == null ? mk('td', { class: 'n none' }, '–') : mk('td', { class: 'n ' + (v >= 50 ? 'win' : 'lose'), vars: { '--h': Math.min(1, Math.abs(v - 50) / 25) }, 'data-tip': `${clanName(k)} won ${p.wins.toLocaleString()} of ${p.games.toLocaleString()} against ${clanName(f)}` }, `${Math.round(v)}%`); })))))),
    mk('p', { class: 'note' }, `Read across: how often the clan on the left beats the one above. ${m.games.toLocaleString()} CPU games between random decks from every card (${m.version}), so people's own decks, and the starters, can do quite differently.`)));
}

// ── Claude: a second opinion on a card, and ideas for a clan ────────────────
const failed = (e) => ASST_ERR[e && e.code] || 'Something went wrong reaching Claude. Try again.';
const brief = (c) => ({ name: c.name, type: kindName(c), authority: c.authority, ...(isUnit(c) ? { attack: c.attack, defense: c.defense } : {}), rarity: RARITY[c.rarity].name, text: c.effectText });
function reviewPrompt(id, w) {
  const c = getCard(id), x = lite(c, id), p = peers(x, w), s = simOf(x, w), clan = gameClan(c.clan), notes = checks(id, w, true).filter((o) => o.level !== 'ok').map((o) => '- ' + o.text);
  const near = [...p.list].sort((a, b) => (a.clan === x.clan ? 0 : 1) - (b.clan === x.clan ? 0 : 1)).slice(0, 14), fx = (c.effects || []).map((e) => cleanFx(e, fxKind(c)));
  return `You are the lead designer of the trading card game below, reviewing one card for the person who makes them. Be concrete and brief, in plain words. Judge it as a card people will play against each other, not only by its numbers.

${GAME_RULES}

CLAN: ${clanOf(c.clan).name}${CLAN_PLAY[clan] ? ' - ' + CLAN_PLAY[clan] : ''}

THE CARD: ${JSON.stringify({ ...brief(x), effects: fx, flavour: c.flavourText || '' })}
${line(x, w).length > 1 ? 'ITS LINE: ' + JSON.stringify(line(x, w).map(brief)) : ''}
${s ? 'CPU GAMES: ' + JSON.stringify(s) + ' (impact: points drawing it adds to the win rate; over 8 looks too strong, under -5 too weak; play: % of games it was drawn in that it was played; reach: % of games this level was reached)' : ''}
${notes.length ? 'ALREADY NOTED:\n' + notes.join('\n') : ''}

CARDS LIKE IT (${p.label}):
${near.map((y) => JSON.stringify(brief(y))).join('\n')}

EFFECT BLOCKS. If you suggest different effects, use only these keys and values (the game runs them exactly as written):
${asstVocab()}

Reply with only one JSON object:
{"verdict": string (one sentence: is it fair and fun, and why), "good": [up to 2 short strings], "worries": [up to 3 short strings; leave out anything already noted],
"changes": [1 to 3 of {"title": string (at most 6 words), "why": string (one sentence), "set": {only what changes, any of: "authority": number, "attack": number, "defense": number, "tributeCost": number, "rarity": 1-5, "effects": [the whole new list]}}],
"flavour": [2 flavour lines in the clan's voice, under 90 letters each]}`;
}
const REVIEW = { ctl: null };
async function askReview() {
  const box = $('#ckReview'), btn = $('#btnReview'), id = state.sel; if (!state.draft || !ASST.sample) return;
  if (REVIEW.ctl) { REVIEW.ctl.abort(); return; }
  REVIEW.ctl = new AbortController(); btn.textContent = 'Stop'; box.textContent = 'Claude is reading the card… (this can take up to a minute)';
  try {
    const r = await ASST.sample.json(reviewPrompt(id, world()), { cache: false, signal: REVIEW.ctl.signal });
    if (!r || typeof r !== 'object') throw { code: 'invalid_json' };
    if (state.sel !== id) { box.textContent = ''; return; }
    showReview(box, r);
  } catch (e) { box.textContent = e && e.code === 'cancelled' ? '' : failed(e); if (e && (e.code === 'not_granted' || e.code === 'sampling_disabled')) btn.hidden = true; }
  finally { REVIEW.ctl = null; btn.textContent = 'Ask Claude about this card'; }
}
const words = (v, max = 300) => String(v == null ? '' : v).slice(0, max), listOf = (v) => (Array.isArray(v) ? v : []);
function showReview(box, r) {
  box.textContent = '';
  box.append(mk('p', { class: 'verdict' }, words(r.verdict, 400)));
  const ul = mk('ul', { class: 'ck-notes' }); for (const t of listOf(r.good).slice(0, 2)) ul.append(noteRow({ level: 'ok', text: words(t) })); for (const t of listOf(r.worries).slice(0, 3)) ul.append(noteRow({ level: 'tip', text: words(t) }));
  if (ul.children.length) box.append(ul);
  for (const ch of listOf(r.changes).slice(0, 3)) {
    const { set, said } = cleanSet(ch && ch.set); if (!said.length) continue;
    const b = button('Try it', () => { change(set); b.disabled = true; b.textContent = 'Done'; status('Changed. Undo puts it back.', false, true); });
    b.disabled = !state.canWrite;
    box.append(mk('div', { class: 'swap' }, mk('b', {}, words(ch.title, 60)), mk('p', {}, words(ch.why)), mk('p', { class: 'note' }, said.join(' · ')), b));
  }
  const lines = listOf(r.flavour).map((t) => words(t, 140)).filter(Boolean).slice(0, 2);
  if (lines.length) box.append(mk('p', { class: 'note' }, 'Flavour text:'), mk('div', { class: 'flavs' }, lines.map((t) => { const b = button(`“${t.replace(/^["“]|["”]$/g, '')}”`, () => change({ flavourText: t.replace(/^["“]|["”]$/g, '') }), 'ghost', 'Use this line'); b.disabled = !state.canWrite; return b; })));
}
/** Claude's suggested fields, made safe (numbers in range, effects through the Forge's own check), and in words */
function cleanSet(raw) {
  const s = raw && typeof raw === 'object' ? raw : {}, c = state.draft, set = {}, said = [], unit = isUnit(c);
  const n = (k, lo, hi, step, label) => { if (s[k] == null || !Number.isFinite(Number(s[k]))) return; const v = Math.min(hi, Math.max(lo, Math.round(Number(s[k]) / step) * step)); if (v !== num(c[k])) { set[k] = v; said.push(`${label} ${num(c[k])} → ${v}`); } };
  n('authority', 0, 12, 1, 'Authority'); if (unit) { n('attack', 0, 6000, 100, 'ATK'); n('defense', 0, 6000, 100, 'DEF'); } if (c.subtype === 'heavy') n('tributeCost', 1, 3, 1, 'Sacrifices');
  if (s.rarity != null && RARITY[num(s.rarity)] && num(s.rarity) !== num(c.rarity)) { set.rarity = num(s.rarity); said.push(`${RARITY[num(c.rarity) || 1].name} → ${RARITY[set.rarity].name}`); }
  if (Array.isArray(s.effects) && s.effects.length) {
    const kind = fxKind(c), fx = s.effects.slice(0, 6).filter((e) => e && typeof e === 'object').map((e) => [e, cleanFx(e, kind)]);
    if (fx.length && fx.every(([a, b]) => FX.do[b.do] && FX.when[b.when] && String(a.do) === String(b.do) && (!a.when || a.when === b.when || CARD_FX.includes(kind)))) {   // (one this card can't have, or that isn't a block at all: leave the effects as they are)
      const list = fx.map(([, b]) => b), text = fxText(list, kind, c);
      if (canon(list) !== canon((c.effects || []).map((e) => cleanFx(e, kind)))) { set.effects = list; set.autoText = true; set.effectText = text; said.push(`Effects: ${text.replace(/\n+/g, ' ')}`); }
    }
  }
  return { set, said };
}
async function askIdeas(clan, key, w, tallies, box, btn) {
  btn.disabled = true; box.textContent = 'Thinking… (this can take up to a minute)';
  const cards = [...w.values()].filter((c) => c.clan === clan && inDecks(c)), short = gaps(clan, w, tallies).slice(0, 5).map((g) => `- ${g.title}: ${g.why}`);
  try {
    const r = await ASST.sample.json(`You design cards for the trading card game below. Suggest four new cards for one clan: each fills a gap or makes one of its cards better together with it, none is a stronger copy of a card it has, and all four play differently.

${GAME_RULES}

CLAN: ${clanName(clan)}${CLAN_PLAY[clan] ? ' - ' + CLAN_PLAY[clan] : ''}
WHAT IT'S SHORT OF:
${short.join('\n') || '- nothing in particular'}
ITS CARDS:
${cards.map((c) => `- ${c.name} | ${kindName(c)} | ${c.authority} Authority ${statLine(c)} | ${c.effectText.replace(/\s+/g, ' ').slice(0, 150)}`).join('\n')}

Reply with only one JSON object: {"ideas": [4 of {"name": string, "type": "character"|"striver"|"heavy"|"hustle"|"ambush"|"lasting", "rarity": 1-5, "idea": string (one or two sentences: what it does and roughly what it costs, using the game's keywords), "why": string (one short sentence: what it adds, naming a card it goes with)}]}`, { cache: false });
    const list = listOf(r && r.ideas).filter((i) => i && i.name && i.idea).slice(0, 4); if (!list.length) throw { code: 'invalid_json' };
    OV.ideas.set(clan, list); showIdeas(box, key, list);
  } catch (e) { box.textContent = failed(e); }
  btn.disabled = false;
}
function showIdeas(box, key, list) {
  box.textContent = '';
  for (const i of list) {
    const type = ['character', 'striver', 'heavy', 'hustle', 'ambush', 'lasting'].includes(i.type) ? i.type : '', rarity = RARITY[num(i.rarity)] ? num(i.rarity) : 0;
    box.append(mk('div', { class: 'swap' }, mk('b', {}, words(i.name, 40)), mk('span', { class: 'meta' }, [type && type[0].toUpperCase() + type.slice(1), rarity && RARITY[rarity].name].filter(Boolean).join(' · ')), mk('p', {}, words(i.idea, 400)), mk('p', { class: 'note' }, words(i.why, 240)), button('Draft it', () => draft(key, { type, rarity, idea: `${words(i.name, 40)}: ${words(i.idea, 400)}` }))));
  }
}

// ── undo ────────────────────────────────────────────────────────────────────
// Each card's steps back, for as long as the page is open. A step is the whole card before a change; typing counts as
// one step until there's a pause.
const UNDO = { steps: new Map(), now: '', at: 0, quiet: false };
const MARKS = ['updatedAt', 'updatedBy', 'exportSig', 'exportedAt'];
const snap = (c) => { const o = { ...c }; for (const k of MARKS) delete o[k]; return JSON.stringify(o); };
const stepsOf = (id) => UNDO.steps.get(id) || UNDO.steps.set(id, { back: [], fwd: [] }).get(id);
/** A card was opened (or someone else changed it): start from what it is now. */
function opened(changedByOthers = false) {
  if (changedByOthers && state.sel) UNDO.steps.delete(state.sel);   // (a step back would take their changes with it)
  UNDO.now = state.draft ? snap(state.draft) : ''; UNDO.at = 0; undoButtons();
}
/** Called with every change that's going to be saved. */
function changed() {
  renderCheck(true);
  if (UNDO.quiet || !state.draft) return;
  const cur = snap(state.draft); if (cur === UNDO.now) return;
  const s = stepsOf(state.sel);
  if (Date.now() - UNDO.at > 900) { s.back.push(UNDO.now); if (s.back.length > 60) s.back.shift(); }
  s.fwd = []; UNDO.now = cur; UNDO.at = Date.now(); undoButtons();
}
function step(from, to) {
  if (!state.sel || !state.canWrite) return;
  const s = stepsOf(state.sel); if (!s[from].length) return;
  s[to].push(snap(state.draft));
  const was = JSON.parse(s[from].pop()), marks = Object.fromEntries(MARKS.filter((k) => k in state.draft).map((k) => [k, state.draft[k]]));
  state.draft = { ...was, ...marks }; UNDO.now = snap(state.draft); UNDO.at = 0;
  UNDO.quiet = true; fillClanSelects(); fillForm(state.draft); renderPreview(); renderList(); renderProgress(); queueSave(); UNDO.quiet = false;
  undoButtons(); renderCheck();
}
const undo = () => step('back', 'fwd'), redo = () => step('fwd', 'back');
function undoButtons() {
  const s = state.sel ? stepsOf(state.sel) : { back: [], fwd: [] };
  $('#btnUndo').disabled = !s.back.length || !state.canWrite; $('#btnRedo').disabled = !s.fwd.length || !state.canWrite;
}

// ── the list: only what matters now ─────────────────────────────────────────
const SHOW = { all: 'Every card', look: 'Needs a look', changed: 'Not in the game yet', noart: 'No artwork', striver: 'Strivers', brawler: 'Brawlers', heavy: 'Heavies', hustle: 'Hustles', ambush: 'Ambushes', lasting: 'Continuous and Equip', leader: 'Leaders', token: 'Tokens' };
/** Which cards the "Show" filter lets through: a function of a card's id (made once per list, as it may look at every card) */
function showing() {
  const f = $('#fShow') ? $('#fShow').value : 'all'; if (f === 'all' || !SHOW[f]) return () => true;
  if (f === 'noart') return (id) => !(getCard(id).art && getCard(id).art.id);
  if (f === 'changed') return (id) => { const c = getCard(id); return c.tag === 'done' && (editedSince(c) || behind(c)); };
  if (f === 'look') { const w = world(); return (id) => checks(id, w).some((o) => o.level === 'stop' || o.level === 'warn'); }
  return (id) => { const g = group(lite(getCard(id), id)); return f === 'lasting' ? !!LASTING[g] : g === f; };
}
/** The card at the two sizes a match shows it, drawn from the big one */
function sizes(from) {
  for (const cv of document.querySelectorAll('#sizes canvas')) {
    if (!cv.offsetParent) return;
    const k = Math.min(2, window.devicePixelRatio || 1), wide = Number(cv.dataset.w), w = Math.round(wide * k), h = Math.round((wide * from.height / from.width) * k);
    if (cv.width !== w) { cv.width = w; cv.height = h; }
    const x = cv.getContext('2d'); x.imageSmoothingQuality = 'high'; x.clearRect(0, 0, w, h); x.drawImage(from, 0, 0, w, h);
  }
}
/** The names behind "Export changes", under the menu's buttons */
function exportList(ids) {
  const box = $('#expList'); box.textContent = ''; box.hidden = !ids.length; if (!ids.length) return;
  const cards = ids.map(getCard), bad = cards.filter(takenBy);
  if (bad.length) box.append(mk('p', { class: 'clash-note' }, `${bad.map((c) => c.code).join(', ')}: a card from the other Forge has that number in the game. Change it first.`));
  box.append(mk('ul', {}, cards.slice(0, 8).map((c) => mk('li', {}, `${c.code} ${c.name}`, mk('small', {}, ((d) => (!d ? 'new' : d.length ? d.map((x) => x.label).join(', ') : 'picture or frame'))(changes(c)))))));
  if (cards.length > 8) box.append(mk('p', { class: 'note' }, `and ${cards.length - 8} more`));
  box.append(button('Copy the list of changes', () => navigator.clipboard.writeText(cards.map(changeLine).join('\n')).then(() => status('Copied the list of changes'), () => status('Copy was blocked.', true)), 'ghost', 'What changed on each card, for patch notes'));
}

// ── putting it on the page ──────────────────────────────────────────────────
function setPane(p) {
  $('.side').dataset.pane = p;
  for (const b of document.querySelectorAll('#seg button[data-pane]')) b.setAttribute('aria-selected', String(b.dataset.pane === p));
  if (phone.matches) setTab(p);
}
function tips() {   // one tooltip for everything that has a data-tip
  const tip = $('#tip'); let on = null;
  const show = (el) => {
    on = el; tip.textContent = el.dataset.tip; tip.hidden = false;
    const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect();
    tip.style.left = `${Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2))}px`; tip.style.top = `${r.top - t.height - 8 < 8 ? r.bottom + 8 : r.top - t.height - 8}px`;
  };
  const hide = () => { on = null; tip.hidden = true; };
  document.addEventListener('pointerover', (e) => { const el = e.target.closest && e.target.closest('[data-tip]'); if (el) { if (el !== on) show(el); } else if (on) hide(); });
  document.addEventListener('focusin', (e) => { const el = e.target.closest && e.target.closest('[data-tip]'); if (el) show(el); else if (on) hide(); });
  document.addEventListener('scroll', hide, true); document.addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
}
const typing = () => { const a = document.activeElement; return !!a && (/^(TEXTAREA|SELECT)$/.test(a.tagName) || (a.tagName === 'INPUT' && !/^(checkbox|range|button|color)$/.test(a.type))); };
const modalOpen = () => [...document.querySelectorAll('.modal')].some((m) => !m.hidden);
function init() {
  const show = $('#fShow'); for (const [k, v] of Object.entries(SHOW)) show.append(new Option(v, k)); show.addEventListener('change', renderList);
  for (const b of document.querySelectorAll('#seg button[data-pane]')) b.addEventListener('click', () => setPane(b.dataset.pane));
  $('#btnUndo').addEventListener('click', undo); $('#btnRedo').addEventListener('click', redo);
  $('#btnTest').addEventListener('click', testCard); $('#btnTestFx').addEventListener('click', () => { if (!TEST.on) testCard(); });
  $('#btnReview').addEventListener('click', askReview);
  $('#btnOverview').addEventListener('click', () => openOverview(state.filter.clan !== 'all' ? gameClan(state.filter.clan) : ''));
  $('#ovClose').addEventListener('click', closeOverview); $('#ovClan').addEventListener('change', (e) => { OV.clan = e.target.value; renderOverview(); });
  $('#overview').addEventListener('click', (e) => { if (e.target === $('#overview')) closeOverview(); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('#overview').hidden) { closeOverview(); return; }
    if (modalOpen()) return;
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !typing() && (k === 'z' || k === 'y')) { e.preventDefault(); if (k === 'y' || e.shiftKey) redo(); else undo(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey || typing()) return;
    if (k === '/') { e.preventDefault(); if (phone.matches) setTab('list'); $('#q').focus(); }
    else if ((k === 'arrowdown' || k === 'arrowup') && (document.activeElement === document.body || $('#cardList').contains(document.activeElement))) {
      const rows = [...document.querySelectorAll('#cardList .card-row')], at = rows.findIndex((r) => r.classList.contains('on')), next = rows[at + (k === 'arrowdown' ? 1 : -1)];
      if (!next) return;
      e.preventDefault(); next.click();
      const on = $('#cardList .card-row.on'); if (on) { on.scrollIntoView({ block: 'nearest' }); on.focus({ preventScroll: true }); }
    }
  });
  window.addEventListener('resize', () => sizes($('#preview')));
  tips(); loadGame();
}
/** Claude is there to ask (the page may not be allowed to, or it's a view without it). */
function withClaude() { $('#btnReview').hidden = false; $('#ckReviewSec').hidden = false; }
/** The game's tokens (a Skeleton...): id → name */
const gameTokens = () => Object.fromEntries([...GAME.cards.values()].filter((c) => c.token).map((c) => [c.id, c.name]));
/** The clan's cards as the assistant lists them: every one in the game, from both Forges */
const clanCards = (key) => [...world().values()].filter((c) => c.clan === gameClan(key)).map((c) => ({ ...c, tributeCost: c.tributes }));

return { init, renderCheck, opened, changed, behind, asInGame, sizes, showing, exportList, highest, takenBy, withClaude, clanCards, gameTokens, setPane, openOverview, _: { world, checks, changes, lite, peers, gaps, simOf, GAME } };
})();
