// The arenas at a time of the year (winter, Halloween: godot/data/holidays.json) as packs the game fetches while it's on.
// They're too big for the game's own updates, or for git, so they have a project and a folder of their own:
//
//   1. film them:  blender --background --factory-startup --python tools/blender/render_arena.py -- builds/holiday_src 1.35 full docks@winter ...
//      (and the main menu's alley:  ... render_rooms.py -- builds/holiday_src 1 full alley@winter, then sway, clips, stay and tools/make_clips.mjs, and bare for
//      tools/live_art/make_under.py --bare: "Seasonal arenas" in godot/README.md;
//      a film that stays as it is but wants its shapes and what sways in it again:  render_arena.py ... again docks@winter)
//   2. node tools/make_holiday.mjs <path to Godot console exe> [winter|halloween]
//      imports them the way the game's own arenas are (in builds/holiday_project, with the same settings, at the paths the
//      game knows them by) and writes builds/holiday/<id>_<arena>.pck: the arena's film, set, still and small still;
//      <id>_flat.pck: every still, for phones and "3D Arenas" off; <id>_menu.pck: the main menu's backdrop.
//   3. node tools/deploy.mjs --holiday   copies them to the server's downloads/holiday (backend/utils/holiday.js offers them)
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const [godot, only] = process.argv.slice(2);
if (!godot || !existsSync(godot)) {
    console.error('usage: node tools/make_holiday.mjs <path to Godot console exe> [winter|halloween]');
    process.exit(2);
}
const SRC = join(ROOT, 'builds/holiday_src'), PROJECT = join(ROOT, 'builds/holiday_project'), OUT = join(ROOT, 'builds/holiday');
const { _about, ...HOLIDAYS } = JSON.parse(readFileSync(join(ROOT, 'godot/data/holidays.json'), 'utf8'));
const arenas = [...JSON.parse(readFileSync(join(ROOT, 'godot/data/arenas.json'), 'utf8')).map(a => [a.id, a.image]), ['crossroads', 'arena_ffa.jpg']];
const REELS = ['.webp', '_b.webp', '_l.webp', '_m.webp', '_z.png', '_s.png', '_n.webp', '_p.webp', '_q.webp', '_pn.webp', '_qn.webp'];
const LIKE = { '_u.webp': 'menu_background_u.webp', '_s.png': 'alley_s.png', '_p.webp': 'arena_lobby_p.webp', '_q.webp': 'arena_lobby_p.webp', '_n.webp': 'menu_background_n.webp', '_pn.webp': 'menu_background_n.webp', '_qn.webp': 'menu_background_n.webp' };      // (imported as these are, where the everyday one has none)

const CLIPS = JSON.parse(readFileSync(join(ROOT, 'godot/data/clips.json'), 'utf8'));

rmSync(join(PROJECT, 'assets'), { recursive: true, force: true });
mkdirSync(OUT, { recursive: true });
mkdirSync(PROJECT, { recursive: true });
writeFileSync(join(PROJECT, 'project.godot'), 'config_version=5\n\n[application]\n\nconfig/name="Alleyway holiday packs"\nconfig/features=PackedStringArray("4.7", "GL Compatibility")\n\n'
    + '[rendering]\n\nrenderer/rendering_method="gl_compatibility"\nrenderer/rendering_method.mobile="gl_compatibility"\ntextures/vram_compression/import_etc2_astc=true\n');
copyFileSync(join(ROOT, 'tools/holiday_pack.gd'), join(PROJECT, 'holiday_pack.gd'));

/** A file into the project at the path the game will ask for, imported as its everyday counterpart is. → its res:// path */
function put(from, to, like) {
    const dest = join(PROJECT, to);
    mkdirSync(dirname(dest), { recursive: true });
    copyFileSync(from, dest);
    const was = readFileSync(join(ROOT, 'godot', like + '.import'), 'utf8').replace(/\r/g, '');
    const importer = /^importer=.*$/m.exec(was)[0];
    let params = was.slice(was.indexOf('[params]'));
    if (/arena_/.test(to)) params = params.replace(/^process\/size_limit=.*$/m, 'process/size_limit=2160').replace(/^compress\/lossy_quality=.*$/m, 'compress/lossy_quality=0.8');   // (stills: small enough for a phone to fetch)
    writeFileSync(dest + '.import', `[remap]\n\n${importer}\n\n${params}`);
    return 'res://' + to;
}
/** Where everybody is on a picture's sheets (godot/data/clips.json), to go in the pack beside them: the pack and the game's updates are
 *  fetched apart, and another version's list cuts people into slices (scripts/ui/clip_list.gd). → its res:// path, in a list, if it has one */
function people(film) {
    if (!CLIPS[film]) return [];
    const to = `assets/film/${film}_p.json`;
    writeFileSync(join(PROJECT, to), JSON.stringify(CLIPS[film]));
    return ['res://' + to];
}
const named = (image, id) => image.replace(/(\.\w+)$/, `_${id}$1`);

const packs = {}, small = [];
for (const id of Object.keys(HOLIDAYS).filter(h => !only || h === only)) {
    const flat = [];
    for (const [arena, image] of arenas) {
        const film = `${arena}_${id}`, still = join(SRC, `${film}_flat.jpg`), set = join(SRC, `set_${film}.glb`);
        if (!existsSync(join(SRC, film + '.webp')) || !existsSync(still) || !existsSync(set)) {
            console.warn(`${film}: not filmed, left out`);
            continue;
        }
        const files = [];
        for (const r of REELS) if (existsSync(join(SRC, film + r))) files.push(put(join(SRC, film + r), `assets/film/${film}${r}`, existsSync(join(ROOT, `godot/assets/film/${arena}${r}.import`)) ? `assets/film/${arena}${r}` : `assets/film/${LIKE[r] ?? arena + '.webp'}`));
        files.push(...people(film));
        files.push(put(set, `assets/models/set_${film}.glb`, `assets/models/set_${arena}.glb`));
        const stills = [put(still, `assets/${named(image, id)}`, `assets/${image}`)];
        if (existsSync(join(ROOT, `godot/assets/arena_thumbs/${image}.import`))) {
            const thumb = join(PROJECT, `assets/arena_thumbs/${named(image, id)}`);
            small.push([still, thumb]);
            stills.push(put(still, `assets/arena_thumbs/${named(image, id)}`, `assets/arena_thumbs/${image}`));
        }
        flat.push(...stills);
        packs[join(OUT, `${id}_${arena}.pck`)] = [...files, ...stills];
    }
    if (flat.length) packs[join(OUT, `${id}_flat.pck`)] = flat;
    const menu = join(SRC, `menu_background_${id}.jpg`);
    if (existsSync(menu)) packs[join(OUT, `${id}_menu.pck`)] = [put(menu, `assets/menu_background_${id}.jpg`, 'assets/menu_background.jpg'),
        ...['_z.png', '_u.webp', '_s.png', '_n.webp', '_p.webp', '_q.webp', '_pn.webp', '_qn.webp'].filter(r => existsSync(join(SRC, `menu_background_${id}${r}`)))      // (how far, what sways, who goes about)
            .map(r => put(join(SRC, `menu_background_${id}${r}`), `assets/film/menu_background_${id}${r}`, `assets/film/${LIKE[r] ?? 'menu_background_z.png'}`)),
        ...people(`menu_background_${id}`)];
}
if (!Object.keys(packs).length) {
    console.error(`Nothing filmed in ${SRC}.`);
    process.exit(1);
}
const list = join(PROJECT, 'packs.json').replace(/\\/g, '/');
writeFileSync(list, JSON.stringify(Object.fromEntries(Object.entries(packs).map(([k, v]) => [k.replace(/\\/g, '/'), v]))));
writeFileSync(join(PROJECT, 'small.json'), JSON.stringify(small.map(([a, b]) => [a, b].map(f => f.replace(/\\/g, '/')))));
const run = (...args) => execFileSync(godot, ['--headless', '--path', PROJECT, ...args], { stdio: ['ignore', 'ignore', 'inherit'] });
writeFileSync(join(PROJECT, 'small.gd'), `extends SceneTree\n# (the roulette's and the turf map's small stills: 640 wide, as godot/tools/make_arena_thumbs.gd makes them)\nfunc _init() -> void:\n\tfor it in JSON.parse_string(FileAccess.get_file_as_string("res://small.json")):\n\t\tvar i := Image.load_from_file(it[0])\n\t\ti.resize(640, roundi(640.0 * i.get_height() / i.get_width()), Image.INTERPOLATE_LANCZOS)\n\t\ti.save_jpg(it[1], 0.88)\n\tquit()\n`);
run('--script', 'res://small.gd');
console.log(`Importing ${Object.values(packs).flat().length} files …`);
run('--import');
run('--script', 'res://holiday_pack.gd', '--', list);
for (const f of readdirSync(OUT).filter(x => x.endsWith('.pck')).sort()) console.log(`${basename(f).padEnd(28)} ${(statSync(join(OUT, f)).size / 1e6).toFixed(1)} MB`);
