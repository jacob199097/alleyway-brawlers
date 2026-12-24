// Writes godot/data/starters.json: every clan's starter deck (shared/clans.js), for the game when it has no server to
// ask (nearby play: godot/scripts/near/near_decks.gd). Run by tools/import_forge.mjs after new cards; run it yourself
// after changing a starter:
//   node tools/make_starters.mjs           write it
//   node tools/make_starters.mjs --check   fail if it's out of date (the tests)
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { pickableClans, starterRecipe } from '../shared/clans.js';

const FILE = new URL('../godot/data/starters.json', import.meta.url);
const out = {};
for (const { id } of pickableClans()) {
    const { leader, deck, hideout } = starterRecipe(id);
    out[id] = { leader, deck, hideout };
}
const text = `{\n${Object.entries(out).map(([id, s]) => `    ${JSON.stringify(id)}: ${JSON.stringify(s)}`).join(',\n')}\n}\n`;
if (process.argv.includes('--check')) {
    if (!existsSync(FILE) || readFileSync(FILE, 'utf8').replace(/\r\n/g, '\n') !== text) {
        console.error('godot/data/starters.json is out of date: run node tools/make_starters.mjs');
        process.exit(1);
    }
    console.log(`Starter decks up to date (${Object.keys(out).length} clans)`);
} else {
    writeFileSync(FILE, text);
    console.log(`Wrote ${Object.keys(out).length} starter decks to godot/data/starters.json`);
}
