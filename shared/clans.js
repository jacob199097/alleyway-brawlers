/**
 * Clans and starter decks, worked out from the card catalogue, so a clan added in the Card Forge
 * (or removed) needs no code changes: new players can pick it, the CPU can play it, and the shop
 * and Deck Builder list it.
 *
 *   clanList()            every clan with collectable cards: {id, name, color, tag, cards} (not Neutral)
 *   NEUTRAL               the clan id of neutral cards: they go in any deck and drop from every clan's
 *                         packs; Neutral has no leader, starter, pack, turf or mastery of its own
 *   deckClanProblem(leaderClan, cards)  why a deck breaks "the leader's clan + Neutral only" ('' = it doesn't)
 *   starterRecipe(clan)   its starter: {clan, leader, deck: [[id, copies]], hideout: [[id, copies]]}
 *                         or null when the clan doesn't have enough cards for a 40-card deck yet
 *   pickableClans()       the clans new players can start with (they have a starter)
 *   clanBlurb(clan)       how a clan plays in a line ('' when it has none)
 *   clanGuide(clan)       how to play it, how to play against it, and a line about each leader (null when it has none)
 *   expand(pairs)         [[id, 2]] → [id, id]
 *
 * Used by backend/routes/onboarding.js, backend/scripts/retire_cards.js and shared/duel/DuelAI.js.
 */
import { CARD_CATALOG } from './cards.js';

export const NEUTRAL = 'neutral';

const DECK_SIZE = 40;
const MAX_COPIES = 3;
const CHARACTER_TARGET = 28;   // a built starter fills up to this many characters before effects

// Hand-picked starters. Used while every card in the recipe exists; otherwise the clan gets a
// starter built from its cards.
// All six were tuned together on 2026-12-25, CPU (Hard) against CPU, 1000 games a pair, cards up to Rare: before, Pirates won
// 37% of their games against the others' starters and Underworld 59%; now every clan wins 49-52% overall, and the most
// one-sided pair is Nebula over Underworld, 63%. Check with `node tools/balance.mjs --starters --level hard` after changing one.
// 2026-12-31: every one has its clan's first Strivers of two and of four levels now, and all six were tuned again (each clan 46-53%
// overall). After a change, `node tools/make_starters.mjs`: players who have a starter get the change by themselves (economy/starters.js).
const CURATED = {
    // 29 characters, 11 Hustles/Ambushes: board control (Hull Breach and Gravity Well, three of each). Skully and Atlas are for packs.
    nebula: {
        // (how it plays, shown when new players choose a clan)
        blurb: 'Control the board: freeze enemies in STASIS, force them into DEF and win with a few strong fighters.',
        leader: 'card_nebu_009',   // Archon of Nebula
        deck: [
            // Strivers: Kade, Lyra Quell, Marty, Nix; Nox (two levels), Luma (four)
            ['card_nebu_001', 3], ['card_nebu_012', 2], ['card_nebu_030', 1], ['card_nebu_004', 2],
            ['card_nebu_151', 2], ['card_nebu_155', 2],
            // Characters: Sprintz, Megan, Matt & Mike, Alysse, Tycho, Scout-157
            ['card_nebu_011', 2], ['card_nebu_018', 2], ['card_nebu_019', 2], ['card_nebu_042', 3],
            ['card_nebu_045', 2], ['card_nebu_034', 1],
            // Heavies: Jax, DS-022, Clay
            ['card_nebu_025', 1], ['card_nebu_035', 3], ['card_nebu_024', 1],
            // Hustles: Supernova run, Orbital Strike
            ['card_nebu_010', 2], ['card_nebu_027', 2],
            // Ambushes: Gravity Well, Dark Matter, Hull Breach
            ['card_nebu_007', 3], ['card_nebu_026', 1], ['card_nebu_029', 3],
        ],
        hideout: [
            ['card_nebu_002', 3], ['card_nebu_003', 3], ['card_nebu_013', 3], ['card_nebu_014', 3],
            ['card_nebu_031', 3], ['card_nebu_032', 3], ['card_nebu_005', 3], ['card_nebu_006', 3],
            ['card_nebu_152', 3], ['card_nebu_156', 3], ['card_nebu_157', 3], ['card_nebu_158', 3],
        ],
    },
    // 32 characters, 8 Hustles/Ambushes: wide boards that promote each other.
    militia: {
        blurb: 'Go wide: fill the board, call in reinforcements, and grind the enemy down with Ambushes and Heavies.',
        leader: 'card_mili_011',   // General Graves
        deck: [
            // Strivers: Thomas, Mary, Rook, Bastion, Lance, Big Iron; Sherman (two levels), Joss Barlow (four)
            ['card_mili_015', 3], ['card_mili_018', 3], ['card_mili_006', 2], ['card_mili_027', 1],
            ['card_mili_021', 1], ['card_mili_045', 1], ['card_mili_151', 3], ['card_mili_155', 2],
            // Characters: Static, Johnson, Briar, Smoke Runner, Mule, Sergeant Ironwall, Roadbreaker,
            // Doorkicker Diaz
            ['card_mili_002', 1], ['card_mili_033', 3], ['card_mili_003', 3], ['card_mili_009', 2],
            ['card_mili_012', 1], ['card_mili_004', 3], ['card_mili_058', 1], ['card_mili_035', 1],
            // Heavies: Sarge
            ['card_mili_001', 1],
            // Hustle: Supply Drop
            ['card_mili_010', 2],
            // Ambushes: Tripwire, Checkpoint Zero, False Retreat
            ['card_mili_005', 3], ['card_mili_032', 2], ['card_mili_031', 1],
        ],
        hideout: [
            ['card_mili_016', 3], ['card_mili_017', 3], ['card_mili_019', 3], ['card_mili_020', 3],
            ['card_mili_007', 3], ['card_mili_008', 3], ['card_mili_028', 3], ['card_mili_029', 3],
            ['card_mili_022', 3], ['card_mili_023', 3], ['card_mili_046', 3], ['card_mili_047', 3],
            ['card_mili_152', 3], ['card_mili_156', 3], ['card_mili_157', 3], ['card_mili_158', 3],
        ],
    },
    // 30 characters, 10 Hustles/Ambushes; Rex is for packs.
    wildcard: {
        blurb: 'Play the odds: coin flips and dice for big payoffs, DOUBLE OR NOTHING bets, and LOADED DICE to tilt the odds your way.',
        leader: 'card_wild_001',   // Vincent Vale
        deck: [
            // Strivers: Lucky Lou, Dice Delgado, Ruby Reyes, Jackpot; Dixie (two levels), Kin (four)
            ['card_wild_002', 3], ['card_wild_021', 1], ['card_wild_030', 3], ['card_wild_050', 1],
            ['card_wild_151', 1], ['card_wild_155', 2],
            // Characters: Sally, Jennifer, Raymond, Trent, Jackie, Roberto, Catherine, Marchetti, Odds-On Otis, Chip
            ['card_wild_010', 2], ['card_wild_006', 2], ['card_wild_008', 1], ['card_wild_011', 2],
            ['card_wild_033', 2], ['card_wild_005', 2], ['card_wild_009', 2], ['card_wild_034', 1],
            ['card_wild_035', 2], ['card_wild_042', 1],
            // Heavies: Baxter, Hugo Brandt
            ['card_wild_007', 1], ['card_wild_041', 1],
            // Hustles: Loaded Dice, All In, The House Always Wins
            ['card_wild_018', 1], ['card_wild_015', 2], ['card_wild_017', 2],
            // Ambushes: Ace Up The Sleeve, Snake Eyes, Call the Bluff
            ['card_wild_016', 2], ['card_wild_019', 2], ['card_wild_037', 1],
        ],
        hideout: [
            ['card_wild_003', 3], ['card_wild_004', 3], ['card_wild_022', 3], ['card_wild_023', 3],
            ['card_wild_031', 3], ['card_wild_032', 3], ['card_wild_051', 3], ['card_wild_052', 3],
            ['card_wild_152', 3], ['card_wild_156', 3], ['card_wild_157', 3], ['card_wild_158', 3],
        ],
    },
    // A fast Gutter and UNDEAD, with a few Skeleton makers. Null, Mortivar, Last Rites and Haunting are for packs; more token
    // makers (Rattle, a third Bone Harvest) made it much weaker.
    underworld: {
        blurb: 'Rise in numbers: flood the board with Skeleton tokens, fill your Gutter, and make your characters UNDEAD so they rise again.',
        leader: 'card_unde_001',   // Veyr - the Hollow King
        deck: [
            // Strivers: Dredge, Vespera, Malachar, Bonesy, Wick, Helga; Sir Clank (two levels), Yorick (four)
            ['card_unde_003', 2], ['card_unde_017', 1], ['card_unde_014', 2], ['card_unde_037', 1],
            ['card_unde_040', 1], ['card_unde_049', 1], ['card_unde_152', 1], ['card_unde_156', 2],
            // Characters: Knell, Gravekeeper Mott, Sable, Doctor Morbus, Noctra, Lenore, Grimhound, Ossian, Mortis, Wisp
            ['card_unde_007', 2], ['card_unde_035', 1], ['card_unde_006', 2],
            ['card_unde_031', 1], ['card_unde_013', 2], ['card_unde_036', 1], ['card_unde_010', 2],
            ['card_unde_032', 2], ['card_unde_052', 1], ['card_unde_053', 1],
            // Heavies: Hollow Wraith
            ['card_unde_033', 1],
            // Hustles: Raise the Dead, Soul Toll, Bone Harvest, Danse Macabre, Chains of the Damned
            ['card_unde_021', 2], ['card_unde_023', 1], ['card_unde_022', 2], ['card_unde_027', 2],
            ['card_unde_030', 2],
            // Ambushes: Grasping Hands, Open Grave
            ['card_unde_024', 3], ['card_unde_029', 1],
        ],
        hideout: [
            ['card_unde_004', 3], ['card_unde_005', 3], ['card_unde_019', 3], ['card_unde_020', 3],
            ['card_unde_015', 3], ['card_unde_016', 3], ['card_unde_038', 3], ['card_unde_039', 3],
            ['card_unde_041', 3], ['card_unde_042', 3], ['card_unde_050', 3], ['card_unde_051', 3],
            ['card_unde_153', 3], ['card_unde_157', 3], ['card_unde_158', 3], ['card_unde_159', 3],
        ],
    },
    // 28 characters, 12 Hustles/Ambushes: set enemies BURNING, STOKE the fires, then cash in with cards that
    // count or only hit BURNING enemies. Gasoline Gus is left for packs. Tuned 2026-11-03 (tools/balance.mjs
    // --vs arsonists,<clan> --starters): the list in docs/ARSONISTS_STARTER_PROMPTS.md won 36-43%; more
    // Strivers (the strongest cards) and fewer mid-cost characters made it even with the others.
    arsonists: {
        blurb: 'Burn them down: set enemies BURNING, STOKE the fires higher, and cash in on every enemy that burns.',
        leader: 'card_arso_001',   // Cinder
        deck: [
            // Strivers: Kindle, Flint, Haze, Blaze Maddox, Fuse; Antonia (two levels), Scintilla (four)
            ['card_arso_002', 3], ['card_arso_005', 2], ['card_arso_008', 2], ['card_arso_011', 2], ['card_arso_014', 1],
            ['card_arso_151', 2], ['card_arso_155', 2],
            // Characters: Matchstick Molly, Soot, The Pyre Twins, Tinder, Sparky, Smokestack, IronHammer; Heavy The Furnace
            ['card_arso_017', 3], ['card_arso_019', 1], ['card_arso_020', 1], ['card_arso_022', 2],
            ['card_arso_023', 2], ['card_arso_025', 2], ['card_arso_035', 1], ['card_arso_026', 2],
            // Hustles: Molotov, Fan the Flames; Ambushes: Backdraft, Up in Smoke, Inferno Wall, Explosive Trap
            ['card_arso_027', 3], ['card_arso_028', 1],
            ['card_arso_031', 2], ['card_arso_032', 2], ['card_arso_037', 2], ['card_arso_038', 2],
        ],
        hideout: [
            ['card_arso_003', 3], ['card_arso_004', 3], ['card_arso_006', 3], ['card_arso_007', 3],
            ['card_arso_009', 3], ['card_arso_010', 3], ['card_arso_012', 3], ['card_arso_013', 3],
            ['card_arso_015', 3], ['card_arso_016', 3],
            ['card_arso_152', 3], ['card_arso_156', 3], ['card_arso_157', 3], ['card_arso_158', 3],
        ],
    },
    // Steal from the opponent (PLUNDER their hand, deck, Gutter or characters) and play their cards. The Flying Dutchman is
    // the Turf Defense prize.
    pirates: {
        blurb: 'Take what is theirs: PLUNDER cards from your opponent\'s hand, deck, Gutter and even their field, then play them against them.',
        leader: 'card_pira_001',   // Captain Marlow
        deck: [
            // Strivers: Bilge, Tidewater Tess, Gil the Grave Robber, Red Annie Rourke, Silver Jack; Squirt (two levels), Squall (four)
            ['card_pira_002', 3], ['card_pira_005', 3], ['card_pira_008', 2], ['card_pira_011', 1],
            ['card_pira_014', 2], ['card_pira_151', 2], ['card_pira_155', 3],
            // Characters: Dock Rat, The Fence, Lantern Lu, Cutlass Kai, Mutiny Mags, Old Salt, Razorfin, Stormcaller Veyra, Calyptra
            ['card_pira_017', 2], ['card_pira_019', 2], ['card_pira_021', 2],
            ['card_pira_022', 1], ['card_pira_024', 2], ['card_pira_025', 2],
            ['card_pira_044', 1], ['card_pira_045', 1], ['card_pira_035', 1],
            // Heavies: The Leviathan
            ['card_pira_026', 2],
            // Hustles: Walk the Plank, Picaroon, Buried Treasure
            ['card_pira_028', 2], ['card_pira_027', 2], ['card_pira_029', 1],
            // Ambushes: Cutpurse, Powder Keg Panic, Mimic Chest
            ['card_pira_032', 1], ['card_pira_048', 1], ['card_pira_046', 1],
        ],
        hideout: [
            ['card_pira_003', 3], ['card_pira_004', 3], ['card_pira_006', 3], ['card_pira_007', 3],
            ['card_pira_009', 3], ['card_pira_010', 3], ['card_pira_012', 3], ['card_pira_013', 3],
            ['card_pira_015', 3], ['card_pira_016', 3],
            ['card_pira_152', 3], ['card_pira_156', 3], ['card_pira_157', 3], ['card_pira_158', 3],
        ],
    },
};

// How a clan without a starter yet plays (shown when it can be chosen)
const BLURBS = {};

const level = (c) => Math.trunc(Number(c.level) || 1);
const isCollectable = (c) => c.cardType !== 'leader' && !c.token;   // (tokens are made only by effects)
const inDeck = (c) => isCollectable(c) && !(c.cardType === 'gang_member' && level(c) > 1);

export function clanList(catalog = CARD_CATALOG) {
    const out = new Map();
    for (const c of Object.values(catalog)) {
        if (!c.clan || c.clan === NEUTRAL) continue;
        if (!out.has(c.clan)) {
            out.set(c.clan, { id: c.clan, name: c.clanName || prettify(c.clan), color: c.clanColor || '#b388ff', tag: c.clanTag || '', cards: 0 });
        }
        if (isCollectable(c)) out.get(c.clan).cards += 1;
    }
    return [...out.values()].filter(c => c.cards > 0).sort((a, b) => a.name.localeCompare(b.name));
}

export function starterRecipe(clan, catalog = CARD_CATALOG) {
    const cards = Object.values(catalog).filter(c => c.clan === clan);
    const has = (id) => catalog[id] && catalog[id].clan === clan;
    const cur = CURATED[clan];
    if (cur && has(cur.leader) && [...cur.deck, ...cur.hideout].every(([id]) => has(id))) {
        return { clan, leader: cur.leader, deck: cur.deck.map(p => [...p]), hideout: cur.hideout.map(p => [...p]) };
    }
    const byValue = (a, b) => (a.rarity || 1) - (b.rarity || 1) || (a.authority || 0) - (b.authority || 0) || a.id.localeCompare(b.id);
    const pool = cards.filter(inDeck).sort(byValue);
    if (pool.length * MAX_COPIES < DECK_SIZE) return null;
    // Commoner cards get more copies (rarity 1–2: 3, rarity 3: 2, rarer: 1), characters first
    const want = (c) => ((c.rarity || 1) <= 2 ? 3 : (c.rarity || 1) === 3 ? 2 : 1);
    const copies = new Map();
    let total = 0;
    const add = (list, cap, limit) => {
        for (const c of list) {
            while (total < limit && (copies.get(c.id) || 0) < cap(c)) {
                copies.set(c.id, (copies.get(c.id) || 0) + 1);
                total += 1;
            }
        }
    };
    const characters = pool.filter(c => c.cardType === 'gang_member');
    const effects = pool.filter(c => c.cardType !== 'gang_member');
    add(characters, want, CHARACTER_TARGET);
    add(effects, want, DECK_SIZE);
    add(characters, want, DECK_SIZE);
    add(pool, () => MAX_COPIES, DECK_SIZE);   // still short: up to 3 of anything
    if (total < DECK_SIZE) return null;
    const deck = pool.filter(c => copies.has(c.id)).map(c => [c.id, copies.get(c.id)]);
    // Promoted forms of the deck's Strivers wait in the Hideout
    const hideout = [];
    const seen = new Set();
    for (const [id] of deck) {
        for (let next = nextForm(id, catalog); next && !seen.has(next); next = nextForm(next, catalog)) {
            seen.add(next);
            hideout.push([next, MAX_COPIES]);
        }
    }
    const leader = cards.filter(c => c.cardType === 'leader').sort(byValue)[0];
    return { clan, leader: leader ? leader.id : '', deck, hideout };
}

/**
 * The profile pictures everyone has (crops of card art: "card:<id>"): each clan's leader and its
 * three most common characters. More come from achievements and levels (godot/scripts/ui/ui.gd).
 */
export function freeAvatars(catalog = CARD_CATALOG) {
    const out = [];
    const byCommon = (a, b) => (a.rarity || 1) - (b.rarity || 1) || a.id.localeCompare(b.id);
    for (const clan of clanList(catalog)) {
        const cards = Object.values(catalog).filter(c => c.clan === clan.id && !c.token);
        for (const l of cards.filter(c => c.cardType === 'leader').sort(byCommon)) out.push(`card:${l.id}`);
        for (const c of cards.filter(c => c.cardType === 'gang_member' && level(c) === 1).sort(byCommon).slice(0, 3)) out.push(`card:${c.id}`);
    }
    return out;
}

// How each clan plays, for the game's How to Play (THE CLANS), its CHANGE LEADER page and the website: what to do with it, how to
// play against it, and a line about each of its leaders. True for the clan's cards as they are: look them over after changing many.
// (What its own keywords are is worked out from the cards.) The game gets them in data/starters.json (tools/make_starters.mjs,
// whose --check fails when a leader has no line).
const GUIDES = {
    nebula: {
        plan: [
            'You don\'t need a crowd. Two or three strong fighters, well looked after, win the game.',
            'STASIS takes an enemy out of the fight for a turn. It can\'t block a direct attack, so that\'s when to go for their Morale.',
            'Choose how brawls are fought: push an enemy into DEF when that\'s its weaker number.',
        ],
        against: 'Keep more characters on the field than they can freeze, and hold a few back in your hand.',
        leaders: {
            card_nebu_009: 'Quick control: pushes an enemy into DEF every turn, and can take the field at 7 Authority.',
            card_nebu_159: 'The long game: a crowded enemy pays more for every card. Comes out late and puts two in STASIS.',
            card_nebu_160: 'For Strivers: heals you while they grow, and can take the field once they\'ve PROMOTED three times.',
        },
    },
    militia: {
        plan: [
            'Fill the field. Your characters make each other stronger, and reinforcements come from your deck.',
            'SUPPRESS the biggest enemy before it attacks: it loses ATK and stays put for a turn.',
            'Keep an Ambush face down. It buys time for the next wave.',
        ],
        against: 'Hit early, before the field fills up, and save the effects that reach every character at once.',
        leaders: {
            card_mili_011: 'All-out attack: your MILITIA characters hit harder as soon as two of them are out.',
            card_mili_159: 'Lockdown: pins down a newcomer every turn. After six KO\'s, comes out to JAM and TAX them.',
            card_mili_160: 'Hold the line: heals you, and gets someone back on their feet every turn.',
        },
    },
    wildcard: {
        plan: [
            'Flip and roll as often as you can. Some of your cards count every one you win.',
            'LOADED DICE gives you a second try each turn. Save it for the flip that matters most.',
            'You can turn down DOUBLE OR NOTHING. Bet when twice as much wins you the game, and take the sure thing when it doesn\'t.',
        ],
        against: 'Don\'t wait for their luck to run out. KO the cards with LOADED DICE first, and keep up the pressure.',
        leaders: {
            card_wild_001: 'Speed: every WILDCARD card costs you 1 less Authority.',
            card_wild_159: 'A free spin every turn: heads, you draw a card; tails, they lose Morale.',
            card_wild_160: 'Steady hands: 1 more Authority every turn, and can take the field from turn 5.',
        },
    },
    underworld: {
        plan: [
            'Skeletons are free fighters. Let them take the hits, or sacrifice them for a Heavy.',
            'Fill your own Gutter on purpose: some cards come back from it, and others grow with it.',
            'UNDEAD characters rise once after a KO, so send them in first.',
        ],
        against: 'EXILE what you can: nothing comes back from there. Clear the Skeletons before they\'re sacrificed for something worse.',
        leaders: {
            card_unde_001: 'An army from nothing: a new Skeleton every turn.',
            card_unde_160: 'Slow rot: Skeletons while you\'re few, and POISON for an enemy every turn.',
            card_unde_161: 'The scales: weakens a newcomer every turn for good, and DRAINS their Morale every turn.',
        },
    },
    arsonists: {
        plan: [
            'Get an enemy BURNING early. It costs them Morale every turn, and many of your cards wait for it.',
            'STOKE a fire that\'s already lit: it burns hotter, and for another three turns.',
            'Stay on the attack while the fire eats their Morale. You\'re faster than they are.',
        ],
        against: 'A fire goes out with whoever carries it: CLEANSE them, sacrifice them, or take them back to your hand.',
        leaders: {
            card_arso_001: 'A fire every turn: BURN for one enemy each time your turn ends.',
            card_arso_159: 'Empty your hand: your ARSONISTS characters hit far harder while you hold three cards or fewer.',
            card_arso_160: 'Hustles fan the flames: the first one each turn STOKES every fire, and after three this leader can take the field.',
        },
    },
    pirates: {
        plan: [
            'PLUNDER early and often. Every card you steal is one they don\'t have.',
            'Keep your hand full: some of your cards hit harder, heal more or PROMOTE when you hold many.',
            'TAX and DEBT make them pay more. Use them just before they can afford something big.',
        ],
        against: 'Play your best cards before they\'re stolen, and watch your Gutter: they take from there too.',
        leaders: {
            card_pira_001: 'Boarding party: steals a card the first time one of yours Downs an enemy each turn.',
            card_pira_040: 'Patience: finds you a PIRATES card when they deploy, and can take the field after six stolen cards.',
            card_pira_159: 'A whole fleet: a newcomer every turn gets stronger for good, and four PIRATES call this leader out.',
        },
    },
};

/** {plan: [lines], against, leaders: {id: line}}, or null for a clan nobody has written about yet. */
export const clanGuide = (clan) => GUIDES[clan] || null;

export function clanBlurb(clan) {
    return CURATED[clan]?.blurb || BLURBS[clan] || '';
}

export function pickableClans(catalog = CARD_CATALOG) {
    return clanList(catalog).filter(c => starterRecipe(c.id, catalog));
}

/**
 * A deck holds only its leader's clan and Neutral cards (with no leader: one clan and Neutral).
 * cards: [{ name, clan }] for the deck and the Hideout. '' when the deck is fine, else why not.
 */
export function deckClanProblem(leaderClan, cards) {
    let clan = String(leaderClan || '');
    for (const c of cards) {
        const own = String(c?.clan || '');
        if (!own || own === NEUTRAL) continue;
        if (!clan) clan = own;
        else if (own !== clan) {
            return leaderClan
                ? `${c.name || 'A card'} isn't a ${prettify(clan)} or Neutral card: a deck holds only its leader's clan and Neutral cards.`
                : `A deck holds one clan's cards and Neutral cards (this one has ${prettify(clan)} and ${prettify(own)}).`;
        }
    }
    return '';
}

export const expand = (pairs) => pairs.flatMap(([id, n]) => Array(n).fill(id));

/** The form a card promotes into: promotesTo, or the next `_lvN` card (same as nextForm in DuelState). */
function nextForm(id, catalog) {
    const c = catalog[id];
    if (c && c.promotesTo) return catalog[c.promotesTo] ? c.promotesTo : '';
    const m = /^(.*_lv)(\d)$/.exec(id);
    const guess = m ? `${m[1]}${Number(m[2]) + 1}` : '';
    return guess && catalog[guess] ? guess : '';
}

function prettify(id) {
    return id.replace(/_/g, ' ').replace(/\b\w/g, ch => ch.toUpperCase());
}
