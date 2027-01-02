// The Card Forge and the way out of it: every setting its page can put on an effect is kept by the import, the game's
// cards still have the settings their text talks about, the page tests cards by the game's rules, and its scripts read as JavaScript.
//   node tools/forge/forge.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import { cleanEffect, lostSettings } from './clean_effect.mjs';
import { CARD_CATALOG } from '../../shared/cards.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const page = readFileSync(join(HERE, 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const tools = readFileSync(join(HERE, 'forge_tools.js'), 'utf8');

// 1. Everything the page's cleanFx writes on an effect comes through the import
const from = page.indexOf('function cleanFx(e, kind'), to = page.indexOf('\nfunction clanWord(', from);
assert.ok(from > 0 && to > from, 'the page has cleanFx');
const src = page.slice(from, to), written = new Set([...src.matchAll(/\bout\.(\w+)\s*=[^=]/g)].map((m) => m[1]));
for (const m of src.matchAll(/for \(const k of \[([^\]]+)\]/g)) for (const k of m[1].matchAll(/'(\w+)'/g)) written.add(k[1]);
assert.ok(written.size > 30, `cleanFx's settings were found (${written.size})`);
const samples = { statuses: ['burn'] }, all = Object.fromEntries([...written].map((k) => [k, samples[k] ?? 3]));
assert.deepEqual(lostSettings(all), [], 'settings lost on the way into the game');
assert.deepEqual(lostSettings({ ...all, a_new_one: 1 }), ['a_new_one'], 'an unknown setting is noticed');

// 2. A card whose text says ECHO, COMBO ×3 or "After your opponent has taken N BURN damage" does it
for (const c of Object.values(CARD_CATALOG)) {
    const text = c.effectText || '', fx = c.effects || [];
    if (/\bECHO\b/.test(text)) assert.ok(fx.some((e) => e.echo), `${c.code} ${c.name}: its text says ECHO`);
    if (/COMBO ×3/.test(text)) assert.ok(fx.some((e) => Number(e.combo_n) === 3), `${c.code} ${c.name}: its text says COMBO ×3`);
    if (/\bRESCUE/.test(text)) assert.ok(fx.some((e) => ['rescue', 'dormant_rescue'].includes(e.when) || e.per === 'rescues' || e.if === 'rescued_ge') || c.awakenCondition?.rescues, `${c.code} ${c.name}: its text says RESCUE`);
    const burned = /has taken (\d+) BURN damage/.exec(text);
    if (burned) assert.ok(fx.some((e) => e.total === Number(burned[1])), `${c.code} ${c.name}: its text says after ${burned[1]} BURN damage`);
    for (const e of fx) assert.deepEqual(cleanEffect(e), e, `${c.code} ${c.name}: its effects are as the import writes them`);
}

// ... and no card has a keyword the game still keeps out of its lists (COMING in keywords.gd)
const coming = [.../const COMING := \[(.*)\]/.exec(readFileSync(join(HERE, '../../godot/scripts/keywords.gd'), 'utf8'))[1].matchAll(/"([^"]+)"/g)].map((m) => m[1]);
for (const c of Object.values(CARD_CATALOG)) for (const k of coming) assert.ok(!new RegExp(`\\b${k}`).test(c.effectText || ''), `${c.code} ${c.name} has ${k}: take it out of COMING in godot/scripts/keywords.gd`);

// 3. The page plays the game's own cards by the same rules: what build_forge.mjs leaves out of them, the rules never read
//    (but for clanTag, always the clan, which the page puts back as it reads them)
const left = /const \{ ([^}]*), \.\.\.c \} = card;/.exec(readFileSync(join(HERE, '../build_forge.mjs'), 'utf8'))[1].split(',').map((s) => s.trim());
const rules = ['DuelState', 'DuelAI'].map((f) => readFileSync(join(HERE, `../../shared/duel/${f}.js`), 'utf8')).join('\n');
assert.deepEqual(left.filter((k) => new RegExp(`\\b${k}\\b`).test(rules)), ['clanTag'], 'left out of game_cards.json, but the rules read it');
assert.ok(tools.includes('{ ...c, clanTag: c.clan }') && Object.values(CARD_CATALOG).every((c) => c.clanTag === c.clan), 'clanTag is put back, and is the clan');

// 4. Every trigger that counts ("after 3 attacks") has words for its box in the editor
const counts = /function timesFor\(e\) \{[\s\S]*?return \[([^\]]+)\]\.includes\(e\.when\)/.exec(page)[1].match(/\w+/g), words = /const what = \{([\s\S]*?)\}\[e\.when\]/.exec(page)[1];
for (const w of counts) assert.ok(new RegExp(`\\b${w}: \\['`).test(words), `the editor has words for how many times "${w}"`);

// 5. The page's scripts
new vm.Script(tools, { filename: 'forge_tools.js' });
const inline = [...page.matchAll(/<script>\n([\s\S]*?)<\/script>/g)].map((m) => m[1]);
assert.ok(inline.length >= 1, 'the page has its script');
for (const s of inline) new vm.Script(s, { filename: 'index.html' });
console.log(`Forge: ${written.size} effect settings reach the game; ${Object.keys(CARD_CATALOG).length} cards agree with their text.`);
