// The turf map as a still picture (phones, "3D Arenas" off, Story Mode's city): where its districts and streets are in the
// picture tools/blender/render_turf.py made goes into godot/data/turf_city.json, and what lives in it (fog, glows, ripples).
//   node tools/turf_places.mjs <folder with turf_places.json>
import { readFileSync, writeFileSync } from "node:fs";

const FILE = new URL("../godot/data/turf_city.json", import.meta.url);
const folder = process.argv[2];
if (!folder) throw new Error("node tools/turf_places.mjs <folder>");
const { anchors, middles, streets } = JSON.parse(readFileSync(`${folder}/turf_places.json`, "utf8"));

const LOWEST = 684;        // (a marker any lower would be under the panel along the bottom of the map)

/** What goes on in a district: x, y its middle in the picture, r how far out it goes there. */
const LIVES = {
  graveyard: (x, y, r) => [{ kind: "fog", rect: [x - r, y - r * 0.7, r * 2, r * 1.3], color: "#8a9aff", density: 0.4, drift: [0.02, 0.006] }],
  crypt: (x, y, r) => [{ kind: "fog", rect: [x - r, y - r * 0.6, r * 2, r * 1.2], color: "#b050ff", density: 0.3, drift: [-0.015, 0.005] }],
  mirror: (x, y, r) => [{ kind: "glow", mode: "pulse", speed: 0.9, r: r * 1.2, strength: 0.4, color: "#c050ff", points: [[x, y - r * 0.2]] }],
  casino: (x, y, r) => [{ kind: "glow", mode: "flame", r: r * 1.1, color: "#ffb547", strength: 0.35, points: [[x, y - r * 0.4]] }],
  alley: (x, y, r) => [{ kind: "glow", mode: "blink", speed: 1.4, r: r * 0.4, strength: 0.5, color: "#ff4df0", points: [[x - r * 0.4, y - r * 0.2], [x + r * 0.4, y]] }],
  lab: (x, y, r) => [{ kind: "glow", mode: "breathe", speed: 0.8, r: r * 0.6, strength: 0.45, color: "#7dff5a", points: [[x - r * 0.3, y], [x + r * 0.3, y]] }],
  grove: (x, y, r) => [{ kind: "motes", rect: [x - r, y - r * 0.8, r * 2, r * 1.4], amount: 14, color: "#7ff6ff", size: 0.05, life: 5, speed: 8, rise: 3 }],
  frozen: (x, y, r) => [{ kind: "glitter", rect: [x - r * 0.7, y - r * 0.4, r * 1.4, r * 0.8], sparkle: 0.7, color: "#eaf6ff", feather: 25 }],
  docks: (x, y, r) => [{ kind: "ripples", rect: [x - r * 1.9, y - r * 0.2, r * 1.2, r], r: 9, drops: 0.8, color: "#c8b8ff" }],
  koi: (x, y, r) => [{ kind: "ripples", rect: [x - r * 0.6, y - r * 0.1, r * 1.2, r * 0.6], r: 7, drops: 0.7, color: "#ffe0c0" }],
  canyon: (x, y, r) => [{ kind: "heat", rect: [x - r, y - r * 0.5, r * 2, r], amp: 0.7, feather: 40 }, { kind: "glow", mode: "breathe", speed: 0.5, r: r * 0.7, strength: 0.4, color: "#ff7a30", points: [[x, y]] }],
  caldera: (x, y, r) => [{ kind: "glow", mode: "flame", r: r * 1.3, color: "#ff6a20", strength: 0.5, points: [[x, y - r * 0.2]] }],
  clocktower: (x, y, r) => [{ kind: "glow", mode: "breathe", speed: 0.5, r: r * 0.5, strength: 0.4, color: "#ffc35a", points: [[x, y - r * 0.9]] }],
  observatory: (x, y, r) => [{ kind: "glow", mode: "breathe", speed: 0.4, r: r * 0.5, strength: 0.35, color: "#a0b8ff", points: [[x, y - r * 0.6]] }],
};
const round = (v) => (Array.isArray(v) ? v.map(round) : typeof v === "number" ? Math.round(v * 1000) / 1000 : v);
const line = (o) => JSON.stringify(o).replace(/([:,])(?=[^\s])/g, "$1 ");

const data = JSON.parse(readFileSync(FILE, "utf8"));
const names = Object.keys(data.anchors);
const missing = names.filter((n) => !anchors[n]);
if (missing.length) throw new Error("not in the picture: " + missing.join(", "));
const fx = [];
for (const n of Object.keys(anchors)) {
  const [x, y] = middles[n], r = (anchors[n][1] - y) / 0.5;      // (its marker stands 5.4 of its 8 towards us)
  for (const e of LIVES[n]?.(x, y, r) ?? []) fx.push(Object.fromEntries(Object.entries(e).map(([k, v]) => [k, k === "rect" || k === "points" ? JSON.parse(JSON.stringify(v), (_, w) => (typeof w === "number" ? Math.round(w) : w)) : k === "r" ? Math.round(v) : round(v)])));
}
fx.push(...data.fx.filter((e) => ["bats", "rain", "lightning"].includes(e.kind)));
const long = (s) => s.slice(1).reduce((l, p, i) => l + Math.hypot(p[0] - s[i][0], p[1] - s[i][1]), 0);
const traffic = streets.sort((a, b) => long(b) - long(a)).slice(0, 16);

const text = `{
    "image": ${JSON.stringify(data.image)},
    "anchors": {
${Object.entries(anchors).map(([n, [x, y]]) => `        ${JSON.stringify(n)}: [${x}, ${Math.min(y, LOWEST)}]`).join(",\n")}
    },
    "traffic": [
${traffic.map((s) => "        " + line(s)).join(",\n")}
    ],
    "fx": [
${fx.map((e) => "        " + line(e)).join(",\n")}
    ]
}
`;
JSON.parse(text);
writeFileSync(FILE, text);
console.log(`${Object.keys(anchors).length} districts, ${traffic.length} streets, ${fx.length} effects`);
