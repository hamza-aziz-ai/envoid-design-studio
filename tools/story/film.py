"""The homepage film, modelled and rendered from nothing but this file.

    blender -b --factory-startup --python film.py -- --shot A --fmt d --out DIR [--frames 1,60,120 | --range 1-144] [--spp 64] [--scale 100]

Three shots, cross-faded by encode.sh into six equal chapters:
  A  frames 1-3C   empty plot at sunrise, the structure, the finished house at dusk
  B  frames 1-C    the house opens up into a cutaway model
  C  frames 1-2C   the living room, bare and then furnished
C is the chapter length in frames. Every shot has a tail so the fades have
something to fade from. Metres; the house front faces -y.
"""
import argparse
import math
import os
import random
import sys

import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--shot", required=True, choices="ABC")
ap.add_argument("--fmt", default="d", choices="dm")
ap.add_argument("--out", required=True)
ap.add_argument("--tex", required=True, help="assets/textures")
ap.add_argument("--frames")
ap.add_argument("--range")
ap.add_argument("--spp", type=int, default=64)
ap.add_argument("--scale", type=int, default=100)
ap.add_argument("--chapter", type=int, default=44)
o = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
o.out = os.path.abspath(o.out)  # Blender resolves a relative path against the drive root
CH = o.chapter
TAIL = 8
PHONE = o.fmt == "m"
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
COL = S.collection


# ---- materials ---------------------------------------------------------------
def principled(name, color=(0.8, 0.8, 0.8), rough=0.6, metal=0.0, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m


def nd(m, kind, **kw):
    n = m.node_tree.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def link(m, a, b):
    m.node_tree.links.new(a, b)


def bsdf(m):
    return m.node_tree.nodes["Principled BSDF"]


def photo(name, tex, size, tint=(1, 1, 1), rough_add=0.0, bump=0.4, rot=0.0):
    """A photographed texture, box-projected at real-world size."""
    m = principled(name)
    tc, mp = nd(m, "ShaderNodeTexCoord"), nd(m, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    link(m, tc.outputs["Object"], mp.inputs["Vector"])

    def img(suffix, data):
        n = nd(m, "ShaderNodeTexImage", projection="BOX", projection_blend=0.15)
        n.image = bpy.data.images.load(os.path.join(o.tex, f"{tex}_{suffix}.jpg"), check_existing=True)
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        link(m, mp.outputs["Vector"], n.inputs["Vector"])
        return n
    d, r = img("diff", False), img("rough", True)
    mul = nd(m, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    mul.inputs["Factor"].default_value = 1
    link(m, d.outputs["Color"], mul.inputs["A"])
    mul.inputs["B"].default_value = (*tint, 1)
    link(m, mul.outputs["Result"], bsdf(m).inputs["Base Color"])
    add = nd(m, "ShaderNodeMath", operation="ADD", use_clamp=True)
    link(m, r.outputs["Color"], add.inputs[0])
    add.inputs[1].default_value = rough_add
    link(m, add.outputs[0], bsdf(m).inputs["Roughness"])
    if bump:
        bp = nd(m, "ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.004
        link(m, d.outputs["Color"], bp.inputs["Height"])
        link(m, bp.outputs["Normal"], bsdf(m).inputs["Normal"])
    return m


def noisy(name, c1, c2, scale, rough=0.8, bump=0.3, dist=0.01, detail=8):
    """Two colours broken up by noise: soil, asphalt, grass base, render."""
    m = principled(name, c1, rough)
    tc = nd(m, "ShaderNodeTexCoord")
    n = nd(m, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    link(m, tc.outputs["Object"], n.inputs["Vector"])
    r = nd(m, "ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.32, 0.68
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*c1, 1), (*c2, 1)
    link(m, n.outputs[0], r.inputs[0])
    link(m, r.outputs["Color"], bsdf(m).inputs["Base Color"])
    b = nd(m, "ShaderNodeBump")
    b.inputs["Strength"].default_value = bump
    b.inputs["Distance"].default_value = dist
    link(m, n.outputs[0], b.inputs["Height"])
    link(m, b.outputs["Normal"], bsdf(m).inputs["Normal"])
    return m


def concrete(name, c1=(0.30, 0.285, 0.265), c2=(0.45, 0.43, 0.40)):
    """Cast concrete: cloudy tone, pinholes, and shutter-board joints."""
    m = noisy(name, c1, c2, 1.1, rough=0.78, bump=0.15, dist=0.01, detail=12)
    t = m.node_tree
    tc = nd(m, "ShaderNodeTexCoord")
    br = nd(m, "ShaderNodeTexBrick", offset=0.0)
    br.inputs["Scale"].default_value = 1
    br.inputs["Brick Width"].default_value = 2.4
    br.inputs["Row Height"].default_value = 1.2
    br.inputs["Mortar Size"].default_value = 0.006
    br.inputs["Color1"].default_value = br.inputs["Color2"].default_value = (1, 1, 1, 1)
    br.inputs["Mortar"].default_value = (0, 0, 0, 1)
    sep, comb = nd(m, "ShaderNodeSeparateXYZ"), nd(m, "ShaderNodeCombineXYZ")
    add = nd(m, "ShaderNodeMath", operation="ADD")
    link(m, tc.outputs["Object"], sep.inputs[0])
    link(m, sep.outputs["X"], add.inputs[0])
    link(m, sep.outputs["Y"], add.inputs[1])
    link(m, add.outputs[0], comb.inputs["X"])
    link(m, sep.outputs["Z"], comb.inputs["Y"])
    link(m, comb.outputs[0], br.inputs["Vector"])
    first = next(n for n in t.nodes if n.type == "BUMP")
    b = nd(m, "ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.6
    b.inputs["Distance"].default_value = 0.006
    link(m, br.outputs["Color"], b.inputs["Height"])
    link(m, first.outputs["Normal"], b.inputs["Normal"])
    link(m, b.outputs["Normal"], bsdf(m).inputs["Normal"])
    return m


def becomes(name, before, after, f0, f1):
    """One surface turning into another over frames f0-f1: bare, then finished."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    ends = []
    for src in (before, after):
        made = {}
        for n in src.node_tree.nodes:
            if n.type == "OUTPUT_MATERIAL":
                continue
            c = t.nodes.new(n.bl_idname)
            for p in n.bl_rna.properties:
                if not p.is_readonly and p.identifier not in ("parent", "name", "label", "select", "location"):
                    try:
                        setattr(c, p.identifier, getattr(n, p.identifier))
                    except (AttributeError, TypeError):
                        pass
            if n.type == "VALTORGB":
                for a, b in zip(c.color_ramp.elements, n.color_ramp.elements):
                    a.position, a.color = b.position, b.color[:]
            for a, b in zip(c.inputs, n.inputs):
                if hasattr(b, "default_value"):
                    try:
                        a.default_value = b.default_value
                    except (AttributeError, TypeError, ValueError):
                        pass
            made[n.name] = c
        for l in src.node_tree.links:
            if l.to_node.type == "OUTPUT_MATERIAL":
                continue
            fs = list(l.from_node.outputs).index(l.from_socket)
            ts = list(l.to_node.inputs).index(l.to_socket)
            t.links.new(made[l.from_node.name].outputs[fs], made[l.to_node.name].inputs[ts])
        ends.append(made["Principled BSDF"])
    mix, out = t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeOutputMaterial")
    t.links.new(ends[0].outputs[0], mix.inputs[1])
    t.links.new(ends[1].outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    for f, v in ((f0, 0.0), (f1, 1.0)):
        mix.inputs[0].default_value = v
        mix.inputs[0].keyframe_insert("default_value", frame=f)
    return m


def glow(name, color, strength, key=None):
    m = principled(name, color, 0.5)
    b = bsdf(m)
    b.inputs["Emission Color"].default_value = (*color, 1)
    e = b.inputs["Emission Strength"]
    e.default_value = strength
    for f, v in key or ():
        e.default_value = v
        e.keyframe_insert("default_value", frame=f)
    return m


def glass(name="glass", tint=(0.93, 0.97, 0.96)):
    """Thin architectural glass: lets light straight through, reflects at an angle."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    tr, gl = t.nodes.new("ShaderNodeBsdfTransparent"), t.nodes.new("ShaderNodeBsdfGlossy")
    tr.inputs[0].default_value = (*tint, 1)
    gl.inputs["Roughness"].default_value = 0.01
    fr, mix, out = t.nodes.new("ShaderNodeFresnel"), t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeOutputMaterial")
    fr.inputs[0].default_value = 1.45
    t.links.new(fr.outputs[0], mix.inputs[0])
    t.links.new(tr.outputs[0], mix.inputs[1])
    t.links.new(gl.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    return m


M = dict(
    concrete=concrete("concrete"),
    plaster=photo("plaster", "white_plaster_02", 2.2, (1.0, 0.965, 0.91), 0.1, 0.5),
    oak=photo("oak", "wood_floor", 2.2, (1.0, 0.84, 0.66), 0.05, 0.3),
    walnut=photo("walnut", "wood_floor", 1.6, (0.62, 0.40, 0.26), 0.08, 0.3, math.pi / 2),
    marble=photo("marble", "marble_01", 1.4, (1, 0.98, 0.95), 0.0, 0.0),
    terrazzo=photo("terrazzo", "terrazzo_tiles", 2.4, (1, 0.96, 0.9), 0.0, 0.1),
    linen=photo("linen", "rough_linen", 0.7, (1.0, 0.94, 0.85), 0.2, 1.0),
    wool=photo("wool", "poly_wool_herringbone", 0.6, (0.9, 0.82, 0.7), 0.2, 1.0),
    clay=photo("clay", "rough_linen", 0.7, (0.78, 0.42, 0.28), 0.2, 1.0),
    green=photo("green", "rough_linen", 0.7, (0.24, 0.36, 0.28), 0.2, 1.0),
    black=principled("black", (0.018, 0.017, 0.016), 0.42, 0.6),
    brass=principled("brass", (0.72, 0.47, 0.22), 0.25, 1.0),
    steel=principled("steel", (0.35, 0.16, 0.08), 0.75, 0.3),
    soil=noisy("soil", (0.13, 0.075, 0.042), (0.30, 0.19, 0.115), 2.6, 0.95, 1.0, 0.09),
    grassbase=noisy("grassbase", (0.035, 0.055, 0.014), (0.09, 0.12, 0.035), 3.0, 0.95, 0.8, 0.05),
    road=noisy("road", (0.045, 0.043, 0.042), (0.085, 0.08, 0.076), 9.0, 0.82, 0.4, 0.01),
    paving=photo("paving", "terrazzo_tiles", 3.0, (0.72, 0.66, 0.58), 0.25, 0.3),
    render=noisy("render", (0.50, 0.45, 0.39), (0.58, 0.52, 0.45), 6.0, 0.9, 0.1, 0.005),
    glass=glass(),
    bark=noisy("bark", (0.07, 0.045, 0.03), (0.16, 0.11, 0.075), 12.0, 0.95, 1.0, 0.03),
    white=principled("white", (0.78, 0.75, 0.70), 0.55),
    dark=principled("dark", (0.05, 0.048, 0.045), 0.7),
)


def leafmat(name, c):
    m = principled(name, c, 0.55)
    m.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.0
    t = m.node_tree
    tl, mix = t.nodes.new("ShaderNodeBsdfTranslucent"), t.nodes.new("ShaderNodeMixShader")
    tl.inputs[0].default_value = (c[0] * 2.2, c[1] * 2.0, c[2] * 1.2, 1)
    mix.inputs[0].default_value = 0.35
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    t.links.new(bsdf(m).outputs[0], mix.inputs[1])
    t.links.new(tl.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    return m


LEAF = [leafmat("leaf1", (0.055, 0.105, 0.028)), leafmat("leaf2", (0.085, 0.13, 0.035))]
BLADE = leafmat("blade", (0.085, 0.15, 0.035))


# ---- geometry ----------------------------------------------------------------
def mesh(name, verts, faces, mat=None, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    COL.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def box(x0, x1, y0, y1, z0, z1, mat, bevel=0.012, name="box"):
    """A bevelled box whose origin is the middle of its base, so it can grow up."""
    w, d, h = (x1 - x0) / 2, (y1 - y0) / 2, z1 - z0
    v = [(-w, -d, 0), (w, -d, 0), (w, d, 0), (-w, d, 0), (-w, -d, h), (w, -d, h), (w, d, h), (-w, d, h)]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mesh(name, v, f, mat, ((x0 + x1) / 2, (y0 + y1) / 2, z0))
    if bevel:
        b = ob.modifiers.new("b", "BEVEL")
        b.width, b.segments = min(bevel, w * 0.45, d * 0.45, h * 0.45), 2
        b.harden_normals = False
    return ob


def soft(x0, x1, y0, y1, z0, z1, mat, r=0.09):
    """An upholstered block."""
    ob = box(x0, x1, y0, y1, z0, z1, mat, 0)
    b = ob.modifiers.new("b", "BEVEL")
    b.width, b.segments = min(r, (z1 - z0) * 0.48, (x1 - x0) * 0.48, (y1 - y0) * 0.48), 6
    ob.data.shade_smooth()
    return ob


def cyl(x, y, z0, z1, r, mat, seg=48, r2=None, bevel=0.006):
    r2 = r if r2 is None else r2
    v, f = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        v += [(r * math.cos(a), r * math.sin(a), 0), (r2 * math.cos(a), r2 * math.sin(a), z1 - z0)]
    for i in range(seg):
        j = (i + 1) % seg
        f.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    f += [tuple(2 * i for i in reversed(range(seg))), tuple(2 * i + 1 for i in range(seg))]
    ob = mesh("cyl", v, f, mat, (x, y, z0))
    if bevel and min(r, r2) > 0.02:
        b = ob.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 2, "ANGLE"
    return ob


def rod(a, b, r, mat):
    a, b = Vector(a), Vector(b)
    ob = cyl(0, 0, 0, (b - a).length, r, mat, 16, bevel=0)
    ob.location = a
    ob.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return ob


def curtain(x, y0, y1, z0, z1, mat, waves=13, amp=0.055):
    n = waves * 12
    v, f = [], []
    for i in range(n + 1):
        t = i / n
        dx = amp * math.sin(t * waves * 2 * math.pi) + 0.012 * math.sin(t * 41)
        y = y0 + (y1 - y0) * t
        v += [(x + dx * 1.15, y, z0), (x + dx * 0.8, y, z1)]
    for i in range(n):
        f.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    return mesh("curtain", v, f, mat, smooth=True)


def tree_mesh(seed, height=6.5, leaves=26000, size=0.085):
    rnd = random.Random(seed)
    v, f, mi = [], [], []
    tips = []

    def limb(p, d, length, r, depth):
        q = p + d * length
        side = d.orthogonal().normalized()
        up = d.cross(side)
        b = len(v)
        for c, rr in ((p, r), (q, r * 0.68)):
            for k in range(7):
                a = 2 * math.pi * k / 7
                v.append(c + side * math.cos(a) * rr + up * math.sin(a) * rr)
        for k in range(7):
            f.append((b + k, b + (k + 1) % 7, b + 7 + (k + 1) % 7, b + 7 + k))
            mi.append(0)
        if depth <= 2:
            tips.append((q, 0.34 * length + 0.22))
        if depth == 0:
            return
        for _ in range(3 if depth > 1 else 4):
            nd_ = (d + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.15, 0.75))) * 0.72).normalized()
            limb(q, nd_, length * rnd.uniform(0.62, 0.84), r * 0.6, depth - 1)
    limb(Vector((0, 0, 0)), Vector((0.03, 0.02, 1)).normalized(), height * 0.27, height * 0.021, 4)
    for _ in range(leaves):
        c, rad = rnd.choice(tips)
        p = c + Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.8))) * rad * 0.62
        a = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.6))).normalized()
        b_ = a.orthogonal().normalized()
        s = size * rnd.uniform(0.6, 1.25)
        i = len(v)
        v.extend([p - a * s, p + b_ * s * 0.45, p + a * s, p - b_ * s * 0.45])
        f.append((i, i + 1, i + 2, i + 3))
        mi.append(1 if rnd.random() < 0.6 else 2)
    me = bpy.data.meshes.new("tree")
    me.from_pydata([tuple(p) for p in v], [], f)
    for m in (M["bark"], *LEAF):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", mi)
    me.update()
    return me


def bush_mesh(seed, leaves=5200, size=0.05):
    rnd = random.Random(seed)
    v, f, mi = [], [], []
    for _ in range(leaves):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        d.z = abs(d.z)
        p = d * (0.5 * rnd.uniform(0.72, 1.04)) * (1 + 0.13 * math.sin(d.x * 9 + seed) * math.cos(d.y * 8))
        a = (d + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))).normalized()
        b_, s, i = a.orthogonal().normalized(), size * rnd.uniform(0.6, 1.2), len(v)
        v.extend([p - a * s, p + b_ * s * 0.5, p + a * s, p - b_ * s * 0.5])
        f.append((i, i + 1, i + 2, i + 3))
        mi.append(rnd.random() < 0.5)
    me = bpy.data.meshes.new("bush")
    me.from_pydata([tuple(p) for p in v], [], f)
    for m in LEAF:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [int(x) for x in mi])
    me.update()
    return me


def grass_mesh(blades=5200, h=0.075):
    rnd = random.Random(3)
    v, f = [], []
    for _ in range(blades):
        x, y, a, hh = rnd.uniform(-.5, .5), rnd.uniform(-.5, .5), rnd.uniform(0, math.tau), h * rnd.uniform(0.5, 1.3)
        dx, dy, lx, ly = math.cos(a) * 0.0045, math.sin(a) * 0.0045, rnd.gauss(0, 0.022), rnd.gauss(0, 0.022)
        i = len(v)
        v += [(x - dx, y - dy, 0), (x + dx, y + dy, 0), (x + lx, y + ly, hh)]
        f.append((i, i + 1, i + 2))
    me = bpy.data.meshes.new("grass")
    me.from_pydata(v, [], f)
    me.materials.append(BLADE)
    me.update()
    return me


def put(me, loc, scale=1.0, rot=0.0):
    ob = bpy.data.objects.new(me.name, me)
    ob.location, ob.scale, ob.rotation_euler = loc, (scale,) * 3 if isinstance(scale, (int, float)) else scale, (0, 0, rot)
    COL.objects.link(ob)
    return ob


# ---- animation ---------------------------------------------------------------
def grow(ob, f0, f1, axis=2):
    """Rise out of its own base between two frames, and not exist before."""
    for f, v in ((f0, 0.001), (f1, 1.0)):
        ob.scale[axis] = v
        ob.keyframe_insert("scale", index=axis, frame=f)
    appear(ob, f0)


def appear(ob, f):
    for fr, hid in ((f - 1, True), (f, False)):
        ob.hide_render = hid
        ob.keyframe_insert("hide_render", frame=fr)


def settle(ob, f0, f1, dz=0.35):
    """Lower gently into place."""
    z = ob.location.z
    for f, v in ((f0, z + dz), (f1, z)):
        ob.location.z = v
        ob.keyframe_insert("location", index=2, frame=f)
    appear(ob, f0)


def camera(keys, lens, fstop=5.6):
    """keys: (frame, position, target, focus distance or None)."""
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_width = lens, 36
    c.sensor_fit = "HORIZONTAL" if not PHONE else "VERTICAL"
    c.dof.use_dof, c.dof.aperture_fstop = True, fstop
    cam = bpy.data.objects.new("cam", c)
    COL.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    last = None
    for f, p, t, fd in keys:
        p, t = Vector(p), Vector(t)
        q = (t - p).to_track_quat("-Z", "Y")
        if last and q.dot(last) < 0:
            q.negate()
        last = q
        cam.location, cam.rotation_quaternion = p, q
        c.dof.focus_distance = fd or (t - p).length
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        c.dof.keyframe_insert("focus_distance", frame=f)
    S.camera = cam
    return cam


def sun_and_sky(keys, clouds=True):
    """keys: (frame, azimuth deg clockwise from +y, elevation deg, sun W, colour, sky strength)."""
    w = bpy.data.worlds.new("w")
    S.world = w
    w.use_nodes = True
    t = w.node_tree
    bg = t.nodes["Background"]
    sky = t.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    out = sky.outputs[0]
    if clouds:
        tc, mp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1, 1, 4.5)
        n, r = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeValToRGB")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1.9, 9, 0.56
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.5, 0.74
        gain = t.nodes.new("ShaderNodeMix")
        gain.data_type, gain.blend_type = "RGBA", "MIX"
        bright = t.nodes.new("ShaderNodeMix")
        bright.data_type, bright.blend_type = "RGBA", "MULTIPLY"
        bright.inputs["Factor"].default_value = 1
        bright.inputs["B"].default_value = (1.75, 1.5, 1.36, 1)
        t.links.new(tc.outputs["Generated"], mp.inputs[0])
        t.links.new(mp.outputs[0], n.inputs["Vector"])
        t.links.new(n.outputs[0], r.inputs[0])
        t.links.new(out, bright.inputs["A"])
        t.links.new(out, gain.inputs["A"])
        t.links.new(bright.outputs["Result"], gain.inputs["B"])
        t.links.new(r.outputs[0], gain.inputs["Factor"])
        out = gain.outputs["Result"]
    t.links.new(out, bg.inputs[0])
    ld = bpy.data.lights.new("sun", "SUN")
    ld.angle = math.radians(1.2)
    lo = bpy.data.objects.new("sun", ld)
    lo.rotation_mode = "QUATERNION"
    COL.objects.link(lo)
    last = None
    for f, az, el, watts, col, strength in keys:
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
        q = d.to_track_quat("Z", "Y")
        if last and q.dot(last) < 0:
            q.negate()
        last = q
        lo.rotation_quaternion, ld.energy, ld.color = q, watts, col
        sky.sun_elevation, sky.sun_rotation = max(e, math.radians(0.5)), a
        bg.inputs[1].default_value = strength
        lo.keyframe_insert("rotation_quaternion", frame=f)
        for data, path in ((ld, "energy"), (ld, "color"), (sky, "sun_elevation"), (sky, "sun_rotation"), (bg.inputs[1], "default_value")):
            data.keyframe_insert(path, frame=f)


def area(loc, target, size, watts, color, keys=None):
    ld = bpy.data.lights.new("area", "AREA")
    ld.shape, ld.size, ld.size_y, ld.energy, ld.color = "RECTANGLE", size[0], size[1], watts, color
    ob = bpy.data.objects.new("area", ld)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    ob.visible_camera = False
    COL.objects.link(ob)
    for f, v in keys or ():
        ld.energy = v
        ld.keyframe_insert("energy", frame=f)
    return ob


WARM = (1.0, 0.66, 0.36)


# ---- furniture, shared by the cutaway and the room ---------------------------
def sofa(x, y, z, length=2.5, mat="linen", turn=0):
    """Seat faces +x before turning. Returns its parts, parented to one empty."""
    m = M[mat]
    L = length / 2
    p = [soft(-0.48, 0.48, -L, L, 0.10, 0.30, m, 0.05)]
    n = 2 if length < 2.2 else 3
    w = (2 * L - 0.44) / n
    for i in range(n):
        a = -L + 0.22 + i * w
        p.append(soft(-0.22, 0.50, a + 0.008, a + w - 0.008, 0.29, 0.47, m, 0.075))
        back = soft(-0.10, 0.10, a + 0.01, a + w - 0.01, 0, 0.44, m, 0.085)
        back.location, back.rotation_euler = (-0.25, a + w / 2, 0.44), (0, -0.2, 0)
        p.append(back)
    p += [soft(-0.48, -0.28, -L, L, 0.28, 0.74, m, 0.07)]
    p += [soft(-0.48, 0.48, s * L - (0.22 if s > 0 else 0), s * L + (0 if s > 0 else 0.22), 0.28, 0.60, m, 0.075) for s in (-1, 1)]
    for yy, c in ((-L + 0.48, "clay"), (L - 0.50, "green")):
        q = soft(-0.07, 0.07, -0.23, 0.23, 0, 0.44, M[c], 0.07)
        q.location, q.rotation_euler = (-0.02, yy, 0.46), (0.06, -0.38, 0.12)
        p.append(q)
    p += [cyl(a, b, 0, 0.11, 0.02, M["black"], 16) for a in (-0.4, 0.4) for b in (-L + 0.1, L - 0.1)]
    return group(p, (x, y, z), turn)


def group(parts, loc, turn=0):
    e = bpy.data.objects.new("group", None)
    COL.objects.link(e)
    for q in parts:
        q.parent = e
    e.location, e.rotation_euler = loc, (0, 0, math.radians(turn))
    return [e, *parts]


def armchair(x, y, z, mat="clay", turn=0):
    m = M[mat]
    p = [soft(-0.34, 0.36, -0.34, 0.34, 0.26, 0.44, m, 0.085)]
    b = soft(-0.07, 0.07, -0.34, 0.34, 0, 0.52, m, 0.07)
    b.location, b.rotation_euler = (-0.33, 0, 0.36), (0, -0.28, 0)
    p.append(b)
    for s in (-1, 1):
        p += [rod((-0.34, s * 0.38, 0), (-0.30, s * 0.38, 0.60), 0.016, M["walnut"]),
              rod((0.34, s * 0.38, 0), (0.30, s * 0.38, 0.60), 0.016, M["walnut"]),
              box(-0.36, 0.36, s * 0.38 - 0.03, s * 0.38 + 0.03, 0.59, 0.62, M["walnut"], 0.01)]
    return group(p, (x, y, z), turn)


def coffee(x, y, z, r=0.52):
    return group([cyl(0, 0, 0.27, 0.33, r, M["marble"], 96, bevel=0.012), cyl(0, 0, 0, 0.27, r * 0.52, M["walnut"], 64, r * 0.62),
                  cyl(0.16, 0.12, 0.33, 0.45, 0.05, M["clay"], 32, 0.035), box(-0.28, -0.02, -0.2, -0.02, 0.33, 0.355, M["green"], 0.004),
                  box(-0.26, -0.03, -0.19, -0.04, 0.355, 0.375, M["linen"], 0.004)], (x, y, z))


def pendant(x, y, ztop, zlamp, strength, keys=None, r=0.24):
    g = glow("lamp%.2f%.2f" % (x, y), WARM, strength, keys)
    return group([rod((0, 0, zlamp - ztop), (0, 0, 0), 0.006, M["black"]),
                  cyl(0, 0, zlamp - ztop - 0.02, zlamp - ztop + 0.12, r, M["brass"], 64, r * 0.35, bevel=0),
                  cyl(0, 0, zlamp - ztop - 0.03, zlamp - ztop - 0.022, r * 0.86, g, 48, bevel=0)], (x, y, ztop))


def plant(x, y, z, h=1.5):
    rnd = random.Random(11)
    p = [cyl(0, 0, 0, 0.38, 0.17, M["white"], 48, 0.21, bevel=0.01), cyl(0, 0, 0.34, 0.37, 0.185, M["soil"], 32, bevel=0)]
    v, f = [], []
    for k in range(26):
        a, lean, top = rnd.uniform(0, math.tau), rnd.uniform(0.12, 0.62), h * rnd.uniform(0.45, 1.0)
        n, wid = 9, rnd.uniform(0.045, 0.085)
        side = Vector((-math.sin(a), math.cos(a), 0))
        b = len(v)
        for i in range(n + 1):
            t = i / n
            c = Vector((math.cos(a), math.sin(a), 0)) * lean * t ** 1.7 + Vector((0, 0, 0.36 + (top - 0.36) * (t - 0.22 * t ** 3)))
            w_ = wid * math.sin(math.pi * min(1, 0.06 + t * 0.94)) ** 0.8 * (1 if t > 0.2 else 0.3)
            v += [tuple(c - side * w_), tuple(c + side * w_ + Vector((0, 0, 0.01)))]
        f += [(b + 2 * i, b + 2 * i + 1, b + 2 * i + 3, b + 2 * i + 2) for i in range(n)]
    p.append(mesh("leaves", v, f, LEAF[0], smooth=True))
    return group(p, (x, y, z))


def bed(x, y, z, turn=0):
    p = [box(-1.0, 1.05, -0.9, 0.9, 0.08, 0.30, M["walnut"]), soft(-0.95, 1.0, -0.85, 0.85, 0.28, 0.54, M["white"], 0.08),
         soft(-0.25, 1.03, -0.89, 0.89, 0.34, 0.59, M["wool"], 0.08), box(-1.1, -1.0, -1.0, 1.0, 0, 1.05, M["green"], 0.03)]
    p += [soft(-0.9, -0.5, s * 0.42 - 0.33, s * 0.42 + 0.33, 0.52, 0.68, M["linen"], 0.075) for s in (-1, 1)]
    return group(p, (x, y, z), turn)


def dining(x, y, z, turn=0):
    p = [box(-1.0, 1.0, -0.45, 0.45, 0.71, 0.75, M["walnut"], 0.01)]
    p += [box(a - 0.03, a + 0.03, -0.35, 0.35, 0, 0.71, M["black"]) for a in (-0.7, 0.7)]
    for a in (-0.6, 0, 0.6):
        for s in (-1, 1):
            p += [soft(a - 0.21, a + 0.21, s * 0.62 - 0.21, s * 0.62 + 0.21, 0.42, 0.48, M["clay"], 0.028),
                  soft(a - 0.21, a + 0.21, s * 0.84 - 0.03, s * 0.84 + 0.03, 0.46, 0.84, M["clay"], 0.028)]
            p += [cyl(a + i * 0.17, s * 0.62 + j * 0.17, 0, 0.42, 0.013, M["black"], 12) for i in (-1, 1) for j in (-1, 1)]
    return group(p, (x, y, z), turn)


# ---- the house ---------------------------------------------------------------
# Ground floor x 0-12, y 0-9. The upper floor is a plaster box that slides out
# to the right over the entrance and sits back on the left behind a terrace.
Z0, H1, SL = 0.45, 3.05, 0.28           # plinth, clear height, slab
Z1 = Z0 + H1                            # underside of first slab
Z2 = Z1 + SL                            # first floor level
Z3 = Z2 + 2.9                           # underside of roof
UX0, UX1, UY0, UY1 = 3.2, 13.4, -0.9, 8.2


def window(x0, x1, y0, y1, z0, z1, n, mat="glass"):
    """Glazing with slim black frames along x (y0 == y1) or along y."""
    p = []
    t = 0.035
    along_x = abs(y1 - y0) < 1e-6
    def bar(a0, a1, b0, b1):
        if along_x:
            return box(a0, a1, y0 - t, y0 + t, b0, b1, M["black"], 0.004)
        return box(x0 - t, x0 + t, a0, a1, b0, b1, M["black"], 0.004)
    s, e = (x0, x1) if along_x else (y0, y1)
    p += [bar(s, e, z0, z0 + 0.06), bar(s, e, z1 - 0.06, z1)]
    for i in range(n + 1):
        c = s + (e - s) * i / n
        c = min(max(c, s + 0.03), e - 0.03)
        p.append(bar(c - 0.025, c + 0.025, z0, z1))
    g = (box(s, e, y0 - 0.006, y0 + 0.006, z0, z1, M["glass"], 0) if along_x else box(x0 - 0.006, x0 + 0.006, s, e, z0, z1, M["glass"], 0))
    return p + [g]


def house():
    """Every part, sorted into the order a building goes up."""
    h = dict(base=[], col=[], slab1=[], col2=[], roof=[], walls=[], glass=[], upper=[], uglass=[], finish=[], inner=[])
    h["base"] += [box(-0.35, 12.35, -0.35, 9.35, 0, Z0, M["concrete"], 0.02)]
    for x in (0.25, 4.1, 7.9, 11.75):
        for y in (0.25, 4.6, 8.75):
            h["col"].append(box(x - 0.16, x + 0.16, y - 0.16, y + 0.16, Z0, Z1, M["concrete"], 0.015))
    h["slab1"] += [box(-0.35, 12.35, -0.95, 9.35, Z1, Z2, M["concrete"], 0.02),
                   box(12.35, UX1, UY0, UY1, Z1, Z2, M["concrete"], 0.02)]
    for x in (3.5, 6.8, 10.1, 13.1):
        for y in (-0.55, 4.0, 7.85):
            h["col2"].append(box(x - 0.14, x + 0.14, y - 0.14, y + 0.14, Z2, Z3, M["concrete"], 0.015))
    h["roof"] += [box(UX0 - 0.15, UX1 + 0.15, UY0 - 0.15, UY1 + 0.15, Z3, Z3 + 0.30, M["concrete"], 0.02)]
    # ground floor outer walls
    w = 0.2
    g = h["walls"]
    g += [box(7.9, 9.0, 0.1, 0.1 + w, Z0, Z1, M["walnut"]), box(10.35, 12.0, 0.1, 0.1 + w, Z0, Z1, M["render"]),
          box(9.0, 10.35, 0.1, 0.1 + w, Z0 + 2.4, Z1, M["walnut"]),
          box(12 - w, 12, 0.3, 9, Z0, Z1, M["render"]), box(0, 12, 9 - w, 9, Z0, Z1, M["render"]),
          box(0, w, 5.0, 9, Z0, Z1, M["render"])]
    # inner walls: living | kitchen, hall, bedroom, bath
    t = 0.12
    n = h["inner"]
    n += [box(0.2, 2.6, 5.0, 5.0 + t, Z0, Z1, M["plaster"]), box(4.6, 7.9, 5.0, 5.0 + t, Z0, Z1, M["plaster"]),
          box(7.84, 7.84 + t, 0.3, 3.4, Z0, Z1, M["plaster"]), box(7.84, 7.84 + t, 4.4, 7.2, Z0, Z1, M["plaster"]),
          box(7.84, 8.8, 5.0, 5.0 + t, Z0, Z1, M["plaster"]), box(9.8, 11.8, 5.0, 5.0 + t, Z0, Z1, M["plaster"]),
          box(10.3, 10.3 + t, 0.3, 3.0, Z0, Z1, M["plaster"])]
    h["glass"] += window(0.12, 7.9, 0.2, 0.2, Z0, Z1, 5) + window(0.12, 0.12, 0.2, 5.0, Z0, Z1, 3)
    h["glass"] += [box(9.04, 10.31, 0.14, 0.20, Z0, Z0 + 2.38, M["oak"], 0.006), box(10.16, 10.20, 0.06, 0.10, Z0 + 0.7, Z0 + 1.7, M["brass"], 0.01)]
    # upper floor: a plaster frame around deep glazing and timber screens
    u = h["upper"]
    u += [box(UX0, UX0 + 0.25, UY0, UY1, Z2, Z3, M["plaster"]), box(UX1 - 0.25, UX1, UY0, UY1, Z2, Z3, M["plaster"]),
          box(UX0 + 0.25, UX1 - 0.25, UY1 - 0.2, UY1, Z2, Z3, M["plaster"]),
          box(8.9, 10.2, UY0 + 0.45, UY0 + 0.65, Z2, Z3, M["plaster"])]
    fr = [box(UX0 - 0.16, UX1 + 0.16, UY0 - 0.16, UY1 + 0.16, Z3 + 0.02, Z3 + 0.46, M["plaster"], 0.02),
          box(UX0 - 0.16, UX1 + 0.16, UY0 - 0.16, UY1 + 0.16, Z2 - SL - 0.03, Z2 + 0.03, M["plaster"], 0.02)]
    h["finish"] += fr
    h["uglass"] += window(UX0 + 0.25, 8.9, UY0 + 0.55, UY0 + 0.55, Z2, Z3, 4) + window(10.2, UX1 - 0.25, UY0 + 0.55, UY0 + 0.55, Z2, Z3, 2)
    x = 10.3
    while x < UX1 - 0.3:
        h["finish"].append(box(x, x + 0.05, UY0 + 0.06, UY0 + 0.16, Z2 + 0.03, Z3 + 0.02, M["walnut"], 0.006))
        x += 0.135
    # terrace rail over the living room, soffit boarding, steps
    h["finish"] += [box(-0.3, UX0 - 0.17, -0.90, -0.88, Z2 + 0.04, Z2 + 1.0, M["glass"], 0), box(-0.30, -0.28, -0.9, 9.2, Z2 + 0.04, Z2 + 1.0, M["glass"], 0),
                    box(-0.33, UX0 - 0.17, -0.92, -0.86, Z2 + 1.0, Z2 + 1.04, M["black"], 0.006), box(-0.32, -0.26, -0.92, 9.2, Z2 + 1.0, Z2 + 1.04, M["black"], 0.006),
                    box(-0.3, 12.3, -0.9, 0.05, Z1 - 0.035, Z1 - 0.003, M["walnut"], 0),
                    box(8.7, 10.65, -1.15, -0.35, 0, 0.30, M["paving"]), box(8.7, 10.65, -1.5, -1.15, 0, 0.15, M["paving"])]
    return h


def furnish_ground():
    z = Z0 + 0.03
    out = []
    out += [box(0.25, 7.84, 0.35, 5.0, Z0, z, M["oak"], 0), box(0.25, 7.84, 5.1, 8.8, Z0, z, M["terrazzo"], 0),
            box(7.95, 11.8, 0.35, 8.8, Z0, z, M["oak"], 0)]
    out += sofa(5.6, 2.7, z, 2.6, "linen", 180) + coffee(4.1, 2.7, z) + armchair(2.5, 1.6, z, "clay", 25) + armchair(2.5, 3.7, z, "green", -25)
    out += [box(2.3, 6.1, 1.3, 4.1, z, z + 0.015, M["wool"], 0.005)]
    out += plant(1.0, 4.3, z) + plant(7.3, 0.9, z, 1.3)
    out += dining(3.4, 6.9, z) + [box(0.3, 0.95, 5.4, 8.7, z, z + 0.9, M["white"]), box(0.28, 0.98, 5.4, 8.7, z + 0.9, z + 0.94, M["marble"]),
                                  box(6.0, 6.9, 5.9, 8.0, z, z + 0.9, M["walnut"]), box(5.95, 6.95, 5.85, 8.05, z + 0.9, z + 0.94, M["marble"])]
    out += bed(10.55, 7.1, z, 180) + [box(8.1, 8.6, 5.3, 8.6, z, z + 2.2, M["walnut"])]
    out += [box(10.6, 11.7, 0.5, 1.1, z, z + 0.8, M["walnut"]), box(10.6, 11.7, 4.3, 4.9, z, z + 0.45, M["white"]), box(8.1, 8.45, 0.6, 2.8, z, z + 0.8, M["walnut"])]
    return out


def grounds(garden_at=None):
    """Plot, street, boundary, planting. Returns what belongs to the finished garden."""
    rnd = random.Random(5)
    # uneven soil across the plot
    n = 90
    v, f = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -7 + 27 * i / n, -5.2 + 21 * j / n
            z = 0.05 * math.sin(x * 1.3 + y) + 0.05 * math.sin(y * 1.9 - x * 0.6) + rnd.uniform(-0.025, 0.025) - 0.07
            v.append((x, y, z))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            f.append((a, a + 1, a + n + 2, a + n + 1))
    mesh("soil", v, f, M["soil"], smooth=True)
    box(-160, 160, -60, 200, -0.60, -0.16, M["grassbase"], 0)
    box(-160, 160, -15.5, -7.6, -0.3, -0.10, M["road"], 0)
    box(-160, 160, -7.6, -5.3, -0.3, 0.02, M["paving"], 0.02)
    for (a, b, c, d) in ((-7.3, -7.0, -5.3, 16), (20, 20.3, -5.3, 16), (-7.3, 20.3, 15.8, 16.1)):
        box(a, b, c, d, -0.2, 1.75, M["render"], 0.02)
        box(a - 0.05, b + 0.05, c - 0.05, d + 0.05, 1.75, 1.83, M["concrete"], 0.01)
    trees = [tree_mesh(1), tree_mesh(2, 7.5), tree_mesh(4, 5.6)]
    for i in range(46):   # a screen of trees behind and to the sides
        side = i % 3
        x = rnd.uniform(-34, 48) if side else rnd.uniform(-40, -12)
        y = rnd.uniform(19, 46) if side else rnd.uniform(2, 40)
        put(trees[i % 3], (x, y, -0.15), rnd.uniform(0.9, 1.5), rnd.uniform(0, 6))
    for (a, b, c, d, hh) in ((26, 36, 2, 12, 6.4), (-27, -16, 6, 16, 7.2), (38, 48, 0, 12, 9.6), (4, 15, 27, 36, 6.8)):   # neighbours
        box(a, b, c, d, -0.2, hh, M["render"], 0.05)
        box(a - 0.3, b + 0.3, c - 0.3, d + 0.3, hh, hh + 0.3, M["concrete"], 0.03)
        for lv in range(int(hh // 3.1)):
            for k in range(3):
                box(a + 1 + k * (b - a - 2) / 3, a + 2.6 + k * (b - a - 2) / 3, c - 0.05, c + 0.1, lv * 3.1 + 1, lv * 3.1 + 2.5, M["dark"], 0.01)
    late = [box(-7, 20, -5.2, 15.8, 0.02, 0.06, M["grassbase"], 0), box(8.4, 11.0, -5.3, -1.5, 0.05, 0.10, M["paving"], 0.01),
            box(13.6, 19.0, -5.3, 6.0, 0.05, 0.10, M["paving"], 0.01), box(-3.2, 7.6, -3.4, -0.4, 0.05, 0.16, M["paving"], 0.01)]
    gm = grass_mesh()
    for gx in range(-7, 20):
        for gy in range(-5, 10):
            if (8 <= gx <= 10 and gy < 0) or (13 <= gx < 19 and gy < 6) or (-4 < gx < 8 and -4 <= gy < 0) or (-1 < gx < 13 and gy >= 0):
                continue
            late.append(put(gm, (gx + 0.5, gy + 0.5, 0.055), 1, rnd.randrange(4) * math.pi / 2))
    bm = [bush_mesh(i) for i in range(3)]
    for i in range(30):
        x, y = rnd.choice([(rnd.uniform(-6.7, 7.6), -4.75), (rnd.uniform(11.3, 13.2), rnd.uniform(-4.6, -1.0)), (-6.5, rnd.uniform(-4.5, 12)), (rnd.uniform(-1.2, -0.7), rnd.uniform(0.2, 9))])
        s = rnd.uniform(0.7, 1.25)
        late.append(put(bm[i % 3], (x, y, 0.03), (s, s, s * rnd.uniform(0.8, 1.2)), rnd.uniform(0, 6)))
    late += [put(trees[2], (-4.9, 2.4, 0), 0.92, 1.0), put(trees[0], (12.2, -3.2, 0), 0.72, 2.2), put(trees[2], (-5.2, -3.0, 0), 0.62, 3.0)]
    if garden_at:
        for i, ob in enumerate(late):
            appear(ob, garden_at + (i % 9))
            if ob.data.name.startswith(("tree", "bush")):
                s = ob.scale[:]
                for fr, k in ((garden_at + i % 9, 0.05), (garden_at + i % 9 + 16, 1.0)):
                    ob.scale = [q * k for q in s]
                    ob.keyframe_insert("scale", frame=fr)
    return late


# ---- shots -------------------------------------------------------------------
def shot_a():
    end = 3 * CH + TAIL
    c2, c3 = CH, 2 * CH
    grounds(garden_at=int(c3 + CH * 0.06))
    for (x, y) in ((-0.4, -0.4), (12.4, -0.4), (12.4, 9.4), (-0.4, 9.4)):   # setting-out pegs and string
        cyl(x, y, -0.1, 0.5, 0.025, M["oak"], 12, bevel=0)
    for a, b in (((-0.4, -0.4), (12.4, -0.4)), ((12.4, -0.4), (12.4, 9.4)), ((12.4, 9.4), (-0.4, 9.4)), ((-0.4, 9.4), (-0.4, -0.4))):
        rod((*a, 0.42), (*b, 0.42), 0.006, M["white"])
    h = house()
    def seq(parts, f0, f1, dur, how=grow):
        n = max(1, len(parts) - 1)
        for i, p in enumerate(parts):
            s = f0 + (f1 - f0 - dur) * i / n
            how(p, int(round(s)), int(round(s + dur)))
    u = CH / 44
    seq(h["base"], c2 - 9 * u, c2 - 1 * u, 8 * u)
    seq(h["col"], c2 - 2 * u, c2 + 11 * u, 6 * u)
    seq(h["slab1"], c2 + 10 * u, c2 + 18 * u, 6 * u, settle)
    seq(h["col2"], c2 + 17 * u, c2 + 28 * u, 6 * u)
    seq(h["roof"], c2 + 27 * u, c2 + 34 * u, 6 * u, settle)
    seq(h["walls"] + h["inner"], c2 + 32 * u, c2 + 45 * u, 7 * u)
    seq(h["upper"], c2 + 36 * u, c2 + 47 * u, 7 * u)
    for k, a in (("glass", 42), ("uglass", 45)):
        seq(h[k], c2 + a * u, c2 + (a + 8) * u, 4 * u, settle)
    seq(h["finish"], c2 + 46 * u, c2 + 56 * u, 5 * u, settle)
    rebar = [cyl(c.location.x + i * 0.09, c.location.y + j * 0.09, Z3, Z3 + 0.55, 0.011, M["steel"], 8, bevel=0) for c in h["col2"] for i in (-1, 1) for j in (-1, 1)]
    for r in rebar:
        appear(r, int(c2 + 20 * u))
        r.hide_render = True
        r.keyframe_insert("hide_render", frame=int(c2 + 27 * u))
    for p in furnish_ground():
        appear(p, int(c3 + 2))
    f0, f1 = int(c3 + CH * 0.22), int(c3 + CH * 0.62)   # lights come on
    on = lambda w: ((f0, 0.0), (f1, w))
    for x in (1.6, 4.0, 6.4):
        area((x, 2.6, Z1 - 0.06), (x, 2.6, 0), (1.6, 2.6), 0, WARM, on(95))
    area((9.7, 1.6, Z1 - 0.06), (9.7, 1.6, 0), (1.2, 1.6), 0, WARM, on(50))
    area((3.6, 7.0, Z1 - 0.06), (3.6, 7.0, 0), (3, 2), 0, WARM, on(70))
    for x in (4.8, 7.4, 11.7):
        area((x, 2.4, Z3 - 0.06), (x, 2.4, 0), (1.8, 3.2), 0, WARM, on(85))
    sp = glow("soffit", WARM, 0, on(28))
    for x in (1.0, 2.6, 4.2, 5.8, 7.4, 9.1, 10.3, 11.6):
        cyl(x, -0.42, Z1 - 0.045, Z1 - 0.036, 0.045, sp, 24, bevel=0).visible_shadow = False
        appear(S.collection.objects[-1], int(c3 + 2))
    for p in pendant(4.1, 2.7, Z1 - 0.02, Z0 + 1.9, 0, on(16)):
        appear(p, int(c3 + 4))
    for x, y in ((-2.4, -3.1), (1.2, -3.1), (4.8, -3.1), (8.1, -3.6), (8.1, -2.2), (11.3, -3.6)):
        b = [cyl(x, y, 0.1, 0.55, 0.045, M["black"], 24), cyl(x, y, 0.50, 0.54, 0.047, glow("boll%.1f" % x, WARM, 0, on(40)), 24, bevel=0)]
        for q in b:
            appear(q, int(c3 + 8))
    sun_and_sky([
        (1, 52, 3.2, 1.9, (1.0, 0.56, 0.30), 0.34),
        (int(c2), 300, 17, 3.3, (1.0, 0.80, 0.60), 0.24),
        (int(c3), 262, 21, 3.3, (1.0, 0.82, 0.64), 0.22),
        (int(c3 + CH * 0.55), 250, 3.0, 0.9, (1.0, 0.52, 0.28), 0.30),
        (end, 248, 1.4, 0.25, (1.0, 0.45, 0.25), 0.26)] if False else [
        (1, 38, 3.5, 2.2, (1.0, 0.56, 0.30), 0.34),
        (int(CH * 0.8), 28, 9, 2.6, (1.0, 0.68, 0.44), 0.28),
        (int(c2 + CH * 0.35), 232, 24, 3.2, (1.0, 0.84, 0.66), 0.20),
        (int(c3), 236, 15, 3.0, (1.0, 0.74, 0.52), 0.22),
        (int(c3 + CH * 0.6), 242, 2.6, 0.55, (1.0, 0.50, 0.28), 0.24),
        (end, 243, 1.2, 0.15, (1.0, 0.45, 0.25), 0.17)])
    if PHONE:
        camera([(1, (-9.5, -17.5, 1.5), (4.0, 3, 2.9), None), (int(c2), (-9.8, -18.5, 2.6), (5.0, 3, 3.2), None),
                (int(c3), (-8.8, -20.0, 3.6), (6.0, 3, 3.4), None), (end, (-5.5, -18.8, 2.0), (6.0, 2, 3.4), None)], 30)
    else:
        camera([(1, (-9.0, -12.5, 1.15), (3.0, 3, 2.2), None), (int(c2), (-9.4, -13.5, 2.3), (4.0, 3, 2.8), None),
                (int(c3), (-8.2, -15.2, 3.4), (4.3, 3, 3.1), None), (end, (-4.2, -13.6, 1.75), (4.4, 2, 3.2), None)], 27)
    return end


def shot_b():
    end = CH + TAIL
    S.world = bpy.data.worlds.new("w")
    S.world.use_nodes = True
    bg = S.world.node_tree.nodes["Background"]
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.055, 0.06, 0.075, 1), 1.0
    h = house()
    furnish_ground()
    box(-80, 80, -80, 80, -0.5, 0, noisy("studio", (0.014, 0.0145, 0.017), (0.019, 0.0195, 0.022), 1.0, 0.55, 0.0), 0)
    box(-1.6, 14.6, -2.6, 10.6, 0, 0.10, M["dark"], 0.03)
    roof = h["roof"] + [h["finish"][0]]
    up = h["col2"] + h["upper"] + h["uglass"] + h["finish"][2:] + [h["finish"][1]]
    deck = h["slab1"]
    a, b = 3, int(CH * 0.56)
    def lift(parts, start, dz, dx=0.0):
        for p in parts:
            z, x = p.location.z, p.location.x
            for f, k in ((start, 0.0), (start + (b - a), 1.0)):
                p.location.z, p.location.x = z + dz * k, x + dx * k
                p.keyframe_insert("location", frame=f)
            p.hide_render = False
            p.keyframe_insert("hide_render", frame=start + (b - a) - 1)
            p.hide_render = True
            p.keyframe_insert("hide_render", frame=start + (b - a))
    steps = {q for q in h["finish"] if q.location.z < 1.0}
    lift(roof, a, 15)
    lift([p for p in up if p not in steps], a + 3, 14)
    lift(deck, a + 6, 13)
    area((-7, -9, 17), (6, 4, 0), (9, 9), 5200, (1.0, 0.86, 0.70))
    area((20, 3, 11), (6, 4, 0), (7, 9), 1500, (0.66, 0.78, 1.0))
    for x, y, w in ((4.1, 2.7, 60), (3.4, 6.9, 45), (10.4, 7.0, 30), (9.2, 2.4, 20)):
        area((x, y, Z1 + 0.2), (x, y, 0), (1.2, 1.2), w, WARM)
    f = int(CH * 0.62)
    if PHONE:
        camera([(1, (-11.5, -19.0, 8.0), (6, 3.4, 3.2), None), (f, (-8.0, -14.5, 21.5), (6.0, 4.0, 0.6), None), (end, (-3.6, -8.0, 14.5), (4.6, 3.0, 0.6), None)], 36, 11)
    else:
        camera([(1, (-10.5, -16.5, 6.2), (5.6, 3.4, 2.9), None), (f, (-5.6, -11.2, 15.5), (5.0, 3.9, 0.5), None), (end, (-1.6, -5.6, 10.0), (4.0, 3.0, 0.6), None)], 34, 11)
    return end


def shot_c():
    """The living room: same plan as the house, glazed on the left and ahead."""
    end = 2 * CH + TAIL
    u = CH / 44
    t0, t1 = int(CH * 0.98), int(CH * 1.42)
    X, Y, H = 7.6, 4.9, 3.05
    wall = becomes("wall", M["concrete"], M["plaster"], t0, t1)
    floor = becomes("floor", concrete("screed", (0.27, 0.255, 0.235), (0.38, 0.36, 0.33)), M["oak"], t0 - 4, t1 - 6)
    ceil = becomes("ceil", M["concrete"], M["white"], t0, t1)
    box(-0.2, X + 0.2, -0.2, Y + 0.2, -0.3, 0, floor, 0)
    box(-1.4, X + 0.2, -1.2, Y + 0.2, H, H + 0.28, ceil, 0)
    box(0, X, Y, Y + 0.2, 0, H, wall, 0)                       # back wall, right of view
    box(X, X + 0.2, -0.2, 2.9, 0, H, wall, 0)                  # far wall with an opening to the hall
    box(X, X + 0.2, 3.95, Y + 0.2, 0, H, wall, 0)
    box(X, X + 0.2, 2.9, 3.95, 2.35, H, wall, 0)
    box(X + 0.2, X + 2.4, 2.6, 2.75, 0, H, wall, 0)
    box(X + 2.2, X + 2.4, 2.6, Y, 0, H, wall, 0)
    box(X + 0.1, X + 2.4, 2.6, Y + 0.2, H, H + 0.2, ceil, 0)
    box(X + 0.1, X + 2.4, 2.6, Y + 0.2, -0.3, 0, floor, 0)
    box(X + 0.1, X + 2.4, Y, Y + 0.2, 0, H, wall, 0)
    for x in (0.16, 3.9, X - 0.16):                            # columns along the glazing
        box(x - 0.15, x + 0.15, -0.16, 0.14, 0, H, wall, 0.012)
    bare, done = [], []
    done += window(0.3, 3.76, 0, 0, 0, H, 2) + window(4.06, X - 0.3, 0, 0, 0, H, 2)
    # what a site leaves lying about
    bare += [box(5.6, 6.9, 4.1, 4.5, 0, 0.16, M["render"], 0.01), box(5.7, 6.8, 4.12, 4.48, 0.16, 0.30, M["render"], 0.01),
             rod((6.9, 4.85, 0), (6.55, 4.88, 2.3), 0.02, M["steel"]), rod((7.05, 4.85, 0), (6.8, 4.88, 2.5), 0.02, M["steel"]),
             box(2.0, 4.6, 4.45, 4.7, 0, 0.05, M["oak"], 0.004), box(2.2, 4.9, 4.4, 4.62, 0.05, 0.10, M["oak"], 0.004)]
    for b_ in bare:
        b_.hide_render = False
        b_.keyframe_insert("hide_render", frame=t0 + 1)
        b_.hide_render = True
        b_.keyframe_insert("hide_render", frame=t0 + 2)
    # finishes and furniture, in the order they would arrive
    slats = [box(4.6 + i * 0.075, 4.6 + i * 0.075 + 0.045, Y - 0.05, Y, 0.0, H - 0.02, M["walnut"], 0.004) for i in range(39)]
    for i, q in enumerate(slats):
        grow(q, int(t0 + 4 + i * 0.28), int(t0 + 11 + i * 0.28))
    for q in done:
        settle(q, t0 - 2, t0 + 5, 0.15)
    groups = [
        [box(2.2, 6.2, 1.0, 4.2, 0, 0.018, M["wool"], 0.006)],
        sofa(4.5, 3.95, 0, 2.9, "linen", -90),
        coffee(4.35, 2.45, 0, 0.58),
        armchair(6.35, 2.2, 0, "clay", 172),
        [box(0.5, 2.9, Y - 0.42, Y - 0.02, 0.22, 0.62, M["walnut"], 0.01), box(0.48, 2.92, Y - 0.44, Y - 0.02, 0.62, 0.65, M["marble"], 0.008)],
        plant(7.05, 0.75, 0, 1.75),
        [box(1.05, 2.35, Y - 0.045, Y - 0.005, 1.15, 2.05, M["black"], 0.004), box(1.09, 2.31, Y - 0.052, Y - 0.04, 1.19, 2.01, M["linen"], 0),
         cyl(1.55, Y - 0.056, 1.45, 1.452, 0.001, M["clay"], 8, bevel=0)],
        [cyl(0.85, Y - 0.24, 0.65, 0.95, 0.07, M["green"], 40, 0.045), cyl(1.12, Y - 0.22, 0.65, 0.83, 0.055, M["clay"], 40, 0.075),
         box(2.2, 2.62, Y - 0.34, Y - 0.12, 0.65, 0.68, M["green"], 0.004), box(2.22, 2.6, Y - 0.33, Y - 0.14, 0.68, 0.705, M["clay"], 0.004)],
    ]
    # the picture: two quiet shapes, brass on linen
    disc = cyl(0, 0, 0, 0.004, 0.27, M["clay"], 96, bevel=0)
    disc.location, disc.rotation_euler = (1.55, Y - 0.054, 1.64), (math.pi / 2, 0, 0)
    bar = box(1.72, 2.12, Y - 0.06, Y - 0.054, 1.28, 1.72, M["green"], 0)
    groups[6] += [disc, bar]
    for i, g in enumerate(groups):
        s = int(t0 + 9 * u + i * 2.1 * u)
        if g[0].type == "EMPTY":
            e = g[0]
            for f, v in ((s, 0.28), (s + 9, 0.0)):
                e.location.z = v
                e.keyframe_insert("location", index=2, frame=f)
            for q in g[1:]:
                appear(q, s)
        else:
            for q in g:
                settle(q, s, s + 9, 0.2)
    for q in pendant(4.35, 2.45, H, 1.95, 0, ((t1, 0.0), (t1 + 10, 14.0)), 0.3):
        appear(q, t0 + 10)
    sheer = principled("sheer", (0.9, 0.86, 0.8), 0.9)
    st = sheer.node_tree
    tp, mx = st.nodes.new("ShaderNodeBsdfTranslucent"), st.nodes.new("ShaderNodeMixShader")
    tp.inputs[0].default_value, mx.inputs[0].default_value = (0.9, 0.85, 0.77, 1), 0.55
    out = next(n for n in st.nodes if n.type == "OUTPUT_MATERIAL")
    st.links.new(bsdf(sheer).outputs[0], mx.inputs[1])
    st.links.new(tp.outputs[0], mx.inputs[2])
    st.links.new(mx.outputs[0], out.inputs[0])
    for y0_, y1_ in ((0.32, 1.05), (6.7, 7.35)):
        c = curtain(0, y0_, y1_, 0.01, H - 0.02, sheer, 7)
        c.rotation_euler = (0, 0, -math.pi / 2)
        c.location = (0, 0.28, 0)
        for v_ in c.data.vertices:
            v_.co.y *= 1
        c.scale = (1, -1, 1)
        appear(c, t0 + 12)
    cove = glow("cove", WARM, 0, ((t0 + 14, 0.0), (t1 + 6, 5.0)))
    box(4.6, 7.5, Y - 0.10, Y - 0.07, H - 0.05, H - 0.03, cove, 0)
    # outside: terrace, lawn, trees
    box(-60, 60, -80, -3.2, -0.5, -0.12, M["grassbase"], 0)
    box(-1.5, X + 0.5, -3.2, -0.2, -0.3, -0.04, M["paving"], 0)
    gm, tr, bm = grass_mesh(), [tree_mesh(1), tree_mesh(4, 5.6)], bush_mesh(0)
    rnd = random.Random(9)
    for gx in range(-4, 15):
        for gy in range(-11, -3):
            put(gm, (gx + 0.5, gy + 0.3, -0.12), 1, rnd.randrange(4) * math.pi / 2)
    for i in range(20):
        put(tr[i % 2], (rnd.uniform(-22, 34), rnd.uniform(-38, -15), -0.15), rnd.uniform(0.8, 1.3), rnd.uniform(0, 6))
    for i in range(16):
        put(bm, (rnd.uniform(-3, 12), rnd.uniform(-12.5, -11), -0.1), rnd.uniform(1.3, 2.2), rnd.uniform(0, 6))
    sun_and_sky([(1, 205, 17, 5.2, (1.0, 0.70, 0.44), 0.34), (CH, 212, 21, 5.4, (1.0, 0.76, 0.52), 0.36), (end, 222, 26, 4.8, (1.0, 0.82, 0.62), 0.44)])
    if PHONE:
        camera([(1, (0.35, 1.5, 1.45), (6.2, 3.2, 1.42), 4.5), (CH, (0.55, 1.5, 1.42), (6.2, 3.25, 1.36), 4.3), (end, (0.95, 1.5, 1.38), (6.2, 3.3, 1.28), 3.6)], 22, 5.6)
    else:
        camera([(1, (0.25, 1.15, 1.42), (6.2, 2.95, 1.32), 4.5), (CH, (0.5, 1.15, 1.38), (6.2, 3.0, 1.26), 4.3), (end, (0.95, 1.2, 1.32), (6.2, 3.05, 1.15), 3.6)], 21, 5.6)
    S.view_settings.exposure = 0.9
    return end


end = {"A": shot_a, "B": shot_b, "C": shot_c}[o.shot]()

# ---- render ------------------------------------------------------------------
S.render.engine = "CYCLES"
cp = bpy.context.preferences.addons["cycles"].preferences
cp.compute_device_type = "OPTIX"
cp.get_devices()
for d in cp.devices:
    d.use = d.type == "OPTIX"
cy = S.cycles
cy.device = "GPU"
cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = o.spp, True, 0.02
cy.use_denoising, cy.denoiser = True, "OPENIMAGEDENOISE"
cy.denoising_use_gpu = True
cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transparent_max_bounces = 8, 5, 3, 12
cy.sample_clamp_indirect = 6
cy.caustics_reflective = cy.caustics_refractive = False
S.render.use_persistent_data = True
S.render.use_motion_blur = False
S.render.resolution_x, S.render.resolution_y = (640, 960) if PHONE else (1280, 720)
S.render.resolution_percentage = o.scale
S.view_settings.view_transform = "AgX"
S.view_settings.look = "AgX - Medium High Contrast"
S.render.image_settings.file_format = "PNG"
S.frame_start, S.frame_end = 1, end
os.makedirs(o.out, exist_ok=True)
if o.frames:
    frames = [int(x) for x in o.frames.split(",")]
elif o.range:
    a, b = o.range.split("-")
    frames = range(int(a), min(int(b), end) + 1)
else:
    frames = range(1, end + 1)
print("FILM shot", o.shot, "frames", end, flush=True)
for f in frames:
    p = os.path.join(o.out, "%s%04d.png" % (o.shot, f))
    if os.path.exists(p):
        continue
    S.frame_set(f)
    S.render.filepath = p
    bpy.ops.render.render(write_still=True)
    print("FILM done", f, flush=True)
