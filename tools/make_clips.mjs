// The people going about in the menus' rooms (tools/blender/clips.py films them), taken into the game: each room's sheet of frames to assets/film
// (a seasonal one's to builds/holiday_src, for tools/make_holiday.mjs), and where every frame goes into godot/data/clips.json.
//   1. blender --background --factory-startup --python tools/blender/render_rooms.py -- <folder> 1 clips yard shop alley@winter ...
//   2. node tools/make_clips.mjs <folder>        then sync_assets
import { copyFileSync, existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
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
for (const f of readdirSync(from).filter(x => x.endsWith('_p.json')).sort()) {
    const room = f.slice(0, -'_p.json'.length);
    all[room] = JSON.parse(readFileSync(join(from, f), 'utf8'));
    const seasonal = seasons.some(s => room.endsWith('_' + s));
    copyFileSync(join(from, room + '_p.webp'), join(ROOT, seasonal ? 'builds/holiday_src' : 'assets/film', room + '_p.webp'));
    console.log(`${room.padEnd(28)} ${all[room].clips.map(c => c.frames.length + (c.round ? ' round' : '')).join(', ')} frames`);
}
writeFileSync(DATA, '{\n' + Object.keys(all).sort().map(k => `  ${JSON.stringify(k)}: ${JSON.stringify(all[k])}`).join(',\n') + '\n}\n');
