# AlleyWay Brawlers

- `godot/` — the game: a Godot 4.7 desktop client (menus, duel, tutorial). See `godot/README.md`.
  Windows builds go to `builds/` (export preset "Windows Desktop").
- `assets/` — master copy of all art and audio. Godot copies it in with `godot/tools/sync_assets`;
  the server serves card images, card backs and sounds (`assets/sfx`, see its README) to the game, which
  downloads new or changed ones at start-up (no new build needed).
- `shared/` — card catalogue (`cards.js` + generated `cards_forge.js`), the server's copy of the rules
  (`duel/DuelState.js`, must match `godot/scripts/duel/duel_state.gd`; the golden test checks) and the
  server CPU (`duel/DuelAI.js`, matches `duel_ai.gd`). `game_version.json` = latest/minimum game version.
- `backend/` — Node/Express/Socket.io + Postgres. Runs on the Linux server (192.168.0.200) as the
  `alleyway-backend` systemd service, public at https://play.alleywaybrawlers.com (Apache proxy; the older https://alleywaybrawlers.duckdns.org
  still works: builds before 0.9.140 call it).
  It is the authority for auth, economy, matches (online and CPU) and decks.
  Never move reward/currency/card logic into the client.
  Pre-launch, every player gets every clan's starter deck (`GIVE_ALL_STARTERS` in `backend/routes/onboarding.js`):
  turn it off for the launch wipe. A changed starter (`shared/clans.js`, then `node tools/make_starters.mjs`) reaches those who have it by itself, as the
  server starts (`backend/economy/starters.js`): an untouched deck becomes the new one, a player's own stays and gets the new one beside it.
  News emails (new seasons, new cards; opt-in, signed one-click unsubscribe, the provider's daily limit) are
  `backend/utils/news.js`, queued by `season.mjs end --apply` and `sync_cards.mjs`.
  Crafting (Dust), achievements, the daily reward and the leaderboard live in `backend/economy/`. The privacy
  policy and terms are pages on the server (`backend/routes/legal.js`): keep them true to what the server stores. Database changes go in a `db/migrate_*.sql`
  file (idempotent) listed in `db/migrate.js`, which applies them when the server starts.
- Animated card art: a card's `artFx` ({kind: fire|neon|energy|storm|fog|stars|wisps|glitch (light only) or water|heat|sway|drift (small warps), amp, speed, mask,
  key, tol, sparks, spark, tint, parts: embers|ash|snow|rain|bubbles|motes, partsAmt, partsColor}, the Forge's "Art animation"
  section) drives `card.gdshader`'s `art_anim` uniforms through `UI.art_anim_fx` (every card material goes through `UI.rarity_fx`).
  That's now only the fallback: a card with layers in `assets/live` is living art (`scripts/ui/live_art.gd`, `card_live.gdshader`, which shares
  `card_core.gdshaderinc` with `card.gdshader`): its picture as a relief, with Blender-made effects placed by its own line in
  `godot/data/live_art.json`. New or repainted cards: `tools/live_art/set_lines.py` + `make_layers.py` ("Living art" in `docs/CARD_PIPELINE.md`).
  The painted fire itself burns (`flame`, `burn` in a card's line, found by `tools/live_art/burn.py`): never flames drawn over painted ones.
  Every card needs an `artFx`, or it has no animated version to own (the import warns). Photosensitive mode lets them move too, their flashes held back (`card_core.gdshaderinc` `calm`;
  `tests/calm_test.tscn` measures every card's flashing, on a screen). Only owned animated versions move (`backend/economy/animated.js`: crafted for Dust, bought for Contraband; `Game.anim_card`,
  the match profiles' `anim`); the Card Library's big card shows it still, with a SHOW ANIMATED switch.
- New cards come from the Card Forge (or Card Forge 2, more art storage): `node tools/import_forge.mjs <zip>`, then on the server
  `node backend/scripts/sync_cards.mjs` (see `docs/CARD_PIPELINE.md`; everything to do for them, from smoothing the picture to foes' decks: "New cards, step by step" there).
  CPU opponents' decks (`godot/data/cpu_decks.json`, `shared/cpuDecks.js`; offline `near_decks.gd next_rival`): 24 a clan, each its own mix, holding every card between them (the Neutral
  ones dealt round all the clans' decks) and dealt like a shuffled pack; each is played by a character of the clan who isn't in it (`rival` in the data: their card's name, picture and line, `cpuDecks.js rivalProfile` /
  `near_decks.gd rival_profile`, said at the start by `duel.gd _rival_says`; pictures: the tour's `--rivals`); written by the import (`tools/make_cpu_decks.mjs`, which goes by how cards do in CPU games, `tools/card_odds.json`). Story
  Mode's foes and the bosses have set decks instead: `tools/foe_decks.mjs` (`--bosses`) puts new cards in those. Clans come from the card data
  (`shared/clans.js`): no code names a clan, except Neutral (`NEUTRAL`: cards for any deck, no clan of their own;
  a deck holds its leader's clan and Neutral cards only). `node tools/balance.mjs` reports how each card does.
  The Forge's own page is made here (`tools/forge`; built with fresh CPU numbers by `node tools/build_forge.mjs <folder>`, published over both artifacts:
  "The Forge's pages" in `docs/CARD_PIPELINE.md`). A new effect setting also goes in `tools/forge/clean_effect.mjs`, or the import drops it (`forge.test.mjs` checks).
- RESCUE (the coming clan's rule, `_rescued` in both engines: a character attacked and still standing, or stood back up by a card of its side): triggers `rescue`, `dormant_rescue`,
  targets `rescued`, `fallen` (the one just Downed), `rescued_ge`, per `rescues`, awaken `rescues`; shown by `duel.gd _ev_rescue` (a cape sweeping over it: `duel/rescue_fx.gd`; `juice_preview.tscn -- <folder> rescue <clan>`), only to a side with something that goes by it
  (`_counts_rescues`); test `shared/duel/rescue.test.mjs`.
- Rules changes go in both engines; re-run `godot/tests/export_golden.gd` + `shared/duel/engine.test.mjs`.
- Code is edited on both the PC and the server: `git pull` before starting, push when done.
  `node tools/deploy.mjs` pulls + restarts the server over SSH (host `alleyway`, see "Deploying" in
  `docs/CARD_PIPELINE.md`); every push runs the tests (`.github/workflows/tests.yml`).
- Game updates: small code updates ship as patches (`tools/make_patch.mjs`, `godot/scripts/patcher.gd`,
  which must stay the first autoload), downloaded a piece at a time and gone on with after a dropped line (`update_fetch.gd`, `tests/update_test.tscn`);
  see "Game versions and updates" in `docs/CARD_PIPELINE.md`.
  The Mac build (`tools/build_mac.mjs`) gets its own patch each update too: `make_patch.mjs <godot> --macos`.
- Bosses' and Story foes' main cards are animated for everyone in the match (`shared/turf.js bossAnimated`).
- Turf Defense (2 players vs a clan boss): bosses, levels, lines and rewards in `godot/data/bosses.json`
  (the server reads it via `shared/turf.js`); matches `backend/socket/coopMatch.js`, rewards `backend/economy/turf.js`. Every level has its own deck.
- Story Mode (six campaigns, alone or co-op): the whole story, its fights, decks, scenes, choices and rewards are data in
  `godot/data/story.json` (its `_about` explains the format; the server reads it via `shared/story.js`). A campaign is eight missions
  (number = `chapter` everywhere, `level` in co-op) and two endings: `step` 1-5 is how far in, `from` what leads there; the questions
  ("ask") at the end of missions 1, 3 and 7 pick the road, mission 5's the ending. Progress, the way gone, endings, percent and rewards:
  `backend/economy/story.js` (`story_progress`, `story_runs`, `story_endings`; choices come in by `POST /api/story/choice`). Finishing a campaign gives its prize card, once
  (`prize` in the data, `shared/storyData.js`, `givePrize`; those who finished before there was one get it as the server starts): in no pack, never crafted, scrapped or sold, as a boss's.
  Each of its two endings wins a leader of the clan, the first time it's seen (`leaders` in the data, `storyLeader`, `giveLeader`; `ui/leader_won.gd` shows them): only an
  ending gives them, but for those in `also_in_packs`. Every clan has three leaders; who leads a deck is changed in the deck builder (`ui/leader_picker.gd`). Matches
  `onlineMatch.js` alone / `coopMatch.js` with a partner (boss id `story-<clan>`); co-op has no phases, only far bigger numbers
  and 20 more cards in the foe's deck (`more`), and counts as each player's own clear, open to them yet or not. Every mission is a fight of its own:
  its foe's deck (`decks`), its `twist` (events both engines run, `_twist`; or an effect in the arena's place; shown by `turf_show.gd twist`), how
  strong the foe is (`solo`, `coop`) and what they say (`lines`; during the match `duel/foe_talk.gd`, balloons by their plate, words only; the Turf
  Defense bosses too; `tests/foe_talk_test.tscn` checks they fit). SKIP goes from the opening comic straight to the fight; together once both ask
  (`coop:scene` / `coop:go`, `duel.gd _coop_comic`); the mission panel's OPENING COMIC: OFF (`story_comic`) asks by itself. Screen `screens/story.gd` (the map of roads) over the city, filmed
  (`ui/city_view.gd`, `tools/blender/make_city.py` + `render_city.py`, `assets/city`, `data/story_city.json`); its traffic, train, boats, walkers, gulls and
  searchlights are the game's (`ui/city_life.gd`, their looks and ways `tools/blender/city_traffic.py`).
  Scenes are comic pages (`ui/cutscene.gd`, `comic_panel.gd`, `comic_balloon.gd`, `comic.gdshader`) drawn from the card art and the
  painted city; `godot/data/comic.json` has where each card's face is, places' pictures, lettered sounds. No filmed 3D cutscenes
  (tried, removed on request: they didn't match the game's comic look). Balance, of the bosses too: `node tools/foe_odds.mjs [games] [solo|coop|turf|all] [clans]`
  plays them all out and compares with how often each should be won (`WANT`; after card or rules changes too).
- 3D models are built by the scripts in `tools/blender`, never edited by hand (list in `godot/README.md`, "3D models"), then sync_assets.
  Finishers, totems and arena props go by the clan's / arena's data; materials named "S|brick|tint", "Glow|colour|strength"... become the
  game's own shaders (`Stage3D.skin`). Phones get no sets (`LEFT_OUT` in build_android.mjs).
- 3D arenas: matches play in the arena's set, filmed: Blender (Cycles) renders it once from the game's camera and the game lays that picture on the
  arena's simplified shapes (`godot/scripts/duel/arena_3d.gd`, `film3d.gdshader`, `assets/film/`); what moves, the props that break and the flames
  are live, and it's clickable (`arena_touch.gd`). The set: `tools/blender/set_places.py`, `set_table.py`, `set_rim.py`; the filming: `render_arena.py`
  (each arena's light and floor: its line in `LOOKS`), `film.py`, `develop.py`; the small things lying about everywhere, menu rooms' too, `set_fine.py` (a list per place), and the cities' people, cars, boats and stalls `set_life.py`. Nothing loud or written goes under the cards. The same film seen flat is
  `assets/arena_1v1_<id>.jpg`, for phones and "3D Arenas" off (its lights: `tools/arena_spots.mjs` → `arenas.json` `fx`). Steps to film one again:
  `godot/README.md`, "3D models". Which way everything filmed faces is kept beside it (`_n.webp`; `_pn`, `_qn` for the people), so the game's own lights (fires, hits, the
  mouse's in a menu) fall on the side of things that's toward them: `caught.gdshaderinc`, in the rooms and arenas both. The turf map is a 3D city, filmed too (`ui/turf_3d.gd`; its boats, smoke, volcano, gulls and helicopter `ui/turf_life.gd`, `make_turf_life.py`; `set_turf.py`, `render_turf.py`, `tools/turf_places.mjs`). A new arena: its set, its `LOOKS` line,
  filmed, and a district in `set_turf.py` + `stage.json` `turf.districts` (until then the turf map falls back to its painting).
  `tests/arena_preview.tscn` photographs them (`throw`: the loose things).
- People in the arenas (a crowd that reacts to the match and to Crowd Hype, some at work, some passing, cars at the FFA crossroads): `godot/scripts/duel/arena_folk.gd`, a line each in
  `tools/blender/clips.py` `ARENAS` (their moves: `cast.py`), filmed by `render_arena.py` "folk", frames `assets/film/<id>_p.webp` / `_q.webp`, places `godot/data/clips.json`
  ("The arenas' people" in `godot/README.md`). Only for show; clicks on them are passed on like the scenery's (`arenaPlay.js` "folk"). Nobody stands where cards go (3.4 m either side of the middle).
- The arenas' animals (rats, cats, birds that fly off at a big hit, penguins, crabs, moths...; other ones in winter and at Halloween): `godot/scripts/duel/arena_critters.gd`,
  who lives where `godot/data/critters.json` (a new arena: its line there, and its ground: `tools/blender/critter_ground.py` + `tools/make_critter_ground.mjs`), models
  `tools/blender/make_critters.py`. Only for show, never under the cards; each device has its own (nothing is passed on).
- The arenas' loose things (1v1: chips, cans, skulls... to pick up and throw; the other player sees it, scenery clicks too): `godot/scripts/duel/arena_loose.gd`,
  `godot/data/loose.json` (a new arena: its line there), models `tools/blender/make_loose.py`, passed on by `backend/socket/arenaPlay.js` (`mp:arena`; the same
  checks in `near_match.gd`). Only for show: it never touches a match's rules, and muting a rival stops theirs.
  They fly and lie under the cards, never over one, and never take a click on a card or right beside it (`duel.gd _arena_free`).
- Nearby play (no internet: Wi-Fi, a hotspot or Bluetooth tethering; 1v1 or a free-for-all of up to 4, no rewards): one device hosts.
  `godot/scripts/near/`: `near.gd` (`Net.near`: the party, the links, codes, finding games; `Net.send` goes to it while a party is on),
  `near_match.gd` + `near_view.gd` (the match and what each player may see: the same as `onlineMatch.js` / `ffaMatch.js`, so change them
  together), `near_decks.gd` (decks and names kept on the device; checks other devices' decks), screen `screens/nearby.gd`. The starters it
  offers are `godot/data/starters.json`: `node tools/make_starters.mjs` after changing one in `shared/clans.js`. Tests: `tests/near_test.tscn`, and
  `tests/near_bot.tscn` (several copies of the game on one PC). Godot has no Bluetooth of its own: a direct link needs an Android plugin.
- Daily Puzzle (one board a UTC day, one turn to win it): boards and answers `shared/puzzles.json`, made and checked by
  `tools/make_puzzles.mjs` (after card or rules changes: `--check` drops the ones that no longer work, then run it to fill up); rules and which day gets
  which `shared/puzzles.js`; tries, pay, the days in a row, the hint `backend/economy/puzzle.js` (numbers at its top), which plays the winning moves over.
  Both engines lay a board out with `loadBoard` / `load_board` (cards made in the same order: the moves name them by uid). In the game `duel/puzzle.gd`.
- Ghost matches (nobody in the 1v1 queue: another player's active deck, played by the CPU): `backend/economy/ghosts.js` (whose, how soon, how many: at its
  top), offered and played in `onlineMatch.js` (`offerGhosts`, `startGhost`, mode `cpu_ghost`: a hard CPU, no Rank Points, `GHOST_REWARD_SCALE`), the tray in
  `screens/matchmaking.gd`, the look `ui/ghost_look.gd` + `ghost.gdshader`. Owners can rest theirs (`players.ghost_on`, the profile's DECKS).
- Deck records (won, lost, the last ten, and against each clan, players apart from CPUs): `backend/economy/deckRecords.js`, table `deck_matchups`; shown by
  `ui/deck_record.gd`. Editing a deck keeps its record; only the player starts it again.
- Rivalries (two players' record in the 1v1 opening, a little more XP at stake): `backend/economy/rivalry.js`, from the matches table.
- Events (what's on: a holiday's present a day, jobs and prize; the season's track, for everyone): all of it is data, `godot/data/events.json`, which the
  server reads (`backend/economy/events.js`, `routes/events.js`, table `player_events`); the page `ui/event_page.gd` opens by itself once for each new event, then
  from its tag on the main menu. Titles, card backs and covers won there aren't stored, they're worked out from what the row says was taken: never change a track or
  a gift list that has been live, only add. A season's end pays what was left on its track (`settleSeason`), a holiday's what was finished and not claimed (`settleOver`). Card backs `tools/blender/render_backs.py`.
- Ranked seasons: `backend/economy/seasons.js` (numbers in `season_settings.js`, each season's prize card (Kingpin and Legend) in
  `shared/seasons.js`), `godot/scripts/ui/seasons.gd`. Rewards go by the highest rank reached, claimed in the game; a new
  season drops every rank two. Season 0 runs until launch. End one with `node backend/scripts/season.mjs end --apply`.
  Each season's highest rank (Street Tough and up) gives a title and a picture border (`seasons.honours`, worn as "season:N" in
  `players.title` / `players.border`; `UI.season_border`, `season_border.gdshader`).
- Arena effects: an arena's `bonus` in `godot/data/arenas.json`, for both sides, on every arena but the Back Alley and Rooftop
  (effect kinds stronger, ATK/DEF, direct attacks, Authority / a card / Morale each turn; `_arenaBoost` in both engines);
  `backend/utils/arenas.js` puts it in a match's rules (`arena_bonus`) in every mode but Ranked. A new arena picture also needs
  its small copy (`assets/arena_thumbs`, for the roulette and turf map) and its neon spots (`godot/data/neon_zones.json`):
  `godot/tools/make_arena_thumbs.gd`, then sync_assets. Backdrops (.jpg) are placed by `UI.tex_size` (1536 wide), not their real size.
  An arena's `light` (colour, where it comes from, strength) lights every card (`CardView.scene_light`, card.gdshader's
  `scene_light`; big effects flash theirs via `_light_burst`). Matches open with a leader face-off (`duel.gd _match_intro`,
  the first events wait on `_intro_on`; `-- --no-intro` skips it). Mid-match weather: an arena's `weather` list; the
  server plans the fronts into the rules (`backend/utils/weather.js` → `rules.weather`), each with its effect from
  `godot/data/weather.json` (arena-effect kinds; none in Ranked or challenges), applied by both engines (`_weather`);
  `duel.gd WEATHER` draws them. Big moments leave marks on the board for a few turns (`duel.gd _scar`); card faces
  sit behind their frame's window (card.gdshader `parallax`, `UI.card_material(..., face)`). The 1v1 board has a slight table
  perspective (`duel.gd _depth`: the far rows smaller and closer together; cards size to their home slot, `CardView.depth_at`).
- Menu backdrops: `assets/bg_<screen>.jpg` (+ `assets/film/bg_<screen>_z.png`, its depth) by `UI.background` / `living_bg.gd` / `room.gdshader` (what's behind its wires and railings as it
  leans: `_u.webp`, `tools/live_art/make_under.py`, after every new film of a room); every one is
  filmed by `tools/blender/render_rooms.py` (people go about and work in them, fires and steam move: `tools/blender/clips.py` `CLIPS`, `STAY`, `STEAM`, `data/clips.json`; what sways, in the arenas too: `sways.py`, `assets/film/*_s.png`,
  `sway.gdshaderinc`; see "People in the rooms" in `godot/README.md`) (the main menu's alley, `menu_background`; the battle modes' rooftop, `arena_rooftop`; the waiting rooms' yard,
  `arena_lobby`, too), with the game's own cards, packs and card backs in them (`set_cards.py`, by listing `assets`; people's portraits by `comic.json`'s
  faces). A painting standing in for one gets its depth from `tools/live_art/make_rooms.py`. The TURF MAP sign's city: `tools/make_turf_sign.py` (a new district: run it again). Icons: `assets/icons` (`render_icons.py`), shown for
  the emoji in `UI.SIGNS` at the start of a button or heading, or with `UI.icon` / `sign_line` / `purse`: don't put bare emoji in the interface.
- The pack opening (`ui/pack_opening.gd`, `pack_3d.gd`, `pack_stage.gdshader`): sat at a table, the pack put down on the mat, picked up, torn by hand (the strip goes as far as it's
  pulled), its cards face down on the mat, an edge lifted for a peek. The table is filmed twice from the same set (`render_rooms.py` `stall`: `pack`, lit where the pack is, for the game to
  colour; `pack_lamp`, by its own lamps): film both together. Pictures: `tests/screens_tour.tscn -- <folder> <server> --hands`. Nothing in it decides what's in a pack.
- The picture the window opens with (`godot/boot_splash.png`, the same as `screens/boot.gd` lays it out) and Android's layered icon (`godot/icon_fg.png`, `_bg`,
  `_mono`) are made by `tools/make_boot.py` out of the alley, the title and `icon.png`: run it again when one of them changes. Only a full build changes them.
- UI conventions: big panels carry the comic's dots in a corner (`Plate.dots`, `assets/ui_dots.png` from `tools/make_dots.py`; glass draws its own); a row of
  tabs is made with `UI.tab`; `UI.about(words)` picks the picture for a message, a note or an achievement; What's New is `ui/whats_new.gd`. Panels open/close with `UI.pop_open` / `UI.pop_close`; wait for an animation with `await UI.ended(tween)`, never
  `await tween.finished` (it froze matches: a tween that's over already, or cut short, never says so); text sizes snap to `UI.TYPE_SCALE` (two faces:
  Barlow Condensed display, Barlow body, `UI.font_of`); phone haptics via `Game.buzz` (Android, vibrate permission since 0.9.172).
- Profile showcase (3 cards a player picks, on their profile and under their leader in the VS screen): `backend/economy/showcase.js`
  (`players.showcase`, owned cards only), `PUT /api/profile/showcase`, match profiles' `showcase`. Each can be shown animated or in a cover its owner has.
- A player's picture and background (behind their name on the profile and on their panel in a match): `players.avatar`, `players.banner` (an owned card's art,
  an arena, a clan's picture, none; NULL: their picture's own), chosen in `ui/plate_picker.gd` (the profile's CUSTOMIZE), drawn by `ui/player_banner.gd`, checked by
  `achievements.js mayUseBanner`; near matches pass them on too (`near_decks.gd clean_profile`).
- Long lists of cards: sorted by `ui/card_sort.gd` (`picker`, `sorted`), filled a few a frame by `ui/tile_fill.gd` (`TileFill.into`: never a loop of `CardTile.make` over a
  collection), searched with `CardDB.search_hit` (words, a rarity, "atk>1500", "cost:3"). `tests/hover_test.tscn` checks all three. Long JSON answers go out gzipped (`backend/utils/squeeze.js`).
- NEW! on cards a player hasn't looked at yet (deck builder, Card Library): `player_inventory.seen`, `Game.is_fresh` / `Game.looked_at` (`POST /api/profile/inventory/seen`), drawn by `ui/card_tile.gd`.
- The deck builder's helpers: `ui/deck_maker.gd` picks AUTO-FILL's decks a card at a time (how many of each Authority, Hustles, Ambushes, the clan's own, Strivers whose next
  levels are owned, what works together: read from the cards' effects, no card or clan named) and orders the collection by SUITS THIS DECK (`CardSort.SUITS`); `ui/try_hand.gd` is TRY A HAND.
  A new effect or condition that other cards could feed: its tag in `DeckMaker.tags`. `tests/deck_test.tscn` plays its decks against the starters.
- The wanted list (up to 20 cards a player is after: first in the auction house, called out when a pack has one): `backend/economy/wanted.js` (`players.wanted`, `PUT /api/profile/wanted`),
  `Game.wants` / `Game.want`, asked for in the Card Library, the paper on a card `CardTile.wanted`. A pasted deck code whose cards aren't all there offers to craft them
  (`deck_builder.gd _craft_bill`, `_craft_missing`). Counted words ("1 card", "2 cards") are `UI.many`, never "card(s)".
- Audio: adaptive music `Game.sound.layer` (duel.gd `_heat_music`, loops `music_layer_*`; never muffled: removed, it sounded broken); big hits layer
  `thump` + `debris` (duel.gd `_hit_layers`). No voices or announcer (tried in 0.9.173, removed on request: don't add them back unasked).
- The turf map (weekly clan control of districts = the arenas) is `backend/economy/territory.js` + `screens/territory.gd`;
  veteran cards (three mastery quests per card, `godot/data/veteran_quests.json`, counted by the server from match events
  → bronze / steel / gold) are `backend/economy/veterans.js`. How they look: `ui/veteran_look.gd` + `card_core.gdshaderinc`, by the clan's style in
  `godot/data/veterans.json` (metalwork `tools/blender/render_veterans.py` → `assets/veteran`). Only a border: nothing is drawn on the card's picture (scars and
  figures stepping out of the frame were removed on request: don't add them back unasked). A new rank is forged on after the match (`ui/veteran_forge.gd`). Pictures: `tests/veteran_preview.tscn`. Each veteran's KOs hang on it on a tag
  (`ui/ko_tag.gd`, `assets/veteran/tag.webp`): the server's count (the match profiles' `vet_kos`), counted on in the match by the same rule
  (`duel.gd _count_ko` = `track()` in veterans.js: change them together).
- The attack forecast (`duel/forecast.gd`, its tags `forecast_tag.gd`): what an attack would do, worked out apart from the rules, so change it with
  `duel_state.gd`'s attack code; `tests/forecast_test.gd` plays every sure one out.
- Shaders and sounds are readied at start-up, so nothing hitches mid-match: a new 2D shader goes in `ui/warm_up.gd`'s `SHADERS`, a duel sound in
  `duel.gd SOUNDS`. Slow frames: `tests/screens_tour.tscn -- <folder> <server> --hitches`. What's in memory and how long each screen takes to
  open: `--round-menus` (`--pictures`: what's kept), `--soak=<secs> --memory` for matches. Pictures aren't kept for good: `UI.tex` lets go of the rooms and arenas used longest ago (`KEEP_MB`), `CardDB.art` of
  cards (`KEPT`), and a card tile in a scroll box has its picture only while it's near the view (`ui/tile_watch.gd`; `tests/hover_test.tscn`). A screen's room
  starts loading as the wipe begins (`Game.go`, `Game.ROOMS`, `UI.prefetch_room`); take a prefetched file with `UI.fetch`, never `load`. Delays that touch a node: `UI.later(node, seconds, callable)`.
  The tour also prints "FIT" for words out of their box, over others or off the screen (`tests/fit_check.gd`; `--tight`: the longest names). `tests/scripts_compile.tscn` compiles
  every script and shader. Where a card's face is (`comic.json` `faces`, for new characters: `tools/live_art/find_faces.py`) frames it on comic pages, entrances and Play of the Match.
- Crowd Hype (the D to S meter in 1v1): one count kept by both sides, `godot/scripts/duel/hype_count.gd` and `backend/economy/hype.js` (change them
  together: the golden test compares them), numbers in `godot/data/hype.json`. No rule reads it; the server pays Karat for the best rank
  of a match (`settle`), and a daily quest and achievements go by it.
- New players: the tutorial (`godot/scripts/duel/tutorial.gd`: six lessons, cards picked by what they are, no card or clan named), then "First steps" on top of the
  main menu's quests (`backend/economy/first_steps.js`: tutorial, pack, win, Story mission, level; order, rewards and where GO leads are there),
  then the coach's tips in their first matches (`duel/coach.gd`). `tests/tutorial_smoke.tscn` (`--clan=`), `tests/coach_test.tscn`; pictures: `tests/screens_tour.tscn -- <folder> <server> --newcomer`.
- How each clan plays (How to Play's THE CLANS, a line by each leader in CHANGE LEADER, the website's clan pages): the words are `GUIDES` in `shared/clans.js`
  (a plan, how to play against it, a line for every leader: `make_starters.mjs --check` fails without one), which the game gets in `data/starters.json`; drawn by
  `ui/clan_guide.gd`, which works a clan's own keywords out from the cards. Look the words over after changing many of a clan's cards. Pictures: the tour's `--guide`.
- Crews (up to 20 players; influence won on the turf map counts for the crew too: a weekly goal that pays its members, its standing, the
  districts it leads): `backend/economy/crews.js` (every number at its top) + `routes/crews.js`, `screens/crew.gd`, `ui/crew_badge.gd`.
- Crew battles (two crews drawn against each other Monday to Monday, UTC; a street gang when there's no crew to be had): `backend/economy/crewBattles.js`
  (every number at its top: attacks, stars, pay), `screens/crew_battle.gd`, `ui/crew_clash.gd` (the two badges). An attack is a match against a rival
  member's own deck, played by the CPU (`onlineMatch.js`, mode `cpu_crew`); online wins over a rival's member take a star too. An attack is written down as it
  starts, so quitting loses it; one lost with the server is given back.
- Variant covers (a card's picture printed another way: a comic book, noir, stained glass...): styles, prices and which mastery level gives one in
  `godot/data/variants.json`, read by both sides; `backend/economy/variants.js` (bought for Contraband, or a free cover from a mastery level or an achievement's
  `reward.cover`), the printing `card_cover.gdshaderinc`, the look `ui/cover_look.gd`, choosing one `ui/cover_picker.gd` (the Card Library). A new style: its
  line in the data and its look in the shader (`face`: true when it needs to know where the card's face is); every card has it at once; pictures: `tests/cover_preview.tscn`. In a match both players see them (the profiles' `covers`);
  a card that's only a picture there (a Gutter's top, cards to choose from) is dressed by `duel.gd _look_of` / `_dress`, never drawn bare (`tests/looks_test.tscn`).
  A Striver's cover is its whole line's: got, worn, sold and priced (by the rarest level) as one (`variants.js coverable`'s `line`, `cover_picker.gd line_of`).
  A bought cover can be sold with a copy of its card in the auction house (`auctions.cover`): the buyer gets it, the seller hasn't it any more (they can
  get it again); one that's only earned (`buy`: false) can't.
- Leaders show damage: when a leader itself is attacked (its Influence, or in a brawl once it's on the field; never for Morale lost) its card and the
  picture on its plate are slashed, inked and scorched, a mark at a time (`duel/leader_hurt.gd`, `wounds.gdshaderinc`; `duel.gd _leader_left`, `_hurt`). Only a look.
- Seasonal arenas (winter, Halloween: `godot/data/holidays.json` says when, and what falls): every arena, and the main menu's alley, filmed again with
  `tools/blender/set_season.py` (`docks@winter`), and fetched by the game as packs while it's on, from the menus (`scripts/holiday.gd`;
  `backend/utils/holiday.js`: `HOLIDAY=winter|off` in .env forces it). Ask `Holiday` for an arena's film, picture or line, never the everyday file by hand.
  Who's where on a sheet of people comes with the pack (`<film>_p.json`; else `data/clips.json`: ask `ui/clip_list.gd`), and a sheet of another size than its list says shows nobody.
  Making and sending the packs: `tools/make_holiday.mjs`, `node tools/deploy.mjs --holiday` ("Seasonal arenas" in `godot/README.md`).
- Game feel in a match: cards by their weight (`duel/weight_fx.gd`; what a landing throws up is an arena's `ground`, how its sounds ring
  its `echo`, both in `arenas.json`), each clan's knockout (`duel/ko_fx.gd`) and its Legendaries' comic entrance (`duel/clan_entrance.gd`,
  `data/entrances.json`), a Striver going up a level (`duel/evolve.gd`, `evolve_page` / `_crack` / `_fire.gdshader`: its old form cracks a beat per level, what's of its clan
  round it by `entrances.json`'s `kind`; gold at level 4; calm in Photosensitive mode), Play of the Match before the results (`ui/play_of_match.gd`; the turn is picked in `duel.gd _note_play`,
  from what both players' games see only, so they pick the same one: `tests/play_test.tscn` checks).
  `tests/juice_preview.tscn` photographs them (`evolve <card>`, `--foe`, `--calm`; in a free-for-all: the tour's `--ffa-only --evolve=<card>`).
- The auction house (players sell cards for Karat): `backend/economy/auction.js` + `screens/auction_house.gd`, every number
  (price floors and ceilings, fees, level / account-age limits) in `backend/economy/auction_settings.js`. Sales that look like one
  person trading with their own accounts get flagged: `node backend/scripts/auction_report.mjs` on the server.
  Its dealers (made-up sellers, tagged DEALER: new random lots each day at midnight UTC, some animated or in a cover; what they sell for leaves the
  game): `backend/economy/dealers.js`, numbers in `DEALERS` in the settings. `auctions.anim`: a lot that comes with its animated version (dealers' only).
- Level emblems (`assets/levels`, `render_levels.py`; the first set is kept in `assets/levels/old`), rank emblems (`assets/ranks`) and the Contraband screen's bundles (`assets/contraband/<how much>.png`) are Blender's: `tools/blender/render_ranks.py`,
  `render_contraband.py`. What a bundle holds and costs comes from the server (`bundles`, `backend/routes/shop.js`); the screen works out "more for the money" itself.
- Steam (`docs/STEAM.md`): GodotSteam in `godot/addons/godotsteam`, `godot/scripts/steam.gd` (on only in the "Windows Steam"
  export, feature `steam`, or with `--steam`); server `backend/routes/steam.js`; `tools/steam_build.mjs` builds and uploads.
- Android (`docs/ANDROID.md`): `node tools/build_android.mjs <godot>` (lighter pictures, from a copy in `builds/android_project/`),
  `node tools/deploy.mjs --build-android`; touch controls in `godot/scripts/touch.gd`, `Game.mobile()` for phone-only behaviour,
  no black bars via `godot/scripts/widescreen.gd` (the 1920×1080 frame centred, `Game.wide.margin`). The menus are laid out
  lower on a phone (1920 × 1080 down to 864, so all of it is up to 25% bigger): a screen's `_low()`, then `UI.frame()`, `UI.cut()` and
  `UI.low(full, lowest)` in place of 1080 and fixed places ("The screen" in docs/ANDROID.md); a PC never changes. Android gets its own
  patch each update too: `make_patch.mjs <godot> --android`. Phone notifications (Firebase Cloud Messaging): server
  `backend/utils/push.js` (`FCM_SERVICE_ACCOUNT` in .env), game `godot/scripts/push.gd`, the APK's plugin `android/alleyway_push`
  (built in by build_android.mjs when its `google-services.json` is there); see "Phone notifications" in docs/ANDROID.md.
  A phone with the game minimized is away, not gone, in a match (`backend/socket/away.js`).
- Logins: `backend/utils/sessions.js` (every token is made and checked there, nowhere else). One lasts `JWT_EXPIRES` (7 days) and the game asks for a
  fresh one each time it starts (`/api/auth/renew`); a new password ends the ones from before it (`players.sessions_from`). In the game, only a refusal
  with the code `signed_out` signs a player out (`Game.login_ended`, `check_login`): a server that can't be reached never does (`boot.gd _cant_reach`,
  `main_menu.gd _until_back`), and a GET that failed is asked once more (`api.gd`). A screen that couldn't get what it
  needs says so with TRY AGAIN: `Screen.couldnt_load(answer)`, never only a toast over an empty room. Test: `tests/login_test.tscn`.
- Matches go on through a restart of the server (every update is one): `backend/socket/keep.js`, for all three kinds of match (`freeze` / `thaw` in
  `onlineMatch.js`, `ffaMatch.js`, `coopMatch.js`; table `live_matches`). They're written down on SIGTERM as their decks, seed, rules and moves, and played back
  before anyone can connect; one that comes out different (the update changed a card or rule in it) or that nobody comes back to is called off, for nobody's loss.
  So anything new that changes a match's state must go through its record's `actions`, and anything new kept on a seat into `SEAT` in keep.js. The game asks for
  its match with its id (`…:resync {matchId}`): one that ended while the player was away gives them its result (`late`), else `…:none` (`duel.gd on_match_gone`).
  Tests: `keep.test.cjs`; with real games, `online_bot.tscn -- <email> <mock server> --autoplay --restart`.
- The server waits for a database that's still starting (`migrateWhenUp` in `backend/db/migrate.js`).
  Battery: `Game.battery_saver()` / `Game.fps_target()` (phones: 30 or 60 fps, 10 when idle in the menus, no
  frosted glass with the saver on); keep phone-only costs behind them.
- The website (https://alleywaybrawlers.com, `website/README.md`): the game server sends it too. Addresses in `backend/routes/site.js`,
  pages in `backend/site/pages.js`, built from the game's own files (`backend/site/data.js`: cards, clans, keywords, How to Play,
  patch notes), so it names no clan and needs no upkeep for new cards. Styles, script and screenshots in `website/`
  (`tools/site_shots.mjs` retakes the screenshots); `node tools/site_dev.mjs` runs it on the PC; test `backend/site/site.test.cjs`.
  It shows nothing about players and loads no cookies, trackers or files from other sites: keep it so. Visits are counted as
  daily totals only (`backend/site/visits.js`), shown at `/stats` behind `SITE_STATS_PASSWORD` in the server's .env.
- `docs/LAUNCH_CHECKLIST.md` — what changes at launch (the wipe, starters off, 1.0.0, Steam live), in order.
  The wipe is `backend/scripts/launch_wipe.js` (shows what it would do; `--apply` does it). Contraband can't be bought
  until launch: `contrabandSales` in `backend/routes/shop.js`.
- `docs/ROADMAP.md` — the to do / eventually list: bigger features parked for later (not started).
