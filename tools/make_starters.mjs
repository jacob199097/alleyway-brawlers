// Writes godot/data/starters.json: every clan's starter deck (shared/clans.js), for the game when it has no server to
// ask (nearby play: godot/scripts/near/near_decks.gd), and how each clan plays (GUIDES there; godot/scripts/ui/clan_guide.gd). Run by tools/import_forge.mjs after new cards; run it yourself
// after changing a starter. Also puts its fingerprint in shared/starters_given.json, by which the server knows a starter nobody
// has changed (backend/economy/starters.js brings those up to date by itself):
//   node tools/make_starters.mjs           write it
//   node tools/make_starters.mjs --check   fail if it's out of date (the tests)
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { CARD_CATALOG } from '../shared/cards.js';
import { clanBlurb, clanGuide, pickableClans, starterRecipe } from '../shared/clans.js';
import { deckMark, readGiven, GIVEN_FILE } from '../shared/startersGiven.js';

const FILE = new URL('../godot/data/starters.json', import.meta.url);
const out = {}, given = readGiven(), added = [], unsaid = [];
for (const { id } of pickableClans()) {
    const { leader, deck, hideout } = starterRecipe(id);
    const guide = clanGuide(id), blurb = clanBlurb(id);
    out[id] = { leader, deck, hideout, ...(blurb && { blurb }), ...(guide && { guide }) };
    for (const c of Object.values(CARD_CATALOG)) {
        if (c.cardType === 'leader' && c.clan === id && !c.token && !guide?.leaders[c.id]) unsaid.push(`${c.name} (${c.id})`);
    }
    const mark = deckMark(deck);
    if (!(given[id] ??= []).includes(mark)) { given[id].push(mark); added.push(id); }
}
const text = `{\n${Object.entries(out).map(([id, s]) => `    ${JSON.stringify(id)}: ${JSON.stringify(s)}`).join(',\n')}\n}\n`;
if (process.argv.includes('--check')) {
    if (!existsSync(FILE) || readFileSync(FILE, 'utf8').replace(/\r\n/g, '\n') !== text) {
        console.error('godot/data/starters.json is out of date: run node tools/make_starters.mjs');
        process.exit(1);
    }
    if (added.length) {
        console.error(`shared/starters_given.json doesn't have today's starter of ${added.join(', ')}: run node tools/make_starters.mjs`);
        process.exit(1);
    }
    if (unsaid.length) {
        console.error(`No line yet on how they lead: ${unsaid.join(', ')} (GUIDES in shared/clans.js)`);
        process.exit(1);
    }
    console.log(`Starter decks up to date (${Object.keys(out).length} clans)`);
} else {
    writeFileSync(FILE, text);
    writeFileSync(GIVEN_FILE, `{\n${Object.entries(given).map(([id, m]) => `    ${JSON.stringify(id)}: ${JSON.stringify(m)}`).join(',\n')}\n}\n`);
    if (added.length) console.log(`New starters: ${added.join(', ')}`);
    if (unsaid.length) console.log(`Say how they lead (GUIDES in shared/clans.js): ${unsaid.join(', ')}`);
    console.log(`Wrote ${Object.keys(out).length} starter decks to godot/data/starters.json`);
}
