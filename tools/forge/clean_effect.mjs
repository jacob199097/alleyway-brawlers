// One of a card's effects as the game keeps it: every setting the Forge can write (its cleanFx), each as the right kind of
// value, and nothing else. A setting missing here is lost on the way into the game, and the card stops doing what it
// says: tools/forge/forge.test.mjs checks this against the Forge's page.
const int = (v) => Math.trunc(Number(v ?? 0)) || 0;

export function cleanEffect(e) {
    const out = {};
    // (cost: an Activate ability's cost; per: "for each"; token: the token card's id; label: a
    // "choose one" option's text; from: "foe" = revive from the opponent's Gutter, and PLUNDER's
    // hand / deck / gutter / field; cost "exile_self": a Gutter ability that EXILES the card itself;
    // position: "def" = revive / call puts the character in DEF; to: "self" = damage hits the card's own player)
    // (luck: coin / die; if_luck: follows the last flip or roll; if2 / n2 / if2_clan: a second condition, both must hold;
    // negates: whose effects NEGATE stops)
    for (const k of ['when', 'do', 'target', 'until', 'clan', 'kind', 'if', 'role', 'name', 'cost', 'per', 'per_clan', 'per_kind', 'token', 'label', 'luck', 'if_luck', 'only', 'from', 'position', 'to', 'if2', 'negates']) if (e[k] != null && e[k] !== '') out[k] = String(e[k]);
    // (luck_on: the die roll needed; discard_n: what Loot discards, 0 = none; total: once this much has added up;
    // combo_n: the chain COMBO needs)
    for (const k of ['atk', 'def', 'amount', 'n', 'times', 'max_auth', 'level', 'cost_n', 'per_max', 'luck_on', 'discard_n', 'count', 'n2', 'total', 'combo_n']) if (e[k] != null && e[k] !== '') out[k] = int(e[k]);
    if (e.once) out.once = true;
    if (e.echo) out.echo = true;   // it happens again at the start of your next turn
    if (e.ask) out.ask = true;     // "you may": the player is asked when it would happen
    if (e.or) out.or = true;   // "choose one": this effect or the next
    if (e.if_done) out.if_done = true;   // "If you do, ...": only if the effect before did something
    if (e.choose) out.choose = true;   // search / recover / revive: the player picks the card
    if (e.reveal) out.reveal = true;
    if (e.negate) out.negate = true;   // an Ambush's effect: ... and negate the attack (the attack stops)   // search: every player sees what it found (otherwise only its owner)
    for (const k of ['if_clan', 'when_clan', 'if2_clan']) if (e[k] != null) out[k] = String(e[k]);   // ("" = any clan, so kept)
    if (Array.isArray(e.statuses) && e.statuses.length) out.statuses = e.statuses.map(String);   // immune: only these
    return out;
}

/** Settings of an effect that cleanEffect would lose (worth a warning: the game's rules may not know them either). */
export function lostSettings(e) {
    const kept = cleanEffect(e);
    return Object.keys(e || {}).filter((k) => e[k] != null && e[k] !== '' && e[k] !== false && !(k in kept));
}
