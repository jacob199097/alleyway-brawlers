// The people going about in the menus' rooms and the arenas (tools/blender/clips.py films them), taken into the game: each room's sheet of frames to assets/film
// (a seasonal one's to builds/holiday_src, for tools/make_holiday.mjs), and where every frame goes into godot/data/clips.json.
//   1. blender --background --factory-startup --python tools/blender/render_rooms.py -- <folder> 1 clips yard shop alley@winter ...
//   2. node tools/make_clips.mjs <folder>        then sync_assets
import { copyFileSync, existsSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const from = process.argv[2];
if (!from || !existsSync(from)) {
    console.error('usage: node tools/make_clips.mjs <the folder they were filmed to>');
    process.exit(2);
}
const seasons = Object.keys(JSON.parse(readFileSync(join(ROOT, 'godot/data/holidays.json'), 'utf8'))).filter(k => !k.startsWith('_'));
const DATA = join(ROOT, 'godot/data/clips.json');
const all = existsSync(DATA) ? JSON.parse(readFileSync(DATA, 'utf8')) : {};
// Which way the people on a sheet face, the same sheet half as big (_pn.webp, _qn.webp): with theirs, or not at all
function faces(from, sheet, to) {
    const n = (p) => p.replace(/\.webp$/, 'n.webp');
    if (existsSync(to) && existsSync(join(from, sheet)) && existsSync(join(from, n(sheet)))) copyFileSync(join(from, n(sheet)), n(to));
    else if (existsSync(n(to))) rmSync(n(to));
}
for (const f of readdirSync(from).filter(x => x.endsWith('_p.json')).sort()) {
    const room = f.slice(0, -'_p.json'.length);
    all[room] = { ...JSON.parse(readFileSync(join(from, f), 'utf8')), ...(all[room]?.stay ? { stay: all[room].stay } : {}) };
    const seasonal = seasons.some(s => room.endsWith('_' + s));
    for (const s of all[room].stay ? ['_p.webp'] : ['_p.webp', '_q.webp']) {      // (an arena's nearer people are on a sheet of their own)
        const to = join(ROOT, seasonal ? 'builds/holiday_src' : 'assets/film', room + s);
        if (existsSync(join(from, room + s)) && (s === '_p.webp' || all[room].sheet2)) copyFileSync(join(from, room + s), to);
        else if (existsSync(to)) rmSync(to);
        faces(from, room + s, to);
    }
    console.log(`${room.padEnd(28)} ${all[room].clips.map(c => c.frames.length + (c.kind ? ' ' + c.kind : c.round ? ' round' : '')).join(', ')} frames`);
}
// Who stays in a menu's room all the time, and its fires and steam (render_rooms.py "stay"): <picture>_q.json, their frames on <picture>_q.webp
for (const f of readdirSync(from).filter(x => x.endsWith('_q.json')).sort()) {
    const room = f.slice(0, -'_q.json'.length), { of, clips, ...rest } = JSON.parse(readFileSync(join(from, f), 'utf8'));
    all[room] = { fps: rest.fps, of, sheet: [1, 1], clips: [], ...all[room], stay: { ...rest, ...(clips.length ? { who: clips } : {}) } };
    const to = join(ROOT, seasons.some(s => room.endsWith('_' + s)) ? 'builds/holiday_src' : 'assets/film', room + '_q.webp');
    if (clips.length) copyFileSync(join(from, room + '_q.webp'), to);
    else if (existsSync(to)) rmSync(to);
    faces(from, room + '_q.webp', to);
    console.log(`${room.padEnd(28)} ${clips.length} who stay, ${(rest.fires ?? []).length} fires, ${(rest.steam ?? []).length} steaming`);
}
writeFileSync(DATA, '{\n' + Object.keys(all).sort().map(k => `  ${JSON.stringify(k)}: ${JSON.stringify(all[k])}`).join(',\n') + '\n}\n');
