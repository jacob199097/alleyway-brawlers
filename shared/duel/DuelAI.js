/**
 * CPU player for the server (CPU matches run on the server so their results can be trusted).
 * A line-by-line port of godot/scripts/duel/duel_ai.gd: choose() returns the next action for
 * DuelState.doAction(), one at a time. In a free-for-all (3-4 players) every opponent is an enemy:
 * it attacks whichever one it can hurt most, going for finishing blows and then the weakest.
 */
import { CARD_CATALOG } from '../cards.js';
import { pickableClans, starterRecipe, expand } from '../clans.js';
import { DuelState, FRONT, BACK, DIRECT, LEADER } from './DuelState.js';

const SLOT_ORDER = [2, 1, 3, 0, 4];   // deploy toward the middle first
const NO_TARGET = -99;

/**
 * The CPU's deck: a clan's starter deck (shared/clans.js), for `clan` or else the clan with the
 * most cards. Only if no clan has a starter yet: two of every Lv.1 character and every
 * Hustle/Ambush, higher levels in the Hideout.
 */
export function cpuSetup(clan = '') {
    const clans = pickableClans();
    const pick = clans.some(c => c.id === clan) ? clan : [...clans].sort((a, b) => b.cards - a.cards)[0]?.id;
    const recipe = pick ? starterRecipe(pick) : null;
    if (recipe) return { deck: expand(recipe.deck), hideout: expand(recipe.hideout), leader: recipe.leader, clan: pick };
    return everyCardSetup();
}

/** A clan the CPU plays at random (server CPU matches). */
export function randomCpuClan() {
    const clans = pickableClans();
    return clans.length ? clans[Math.floor(Math.random() * clans.length)].id : '';
}

function everyCardSetup() {
    const base = [];
    const hideout = [];
    let leader = '';
    for (const [id, c] of Object.entries(CARD_CATALOG)) {
        if (c.token) continue;   // (made only by effects)
        if (c.cardType === 'leader') {
            if (!leader) leader = id;
        } else if (c.cardType === 'gang_member') {
            if (Math.trunc(Number(c.level) || 1) === 1) base.push(id);
            else hideout.push(id, id);   // (two of each, like the deck: a Striver can't promote without its next level waiting)
        } else {
            base.push(id);
        }
    }
    return { deck: [...base, ...base], hideout, leader };
}

// Difficulty: "easy" misses attacks, picks the first target that works, deploys by raw strength and
// never sacrifices; "normal" deploys (or stands up) attackers that can beat something this turn,
// attacks leaders to fulfil a Striver's promotion, takes even trades when it's behind and pays an
// Activate ability's sacrifice with a Downed character; "hard" also sacrifices more readily
// (preferring Downed or weakened characters), takes even trades that cost it the weaker card, keeps
// its Ambushes for attacks that would hurt, picks the best attack of all and braces before its turn ends.
export const LEVELS = ['easy', 'normal', 'hard'];

export function choose(d, side, level = 'normal') {
    if (d.winner !== '') return {};
    const p = d.pending;
    if (p && Object.keys(p).length) {
        if (p.side !== side) return {};
        if (p.kind === 'discard') return { kind: 'discard', uid: weakest(d.sides[side].hand).uid };
        if (level === 'hard' && p.key === 'ambush' && p.options.some(o => o.id === 'no') && !attackHurts(d, side)) {
            return { kind: 'choose', option: 'no' };   // this attack fails anyway: keep the Ambush
        }
        if (p.key === 'mulligan' && level !== 'easy') return { kind: 'choose', option: redraw(d.sides[side].hand) };
        // Prompts list their options best-first for the deciding side
        return { kind: 'choose', option: p.options[0].id };
    }
    if (d.active !== side) return {};
    for (const b of BACK) if (d.canFlip(side, b)) return { kind: 'flip', slot: b };   // (a Continuous Ambush: on as soon as it can be)
    let a = {};
    if (d.phase === 'deployment') a = deploy(d, side, level);
    else if (d.phase === 'brawl') a = brawl(d, side, level);
    else if (d.phase === 'regroup' && level === 'hard') a = brace(d, side);
    return Object.keys(a).length ? a : { kind: 'next' };
}

/** The opening hand: what costs 4 Authority or more goes back for something to play in the first turns; with no character
 *  for 2 or less, 3 and up. (Tried over 100,000 matches: it wins more than keeping them or than sending back only the
 *  dearest, and keeps the clans even.) Same as _redraw in duel_ai.gd. */
function redraw(hand) {
    const early = hand.some(c => c.cardType === 'gang_member' && Math.trunc(Number(c.authority) || 0) <= 2);
    const back = hand.filter(c => Math.trunc(Number(c.authority) || 0) >= (early ? 4 : 3));
    return back.length ? `redraw:${back.map(c => c.uid).join(',')}` : 'keep';
}

/** Same as _swap_weakens in duel_ai.gd: swapping its ATK and DEF lowers what an attacker must beat
 *  (its ATK when it stands in ATK position, its DEF in DEF or Downed). */
function swapWeakens(c) {
    return c.position === 'def' || c.downed ? c.attack < c.defense : c.defense < c.attack;
}

/** Same as _hustle_useful in duel_ai.gd: a Card Forge Hustle only when one of its effects would do something. */
function hustleUseful(d, side, c) {
    const effects = c.effects || [];
    if (!effects.length) return true;
    const foes = d.foesOf(side);
    const allies = d.characters(side).filter(e => !d.inStasis(e.card));
    const enemies = foes.flatMap(f => d.characters(f)).filter(e => !d.inStasis(e.card));
    const worth = (x) => (x.card.token ? 0 : Math.trunc(Number(x.card.attack) || 0));
    for (const e of effects) {
        if (e.if_done) {   // ("If you do, ...": nothing by itself, but one that costs a better character than it takes isn't worth it)
            if (e.do === 'ko' && e.target === 'ally' && allies.length && Math.min(...allies.map(worth)) >= Math.max(0, ...enemies.map(worth))) return false;
            continue;
        }
        const what = String(e.do ?? '');
        switch (String(e.target ?? '')) {
            case 'ally': case 'allies':
                if (what === 'stand') { if (allies.some(x => x.card.downed)) return true; }
                else if (what === 'cleanse') { if (d.characters(side).some(x => d._afflicted(x.card))) return true; }   // (STASIS too)
                else if (allies.length) return true;
                break;
            case 'enemy': case 'enemies':
                if (what === 'swap') { if (enemies.some(x => swapWeakens(x.card))) return true; }   // (only when it makes them easier to beat)
                else if (enemies.length) return true;
                break;
            case 'all':   // (everyone's characters: worth it when it hits more of theirs than ours)
                if (enemies.length > allies.length) return true;
                break;
            default:
                if (what === 'discard') { if (foes.some(f => d.sides[f].hand.length)) return true; }
                else return true;
        }
    }
    return false;
}

/** Same as _cards_only in duel_ai.gd: a Hustle whose effects only take cards (PLUNDER from a hand, deck or
 *  Gutter) or SILENCE, so it does nothing for the board this turn. */
function cardsOnly(c) {
    const effects = c.effects || [];
    return effects.length > 0 && effects.every(e => (String(e.do ?? '') === 'plunder' && String(e.from ?? '') !== 'field') || String(e.do ?? '') === 'silence');
}

function deploy(d, side, level) {
    const s = d.sides[side];
    for (const slot of FRONT) if (d.canPromote(side, slot)) return { kind: 'promote', slot };
    const act = activation(d, side, level);
    if (act) return act;
    // A Hustle that only takes cards or SILENCEs waits while a character could take an empty lane (board first)
    const lane = SLOT_ORDER.find(i => s.field[i] == null);
    const deployable = lane !== undefined && s.hand.some(h => d.canSummon(side, h, lane));
    for (const c of s.hand) {
        if (d.canHustle(side, c) && hustleUseful(d, side, c) && !(deployable && level !== 'easy' && cardsOnly(c))) return { kind: 'hustle', uid: c.uid };
    }
    // A Hustle it set on an earlier turn, once it would do something
    for (const slot of BACK) {
        const c = s.field[slot];
        if (d.setHustleSlot(side, c) === slot && d.canHustle(side, c) && hustleUseful(d, side, c)) return { kind: 'hustle', uid: c.uid };
    }
    const t = threat(d, side);
    if (level !== 'easy') {
        // Stand up a defender that now out-muscles everything the opponent shows, or that can beat
        // something this turn (or fulfil its promotion by attacking a leader)
        const back = behind(d, side);
        for (const e of d.characters(side)) {
            if (e.card.position === 'def' && d.canChangePosition(side, e.slot)
                && (e.card.attack > t || hasPrey(d, side, e.card.attack, back) || leaderPromotion(d, side, e.card))) {
                return { kind: 'position', slot: e.slot };
            }
        }
        // A Heavy is worth a sacrifice when it's clearly worth more than the characters we'd give up
        let heavy = null;
        for (const c of s.hand) {
            if (DuelState.needsTribute(c) && d.canSummonSomewhere(side, c) && (heavy == null || deployValue(c) > deployValue(heavy))) heavy = c;
        }
        if (heavy != null) {
            // Its sacrifices: the characters least worth keeping (ties: the leftmost lane)
            const n = DuelState.tributesFor(heavy);
            const fodder = d.characters(side).filter(e => d.canSacrifice(side, e.slot))
                .map(e => ({ slot: e.slot, v: keepValue(e.card) }))
                .sort((x, y) => x.v - y.v || x.slot - y.slot).slice(0, n);
            const given = fodder.reduce((sum, f) => sum + f.v, 0);
            const margin = level === 'hard' ? 300 : 600;
            if (fodder.length === n && deployValue(heavy) >= given + margin) {
                return { kind: 'summon', uid: heavy.uid, slot: fodder[0].slot, tributes: fodder.map(f => f.slot),
                    position: deployPosition(d, side, heavy, t, level) };
            }
        }
    }
    const free = SLOT_ORDER.filter(i => s.field[i] == null);
    if (free.length) {
        let best = null;
        for (const c of s.hand) {
            if (!d.canSummon(side, c, free[0])) continue;
            if (level === 'easy') {
                best = c;
                break;
            }
            if (best == null || deployValue(c) > deployValue(best)) best = c;
        }
        if (best != null) {
            return { kind: 'summon', uid: best.uid, slot: free[0], position: deployPosition(d, side, best, t, level) };
        }
    } else if (level !== 'easy') {
        // Front row full: deploy over the character least worth keeping, for a clearly stronger one
        // (a Downed one counts half: it stands back up, if it isn't finished off first)
        const worth = (c) => (c.downed ? Math.trunc(c.attack / 2) : keepValue(c));
        const weakest = d.characters(side).filter(e => d.canSacrifice(side, e.slot))
            .map(e => ({ slot: e.slot, v: worth(e.card) })).sort((x, y) => x.v - y.v || x.slot - y.slot)[0];
        if (weakest != null) {
            let best = null;
            for (const c of s.hand) {
                if (d.canSummon(side, c, weakest.slot, weakest.slot) && (best == null || deployValue(c) > deployValue(best))) best = c;
            }
            if (best != null && deployValue(best) >= weakest.v + (level === 'hard' ? 400 : 800)) {
                return { kind: 'summon', uid: best.uid, slot: weakest.slot, tributes: [weakest.slot], position: deployPosition(d, side, best, t, level) };
            }
        }
    }
    for (const slot of BACK) {
        if (s.field[slot] == null) {
            // Ambushes first; then a Hustle it couldn't use now, to activate when it would do something
            for (const kind of ['ambush', 'hustle']) {
                for (const c of s.hand) if (c.cardType === kind && d.canSet(side, c, slot)) return { kind: 'set', uid: c.uid, slot };
            }
            break;
        }
    }
    return {};
}

/** Whether the attack on one of side's characters (an Ambush may answer it) would beat it. */
function attackHurts(d, side) {
    const ctx = d._attackCtx;
    if (!ctx || ctx.foe !== side) return true;
    const df = d.cardAt(side, ctx.target);
    if (!df) return true;
    const guard = df.downed || df.position === 'def' ? df.defense : df.attack;
    return ctx.att.attack + ctx.bonus >= guard;
}

// Activated abilities: same rules as _activation in duel_ai.gd
function activation(d, side, level = 'normal') {
    const s = d.sides[side];
    for (const slot of FRONT) {
        for (const k of d.activations(side, slot)) {
            const e = d.activateGroups(d.cardAt(side, slot))[k - 1][0];
            const n = Math.max(1, Math.trunc(Number(e.cost_n ?? 1)) || 1);
            const cost = String(e.cost ?? '');
            if (!d.fxHasTargets(side, slot, e)) continue;
            if (String(e.target ?? '') === 'all' && !allWorth(d, side, slot)) continue;
            if (cost === 'sacrifice') {
                // When the one it would give up (the weakest, as the prompt offers) is Downed (Hard: or weak)
                if (level === 'easy') continue;
                const fodder = d.characters(side).filter(x => x.slot !== slot)
                    .sort((a, b) => (toAttackValue(a.card) - toAttackValue(b.card)) || a.slot - b.slot)[0];
                if (!fodder || keepValue(fodder.card) > (level === 'hard' ? 600 : -1)) continue;
            }
            if (cost === 'morale' && s.morale <= n * 3) continue;
            if (cost === 'discard' && s.hand.length < n + 2) continue;
            if (cost === 'exhaust' && (d.phase !== 'brawl' || d.canAttackWith(side, slot))) continue;
            return { kind: 'activate', slot, fx: k };
        }
    }
    // Gutter abilities: the same checks (exile_self, the card leaving the game, is always worth it)
    for (const g of s.gutter) {
        for (const k of d.gutterActivations(side, g.uid)) {
            const e = d.fxGroups(g, 'gutter')[k - 1][0];
            const n = Math.max(1, Math.trunc(Number(e.cost_n ?? 1)) || 1);
            const cost = String(e.cost ?? '');
            if (String(e.target ?? '') === 'all' && !allWorth(d, side, -10)) continue;
            if (cost === 'sacrifice') {
                if (level === 'easy') continue;
                const fodder = d.characters(side).sort((a, b) => (toAttackValue(a.card) - toAttackValue(b.card)) || a.slot - b.slot)[0];
                if (!fodder || keepValue(fodder.card) > (level === 'hard' ? 600 : -1)) continue;
            }
            if (cost === 'morale' && s.morale <= n * 3) continue;
            if (cost === 'discard' && s.hand.length < n + 2) continue;
            return { kind: 'gutter', uid: g.uid, fx: k };
        }
    }
    return null;
}

/** An effect on every character (target "all") from the card in slot: worth it when it hits more of
 *  the opponents' characters than the CPU's own (not counting that card). Same as _all_worth in duel_ai.gd. */
function allWorth(d, side, slot) {
    const mine = d.characters(side).filter(x => x.slot !== slot && !d.inStasis(x.card)).length;
    const theirs = d.foesOf(side).flatMap(f => d.characters(f)).filter(x => !d.inStasis(x.card)).length;
    return theirs > mine;
}

function brawl(d, side, level) {
    // Maya Lv.3 buffs an ally before the punches start
    for (const slot of FRONT) if (d.canUseAbility(side, slot)) return { kind: 'ability', slot };
    const act = activation(d, side, level);
    if (act) return act;
    // Easy and Normal take the first attacker's best hit; Hard picks the best hit of all
    let plan = {}, planScore = 0;
    const back = level !== 'easy' && behind(d, side);
    for (const slot of FRONT) {
        if (!d.canAttackWith(side, slot)) continue;
        if (level === 'easy' && roll(d, side, slot) < 35) continue;   // an easy CPU sometimes forgets to attack
        const att = d.cardAt(side, slot);
        let best = NO_TARGET;
        let bestFoe = '';
        let bestScore = 0;
        for (const foe of d.foesOf(side)) {
            // FFA: a little extra for hitting whoever is weakest, so the CPU closes players out
            const focus = d.ffa ? (6000 - d.sides[foe].morale) / 6000 : 0;
            for (const t of d.attackTargets(side, foe, slot)) {
                let score;
                if (t === DIRECT) {
                    // Finish the game (or a player) if this hit does it; otherwise chip their morale
                    score = att.attack >= d.sides[foe].morale ? 100 : 2.5 + att.attack / 2000 + focus;
                } else if (t === LEADER) {
                    // Knock out a dormant leader when one hit does it; chipping its Influence is a last resort
                    score = att.attack >= d.sides[foe].leader.influence ? 4 : 0.5;
                    // A Striver whose promotion is "attacks a leader" (Malachar): worth more than most hits
                    if (level !== 'easy' && leaderPromotion(d, side, att)) score = Math.max(score, 3.5);
                } else {
                    score = targetScore(att, d.cardAt(foe, t), level, back);
                    if (score > 0) score += focus * 0.5;
                }
                if (score > bestScore) {
                    bestScore = score;
                    best = t;
                    bestFoe = foe;
                    if (level === 'easy') break;
                }
            }
            if (level === 'easy' && best !== NO_TARGET) break;
        }
        const hit = (t) => (d.ffa ? { kind: 'attack', from: slot, target: t, foe: bestFoe } : { kind: 'attack', from: slot, target: t });
        if (best !== NO_TARGET && level !== 'hard') return hit(best);
        if (best !== NO_TARGET && bestScore > planScore) {
            planScore = bestScore;
            plan = hit(best);
        }
    }
    return plan;
}

/** Hard, before ending its turn: characters in ATK that would lose to an enemy that can attack
 *  next turn switch to DEF, so a lost brawl costs no Morale. Same as _brace in duel_ai.gd. */
function brace(d, side) {
    let danger = 0;
    for (const foe of d.foesOf(side)) {
        for (const e of d.characters(foe)) if (!e.card.downed && !e.card.face_down) danger = Math.max(danger, e.card.attack);
    }
    for (const slot of FRONT) {
        const c = d.cardAt(side, slot);
        if (c && c.position === 'atk' && c.cardType !== 'leader' && danger > c.attack && d.canChangePosition(side, slot)) return { kind: 'position', slot };
    }
    return {};
}

/** How much the CPU wants to attack this enemy character (0 = not worth it). */
function targetScore(att, df, level, back = false) {
    let score = 0;
    if (df.face_down) score = att.attack >= 1600 ? 1 : 0;   // unknown DEF: only strong attackers try
    else if (df.downed) score = att.attack > df.defense ? 3 : 0;
    else if (df.position === 'def') score = att.attack > df.defense ? 2 : 0;
    else if (att.attack > df.attack) score = 2 + (att.attack - df.attack) / 1000;
    else if (level === 'hard' && att.attack === df.attack && att.base_attack < df.base_attack) score = 1.5;   // even trade, our weaker card
    else if (back && att.attack === df.attack) score = 1.2;   // behind: an even trade (both go Down) still thins their side
    if (df.shield) score *= 0.5;   // the hit only pops the shield
    return score;
}

/** The order an Activate's sacrifice prompt offers allies in (DuelState attackValue). */
function toAttackValue(c) {
    return Math.trunc(Number(c.attack) || 0) + (c.downed ? 0 : 1);
}

/** How much a character is worth keeping (lowest = the first to sacrifice for a Heavy). */
function keepValue(c) {
    if (c.downed) return -1;
    let v = c.attack;
    if (c.poison !== undefined || c.bleed !== undefined) v -= 500;
    return v;
}

/** What a card from the hand is worth on the field (same as _deploy_value in duel_ai.gd): its ATK, or
 *  most of its DEF for a wall, plus a little for a Guard and for what it does when deployed. */
function deployValue(c) {
    let v = Math.max(Math.trunc(Number(c.base_attack) || 0), Math.trunc((Number(c.base_defense) || 0) * 4 / 5));
    const fx = c.effects || [];
    if (fx.some(e => String(e.when ?? '') === 'passive' && ['guard', 'taunt'].includes(String(e.do ?? '')))) v += 300;
    if (fx.some(e => String(e.when ?? '') === 'deploy')) v += 300;
    return v;
}

/** ATK unless it can't stand up to the biggest threat; a clear wall (DEF at least twice ATK) always DEF.
 *  Above Easy, also ATK when it can beat something this turn (a trade, like a person would make) or
 *  fulfil its promotion by attacking a leader. Same as _deploy_position in duel_ai.gd. */
function deployPosition(d, side, c, t, level) {
    const atk = Math.trunc(Number(c.base_attack) || 0);
    if ((Number(c.base_defense) || 0) >= atk * 2) return 'def';
    if (atk >= t) return 'atk';
    if (level !== 'easy' && (hasPrey(d, side, atk, behind(d, side)) || leaderPromotion(d, side, c))) return 'atk';
    return 'def';
}

/** Whether a character with this ATK could beat one of the opponents' this turn (or hit them directly);
 *  back (behind): an even trade counts too. Same as _has_prey in duel_ai.gd. */
function hasPrey(d, side, atk, back) {
    if (d.noAttacksYet()) return false;
    for (const foe of d.foesOf(side)) {
        for (const t of d.attackTargets(side, foe)) {
            if (t === DIRECT) return true;
            if (t === LEADER) continue;
            const df = d.cardAt(foe, t);
            if (df == null || df.face_down || df.shield) continue;
            const guard = df.downed || df.position === 'def' ? df.defense : df.attack;
            if (atk > guard || (back && atk === guard && !df.downed && df.position !== 'def')) return true;
        }
    }
    return false;
}

/** A Striver that promotes when it attacks a leader (Malachar), its next level waiting, with a leader
 *  it can attack this turn. Same as _leader_promotion in duel_ai.gd. */
function leaderPromotion(d, side, c) {
    if (c.subtype !== 'striver' || !(c.effects || []).some(e => String(e.when ?? '') === 'attack_leader' && String(e.do ?? '') === 'promote')) return false;
    if (d.noAttacksYet() || !d._nextInHideout(side, c)) return false;
    return d.foesOf(side).some(f => d.leaderDormant(f));
}

/** Whether the CPU is losing: less Morale than an opponent, or less standing ATK on its side than
 *  one of theirs. Same as _behind in duel_ai.gd. */
function behind(d, side) {
    const power = (who) => d.characters(who).reduce((n, e) => n + (e.card.downed ? 0 : Math.trunc(Number(e.card.attack) || 0)), 0);
    const mine = power(side);
    return d.foesOf(side).some(f => d.sides[f].morale > d.sides[side].morale || power(f) > mine);
}

/** A repeatable 0-99 "dice roll" (must match duel_ai.gd). */
function roll(d, side, slot) {
    return (d.turn * 37 + slot * 53 + d.sides[side].hand.length * 17) % 100;
}

/** The strongest face-up attacker any opponent shows. */
function threat(d, side) {
    let t = 0;
    for (const foe of d.foesOf(side)) {
        for (const e of d.characters(foe)) {
            if (e.card.position === 'atk' && !e.card.downed && !e.card.face_down) t = Math.max(t, e.card.attack);
        }
    }
    return t;
}

function weakest(hand) {
    let worst = hand[0];
    for (const c of hand) {
        if (c.authority * 1000 + c.base_attack < worst.authority * 1000 + worst.base_attack) worst = c;
    }
    return worst;
}

export { DuelState };
