"""Operators. Everything here is also the scripting API, e.g.

    bpy.ops.procgen.add(kind='TREE', preset='Gnarled Olive', seed=42)
    obj = bpy.context.active_object
    obj.pg_tree.twist = 2.0          # live-updates the mesh
    bpy.ops.procgen.variants(count=8)
    bpy.ops.procgen.export_glb(directory='/path/to/game/assets/trees/')
"""

import os
import random
import time

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Vector

from .core import MeshResult, Noise, ensure_material, to_rgb, write_mesh
from .props import (GENERATORS, PROP_NAME, apply_preset, copy_params, read_params,
                    suspended, write_values)

STATS = {}   # object name -> stats dict of the last build (UI only)


def regenerate(obj):
    if obj.mode == "EDIT":
        return False
    gen = GENERATORS[obj.pg_kind]
    pg = getattr(obj, PROP_NAME[obj.pg_kind])
    t0 = time.perf_counter()
    res = gen.generate(read_params(pg, gen))
    me = obj.data
    write_mesh(me, res)
    for i, name in enumerate(res.materials):
        mat = ensure_material(name)
        if i < len(me.materials):
            if me.materials[i] is None:
                me.materials[i] = mat
        else:
            me.materials.append(mat)
    sync_sockets(obj, res.sockets)
    res.stats["ms"] = (time.perf_counter() - t0) * 1000.0
    STATS[obj.name] = res.stats
    return True


def socket_children(obj):
    return [c for c in obj.children if c.get("pg_socket")]


def sync_sockets(obj, sockets):
    """Keep one child empty per socket (e.g. lantern hang points), named <obj>_<socket>."""
    old = {c.get("pg_socket"): c for c in socket_children(obj)}
    keep = set()
    for name, co in sockets:
        e = old.get(name)
        if e is None:
            e = bpy.data.objects.new("%s_%s" % (obj.name, name), None)
            for coll in obj.users_collection:
                coll.objects.link(e)
            e["pg_socket"] = name
            e.empty_display_type = "SINGLE_ARROW"
            e.empty_display_size = 0.4
            e.rotation_euler = (3.14159265, 0.0, 0.0)   # arrow points down
            e.parent = obj
        e.location = co
        keep.add(name)
    for name, e in old.items():
        if name not in keep:
            bpy.data.objects.remove(e, do_unlink=True)


def generated(objs):
    return [o for o in objs if o is not None and o.type == "MESH" and o.pg_kind != "NONE"]


def _kind_items(self, context):
    return [(k, g.LABEL, "") for k, g in GENERATORS.items()]


_PRESET_CACHE = {}


def _preset_items(self, context):
    obj = context.active_object if context else None
    kind = obj.pg_kind if obj is not None and obj.pg_kind != "NONE" else "ROCK"
    if kind not in _PRESET_CACHE:
        _PRESET_CACHE[kind] = [(n, n, "") for n in GENERATORS[kind].PRESETS]
    return _PRESET_CACHE[kind]


def new_object(context, kind, preset, seed=None, location=None, name=None, collection=None,
               values=None):
    gen = GENERATORS[kind]
    if preset not in gen.PRESETS:
        preset = next(iter(gen.PRESETS))
    name = name or preset.replace(" ", "_")
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    (collection or context.collection or context.scene.collection).objects.link(obj)
    obj.location = location if location is not None else context.scene.cursor.location
    obj.pg_kind = kind
    obj.pg_preset = preset
    pg = getattr(obj, PROP_NAME[kind])
    apply_preset(pg, gen, preset)
    with suspended():
        pg.seed = random.randint(1, 99999) if seed is None or seed < 0 else seed
        if values:
            write_values(pg, gen, values)
    regenerate(obj)
    return obj


class PROCGEN_OT_add(bpy.types.Operator):
    """Add a generated rock or tree at the 3D cursor"""
    bl_idname = "procgen.add"
    bl_label = "Add Generated Asset"
    bl_options = {"REGISTER", "UNDO"}

    kind: EnumProperty(name="Kind", items=_kind_items)
    preset: StringProperty(name="Preset", default="")
    seed: IntProperty(name="Seed", default=-1, min=-1, description="-1 picks a random seed")

    def execute(self, context):
        for o in context.selected_objects:
            o.select_set(False)
        obj = new_object(context, self.kind, self.preset, self.seed)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class PROCGEN_OT_regenerate(bpy.types.Operator):
    """Rebuild the selected generated objects from their settings"""
    bl_idname = "procgen.regenerate"
    bl_label = "Regenerate"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        objs = generated(set(context.selected_objects) | {context.active_object})
        for o in objs:
            regenerate(o)
        return {"FINISHED"}


class PROCGEN_OT_new_seed(bpy.types.Operator):
    """Roll a new random seed for the selected generated objects"""
    bl_idname = "procgen.new_seed"
    bl_label = "New Seed"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        for o in generated(set(context.selected_objects) | {context.active_object}):
            pg = getattr(o, PROP_NAME[o.pg_kind])
            with suspended():
                pg.seed = random.randint(1, 99999)
            regenerate(o)
        return {"FINISHED"}


class PROCGEN_OT_apply_preset(bpy.types.Operator):
    """Load a preset into the active object (keeps its seed)"""
    bl_idname = "procgen.apply_preset"
    bl_label = "Apply Preset"
    bl_options = {"REGISTER", "UNDO"}

    preset: EnumProperty(name="Preset", items=_preset_items)

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.pg_kind != "NONE"

    def execute(self, context):
        o = context.active_object
        gen = GENERATORS[o.pg_kind]
        apply_preset(getattr(o, PROP_NAME[o.pg_kind]), gen, self.preset)
        o.pg_preset = self.preset
        regenerate(o)
        return {"FINISHED"}


class PROCGEN_OT_variants(bpy.types.Operator):
    """Make copies of the active object with consecutive seeds, laid out in a row"""
    bl_idname = "procgen.variants"
    bl_label = "Make Variants"
    bl_options = {"REGISTER", "UNDO"}

    count: IntProperty(name="Count", default=0, min=0, max=200,
                       description="0 uses the panel setting")
    gap: FloatProperty(name="Gap", default=-1.0, description="Negative uses the panel setting")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.pg_kind != "NONE"

    def execute(self, context):
        src = context.active_object
        kind = src.pg_kind
        count = self.count or context.scene.pg_variant_count
        gap = self.gap if self.gap >= 0 else context.scene.pg_variant_gap
        spg = getattr(src, PROP_NAME[kind])
        x = src.location.x + src.dimensions.x * 0.5 + gap
        made = []
        for i in range(count):
            obj = new_object(context, kind, src.pg_preset, seed=spg.seed + i + 1,
                             location=src.location.copy(), name=src.name.split(".")[0])
            pg = getattr(obj, PROP_NAME[kind])
            copy_params(spg, pg, GENERATORS[kind])
            with suspended():
                pg.seed = spg.seed + i + 1
            regenerate(obj)
            # place by real width so trees with wide crowns don't overlap
            bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
            minx = min(v.x for v in bb) - obj.location.x
            maxx = max(v.x for v in bb) - obj.location.x
            obj.location.x = x - minx
            x = obj.location.x + maxx + gap
            made.append(obj)
        for o in context.selected_objects:
            o.select_set(False)
        for o in made:
            o.select_set(True)
        self.report({"INFO"}, "Made %d variants" % len(made))
        return {"FINISHED"}


class PROCGEN_OT_freeze(bpy.types.Operator):
    """Stop treating the selected objects as generated (keeps the mesh so you can edit or sculpt it)"""
    bl_idname = "procgen.freeze"
    bl_label = "Freeze Mesh"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        for o in generated(context.selected_objects):
            o.pg_kind = "NONE"
            for s in socket_children(o):
                del s["pg_socket"]
        return {"FINISHED"}


class PROCGEN_OT_export_glb(bpy.types.Operator):
    """Export each selected object to its own .glb, with its origin at the world origin"""
    bl_idname = "procgen.export_glb"
    bl_label = "Export Selected (GLB)"

    directory: StringProperty(name="Folder", default="", subtype="DIR_PATH",
                              description="Empty uses the panel setting")

    def execute(self, context):
        raw = self.directory or context.scene.pg_export_dir
        if raw.startswith("//") and not bpy.data.filepath:
            self.report({"ERROR"}, "Save the .blend first, or pick an absolute export folder")
            return {"CANCELLED"}
        folder = bpy.path.abspath(raw)
        if not folder:
            self.report({"ERROR"}, "Set an export folder (save the .blend first for // paths)")
            return {"CANCELLED"}
        os.makedirs(folder, exist_ok=True)
        objs = [o for o in context.selected_objects if o.type == "MESH"]
        if not objs:
            self.report({"ERROR"}, "Select one or more meshes")
            return {"CANCELLED"}
        active = context.view_layer.objects.active
        saved = [(o, o.location.copy()) for o in objs]
        written = []
        try:
            for o in objs:
                for other in objs:
                    other.select_set(other is o)
                    for s in socket_children(other):
                        s.select_set(other is o)
                o.location = (0.0, 0.0, 0.0)
                path = os.path.join(folder, bpy.path.clean_name(o.name) + ".glb")
                bpy.ops.export_scene.gltf(filepath=path, export_format="GLB",
                                          use_selection=True, export_apply=True)
                written.append(path)
        finally:
            for o, loc in saved:
                o.location = loc
                o.select_set(True)
            context.view_layer.objects.active = active
        self.report({"INFO"}, "Exported %d file(s) to %s" % (len(written), folder))
        return {"FINISHED"}


def _curve_chains(curve_obj, depsgraph):
    """World-space polylines (one per spline) of an evaluated curve."""
    ev = curve_obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        co = [curve_obj.matrix_world @ v.co for v in me.vertices]
        adj = {i: [] for i in range(len(co))}
        for e in me.edges:
            a, b = e.vertices
            adj[a].append(b)
            adj[b].append(a)
    finally:
        ev.to_mesh_clear()
    seen, chains = set(), []
    starts = [i for i in adj if len(adj[i]) == 1] + list(adj)
    for s in starts:
        if s in seen or not adj[s]:
            continue
        chain, prev, cur = [s], None, s
        seen.add(s)
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            chain.append(cur)
        if len(chain) > 1:
            chains.append([co[i] for i in chain])
    return chains


class _Polyline:
    def __init__(self, pts):
        self.pts = pts
        self.cum = [0.0]
        for a, b in zip(pts, pts[1:]):
            self.cum.append(self.cum[-1] + (b - a).length)
        self.length = self.cum[-1]

    def sample(self, s):
        s = max(0.0, min(self.length, s))
        for k in range(1, len(self.cum)):
            if self.cum[k] >= s or k == len(self.cum) - 1:
                a, b = self.pts[k - 1], self.pts[k]
                seg = max(1e-9, self.cum[k] - self.cum[k - 1])
                t = (s - self.cum[k - 1]) / seg
                tan = (b - a)
                tan.z = 0.0
                return a.lerp(b, min(1.0, max(0.0, t))), (tan.normalized() if tan.length > 1e-9 else Vector((1, 0, 0)))


def _signed_angle(t0, t1):
    import math
    return math.atan2(t0.x * t1.y - t0.y * t1.x, t0.x * t1.x + t0.y * t1.y)


class PROCGEN_OT_cliff_run(bpy.types.Operator):
    """Lay cliff panels along the active curve. The curve is the back line of the wall;
the cliff faces the right-hand side of the curve's direction (Flip for the left)"""
    bl_idname = "procgen.cliff_run"
    bl_label = "Cliff Run Along Curve"
    bl_options = {"REGISTER", "UNDO"}

    preset: StringProperty(name="Preset", default="Cliff Wall")
    seed: IntProperty(name="Seed", default=1, min=0)
    height: FloatProperty(name="Height", default=6.0, min=0.5, max=40.0)
    height_var: FloatProperty(name="Height Variation", default=0.25, min=0.0, max=0.9)
    min_width: FloatProperty(name="Min Width", default=4.0, min=1.0, max=30.0)
    max_width: FloatProperty(name="Max Width", default=12.0, min=1.0, max=40.0)
    overlap: FloatProperty(name="Overlap", default=0.18, min=0.0, max=0.45,
                           description="Fraction of each panel hidden behind its neighbour")
    tiers: FloatProperty(name="Tier Chance", default=0.35, min=0.0, max=1.0,
                         description="Chance of a set-back upper tier above a panel")
    rubble: FloatProperty(name="Rubble per 10 m", default=1.6, min=0.0, max=6.0)
    follow: BoolProperty(name="Bend to Curve", default=True)
    flip: BoolProperty(name="Flip Side", default=False)

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "CURVE"

    def execute(self, context):
        import math
        curve = context.active_object
        chains = _curve_chains(curve, context.evaluated_depsgraph_get())
        if not chains:
            self.report({"ERROR"}, "Curve has no geometry")
            return {"CANCELLED"}
        rng = random.Random(self.seed)
        parent_coll = context.collection or context.scene.collection
        coll = bpy.data.collections.new("CliffRun_" + curve.name)
        parent_coll.children.link(coll)
        gen = GENERATORS["CLIFF"]
        preset = self.preset if self.preset in gen.PRESETS else "Cliff Wall"
        base = dict(gen.PRESETS[preset])
        lh = base.get("layer_height", 0.7)
        layer_seed = self.seed
        made = 0
        for chain in chains:
            pts = list(reversed(chain)) if self.flip else chain
            line = _Polyline(pts)
            s, i = 0.0, 0
            while s < line.length - 0.3 and i < 400:
                w = rng.uniform(self.min_width, max(self.min_width, self.max_width))
                remaining = line.length - s
                if remaining < w * (1.0 - self.overlap):
                    w = max(self.min_width * 0.75, remaining / max(0.3, 1.0 - self.overlap))
                p0, t0 = line.sample(s)
                p1, t1 = line.sample(s + w)
                pc, tc = line.sample(s + w * 0.5)
                bend = -math.degrees(_signed_angle(t0, t1)) if self.follow else 0.0
                h = self.height * (1.0 + rng.uniform(-self.height_var, self.height_var))
                loc = pc.copy()
                loc.z = round(loc.z / lh) * lh            # keep the strata on the shared grid
                vals = dict(width=w, height=h, bend=max(-150.0, min(150.0, bend)), layer_seed=layer_seed)
                obj = new_object(context, "CLIFF", preset, seed=self.seed * 1000 + made, location=loc,
                                 name="Cliff", collection=coll, values=vals)
                obj.rotation_euler = (0.0, 0.0, math.atan2(tc.y, tc.x))
                made += 1
                if rng.random() < self.tiers:
                    left = Vector((-tc.y, tc.x, 0.0))
                    depth = obj.pg_cliff.depth
                    tz = round(h * rng.uniform(0.55, 0.8) / lh) * lh
                    tloc = loc + left * (depth * rng.uniform(0.5, 0.8)) + Vector((0, 0, tz))
                    tv = dict(width=w * rng.uniform(0.6, 0.9), height=h * rng.uniform(0.45, 0.7),
                              bend=vals["bend"], layer_seed=layer_seed, sink=1.0)
                    t_obj = new_object(context, "CLIFF", preset, seed=self.seed * 1000 + made,
                                       location=tloc, name="Cliff_Tier", collection=coll, values=tv)
                    t_obj.rotation_euler = obj.rotation_euler.copy()
                    made += 1
                s += w * (1.0 - self.overlap)
                i += 1
            # rubble along the foot
            n_rub = int(round(line.length / 10.0 * self.rubble))
            for _ in range(n_rub):
                pr, tr = line.sample(rng.uniform(0.0, line.length))
                right = Vector((tr.y, -tr.x, 0.0))
                depth = base.get("depth", 3.0)
                rp = pr + right * (depth * rng.uniform(0.7, 1.25))
                rp.z = pr.z
                rk = rng.choice(["Rock Cluster", "Boulder", "Huge Angular Boulder", "Slab Stack"])
                size = rng.uniform(1.4, 3.4) * (self.height / 6.0)
                r_obj = new_object(context, "ROCK", rk, seed=self.seed * 1000 + made, location=rp,
                                   name="Cliff_Rubble", collection=coll,
                                   values=dict(size=size, color_a=base.get("color_a", "#5c5955"),
                                               color_b=base.get("color_b", "#3f3d3a")))
                r_obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, 6.2832))
                made += 1
        self.report({"INFO"}, "Cliff run: %d pieces in collection %s" % (made, coll.name))
        return {"FINISHED"}


STEP_PRESETS = ("Stair Step", "Storm Stair Step", "Snowy Stair Step", "Mossy Stair Step")


def _snow_bank(context, coll, line, tops, widths, run, landing, sgn, size, color, seed):
    """A thick felt snow bank along one edge of a stair run: follows each tread, rounds over each
    riser, and droops over the side in rounded tongues. Plain mesh on PG_Snow (not a generator)."""
    import math
    import numpy as np
    nz = Noise(seed)
    n = len(tops)
    s_end = tops[-1][0] + run * (landing - 0.5)
    s0 = -run * 0.5
    ds = min(0.08, run / 8.0)
    ns = max(4, int((s_end - s0) / ds) + 1)
    Wb, Hb = 0.42 * size, 0.2 * size

    def z_at(sv):
        k = max(0, min(n - 1, int(math.floor(sv / run + 0.5))))
        z = tops[k][1]
        r = 0.2 * run
        for kk in (k - 1, k):                 # smooth the step up at the riser between kk and kk+1
            if 0 <= kk < n - 1:
                sr = (kk + 0.5) * run
                if abs(sv - sr) < r:
                    tt = (sv - sr + r) / (2 * r)
                    tt = tt * tt * (3 - 2 * tt)
                    z = tops[kk][1] + (tops[kk + 1][1] - tops[kk][1]) * tt
        return z

    def w_at(sv):
        k = max(0, min(n - 1, int(round(sv / run))))
        return widths[k]

    rows, cols, uvs_v = [], [], []
    col = np.array(to_rgb(color))
    for i in range(ns):
        sv = s0 + (s_end - s0) * i / (ns - 1)
        p, t = line.sample(max(0.0, min(line.length, sv)))
        if sv > line.length:
            p = p + t * (sv - line.length)
        side = Vector((-t.y, t.x, 0.0)) * sgn
        edge = p + side * (w_at(sv) * 0.5)
        edge.z = z_at(sv)
        end = min(1.0, (sv - s0) / 0.45, (s_end - sv) / 0.45)
        end = math.sqrt(max(0.0, end))
        x = abs(((sv / 0.55 + 0.25 * nz.n(sv * 0.8, 3.0, sgn)) % 1.0) * 2.0 - 1.0)
        tongue = math.sqrt(max(0.0, 1.0 - (x / 0.65) ** 2))
        D = (0.1 + 0.32 * tongue) * size
        lump = 1.0 + 0.25 * nz.n(sv * 1.7, 0.0, 5.0)
        prof = [(-Wb * 0.75, -0.03), (-Wb * 0.5, Hb * 0.55 * lump), (-Wb * 0.15, Hb * lump), (Wb * 0.15, Hb * 0.9 * lump),
                (Wb * 0.38, Hb * 0.35 * lump), (Wb * 0.47, -D * 0.45), (Wb * 0.4, -D), (Wb * 0.24, -D * 0.88),
                (Wb * 0.12, -0.06)]
        for o, h in prof:
            q = edge + side * (o * end) + Vector((0.0, 0.0, h * end))
            rows.append((q.x, q.y, q.z))
            cols.append(col * (0.92 + 0.08 * (nz.n(q.x * 4, q.y * 4, q.z * 4) * 0.5 + 0.5)))
    npf = 9
    faces, uvs = [], []
    for i in range(ns - 1):
        u0, u1 = i * ds, (i + 1) * ds
        for j in range(npf - 1):
            a, b = i * npf + j, i * npf + j + 1
            c, d = (i + 1) * npf + j + 1, (i + 1) * npf + j
            faces.append((a, d, c, b) if sgn > 0 else (a, b, c, d))
            v0, v1 = j / (npf - 1), (j + 1) / (npf - 1)
            uvs.extend(((u0, v0), (u1, v0), (u1, v1), (u0, v1)) if sgn > 0 else ((u0, v0), (u0, v1), (u1, v1), (u1, v0)))
    res = MeshResult(verts=np.array(rows), faces=faces, vert_colors=np.clip(np.array(cols), 0, 1),
                     loop_uvs=np.array(uvs, dtype=np.float32), face_mat=np.zeros(len(faces), dtype=np.int32),
                     face_smooth=np.ones(len(faces), dtype=bool), materials=["PG_Snow"],
                     extra_colors={"Glow": np.zeros((len(rows), 3))})
    me = bpy.data.meshes.new("Stair_SnowBank")
    write_mesh(me, res)
    me.materials.append(ensure_material("PG_Snow"))
    obj = bpy.data.objects.new("Stair_SnowBank", me)
    coll.objects.link(obj)
    return obj


class PROCGEN_OT_stair_run(bpy.types.Operator):
    """Lay pressed-clay stone steps along the active curve, climbing from its first point to its last.
Each step is its own generated rock, so any of them can be tweaked or reseeded afterwards"""
    bl_idname = "procgen.stair_run"
    bl_label = "Stair Run Along Curve"
    bl_options = {"REGISTER", "UNDO"}

    preset: StringProperty(name="Step Preset", default="Stair Step")
    seed: IntProperty(name="Seed", default=1, min=0)
    width: FloatProperty(name="Width", default=2.2, min=0.4, max=12.0, description="Across the path (m)")
    run: FloatProperty(name="Tread", default=0.9, min=0.2, max=4.0, description="Step spacing along the path (m)")
    rise: FloatProperty(name="Rise", default=0.32, min=0.0, max=1.5, description="Height of each step (m)")
    height_from: EnumProperty(name="Height From", items=(
        ("RISE", "Rise", "Climb by Rise per step from the curve's first point"),
        ("CURVE", "Curve", "Follow the curve's own height (draw it rising in 3D)")), default="RISE")
    overlap: FloatProperty(name="Overlap", default=0.35, min=0.0, max=0.8,
                           description="How far each slab runs under the next one")
    jitter: FloatProperty(name="Hand-made Wobble", default=0.5, min=0.0, max=1.0,
                          description="Turn, shift and size each step a little")
    side_stones: FloatProperty(name="Side Stones per 10 m", default=4.0, min=0.0, max=20.0)
    markers: EnumProperty(name="Rune Markers", items=(
        ("NONE", "None", ""), ("TOP", "Top", "A pair of rune stones at the top landing"),
        ("BOTH", "Top and Bottom", "Rune stone pairs at both ends")), default="NONE")
    base: EnumProperty(name="Base", items=(
        ("SOLID", "Solid", "Each step reaches down to the start height (free-standing stairs)"),
        ("SLAB", "Slab", "Thin slabs, for laying into a slope")), default="SOLID")
    landing: FloatProperty(name="Top Landing", default=2.0, min=1.0, max=5.0,
                           description="Depth of the top slab, in treads")
    snow_banks: EnumProperty(name="Snow Banks", items=(
        ("AUTO", "Auto", "On for Storm presets"), ("ON", "On", ""), ("OFF", "Off", "")), default="AUTO",
        description="Thick felt snow along both edges of the stairs, drooping over the sides")
    bank_size: FloatProperty(name="Bank Size", default=1.0, min=0.3, max=3.0)
    reverse: BoolProperty(name="Reverse", default=False, description="Climb from the curve's last point instead")

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type == "CURVE"

    def execute(self, context):
        import math
        curve = context.active_object
        chains = _curve_chains(curve, context.evaluated_depsgraph_get())
        if not chains:
            self.report({"ERROR"}, "Curve has no geometry")
            return {"CANCELLED"}
        rng = random.Random(self.seed)
        parent_coll = context.collection or context.scene.collection
        coll = bpy.data.collections.new("StairRun_" + curve.name)
        parent_coll.children.link(coll)
        gen = GENERATORS["ROCK"]
        preset = self.preset if self.preset in gen.PRESETS else "Stair Step"
        base = dict(gen.PRESETS[preset])
        made = 0
        for chain in chains:
            pts = list(reversed(chain)) if self.reverse else chain
            line = _Polyline(pts)
            n = max(1, int(line.length / self.run) + 1)
            z0 = pts[0].z
            prev_top = None
            tops = []
            widths = []
            for k in range(n):
                s = min(line.length, k * self.run)
                p, t = line.sample(s)
                top = (z0 + k * self.rise) if self.height_from == "RISE" else p.z
                drop = self.rise if prev_top is None else max(0.08, abs(top - prev_top))
                prev_top = top
                j = self.jitter
                last = k == n - 1 and n > 2
                w = self.width * (1.0 + j * rng.uniform(-0.08, 0.08)) * (1.12 if last else 1.0)
                depth = self.run * (1.0 + self.overlap) * (1.0 + j * rng.uniform(-0.08, 0.08))
                if last:
                    depth = self.run * self.landing
                thick = drop + 0.3 if self.base == "SLAB" else max(drop, top - z0) + 0.3
                side = Vector((-t.y, t.x, 0.0))
                loc = p + side * (j * rng.uniform(-0.08, 0.08) * self.width) + t * (depth * 0.5 - self.run * 0.5)
                vals = dict(size=w, length=1.0, width=max(0.2, depth / w), height=max(0.1, thick / w))
                obj = new_object(context, "ROCK", preset, seed=self.seed * 1000 + made, location=loc,
                                 name="Stair_Step", collection=coll, values=vals)
                obj.rotation_euler = (0.0, 0.0, math.atan2(t.y, t.x) + math.pi / 2
                                      + j * math.radians(rng.uniform(-4.0, 4.0)))
                zs = [v.co.z for v in obj.data.vertices]
                zs.sort()
                obj.location.z = top - zs[int(len(zs) * 0.985)]     # tread sits at the step height
                tops.append((s, top))
                widths.append(w)
                made += 1
            banks = self.snow_banks == "ON" or (self.snow_banks == "AUTO" and preset.startswith("Storm"))
            if banks:
                for sgn in (-1.0, 1.0):
                    _snow_bank(context, coll, line, tops, widths, self.run, self.landing if n > 2 else 1.0, sgn,
                               self.bank_size, base.get("snow_color", "#e9eef5"), self.seed * 7 + (sgn > 0))
                    made += 1
            # side stones along both edges
            n_side = int(round(line.length / 10.0 * self.side_stones))
            for _ in range(n_side):
                s = rng.uniform(0.0, line.length)
                p, t = line.sample(s)
                k = min(len(tops) - 1, int(round(s / self.run)))
                side = Vector((-t.y, t.x, 0.0)) * rng.choice((-1.0, 1.0))
                sp = p + side * (self.width * 0.5 + rng.uniform(0.1, 0.45))
                sp.z = tops[k][1] - 0.15 if self.base == "SLAB" else z0
                if preset.startswith("Storm"):
                    rk = rng.choice(("Snowy Boulder", "Storm Pebbles", "Storm Pebbles"))
                    size = rng.uniform(0.6, 1.0) if rk == "Snowy Boulder" else rng.uniform(0.4, 0.6)
                    vals = dict(size=size)
                else:
                    rk = rng.choice(("Boulder", "Chunky Clay Boulder", "Rock Cluster", "Pebble"))
                    size = rng.uniform(0.5, 1.1) if rk != "Pebble" else rng.uniform(0.3, 0.5)
                    vals = dict(size=size, color_a=base.get("color_a", "#85817a"),
                                color_b=base.get("color_b", "#5e5b56"))
                r_obj = new_object(context, "ROCK", rk, seed=self.seed * 1000 + made, location=sp,
                                   name="Stair_Stone", collection=coll, values=vals)
                r_obj.rotation_euler = (0.0, 0.0, rng.uniform(0.0, 6.2832))
                made += 1
            # rune stone pairs flanking the landings
            ends = {"NONE": (), "TOP": (n - 1,), "BOTH": (0, n - 1)}[self.markers]
            mk = "Storm Rune Stone" if preset.startswith("Storm") else "Rune Stone"
            for k in ends:
                top_end = k == n - 1 and n > 2
                s = min(line.length, k * self.run)
                p, t = line.sample(s)
                if top_end:      # stand on the landing, just inside its edges
                    p = p + t * (self.run * (self.landing * 0.5 - 0.5))
                for sgn in (-1.0, 1.0):
                    side = Vector((-t.y, t.x, 0.0)) * sgn
                    if top_end:
                        mp = p + side * (self.width * 0.5 - 0.15)
                        mp.z = tops[k][1] - 0.1
                    else:
                        mp = p + side * (self.width * 0.5 + 0.55) - t * (self.run * 0.5)
                        mp.z = z0 - 0.1
                    m_obj = new_object(context, "ROCK", mk, seed=self.seed * 1000 + made, location=mp,
                                       name="Stair_RuneStone", collection=coll)
                    m_obj.rotation_euler = (0.0, 0.0, math.atan2(t.y, t.x) - math.pi / 2
                                            + rng.uniform(-0.15, 0.15))
                    made += 1
        self.report({"INFO"}, "Stair run: %d pieces in collection %s" % (made, coll.name))
        return {"FINISHED"}


classes = (PROCGEN_OT_add, PROCGEN_OT_regenerate, PROCGEN_OT_new_seed, PROCGEN_OT_apply_preset,
           PROCGEN_OT_variants, PROCGEN_OT_freeze, PROCGEN_OT_export_glb, PROCGEN_OT_cliff_run,
           PROCGEN_OT_stair_run)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
