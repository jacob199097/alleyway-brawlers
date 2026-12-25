// Builds the two Card Forge pages (claude.ai artifacts), ready to publish: the page itself (tools/forge), the game's
// rules (engine.js, for "Test this card") and the game's cards with how each does in CPU games (game_cards.json, which
// the Forge checks a card against: its cost and stats, its number, what changed since it was exported).
//
//   node tools/build_forge.mjs <out folder> [--games 48000] [--counts counts.json]
//
// Writes <out>/one and <out>/two: the same files but for the name. --counts keeps the CPU games' counts in a file and
// uses them again when it's there (they take a minute or two). Publish each folder to its own artifact, over the live
// version: the addresses are in docs/CARD_PIPELINE.md ("The Forge's pages").
import { execFileSync, spawn } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { cpus, tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { CARD_CATALOG } from '../shared/cards.js';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const opt = (name, fallback) => {
    const i = args.indexOf(`--${name}`);
    return i >= 0 && args[i + 1] !== undefined ? args[i + 1] : fallback;
};
const out = args[0];
if (!out || out.startsWith('--')) {
    console.error('usage: node tools/build_forge.mjs <out folder> [--games 48000] [--counts counts.json]');
    process.exit(2);
}
const GAMES = Number(opt('games', 48000));
const COUNTS = opt('counts', '');

// ── CPU games: several balance reports at once, their counts added up ────────
async function play() {
    if (COUNTS && existsSync(COUNTS)) return JSON.parse(readFileSync(COUNTS, 'utf8'));
    const parts = Math.max(1, Math.min(8, cpus().length - 2)), dir = mkdtempSync(join(tmpdir(), 'forge-'));
    console.log(`Playing ${GAMES} CPU games...`);
    const files = await Promise.all(Array.from({ length: parts }, (_, i) => new Promise((done, fail) => {
        const file = join(dir, `${i}.json`);
        const p = spawn(process.execPath, [join(ROOT, 'tools/balance.mjs'), '--games', String(Math.ceil(GAMES / parts)), '--seed', String(1000 + i), '--json', file], { stdio: 'ignore' });
        p.on('error', fail);
        p.on('exit', (code) => (code ? fail(new Error(`balance.mjs stopped (${code})`)) : done(file)));
    })));
    const total = files.map((f) => JSON.parse(readFileSync(f, 'utf8'))).reduce(addUp);
    rmSync(dir, { recursive: true });
    if (COUNTS) writeFileSync(COUNTS, JSON.stringify(total));
    return total;
}
/** Two reports' counts as one: numbers added, whatever they're filed under. */
function addUp(a, b) {
    for (const [k, v] of Object.entries(b)) {
        if (typeof v === 'number') a[k] = (a[k] || 0) + v;
        else if (v && typeof v === 'object') a[k] = addUp(a[k] || {}, v);
    }
    return a;
}

// ── The game's cards, one to a line ──────────────────────────────────────────
function cardsFile(sim) {
    const { games, turns, firstWins, clans, pairs } = sim;
    const head = {
        about: "The game's cards, and how each does in CPU games. Made by tools/build_forge.mjs: don't edit by hand.",
        version: JSON.parse(readFileSync(join(ROOT, 'shared/game_version.json'), 'utf8')).latest,
        made: new Date().toISOString().slice(0, 10), at: new Date().toISOString(), games, turns, firstWins, clans, pairs,
    };
    const rows = Object.values(CARD_CATALOG).map((card) => {
        const { artFx, art_url, clanTag, clanColor, ...c } = card;   // (the Forge has its own)
        const s = sim.cards[c.id], f = sim.forms[c.id], l = sim.leaders[c.id];
        // drawn: games, wins, played in · not drawn: games, wins
        if (s) c.sim = [s.drawn, s.drawnWin, s.played, s.deck - s.drawn, s.deckWin - s.drawnWin];
        if (f && (c.token || Number(c.level) > 1)) c.form = [f.games, f.wins];                          // a promoted form or token: games it took the field in, wins
        if (l) c.lead = [l.games, l.wins, l.awake || 0];            // a leader: games, wins, games it Awakened in
        return c;
    });
    return `[\n${[head, ...rows].map((r) => JSON.stringify(r)).join(',\n')}\n]\n`;
}

const sim = await play();
const page = readFileSync(join(ROOT, 'tools/forge/index.html'), 'utf8').replace(/\r\n/g, '\n');
const cards = cardsFile(sim);
for (const [dir, title, name] of [['one', 'Alleyway Card Forge', 'Card Forge'], ['two', 'Alleyway Card Forge 2', 'Card Forge 2']]) {
    const to = join(out, dir);
    mkdirSync(to, { recursive: true });
    const named = page.replace(/<title>[^<]*<\/title>/, `<title>${title}</title>`).replace(/(<h1 id="forgeName">)[^<]*/, `$1${name}`);
    writeFileSync(join(to, 'index.html'), named);
    writeFileSync(join(to, 'forge_tools.js'), readFileSync(join(ROOT, 'tools/forge/forge_tools.js'), 'utf8').replace(/\r\n/g, '\n'));
    writeFileSync(join(to, 'game_cards.json'), cards);
    if (dir === 'one') execFileSync(process.execPath, [join(ROOT, 'tools/build_engine_bundle.mjs'), join(to, 'engine.js')], { stdio: 'inherit' });
    else copyFileSync(join(out, 'one', 'engine.js'), join(to, 'engine.js'));
}
console.log(`${Object.keys(CARD_CATALOG).length} cards, ${sim.games} CPU games → ${join(out, 'one')} and ${join(out, 'two')}`);
