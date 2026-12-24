"""The moving parts of living card art (card_live.gdshader): simulated here, inked in comic colours by the shader.

  blender -b --factory-startup --python tools/blender/make_live_fx.py -- fire|smoke|burst|props

Writes what each looks like from the front, frame by frame, to builds/live_fx/<name>.npy (or props/*.png); then
  python tools/live_art/pack_fx.py      puts them on assets/live/fx.webp and props.webp, with the bolts, sparks and splashes (drawn there)
"""
import math, os, random, shutil, sys, time
import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'builds', 'live_fx')
os.makedirs(OUT, exist_ok=True)
what = sys.argv[-1]
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24


def domain(size, z, res, frames, kind='GAS'):
    sc.frame_start, sc.frame_end = 1, frames
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, z))
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    m = o.modifiers.new('f', 'FLUID')
    m.fluid_type = 'DOMAIN'
    d = m.domain_settings
    d.domain_type = kind
    d.resolution_max = res
    d.cache_type = 'ALL'
    d.cache_directory = os.path.join(OUT, 'cache_' + what)
    shutil.rmtree(d.cache_directory, ignore_errors=True)
    d.cache_frame_start, d.cache_frame_end = 1, frames
    return o, d


def flow(radius, at, kind, behaviour='INFLOW'):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=at)
    o = bpy.context.object
    m = o.modifiers.new('f', 'FLUID')
    m.fluid_type = 'FLOW'
    s = m.flow_settings
    s.flow_type, s.flow_behavior = kind, behaviour
    return o, s


def bake(dom):
    bpy.context.view_layer.objects.active = dom
    dom.select_set(True)
    print(what, 'bake', bpy.ops.fluid.bake_all(), round(time.time() - t0, 1), 's')


def open_sides(d, sides):
    for b in ('left', 'right', 'front', 'back', 'top', 'bottom'):
        setattr(d, 'use_collision_border_' + b, b not in sides)


def noise(s, frames, size, scale):
    tx = bpy.data.textures.new('n', 'CLOUDS')
    tx.noise_scale = scale
    s.use_texture, s.noise_texture, s.texture_size = True, tx, size
    for fr, z in ((1, 0), (frames, frames / 14)):
        s.texture_offset = z
        s.keyframe_insert('texture_offset', frame=fr)


def seen(dom, frames):
    """The gas from the front: [frame][heat, smoke][row from the top][column], each added up through its depth."""
    out = []
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
        ds = dom.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers['f'].domain_settings
        x, y, z = ds.domain_resolution
        g = []
        for a in ('flame_grid', 'density_grid'):
            v = np.zeros(x * y * z, np.float32)
            src = getattr(ds, a)
            if len(src) == len(v):
                src.foreach_get(v)
            g.append(v.reshape(z, y, x).sum(1)[::-1])
        out.append(g)
    a = np.array(out, np.float32)
    np.save(os.path.join(OUT, what + '.npy'), a)
    print(what, 'saved', a.shape, a.max((0, 2, 3)), round(time.time() - t0, 1), 's')


if what == 'fire':
    N = 84
    dom, d = domain((1.1, .7, 2), 1, 176, N)
    d.vorticity, d.burning_rate, d.flame_smoke, d.flame_vorticity = .35, .9, .6, .7
    d.alpha, d.beta, d.flame_max_temp = .6, 2.2, 2.6
    d.use_dissolve_smoke, d.dissolve_speed = True, 22
    open_sides(d, ('left', 'right', 'front', 'back', 'top', 'bottom'))
    o, s = flow(.13, (0, 0, .16), 'BOTH')
    s.fuel_amount, s.temperature, s.density, s.surface_distance = 1.3, 2, .5, 1.2
    s.use_initial_velocity, s.velocity_coord = True, (0, 0, .5)
    noise(s, N, .6, .18)
    bake(dom)
    seen(dom, N)
elif what == 'smoke':
    N = 110
    dom, d = domain((1.3, .8, 2), 1, 128, N)
    d.vorticity, d.alpha, d.beta = .18, .35, 1.1
    d.use_dissolve_smoke, d.dissolve_speed = True, 58
    open_sides(d, ('left', 'right', 'front', 'back', 'top', 'bottom'))
    o, s = flow(.12, (0, 0, .15), 'SMOKE')
    s.temperature, s.density, s.surface_distance = 1.4, 1.2, 1.2
    s.use_initial_velocity, s.velocity_coord = True, (0, 0, .35)
    noise(s, N, .5, .2)
    bake(dom)
    seen(dom, N)
elif what == 'burst':
    N = 48
    dom, d = domain((1.8, 1.3, 2.2), 1.1, 128, N)
    d.vorticity, d.burning_rate, d.flame_smoke, d.flame_vorticity = .5, .75, 1.4, .8
    d.alpha, d.beta, d.flame_max_temp = .5, 2.6, 3
    d.use_dissolve_smoke, d.dissolve_speed = True, 26
    open_sides(d, ('left', 'right', 'front', 'back', 'top'))
    o, s = flow(.26, (0, 0, .3), 'BOTH')
    s.fuel_amount, s.temperature, s.density, s.surface_distance = 2.2, 3, 1, 1.5
    s.use_initial_velocity, s.velocity_normal, s.velocity_coord = True, 1.8, (0, 0, 1.2)
    noise(s, N, .5, .25)
    for fr, on in ((1, True), (7, True), (8, False)):
        s.use_inflow = on
        s.keyframe_insert('use_inflow', frame=fr)
    bake(dom)
    seen(dom, N)
elif what == 'props':
    # Things that tumble through the pictures: 16 frames of a full turn each, flat comic shading and an ink outline
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = 128
    sc.view_settings.view_transform = 'Standard'
    bpy.ops.object.camera_add(location=(0, -6, 0), rotation=(math.pi / 2, 0, 0))
    cam = bpy.context.object
    cam.data.type, cam.data.ortho_scale = 'ORTHO', 2.3
    sc.camera = cam
    bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), 0, math.radians(-35)))
    bpy.context.object.data.energy = 3

    def ink():
        m = bpy.data.materials.new('ink')
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        e, o = t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeOutputMaterial')
        e.inputs[0].default_value = (.006, .005, .01, 1)
        t.links.new(e.outputs[0], o.inputs[0])
        m.use_backface_culling = True
        return m

    INK = ink()

    def toon(col, dark=.32, mid=.72):
        m = bpy.data.materials.new('toon')
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        n = {k: t.nodes.new('ShaderNode' + k) for k in ('BsdfDiffuse', 'ShaderToRGB', 'ValToRGB', 'Mix', 'Emission', 'OutputMaterial')}
        n['BsdfDiffuse'].inputs[0].default_value = (1, 1, 1, 1)
        r = n['ValToRGB'].color_ramp
        r.interpolation = 'CONSTANT'
        r.elements[0].color = (dark,) * 3 + (1,)
        r.elements[1].position, r.elements[1].color = .62, (1, 1, 1, 1)
        q = r.elements.new(.22)
        q.color = (mid,) * 3 + (1,)
        mx = n['Mix']
        mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
        mx.inputs['Factor'].default_value = 1
        cols = [s for s in mx.inputs if s.type == 'RGBA']
        cols[1].default_value = (*col, 1)
        t.links.new(n['BsdfDiffuse'].outputs[0], n['ShaderToRGB'].inputs[0])
        t.links.new(n['ShaderToRGB'].outputs[0], n['ValToRGB'].inputs[0])
        t.links.new(n['ValToRGB'].outputs[0], cols[0])
        t.links.new([s for s in mx.outputs if s.type == 'RGBA'][0], n['Emission'].inputs[0])
        t.links.new(n['Emission'].outputs[0], n['OutputMaterial'].inputs[0])
        return m

    def mesh(verts, faces, mats, face_mat=None, smooth=False):
        me = bpy.data.meshes.new('m')
        me.from_pydata(verts, [], faces)
        o = bpy.data.objects.new('m', me)
        sc.collection.objects.link(o)
        for m in mats:
            me.materials.append(m)
        for i, p in enumerate(me.polygons):
            p.material_index = face_mat[i] if face_mat else 0
            p.use_smooth = smooth
        return o

    def slab(pts, thick, front, back=None, edge=None):
        n = len(pts)
        v = [(x, -thick, z) for x, z in pts] + [(x, thick, z) for x, z in pts]
        f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        o = mesh(v, f, [front, back or front, edge or front], [0, 1] + [2] * n)
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
        o.select_set(False)
        return o

    def round_rect(w, h, r, k=4):
        out = []
        for cx, cz, a in ((w - r, h - r, 0), (-w + r, h - r, 90), (-w + r, -h + r, 180), (w - r, -h + r, 270)):
            out += [(cx + r * math.cos(math.radians(a + 90 * i / k)), cz + r * math.sin(math.radians(a + 90 * i / k))) for i in range(k + 1)]
        return out

    def disc(r, n=24):
        return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def turned(profile, mat, n=16):
        v, f = [], []
        for r, z in profile:
            v += [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]
        for j in range(len(profile) - 1):
            f += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
        f += [tuple(range(n))[::-1], tuple(range((len(profile) - 1) * n, len(profile) * n))]
        return mesh(v, f, [mat], None, True)

    def lump(seed, mat, rough=.28, sub=2, squash=(1, 1, 1)):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=.72)
        o = bpy.context.object
        rnd = random.Random(seed)
        for v in o.data.vertices:
            v.co = v.co * (1 + (rnd.random() - .5) * 2 * rough)
            v.co = (v.co.x * squash[0], v.co.y * squash[1], v.co.z * squash[2])
        o.data.materials.append(mat)
        return o

    white, black, red = toon((.93, .92, .88)), toon((.02, .02, .03)), toon((.72, .03, .05))
    gold, brass, steel = toon((1, .66, .12)), toon((.86, .5, .14)), toon((.55, .6, .68))
    heart = [(0, -.34), (.3, 0), (.32, .16), (.2, .28), (.06, .22), (0, .12), (-.06, .22), (-.2, .28), (-.32, .16), (-.3, 0)]

    def p_card():
        return [slab(round_rect(.55, .8, .1), .012, white, toon((.35, .02, .1)), white)] + [slab([(x * .9, z * .9 - .02) for x, z in heart], .02, red)]

    def p_spade():
        sp = [(x, -z) for x, z in heart] + []
        return [slab(round_rect(.55, .8, .1), .012, white, toon((.03, .05, .25)), white), slab([(x * .9, z * .9 + .06) for x, z in sp][::-1], .02, black), slab([(-.05, -.12), (.05, -.12), (.13, -.4), (-.13, -.4)], .02, black)]

    def p_chip():
        out = [slab(disc(.72), .09, red, red, white), slab(disc(.42), .1, white), slab(disc(.34), .105, red)]
        for i in range(6):
            a = i * math.pi / 3
            c, s = math.cos(a), math.sin(a)
            out.append(slab([(c * r - s * w, s * r + c * w) for r, w in ((.5, -.09), (.725, -.12), (.725, .12), (.5, .09))], .1, white))
        return out

    def p_coin():
        return [slab(disc(.72), .06, gold, gold, brass), slab(disc(.56), .065, brass), slab(disc(.5), .07, gold), slab([(0, .3), (.2, 0), (0, -.3), (-.2, 0)], .085, brass)]

    def p_die():
        bpy.ops.mesh.primitive_cube_add(size=1.02)
        o = bpy.context.object
        b = o.modifiers.new('b', 'BEVEL'); b.width, b.segments = .1, 3
        o.data.materials.append(red)
        out = [o]
        spots = {(0, -1, 0): [(0, 0)], (0, 1, 0): [(a, b) for a in (-.26, .26) for b in (-.28, 0, .28)], (1, 0, 0): [(-.25, .25), (.25, -.25)], (-1, 0, 0): [(a, b) for a in (-.26, .26) for b in (-.26, .26)] + [(0, 0)],
                 (0, 0, 1): [(-.25, .25), (0, 0), (.25, -.25)], (0, 0, -1): [(a, b) for a in (-.26, .26) for b in (-.26, .26)]}
        for n, at in spots.items():
            for a, b_ in at:
                p = [0, 0, 0]
                i = [k for k in range(3) if n[k] == 0]
                p[i[0]], p[i[1]] = a, b_
                bpy.ops.mesh.primitive_uv_sphere_add(radius=.105, segments=12, ring_count=8, location=[p[k] + n[k] * .5 for k in range(3)])
                q = bpy.context.object
                q.scale = [1 if n[k] == 0 else .25 for k in range(3)]
                q.data.materials.append(white)
                q['plain'] = 1
                out.append(q)
        return out

    def p_casing():
        return [turned([(.24, -.75), (.27, -.74), (.27, -.66), (.2, -.63), (.24, -.58), (.24, .3), (.16, .5), (.16, .78), (.12, .78), (.12, .5)], brass)]

    def p_tag():
        o = slab(round_rect(.42, .78, .38, 6), .035, steel)
        bars = [slab([(-.26, z - .035), (.26, z - .035), (.26, z + .035), (-.26, z + .035)], .045, toon((.25, .28, .33))) for z in (.1, -.08, -.26)]
        return [o, slab([(x * .1, z * .1 + .58) for x, z in disc(1, 12)], .045, black)] + bars

    def p_crystal():
        n, v = 6, [(0, 0, .95)]
        v += [(.3 * math.cos(i * math.pi / 3), .24 * math.sin(i * math.pi / 3), .45) for i in range(n)]
        v += [(.34 * math.cos(i * math.pi / 3), .28 * math.sin(i * math.pi / 3), -.5) for i in range(n)] + [(0, 0, -.92)]
        f = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i, 7 + i, 7 + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)] + [(13, 7 + (i + 1) % n, 7 + i) for i in range(n)]
        return [mesh(v, f, [toon((.62, .3, 1), .4, .75)])]

    def p_rock():
        return [lump(8, toon((.12, .1, .14), .3, .62), .4, 2, (1.15, .78, .85))]

    def p_bone():
        m = toon((.86, .8, .66))
        out = [turned([(.05, -.6), (.12, -.58), (.09, -.3), (.085, .3), (.12, .58), (.05, .6)], m, 10)]
        for z in (-.66, .66):
            for x in (-.13, .13):
                bpy.ops.mesh.primitive_uv_sphere_add(radius=.17, segments=14, ring_count=8, location=(x, 0, z))
                bpy.context.object.data.materials.append(m)
                for p in bpy.context.object.data.polygons: p.use_smooth = True
                out.append(bpy.context.object)
        return out

    def p_leaf():
        return [slab([(0, -.8), (.22, -.45), (.42, -.05), (.34, .35), (0, .85), (-.34, .35), (-.42, -.05), (-.22, -.45)], .012, toon((.3, .5, .08)), toon((.2, .36, .06))), slab([(-.02, -.8), (.02, -.8), (.02, .6), (-.02, .6)], .03, toon((.12, .22, .03)))]

    def p_glass():
        return [slab([(-.4, -.6), (.15, -.78), (.5, .1), (.1, .8), (-.25, .25)], .03, toon((.65, .9, 1), .55, .8))]

    def p_plank():
        return [slab([(-.17, -.85), (0, -.72), (.17, -.86), (.17, .7), (.05, .86), (-.06, .72), (-.17, .8)], .08, toon((.36, .17, .07)))]

    def p_note():
        w = [(x, .1 * math.sin(x * 4)) for x in [-.85 + .17 * i for i in range(11)]]
        def strip(h, off, mat):
            v = [(x, y + off, -h) for x, y in w] + [(x, y + off, h) for x, y in w]
            f = [(i, i + 1, 12 + i, 11 + i) for i in range(10)]
            return mesh(v, f + [q[::-1] for q in f], [mat])
        a = strip(.4, 0, toon((.3, .62, .3)))
        b = strip(.26, -.075, toon((.55, .82, .5))); b['plain'] = 1
        c = strip(.26, .075, toon((.55, .82, .5))); c['plain'] = 1
        return [a, b, c]

    def p_feather():
        l, r = [], []
        for i in range(9):
            z = -.45 + 1.3 * i / 8
            w = .24 * math.sin(math.pi * min(1, (i + 1) / 9.5)) ** .6
            r.append((w + .03 * (i % 2), z)); l.append((-w - .03 * ((i + 1) % 2), z))
        return [slab(r + [(0, .95)] + l[::-1], .012, toon((1, .42, .08))), slab([(-.02, -.9), (.02, -.9), (.012, .8), (-.012, .8)], .03, toon((.5, .1, .02)))]

    def p_skull():
        m = toon((.88, .84, .72))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.56, segments=20, ring_count=14, location=(0, 0, .16))
        h = bpy.context.object; h.scale = (.95, 1.08, .95); h.data.materials.append(m)
        for p in h.data.polygons: p.use_smooth = True
        out = [h, slab([(-.3, -.72), (.3, -.72), (.36, -.2), (-.36, -.2)], .3, m)]
        out[1].location = (0, -.16, 0)
        for x in (-.22, .22):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.17, segments=12, ring_count=8, location=(x, -.5, .1))
            bpy.context.object.data.materials.append(black); bpy.context.object['plain'] = 1; out.append(bpy.context.object)
        n = slab([(-.07, -.16), (.07, -.16), (0, .02)], .05, black); n.location = (0, -.56, 0); n['plain'] = 1; out.append(n)
        for x in (-.18, -.06, .06, .18):
            t = slab([(x - .015, -.7), (x + .015, -.7), (x + .015, -.42), (x - .015, -.42)], .03, black); t.location = (0, -.47, 0); t['plain'] = 1; out.append(t)
        return out

    def p_page():
        a = slab([(-.55, -.75), (.4, -.78), (.55, -.6), (.52, .76), (-.5, .8)], .012, toon((.86, .8, .64)))
        return [a] + [slab([(-.38, z - .03), (.36, z - .03), (.36, z + .03), (-.38, z + .03)], .02, toon((.3, .25, .2))) for z in (.5, .3, .1, -.1, -.3, -.5)]

    only = [int(x) for x in os.environ.get('PROPS', '').split(',') if x]   # (PROPS=13: just that one again)
    PROPS = [p_card, p_spade, p_chip, p_coin, p_die, p_casing, p_tag, p_crystal, p_rock, p_bone, p_leaf, p_glass, p_plank, p_note, p_feather, p_skull, p_page]
    os.makedirs(os.path.join(OUT, 'props'), exist_ok=True)
    for i, make in enumerate(PROPS):
        if only and i not in only:
            continue
        parts = make()
        piv = bpy.data.objects.new('pivot', None)
        sc.collection.objects.link(piv)
        for o in parts:
            o.parent = piv
            if not o.get('plain'):   # the ink outline: the shape again, inside out and a little bigger
                o.data.materials.append(INK)
                s = o.modifiers.new('ink', 'SOLIDIFY')
                s.thickness, s.offset, s.use_flip_normals = -.055, -1, True
                s.material_offset = len(o.data.materials)
                s.use_rim = False
        for fr in range(16):
            a = 2 * math.pi * fr / 16
            piv.rotation_mode = 'XYZ'
            piv.rotation_euler = (a, .35 * math.sin(a), a) if make in (p_die, p_rock, p_skull, p_bone, p_casing, p_crystal, p_plank) else (.5 * math.sin(a), .5, a)
            sc.render.filepath = os.path.join(OUT, 'props', '%02d_%02d.png' % (i, fr))
            bpy.ops.render.render(write_still=True)
        for o in parts + [piv]:
            bpy.data.objects.remove(o)
    print('props saved', len(PROPS), round(time.time() - t0, 1), 's')
