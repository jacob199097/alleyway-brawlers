// Builds the full Windows version of the game and zips it for the website.
//
//   node tools/build_windows.mjs <path to Godot console exe>
//
// Writes:
//   builds/windows_<version>/                        the export; keep it: patches are made against it (make_patch.mjs)
//   builds/AlleywayBrawlers-<version>-windows.zip    for downloads/ on the server (node tools/deploy.mjs --build)
// Zipped by Windows' own tar: PowerShell's Compress-Archive can't take a file over 2 GB, and the game is one.
// Set "patchBase" in shared/game_version.json to this version if it's to be the build players have.
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const godot = process.argv[2] || process.env.GODOT;
if (!godot || !existsSync(godot)) {
    console.error('usage: node tools/build_windows.mjs <path to Godot console exe>   (or set GODOT)');
    process.exit(2);
}
const version = (/config\/version="([^"]+)"/.exec(readFileSync(join(ROOT, 'godot/project.godot'), 'utf8')) || [])[1];
if (!version) throw new Error('No config/version in godot/project.godot');

const dir = join(ROOT, 'builds', `windows_${version}`), exe = join(dir, 'AlleywayBrawlers.exe');
mkdirSync(dir, { recursive: true });
if (existsSync(exe)) rmSync(exe);
console.log(`Exporting the Windows build ${version} …`);
execFileSync(godot, ['--headless', '--path', join(ROOT, 'godot'), '--export-release', 'Windows Desktop', exe], { stdio: 'inherit' });
if (!existsSync(exe)) throw new Error('Godot did not write the Windows build.');
const size = statSync(exe).size;
if (size >= 2 ** 32) throw new Error(`The game is ${(size / 2 ** 30).toFixed(2)} GB: Windows runs no .exe over 4 GB. Export its data beside it ("embed_pck" off in export_presets.cfg).`);

const out = join(ROOT, 'builds', `AlleywayBrawlers-${version}-windows.zip`);
if (existsSync(out)) rmSync(out);
execFileSync('C:\\Windows\\System32\\tar.exe', ['-a', '-cf', out, ...readdirSync(dir)], { cwd: dir, stdio: 'inherit' });
console.log(`\nWrote ${out} (${Math.round(statSync(out).size / 1048576)} MB; the game itself is ${(size / 2 ** 30).toFixed(2)} GB, and can't go over 4).`);
console.log('Next: push, then  node tools/deploy.mjs --build');
