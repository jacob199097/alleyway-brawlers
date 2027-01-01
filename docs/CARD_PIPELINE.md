# From the Card Forge to the game

Cards are designed in the Card Forge (https://claude.ai/artifact/4DxkURVx8VNZJDMVWMTzCY):
art, stats, text and **effects** (the game rules). Getting them into the game takes three steps.

**Card Forge 2** (https://claude.ai/artifact/4Y2g2kad276uCVJJvGkd4E) is a second Forge with its own 1 GB
of artwork storage, for when the first one is full. It has the same clans and works the same way. Its card
numbers carry on from the highest one in the game (ARSO-057 after ARSO-056), whichever Forge made it, so the two
don't clash once a card is in the game; a number the other Forge's card already has is flagged, and not exported. Its export is
`alleyway-cards-forge2.zip` and imports the same way: a full export replaces only Forge 2's cards (they
carry `forge: "forge2"` in `shared/cards_forge.js`), and the first Forge's full export leaves them alone.
Which Forge a page is comes from its `meta/forge` doc (name, key). A card can only promote to
or make a token from cards in its own Forge. A clan's frame or colour changed in one Forge has to be
changed in the other too.

**Artwork that matches.** Each card's **Art prompt** panel picks up to four **reference images**: real
artwork from the Forge to attach in ChatGPT with the prompt (a Striver's level below first, as the character;
then the clan's art, same card type and rarest first; then other clans' art, which is what a new clan gets).
Click one to download it, or **Download all**; **Other references** shows different ones. The prompt asks for
the attached images' art style, a new picture (not a copy), the character's look (kept word for word on every
Striver level above it), this card's scene and the clan's palette (Settings: the clan's "Art style").

**Check** (next to Edit) reads the open card as you work: things to fix (a number that's taken, a condition that can
never be true), things to look at (ATK + DEF far from other cards like it, a level hardly anyone reaches, a card that was exported but
never reached the game), what differs from the version in the game, the closest cards to it, and how it did in CPU games.
**Test this card** plays it against every clan in turn, then the same again without it (or, if you've changed a card that's
in the game, as it is there), so the two can be compared. **Ask Claude about this card** gives a second opinion with
changes to try. Undo and Redo (Ctrl+Z, Ctrl+Y) go back over the open card's changes.

**Overview** (top bar) shows a whole clan: what its cards cost next to the other clans' average, what it's short of (with
**Start one** and **Draft one with Claude**), its keywords, its strongest, weakest and stuck cards, and everything Check would say
about them; "Every clan side by side" compares what each has and who beats whom.

### New cards, step by step
From a picture to the game, everything there is to do (the sections below say more about each):
1. **Smooth the picture**: `tools/live_art/smooth.py` takes the generator's speckle out and keeps its lines. Always first: a picture swapped later
   means its layers made again.
2. **Make the card** in the Forge: its picture in the frame, stats, text, effects, and an `artFx` (without one it has no animated version to own).
   A Striver is a card a level (two to four), each with its own picture of the same character.
3. **Export** (section 1) and **import** (section 2). The import also writes the CPU opponents' decks again (`tools/make_cpu_decks.mjs` →
   `godot/data/cpu_decks.json`): 24 a clan, and between them they hold every one of its cards, and all the clans' decks together every Neutral one. Once the Forge's pages are built
   with fresh games (below), `node tools/make_cpu_decks.mjs --learn <folder>/one/game_cards.json` has them go by how the new cards do, not only by their numbers (`--odds`: how often each deck
   wins against a starter, about 45% is right). Booster packs, crafting and covers need nothing.
4. **Living art**: `set_lines.py`, `find_faces.py`, `make_layers.py` ("Living art" below).
5. **Campaign and boss decks** (set ones, never dealt at random): `node tools/foe_decks.mjs --since <the commit before the new cards> --list` says which new cards would go in which foe's
   deck of `godot/data/story.json`, like for like and by what the deck is about; `--write` puts them in. The same with `--bosses` for theirs (`bosses.json` `levels`). A card the deck's `style` speaks of stays, and so does one a foe has a line about (`node shared/story.test.mjs` says which). A foe that's come out too strong or weak: `--only <foe> --mix 1`, 2, 3... for another choice. Then `node tools/foe_odds.mjs 160 all` and, for those marked
   EASY or HARD, `node tools/foe_odds.mjs 240 solo nebula:4 --tune` gives numbers that put them right.
   A new **leader** has an ending of a campaign to win it (`leaders` in `story.json`; `also_in_packs` for one that's in packs too), leads the CPU decks in
   its turn by itself, and a foe or two that suits it (`"leader"` on a line of `decks`). `tests/screens_tour.tscn -- <folder> <server> --leaders --clan=<id>` shows them all.
6. **Check**: `make_puzzles.mjs --check`, both engines' golden test, `tests/live_test.tscn`, and look at them (`tests/live_preview.tscn`, `tests/cover_preview.tscn`).
7. **Release** with `node tools/deploy.mjs --patch --sync-cards`, and update both Forges' pages (below).

### The Forge's pages
The page itself is made here: `tools/forge/index.html` (the Forge), `tools/forge/forge_tools.js` (Check, Overview, undo) and
the rules bundle. `node tools/build_forge.mjs <folder>` plays 48,000 CPU games (about a minute) and writes both Forges' files to
`<folder>/one` and `<folder>/two`: `index.html`, `forge_tools.js`, `engine.js`, `game_cards.json` (the game's cards and their
numbers). Publish them over each artifact (ask Claude to): the cards and artwork live in its database and stay as they are. Do it
after a rules change, after importing cards, and when the numbers should be fresh. If somebody changed the page on claude.ai
since, bring that change into `tools/forge` first. `node tools/forge/forge.test.mjs` checks that every effect setting
the page can make survives the import, and that cards do what their text says.

## 1. Export from the Forge
Press **Export**, then **Export changes** (only what's new or changed; the menu lists it) or **Export all Done cards**. You get `alleyway-cards.zip` with `card_catalog.json` and `cards/<game id>.png`.

### Art animation

A card's "Art animation" section in the Forge (motion, strength, speed, what moves, sparkles, effect colour, particles) exports as `artFx`;
`tools/import_forge.mjs` whitelists it (`cleanArtFx`) and the game's card shader plays it inside the art window
(`card.gdshader` `art_anim`, set by `UI.art_anim_fx`). It needs no new build: the game downloads the changed cards.json.

The motions: fire, neon, energy, storm, fog, stars, wisps and glitch add light to the art (flames flicker, lights hum,
lightning flashes, smoke rolls, spirits rise) without moving the picture; water, heat, sway and drift move it, only a
little (a bigger warp tears the art apart). Particles (embers, ash, snow, rain, bubbles, motes) drift over either.
Every card has one, picked for what is in its art (2026-11-22: rain on rainy streets, purple hellfire keyed to its colour,
gunfire flashes, ghost wisps, the sea rippling, stars in space); a new game build or patch is needed for new kinds.
A Forge card left on "Automatic" keeps the one it has (import_forge.mjs); setting one in the Forge replaces it.
Players see a card move once they own its animated version (crafted for Dust, or bought in the shop's daily rotation).

### Living art

Since 0.9.192 an animated card is its picture brought to life rather than an effect over it, and `artFx` is only what a card
falls back on (a new card, until the steps below have been done for it):
- **Layers** (`assets/live`): how near each part of the picture is, and what's behind the near things, so the card is a relief
  you can look round as it tilts. `tools/live_art/make_layers.py` makes them from the card's picture with a depth model that runs on
  this PC (nothing is sent anywhere).
  Whoever's in it is one piece, their face above all (`rigid`, by `comic.json`'s `faces`): a relief that differs across a face pulls it
  out of shape as the card tilts.
- **Its own fire** (since 0.9.214): the flames painted in a picture are what burns, not others drawn over them. `tools/live_art/burn.py`
  finds them where the card's line says (`flame x y size`: one, by its foot; `burn x y rx ry`: all of it in there) and writes how far
  each part may lick into the alpha of `<id>_b.webp`; the shader leans and stretches the painting with it, held at each flame's foot,
  never touching a face or anyone in front. make_layers.py says when there's no painted fire at a place: take it out of the line (or
  use `lamp`, only light, or `fire`, a drawn one, in a picture that has none). Changing a card's flames means its layers made again.
- **Effects** (`assets/live/fx.webp`, `props.webp`): fire and smoke simulated in Blender (`tools/blender/make_live_fx.py`),
  water, lightning and sparks drawn by `tools/live_art/pack_fx.py`, and 18 tumbling things modelled there too (cards, chips, coins,
  casings, bones...; `PROPS=15` makes just that one again), which keep off the face `comic.json` gives.
  An explosion (`burst x y size`) goes off every five seconds, its flash 0.35 of its size above the place given: for one at y, write
  y + 0.35 x size, and seldom over .5, or it hides who's there. `tests/live_preview.tscn` at one moment misses it: photograph a whole cycle.
  They burn at their own depth: behind a shoulder, in front of a hand, out over the frame. Explosions, shots, energy balls and shock
  waves are only light, worked out in the shader (an explosion's wave pushes the painting behind it too): what's painted always shows through.
- **Directions** (`godot/data/live_art.json`): one line per card saying what happens where in its own picture, in a small language
  its `_about` explains.

The game side is `godot/scripts/ui/live_art.gd` + `shaders/card_live.gdshader` (both shaders share `card_core.gdshaderinc`; ordinary
cards don't pay for it). It stays still with Animated Card Art off. In Photosensitive mode it moves slower, with nothing that flashes
(`calm`): after new cards or effects, `tests/calm_test.tscn` counts the flashes on every card and names the ones over the limit.

For new or repainted animated cards, after step 2 below:
```
python tools/live_art/find_faces.py                       # where their faces are (below)
python tools/live_art/set_lines.py my_lines.txt           # "pira_054 | lamp .2 .3 .5 gold; rain 1" per line; it checks each
python tools/live_art/make_layers.py                      # only makes what's new or changed (pip install onnxruntime numpy pillow scipy)
godot/tools/sync_assets                                    # then let Godot import
godot --path godot --resolution 1920x1080 res://tests/live_preview.tscn -- <folder> pira_054      # pictures of them, tilted both ways
```
And for new characters, animated or not, where their face is, so a Legendary's entrance, Play of the Match and the story's pages frame them by it:
```
python tools/live_art/find_faces.py                       # writes godot/data/comic.json's `faces`; look at builds/faces.jpg, put a wrong one right by hand
godot --path godot --resolution 1920x1080 res://tests/juice_preview.tscn -- <folder> who     # every character as Play of the Match frames them
```
It ships with a game update (a patch will do). `tests/live_test.tscn` checks every line. A card whose picture changes needs its layers
made again, or the old relief stays under the new picture.

## 2. Import on the PC
```
node tools/import_forge.mjs path/to/alleyway-cards.zip
```
This:
- writes `shared/cards_forge.js`, which is merged into the card catalogue (`shared/cards.js`) used
  by the game and the server;
- copies the card images to `assets/cards/` and `godot/assets/cards/`;
- regenerates `godot/data/cards.json`.

The Forge is the source of truth: a card deleted in the Forge is removed on the next import (only
that Forge's cards: see Card Forge 2 above).
When cards already in the game changed, some Daily Puzzles may no longer work as they were made (the server passes those
over by itself): `node tools/make_puzzles.mjs --check` drops them, and `node tools/make_puzzles.mjs` makes new ones in their
place, the new cards' among them (some minutes). `node shared/puzzles.test.mjs` checks them all.

To hold back a clan that is still being made, add `--skip-clan <clan>` (e.g. `--skip-clan underworld`): its
cards are left out of the import, and any of them already in the game stay as they are.
Character roles follow the class rules, and the importer enforces them:

- **Striver**: the only role with levels: two, three (most of them) or four (Lv.1 to Lv.4). It promotes into the card set in "Promotes to"; its last level has none.
  Its buffs, debuffs and Equips carry over to the new form; its statuses (STASIS, FREEZE, ...) clear. A lane
  promotes at most once a turn, and the new form can't attack or use its Activate abilities until the next turn.
- **Brawler**: standalone, always level 1, never promotes. Usually cheap, low-Authority cards.
- **Heavy**: standalone, always level 1, high Authority. Playing one sacrifices 1-3 of your characters on
  the field (the Forge's **Sacrifices**, next to Role; `tributeCost` in the game), and the Heavy takes one
  of their lanes.

Any other character can be deployed in an empty lane, or over one of your own characters (not a leader
or one in STASIS): that one goes to the Gutter (not a KO), so a full front row never locks your hand.

Keyword effects are effect blocks in the Forge. Each keyword has its own colour on the card, and in the game
hovering it shows what it does. The game's copy of the colours and meanings is `godot/scripts/keywords.gd`;
keep it in step with `EFFECT_KEYWORDS` in the Forge.

| Keyword | Effect block | What it does |
|---|---|---|
| POISON X | `poison` | At the start of its owner's next 3 turns, it loses X ATK (until it leaves the field). |
| BURN X | `burn` | At the start of its owner's next 3 turns, its owner loses X Morale. |
| BLEED X | `bleed` | After every brawl it is in, it loses X ATK and X DEF (until it leaves the field). |
| SHOCK X | `shock` | Downs it if X is at least its DEF; otherwise -X DEF this turn. |
| FREEZE | `freeze` | Switched to DEF; can't attack or change position until its owner's next turn ends. |
| STASIS | `stasis` | Nebula only. Until its owner's next turn ends: can't attack, be attacked or be targeted, its effects are off, and it doesn't block direct attacks. |
| STUN | `stun` | Can't attack during its owner's next turn. |
| BLIND | `blind` | Until its owner's next turn ends, each of its attacks is a coin flip: tails, the attack misses (and is used up). |
| SHIELD | `shield` | The next time it would be defeated, it isn't. |
| PIERCE | `pierce` | Beating a DEF or Downed character also costs the opponent the difference in Morale. |
| DRAIN X / HEAL X | `drain` / `heal` | Take X Morale from the opponent / gain X Morale. |
| SUPPRESS X | `suppress` | Militia only. It loses X ATK and can't attack until the end of its owner's next turn. |

The importer keeps the effect settings listed in `tools/forge/clean_effect.mjs` and warns about any it doesn't know: a new
setting in the Forge goes there too. It also warns about problems such as a missing image, a "promotes to" card that isn't in the
export, or two cards with the same name. The server needs unique names, so add "Lv.2" and so on.

Then commit and push.

## 3. Update the server
```
git pull
node backend/scripts/sync_cards.mjs
sudo systemctl restart alleyway-backend
```
`sync_cards` adds or updates the Forge cards in the database (matched by game ID), so they can
drop from packs, be collected and go into decks. A new clan becomes a pack type, and the shop
offers its pack once the clan has at least 3 cards. Pack art comes from
`assets/<clan>_booster.png` (for example `nebula_booster.png`) when that file exists.

**Players get the new cards automatically.** When the game starts it compares its cards with
the server (`/api/content/manifest`) and downloads only new or changed card data and images,
with a download screen. No new build is needed for card changes; only code changes need one.

## Game versions and updates
`shared/game_version.json` holds `latest` (the newest version), `minimum` (older versions must update
before playing online) and `patchBase` (the oldest full build that can update itself in place).
Card changes need none of this: the game downloads new cards by itself.

**Small update (code and scenes only), the usual case.** Players get it inside the game: at start-up it
downloads the patch, checks it and restarts into it. A patch holds every picture that changed since the patchBase build, so it grows
(0.9.242's, with 222 redrawn cards: 470 MB on a PC); a fresh full build starts it small again. It comes down 16 MB at a time, straight to
the disk (`godot/scripts/update_fetch.gd`): a piece that doesn't arrive is asked for again, and one that was stopped goes on from there.

1. Raise `config/version` in `godot/project.godot` and `latest` in `shared/game_version.json` to the
   same number. Leave `minimum` and `patchBase` alone, unless old versions must stop playing online.
   Add what changed to the top of `godot/data/patch_notes.json`: players see it once ("What's new").
2. `node tools/make_patch.mjs <Godot console exe>` writes `builds/AlleywayBrawlers-<version>-patch.pck`.
3. Commit and push, then `node tools/deploy.mjs --patch` (see Deploying), or by hand: copy the patch
   into `downloads/` on the server, then pull and restart there:

       scp builds/AlleywayBrawlers-<version>-patch.pck jacob199097@192.168.0.200:/opt/Turf_War/downloads/

A patch can't change project settings (`project.godot`), the autoload list, add `class_name` scripts
(use `preload` instead). New or changed art and audio in `assets/` do ship in patches (only what changed
since the patchBase build). The Patch preset must export everything the full build does: a file it
leaves out is written into the patch as deleted (0.9.7 to 0.9.8 lost the menu art that way), and
`make_patch` refuses a patch that deletes files, or one with an empty file in it. Make the Windows and Mac patches one after the
other, not at once: they write their scenes in the same place, and 0.9.207's Mac patch got an empty screen that way.

**Full build.** Raise the version in both files and set `minimum` and `patchBase` to it, then

    node tools/build_windows.mjs <Godot console exe>
    node tools/deploy.mjs --build

The first exports the "Windows Desktop" preset to `builds/windows_<version>/` (keep it: `make_patch` builds later patches as just
the changes against it) and zips it as `builds/AlleywayBrawlers-<version>-windows.zip`; the second copies the zip into `downloads/`
on the server. `https://<server>/download` serves the newest zip, and the game links there when it can't patch itself (set
`CLIENT_DOWNLOAD_URL` in `backend/.env` to link somewhere else). Windows runs no `.exe` over 4 GB, and the game's data is inside it:
the tool says how big it is, and stops there.

**Full downloads of the version that's already out** (0.9.197 was the first): once the patch has grown, new players would download
the old full build and then the whole patch. Build all three platforms at the current version (`tools/build_windows.mjs`, `tools/build_mac.mjs` and
`tools/build_android.mjs`) and deploy them with `--build --build-mac --build-android`, but leave the version, `minimum` and every
`patchBase` alone: new players start on the latest version, and older installs keep taking the patch. Patches are still made
against the `patchBase` build, so keep that one's folders in `builds/`. A patch leaves out files that are the same as in the
`patchBase` build, so don't put a file back exactly as it was there: the newer full build would keep its own copy.

**Make patches on the PC that made the full build**, or copy its `godot/.godot/imported` (and `builds/android_project/.godot/imported`)
over first, along with `builds/<platform>_<patchBase>/`. Two PCs convert the same picture to slightly different files, and every one
of them then counts as changed: 0.9.188 came out at 1.2 GB instead of 0.6 GB that way. Look at the size `make_patch` prints.

If a patch ever stops the game from starting, the game notices on the next start, runs the full
build's own code instead and doesn't download that patch again.

### Mac build
The Mac version is one app for Apple Silicon and Intel Macs, built on this PC. It is the same game: same
versions, same server, same accounts and matches, so Mac and Windows players play each other. Only its
full download and its patches are its own (`-macos.zip`, `-patch-macos.pck`): the game asks the
server for its platform's patch (`/api/content/manifest?platform=macos`), and `/download` gives a Mac
browser the Mac build (`/download/mac` always does).

- **A new Mac base build** (the first one, or when Windows needs a full build too):
  `node tools/build_mac.mjs <Godot console exe>` exports it to `builds/macos_<version>/` (keep that
  folder: Mac patches are made against it) and writes `builds/AlleywayBrawlers-<version>-macos.zip`.
  Set `"macos": {"patchBase": "<version>"}` in `shared/game_version.json`, push, then
  `node tools/deploy.mjs --build-mac`.
- **Every update after that:** after the usual `make_patch.mjs`, also run
  `node tools/make_patch.mjs <Godot console exe> --macos` and `--android` (the Android patch,
  `-patch-android.pck`, see `docs/ANDROID.md`). `deploy.mjs --patch` copies all three.
- It needs Godot's macOS export template (`macos.zip` in Godot's `export_templates/<version>/`).
  The art is imported for Apple Silicon too (`import_etc2_astc` in `project.godot`); Windows builds
  and patches leave those copies out.
- **Opening it the first time.** Without an Apple Developer account ($99/yr) the app is signed only
  "ad hoc", so macOS warns that it can't check it. Players unzip it, drag *Alleyway Brawlers* into
  Applications, then right-click it → **Open** → **Open** (once). If macOS says it is "damaged", run
  `xattr -cr "/Applications/Alleyway Brawlers.app"` in Terminal, then open it again. A developer account
  (and notarising, which `export_presets.cfg` can do with the account's keys) removes the warning.

## Deploying
`node tools/deploy.mjs` updates the server from the PC: it checks everything is pushed, pulls on the
server, restarts the backend and shows the log if that fails. Add `--patch` or `--build` to copy the
latest patch or full build into `downloads/` first, `--sync-cards` after importing Forge cards, or
`--logs` just to read the backend's log. Matches being played go on after the restart (`backend/socket/keep.js`), except
any with a card or rule in them that the update changed: those are called off and count for nobody. It logs in with an SSH key, set up once:

1. On the PC (Command Prompt), make a key just for the server and an `alleyway` shortcut:

       ssh-keygen -t ed25519 -f %USERPROFILE%\.ssh\alleyway_server -N "" -C "alleyway deploy"
       (echo.& echo Host alleyway& echo     HostName 192.168.0.200& echo     User jacob199097& echo     IdentityFile ~/.ssh/alleyway_server& echo     IdentitiesOnly yes) >> %USERPROFILE%\.ssh\config

2. Put the key on the server (asks for the server password one last time):

       type %USERPROFILE%\.ssh\alleyway_server.pub | ssh jacob199097@192.168.0.200 "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"

3. On the server, let that user restart the backend without a password (and nothing else):

       echo 'jacob199097 ALL=(root) NOPASSWD: /usr/bin/systemctl restart alleyway-backend, /bin/systemctl restart alleyway-backend' | sudo tee /etc/sudoers.d/alleyway-deploy
       sudo chmod 440 /etc/sudoers.d/alleyway-deploy && sudo visudo -c

`ssh alleyway` should now log straight in. To undo: delete the line from `~/.ssh/authorized_keys` on
the server and `/etc/sudoers.d/alleyway-deploy`.

Every push also runs the tests on GitHub (`.github/workflows/tests.yml`; results on the repo's
Actions tab): the server tests, the golden test that both rules engines agree, and the Godot
smoke tests.

## Balance report
`node tools/balance.mjs --clan <clan> --games 5000` plays CPU-vs-CPU games with the real rules, each
player with a random legal deck of the clan's cards, and lists every card: how often it's drawn and
played, the win rate when drawn, and its **impact** (win rate when drawn minus when it stayed in the
deck): how much drawing it helps. It flags STRONG (+8 or more), WEAK (-5 or less) and STUCK IN HAND
(played in under a third of the games it was drawn, e.g. too expensive). `--html report.html` writes a
sortable page to share. 5000 games take about ten seconds. The numbers describe the cards as the CPU
plays them, so treat them as a pointer to cards worth a look, not a verdict.

**From real matches.** Every finished match (online and CPU) is stored in `match_stats`: each side's
clan, leader, deck, the cards drawn and played, and who won. `node tools/live_balance.mjs <dir>` runs
`backend/scripts/balance_dashboard.js` on the server and writes the numbers (clan win rates against
players and the CPU, leaders, each card's impact) as JSON files for the live balance dashboard (a
private claude.ai page: ask Claude to refresh it).

**Weekly challenge and clan mastery.** The challenge's rules twists are in `shared/challenges.js`
(both rules engines apply them); a new one each Monday, the first win of the week pays once
(`backend/economy/challenge.js`). Clan mastery levels, XP and rewards are in
`backend/economy/mastery.js`.

`--vs nebula,militia` plays one clan against the other and prints the matchup. Add `--starters` to give
both players their clan's starter deck (`shared/clans.js`, what new players get): check it after
changing a clan's cards or its starter, and keep the starters near 50% against each other. Random
decks can hide a weak starter (Militia's built starter lost ~70% until it was hand-picked).
Players who already have an account get a new or changed starter with
`node backend/scripts/give_starter.js nebula militia --add` on the server: a dry run listing what each
player gets; `--apply` does it (cards topped up, a `<Clan> Starter` deck added, a mail). Their own
`<Clan> Starter` decks stay as they are unless `--refresh` (the dry run shows if they were changed).

## Effects
Each effect is one building block. Both rules engines run them the same way (`duel_state.gd` and
`shared/duel/DuelState.js`; the golden test checks they match).

| Field | Options |
|---|---|
| **When** | When deployed · When it attacks · When it's attacked · When it KOs a character · When it Downs a character · When it hits directly · When it's Downed · When it's KO'd · When you deploy another character · At the start of your turn · At the end of your turn · Always (passive) · When another of your characters is KO'd · **Activate** (the player uses it from the card on their turn: click the card, then ACTIVATE; once per turn) · When an enemy character is KO'd · At the end of your opponent's turn · When another of your characters is attacked |
| **Do** | Change ATK / DEF · DOWN · KO · Stand up (un-Down) · Return to hand · Force into DEF · Stun (can't attack next turn) · Shield (ignore the next defeat) · Pierce (beating a DEF card still costs Morale) · Draw cards · Search your deck · Recover from the Gutter · Opponent discards · Mill the opponent's deck · Morale damage · Gain Morale · Drain Morale · Gain Authority · PROMOTE this card · Attack again · Let allies that already attacked attack again · Force into ATK (a face-up enemy in DEF) · SUPPRESS · Deploy tokens (copies of a character marked **Token**, which is only ever made by effects: never in packs, decks or the Card Library, and vanishes when it leaves the field) · Deck to the field (call in: a character from your deck, with the same filters as search) · Loot (draw N, then discard 0-3: as many as drawn unless set) · Put on top of its owner's deck · Exile (removed from the game: not to the Gutter, no KO effects) · Swap ATK and DEF (for a turn, the next, or for good) · Ambushes: "And negate the attack" (an option ticked on any of its effects, `negate: true`: when that effect happens, the attack stops; otherwise a sprung Ambush's effects happen, any choices they ask for included, and then the attack goes on with what they changed) · CHARM (take control of an enemy character until the end of the turn: it can attack for you, then goes back to its owner; anything that sends it to a Gutter, hand or deck sends it to its owner's) · Always: UNDEAD (the first time it's KO'd, it rises at the end of the turn in DEF with half its ATK and DEF) · PROMOTE one of your Strivers (Hustles, Activate) · A Heavy's "Morale damage = the ATK it sacrificed" · Deploy triggers can aim at "that character" (the one just deployed) · Set ATK / DEF (they become a number, e.g. 100, for a turn, the next, or for good; a blank one is left alone; earlier gains and losses stop counting, later ones and auras don't change it) · BOUNTY X (when it's KO'd, whoever put the bounty on it draws X) · REWIND (its ATK / DEF changes are undone; it only picks enemies who gained and your characters who lost) · JAM (your opponent can't spring Ambushes until the end of their next turn) · Destroy enemy face-up Hustles / Ambushes (their Continuous and Equip cards; "Destroy enemy face-down cards" only hits face-down ones; "Destroy enemy Hustles / Ambushes" hits either) · BARRICADE X (the next X Morale damage you'd take before your next turn is prevented; Morale paid as a cost goes past it) · Always (passive): LIFESTEAL (the Morale it takes in a brawl, you gain) · Always (passive): LOADED DICE (once per turn, a flip or roll of yours that fails is tried again) |
| **Who** | This card · One other ally (you choose) · All other allies · One enemy (you choose) · All enemies · All characters (yours and every opponent's; a character's own effect leaves itself out: "DOWN all other characters") · The attacker (for "When it's attacked") |
| **For how long** (ATK/DEF changes) | Until end of turn · Until the end of the opponent's next turn · Permanently (while it stays on the field: "When it KOs a character: +200 ATK permanently" grows with every KO). A change to itself when attacking or attacked lasts for that Brawl; a passive one lasts while its condition holds. |
| **Activate cost** | None · Pay N Authority · Pay N Morale · Discard N cards · Sacrifice another of your characters · This card can't attack this turn. The CPU uses Activate abilities too, but never sacrifices. |
| **Card kind** (search, recover) | Any card · Character · Hustle · Ambush |
| **Only if** | Always · The other card is in DEF / Downed / ATK · You control N+ / N or fewer other characters · You control no other characters · Next to an ally · An enemy is Downed · Your hand has N or fewer cards · Your Morale is N or less · The opponent's Morale is N or less · The opponent controls N+ characters · Your Gutter has N+ cards · Your leader is Dormant · This card is in DEF / ATK position · The opponent controls N or fewer characters · It is turn N or later · Your deck has N or fewer cards · You control a Downed character · Your hand has N+ cards. Counting conditions (characters, Next to, Downed, Gutter, hand) can count only one clan (`if_clan`): "If you control 2 or more MILITIA characters" |
| **Only** (targeted effects) | Any of them · only ones with a status · only ones in DEF position · only ones in ATK position · only Downed ones · only standing ones (`only`): e.g. "KO one enemy character with a status", "Return all enemy characters in DEF position to their owners' hands". On top of the action's own rule (Stand up still finds only Downed characters) |
| **Clan filter** | Limits who it affects or counts, what search/recover finds, or which deployed allies trigger it |

**Hustles and Ambushes** have no "When": a Hustle does all of its effects when it's played; an Ambush is
set face-down and, when an enemy attacks one of your characters, you may spring it and all of its
effects happen. An Ambush that changes the attacker's ATK changes it for that Brawl, and if it Downs,
removes or puts the attacker in Stasis the attack stops. (The Forge hides the options that need a card on
the field: "This card", Pierce, PROMOTE, Attack again, once per turn.)

**Neutral cards** (clan `neutral`, made in Card Forge 2, prompts in `docs/NEUTRAL_PROMPTS.md`, the next 30 in `docs/NEUTRAL_50_PROMPTS.md`) go in any deck:
a deck holds only its leader's clan and Neutral cards (no leader: one clan and Neutral). The server checks it
when a deck is saved (`deckClanProblem` in `shared/clans.js`, used by `backend/routes/deck.js`) and the
Deck Builder shows only the cards that fit. Neutral is not a clan anywhere else: no starter, clan pick,
pack, deck box, mastery or turf map (`clanList` leaves it out). Each card in a clan's pack is a Neutral one
about 1 time in 5 (`NEUTRAL_SHARE` in `backend/economy/packOpener.js`). Their card back is
`assets/card_back_neutral.png` (also the back for anything with no clan), and their duel animations are
"spotlight", "brawl" and "knockout" (`CLAN_STYLE` in `duel.gd`). `tools/balance.mjs` builds random
decks from a clan's cards and Neutral ones, and `--extra <card_catalog.json>` tries cards before importing.

**Clans** need no code: every card carries its clan's name and colour from the Forge, and any clan with
enough cards for a 40-card deck (`shared/clans.js`) can be picked by new players, gets a starter deck
built from its cards, is played by the CPU, and shows in the shop, Deck Builder and Card Library. Art
for the clan screen, Deck Builder and shop: `assets/<clan>_deck.png`, `assets/<clan>_deckbox.png`
(512×512) and `assets/<clan>_booster.png` (600×800); until then the clan's leader, or its card back,
stands in. They ship with the game, so new art goes out in a patch. A clan's card back is `assets/card_back_<clan tag>.png`; to make it move, add the clan to
`BACK_STYLES` in `godot/scripts/card_db.gd` ("galaxy": Nebula's turning swirl, "radar": Militia's sweep), and give its
characters their own attack, summon or KO animation in `CLAN_STYLE` in `godot/scripts/duel/duel.gd`. Card names don't have to be unique: a Striver's levels can
all be called "Kade" (cards are matched by game ID).
| **Once per turn** | The effect works only the first time it triggers each turn |
| **For each** | Multiplies the numbers (ATK/DEF, Morale, cards...) by a count: your other characters (one clan or any), enemies, Downed enemies, cards in your Gutter or hand, or the pips on a die rolled for it; optionally at most N. With nothing to count the effect does nothing |
| **Luck** | A coin flip (happens on heads) or a die roll (happens on N or more, 1-6) decides whether the effect happens, or **DOUBLE OR NOTHING** (a keyword: the player chooses to bet on a coin, heads it happens twice and tails not at all, or to take it once with no flip; the CPU bets only with a LOADED DICE re-roll ready); or it follows the last flip or roll ("If heads / If tails", no roll of its own, same trigger; the Forge's "+ If heads / + If tails" buttons under a lucky effect add one). Not on Always (passive) effects. Both engines roll with the same generator (`_luckGate`), from the match seed, so replays repeat; the game shows the coin or die |
| **Choose one** | "Or the next effect": the player picks one of the two (same trigger). The game shows each option's text (`label`, written by the Forge) |
| **If you do** | "If you do" on an effect (`if_done`): it happens only if the effect above did something, e.g. "Destroy one of your opponent's face-down cards. If you do, PROMOTE this card." Not if there was nothing to hit or the player skipped the target. Same trigger as the effect above; the engines attach it to that effect as its `then` |
| **Kind** (Hustle, Ambush) | Normal (used once) · **Continuous** (stays face-up in the back row; an Ambush once sprung: its "always" effects reach all your characters or all enemies, its triggers fire, until destroyed) · **Equip** (a Hustle attached to one of your characters, or an enemy: its "while equipped" effects are that character's; it goes to the Gutter when the character leaves). "Destroy back-row cards" removes them |
| **Targets** | A card effect that picks one character always asks (even from one) and can be skipped; Hustles can't be played, Ambushes sprung or abilities activated when none of their effects would do anything. A Downed character's effects don't work, and Downed characters are in DEF. A search or call that looks through your deck shows the player the cards to pick from, and shuffles the deck afterwards. What a search finds is private (the other players see only that it searched) unless the effect has **Reveal it** ticked |

**What the Forge won't offer.** Every When × Do × Who and every Only if was played in CPU games with the real
rules (an audit, 7,700 combinations); the ones that can never happen are hidden: a direct hit Downing or
switching an enemy (a direct hit means none is standing), "the other card is in DEF" when it's attacked (an
attacker is always in ATK), "it was in ATK" when it KOs (only a Downed character can be KO'd), "no other
characters" on an Ambush or after a deploy, this card's position or neighbours on a Hustle, Ambush,
Continuous or Equip card (they sit in the back row), letting allies attack again from a deploy, PROMOTE on
anything but a Striver. (No card in the game used one.)

**Test this card** (in the Forge, under Check) plays CPU games with the card as it is in the editor, by the
game's own rules: how its deck does with and without it (or before and after your changes), against each clan,
how often it is played or reached, how often its effects happen, and any rules errors. The rules come from `engine.js`,
published with the Forge and built from `shared/`: after a rules change, run `tools/build_forge.mjs` and publish the
Forges again (see "The Forge's pages" above).

A card can have several effects. Tick **Write the card's effect text from these effects** and
the Forge writes the rules text for you, so it always matches what the card does.

An **Equip**'s effects happen once it's attached, and its "this card" / "one ally" / "one enemy" is the character it's equipped to (no choice; the Forge writes "the equipped character").

A leader's **passive** effects apply while it's Dormant. Its **Awaken** condition is any one of: N+ (clan) characters, Authority N, Morale N or less, the opponent's Morale N or less, N+ cards in the Gutter, Influence N or less, turn N or later, N enemies KO'd, N cards PLUNDERED, N Hustles played or N PROMOTES this game, N or fewer cards in the opponent's hand, or N won coin flips / die rolls this game (`luck`: every flip or roll your cards win counts, LOADED DICE re-rolls included; the game shows LUCK n / N over the leader).

Something that can't be built from these blocks needs code: add a new block in both engines, or
a hand-written effect key (the way the placeholder Lions cards work).
