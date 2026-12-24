// The still arenas' living lights (phones, "3D Arenas" off): where render_arena.py found the flames and lamps in each still
// picture goes into godot/data/arenas.json "fx", in place of whatever was placed by hand. Weather, fog, dust and the like stay.
//   node tools/arena_spots.mjs <folder with <arena>_spots.json> [arena ...]
import { existsSync, readFileSync, writeFileSync } from "node:fs";

const FILE = new URL("../godot/data/arenas.json", import.meta.url);
// (what isn't tied to one thing in the picture)
const FREE = ["fog", "rain", "snow", "sand", "leaves", "motes", "dust", "embers", "bats", "bubbles", "lightning", "ripples", "koi", "heat", "shooting", "cracks"];
const [folder, ...only] = process.argv.slice(2);
if (!folder) throw new Error("node tools/arena_spots.mjs <folder> [arena ...]");

const rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const near = (a, b) => rgb(a).reduce((s, v, i) => s + Math.abs(v - rgb(b)[i]), 0) < 90;

/** The brightest first, none on top of another, the like-coloured together. */
function groups(list, apart, most) {
  const taken = [], out = [];
  for (const p of [...list].sort((a, b) => b[2] - a[2])) {
    if (taken.length >= most) break;
    if (taken.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < apart)) continue;
    taken.push(p);
    const g = out.find((g) => near(g.color, p[3]));
    if (g) g.points.push(p);
    else out.push({ color: p[3], points: [p] });
  }
  return out;
}

const line = (e) => "            " + JSON.stringify(e).replace(/([:,])(?=[^\s])/g, "$1 ").replace(/"(#[0-9a-f]{6})"/g, '"$1"');

let text = readFileSync(FILE, "utf8");
const eol = text.includes("\r\n") ? "\r\n" : "\n";
for (const a of JSON.parse(text)) {
  const f = `${folder}/${a.id}_spots.json`;
  if ((only.length && !only.includes(a.id)) || !existsSync(f)) continue;
  const { flames, lamps } = JSON.parse(readFileSync(f, "utf8"));
  const fx = (a.fx || []).filter((e) => FREE.includes(e.kind)).map((e) => line(e));
  const lit = [];
  for (const g of groups(flames, 40, 14))
    lit.push(line({ kind: "flame", r: 80, color: g.color, strength: 0.4, points: g.points.map((p) => [p[0], p[1], Math.round(Math.min(2, Math.max(0.6, p[2] / 70)) * 10) / 10]) }));
  const dark = lamps.filter((l) => !flames.some((p) => Math.hypot(p[0] - l[0], p[1] - l[1]) < 60));
  for (const g of groups(dark, 90, 12))
    lit.push(line({ kind: "glow", mode: "breathe", r: 120, strength: 0.18, color: g.color, points: g.points.map((p) => [p[0], p[1]]) }));
  const at = text.indexOf(`{"id": "${a.id}"`), from = text.indexOf('"fx": [', at), to = text.indexOf("]}", text.indexOf(eol + "        ]", from));
  if (at < 0 || from < 0 || to < 0) throw new Error(`${a.id}: no fx list found`);
  text = text.slice(0, from) + '"fx": [' + eol + [...lit, ...fx].join("," + eol) + eol + "        " + text.slice(to);
  console.log(a.id, lit.length, "lights,", fx.length, "kept,", (a.fx || []).length - fx.length, "gone");
}
JSON.parse(text);
writeFileSync(FILE, text);
