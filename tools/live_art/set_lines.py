"""Puts lines written by hand ("arso_001 | fire .2 .16 .4 out; embers .6") into godot/data/live_art.json, checking each.

  python tools/live_art/set_lines.py <file> ...     (the words are explained in the data file's _about)
"""
import json, os, re, subprocess, sys
import burn

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.path.join(ROOT, 'godot', 'data', 'live_art.json')
GD = open(os.path.join(ROOT, 'godot', 'scripts', 'ui', 'live_art.gd'), encoding='utf8').read()
table = lambda name: set(re.findall(r'"(\w+)"', re.search(r'const %s := [\[{](.*?)\n?[\]}]\n' % name, GD, re.S).group(1)))
SPRITES, ZONES, MASKS, AIR, PROPS, WAYS = (table(n) for n in ('SPRITES', 'ZONES', 'MASKS', 'AIR', 'PROPS', 'WAYS'))
PALETTES = set(re.findall(r'"(\w+)": \["#', GD))
NUM, HEX = re.compile(r'^-?\d*\.?\d+$'), re.compile(r'^#[0-9a-f]{6}$')


def problem(line):
    n = {'s': 0, 'z': 0}
    pals = set()
    for item in line.split(';'):
        w = item.split()
        if not w:
            return 'an empty item'
        v, nums, words = w[0], [x for x in w[1:] if NUM.match(x)], [x for x in w[1:] if not NUM.match(x)]
        if v in SPRITES:
            n['s'] += 1
            if len(nums) != 3:
                return f'{v}: x, y and size'
            for x in words:
                if x in PALETTES:
                    pals.add(x)
                elif x not in ('behind', 'front', 'tucked', 'out', 'flip') and not re.match(r'^(a-?\d+|x\d*\.?\d+|z\d*\.?\d+)$', x):
                    return f'{v}: {x}?'
        elif v == 'burn':
            n['z'] += any(re.match(r'^a-?\d+$', x) for x in words)
            if len(nums) != 4:
                return f'burn: {len(nums)} numbers'
            for x in words:
                if x not in burn.KINDS and x != 'far' and not re.match(r'^(a-?\d+|x\d*\.?\d+)$', x):
                    return f'burn: {x}?'
        elif v in ZONES:
            n['z'] += 1
            if len(nums) not in ({'flow': (6,), 'scroll': (6,)}.get(v, (5,))):
                return f'{v}: {len(nums)} numbers'
            for x in words:
                if x not in MASKS and x not in ('far', 'near', 'slow', 'top', 'bottom') and not HEX.match(x):
                    return f'{v}: {x}?'
        elif v in AIR:
            if any(not HEX.match(x) for x in words):
                return f'{v}: {words}'
        elif v == 'drop':
            if any(p not in PROPS for p in words[0].split(',')) or any(x not in WAYS for x in words[1:]):
                return f'drop: {words}'
        elif v == 'clean':
            if len(nums) != 4 or words[0] not in ('hot', 'glow', 'all'):
                return 'clean: four numbers and hot, glow or all'
        elif v not in ('deep', 'still'):
            return f'{v}?'
    if n['s'] > 7 or n['z'] > 6 or len(pals) > 4:
        return f"{n['s']} effects (7 at most), {n['z']} zones (6), {len(pals)} palettes (4)"
    return ''


def main():
    d = json.load(open(DATA, encoding='utf8')) if os.path.exists(DATA) else {'cards': {}}
    known = set(json.loads(subprocess.check_output(['node', '--input-type=module', '-e',
        "import {CARD_CATALOG as c} from './shared/cards.js'; console.log(JSON.stringify(Object.values(c).filter(x=>x.artFx).map(x=>x.id)))"], cwd=ROOT)))
    bad = 0
    for f in sys.argv[1:]:
        for row in open(f, encoding='utf8'):
            if '|' not in row:
                continue
            cid, line = (x.strip() for x in row.split('|', 1))
            cid = 'card_' + cid
            why = '' if cid in known else 'no such animated card'
            why = why or problem(line)
            if why:
                print(cid, '->', why)
                bad += 1
            else:
                d['cards'][cid] = line
    d['cards'] = dict(sorted(d['cards'].items()))
    json.dump(d, open(DATA, 'w', encoding='utf8', newline='\n'), ensure_ascii=False, indent=1)
    print(len(d['cards']), 'of', len(known), 'cards have a line;', bad, 'refused')
    sys.exit(1 if bad else 0)


main()
