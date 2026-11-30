"""Crystal generator: clusters of pointed prisms on a clay or moss base.

Two materials, two forms (see the form rules):
  FELT   stuffed felt crystals: every facet bulges and the edges pinch in like
         seams; the tip is rounded.
  RESIN  cast resin crystals: flat facets with crisp edges (marked sharp), the
         one place crisp edges belong.

Material slots:
  PG_Crystal  the crystals (glow via the Glow attribute)
  PG_Rock     clay base (shared with rocks)
  PG_Moss     moss base (shared with cliffs and foliage)

Origin: centre of the base at ground level.
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector

from .core import P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, random_unit, icosphere, TAU, perpendicular
from .foliage import _cushion

KIND = "CRYSTAL"
LABEL = "Crystal"
MATERIALS = ["PG_Crystal", "PG_Rock", "PG_Moss", "PG_Leaves"]
M_CRYSTAL, M_ROCK, M_MOSS, M_BALL = range(4)

STYLES = (("FELT", "Felt", "Stuffed felt: bulging facets, pinched seams, rounded tip"),
          ("RESIN", "Resin", "Cast resin: flat facets with crisp edges"))
BASES = (("ROCK", "Clay Rock", "Lumpy clay base"),
         ("MOSS", "Moss", "Moss cushion base"),
         ("NONE", "None", "Crystals only"))

PARAMS = [
    ("Cluster", [
        P("crystals", "Crystals", "INT", 7, 1, 30, "Number of crystals"),
        P("height", "Height", "FLOAT", 2.2, 0.1, 12.0, "Length of the main crystal (m)"),
        P("thickness", "Thickness", "FLOAT", 0.14, 0.05, 0.6, "Radius relative to length"),
        P("spread", "Spread", "FLOAT", 35.0, 0.0, 80.0, "How far crystals lean out (deg)"),
        P("size_vary", "Size Variety", "FLOAT", 0.42, 0.0, 0.9, "How much smaller the side crystals are"),
        P("sides", "Sides", "INT", 6, 3, 10, "Facets around each crystal"),
        P("tip", "Tip Length", "FLOAT", 0.28, 0.05, 0.8, "Point length relative to the crystal"),
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Mesh density"),
    ]),
    ("Material", [
        P("style", "Style", "ENUM", "FELT", items=STYLES),
        P("puff", "Puff", "FLOAT", 0.14, 0.0, 0.5, "Felt: how much each facet bulges"),
    ]),
    ("Base", [
        P("base", "Base", "ENUM", "ROCK", items=BASES),
        P("base_size", "Base Size", "FLOAT", 1.0, 0.2, 3.0, "Relative to the cluster"),
        P("base_balls", "Base Balls", "INT", 10, 0, 40, "Felt balls (felt style) or moss tufts (resin) ringing the crystals"),
    ]),
    ("Glow", [
        P("glow", "Glow", "FLOAT", 0.6, 0.0, 1.0, "Crystals glow (Glow attribute)"),
        P("glow_color", "Glow Colour", "COLOR", "#a98cff"),
    ]),
    ("Color", [
        P("color_a", "Crystal A", "COLOR", "#6a4fd8"),
        P("color_b", "Crystal B", "COLOR", "#3fc8c0"),
        P("base_color", "Base", "COLOR", "#3a3456"),
        P("moss_color", "Moss", "COLOR", "#3a2f6a"),
    ]),
]

PRESETS = {
    "Gloam Crystals": {},
    "Teal Crystals": dict(color_a="#2fa8a8", color_b="#7fe0d0", glow_color="#7ff0e0", base="MOSS"),
    "Resin Shards": dict(style="RESIN", crystals=9, thickness=0.16, tip=0.35, spread=45.0),
    "Crystal Spire": dict(crystals=3, height=4.5, thickness=0.18, spread=18.0, size_vary=0.75, base_size=0.8),
    "Storm Crystal": dict(crystals=4, height=3.2, thickness=0.15, spread=20.0, sides=5, tip=0.4,
                          color_a="#9fc4ff", color_b="#e6f2ff", glow_color="#cfe6ff", base_color="#565d6a"),
    "Ember Crystals": dict(color_a="#d8572a", color_b="#ffb040", glow_color="#ff9a40", base_color="#2e2423",
                           style="RESIN"),
}


def _crystal(out, glow, p, center, axis, L, r, col, gl_amt, spin):
    verts, faces, uvs, cols, mats = out
    A = axis.normalized()
    U = perpendicular(A)
    U = Matrix.Rotation(spin, 3, A) @ U
    V = A.cross(U)
    sides = int(p.sides)
    felt = p.style == "FELT"
    spp = max(2, int(round((4 if felt else 1) * p.detail))) if felt else 1
    m = sides * spp
    body = L * (1.0 - p.tip)
    nb = max(2, int(round(4 * p.detail))) if felt else 1
    rings = []
    for i in range(nb + 1):                         # straight body, slight taper
        s = body * i / nb
        rings.append((s, r * (1.0 - 0.12 * s / max(L, 1e-6))))
    nt = 4 if felt else 1
    for i in range(1, nt + 1):                      # the point
        t = i / nt
        s = body + (L - body) * t
        rr = r * 0.88 * (1.0 - t)
        if felt:
            rr = r * 0.88 * math.cos(t * math.pi / 2) ** 0.9 * (1.0 - 0.15 * t)
        rings.append((s, max(rr, 1e-4)))
    base = len(verts)
    sec = TAU / sides
    for k, (s, rr) in enumerate(rings):
        for j in range(m):
            th = TAU * j / m
            local = (th % sec) - sec * 0.5
            rp = rr * math.cos(sec * 0.5) / math.cos(local)          # exact polygon
            if felt:
                frac = (th % sec) / sec
                rp = rr * math.cos(sec * 0.5) * (1.0 + p.puff * math.sin(math.pi * frac) ** 0.8)
            pnt = center + A * s + (U * math.cos(th) + V * math.sin(th)) * rp
            verts.append(tuple(pnt))
            cols.append(col * (0.8 + 0.35 * s / max(L, 1e-6)))
            glow.append(gl_amt * (0.45 + 0.55 * s / max(L, 1e-6)))
    tip = len(verts)
    verts.append(tuple(center + A * (L + (r * 0.12 if felt else 0.0))))
    cols.append(col * 1.15)
    glow.append(gl_amt)
    bot = len(verts)
    verts.append(tuple(center - A * (r * 0.2)))
    cols.append(col * 0.7)
    glow.append(gl_amt * 0.3)
    nr = len(rings)
    for k in range(nr - 1):
        for j in range(m):
            j2 = (j + 1) % m
            a, b = base + k * m + j, base + k * m + j2
            c, d = base + (k + 1) * m + j2, base + (k + 1) * m + j
            faces.append((a, b, c, d))
            mats.append(M_CRYSTAL)
            uvs.extend(((j / m, rings[k][0]), ((j + 1) / m, rings[k][0]), ((j + 1) / m, rings[k + 1][0]), (j / m, rings[k + 1][0])))
    last = base + (nr - 1) * m
    for j in range(m):
        j2 = (j + 1) % m
        faces.append((last + j, last + j2, tip))
        mats.append(M_CRYSTAL)
        uvs.extend(((j / m, L), ((j + 1) / m, L), ((j + 0.5) / m, L + 0.1)))
        faces.append((base + j2, base + j, bot))
        mats.append(M_CRYSTAL)
        uvs.extend(((0, 0), (0, 0), (0, 0)))


def generate(p):
    rng = random.Random(int(p.seed))
    nz = Noise(p.seed + 5)
    out = ([], [], [], [], [])
    glow = []
    verts = out[0]
    H = p.height
    up = Vector((0.0, 0.0, 1.0))
    br = H * 0.42 * p.base_size

    # --- base
    if p.base == "MOSS":
        mc = to_rgb(p.moss_color)
        g0 = len(verts)
        _cushion(out, Vector((0.0, 0.0, 0.0)), br, br * 0.4, 0.3, nz, 2.0, 2,
                 lambda v: mc * (0.85 + 0.25 * (nz.n(v.x * 3, v.y * 3, v.z * 3) * 0.5 + 0.5)), M_MOSS)
        glow.extend([0.0] * (len(verts) - g0))
        top_z = br * 0.3
    elif p.base == "ROCK":
        bc = to_rgb(p.base_color)
        bv, bf = icosphere(2 if p.detail < 1.5 else 3)
        b0 = len(verts)
        for x, y, z in bv:
            # clay lump: flattened, gently pressed, never crisp
            rr = 1.0 + 0.18 * nz.fbm(x * 1.3, y * 1.3, z * 1.3, 3) - 0.12 * max(0.0, nz.n(x * 0.9 + 9, y * 0.9, z * 0.9))
            zz = z * 0.45 if z > 0 else z * 0.12
            verts.append((x * br * rr, y * br * rr, (zz * rr + 0.05) * br))
            out[3].append(bc * (0.85 + 0.25 * (nz.n(x * 3, y * 3, z * 3 + 4) * 0.5 + 0.5)))
            glow.append(0.0)
        for t0, t1, t2 in bf:
            out[1].append((b0 + t0, b0 + t1, b0 + t2))
            out[4].append(M_ROCK)
            for t in (t0, t1, t2):
                out[2].append((bv[t][0] * br, bv[t][1] * br))
        top_z = br * 0.35
    else:
        top_z = 0.0

    # --- crystals
    ca, cb = to_rgb(p.color_a), to_rgb(p.color_b)
    n = int(p.crystals)
    ga = rng.uniform(0.0, TAU)
    for i in range(n):
        if i == 0:
            L = H
            pos = Vector((0.0, 0.0, top_z * 0.6))
            tilt = math.radians(p.spread) * 0.15 * rng.uniform(-1, 1)
            out_dir = Vector((1.0, 0.0, 0.0))
        else:
            L = H * rng.uniform(1.0 - p.size_vary, 1.0 - p.size_vary * 0.35)
            a = ga + i * 2.39996 + rng.uniform(-0.3, 0.3)
            d = br * rng.uniform(0.38, 0.85) if p.base != "NONE" else H * p.thickness * rng.uniform(1.4, 2.4)
            out_dir = Vector((math.cos(a), math.sin(a), 0.0))
            pos = out_dir * d + Vector((0.0, 0.0, top_z * (0.3 + 0.4 * rng.random())))
            tilt = math.radians(p.spread) * rng.uniform(0.6, 1.25) * (0.5 + 0.5 * min(1.0, d / max(br, 1e-6)))
        axis = (Matrix.Rotation(tilt, 3, out_dir.cross(up).normalized() if out_dir.cross(up).length > 1e-6 else Vector((1, 0, 0))) @ up)
        axis = (axis + up * 0.0).normalized()
        if axis.z < 0:
            axis.z = -axis.z
        r = L * p.thickness * rng.uniform(0.85, 1.1) * (1.0 if i == 0 else 1.1)
        col = (ca + (cb - ca) * clamp(rng.random() * 0.8 + 0.1 * i / max(1, n))) * rng.uniform(0.92, 1.06)
        _crystal(out, glow, p, pos - axis * (r * 0.6), axis, L, r, col, p.glow, rng.uniform(0.0, TAU))

    # --- ring of felt balls (felt) or shaggy moss tufts (resin) round the crystals' feet
    if p.base_balls > 0:
        from .cliff import _ball
        mcol = to_rgb(p.moss_color)
        ring_r = br * 0.62 if p.base != "NONE" else H * p.thickness * 2.0
        for k in range(int(p.base_balls)):
            a = ga + TAU * k / int(p.base_balls) + rng.uniform(-0.25, 0.25)
            rr = ring_r * rng.uniform(0.75, 1.1)
            bsz = H * 0.075 * rng.uniform(0.7, 1.25)
            c = Vector((math.cos(a) * rr, math.sin(a) * rr, top_z * 0.75 + bsz * 0.3))
            if p.style == "FELT":
                col = (ca + (cb - ca) * rng.random()) * rng.uniform(0.55, 0.75)
                lumps = 0.12
            else:
                col = mcol * rng.uniform(0.85, 1.15)
                lumps = 0.35
            g0 = len(verts)
            rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
            _ball(out, c, bsz, rot, lumps, nz, 40.0 + k * 2.3, 1, col, M_BALL)
            glow.extend([0.0] * (len(verts) - g0))

    verts, faces, uvs, cols, mats = out
    V = np.array(verts, dtype=float)
    gl = to_rgb(p.glow_color)
    G = np.array(glow, dtype=float)[:, None] * gl[None, :]
    resin = p.style == "RESIN"
    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(np.array(cols, dtype=float), 0.0, 1.0),
        extra_colors={"Glow": np.clip(G, 0.0, 1.0)},
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(mats, dtype=np.int32),
        face_smooth=np.ones(len(faces), dtype=bool),
        sharp_angle=math.radians(25.0) if resin else None,
        materials=MATERIALS,
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in faces))),
    )
