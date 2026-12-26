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

    def hull(seed, n, squash, mats, edge=.05):
        """A broken stone: what a handful of points close in, its worn edges paler."""
        import bmesh
        rnd, b = random.Random(seed), bmesh.new()
        for i in range(n):   # (spread evenly, then knocked about)
            z = 1 - 2 * (i + .5) / n
            a, q, k = i * 2.39996, math.sqrt(1 - z * z), rnd.uniform(.66, .92)
            b.verts.new(((q * math.cos(a) + rnd.gauss(0, .17)) * k * squash[0], (q * math.sin(a) + rnd.gauss(0, .17)) * k * squash[1], (z + rnd.gauss(0, .17)) * k * squash[2]))
        bmesh.ops.convex_hull(b, input=b.verts)
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
        bmesh.ops.dissolve_limit(b, angle_limit=.3, verts=b.verts, edges=b.edges)
        me = bpy.data.meshes.new('stone')
        b.to_mesh(me)
        o = bpy.data.objects.new('stone', me)
        sc.collection.objects.link(o)
        for m in mats:
            me.materials.append(m)
        v = o.modifiers.new('worn', 'BEVEL')
        v.width, v.segments, v.limit_method, v.material = edge, 1, 'NONE', 1
        return o

    def model(name, ink, k, turn=(0, 0, 0)):
        """One of the arenas' loose things (make_loose.py), inked: its own painting says where it's worn and where it's hollow."""
        from mathutils import Euler, Matrix
        had = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'assets', 'models', 'loose_%s.glb' % name))
        out = []
        for o in [o for o in bpy.data.objects if o not in had]:
            if o.type != 'MESH':
                continue
            o.data.transform(Matrix.Scale(k, 4) @ Euler(turn).to_matrix().to_4x4() @ o.matrix_world)
            o.parent = None
            o.matrix_world = Matrix.Identity(4)
            for i, m in enumerate(o.data.materials):
                own, m2 = next(q.image for q in m.node_tree.nodes if q.type == 'TEX_IMAGE'), ink.copy()
                t = m2.node_tree
                pic, bands, mul = t.nodes.new('ShaderNodeTexImage'), t.nodes.new('ShaderNodeValToRGB'), t.nodes.new('ShaderNodeMix')
                pic.image = own
                r = bands.color_ramp
                r.interpolation = 'CONSTANT'
                r.elements[0].color = (.012, .01, .014, 1)
                r.elements[1].position, r.elements[1].color = .36, (1, 1, 1, 1)
                r.elements.new(.17).color = (.36, .32, .3, 1)
                mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
                mul.inputs['Factor'].default_value = 1
                a, b = [q for q in mul.inputs if q.type == 'RGBA']
                e = next(q for q in t.nodes if q.type == 'EMISSION')
                t.links.new(e.inputs[0].links[0].from_socket, a)
                t.links.new(pic.outputs[0], bands.inputs[0])
                t.links.new(bands.outputs[0], b)
                t.links.new([q for q in mul.outputs if q.type == 'RGBA'][0], e.inputs[0])
                o.data.materials[i] = m2
            out.append(o)
        for o in [o for o in bpy.data.objects if o not in had and o not in out]:
            bpy.data.objects.remove(o)
        return out

    def on(pts, y, mat):
        """Drawn on both sides of something flat, y from its middle."""
        o = slab(pts, y, mat)
        o['plain'] = 1
        return o

    def rect(x0, z0, x1, z1):
        return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]

    def line(path, w):
        """A stroke along a path, thinning to its ends."""
        l, r = [], []
        for i, (x, z) in enumerate(path):
            (ax, az), (bx, bz) = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
            d = math.hypot(bx - ax, bz - az) or 1
            k = w * (.35 + .65 * math.sin(math.pi * (i + .5) / len(path)))
            l.append((x - (bz - az) / d * k, z + (bx - ax) / d * k)); r.append((x + (bz - az) / d * k, z - (bx - ax) / d * k))
        return r + l[::-1]

    white, black, red = toon((.93, .92, .88)), toon((.02, .02, .03)), toon((.72, .03, .05))
    gold, brass, steel = toon((1, .66, .12)), toon((.86, .5, .14)), toon((.55, .6, .68))
    heart = [(0, -.34), (.3, 0), (.32, .16), (.2, .28), (.06, .22), (0, .12), (-.06, .22), (-.2, .28), (-.32, .16), (-.3, 0)]

    def face_up(pts, ink, back, back2):
        """A playing card: its sign in the middle and two corners, a lattice on its back."""
        out = [slab(round_rect(.55, .8, .1), .012, white, back, white)]
        def side(shape, y, mat):   # (on one side only: -1 the front)
            o = slab(shape, .004, mat); o.location = (0, y * .016, 0); o['plain'] = 1
            return o
        for x, z, k in ((0, 0, .95), (-.38, .6, .3), (.38, -.6, .3)):
            for part in pts:
                out.append(side([(x + a * k * (1 if k > .5 or z > 0 else -1), z + b * k * (1 if k > .5 or z > 0 else -1)) for a, b in part], -1, ink))
        out.append(side(round_rect(.46, .71, .06), 1, back2))
        out.append(side(round_rect(.42, .67, .05), 1.4, back))
        for i in range(-1, 2):
            for j in range(-2, 3):
                if abs(i) + abs(j) < 3:
                    x, z, q = i * .25, j * .26, .1
                    out.append(side([(x, z - q * 1.2), (x + q, z), (x, z + q * 1.2), (x - q, z)], 1.8, back2))
        return out

    def p_card():
        return face_up([heart], red, toon((.35, .02, .1)), toon((.86, .36, .4)))

    def p_spade():
        return face_up([[(x, -z + .06) for x, z in heart][::-1], [(-.055, -.12), (.055, -.12), (.14, -.42), (-.14, -.42)][::-1]], black, toon((.03, .05, .25)), toon((.3, .42, .85)))

    def p_chip():
        out = [slab(disc(.72), .09, red, red, white), slab(disc(.42), .1, white), slab(disc(.34), .105, red)]
        for i in range(6):
            a = i * math.pi / 3
            c, s = math.cos(a), math.sin(a)
            out.append(slab([(c * r - s * w, s * r + c * w) for r, w in ((.5, -.09), (.725, -.12), (.725, .12), (.5, .09))], .1, white))
        return out

    def p_coin():
        out = [slab(disc(.72, 36), .07, gold, gold, brass), on(disc(.58, 30), .073, toon((.72, .4, .06))), on(disc(.53, 30), .08, gold)]
        out += [on([(x + .045 * a, z + .045 * b) for a, b in disc(1, 6)], .078, brass) for x, z in disc(.65, 18)]
        star = [((.40 if i % 2 == 0 else .17) * math.sin(i * math.pi / 5), (.40 if i % 2 == 0 else .17) * math.cos(i * math.pi / 5)) for i in range(10)]
        return out + [on([(x * 1.14, z * 1.14) for x, z in star], .084, toon((.62, .32, .05))), on(star, .095, toon((1, .8, .3)))]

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
        stone, worn = toon((.12, .1, .14), .3, .62), toon((.175, .15, .19), .4, .7)
        return [hull(5, 13, (1.14, .78, .86), [stone, worn], .034)]

    def p_bone():
        return model('bone', toon((.86, .8, .66), .42, .76), 1.5, (0, math.pi / 2, 0))

    def p_leaf():
        half = [(.0, -.62), (.16, -.56), (.2, -.44), (.33, -.36), (.33, -.2), (.44, -.08), (.4, .08), (.44, .22), (.34, .34), (.32, .5), (.18, .62), (.12, .78), (0, .95)]
        out = [slab(half + [(-x, z) for x, z in half[-2:0:-1]], .014, toon((.3, .5, .08)), toon((.2, .36, .06)))]
        vein = toon((.12, .22, .03))
        out.append(on(line([(.05, -.95), (0, -.6), (0, 0), (0, .8)], .032), .024, vein))
        for z in (-.4, -.15, .1, .35):
            for x in (-1, 1):
                out.append(on(line([(0, z), (x * .16, z + .13), (x * .3, z + .2)], .018), .021, vein))
        return out

    def p_glass():
        rim, face, shine = toon((.86, .98, 1), .8, .92), toon((.36, .66, .84), .6, .82), toon((1, 1, 1), .92, 1)
        pts = [(-.42, -.5), (-.1, -.62), (.12, -.86), (.5, .05), (.2, .34), (.12, .88), (-.3, .3), (-.24, -.05)]
        out = [slab(pts, .03, rim), on([(x * .84, z * .88) for x, z in pts], .034, face)]
        out.append(on([(-.2, -.36), (-.04, -.44), (.22, .3), (.12, .5)], .038, shine))
        out.append(on([(.06, -.5), (.12, -.54), (.33, -.02), (.28, .08)], .038, shine))
        return out

    def p_plank():
        wood, dark, pale = toon((.36, .17, .07)), toon((.15, .06, .025)), toon((.62, .36, .17))
        out = [slab([(-.23, -.72), (-.17, -.9), (-.12, -.7), (-.05, -.82), (.02, -.62), (.1, -.93), (.15, -.72), (.23, -.8), (.23, .66), (.17, .92), (.1, .7), (.05, .8), (-.02, .6), (-.1, .86), (-.16, .68), (-.23, .76)], .075, wood, wood, pale)]
        for x, a, b, w in ((-.13, -.6, .05, .016), (-.15, .2, .62, .014), (-.02, -.5, -.1, .014), (.0, .1, .52, .017), (.12, -.62, -.18, .015), (.13, .22, .6, .015), (.07, -.1, .16, .012)):
            out.append(on(line([(x, a), (x + .02, a + (b - a) * .3), (x - .015, a + (b - a) * .7), (x, b)], w), .08, dark))
        out.append(on([(.12 + .05 * x, .02 + .1 * z) for x, z in disc(1, 10)], .08, dark))
        out.append(on([(.12 + .024 * x, .02 + .055 * z) for x, z in disc(1, 8)], .084, wood))
        for z in (-.42, .44):
            out.append(on([(-.07 + x * .035, z + y * .035) for x, y in disc(1, 8)], .1, toon((.5, .52, .56))))
        return out

    def p_note():
        def sheet(x0, z0, x1, z1, y, mat, plain=True):   # (a bill, curling: a closed sheet, so its outline is one)
            xs = [x0 + (x1 - x0) * i / 14 for i in range(15)]
            n, v = 15, []
            for side in (-y, y):
                for z in (z0, z1):
                    v += [(x, .13 * math.sin(x * 3.6) + side, z) for x in xs]
            f = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)] + [(2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1) for i in range(n - 1)]
            f += [(i, 2 * n + i, 2 * n + i + 1, i + 1) for i in range(n - 1)] + [(n + i, n + i + 1, 3 * n + i + 1, 3 * n + i) for i in range(n - 1)]
            f += [(0, n, 3 * n, 2 * n), (n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1)]
            o = mesh(v, f, [mat])
            if plain: o['plain'] = 1
            return o
        green, pale, deep = toon((.3, .62, .3)), toon((.62, .86, .56)), toon((.1, .32, .13))
        out = [sheet(-.88, -.42, .88, .42, .014, pale, False), sheet(-.8, -.34, .8, .34, .018, green), sheet(-.74, -.28, .74, .28, .022, pale)]
        out += [sheet(-.17, -.24, .17, .24, .026, deep), sheet(-.12, -.18, .12, .18, .030, pale), sheet(-.05, -.12, .05, .12, .034, deep)]
        for x in (-1, 1):
            out += [sheet(min(x * .7, x * .52), z - .07, max(x * .7, x * .52), z + .07, .026, green) for z in (-.17, .17)]
            out.append(sheet(min(x * .46, x * .24), -.03, max(x * .46, x * .24), .03, .026, green))
        return out

    def p_feather():
        l, r, bend = [], [], lambda z: .1 * z * z
        for i in range(15):
            z = -.5 + 1.4 * i / 14
            w = .25 * math.sin(math.pi * min(1, (i + 1) / 15.5)) ** .55
            gap = .075 if i in (4, 9) else 0
            r.append((bend(z) + w - gap, z)); l.append((bend(z) - w + (.08 if i in (6, 11) else 0), z))
        deep, quill = toon((.62, .16, .03)), toon((.98, .86, .62))
        out = [slab(r + [(bend(1) + .02, 1.0)] + l[::-1], .014, toon((1, .42, .08)))]
        for i in range(11):   # its barbs
            z = -.4 + .11 * i
            w = .19 * math.sin(math.pi * min(1, (i + 2) / 13)) ** .5
            for x in (-1, 1):
                out.append(on(line([(bend(z), z), (bend(z) + x * w * .6, z + .1), (bend(z) + x * w, z + .19)], .012), .02, deep))
        return out + [slab(line([(bend(z / 8) - .0, z / 8) for z in range(-8, 8)], .03), .026, quill)]

    def p_skull():
        out = model('skull', toon((.88, .84, .72), .4, .74), 1.5)
        for x, z, w, h, turn in ((-.215, .15, .15, .125, -.35), (.215, .15, .15, .125, .35), (0, -.055, .055, .085, 0)):   # (its hollows inked in: it's drawn tiny)
            hit, at, *_ = out[0].ray_cast((x, -4, z), (0, 1, 0))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=16, ring_count=10, location=(x, (at.y if hit else -.5) + .02, z), rotation=(0, turn, 0))
            o = bpy.context.object
            o.scale = (w, .09, h)
            o.data.materials.append(black)
            o['plain'] = 1
            out.append(o)
        return out

    def p_page():
        ink = toon((.3, .25, .2))
        out = [slab([(-.55, -.72), (-.3, -.79), (-.1, -.74), (.15, -.8), (.4, -.78), (.55, -.6), (.56, 0), (.52, .76), (.1, .79), (-.5, .8), (-.53, .1)], .014, toon((.86, .8, .64)))]
        r = random.Random(4)
        for z in (.62, .5, .38, .26, .14, .02, -.1, -.22, -.34, -.46):
            a = r.uniform(.1, .38)
            out.append(on(rect(-.4, z - .018, a - .06, z + .018), .018, ink))
            if a < .3:
                out.append(on(rect(a, z - .018, .4, z + .018), .018, ink))
        return out + [on([(.28 + .13 * x, -.6 + .11 * z) for x, z in disc(1, 12)], .024, toon((.6, .05, .05)))]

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
