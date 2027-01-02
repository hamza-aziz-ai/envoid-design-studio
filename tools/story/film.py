"""The homepage film, modelled and rendered from nothing but this file.

    blender -b --factory-startup --python film.py -- --fmt d --out DIR --tex assets/textures [--frames 1,60 | --range 1-90] [--spp 64] [--scale 100] [--sub 1]

One unbroken take in one world, 264 frames of scene time for six chapters, with no
cut and no cross-fade. Nothing may pop in or out; every part grows, pours,
rises or shrinks away.
  1-44     empty plot at sunrise
  45-88    the structure goes up through the day
  89-132   walls, glass and garden; dusk, and the lights come on
  133-176  night: the roof lifts off and the camera climbs over the plan
  177-220  down into the living room, still bare, as the morning comes in
  221-264  finishes and furniture
Metres; the house front faces -y.
"""
import argparse
import math
import os
import random
import sys

import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--fmt", default="d", choices="dm")
ap.add_argument("--out", required=True)
ap.add_argument("--tex", required=True, help="assets/textures")
ap.add_argument("--frames")
ap.add_argument("--range")
ap.add_argument("--spp", type=int, default=64)
ap.add_argument("--scale", type=int, default=100)
ap.add_argument("--sub", type=int, default=1, help="frames rendered per frame of the timeline: 2 is twice as smooth")
o = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
o.out = os.path.abspath(o.out)  # Blender resolves a relative path against the drive root
END = 264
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


def concrete(name, c1=(0.20, 0.185, 0.165), c2=(0.33, 0.31, 0.28)):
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
    # Schlick on |N.I|. The Fresnel node turns into a mirror on back faces.
    lw, mix, out = t.nodes.new("ShaderNodeLayerWeight"), t.nodes.new("ShaderNodeMixShader"), t.nodes.new("ShaderNodeOutputMaterial")
    lw.inputs["Blend"].default_value = 0.5
    pw, ma = t.nodes.new("ShaderNodeMath"), t.nodes.new("ShaderNodeMath")
    pw.operation, pw.inputs[1].default_value = "POWER", 5
    ma.operation, ma.inputs[1].default_value, ma.inputs[2].default_value = "MULTIPLY_ADD", 0.9, 0.035
    t.links.new(lw.outputs["Facing"], pw.inputs[0])
    t.links.new(pw.outputs[0], ma.inputs[0])
    t.links.new(ma.outputs[0], mix.inputs[0])
    t.links.new(tr.outputs[0], mix.inputs[1])
    t.links.new(gl.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    return m


M = dict(
    concrete=concrete("concrete"),
    plaster=photo("plaster", "white_plaster_02", 2.2, (0.90, 0.83, 0.74), 0.1, 0.5),
    oak=photo("oak", "wood_floor", 2.2, (0.86, 0.62, 0.42), 0.05, 0.3),
    walnut=photo("walnut", "wood_floor", 1.6, (0.44, 0.24, 0.135), 0.08, 0.3, math.pi / 2),
    marble=photo("marble", "marble_01", 1.4, (1, 0.98, 0.95), 0.0, 0.0),
    terrazzo=photo("terrazzo", "terrazzo_tiles", 2.4, (1, 0.96, 0.9), 0.0, 0.1),
    linen=photo("linen", "rough_linen", 0.7, (0.80, 0.70, 0.57), 0.2, 1.0),
    wool=photo("wool", "poly_wool_herringbone", 0.6, (0.74, 0.62, 0.48), 0.2, 1.0),
    clay=photo("clay", "rough_linen", 0.7, (0.56, 0.17, 0.075), 0.2, 1.0),
    green=photo("green", "rough_linen", 0.7, (0.10, 0.19, 0.13), 0.2, 1.0),
    black=principled("black", (0.018, 0.017, 0.016), 0.42, 0.6),
    brass=principled("brass", (0.72, 0.47, 0.22), 0.25, 1.0),
    steel=principled("steel", (0.36, 0.11, 0.035), 0.6, 0.3),
    soil=noisy("soil", (0.10, 0.055, 0.030), (0.24, 0.145, 0.085), 9.0, 0.97, 0.9, 0.05, 14),
    brick=noisy("brick", (0.26, 0.075, 0.035), (0.36, 0.125, 0.06), 14.0, 0.9, 0.5, 0.01),
    sand=noisy("sand", (0.38, 0.27, 0.16), (0.48, 0.35, 0.215), 22.0, 0.95, 0.5, 0.01),
    grassbase=noisy("grassbase", (0.035, 0.055, 0.014), (0.09, 0.12, 0.035), 3.0, 0.95, 0.8, 0.05),
    road=noisy("road", (0.045, 0.043, 0.042), (0.085, 0.08, 0.076), 9.0, 0.82, 0.4, 0.01),
    paving=concrete("paving", (0.17, 0.15, 0.13), (0.27, 0.245, 0.215)),
    render=noisy("render", (0.33, 0.265, 0.20), (0.42, 0.345, 0.265), 6.0, 0.9, 0.1, 0.005),
    glass=glass(),
    bark=noisy("bark", (0.07, 0.045, 0.03), (0.16, 0.11, 0.075), 12.0, 0.95, 1.0, 0.03),
    white=principled("white", (0.78, 0.75, 0.70), 0.55),
    pane=principled("pane", (0.02, 0.022, 0.025), 0.06),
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
    ob.data.shade_smooth()
    ob.data.set_sharp_from_angle(angle=math.radians(40))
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


def cone(r, h, seg=64, rings=9):
    """A heap of loose stuff: verts and faces."""
    rnd, v, f = random.Random(2), [(0, 0, h)], []
    for j in range(1, rings + 1):
        for i in range(seg):
            a, t = math.tau * i / seg, j / rings
            rr = r * t * (1 + 0.10 * math.sin(a * 3 + 1) + rnd.uniform(-0.02, 0.02))
            v.append((rr * math.cos(a), rr * math.sin(a), h * (1 - t) ** 1.15 + rnd.uniform(-0.012, 0.012)))
    f += [(0, 1 + i, 1 + (i + 1) % seg) for i in range(seg)]
    for j in range(rings - 1):
        for i in range(seg):
            a, b = 1 + j * seg + i, 1 + j * seg + (i + 1) % seg
            f.append((a, a + seg, b + seg, b))
    return v, f


def leaf(v, f, p, a, b, s, w):
    """One leaf: pointed at both ends, folded a little along the rib."""
    n, i = a.cross(b) * (s * 0.16), len(v)
    v.extend([p - a * s, p - a * s * 0.35 + b * s * w + n, p + a * s * 0.35 + b * s * w * 0.8 + n, p + a * s,
              p + a * s * 0.35 - b * s * w * 0.8 + n, p - a * s * 0.35 - b * s * w + n])
    f.extend([(i, i + 1, i + 2, i + 3), (i, i + 3, i + 4, i + 5)])


def tree_mesh(seed, height=6.5, leaves=52000, size=0.078):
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
        if depth <= 1:
            tips.append((q, 0.42 * length + 0.30))
        if depth == 0:
            return
        for _ in range(3 if depth > 1 else 4):
            nd_ = (d + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.15, 0.75))) * 0.72).normalized()
            limb(q, nd_, length * rnd.uniform(0.62, 0.84), r * 0.6, depth - 1)
    # a leading trunk with limbs off it all the way up, longest low down
    p, d, n = Vector((0, 0, 0)), Vector((0.02, 0.01, 1)).normalized(), 7
    for i in range(n):
        r, step = height * 0.019 * (1 - i / (n + 1)), height * 0.115
        b = len(v)
        for c, rr in ((p, r), (p + d * step, r * 0.86)):
            for k in range(8):
                v.append(c + Vector((math.cos(math.tau * k / 8) * rr, math.sin(math.tau * k / 8) * rr, 0)))
        for k in range(8):
            f.append((b + k, b + (k + 1) % 8, b + 8 + (k + 1) % 8, b + 8 + k))
            mi.append(0)
        p = p + d * step
        d = (d + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0)) * 0.09).normalized()
        if i >= 1:
            for k in range(4):
                a = rnd.uniform(0, math.tau)
                out = Vector((math.cos(a), math.sin(a), rnd.uniform(0.25, 0.8))).normalized()
                limb(p, out, height * 0.155 * (1.12 - 0.11 * i), r * 0.5, 2)
    for _ in range(leaves):
        c, rad = rnd.choice(tips)
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.8)))
        p = c + d * min(1, 1.5 / max(d.length, 0.01)) * rad * 0.66
        a = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.6, 0.6))).normalized()
        b_ = a.orthogonal().normalized()
        s = size * rnd.uniform(0.6, 1.25)
        leaf(v, f, p, a, b_, s, 0.42)
        mi += [1 if rnd.random() < 0.6 else 2] * 2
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
        b_, s, _ = a.orthogonal().normalized(), size * rnd.uniform(0.6, 1.2), 0
        leaf(v, f, p, a, b_, s, 0.45)
        mi += [rnd.random() < 0.5] * 2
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
def appear(ob, f):
    for fr, hid in ((f - 1, True), (f, False)):
        ob.hide_render = hid
        ob.keyframe_insert("hide_render", frame=fr)


def grow(ob, f0, f1, axes=(2,)):
    """Grow out of its own origin between two frames, and not exist before."""
    full = ob.scale[:]
    for f, k in ((f0, 0.001), (f1, 1.0)):
        for a in axes:
            ob.scale[a] = full[a] * k
            ob.keyframe_insert("scale", index=a, frame=f)
    for q in (ob, *ob.children_recursive):
        appear(q, f0)


def swell(ob, f0, f1):
    grow(ob, f0, f1, (0, 1, 2))


def pour(ob, f0, f1, axis=0):
    """Spread from one edge to the other, like a slab being poured."""
    at, half = ob.location[axis], max(v.co[axis] for v in ob.data.vertices)
    grow(ob, f0, f1, (axis,))
    for f, v in ((f0, 0.001), (f0 + 4, 1.0)):   # its leading edge thickens too, or it would pop in
        ob.scale[2] = v
        ob.keyframe_insert("scale", index=2, frame=f)
    for f, v in ((f0, at - half), (f1, at)):
        ob.location[axis] = v
        ob.keyframe_insert("location", index=axis, frame=f)


def rise(ob, f0, f1, dz=0.75):
    """Come up through the ground."""
    z = ob.location.z
    for f, v in ((f0, z - dz), (f1, z)):
        ob.location.z = v
        ob.keyframe_insert("location", index=2, frame=f)
    appear(ob, f0)


def leave(ob, f0, f1):
    """Shrink away to nothing."""
    full = ob.scale[:]
    for f, k in ((f0, 1.0), (f1, 0.001)):
        ob.scale = [q * k for q in full]
        ob.keyframe_insert("scale", frame=f)
    for f, hid in ((f0, False), (f1, True)):
        ob.hide_render = hid
        ob.keyframe_insert("hide_render", frame=f)


def each(parts, f0, f1, dur, how=grow):
    """Start the parts one after another so that the last ends at f1."""
    for i, q in enumerate(parts):
        a = f0 + (f1 - f0 - dur) * i / max(1, len(parts) - 1)
        how(q, a, a + dur)


def curve(keys):
    """A function of the frame: smooth through the keys, never past them."""
    fs, vs = [k[0] for k in keys], [k[1:] for k in keys]
    gap = [b - a for a, b in zip(fs, fs[1:])]
    lines = []
    for c in zip(*vs):
        d = [(b - a) / g for a, b, g in zip(c, c[1:], gap)]
        m = [d[0]] + [2 * a * b / (a + b) if a * b > 0 else 0.0 for a, b in zip(d, d[1:])] + [d[-1]]
        lines.append((c, m))

    def at(f):
        f = min(max(f, fs[0]), fs[-1])
        i = max(k for k in range(len(gap)) if fs[k] <= f)
        g, t = gap[i], (f - fs[i]) / gap[i]
        return [(2 * t**3 - 3 * t**2 + 1) * c[i] + (t**3 - 2 * t**2 + t) * g * m[i]
                + (3 * t**2 - 2 * t**3) * c[i + 1] + (t**3 - t**2) * g * m[i + 1] for c, m in lines]
    return at


def path(keys):
    at = curve(keys)
    return ((f, at(f)) for f in range(keys[0][0], keys[-1][0] + 1))


def camera(keys, fstop=5.6):
    """keys: (frame, x, y, z, target x, y, z, lens, focus distance)."""
    c = bpy.data.cameras.new("cam")
    c.sensor_width = 36
    c.sensor_fit = "HORIZONTAL" if not PHONE else "VERTICAL"
    c.clip_start = 0.02
    c.dof.use_dof, c.dof.aperture_fstop = True, fstop
    cam = bpy.data.objects.new("cam", c)
    COL.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    last = None
    for f, v in path(keys):
        pos, to = Vector(v[0:3]), Vector(v[3:6])
        q = (to - pos).to_track_quat("-Z", "Y")
        if last and q.dot(last) < 0:
            q.negate()
        last = q
        cam.location, cam.rotation_quaternion, c.lens, c.dof.focus_distance = pos, q, v[6], v[7]
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        c.keyframe_insert("lens", frame=f)
        c.dof.keyframe_insert("focus_distance", frame=f)
    S.camera = cam


def sun_and_sky(keys):
    """keys: (frame, azimuth deg clockwise from +y, elevation deg, sun W, r, g, b, sky strength, glow azimuth, glow elevation).

    The sky glows in frame while the light rakes in from one side."""
    w = bpy.data.worlds.new("w")
    S.world = w
    w.use_nodes = True
    t = w.node_tree
    bg = t.nodes["Background"]
    sky = t.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    out = sky.outputs[0]
    tc, mp = t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 4.5)
    n, r = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeValToRGB")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1.9, 9, 0.56
    n.noise_dimensions = "4D"
    for f, x in ((1, 0.0), (END, 1.0)):   # the clouds drift, and change as they go
        mp.inputs["Location"].default_value, n.inputs["W"].default_value = (1.5 * x, 0.5 * x, 0), 0.9 * x
        mp.inputs["Location"].keyframe_insert("default_value", frame=f)
        n.inputs["W"].keyframe_insert("default_value", frame=f)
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
    for f, (az, el, watts, r_, g_, b_, strength, gaz, gel) in path(keys):
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
        q = d.to_track_quat("Z", "Y")
        if last and q.dot(last) < 0:
            q.negate()
        last = q
        lo.rotation_quaternion, ld.energy, ld.color = q, watts, (r_, g_, b_)
        sky.sun_elevation, sky.sun_rotation = math.radians(max(gel, 0.5)), math.radians(gaz)
        bg.inputs[1].default_value = strength
        lo.keyframe_insert("rotation_quaternion", frame=f)
        for data, what in ((ld, "energy"), (ld, "color"), (sky, "sun_elevation"), (sky, "sun_rotation"), (bg.inputs[1], "default_value")):
            data.keyframe_insert(what, frame=f)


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


# The rooms stay bare until the finishes arrive.
T0, T1 = 214, 236
M["wall"] = becomes("wall", M["concrete"], M["plaster"], T0, T1)
M["floor"] = becomes("floor", concrete("screed", (0.27, 0.255, 0.235), (0.38, 0.36, 0.33)), M["oak"], T0 - 2, T1 - 6)
M["ceil"] = becomes("ceil", M["concrete"], M["white"], T0, T1)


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
            h["col"].append(box(x - 0.16, x + 0.16, y - 0.16, y + 0.16, Z0, Z1, M["wall"], 0.015))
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
    n += [box(0.2, 7.9, 5.0, 5.0 + t, Z0, Z1, M["wall"], 0.006), box(7.84, 7.84 + t, 0.3, 3.4, Z0, Z1, M["wall"], 0.006),
          box(7.84, 7.84 + t, 4.4, 7.2, Z0, Z1, M["wall"], 0.006), box(7.84, 7.84 + t, 3.4, 4.4, Z0 + 2.38, Z1, M["wall"], 0.006),
          box(7.84, 8.8, 5.0, 5.0 + t, Z0, Z1, M["wall"]), box(9.8, 11.8, 5.0, 5.0 + t, Z0, Z1, M["wall"]),
          box(10.3, 10.3 + t, 0.3, 3.0, Z0, Z1, M["wall"])]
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


def floors():
    z = Z0 + 0.03
    return [box(0.25, 11.8, 0.3, 8.8, Z0 - 0.1, z, M["floor"], 0)]


def grounds():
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
    box(-160, 160, -60, 200, -0.60, -0.22, M["grassbase"], 0)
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
                box(a + 1 + k * (b - a - 2) / 3, a + 2.6 + k * (b - a - 2) / 3, c - 0.05, c + 0.1, lv * 3.1 + 1, lv * 3.1 + 2.5, M["pane"], 0.01)
    lawn = box(-7, 20, -5.2, 15.8, -0.2, 0.06, M["grassbase"], 0)
    paved = [box(8.4, 11.0, -5.3, -1.5, 0.05, 0.10, M["paving"], 0.01),
            box(13.6, 19.0, -5.3, 6.0, 0.05, 0.10, M["paving"], 0.01), box(-3.2, 7.6, -3.4, -0.4, 0.05, 0.16, M["paving"], 0.01)]
    tufts, late = [], []
    gm = grass_mesh()
    for gx in range(-7, 20):
        for gy in range(-5, 10):
            if (8 <= gx <= 10 and gy < 0) or (13 <= gx < 19 and gy < 6) or (-4 < gx < 8 and -4 <= gy < 0) or (-1 < gx < 13 and gy >= 0):
                continue
            tufts.append(put(gm, (gx + 0.5, gy + 0.5, 0.055), 1, rnd.randrange(4) * math.pi / 2))
    bm = [bush_mesh(i) for i in range(3)]
    for i in range(30):
        x, y = rnd.choice([(rnd.uniform(-6.7, 7.6), -4.75), (rnd.uniform(11.3, 13.2), rnd.uniform(-4.6, -1.0)), (-6.5, rnd.uniform(-4.5, 12)), (rnd.uniform(-1.2, -0.7), rnd.uniform(0.2, 9))])
        s = rnd.uniform(0.7, 1.25)
        late.append(put(bm[i % 3], (x, y, 0.03), (s, s, s * rnd.uniform(0.8, 1.2)), rnd.uniform(0, 6)))
    late += [put(trees[2], (-4.9, 2.4, 0), 0.92, 1.0), put(trees[0], (12.2, -3.2, 0), 0.72, 2.2), put(trees[2], (-5.2, -3.0, 0), 0.62, 3.0)]
    for i in range(15):   # seen only from the room: down the street, and across it
        put(trees[i % 2], (21.5 + i * 2.1, rnd.uniform(-4.9, -3.6), -0.15), rnd.uniform(0.7, 1.0), rnd.uniform(0, 6))
        put(trees[i % 3], (rnd.uniform(14, 60), rnd.uniform(-34, -18), -0.15), rnd.uniform(0.9, 1.4), rnd.uniform(0, 6))
    return lawn, paved, tufts, late


# ---- the take ----------------------------------------------------------------
def site():
    """What only exists while the house is being built."""
    corners = [(-0.4, -0.4), (12.4, -0.4), (12.4, 9.4), (-0.4, 9.4)]   # setting-out pegs and string
    for p, q in zip(corners, corners[1:] + corners[:1]):
        leave(cyl(*p, -0.1, 0.5, 0.025, M["oak"], 12, bevel=0), 30, 40)
        leave(rod((*p, 0.42), (*q, 0.42), 0.006, M["white"]), 27, 38)
    def props(xs, ys, z0, z1, f_in, f_out):
        for i, (x, y) in enumerate((x, y) for x in xs for y in ys):
            q = rod((x, y, z0), (x, y, z1), 0.03, M["steel"])
            grow(q, f_in + i * 0.2, f_in + 8 + i * 0.2)
            leave(q, f_out + i * 0.2, f_out + 7 + i * 0.2)
    props((1.5, 2.8, 5.3, 6.6, 9.2, 10.5), (0.9, 2.6, 6.2, 7.8), Z0, Z1, 50, 78)
    props((4.6, 5.8, 7.9, 9.0, 11.2, 12.2), (0.6, 2.2, 5.3, 6.7), Z2, Z3, 73, 92)
    pile = [mesh("heap", *cone(1.5, 0.95), M["sand"], (-3.6, 0.6, -0.1), True)]
    pile += [box(-4.6 + i * 1.25, -3.5 + i * 1.25, -3.6, -2.5, -0.05 + j * 0.24, 0.17 + j * 0.24, M["brick"], 0.015) for i in range(3) for j in range(4 - i)]
    pile += [rod((1.2, -3.3 + k * 0.07, 0.03 + 0.02 * (k % 2)), (7.0, -3.2 + k * 0.05, 0.03 + 0.02 * (k % 3)), 0.014, M["steel"]) for k in range(14)]
    for i, q in enumerate(pile):
        grow(q, 26 + i * 0.3, 36 + i * 0.3)
        leave(q, 84 + i * 0.3, 95 + i * 0.3)


def build():
    """The house goes up, and later opens. Returns nothing: it is all keyframes."""
    h = house()
    floor = floors()
    ceiling = box(0.2, 7.84, 0.3, 5.0, Z1 - 0.036, Z1 - 0.002, M["ceil"], 0)   # just below the plaster band
    each(h["base"], 24, 44, 20, rise)
    each(h["col"], 38, 60, 11)
    each(h["slab1"], 53, 71, 14, pour)
    each(h["col2"], 64, 83, 10)
    each(h["roof"], 77, 92, 15, pour)
    each(h["walls"] + h["inner"], 76, 102, 13)
    each(h["upper"], 84, 104, 12)
    each(h["glass"], 92, 110, 10)
    each(h["uglass"], 95, 112, 10)
    each(h["finish"][:2], 94, 112, 14, pour)
    each(h["finish"][2:], 98, 118, 10)
    for q in floor + [ceiling]:
        appear(q, 72)
    soffit = glow("soffit", WARM, 0, evening(28))
    spots = [cyl(x, -0.42, Z1 - 0.045, Z1 - 0.036, 0.045, soffit, 24, bevel=0) for x in (1.0, 2.6, 4.2, 5.8, 7.4, 9.1, 10.3, 11.6)]
    for q in spots:
        q.visible_shadow = False
        swell(q, 104, 110)
    # at night everything above the ground floor lifts away, and is back by morning
    steps = {q for q in h["finish"] if q.location.z < 1.0}
    roof = h["roof"] + h["finish"][:1]
    upper = h["col2"] + h["upper"] + h["uglass"] + [q for q in h["finish"][1:] if q not in steps]
    for parts, late in ((roof, 0), (upper, 2), (h["slab1"] + spots + [ceiling], 5)):
        for q in parts:
            z = q.location.z
            for f, up in ((136 + late, 0), (161 + late, 19), (177, 19), (186, 4.5), (199, 0)):
                q.location.z = z + up
                q.keyframe_insert("location", index=2, frame=f)


def garden():
    lawn, paved, tufts, late = grounds()
    rise(lawn, 92, 112, 0.3)
    each(paved, 94, 112, 14, pour)
    for q in tufts:
        a = 102 + (q.location.x + 7) * 0.35
        grow(q, a, a + 10)
    for i, q in enumerate(late):
        a = 96 + i % 11
        swell(q, a, a + 15)
    for x, y in ((-2.4, -3.1), (1.2, -3.1), (4.8, -3.1), (8.1, -3.6), (8.1, -2.2), (11.3, -3.6)):
        for q in (cyl(x, y, 0.1, 0.55, 0.045, M["black"], 24), cyl(x, y, 0.50, 0.54, 0.047, glow("boll%.1f%.1f" % (x, y), WARM, 0, evening(40)), 24, bevel=0)):
            swell(q, 104, 114)


def evening(w, out=184):
    """A light that comes on at dusk and goes off in the morning."""
    return ((106, 0.0), (124, w), (out - 14, w), (out, 0.0))


def lamps():
    for x, y, size, w in ((1.6, 2.6, (1.6, 2.6), 95), (4.0, 2.6, (1.6, 2.6), 95), (6.4, 2.6, (1.6, 2.6), 95), (9.2, 1.9, (1.2, 1.8), 50),
                          (3.6, 7.0, (3, 2), 80), (9.9, 7.0, (2, 2), 60)):
        area((x, y, Z1 - 0.06), (x, y, 0), size, 0, WARM, evening(w))
    for x in (4.8, 7.4, 11.7):
        area((x, 2.4, Z3 - 0.06), (x, 2.4, 0), (1.8, 3.2), 0, WARM, evening(85, 148))
    area((9.1, 3.6, Z1 - 0.06), (9.1, 3.6, 0), (1.6, 2.4), 0, (1.0, 0.86, 0.70), ((178, 0.0), (194, 22), (END, 34)))   # the hall by day
    night = lambda w: ((134, 0.0), (154, w), (166, w), (184, 0.0))
    area((-7, -9, 17), (6, 4, 0), (7, 7), 0, (1.0, 0.82, 0.62), night(3200))
    area((18, 14, 15), (6, 4, 0), (9, 9), 0, (0.72, 0.82, 1.0), night(1300))


def living_room():
    """Everything that turns the bare room into a finished one. Placed in the room's own corner."""
    corner = bpy.data.objects.new("corner", None)
    corner.location = (0.24, 0.1, Z0 + 0.03)
    COL.objects.link(corner)
    before = set(COL.objects)
    X, Y, H = 7.6, 4.9, 3.02
    # what a site leaves lying about
    for i, q in enumerate([box(5.6, 6.9, 4.1, 4.5, 0, 0.16, M["render"], 0.01), box(5.7, 6.8, 4.12, 4.48, 0.16, 0.30, M["render"], 0.01),
                           rod((6.9, 4.85, 0), (6.55, 4.88, 2.3), 0.02, M["steel"]), rod((7.05, 4.85, 0), (6.8, 4.88, 2.5), 0.02, M["steel"]),
                           box(2.0, 4.6, 4.45, 4.7, 0, 0.05, M["oak"], 0.004), box(2.2, 4.9, 4.4, 4.62, 0.05, 0.10, M["oak"], 0.004)]):
        grow(q, 88, 98)
        leave(q, 209 + i, 219 + i)
    for i in range(39):
        grow(box(4.6 + i * 0.075, 4.6 + i * 0.075 + 0.045, Y - 0.05, Y, 0.0, H - 0.02, M["walnut"], 0.004), 217 + i * 0.3, 229 + i * 0.3)
    # the picture: two quiet shapes on linen
    picture = [box(0, 0.04, -0.6, 0.6, -0.575, 0.575, M["black"], 0.004), box(-0.007, 0.005, -0.56, 0.56, -0.535, 0.535, M["linen"], 0)]
    disc = cyl(0, 0, 0, 0.004, 0.25, M["clay"], 96, bevel=0)
    disc.location, disc.rotation_euler = (-0.007, 0.15, 0.145), (0, -math.pi / 2, 0)
    picture += [disc, box(-0.013, -0.007, -0.38, 0.0, -0.395, 0.045, M["green"], 0)]
    groups = [
        [box(2.2, 6.2, 1.0, 4.2, 0, 0.018, M["wool"], 0.006)],
        sofa(4.5, 3.95, 0, 2.9, "linen", -90),
        coffee(4.35, 2.45, 0, 0.58),
        armchair(6.1, 1.35, 0, "clay", 140),
        group([box(-0.22, 0.20, -0.85, 0.85, 0.22, 0.60, M["walnut"], 0.01), box(-0.24, 0.20, -0.87, 0.87, 0.60, 0.63, M["marble"], 0.008)], (X - 0.22, 1.8, 0)),
        plant(7.1, 0.5, 0, 1.75),
        group(picture, (X - 0.045, 1.8, 1.575)),
        group([cyl(-0.02, 0.6, 0, 0.30, 0.07, M["green"], 40, 0.045), cyl(0, 0.36, 0, 0.18, 0.055, M["clay"], 40, 0.075),
               box(-0.14, 0.08, -0.7, -0.3, 0, 0.03, M["green"], 0.004), box(-0.13, 0.06, -0.68, -0.32, 0.03, 0.055, M["clay"], 0.004)], (X - 0.22, 1.8, 0.63)),
        pendant(4.35, 2.45, H, 1.95, 0, ((238, 0.0), (250, 14.0)), 0.3),
    ]
    for i, g in enumerate(groups):
        (pour if i == 0 else swell)(g[0], 221 + i * 2.2, 235 + i * 2.2)
    sheer = principled("sheer", (0.9, 0.86, 0.8), 0.9)
    st = sheer.node_tree
    tp, mx = st.nodes.new("ShaderNodeBsdfTranslucent"), st.nodes.new("ShaderNodeMixShader")
    tp.inputs[0].default_value, mx.inputs[0].default_value = (0.9, 0.85, 0.77, 1), 0.55
    out = next(n for n in st.nodes if n.type == "OUTPUT_MATERIAL")
    st.links.new(bsdf(sheer).outputs[0], mx.inputs[1])
    st.links.new(tp.outputs[0], mx.inputs[2])
    st.links.new(mx.outputs[0], out.inputs[0])
    for y0, y1 in ((0.32, 1.05), (6.7, 7.35)):
        c = curtain(0, 0, y1 - y0, 0.01, H - 0.02, sheer, 7)
        c.rotation_euler, c.location = (0, 0, -math.pi / 2), (y0, 0.28, 0)
        c.scale = (1, -1, 1)
        grow(c, 226, 242, (1,))   # drawn across from one side
    cove = glow("cove", WARM, 0, ((234, 0.0), (250, 5.0)))
    grow(box(4.6, 7.5, Y - 0.10, Y - 0.07, H - 0.07, H - 0.045, cove, 0), 228, 236, (0,))
    for q in set(COL.objects) - before:
        if not q.parent:
            q.parent = corner


site()
build()
garden()
lamps()
living_room()
sun_and_sky([
    # frame, sun azimuth, elevation, W, colour, sky, glow azimuth, elevation
    (1, 338, 13, 5.5, 1.0, 0.50, 0.22, 0.17, 20, 2.4),
    (32, 318, 20, 5.0, 1.0, 0.64, 0.38, 0.15, 8, 7),
    (60, 282, 27, 4.4, 1.0, 0.78, 0.56, 0.115, -48, 17),
    (88, 250, 17, 4.1, 1.0, 0.70, 0.45, 0.115, -105, 13),
    (108, 245, 7, 2.6, 1.0, 0.56, 0.32, 0.14, -116, 6),
    (122, 245, 2.4, 0.8, 1.0, 0.46, 0.24, 0.18, -116, 2.4),
    (134, 244, 1.0, 0.2, 1.0, 0.42, 0.22, 0.24, -117, 1.0),
    (150, 236, 1.0, 0.0, 1.0, 0.45, 0.25, 0.03, -124, 0.8),
    (165, 205, 3.0, 0.0, 1.0, 0.50, 0.28, 0.03, -155, 1.5),
    (178, 199, 8, 2.0, 1.0, 0.56, 0.32, 0.15, -161, 7),
    (192, 200, 14, 4.9, 1.0, 0.66, 0.40, 0.31, -160, 13),
    (216, 208, 19, 5.3, 1.0, 0.74, 0.50, 0.35, -152, 18),
    (240, 217, 23, 5.2, 1.0, 0.79, 0.57, 0.40, -143, 22),
    (END, 226, 26, 4.8, 1.0, 0.82, 0.62, 0.44, -134, 26)])
for f, (v,) in path([(1, 1.15), (34, 0.6), (58, 0.35), (134, 0.35), (152, 0.1), (168, 0.15), (192, 0.45), (END, 0.45)]):
    S.view_settings.exposure = v
    S.keyframe_insert("view_settings.exposure", frame=f)
camera([
    (1, -9.5, -17.5, 3.0, 4.6, 3.0, 0.6, 25, 20),
    (44, -9.8, -18.5, 3.4, 5.0, 3.0, 1.4, 25, 20),
    (88, -8.8, -20.0, 3.6, 5.9, 3.0, 1.9, 25, 21),
    (126, -5.7, -19.6, 2.3, 6.2, 2.0, 2.1, 25, 20),
    (143, -7.6, -18.8, 9.5, 6.4, 3.0, 1.0, 27, 22),
    (158, -7.2, -13.8, 20.0, 6.5, 3.4, 0.0, 29, 26),
    (170, -2.4, -5.0, 11.8, 5.6, 3.0, 0.5, 27, 14),
    (179, 0.75, 0.95, 4.6, 5.8, 3.1, 1.3, 24, 5.5),
    (187, 0.80, 1.60, 2.10, 6.4, 3.3, 1.90, 22, 4.6),
    (212, 0.92, 1.60, 1.90, 6.44, 3.35, 1.84, 22, 4.4),
    (END, 1.25, 1.60, 1.86, 6.44, 3.40, 1.76, 22, 3.7)] if PHONE else [
    (1, -7.5, -13.5, 2.5, 1.6, 3.0, 1.7, 27, 17),
    (44, -8.2, -14.6, 2.9, 1.9, 3.0, 2.5, 27, 17),
    (88, -7.4, -16.2, 3.3, 2.2, 3.0, 3.0, 27, 18),
    (126, -4.4, -14.8, 2.0, 2.4, 2.0, 3.1, 27, 15),
    (143, -6.4, -14.9, 7.6, 4.2, 3.2, 2.0, 29, 19),
    (158, -5.6, -10.8, 15.2, 5.0, 3.8, 0.5, 30, 20),
    (170, -1.6, -3.6, 9.4, 4.6, 3.2, 0.5, 27, 12),
    (179, 0.75, 0.95, 4.4, 5.6, 3.0, 1.2, 23, 5.5),
    (187, 0.80, 1.30, 2.10, 6.4, 3.05, 1.85, 21, 4.6),
    (212, 0.92, 1.30, 1.88, 6.44, 3.08, 1.76, 21, 4.4),
    (END, 1.25, 1.32, 1.80, 6.44, 3.15, 1.63, 21, 3.7)])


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
S.view_settings.look = "AgX - High Contrast"
S.render.image_settings.file_format = "PNG"
S.frame_start, S.frame_end = 1, END
os.makedirs(o.out, exist_ok=True)
if o.frames:
    frames = [int(x) for x in o.frames.split(",")]
elif o.range:
    a, b = o.range.split("-")
    frames = range(int(a), min(int(b), END * o.sub) + 1)
else:
    frames = range(1, END * o.sub + 1)
print("FILM frames", END * o.sub, flush=True)
# The scene is keyed evenly; the film spends its frames unevenly, so that the
# camera's flight is as calm to scroll through as the building work.
scene_time = curve([(1, 1), (44, 49), (88, 97), (110, 122), (123, 135), (145, 154), (156, 162), (191, 181), (213, 199), (223, 214), (END, END)])
for f in frames:
    p = os.path.join(o.out, "F%04d.png" % f)
    if os.path.exists(p):
        continue
    t = scene_time(1 + (f - 1) / o.sub)[0]
    S.frame_set(int(t), subframe=t % 1)
    S.render.filepath = p
    bpy.ops.render.render(write_still=True)
    print("FILM done", f, flush=True)
