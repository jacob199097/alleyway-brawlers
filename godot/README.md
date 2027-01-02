# Alleyway Brawlers: Godot client

The game: a Godot 4.7 desktop client with all the menus, the duel and the tutorial. (It began as a
port of an earlier Phaser web client, since retired.) It talks to the game server in `backend/`,
which stays in charge of accounts, currency, cards, decks and match rewards.

## First-time setup
1. Copy the art and audio in from `assets/` (the master copy at the top of the repo). They are
   gitignored here, so the art isn't stored in git twice.
   ```
   powershell -ExecutionPolicy Bypass -File godot/tools/sync_assets.ps1
   ```
   On Linux, run `sh godot/tools/sync_assets.sh` instead.
2. Open Godot. Click **Import**, choose `godot/project.godot`, then press **F5** to play.
3. The default server is `https://play.alleywaybrawlers.com` (the home server behind Apache, so
   friends can play from anywhere). To change it, open **Settings → Server** on the login screen;
   on the home network `http://192.168.0.200:3000` also works.

If a card changes in `shared/cards.js`, regenerate the card data with
`node godot/tools/export_cards.mjs`. Players don't need a new build for card changes: at start-up
the game downloads new or changed cards from the server (`scripts/content_sync.gd`, with a
download screen) and checks its version (see `docs/CARD_PIPELINE.md`).

## Screens
| Screen | What it does |
|---|---|
| Login | Log in, register or reset your password. **Play Offline** gives CPU duels (with your own decks as this device last saw them, or any clan's starter: `near/near_decks.gd`) and nearby play; nothing is saved. |
| Clan select | Choose your starting clan on first login. The server seeds your starter inventory and deck. |
| Main menu | The player bar shows your level, XP, currencies and unread mail. It also has quests (with Claim buttons), Fight, Deck Editor, Card Library, Shop, Profile and Social. **Esc** opens Settings. |
| Fight mode | Casual, Ranked (from level 5), VS CPU or Free-for-all. Every mode uses your saved active deck, which must have 40 cards. **How to Play** starts the tutorial. |
| Story Mode | Six campaigns of eight missions and two endings (`scripts/screens/story.gd`), chosen on a 3D map of the city whose districts light up as you go. Questions in the story pick the road: five missions a time through. Each mission opens and ends with comic pages (skippable; together, once both of you ask), has a foe with their own deck, lines and twist, and is played alone or with a partner. The server keeps every mission and ending, and the percentage done. |
| Tutorial | A guided first duel (`scripts/duel/tutorial.gd`): six short lessons, each learned by playing it (the first character, brawling, blocks and leaders, a Hustle, an Ambush, your own leader awakening), then the match is yours to finish. It picks cards from the player's own clan where it can, simple enough for each lesson, evens out the scripted damage so every clan's match works, and switches effects off except the two it teaches. The main menu offers it once to new players; the server pays for finishing it once (a pack). What it leaves out comes up in the first matches as the coach's tips (`scripts/duel/coach.gd`: one a turn at most, each once, until level 8, off in Settings → Gameplay). |
| Rock-paper-scissors | Decides who goes first. The winner picks. |
| Duel | Uses your deck, leader and promoted forms, and opens a server match session. |
| Post-match | Shows the result, stats, the MVP card, and the rewards from the server. |
| Shop | Card packs with a pack-opening reveal. Rarer cards get more build-up. Contraband bundles are on their own screen. |
| Deck builder | Click or drag cards in and out. Also handles filters, search, the leader slot, several decks and the active deck. |
| Card library | Shows your collection, or every card in the game, with filters and a detail panel. |
| Profile, Mailbox, Social | Avatar and stats; read and delete mail; friends, requests and chat history. |
| Settings | Volume, window mode, resolution, v-sync, FPS cap, FPS counter, and the server address. |

Right-click any card to zoom it.

## Online play
- **Casual Brawl** puts you in the online queue against another player. It uses your active
  deck and doesn't change Rank Points. You can also **Challenge** an online friend from Social.
  Live chat is there too.
- **Free-for-all** (`backend/socket/ffaMatch.js`): a lobby of up to 4 who ready up; the match starts
  when 4 are ready, or after 60 seconds with CPUs taking any empty seats (always 4 players). Every board is on screen,
  each on a corner lot of the crossroads mat (`assets/arena_ffa.png`, its bays measured in `FFA_LOTS` in duel.gd); placement pays (1st a win, 2nd half way, the rest a loss).
- **VS CPU and Ranked run on the server too**, against a server-side CPU (`shared/duel/DuelAI.js`,
  a copy of `scripts/duel/duel_ai.gd`). The server sees the result, so it pays the rewards
  (up to 25 rewarded CPU matches a day). Only Ranked moves Rank Points. Offline play and the
  tutorial still run in the client and pay nothing. The old `/api/match/complete` route (a
  result the client reports) no longer pays rewards.
- **The server runs every online match.** `backend/socket/onlineMatch.js` uses
  `shared/duel/DuelState.js`, a JavaScript copy of `scripts/duel/duel_state.gd`. Clients only
  send moves. Each player gets the events they're allowed to see: not the opponent's hand, deck
  or face-down cards. The server records the result and pays the rewards.
- **Timeouts.** Whoever has to act has 90 seconds; after that the server makes a safe move for
  them. If a player disconnects, they have 45 seconds to come back before losing. Reconnecting
  resumes the match.
- `scripts/net.gd` is the realtime connection: a small Socket.io client over a WebSocket.
- If you change the rules in either engine, change the other too, then check they still match:
  ```
  godot --headless --path godot --script res://tests/export_golden.gd -- golden.json 100
  node shared/duel/engine.test.mjs golden.json   # also checks the server CPU picks the same moves
  ```

## Duel controls
| Action | Input |
|---|---|
| See a card's details | Hover over it |
| Play a card | Click it in your hand for options, or drag it onto a slot |
| Attack | In the Brawl phase, click a glowing character, then click a target: an enemy character, or their dormant leader (always allowed) to hit its Influence. When the enemy has no standing characters (none, or only Downed ones), you can also attack directly |
| Character actions | Click your character to change its position, promote it (Strivers only) or use its ability (Maya Lv.3). A Heavy is played onto one of your characters, which is sacrificed (some Heavies need 2 or 3: click the others after). Any other character can be dropped on one of yours to replace it (orange lanes). Click your Hideout or either Gutter to look through it. |
| Card prompts | Effects that say "you may" or "choose" open a panel. Click an option, or click a highlighted card |
| Next phase | **Space** / **Enter**, or the button on the right |
| Cancel | Right-click |
| Menu (settings, leave duel) | **Esc** |
| Fullscreen | **F11** |

## How it is built
| Path | What it does |
|---|---|
| `scripts/api.gd` | Server requests (`Api.request(method, path, body)`). |
| `scripts/game.gd` | The signed-in player, screen changes, settings, menu music, and loading your deck for a duel. |
| `scripts/ui/` | Shared look (`UI`), the card tile used in grids, and the card zoom. |
| `scripts/screens/` | One script per menu screen. The matching scenes are in `scenes/`. |
| `scripts/duel/duel_state.gd` | The rules, as pure data. Actions go in as dictionaries and every change comes out as an event. These could later run on the server unchanged. |
| `scripts/duel/duel_ai.gd` | The CPU player. It picks one action at a time. |
| `scripts/duel/duel.gd` | The duel screen. It plays each event as an animation. |
| `scripts/duel/card_view.gd` | One card on the board. It tilts in 3D toward the mouse and into its motion, recoils from hits, and flips over in 3D. |
| `scripts/duel/attack_arrow.gd` | The curved targeting arrow. |
| `scripts/duel/forecast.gd`, `forecast_tag.gd` | The attack forecast: what the attack would do to each target, on a tag there while you aim (off in Settings → Gameplay). Worked out apart from the rules; `tests/forecast_test.gd` checks it against them. |
| `scripts/duel/puzzle.gd` | The Daily Puzzle on the table: the server's board, one turn to win it in, tries, the hint, what it paid. The boards are `shared/puzzles.json` (`tools/make_puzzles.mjs`). |
| `scripts/ui/live_art.gd` | Animated cards: the picture as a relief with its own fire, water, lamps... in it (`shaders/card_live.gdshader`, `data/live_art.json`). |
| `scripts/duel/totem.gd` | The clans' 3D totems (`assets/models/*.glb`, made by `tools/blender/make_totems.py`): behind the leaders in the opening, awakenings, Legendary entrances, and the finisher that ends a 1v1. |
| `scripts/duel/turf_show.gd`, `foe_talk.gd` | A Turf Defense boss or a Story Mode foe in the match: entrance, phases, a mission's twist, last words; and what they say while you play, in comic balloons by their plate (`tests/foe_talk_test.tscn`). |
| `scripts/ui/cutscene.gd` | Story Mode's scenes as comic pages, from `data/story.json`: panels (`comic_panel.gd`, `shaders/comic.gdshader`) from the card art and the painted city, balloons (`comic_balloon.gd`), questions. `data/comic.json` has each card's face, places' pictures and lettered sounds. |
| `scripts/duel/weight_fx.gd` | How heavy a card is, and what it throws up where it lands (an arena's `ground`). |
| `scripts/duel/card_bits.gd` | A card's picture cut into pieces that fly, fall or sink. |
| `scripts/duel/ko_fx.gd` | How each clan's KO looks, and the mark it leaves. |
| `scripts/duel/clan_entrance.gd` | A Legendary's entrance: a comic panel that bursts open, by its clan (`data/entrances.json`). |
| `scripts/ui/play_of_match.gd` | The match's biggest turn, whoever's, as a comic page before the results, and SAVE PICTURE. Every player sees the same one (`tests/play_test.tscn`). |
| `scripts/ui/player_banner.gd`, `plate_picker.gd` | A player's background, on their profile and their panel in a match, and choosing it and the picture (the profile's CUSTOMIZE). |
| `scripts/ui/stage_3d.gd` | A 3D place, its light, weather and what moves in it: the base of the arenas and the turf map. |
| `scripts/ui/city_view.gd` | Story Mode's city, filmed: its map's backdrop and the fight screen's strip. Each district's lights come on by themselves; its big wheel and roulette turn, trees, flags and people stir. |
| `scripts/ui/city_life.gd` | Everything that goes about in that city: cars, the train, boats, people out for a walk, a helicopter, an airship, gulls, searchlights, sparks, what the volcano throws up; its smoke and the chimneys' flames are `city_smoke.gdshader`. |
| `scripts/ui/living_bg.gd` | The backdrop of a menu screen: it leans with the mouse, its wet floors waver and its lamps breathe (`shaders/room.gdshader`; how near things slide past far ones is `slide.gdshaderinc`, Story Mode's city's too). |
| `scripts/ui/turf_life.gd` | What goes on over the turf map's city by itself: boats and their wakes, smoke, the volcano, gulls, a police helicopter over the districts being fought over (`shaders/turf_*.gdshader`; the smoke, Story Mode's city's too, is `puffs.gdshaderinc`). |
| `scripts/duel/arena_critters.gd` | The 3D arenas' animals: rats along the walls, a cat, pigeons and crows that fly up at a big hit, penguins, crabs, moths. Which live where, by the season too, and how each goes about: `data/critters.json`. They keep out from under the cards. `tests/arena_preview.tscn -- <folder> alive <arena> --animals` photographs them. |
| `scripts/ui/pack_3d.gd` | The foil pack that the pack opening tears. |
| `scripts/near/near.gd` | Nearby play without internet (`Net.near`): the party, the links between devices, codes, finding games on the network. |
| `scripts/near/near_match.gd`, `near_view.gd` | A nearby match on the host's device, and what each player may see of it. |
| `scripts/near/near_decks.gd` | The decks and name kept on the device for nearby play, and the check of other devices' decks. |
| `scripts/screens/nearby.gd` | The nearby screen: host, join, the party, how to connect. |
| `scripts/duel/hype.gd` | Crowd Hype, the D to S meter in 1v1 matches. It changes no rule of the match. The count is `hype_count.gd`, kept as well by the server (`backend/economy/hype.js`; numbers for both in `data/hype.json`, compared by the golden test), which pays the Karat for B, A and S after an online or CPU match and counts it for daily quests and achievements. |
| `shaders/card.gdshader` | 3D tilt, light sheen and holographic foil (Epic and Legendary) for every card, in the duel and the menus. |
| `shaders/post.gdshader` | Full-screen hit effects: shockwaves, colour split, impact frames, and the red low-Morale vignette. |
| `scripts/sfx.gd` | Sound effects. They are generated in code until real files are added to `assets/sfx/<name>.wav` or `.ogg`. |
| `data/cards.json` | Card data, exported from `shared/cards.js`. |

## 3D models
Everything 3D is built by scripts in `tools/blender` (Blender 5.3; each file's top says how to run it) into
`assets/models` and `assets/surfaces`, then copied in by `tools/sync_assets`:

| Script | What it makes |
|---|---|
| `make_loose.py` | The arenas' loose things, to pick up and throw about: `assets/models/loose_<name>.glb`. Which lie where and how each flies: `data/loose.json`. |
| `make_totems.py`, `make_finishers.py`, `make_props.py` | The clans' totems, each clan's finisher, the arenas' props. `detail.py` bakes their wear, dirt and shine into pictures (Cycles, on the graphics card). |
| `set_places.py`, `set_dress.py` | The arenas' places: buildings, trees, what they're built of (`make_sets.py`: how a set is made). |
| `set_table.py`, `set_rim.py` | What's round the board: rails and what's piled along them, what moves, what can be touched (`s.touch`); each place's own big shapes and small clutter. |
| `set_fine.py` | The last layer: hundreds of small things lying about, by what the camera can see of a finished set (it looks from the camera and puts each on a surface of the right kind, never under the cards): pipes, posters, bottles, tools, animals... An arena's list is the function with its name, a menu room's `room_<name>` (both marked `@own`). A set whose `signs` is a list keeps it all off its signs (`render_rooms.py` `words`). |
| `set_season.py` | What an arena, and the main menu's alley, has put out for winter and Halloween ("Seasonal arenas", below). |
| `render_arena.py` | Films an arena: its set through the game's camera, with Cycles (`film.py`: the surfaces, `develop.py`: ink and paint). Each arena's light and floor is its line in `LOOKS` (`nook`: how near a thing has to be to darken a corner; `rust`, `waves`, `coarse`: how worn, how rough the water, how big the grain and cracks; `ambient`: the colour of the light from everywhere; `mist`: its colour, how thick, how high it lies, lit by the lamps near it; `halo`: the glow round each lamp; `rim`, `outline`, `grain`: the ink's bright edge, its line and the paper's speckle, 1 being as they are everywhere; `streaks`: the sky in a car's windows). |
| `set_life.py` | What makes a city lived in, life size: people of several sorts, cars, buses, boats, market stalls, benches, trees, roof gardens, billboards with the game's own faces (`Town`: finds room for each). For the turf map (`set_turf.py`, `OWN`: what each district has) and Story Mode's city (`make_city.py`, `LIFE`). |
| `set_turf.py` | The turf map's city, every district the arena it is. |
| `render_turf.py` | Films it (as `render_arena.py` does an arena), and says where its districts and streets are in the still picture. |
| `make_turf_life.py`, `turf_ways.py` | The boats and the helicopter that go about on it (`prop_turf.glb`), and the way down its river, clear of the bridges' piers and what's tied up there. |
| `make_critters.py`, `inked.py`, `critter_ground.py` | The arenas' animals (`prop_critters.glb`: a piece for each, its parts moved by `shaders/critter3d.gdshader`; `-- --preview <file.png>` shows them all), how small models get their comic ink, and where in each arena there's room to stand (then `node tools/make_critter_ground.mjs <folder>` → `data/critter_ground.json`: again after an arena's set changes). |
| `render_koi.py` | The koi garden's fish from above (`assets/icons/koi.png`), bent as they swim: `koi3d.gdshader` in the 3D pond, `arena_life.gd` in the flat one. |
| `render_rooms.py` | Films the rooms behind the menus (the vault, the locker room, the bar...), each a function in it, and what's out of doors: the main menu's alley, the battle modes' rooftop, the waiting rooms' yard. |
| `set_cards.py` | What's in the rooms that's to do with cards: the game's real ones, packs, card backs and emblems, printed on things (`film.py`'s `Pic|...`), and the furniture they lie in (cases, binders, long boxes, easels, frames, belts, sofas). |
| `render_veterans.py` | Veteran cards' metalwork: seven styles (`godot/data/veterans.json` says which clan wears which), each in bronze, steel and gold (`-- <folder> full [style[:tier]]`, about 35 s each, into `assets/veteran`). `tag`: the plate their KOs are counted on (`tag.webp`, `scripts/ui/ko_tag.gd`). |
| `sways.py` | What moves by itself in an arena or a room: people shift their weight, cloth fills, leaves stir, lamps swing. The makers of those things say so as they make them (`@goes`, `mark` / `done`); `render_arena.py` / `render_rooms.py` film it as a map (`sway`: seconds each), `assets/film/<place>_s.png`, and the game moves the picture by it (`shaders/sway.gdshaderinc`). |
| `cast.py`, `clips.py` | People who really move, in the arenas and the menus' rooms: `cast.py` has the jointed figure, its clothes, what it holds, how it walks (each foot stays where it's put), watches (`STANCE`, `CHEER`) and works (`work`: cooks, sweeps, deals, boxes, wipes a glass...); `cast_cat.py`, `cast_bird.py` and `cast_rat.py` the alley's animals (each run alone photographs its own poses); `clips.py` who does what where, and films it there frame by frame: `ARENAS` ("The arenas' people", below), `CLIPS` (who goes through a room) and `STAY` (who's there all the time: "People in the rooms"). |
| `render_ranks.py` | The ranked ladder's emblems, `assets/ranks/<rank>.png` (`-- <folder> full [rank]`). |
| `render_levels.py` | The players' level emblems, 1 to 50, `assets/levels/level_<n>.png` (`-- <folder> full [level]`; 768 pixels, made 512 for the game). An object for each title, more of it with every level. The first set, ChatGPT's and the drawn ones, is kept in `assets/levels/old`. |
| `render_backs.py` | The card backs events give, `assets/card_back_<it>.png` (`-- <folder> full [back]`): `winter`, `halloween`, `alpha`. |
| `render_contraband.py` | The bundles on the Contraband screen, `assets/contraband/<how much>.png` (`-- <folder> full [bundle]`). No prices in them: the server's (`backend/routes/shop.js`) are written by the game. |
| `render_icons.py` | The small pictures of things: coins, Dust, trophies, a padlock... (256 pixels), and the gloves of Scissors Paper Rock (`rock paper scissors`, 512) |
| `make_city.py` | Story Mode's city, every district a clan's. |
| `render_city.py` | Films it: the whole of it and each district, with the lights on, off, and whose light is where; the big wheel going round (`_p.webp`) and what stirs (`_s.png`). |
| `city_traffic.py` | What goes about in it, each filmed from all round (`city_movers.webp`), and the ways they go, in metres (`ways`, `gulls`: into `story_city.json`). None of it is in the city's own pictures. |
| `make_surfaces.py` | The brick, concrete, planks... sets and city are built of; `-- --small` only remakes the city's small copies. |
| `make_pack.py` | The foil pack and its creases. |
| `make_live_fx.py` | The fire, smoke, explosions and tumbling things in animated cards (`tools/live_art/pack_fx.py` packs them; docs/CARD_PIPELINE.md, "Living art"). |

Matches are played in those places (`scripts/duel/arena_3d.gd`). They're filmed: Blender renders each arena once from where the
game's camera stands, and the game lays that picture back on the arena's own shapes, simplified (`shaders/film3d.gdshader`), so it
has a film's light and still shifts as the camera leans. What moves, the three props that break and the flames are separate and
live. An arena's files: `assets/film/<id>.webp`, `_b` (what's behind what stands in front), `_l` (the lamps' light alone), `_m`
(what moves), `_z.png` (how far off, water, what burns), `_s.png` (what sways), `_n.webp` (which way everything faces, half as big; the
people's sheets have theirs, `_pn.webp` and `_qn.webp`: `shaders/caught.gdshaderinc` lights things by it, and without it they're simply lit all over), `assets/models/set_<id>.glb` (the shapes) and, seen flat,
`assets/arena_1v1_<id>.jpg`, for phones and with 3D Arenas off. Clicking what's there does something (`arena_touch.gd`: every kind of touch is in its `TOUCH`). In a 1v1 the loose things round the
board can be picked up and thrown (`arena_loose.gd`, `data/loose.json`): both players work a throw out from the same numbers, so it lands in the same place on
both screens, turned about the board's middle. What's clicked and thrown goes to the other player as `mp:arena` (`backend/socket/arenaPlay.js` says what may be
passed on, `near_match.gd` for nearby matches; co-op shares the clicks only, `coop:arena`). It's only for show: no rule knows of it. The turf map
flies over its city (`scripts/ui/turf_3d.gd`), which is filmed the same way: its camera stands still and only its lens narrows, so one
picture (8K) does for every zoom. `tests/arena_preview.tscn` takes pictures of all of it. On a computer that can't keep up the arena gets lighter a step at a time and is drawn
less often (`_ease_off`), but never stops moving: `tests/arena_ease_test.tscn` (on a real screen) looks at every step.

To film an arena again (after changing its set, or for a new one):
1. `blender --background --factory-startup --python tools/blender/render_arena.py -- <folder> 0.45 look <id>`: one small picture
   to judge it by. Then the same with `1.35 full` (some minutes each; 1.35, 4752 × 2160, is what the arenas in the game are filmed at: sharp on a 4K screen) for all its files. Four at once fit a 16 GB graphics card.
   Then `1 sway <id>`, for what moves by itself in it (`1 again <id>`: that and the shapes, for a film that stays as it is. Leaves and petals too small to
   be shapes of their own get a sheet to be shown on, `relief`; "had no shape" says how much of the picture that is).
2. Copy `<id>*.webp`, `<id>_z.png`, `<id>_s.png` to `assets/film`, `set_<id>.glb` to `assets/models`, `<id>_flat.jpg` to `assets/arena_1v1_<id>.jpg`
   (the alley's is `arena_1v1.jpg`, the crossroads' `arena_ffa.jpg`).
3. `node tools/arena_spots.mjs <folder> <id>` (the still one's flickering lights), `godot/tools/make_arena_thumbs.gd`, `tools/sync_assets`.

**The arenas' people.** Eight to a couple of dozen people are in every arena while a match is on: most watch, shift about and jump up at a big blow (more of them as the match and Crowd
Hype heat up, all of them at the end), some work, somebody walks through now and then, cars go by at the crossroads (`scripts/duel/arena_folk.gd`, `shaders/folk3d.gdshader`; click one and they
wave you on). Each is a line in `ARENAS` in `tools/blender/clips.py` (where they stand in metres, which way they face, what they do, what they wear), filmed where they are and cut
out: their frames are `assets/film/<id>_p.webp` (and `_q.webp`, the nearer half, when one sheet isn't enough), where each frame goes is in `data/clips.json`. Phones have the still picture, which shows them too.
After changing an arena, its seasons or its people:
1. `render_arena.py -- <folder> 0.6 folklook <id>`: two small pictures, `_folk0` (calm, and everywhere whoever walks through goes) and `_folk1` (on their feet).
2. `-- <folder> 1.35 folk <id>` (some ten minutes; `full` does the arena and them), and `flat` for the still picture. For another season: `<id>@winter`, `<id>@halloween`.
3. `node tools/make_clips.mjs <folder>`, then `sync_assets`. Import the sheets lossy (0.86) with mipmaps, like the others (VRAM compression makes a patch several times bigger).
A set can also have things that move by themselves, as empties the game looks for (`make_sets.py` `live`, `steam`): `Live_siren`, `Live_swap` (walk signals), `Live_blink`, `Live_flick`, `Live_steam`.

**Events.** What's on (a holiday, the season's track) is `data/events.json`: names, words, gifts, jobs, prizes. A holiday's dates are
`data/holidays.json`'s. The page is `scripts/ui/event_page.gd`; pictures of it: `tests/screens_tour.tscn -- <folder> <server> --events`
(mock server with `MOCK_EVENTS=1`, or `MOCK_EVENTS=halloween`). A new season's own title, card back and cover go in `seasons` there.

**Seasonal arenas.** `render_arena.py ... docks@winter` (or `@halloween`) films an arena dressed for that time of the year by `set_season.py`, and
`render_rooms.py ... alley@winter` the main menu's alley. When each is on, what falls and what lies by the board: `data/holidays.json`. They
aren't in the game or in git, they're too big: the game fetches them from the server while they're on (`scripts/holiday.gd`), all of them on a PC with 3D
arenas (about 150 MB), only the still pictures on a phone (about 20 MB). After changing an arena, or for a new one, film its seasons again too:
1. `... render_arena.py -- builds/holiday_src 1.35 full <id>@winter <id>@halloween` (and `render_rooms.py -- builds/holiday_src 1 full alley@winter`),
   then the same with `sway`; for the alley also `clips` and `stay`, and `1 bare` into a folder of its own, for
   `python tools/live_art/make_under.py --bare <that folder> --in builds/holiday_src menu_background_winter`: so much hangs across it in winter that what's behind it is filmed, not guessed.
   People again, or everything but them: `folk`, `place`. Then `node tools/make_clips.mjs <folder>`.
   An arena that isn't there simply stays as it always is.
2. `node tools/make_holiday.mjs <godot> [winter|halloween]`: the packs, in `builds/holiday`. Each brings where its people are on their sheets
   (`assets/film/<film>_p.json`, from `data/clips.json`), as packs and the game's updates are fetched apart (`scripts/ui/clip_list.gd`).
3. To look at them: `tests/arena_preview.tscn -- <folder> match docks --season=winter --no-intro --autoplay` (`--flat`: as on a phone), and the
   menus, `tests/screens_tour.tscn -- <folder> <server> --backdrops --season=winter`.
4. `node tools/deploy.mjs --holiday`: to the server, which hands out the ones whose time it is (`HOLIDAY=halloween` in its .env: at any time, `HOLIDAY=off`: none).

The turf map again (after `set_turf.py` or a new arena): `render_turf.py -- <folder> 1 full` (`0.22 look` for a small one first), copy `turf*.webp` and
`turf_z.png` to `assets/film`, `set_turf.glb` to `assets/models`, `turf_city.jpg` to `assets` (the still map, and Story Mode's city), then
`node tools/turf_places.mjs <folder>` (its districts' places, streets and lights, `data/turf_city.json`), the thumbs and `sync_assets`. If its river or what stands in it changed:
`turf_ways.py -- <file.json>`, and what it writes goes in `data/stage.json`, `places.turf.life.river` (beside it: where the smoke, the crater and the gulls are).

Story Mode's city again (after `make_city.py`, or for a new clan's district): `render_city.py -- <folder> 1 full` (`0.3 look <view>` for a small one
first; every view with the power on, then every one with it off, as making the materials takes longer than filming), then `... 1 movers` into the same folder (the cars, boats and people; `ways`: only where they go, nothing filmed), copy `city_*.webp`, `city_*_z.png` and `city_*_s.png` to `assets/city`, `story_city.json` to `data`, then `sync_assets`. A clan with no picture
of its own keeps the whole city's.

A menu screen's backdrop is `assets/bg_<screen>.jpg` if there is one (`UI.background`), and it has depth if `assets/film/bg_<screen>_z.png`
says how far off everything in it is. `render_rooms.py` makes both for a filmed room (`-- <folder> 1 full <screen>`: about a minute; `0.5 look` for a small one first, `1 map` for the second file alone);
and `assets/film/bg_<screen>_n.webp`, which way everything in it faces (its fires light the side toward them, and a soft light goes with the mouse).
With the two in `assets`, `python tools/live_art/make_under.py bg_<screen>` paints what's behind the thin things in it, wires, railings and bulbs (`_u.webp`), so nothing tears round them as the room leans;
they show whatever cards and packs are in `assets` that day. `tools/live_art/make_rooms.py <picture>` reads the second from a painting, should one stand in for a room. The pack opening's table is one of them, filmed twice: `pack` (`bg_pack.jpg`), lit where the
pack is, and `pack_lamp` (`bg_pack_lamp.jpg`), by its own lamps; the game mixes them (`shaders/pack_stage.gdshader`), so after changing it film both, and `stay pack` for its cat. Three have names of their own, not `bg_`: `alley` makes `menu_background`, `rooftop` `arena_rooftop`, `yard` `arena_lobby`
(shared by several screens). `tests/room_preview.tscn` photographs them, leaning (`MAPS=<folder>`: with the depth maps there, to judge new ones by).

**People in the rooms.** Somebody walks through a room now and then, two spar in the yard, and others are there all the time: they tend the bar, mend a bike, sort the letters, box, bid, warm their
hands, cheer (`scripts/ui/living_bg.gd`, twelve pictures a second; the alley's cat, pigeons and rat are lines of `STAY` like anybody, with `cat`, `bird` or `rat` for what they do, and `set_fine.alive` keeps their places clear in every season; the cat in the
stockroom is drawn by `pack_opening.gd` itself, as it jumps when a pack goes off; how those who watch move is `scripts/ui/watchers.gd`, shared with the arenas). Each frame was
filmed where it happens, in the room's own light, and only the person, their shadow and their reflection cut out of it, so tables, fences and crates stand before
them as they should. Flames and steam are drawn by `room.gdshader` (a room's `s.fires`, and `STEAM` in clips.py): the filmed picture has none, only `look` does. After changing a room, its seasons,
or what's in `CLIPS` or `STAY` (`tools/blender/clips.py`):
1. `render_rooms.py -- <folder> 0.34 clipslook <room>`: one small picture with every eighth frame in it, to see where they go. Then `-- <folder> 1 clips <room>` (minutes: four rooms at once fit a 16 GB card).
   For those who stay (and the fires and steam): `0.6 staylook`, then `1 stay` (`1 fires`: only where the fires are, again, into the `_q.json` that's there).
2. `node tools/make_clips.mjs <folder>`: the sheets to `assets/film/<picture>_p.webp` and `_q.webp` (those who stay; a season's to `builds/holiday_src`), where each frame goes to `data/clips.json`. Then `sync_assets`.

The icons are `assets/icons/<name>.png`. A button or a heading that begins with an emoji in `UI.SIGNS` (🪙 💼 💎 🏆 🔒...) shows its
picture instead by itself; elsewhere it's `UI.icon(name, size)`, `UI.sign_line(text)` or, for what the player has to spend, `UI.purse(y)`.

A scene's lines in `data/story.json`: `key: words` (someone speaks), `> words` (told), directions, and questions:

| Line | What it does |
|---|---|
| `@bg place` / `@cut place` | Go there, on a new page / straight there. |
| `@pic card` | A card's picture for the narration after it. |
| `@show key` | Their entrance: a page to themselves, with their name. |
| `@city clan` (or `all`) | That clan's part of the painted city. |
| `@dark`, `@light clan`, `@lights` | The power out; one district's back; all of it back. |
| `@title words`, `@ending`, `@shake`, `@flash`, `@sfx name`, `@music name` | As they say (`@ending`: the title of the ending chosen). |
| `{"ask", "options": [{"text", "lines" / "go" / "ending"}]}` | A question: a reply said aloud, the mission it leads to, or how the campaign ends. |
| `{"if": mission, "then": [...], "else": [...]}` | What's said if they came that way. |

`node shared/story.test.mjs` checks every one of them.

To look at the city, a scene's pages or the story's screens: `tests/story_preview.tscn` (its first lines say how).

## Tests
To look at the 3D totems, the opening, Crowd Hype and the finisher:
`godot --path godot res://tests/wow_preview.tscn -- <folder> totems` (or `intro`, `legendary`, `finisher`);
`res://tests/wow_perf.tscn` prints their frame times.

Replace `godot` with the path to the console exe.
```
godot --headless --path godot --script res://tests/sim.gd                # 200 CPU-vs-CPU games on the rules
godot --headless --fixed-fps 60 --path godot res://tests/ui_smoke.tscn   # clicks through summon, attack and prompts
godot --path godot -- --autoplay                                         # the CPU plays both sides
godot --headless --fixed-fps 60 --path godot res://tests/tutorial_smoke.tscn  # plays the whole tutorial (-- --clan=<id>: as that clan's player)
godot --headless --path godot res://tests/coach_test.tscn                     # the coach's tips in the first matches
godot --headless --path godot res://tests/foe_talk_test.tscn                  # what Story Mode's foes and the bosses say: every line fits, and comes when it should
godot --headless --path godot res://tests/holiday_test.tscn              # the seasonal arenas: everyday until their pack is here, dressed once it is
godot --headless --fixed-fps 60 --path godot res://tests/looks_test.tscn # a card's veteran border, cover and animated version: on the table, its preview, the big card
godot --headless --fixed-fps 60 --path godot res://tests/hover_test.tscn # the Card Library's big card, as a mouse crosses other cards on its way to it; and that only cards near the view have their pictures
godot --headless --path godot res://tests/deck_test.tscn                 # the deck builder's helpers: AUTO-FILL's decks against the starters, what suits a deck, TRY A HAND's odds
godot --headless --fixed-fps 60 --path godot res://tests/toast_test.tscn # the pop-ups in the corner: clicked, flicked away, waiting under the mouse
godot --headless --path godot res://tests/login_test.tscn                # the saved login: made new, kept when the server can't be reached, asked for again once it has run out
godot --headless --path godot res://tests/update_test.tscn               # an update coming down in pieces: lost ones asked for again, a stopped one gone on with, the wrong file thrown away
godot --headless --path godot res://tests/play_test.tscn                 # both players' games pick the same Play of the Match
godot --path godot res://tests/calm_test.tscn                            # how much each animated card flashes in photosensitive mode (needs a screen)
godot --headless --path godot --script res://tests/forecast_test.gd      # the attack forecast against what the attacks really do
bash godot/tests/rules_check.sh <godot> sim.gd                         # the --script ones as GitHub runs them: a script error fails them (Godot alone answers 0)
godot --headless --path godot res://tests/puzzle_test.tscn               # every Daily Puzzle's answer wins on the game's rules
```
To try the menus without the real server, there is a fake server that keeps its data in
memory. Start it, then run the screenshot tour, or point **Settings → Server** at
`http://127.0.0.1:3999` and log in with any email and password.
```
node godot/tests/mock_server.mjs
godot --path godot res://tests/screens_tour.tscn -- <folder for screenshots>
```
The tour takes only a part of it with `--puzzle` (the Daily Puzzle; the fake server's `PUZZLE_DAY=2026-12-27` picks the day), `--forecast`,
`--hud`, `--newcomer`, `--menus`, `--covers`, `--crewbattle`...; `--hitches` takes no pictures but lists every frame of two matches that took too long; `--round-menus` how long each
screen stands still as it opens and what's in memory after it (`--rounds=2`, `--only=shop,crew`, `--pictures`: which), `--soak=60 --memory` the same for matches (and any node left behind: ORPHAN). After each picture it prints a "FIT" line for any words that run out of
their box, over other words or off the screen (`tests/fit_check.gd`); `--tight` gives the matches the longest names and titles there can be.

The fake server also runs the real online-match service. Two test players can queue and play
each other; add `--drop` to one to test reconnecting, or `--concede` to test conceding.
```
godot --headless --fixed-fps 60 --path godot res://tests/online_bot.tscn -- a@test http://127.0.0.1:3999 --autoplay
godot --headless --fixed-fps 60 --path godot res://tests/online_bot.tscn -- b@test http://127.0.0.1:3999 --autoplay
# (one of them with --restart: the mock server restarts mid-match, as an update does, and the match goes on; more flags at the top of online_bot.gd)
```
Nearby play needs no server: its automated test, then two copies of the game playing each other through the screens.
```
godot --headless --fixed-fps 60 --path godot res://tests/near_test.tscn    # nearby play: codes, decks, whole matches of 2 to 4, dropping out
godot --headless --fixed-fps 60 --path godot res://tests/near_bot.tscn -- host --near-key=host --players=2 --autoplay    # and, beside it, a guest:
godot --headless --fixed-fps 60 --path godot res://tests/near_bot.tscn -- guest --near-key=anna --find --autoplay
```

Animated cards: `tests/live_test.tscn` checks every card's directions, `tests/live_preview.tscn` photographs them; `tests/veteran_preview.tscn` does veteran cards.

## Notes
- Cards use the compatibility renderer, with mipmaps and BC7 compression on import, so card art
  stays sharp at any size.
- On this AMD PC, launching Godot from a script crashes the OpenGL driver. Add
  `--rendering-driver opengl3_angle` when recording frames from the command line.
  The editor and normal play are not affected.
