// Where the arenas' animals can go (godot/scripts/duel/arena_critters.gd), from what tools/blender/critter_ground.py found:
//   node tools/make_critter_ground.mjs <its folder>
// godot/data/critter_ground.json, a line an arena (and one for each of its seasons): {at, many, big, map}. map: a byte a square, squeezed (zlib) and in
// base64: 0 there's nothing to stand on, else 1 + twice how high it is (in 4 cm) + 1 if the camera sees it. What's there already and isn't in the folder stays.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';

const UP = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
const from = process.argv[2];
const to = path.join(import.meta.dirname, '..', 'godot', 'data', 'critter_ground.json');
const all = fs.existsSync(to) ? JSON.parse(fs.readFileSync(to, 'utf8')) : {};
for (const f of fs.readdirSync(from).filter((n) => n.endsWith('.json'))) {
  const g = JSON.parse(fs.readFileSync(path.join(from, f), 'utf8'));
  const map = Buffer.alloc(g.many[0] * g.many[1]);
  g.rows.forEach((row, j) => [...row].forEach((c, i) => {
    if (c !== ' ') map[j * g.many[0] + i] = 1 + 2 * UP.indexOf(c) + (g.seen[j][i] === '1' ? 1 : 0);
  }));
  all[path.basename(f, '.json')] = { at: g.at, many: g.many, big: g.big, map: zlib.deflateSync(map, { level: 9 }).toString('base64') };
}
const lines = Object.keys(all).sort().map((k) => `  ${JSON.stringify(k)}: ${JSON.stringify(all[k])}`);
fs.writeFileSync(to, `{\n${lines.join(',\n')}\n}\n`);
console.log(`${lines.length} arenas, ${Math.round(fs.statSync(to).size / 1024)} KB`);
