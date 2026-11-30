"""Mushroom generator: stuffed-felt toadstools, clusters, giant mushroom trees
and bracket shelves.

Felt form rules: caps are puffy domes with a rolled-under rim, stems are
stuffed tubes that bend and swell into a bulb at the base, spots are little
felt discs. Gills (radial ridges under the cap) and spots can glow.

Material slots:
  PG_MushCap   cap tops
  PG_MushStem  stems and the skirt ring
  PG_MushGill  cap undersides with gills (glow)
  PG_MushSpot  felt spots on the caps (glow)
  PG_Moss      moss mound under clusters (shared with cliffs and foliage)

Origin: ground plants sit on z = 0. Bracket shelves attach to a surface: their
flat back is at y = 0 and they stick out toward -Y.
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector

from .core import P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, random_unit, icosphere, TAU, perpendicular
from .foliage import _tube, _cushion

KIND = "MUSHROOM"
LABEL = "Mushroom"
MATERIALS = ["PG_MushCap", "PG_MushStem", "PG_MushGill", "PG_MushSpot", "PG_Moss", "PG_MushRim"]
M_CAP, M_STEM, M_GILL, M_SPOT, M_MOSS, M_RIM = range(6)

FORMS = (("SINGLE", "Single", "One toadstool"),
         ("CLUSTER", "Cluster", "Several mushrooms on a moss mound"),
         ("GIANT", "Giant", "Mushroom tree with little ones at its foot"),
         ("BRACKET", "Bracket", "Shelves that attach to a trunk or cliff"))

PARAMS = [
    ("Form", [
        P("form", "Form", "ENUM", "SINGLE", items=FORMS),
        P("count", "Count", "INT", 5, 1, 20, "Mushrooms in a cluster, shelves on a bracket"),
        P("height", "Height", "FLOAT", 0.9, 0.05, 12.0, "Height of the main mushroom (m)"),
        P("size_vary", "Size Variety", "FLOAT", 0.5, 0.0, 0.9, "How much smaller the others get"),
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Mesh density"),
    ]),
    ("Cap", [
        P("cap_radius", "Cap Radius", "FLOAT", 0.55, 0.1, 1.5, "Relative to the height"),
        P("cap_dome", "Dome", "FLOAT", 0.5, 0.1, 1.5, "Cap height relative to its radius"),
        P("cap_puff", "Puff", "FLOAT", 0.55, 0.0, 1.0, "Stuffed, rounded-top cap"),
        P("rim_roll", "Rim Roll", "FLOAT", 0.14, 0.02, 0.4, "Rolled-under edge, relative to the cap radius"),
        P("cap_tilt", "Tilt", "FLOAT", 12.0, 0.0, 60.0, "Random cap tilt (deg)"),
        P("gills", "Gills", "INT", 28, 0, 80, "Radial ridges under the cap"),
        P("gill_depth", "Gill Depth", "FLOAT", 0.18, 0.0, 0.6, "Relative to the rim roll"),
        P("spots", "Spots", "INT", 9, 0, 60, "Felt spots on the cap"),
        P("spot_size", "Spot Size", "FLOAT", 0.12, 0.02, 0.4, "Relative to the cap radius"),
    ]),
    ("Stem", [
        P("stem_radius", "Stem Radius", "FLOAT", 0.12, 0.03, 0.4, "Relative to the height"),
        P("stem_bend", "Bend", "FLOAT", 0.15, 0.0, 0.8, "How much the stem curves"),
        P("bulb", "Bulb", "FLOAT", 0.45, 0.0, 1.5, "Swelling at the base"),
        P("skirt", "Skirt Ring", "BOOL", False, desc="A ring around the stem below the cap"),
        P("stem_folds", "Fabric Folds", "INT", 0, 0, 12, "Twisted fabric folds running up the stem (0 = smooth)"),
        P("fold_depth", "Fold Depth", "FLOAT", 0.25, 0.0, 0.6, "How deep the folds are, relative to the stem"),
        P("stem_twist", "Stem Twist", "FLOAT", 0.6, -2.0, 2.0, "Turns the folds make up the stem"),
        P("mound", "Moss Mound", "FLOAT", 1.0, 0.0, 2.0, "Size of the mound under clusters"),
    ]),
    ("Glow", [
        P("glow", "Glow", "FLOAT", 0.0, 0.0, 1.0, "Gills and spots glow (Glow attribute)"),
        P("glow_color", "Glow Colour", "COLOR", "#9ef0ff"),
    ]),
    ("Color", [
        P("cap_color_a", "Cap A", "COLOR", "#b3412e"),
        P("cap_color_b", "Cap B", "COLOR", "#c86a3a"),
        P("rim_color", "Rim", "COLOR", "#8e2f24"),
        P("stem_color", "Stem", "COLOR", "#e6dcc8"),
        P("gill_color", "Gills", "COLOR", "#d9c9a8"),
        P("spot_color", "Spots", "COLOR", "#f4efe2"),
        P("moss_color", "Moss", "COLOR", "#4f6b2c"),
    ]),
]

_GLOAM = dict(cap_color_a="#4a3488", cap_color_b="#3a3a8a", rim_color="#2f6f6a", rim_roll=0.2,
              stem_color="#cfc6e6", gill_color="#8fe8f0",
              spot_color="#e6fbff", moss_color="#3a2f6a", glow=0.8, glow_color="#8fe8ff")

PRESETS = {
    "Toadstool": {},
    "Toadstool Cluster": dict(form="CLUSTER", count=6, height=0.7),
    "Brown Cluster": dict(form="CLUSTER", count=8, height=0.5, spots=0, cap_color_a="#7a5638",
                          cap_color_b="#a07448", rim_color="#5a3d26", cap_dome=0.7, skirt=False),
    "Glow Mushroom": dict(_GLOAM, height=1.2, skirt=True),
    "Glow Cluster": dict(_GLOAM, form="CLUSTER", count=7, height=0.8),
    "Giant Glow Mushroom": dict(_GLOAM, form="GIANT", height=4.0, cap_radius=0.42, stem_radius=0.1,
                                stem_bend=0.25, bulb=0.9, skirt=False, spots=18, count=6, stem_folds=7,
                                fold_depth=0.3, stem_twist=0.7, stem_color="#b9ae96"),
    "Bracket Shelves": dict(form="BRACKET", count=5, height=1.2, spots=0, gills=40,
                            cap_color_a="#8a6a3a", cap_color_b="#b08a4a", gill_color="#e0d0a8", rim_color="#6a4a2a"),
    "Glow Brackets": dict(_GLOAM, form="BRACKET", count=5, height=1.2, spots=0, gills=40),
}


# ---------------------------------------------------------------------------- geometry helpers

def _basis(axis, ref=None):
    a = axis.normalized()
    if ref is not None:
        u = ref - a * ref.dot(a)
        u = u.normalized() if u.length > 1e-6 else perpendicular(a)
    else:
        u = perpendicular(a)
    return a, u, a.cross(u)


def _revolve(out, glow, center, axis, profile, m, h_mod, col_fn, mat_fn, glow_fn, theta=(0.0, TAU), ref=None):
    """Surface of revolution. profile: list of (rho, h) from the top pole to the bottom pole.
    theta 0 points along `ref` (projected), when given."""
    verts, faces, uvs, cols, mats = out
    A, U, V = _basis(axis, ref)
    full = abs(theta[1] - theta[0] - TAU) < 1e-6
    mj = m if full else m + 1
    base = len(verts)
    nk = len(profile)
    arc = [0.0]
    for k in range(1, nk):
        arc.append(arc[-1] + math.hypot(profile[k][0] - profile[k - 1][0], profile[k][1] - profile[k - 1][1]))
    rings = []
    for k, (rho, h) in enumerate(profile):
        if rho < 1e-3 and full:                     # a pole: one vertex, not a pinched ring
            rings.append([len(verts)] * mj)
            verts.append(tuple(center + A * (h + h_mod(k, 0.0))))
            cols.append(col_fn(k, 0.0))
            glow.append(glow_fn(k, 0.0))
            continue
        ring = []
        for j in range(mj):
            th = theta[0] + (theta[1] - theta[0]) * j / m
            dh = h_mod(k, th)
            pnt = center + A * (h + dh) + (U * math.cos(th) + V * math.sin(th)) * rho
            ring.append(len(verts))
            verts.append(tuple(pnt))
            cols.append(col_fn(k, th))
            glow.append(glow_fn(k, th))
        rings.append(ring)
    rep = max(1, int(round(TAU * max(r for r, _h in profile) / 0.6)))
    for k in range(nk - 1):
        for j in range(m):
            j2 = (j + 1) % mj if full else j + 1
            a, b = rings[k][j], rings[k][j2]
            c, d = rings[k + 1][j2], rings[k + 1][j]
            u0, u1 = j / m * rep, (j + 1) / m * rep
            if a == b:                                  # top pole fan
                faces.append((a, d, c))
                uvs.extend(((u0, arc[k]), (u0, arc[k + 1]), (u1, arc[k + 1])))
            elif c == d:                                # bottom pole fan
                faces.append((a, d, b))
                uvs.extend(((u0, arc[k]), (u0, arc[k + 1]), (u1, arc[k])))
            else:
                faces.append((a, d, c, b))
                uvs.extend(((u0, arc[k]), (u0, arc[k + 1]), (u1, arc[k + 1]), (u1, arc[k])))
            mats.append(mat_fn(k))
    return base, mj


def _mushroom(out, glow, p, rng, nz, origin, height, lean_dir, idx):
    """One mushroom standing at origin (z = 0)."""
    verts, faces, uvs, cols, mats = out
    H = height
    rs = p.stem_radius * H
    R = p.cap_radius * H
    up = Vector((0.0, 0.0, 1.0))
    # --- stem: curved, stuffed, bulb at the base
    n = max(6, int(round(10 * p.detail)))
    bend = p.stem_bend * rng.uniform(0.6, 1.3)
    side = lean_dir if lean_dir.length > 1e-6 else Vector((math.cos(rng.uniform(0, TAU)), math.sin(rng.uniform(0, TAU)), 0.0))
    side.normalize()
    stem_h = H * 0.82
    path, radii = [], []
    ph = rng.uniform(0.0, TAU)
    for i in range(n + 1):
        t = i / n
        q = origin + up * (stem_h * t - 0.03 * H) + side * (bend * H * t * t)
        path.append(q)
        r = rs * (1.0 + p.bulb * math.exp(-t * 5.0)) * (1.0 - 0.2 * t) * (1.0 + 0.06 * math.sin(3.0 * math.pi * t + ph))
        radii.append(r)
    stem_col = to_rgb(p.stem_color) * rng.uniform(0.92, 1.05)
    g0 = len(verts)
    if p.stem_folds > 0 and height > 0.35 * p.height:
        _folded_stem(out, path, radii, max(16, int(round(28 * p.detail))), stem_col, int(p.stem_folds),
                     p.fold_depth, p.stem_twist, rng.uniform(0.0, TAU))
    else:
        _tube(out, path, radii, max(8, int(round(14 * p.detail))), stem_col, M_STEM)
    glow.extend([0.0] * (len(verts) - g0))
    top = path[-1]
    axis = (path[-1] - path[-2]).normalized()
    tilt = math.radians(p.cap_tilt) * rng.uniform(-1.0, 1.0)
    axis = (Matrix.Rotation(tilt, 3, perpendicular(axis)) @ axis).normalized()

    # --- skirt ring
    if p.skirt:
        k = int(n * 0.78)
        c = path[k]
        ax = (path[k + 1] - path[k - 1]).normalized()
        rr = radii[k]
        prof = [(rr * 0.9, 0.02 * H), (rr * 1.6, 0.0), (rr * 2.1, -0.06 * H), (rr * 1.9, -0.08 * H), (rr * 0.95, -0.03 * H)]
        _revolve(out, glow, c, ax, prof, max(12, int(16 * p.detail)),
                 lambda kk, th: 0.012 * H * math.sin(7 * th) * (kk >= 2),
                 lambda kk, th: stem_col * 0.95, lambda kk: M_STEM, lambda kk, th: 0.0)

    # --- cap: puffy dome, rolled rim, gilled underside
    rr = p.rim_roll * R
    Hc = R * p.cap_dome
    q_pow = lerp(1.0, 0.35, p.cap_puff)          # smaller power: fuller, pillowy top
    prof = []
    nd = max(5, int(round(8 * p.detail)))
    for i in range(nd + 1):
        a = (i / nd) * math.pi / 2
        prof.append((max(1e-4, (R - rr) * math.sin(a)), rr + (Hc - rr) * (math.cos(a) ** q_pow)))
    n_dome = len(prof)
    for i in range(1, 7):
        phi = math.pi / 2 - math.pi * i / 6
        prof.append(((R - rr) + rr * math.cos(phi), rr * math.sin(phi)))
    n_rim = len(prof)
    gill_r0 = rs * 1.15
    for i in range(1, 5):
        t = i / 4
        prof.append((lerp(R - rr, gill_r0, t), -rr - 0.15 * rr * math.sin(math.pi * t)))
    prof.append((1e-4, -rr * 0.9))
    gills = int(p.gills)
    gd = p.gill_depth * rr

    def h_mod(k, th):
        lump = 0.04 * R * nz.n(math.cos(th) * 1.5 + idx * 3.1, math.sin(th) * 1.5, k * 0.3)
        if k >= n_rim and gills > 0 and k < len(prof) - 1:
            ridge = (1.0 - abs(math.sin(gills * th / 2.0))) ** 6
            return lump * 0.3 - gd * ridge
        return lump if k < n_dome else lump * 0.5

    cap_a, cap_b = to_rgb(p.cap_color_a), to_rgb(p.cap_color_b)
    tint = rng.random()
    gcol = to_rgb(p.gill_color)
    gl = to_rgb(p.glow_color)

    rimc = to_rgb(p.rim_color)

    def col_fn(k, th):
        if k >= n_rim:
            return gcol
        if k >= n_dome:
            return rimc * (0.9 + 0.15 * (nz.n(math.cos(th) * 3 + idx, math.sin(th) * 3, k * 0.2) * 0.5 + 0.5))
        c = cap_a + (cap_b - cap_a) * clamp(tint + 0.25 * nz.n(math.cos(th) * 2 + idx, math.sin(th) * 2, k * 0.2))
        return c * (0.85 + 0.25 * (1.0 - k / max(1, n_rim)))

    def mat_fn(k):
        if k >= n_rim - 1:
            return M_GILL
        return M_RIM if k >= n_dome - 1 else M_CAP

    _revolve(out, glow, top, axis, prof, max(16, int(round(28 * p.detail))), h_mod, col_fn, mat_fn,
             lambda k, th: p.glow if k >= n_rim else 0.0)

    # --- felt spots on the cap top
    A, U, V = _basis(axis)
    scol = to_rgb(p.spot_color)
    for s in range(int(p.spots)):
        a = math.acos(rng.uniform(0.15, 0.95))          # mostly on the upper dome
        th = rng.uniform(0.0, TAU)
        rho = (R - rr) * math.sin(a)
        h = rr + (Hc - rr) * (math.cos(a) ** q_pow)
        pos = top + A * h + (U * math.cos(th) + V * math.sin(th)) * rho
        nrm = (A * (math.cos(a) * 1.2) + (U * math.cos(th) + V * math.sin(th)) * math.sin(a)).normalized()
        sr = p.spot_size * R * rng.uniform(0.6, 1.3)
        g0 = len(verts)
        _spot(out, pos + nrm * (sr * 0.05), nrm, sr, scol * rng.uniform(0.95, 1.05))
        glow.extend([p.glow * 0.8] * (len(verts) - g0))


def _spot(out, center, normal, radius, col):
    """Little felt disc: flattened puffy lens lying on the surface."""
    verts, faces, uvs, cols, mats = out
    A, U, V = _basis(normal)
    m = 10
    base = len(verts)
    verts.append(tuple(center + A * (radius * 0.28)))
    cols.append(col)
    for j in range(m):
        th = TAU * j / m
        verts.append(tuple(center + (U * math.cos(th) + V * math.sin(th)) * radius + A * (radius * 0.12)))
        cols.append(col)
    for j in range(m):
        verts.append(tuple(center + (U * math.cos(TAU * j / m) + V * math.sin(TAU * j / m)) * (radius * 0.92) - A * (radius * 0.12)))
        cols.append(col * 0.9)
    for j in range(m):
        j2 = (j + 1) % m
        faces.append((base, base + 1 + j, base + 1 + j2))
        uvs.extend(((0.5, 0.5), (0.5 + 0.5 * math.cos(TAU * j / m), 0.5 + 0.5 * math.sin(TAU * j / m)),
                    (0.5 + 0.5 * math.cos(TAU * j2 / m), 0.5 + 0.5 * math.sin(TAU * j2 / m))))
        faces.append((base + 1 + j, base + 1 + m + j, base + 1 + m + j2, base + 1 + j2))
        uvs.extend(((0, 0), (0, 0.1), (0.1, 0.1), (0.1, 0)))
        mats.extend((M_SPOT, M_SPOT))


def _folded_stem(out, path, radii, rn, col, folds, depth, twist_turns, phase0):
    """Stuffed fabric stem with folds that twist up it, flaring at the base like draped cloth."""
    from .tree import _frames
    verts, faces, uvs, cols, mats = out
    frames = _frames(path)
    n = len(path)
    base = len(verts)
    for i in range(n):
        T, N, B = frames[i]
        t = i / (n - 1)
        ph = phase0 + TAU * twist_turns * t
        d = depth * (1.0 + 1.2 * math.exp(-t * 6.0))          # folds deepen at the flared base
        for j in range(rn):
            th = TAU * j / rn
            f = 0.5 + 0.5 * math.sin(folds * th + ph)
            rr = radii[i] * (1.0 - 0.3 * d + d * f ** 1.6)
            verts.append(tuple(path[i] + (N * math.cos(th) + B * math.sin(th)) * rr))
            cols.append(col * (0.78 + 0.27 * f))
    for i in range(n - 1):
        a, b = base + i * rn, base + (i + 1) * rn
        for j in range(rn):
            j2 = (j + 1) % rn
            faces.append((a + j, a + j2, b + j2, b + j))
            mats.append(M_STEM)
            uvs.extend(((j / rn, i / n), ((j + 1) / rn, i / n), ((j + 1) / rn, (i + 1) / n), (j / rn, (i + 1) / n)))
    tip = len(verts)
    verts.append(tuple(path[-1]))
    cols.append(col)
    last = base + (n - 1) * rn
    for j in range(rn):
        faces.append((last + j, last + (j + 1) % rn, tip))
        mats.append(M_STEM)
        uvs.extend(((0, 1), (0, 1), (0, 1)))


def _bracket(out, glow, p, rng, nz):
    """Half-disc shelves stacked on a flat back (y = 0), sticking out toward -Y."""
    H = p.height
    cap_a, cap_b = to_rgb(p.cap_color_a), to_rgb(p.cap_color_b)
    gcol = to_rgb(p.gill_color)
    for s in range(int(p.count)):
        t = (s + rng.uniform(0.2, 0.8)) / max(1, int(p.count))
        R = H * 0.35 * rng.uniform(1.0 - p.size_vary * 0.7, 1.0) * (1.15 - 0.4 * t)
        c = Vector((rng.uniform(-0.25, 0.25) * H, 0.0, H * t))
        rr = p.rim_roll * R
        Hc = R * p.cap_dome * 0.45
        prof = []
        for i in range(7):
            a = (i / 6) * math.pi / 2
            prof.append((max(1e-4, (R - rr) * math.sin(a)), rr + (Hc - rr) * math.cos(a) ** 0.5))
        n_rim0 = len(prof)
        for i in range(1, 7):
            phi = math.pi / 2 - math.pi * i / 6
            prof.append(((R - rr) + rr * math.cos(phi), rr * math.sin(phi)))
        n_rim = len(prof)
        for i in range(1, 4):
            prof.append((lerp(R - rr, 0.02, i / 3), -rr * 0.8))
        gills = int(p.gills)
        tint = rng.random()

        def h_mod(k, th, gills=gills, rr=rr, n_rim=n_rim, s=s):
            ridge = (1.0 - abs(math.sin(gills * th / 2.0))) ** 6 if (gills and k >= n_rim) else 0.0
            return 0.03 * R * nz.n(math.cos(th) * 2 + s, math.sin(th) * 2, k * 0.3) - p.gill_depth * rr * ridge

        def col_fn(k, th, tint=tint, n_rim=n_rim, n_rim0=n_rim0):
            if k >= n_rim:
                return gcol
            if k >= n_rim0:
                return to_rgb(p.rim_color)
            band = 0.5 + 0.5 * math.sin(k * 1.7)          # concentric growth bands
            return (cap_a + (cap_b - cap_a) * clamp(tint * 0.5 + band * 0.5)) * (0.85 + 0.2 * k / n_rim)

        # shelves: nearly horizontal discs, half sticking out of the surface (-Y)
        axis = Vector((0.0, -0.25, 1.0)).normalized()
        _revolve(out, glow, c, axis, prof, max(12, int(18 * p.detail)), h_mod, col_fn,
                 lambda k, n_rim=n_rim, n_rim0=n_rim0: M_GILL if k >= n_rim - 1 else (M_RIM if k >= n_rim0 - 1 else M_CAP),
                 lambda k, th, n_rim=n_rim: p.glow if k >= n_rim else 0.0,
                 theta=(-math.pi / 2, math.pi / 2), ref=Vector((0.0, -1.0, 0.0)))


def generate(p):
    rng = random.Random(int(p.seed))
    nz = Noise(p.seed + 21)
    out = ([], [], [], [], [])
    glow = []
    verts = out[0]
    H = p.height
    if p.form == "BRACKET":
        _bracket(out, glow, p, rng, nz)
    else:
        if p.form in ("CLUSTER", "GIANT") and p.mound > 0:
            mr = H * (0.55 if p.form == "CLUSTER" else 0.35) * p.mound
            mc = to_rgb(p.moss_color)
            g0 = len(verts)
            _cushion(out, Vector((0.0, 0.0, 0.0)), mr, mr * 0.35, 0.3, nz, 1.0, 2,
                     lambda v: mc * (0.85 + 0.25 * (nz.n(v.x * 3, v.y * 3, v.z * 3) * 0.5 + 0.5)), M_MOSS)
            glow.extend([0.0] * (len(verts) - g0))
        _mushroom(out, glow, p, rng, nz, Vector((0.0, 0.0, 0.0)), H, Vector((0.0, 0.0, 0.0)), 0)
        if p.form in ("CLUSTER", "GIANT"):
            n = int(p.count) - 1
            ga = rng.uniform(0.0, TAU)
            for i in range(n):
                a = ga + i * 2.39996 + rng.uniform(-0.3, 0.3)
                if p.form == "GIANT":
                    h = H * rng.uniform(0.12, 0.25)
                    dist = H * p.stem_radius * 2.2 + h * rng.uniform(0.2, 0.6)
                else:
                    h = H * rng.uniform(1.0 - p.size_vary, 0.85)
                    dist = H * p.cap_radius * rng.uniform(0.5, 1.0) * (0.6 + 0.4 * (i % 3))
                pos = Vector((math.cos(a) * dist, math.sin(a) * dist, 0.0))
                if p.form == "CLUSTER" and p.mound > 0:
                    mr = H * 0.55 * p.mound
                    pos.z = max(0.0, mr * 0.35 * (1.0 - (dist / mr) ** 2)) * 0.8
                _mushroom(out, glow, p, rng, nz, pos, h, Vector((math.cos(a), math.sin(a), 0.0)), i + 1)
    verts, faces, uvs, cols, mats = out
    V = np.array(verts, dtype=float)
    gl = to_rgb(p.glow_color)
    G = np.array(glow, dtype=float)[:, None] * gl[None, :]
    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(np.array(cols, dtype=float), 0.0, 1.0),
        extra_colors={"Glow": np.clip(G, 0.0, 1.0)},
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(mats, dtype=np.int32),
        face_smooth=np.ones(len(faces), dtype=bool),
        materials=MATERIALS,
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in faces))),
    )
