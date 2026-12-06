"""Shared building blocks for the generators.

Nothing here touches bpy except `write_mesh` and `ensure_material`, so the
generator math stays easy to read and to port to an engine later.
Coordinates are Blender's: Z up, metres.
"""

import math
import random
from dataclasses import dataclass, field

import numpy as np
from mathutils import Vector, noise as _noise

NOISE_BASIS = "PERLIN_NEW"
TAU = math.tau


# --------------------------------------------------------------------------
# Parameters (one definition drives the Blender UI, presets and generators)
# --------------------------------------------------------------------------

@dataclass
class P:
    key: str
    label: str
    kind: str            # INT FLOAT BOOL COLOR ENUM
    default: object
    min: float = 0.0
    max: float = 1.0
    desc: str = ""
    items: tuple = ()    # for ENUM: ((id, label, desc), ...)


class Params:
    """Plain attribute bag handed to generators."""

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def get(self, key, default=None):
        return self.__dict__.get(key, default)


def defaults(param_groups):
    out = {"seed": 1}
    for _group, items in param_groups:
        for p in items:
            out[p.key] = p.default
    return out


# --------------------------------------------------------------------------
# Seeded noise. mathutils noise has fixed tables, so the seed picks an offset.
# --------------------------------------------------------------------------

class Noise:
    def __init__(self, seed):
        r = random.Random(int(seed) * 7919 + 104729)
        self.o = Vector((r.uniform(-900, 900), r.uniform(-900, 900), r.uniform(-900, 900)))

    def n(self, x, y, z):
        """Roughly -1..1 (raw Perlin peaks near +-0.85, scaled up a little)."""
        return 1.2 * _noise.noise(Vector((x, y, z)) + self.o, noise_basis=NOISE_BASIS)

    def vec(self, x, y, z):
        return 1.2 * _noise.noise_vector(Vector((x, y, z)) + self.o, noise_basis=NOISE_BASIS)

    def fbm(self, x, y, z, octaves=4, lac=2.03, gain=0.5):
        amp, f, tot, norm = 1.0, 1.0, 0.0, 0.0
        for _ in range(octaves):
            tot += amp * self.n(x * f, y * f, z * f)
            norm += amp
            amp *= gain
            f *= lac
        return tot / norm * 1.4

    def ridged(self, x, y, z, octaves=3, lac=2.1, gain=0.5):
        """0..1, sharp crests along noise zero crossings."""
        amp, f, tot, norm = 1.0, 1.0, 0.0, 0.0
        for _ in range(octaves):
            v = 1.0 - abs(self.n(x * f, y * f, z * f))
            tot += amp * v * v
            norm += amp
            amp *= gain
            f *= lac
        return tot / norm


# --------------------------------------------------------------------------
# Small math helpers
# --------------------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smoothstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def np_smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def to_rgb(c):
    """Accepts '#rrggbb' or an (r, g, b) sequence (sRGB 0..1)."""
    if isinstance(c, str):
        c = c.lstrip("#")
        return np.array([int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])
    return np.array(list(c)[:3], dtype=float)


def srgb_to_linear(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def random_unit(rng):
    z = rng.uniform(-1.0, 1.0)
    a = rng.uniform(0.0, TAU)
    s = math.sqrt(1.0 - z * z)
    return Vector((s * math.cos(a), s * math.sin(a), z))


def perpendicular(v):
    a = Vector((1, 0, 0)) if abs(v.x) < 0.9 else Vector((0, 1, 0))
    return (a - v * a.dot(v)).normalized()


# --------------------------------------------------------------------------
# Geometry helpers
# --------------------------------------------------------------------------

_ICO_CACHE = {}


def icosphere(subdiv):
    """Unit icosphere as (verts ndarray (N,3), tris ndarray (F,3)), outward winding."""
    if subdiv in _ICO_CACHE:
        v, f = _ICO_CACHE[subdiv]
        return v.copy(), f.copy()
    t = (1.0 + 5 ** 0.5) / 2.0
    verts = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
             (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    verts = [tuple(np.array(v) / np.linalg.norm(v)) for v in verts]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
             (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
             (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(subdiv):
        cache = {}

        def mid(a, b):
            key = (a, b) if a < b else (b, a)
            if key not in cache:
                m = (np.array(verts[a]) + np.array(verts[b])) * 0.5
                verts.append(tuple(m / np.linalg.norm(m)))
                cache[key] = len(verts) - 1
            return cache[key]

        nf = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nf
    v = np.array(verts, dtype=float)
    f = np.array(faces, dtype=np.int64)
    # make every face wind outward
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    flip = (fn * v[f].mean(axis=1)).sum(axis=1) < 0
    f[flip] = f[flip][:, ::-1]
    _ICO_CACHE[subdiv] = (v, f)
    return v.copy(), f.copy()


def vertex_normals(verts, tris):
    v0, v1, v2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(verts)
    for k in range(3):
        np.add.at(vn, tris[:, k], fn)
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    return vn / np.maximum(ln, 1e-12)


def tri_edges(tris):
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e.sort(axis=1)
    return np.unique(e, axis=0)


def neighbor_average(values, edges, n):
    """Average of each vertex's neighbours (values: (N,) or (N,k))."""
    acc = np.zeros_like(values, dtype=float)
    cnt = np.zeros(n)
    np.add.at(acc, edges[:, 0], values[edges[:, 1]])
    np.add.at(acc, edges[:, 1], values[edges[:, 0]])
    np.add.at(cnt, edges[:, 0], 1)
    np.add.at(cnt, edges[:, 1], 1)
    cnt = np.maximum(cnt, 1)
    return acc / (cnt[:, None] if values.ndim > 1 else cnt)


def box_uvs(verts, tris, scale=1.0):
    """Per-corner cube-projection UVs, (F*3, 2)."""
    v = verts[tris]                                     # (F,3,3)
    fn = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    axis = np.argmax(np.abs(fn), axis=1)
    uv = np.empty((len(tris), 3, 2))
    for ax, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):
        m = axis == ax
        uv[m, :, 0] = v[m][:, :, a]
        uv[m, :, 1] = v[m][:, :, b]
    return (uv * scale).reshape(-1, 2)


# --------------------------------------------------------------------------
# Mesh result + Blender writer
# --------------------------------------------------------------------------

@dataclass
class MeshResult:
    verts: object                      # (N,3)
    faces: object                      # list of index tuples or (F,k) ndarray
    vert_colors: object = None         # (N,3) sRGB 0..1
    loop_uvs: object = None            # (L,2) in face-corner order
    face_mat: object = None            # (F,)
    face_smooth: object = None         # (F,) bool
    sharp_angle: float = None          # radians; marks sharp edges above this
    materials: list = field(default_factory=list)   # names, by material index
    stats: dict = field(default_factory=dict)
    sockets: list = field(default_factory=list)     # (name, (x,y,z)) attachment points
    extra_colors: dict = field(default_factory=dict) # name -> (N,3) extra colour attributes


def write_mesh(me, res):
    """Replace a bpy Mesh's geometry with a MeshResult (keeps material slots)."""
    import bpy  # noqa: F401  (only needed when running inside Blender)

    me.clear_geometry()
    verts = np.asarray(res.verts, dtype=np.float32).reshape(-1, 3)
    if isinstance(res.faces, np.ndarray):
        faces = res.faces
        counts = np.full(len(faces), faces.shape[1], dtype=np.int32)
        loop_verts = faces.reshape(-1).astype(np.int32)
    else:
        counts = np.fromiter((len(f) for f in res.faces), dtype=np.int32, count=len(res.faces))
        loop_verts = np.fromiter((i for f in res.faces for i in f), dtype=np.int32,
                                 count=int(counts.sum()))
    nf = len(counts)
    starts = np.zeros(nf, dtype=np.int32)
    if nf:
        starts[1:] = np.cumsum(counts)[:-1]

    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(len(loop_verts))
    me.loops.foreach_set("vertex_index", loop_verts)
    me.polygons.add(nf)
    me.polygons.foreach_set("loop_start", starts)
    try:
        me.polygons.foreach_set("loop_total", counts)
    except (AttributeError, TypeError, RuntimeError):
        pass  # read-only in newer Blender, derived from loop_start
    me.update(calc_edges=True)

    if res.face_mat is not None:
        me.polygons.foreach_set("material_index", np.asarray(res.face_mat, dtype=np.int32))
    smooth = (np.ones(nf, dtype=bool) if res.face_smooth is None
              else np.asarray(res.face_smooth, dtype=bool))
    me.polygons.foreach_set("use_smooth", smooth)

    if res.loop_uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.asarray(res.loop_uvs, dtype=np.float32).ravel())

    if res.vert_colors is not None:
        lin = srgb_to_linear(np.asarray(res.vert_colors, dtype=float))
        rgba = np.ones((len(loop_verts), 4), dtype=np.float32)
        rgba[:, :3] = lin[loop_verts]
        ca = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        ca.data.foreach_set("color", rgba.ravel())
        me.color_attributes.active_color = ca
        try:
            me.color_attributes.render_color_index = me.color_attributes.active_color_index
        except AttributeError:
            pass

    for cname, ccols in res.extra_colors.items():
        lin = srgb_to_linear(np.asarray(ccols, dtype=float))
        rgba = np.ones((len(loop_verts), 4), dtype=np.float32)
        rgba[:, :3] = lin[loop_verts]
        attr = me.color_attributes.new(name=cname, type="BYTE_COLOR", domain="CORNER")
        attr.data.foreach_set("color", rgba.ravel())
    if res.vert_colors is not None:
        me.color_attributes.active_color = me.color_attributes["Col"]

    if res.sharp_angle is not None:
        me.set_sharp_from_angle(angle=res.sharp_angle)
    me.update()


MATERIAL_LOOKS = {
    # name: (roughness, specular-ish, subsurface weight)
    "PG_Rock": (0.92, 0.3, 0.0),
    "PG_Bark": (0.95, 0.2, 0.0),
    "PG_Leaves": (0.75, 0.35, 0.15),
    "PG_Bead": (0.25, 0.6, 0.0),
    "PG_Card": (0.85, 0.2, 0.0),
    "PG_PillarFelt": (0.95, 0.25, 0.15),
    "PG_PillarCrystal": (0.15, 0.6, 0.1),
    "PG_PillarDetail": (0.85, 0.3, 0.1),
    "PG_PillarGlow": (0.85, 0.3, 0.2),
    "PG_FXFelt": (0.95, 0.25, 0.2),
    "PG_FXThread": (0.9, 0.25, 0.1),
    "PG_FXGlow": (0.8, 0.3, 0.2),
    "PG_FXBead": (0.05, 0.6, 0.0),
    "PG_FXDebris": (0.8, 0.3, 0.0),
    "PG_FXGround": (0.95, 0.2, 0.0),
    "PG_Foil": (0.35, 0.8, 0.0),
    "PG_Lava": (0.25, 0.5, 0.2),
    "PG_Water": (0.05, 0.6, 0.0),
    "PG_Clay": (0.9, 0.25, 0.05),
    "PG_Wood": (0.8, 0.25, 0.0),
    "PG_Thread": (0.9, 0.2, 0.1),
    "PG_Felt": (0.92, 0.25, 0.15),
    "PG_Shell": (0.6, 0.35, 0.05),
    "PG_Petal": (0.8, 0.3, 0.15),
    "PG_Paper": (0.7, 0.25, 0.1),
    "PG_RockGroove": (0.8, 0.3, 0.0),
    "PG_Moss": (0.95, 0.2, 0.05),
    "PG_Vine": (0.85, 0.3, 0.05),
    "PG_Patch": (0.95, 0.2, 0.0),
    "PG_Frond": (0.85, 0.3, 0.1),
    "PG_Rug": (0.95, 0.2, 0.05),
    "PG_RugAccent": (0.95, 0.2, 0.05),
    "PG_RugEdge": (0.9, 0.25, 0.05),
    "PG_RugBase": (0.95, 0.2, 0.0),
    "PG_MushCap": (0.9, 0.25, 0.1),
    "PG_MushStem": (0.9, 0.25, 0.15),
    "PG_MushGill": (0.9, 0.25, 0.1),
    "PG_MushSpot": (0.9, 0.25, 0.1),
    "PG_Crystal": (0.35, 0.5, 0.2),
    "PG_GeodeShell": (0.95, 0.2, 0.0),
    "PG_GeodeBand": (0.9, 0.25, 0.05),
    "PG_GeodeCavity": (0.95, 0.2, 0.0),
    "PG_GeodeBead": (0.8, 0.3, 0.1),
    "PG_Wire": (0.35, 0.6, 0.0),
    "PG_MushRim": (0.9, 0.25, 0.1),
    "PG_Snow": (0.9, 0.25, 0.1),
    "PG_Conifer": (0.9, 0.25, 0.1),
}
EMISSIVE = {"PG_RockGroove": 3.0, "PG_Rock": 3.0, "PG_MushGill": 5.0, "PG_MushSpot": 5.0,
            "PG_Crystal": 4.0, "PG_GeodeBead": 3.0, "PG_Paper": 3.0,
            "PG_Lava": 1.6, "PG_FXFelt": 1.1, "PG_FXThread": 1.4, "PG_FXGlow": 2.2, "PG_FXBead": 1.0,
            "PG_FXDebris": 1.4, "PG_FXGround": 1.0, "PG_PillarCrystal": 3.0, "PG_PillarGlow": 2.0}   # driven by the "Glow" attribute (zero unless set)


def ensure_material(name):
    import bpy
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    vc.location = (bsdf.location.x - 300, bsdf.location.y)
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    rough, spec, sss = MATERIAL_LOOKS.get(name, (0.9, 0.3, 0.0))
    bsdf.inputs["Roughness"].default_value = rough
    for key in ("Specular IOR Level", "Specular"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = spec
            break
    if sss and "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = sss
    if name in EMISSIVE and "Emission Color" in bsdf.inputs:
        # preview only: seams glow from the "Glow" attribute (swap in your own material)
        gl = nt.nodes.new("ShaderNodeVertexColor")
        gl.layer_name = "Glow"
        gl.location = (bsdf.location.x - 300, bsdf.location.y - 220)
        nt.links.new(gl.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = EMISSIVE[name]
    # vertex colour also drives the viewport solid colour a little
    mat.diffuse_color = (0.5, 0.5, 0.5, 1.0)
    return mat
