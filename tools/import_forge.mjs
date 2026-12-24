// Brings cards from the Card Forge into the game.
//
//   node tools/import_forge.mjs <alleyway-cards.zip | unzipped folder> [--skip-clan <clan>[,<clan>...]]
//
// --skip-clan leaves a clan's cards out (one still being made): they aren't added or changed, and the
// ones already in the game stay as they are, even with a full export.
//
// Takes the Forge's export download (card_catalog.json + cards/<id>.png) and:
//   1. writes shared/cards_forge.js (card rules data, merged into CARD_CATALOG),
//   2. copies the card images to assets/cards and godot/assets/cards,
//   3. regenerates godot/data/cards.json.
// A full export ("Export all Done") is the source of truth: cards not in it are removed here too.
// A changes-only export ("Export changes": export.json says { "changes": true }) is merged in: the
// cards in it are added or updated, and every other card stays as it is.
// There can be more than one Forge (each has its own artwork storage). A second Forge's export says which
// one it is (export.json "forge": "forge2"); its cards are tagged with it, and a full export replaces only
// that Forge's cards. A card ID another Forge already has is left out.
// Then commit, push, and on the server run:  node backend/scripts/sync_cards.mjs
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, copyFileSync, statSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const args = process.argv.slice(2);
const skipAt = args.indexOf('--skip-clan');
const SKIP = new Set(skipAt >= 0 ? String(args[skipAt + 1] || '').split(',').map(s => s.trim().toLowerCase()).filter(Boolean) : []);
const src = args.find((a, i) => !a.startsWith('--') && (skipAt < 0 || i !== skipAt + 1));
if (!src || !existsSync(src) || (skipAt >= 0 && !SKIP.size)) {
    console.error('usage: node tools/import_forge.mjs <alleyway-cards.zip | folder> [--skip-clan <clan>[,<clan>...]]');
    process.exit(2);
}

// ── 1. Unpack ────────────────────────────────────────────────────────────────
let dir = src;
if (statSync(src).isFile()) {
    dir = mkdtempSync(join(tmpdir(), 'forge-'));
    if (process.platform === 'win32') {
        const q = (p) => `'${p.replace(/'/g, "''")}'`;
        execFileSync('powershell', ['-NoProfile', '-Command',
            `Expand-Archive -LiteralPath ${q(src)} -DestinationPath ${q(dir)} -Force`]);
    } else {
        execFileSync('unzip', ['-q', src, '-d', dir]);          // Linux / macOS
    }
}
const catalogPath = findFile(dir, 'card_catalog.json');
if (!catalogPath) fail(`No card_catalog.json in ${src}. Use the Forge's "Export all" download.`);
const exported = JSON.parse(readFileSync(catalogPath, 'utf8'));
const artDir = join(dirname(catalogPath), 'cards');
const metaPath = join(dirname(catalogPath), 'export.json');
const meta = existsSync(metaPath) ? JSON.parse(readFileSync(metaPath, 'utf8')) : {};
const changesOnly = meta.changes === true;
// Two Forge cards with the same card number land in one catalog entry and one picture: the export then
// holds fewer cards than it says, and importing it would put one card over the other
if (Number(meta.cards) > Object.keys(exported).length) {
    fail(`The export says ${meta.cards} cards but holds ${Object.keys(exported).length}: two or more cards share a card number. ` +
        'Give each card in the Forge its own number (Card number), export again and import that.');
}
const FORGE = String(meta.forge || '');   // '' = the first Forge
const forgeOf = (c) => String(c.forge || '');

// ── 2. Clean up each card ────────────────────────────────────────────────────
const TYPES = ['gang_member', 'leader', 'hustle', 'ambush'];
const cards = {};
const warnings = [];
const skipped = [];
const inSkipped = (c) => SKIP.has(String(c.clanTag || c.clan || '').toLowerCase());
for (const [key, raw] of Object.entries(exported)) {
    const id = String(raw.id || key).trim();
    if (inSkipped(raw)) {
        skipped.push(id);
        continue;
    }
    if (!/^[a-z0-9_]+$/.test(id)) {
        warnings.push(`"${raw.name}": game ID "${id}" should be lower-case letters, digits and _ only; skipped.`);
        continue;
    }
    if (!TYPES.includes(raw.cardType)) warnings.push(`${id}: unknown card type "${raw.cardType}".`);
    const unit = raw.cardType === 'gang_member' || raw.cardType === 'leader';
    const c = {
        id,
        name: String(raw.name || id),
        clan: String(raw.clan || raw.clanTag || 'nebula'),
        cardType: raw.cardType,
        authority: int(raw.authority),
        tributeCost: int(raw.tributeCost),
        rarity: Math.min(5, Math.max(1, int(raw.rarity) || 1)),
        clanTag: String(raw.clanTag || raw.clan || ''),
        effectKey: raw.effectKey || '',
        art_url: id,
        code: raw.code || '',
        flavourText: raw.flavourText || '',
        effectText: raw.effectText || '',
        effects: Array.isArray(raw.effects) ? raw.effects.map(cleanEffect) : [],
    };
    // The clan's name and colour as set in the Forge (shown by the game's screens; shared/clans.js)
    if (raw.clanName) c.clanName = String(raw.clanName);
    if (/^#[0-9a-f]{6}$/i.test(String(raw.clanColor || ''))) c.clanColor = String(raw.clanColor);
    if (unit) {
        c.attack = int(raw.attack);
        c.defense = int(raw.defense);
        c.level = int(raw.level) || 1;
        c.subtype = raw.subtype || 'brawler';
        c.promotesTo = raw.promotesTo || null;
    }
    // Class rules: only Strivers have levels and promote; a Heavy costs one sacrifice
    if (raw.cardType === 'gang_member') {
        if (!['striver', 'brawler', 'heavy'].includes(c.subtype)) {
            warnings.push(`${id}: unknown role "${c.subtype}"; treated as a Brawler.`);
            c.subtype = 'brawler';
        }
        if (c.subtype !== 'striver' && (c.level !== 1 || c.promotesTo)) {
            warnings.push(`${id}: ${c.subtype}s are standalone, so its level was set to 1 and "promotes to" cleared.`);
            c.level = 1;
            c.promotesTo = null;
        }
        // A Heavy sacrifices 1-3 of your characters (the Forge's "Sacrifices"; blank: 1)
        c.tributeCost = c.subtype === 'heavy' ? Math.min(3, Math.max(1, int(raw.tributeCost) || 1)) : 0;
    }
    if (raw.cardType === 'leader' && raw.awakenCondition) c.awakenCondition = raw.awakenCondition;
    if (raw.cardType === 'leader' && raw.influence != null) c.influence = int(raw.influence);   // Influence while Dormant
    if (raw.cardType === 'ambush' && raw.ambushClan) c.ambushClan = String(raw.ambushClan);   // springs only for this clan
    // Continuous (stays in the back row) / Equip (a Hustle attached to a character: equip_to ally | enemy)
    if ((raw.cardType === 'hustle' && ['continuous', 'equip'].includes(raw.subtype)) || (raw.cardType === 'ambush' && raw.subtype === 'continuous')) {
        c.subtype = raw.subtype;
        if (raw.subtype === 'equip' && raw.equip_to === 'enemy') c.equip_to = 'enemy';
    }
    // A token: made only by effects in a duel (never in packs, decks or the Card Library)
    if (unit && raw.varStats) c.varStats = true;   // ("?" ATK and DEF: its effects give it them)
    if (raw.cardType === 'gang_member' && raw.token) {
        c.token = true;
        // Its artworks: <id>.png and <id>_v2.png ... (each token in a match shows one)
        if (int(raw.artVariants) > 1) c.artVariants = Math.min(12, int(raw.artVariants));
    }
    // Its own animated art (the Forge's "Art animation": card.gdshader art_anim, UI.art_anim_fx)
    if (raw.artFx && typeof raw.artFx === 'object' && ART_ANIM_KINDS.includes(String(raw.artFx.kind))) c.artFx = cleanArtFx(raw.artFx);
    if (FORGE) c.forge = FORGE;
    cards[id] = c;
}
// A changes-only export updates these cards and keeps all the others
const before = await currentForgeCards();
for (const id of Object.keys(cards)) {
    if (before[id] && forgeOf(before[id]) !== FORGE) {
        warnings.push(`${id}: already made in ${forgeOf(before[id]) || 'the first Forge'}, so this one was left out. Give it another number.`);
        delete cards[id];
    }
}
const incoming = Object.keys(cards);
// A card's art animation: the Forge's when it sets one, else the one it already has in the game (every
// card has one: most were chosen from their art, see docs/CARD_PIPELINE.md "Art animation")
for (const [id, c] of Object.entries(cards)) if (!c.artFx && before[id]?.artFx && !c.token) c.artFx = before[id].artFx;
const keep = changesOnly ? before : Object.fromEntries(Object.entries(before).filter(([, c]) => inSkipped(c) || forgeOf(c) !== FORGE));
const all = { ...keep, ...cards };
for (const c of Object.values(all)) {
    if (c.promotesTo && !all[c.promotesTo]) warnings.push(`${c.id}: promotes to "${c.promotesTo}", which isn't in the game or the export.`);
    const next = all[c.promotesTo];
    if (next && next.subtype !== 'striver') warnings.push(`${c.id}: promotes to "${next.id}", which isn't a Striver.`);
    if (!existsSync(join(artDir, `${c.id}.png`)) && !existsSync(join(ROOT, 'assets/cards', `${c.id}.png`))) warnings.push(`${c.id}: no card image.`);
}

// ── 3. Write the data, copy the art, regenerate Godot's data ────────────────
writeFileSync(join(ROOT, 'shared/cards_forge.js'),
    `/**\n * Cards made in the Card Forge. Generated by tools/import_forge.mjs; don't edit by hand.\n` +
    ` * Merged on top of CARD_CATALOG in shared/cards.js (same id = the Forge version wins).\n */\n\n` +
    `export const FORGE_CARDS = ${JSON.stringify(all, null, 4)};\n`);

let copied = 0;
for (const target of ['assets/cards', 'godot/assets/cards']) {
    const to = join(ROOT, target);
    if (!existsSync(to)) mkdirSync(to, { recursive: true });
    for (const c of Object.values(cards)) {
        const names = [c.id, ...Array.from({ length: Math.max(0, (c.artVariants || 1) - 1) }, (_, i) => `${c.id}_v${i + 2}`)];
        for (const name of names) {
            const from = join(artDir, `${name}.png`);
            if (existsSync(from)) {
                copyFileSync(from, join(to, `${name}.png`));
                if (target === 'assets/cards') copied++;
            }
        }
    }
}
execFileSync(process.execPath, [join(ROOT, 'godot/tools/export_cards.mjs')], { stdio: 'inherit' });
execFileSync(process.execPath, [join(ROOT, 'tools/make_starters.mjs')], { stdio: 'inherit' });

const added = incoming.filter(id => !before[id]);
const updated = incoming.filter(id => before[id] && JSON.stringify(before[id]) !== JSON.stringify(cards[id]));
const removed = Object.keys(before).filter(id => !all[id]);
console.log(`\n${FORGE ? `[${FORGE}] ` : ''}${changesOnly ? 'Changes only: ' : ''}imported ${incoming.length} Forge cards (${added.length} new, ${updated.length} changed, ${removed.length} removed), ${copied} images; ${Object.keys(all).length} Forge cards in the game.`);
if (updated.length) console.log(`  changed: ${updated.join(', ')}`);
if (added.length) console.log(`  new: ${added.join(', ')}`);
if (removed.length) console.log(`  removed: ${removed.join(', ')} (their image files are left in place)`);
if (skipped.length) console.log(`  left out (--skip-clan ${[...SKIP].join(',')}): ${skipped.length} cards`);
for (const w of warnings) console.log(`  ! ${w}`);
if (added.length || updated.length) console.log('\nAnimated cards: tools/live_art/make_layers.py makes the new and changed ones\' living art (docs/CARD_PIPELINE.md, "Living art"; it needs a game update).');
console.log(`\nNext: commit and push, then on the server:\n  git pull && node backend/scripts/sync_cards.mjs && sudo systemctl restart alleyway-backend`);

// ── helpers ──────────────────────────────────────────────────────────────────
function int(v) { return Math.trunc(Number(v ?? 0)) || 0; }

const ART_ANIM_KINDS = ['water', 'heat', 'sway', 'drift', 'fire', 'neon', 'energy', 'storm', 'fog', 'stars', 'wisps', 'glitch'];
const ART_ANIM_PARTS = ['embers', 'ash', 'snow', 'rain', 'bubbles', 'motes'];
const HEX = /^#[0-9a-f]{6}$/i;
const num = (v, lo, hi, d) => { const n = Number(v); return Number.isFinite(n) ? Math.round(Math.min(hi, Math.max(lo, n)) * 100) / 100 : d; };
function cleanArtFx(a) {
    const out = { kind: String(a.kind), amp: num(a.amp, 0.1, 3, 1), speed: num(a.speed, 0.1, 3, 1) };
    if (a.mask === 'glow') out.mask = 'glow';
    else if (a.mask === 'colour' && HEX.test(String(a.key || ''))) { out.mask = 'colour'; out.key = String(a.key).toLowerCase(); out.tol = num(a.tol, 0.02, 1, 0.25); }
    if (num(a.sparks, 0, 1, 0) > 0) { out.sparks = num(a.sparks, 0, 1, 0); if (HEX.test(String(a.spark || ''))) out.spark = String(a.spark).toLowerCase(); }
    if (HEX.test(String(a.tint || ''))) out.tint = String(a.tint).toLowerCase();   // (the light the effect adds)
    if (ART_ANIM_PARTS.includes(String(a.parts)) && num(a.partsAmt, 0, 1, 0.5) > 0) {   // particles over the picture
        out.parts = String(a.parts); out.partsAmt = num(a.partsAmt, 0, 1, 0.5);
        if (HEX.test(String(a.partsColor || ''))) out.partsColor = String(a.partsColor).toLowerCase();
    }
    return out;
}

function cleanEffect(e) {
    const out = {};
    // (cost: an Activate ability's cost; per: "for each"; token: the token card's id; label: a
    // "choose one" option's text; from: "foe" = revive from the opponent's Gutter, and PLUNDER's
    // hand / deck / gutter / field; cost "exile_self": a Gutter ability that EXILES the card itself;
    // position: "def" = revive / call puts the character in DEF; to: "self" = damage hits the card's own player)
    // (luck: coin / die; if_luck: follows the last flip or roll)
    for (const k of ['when', 'do', 'target', 'until', 'clan', 'kind', 'if', 'role', 'name', 'cost', 'per', 'per_clan', 'per_kind', 'token', 'label', 'luck', 'if_luck', 'only', 'from', 'position', 'to']) if (e[k] != null && e[k] !== '') out[k] = String(e[k]);
    // (luck_on: the die roll needed; discard_n: what Loot discards, 0 = none)
    for (const k of ['atk', 'def', 'amount', 'n', 'times', 'max_auth', 'level', 'cost_n', 'per_max', 'luck_on', 'discard_n', 'count']) if (e[k] != null && e[k] !== '') out[k] = int(e[k]);
    if (e.once) out.once = true;
    if (e.or) out.or = true;   // "choose one": this effect or the next
    if (e.if_done) out.if_done = true;   // "If you do, ...": only if the effect before did something
    if (e.choose) out.choose = true;   // search / recover / revive: the player picks the card
    if (e.reveal) out.reveal = true;
    if (e.negate) out.negate = true;   // an Ambush's effect: ... and negate the attack (the attack stops)   // search: every player sees what it found (otherwise only its owner)
    for (const k of ['if_clan', 'when_clan']) if (e[k] != null) out[k] = String(e[k]);   // ("" = any clan, so kept)
    if (Array.isArray(e.statuses) && e.statuses.length) out.statuses = e.statuses.map(String);   // immune: only these
    return out;
}

function findFile(base, name) {
    for (const entry of readdirSync(base, { withFileTypes: true })) {
        const p = join(base, entry.name);
        if (entry.isFile() && entry.name === name) return p;
        if (entry.isDirectory()) {
            const found = findFile(p, name);
            if (found) return found;
        }
    }
    return null;
}

async function currentForgeCards() {
    try {
        const mod = await import(pathToFileURL(join(ROOT, 'shared/cards_forge.js')).href + `?t=${Date.now()}`);
        return mod.FORGE_CARDS || {};
    } catch {
        return {};
    }
}

function fail(msg) {
    console.error(msg);
    process.exit(1);
}
