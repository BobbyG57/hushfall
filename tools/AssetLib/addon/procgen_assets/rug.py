"""Ground mat generator: felt border rugs and mats that separate the path from
the normal ground.

Each mat is one or more stacked felt slabs with an irregular, blobby outline.
Every slab has a rolled, raised border (UVs run along it, for stitch
textures), a flat top that can carry raised overlay patches, and a flat
underside. Lower layers stick out a little past the one above.

Material slots (for the texture session):
  PG_Rug        top surface of the top layer
  PG_RugAccent  raised overlay patches on the top
  PG_RugEdge    rolled border of every layer (u along the border, v around the roll)
  PG_RugBase    lower layers and all undersides
  PG_Leaves     yarn lumps (shared with tree foliage)
  PG_Patch      burlap patches (shared with cliff patches)

Origin: centre of the mat at ground level; the mat lies on z = 0.
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector, geometry

from .core import P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, random_unit, TAU
from .cliff import _ball

KIND = "RUG"
LABEL = "Ground Mat"
MATERIALS = ["PG_Rug", "PG_RugAccent", "PG_RugEdge", "PG_RugBase", "PG_Leaves", "PG_Patch"]
M_TOP, M_ACCENT, M_EDGE, M_BASE, M_LUMP, M_BURLAP = range(6)

SHAPES = (("STRIP", "Straight Strip", "Long border strip along X"),
          ("CURVE", "Curved Strip", "Border strip bent along an arc"),
          ("BLOB", "Blob", "Round blobby mat"),
          ("PATCH", "Patch", "Short, wide flat patch"))

PARAMS = [
    ("Shape", [
        P("shape", "Shape", "ENUM", "STRIP", items=SHAPES),
        P("length", "Length", "FLOAT", 4.0, 0.3, 30.0, "Along the strip (m); ignored for Blob"),
        P("width", "Width", "FLOAT", 1.2, 0.2, 10.0, "Across the strip (m)"),
        P("bend", "Bend", "FLOAT", 70.0, -270.0, 270.0, "Curved Strip: degrees of arc (+ left, - right)"),
        P("width_vary", "Width Variety", "FLOAT", 0.4, 0.0, 0.9, "Strip gets wider and narrower"),
        P("lobes", "Lobes", "FLOAT", 0.45, 0.0, 0.8, "Blobby wobble of the outline"),
        P("lobe_scale", "Lobe Size", "FLOAT", 0.5, 0.1, 5.0, "Size of the wobbles (m)"),
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Mesh density"),
    ]),
    ("Layers", [
        P("thickness", "Thickness", "FLOAT", 0.12, 0.01, 0.6, "Top layer thickness (m)"),
        P("layers", "Layers", "INT", 2, 1, 4, "Stacked felt layers"),
        P("layer_offset", "Layer Offset", "FLOAT", 0.1, 0.0, 0.6, "How far each lower layer sticks out (m)"),
        P("layer_thickness", "Lower Thickness", "FLOAT", 0.05, 0.01, 0.4, "Thickness of the lower layers (m)"),
        P("edge_radius", "Border Roll", "FLOAT", 0.06, 0.005, 0.4, "Radius of the rolled border (m)"),
        P("edge_lumps", "Border Lumps", "FLOAT", 0.25, 0.0, 1.0, "Uneven, hand-made border"),
    ]),
    ("Surface", [
        P("puff", "Puff", "FLOAT", 0.08, 0.0, 0.6, "Top swells like a cushion away from the border (m)"),
        P("lumps", "Lumpiness", "FLOAT", 0.025, 0.0, 0.2, "Soft bumps on the top (m)"),
        P("lump_scale", "Lump Size", "FLOAT", 0.5, 0.05, 5.0, "Size of the bumps (m)"),
        P("zones", "Raised Patches", "FLOAT", 0.3, 0.0, 1.0, "Share of the top covered by raised patches"),
        P("zone_scale", "Patch Size", "FLOAT", 1.1, 0.1, 6.0, "Size of the raised patches (m)"),
        P("zone_height", "Patch Height", "FLOAT", 0.045, 0.0, 0.2, "How far patches stand up (m)"),
    ]),
    ("Extras", [
        P("ball_clusters", "Lump Clusters", "INT", 3, 0, 20, "Clusters of yarn lumps on the top"),
        P("ball_size", "Lump Size", "FLOAT", 0.12, 0.02, 0.6, "Radius of the lumps (m)"),
        P("burlap", "Burlap Patches", "INT", 1, 0, 10, "Flat burlap pieces on the top"),
        P("burlap_size", "Burlap Size", "FLOAT", 0.3, 0.05, 2.0, "Radius of a burlap piece (m)"),
    ]),
    ("Color", [
        P("color_a", "Top", "COLOR", "#2f4d2f"),
        P("color_b", "Patch A", "COLOR", "#6f7034"),
        P("color_c", "Patch B", "COLOR", "#a3862e"),
        P("edge_color", "Border", "COLOR", "#55663a"),
        P("base_color", "Base Layer", "COLOR", "#4f3f2e"),
        P("lump_color", "Lumps", "COLOR", "#6e7a4a"),
        P("burlap_color", "Burlap", "COLOR", "#a8916a"),
    ]),
]

PRESETS = {
    "Border Strip": {},
    "Border Curve": dict(shape="CURVE", length=4.5, bend=80.0),
    "Long Border": dict(length=8.0, width=1.3, ball_clusters=4, burlap=2),
    "Lumpy Rug": dict(width=1.6, length=4.5, zones=0.45, ball_clusters=6, burlap=2, lumps=0.025),
    "Blob Mat": dict(shape="BLOB", width=1.3, ball_clusters=1, burlap=0, zones=0.4),
    "Flat Border Patch": dict(shape="PATCH", length=1.6, width=1.0, layers=1, thickness=0.06, zones=0.25,
                              ball_clusters=0, burlap=0, lobes=0.15),
    "Corner Mat": dict(shape="CURVE", length=3.2, width=1.1, bend=90.0, ball_clusters=1),
    "Gloam Border": dict(color_a="#33285c", color_b="#4f3f8a", color_c="#3fb8a8", edge_color="#41356e",
                         base_color="#221a3a", lump_color="#5a4a9a", burlap_color="#6a5f8a"),
    "Storm Border": dict(color_a="#6f7c8c", color_b="#98a6b4", color_c="#dfe8ff", edge_color="#5a6676",
                         base_color="#4a5462", lump_color="#c8d2dc", burlap_color="#8d9bb0"),
    "Tide Border": dict(color_a="#5fa598", color_b="#86bca8", color_c="#a8d0b4", edge_color="#4f9688",
                        base_color="#3f7a70", lump_color="#eef0e8", burlap_color="#a8c4b0"),
    "Tide Border Curve": dict(shape="CURVE", length=4.0, bend=75.0, color_a="#5fa598", color_b="#86bca8",
                              color_c="#a8d0b4", edge_color="#4f9688", base_color="#3f7a70", lump_color="#eef0e8",
                              burlap_color="#a8c4b0"),
    "Sandy Shore Mat": dict(shape="PATCH", length=1.8, width=1.2, layers=1, thickness=0.06, zones=0.3,
                            ball_clusters=1, burlap=0, lobes=0.2, color_a="#d8ccb2", color_b="#c4d2bc",
                            color_c="#e6dcc6", edge_color="#cbbd9f", base_color="#b5a688", lump_color="#f2efe4",
                            burlap_color="#c8b894"),
    "Meadow Border": dict(color_a="#6fb05a", color_b="#9ccc78", color_c="#c8e0a0", edge_color="#5fa04c",
                          base_color="#4a7a3c", lump_color="#f0e8d8", burlap_color="#b8c890"),
    "Meadow Border Curve": dict(shape="CURVE", length=4.0, bend=80.0, color_a="#6fb05a", color_b="#9ccc78",
                                color_c="#c8e0a0", edge_color="#5fa04c", base_color="#4a7a3c", lump_color="#f0e8d8",
                                burlap_color="#b8c890"),
    "Volcanic Border": dict(color_a="#5a3a2c", color_b="#3a3432", color_c="#c89040", edge_color="#6a3a2a",
                            base_color="#2e2622", lump_color="#e0682a", burlap_color="#8a6a48"),
    "Volcanic Border Curve": dict(shape="CURVE", length=4.0, bend=80.0, color_a="#3a3432", color_b="#5a3a2c",
                                  color_c="#c89040", edge_color="#3e3632", base_color="#2e2622", lump_color="#e0682a",
                                  burlap_color="#8a6a48"),
    "Felt Ash Patch": dict(shape="PATCH", length=1.3, width=1.1, layers=1, thickness=0.05, zones=0.2, ball_clusters=0,
                           burlap=0, lobes=0.35, color_a="#8a8684", color_b="#a8a4a0", color_c="#6a6664",
                           edge_color="#9a9692", base_color="#5a5654", lump_color="#c8c4c0", burlap_color="#8a8684"),
}


# ---------------------------------------------------------------------------- outline

def _centerline(p):
    if p.shape == "BLOB":
        return [Vector((0.0, 0.0)), Vector((1e-3, 0.0))]
    L = p.length if p.shape != "PATCH" else max(0.05, p.length - p.width)
    n = max(2, int(L / 0.2) + 1)
    if p.shape == "CURVE" and abs(p.bend) > 1.0:
        ang = math.radians(p.bend)
        R = L / ang
        pts = []
        for i in range(n):
            t = (i / (n - 1) - 0.5) * ang
            pts.append(Vector((R * math.sin(t), R * (1.0 - math.cos(t)))))
        # centre the arc's bounding box on the origin
        cx = (max(q.x for q in pts) + min(q.x for q in pts)) * 0.5
        cy = (max(q.y for q in pts) + min(q.y for q in pts)) * 0.5
        return [q - Vector((cx, cy)) for q in pts]
    return [Vector((lerp(-L / 2, L / 2, i / (n - 1)), 0.0)) for i in range(n)]


def _nearest(line, cum, q):
    best = (1e9, 0.0)
    for k in range(len(line) - 1):
        a, b = line[k], line[k + 1]
        ab = b - a
        l2 = ab.length_squared
        t = 0.0 if l2 < 1e-12 else clamp((q - a).dot(ab) / l2)
        d = (a + ab * t - q).length
        if d < best[0]:
            best = (d, cum[k] + t * math.sqrt(l2))
    return best


def _outline(p, nz):
    line = _centerline(p)
    cum = [0.0]
    for a, b in zip(line, line[1:]):
        cum.append(cum[-1] + (b - a).length)
    total = max(cum[-1], 1e-6)
    hw = p.width * 0.5

    def field(x, y):
        d, s = _nearest(line, cum, Vector((x, y)))
        w = hw * (1.0 + p.width_vary * 0.6 * nz.n(s / max(0.5, p.width * 1.5), 3.3, 0.0))
        lob = p.lobes * hw * nz.n(x / p.lobe_scale, y / p.lobe_scale, 7.7)
        return w + lob - d

    xs = [q.x for q in line]
    ys = [q.y for q in line]
    pad = hw * (1.0 + p.width_vary + p.lobes) + 0.2
    x0, x1 = min(xs) - pad, max(xs) + pad
    y0, y1 = min(ys) - pad, max(ys) + pad
    h = 0.05 / max(0.5, p.detail)
    nx, ny = int((x1 - x0) / h) + 2, int((y1 - y0) / h) + 2
    gx = [x0 + i * h for i in range(nx)]
    gy = [y0 + j * h for j in range(ny)]
    val = [[field(gx[i], gy[j]) for j in range(ny)] for i in range(nx)]

    pts, adj = {}, {}

    def edge_pt(key):
        if key not in pts:
            kind, i, j = key
            if kind == "h":
                a, b = val[i][j], val[i + 1][j]
                t = a / (a - b)
                pts[key] = Vector((gx[i] + t * h, gy[j]))
            else:
                a, b = val[i][j], val[i][j + 1]
                t = a / (a - b)
                pts[key] = Vector((gx[i], gy[j] + t * h))
        return key

    def link(a, b):
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)

    table = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 6: [(0, 2)], 7: [(3, 2)], 8: [(2, 3)],
             9: [(0, 2)], 11: [(1, 2)], 12: [(1, 3)], 13: [(0, 1)], 14: [(3, 0)],
             5: [(3, 0), (1, 2)], 10: [(0, 1), (2, 3)]}
    for i in range(nx - 1):
        for j in range(ny - 1):
            c = ((val[i][j] > 0) * 1 | (val[i + 1][j] > 0) * 2 | (val[i + 1][j + 1] > 0) * 4
                 | (val[i][j + 1] > 0) * 8)
            if c in (0, 15):
                continue
            keys = (("h", i, j), ("v", i + 1, j), ("h", i, j + 1), ("v", i, j))
            for ea, eb in table[c]:
                link(edge_pt(keys[ea]), edge_pt(keys[eb]))

    loops, seen = [], set()
    for start in adj:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = [k for k in adj[cur] if k != prev and k not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            seen.add(cur)
            loop.append(cur)
        loops.append([pts[k] for k in loop])
    ring = max(loops, key=len)

    # counter-clockwise, evenly resampled, lightly smoothed
    area = sum(a.x * b.y - b.x * a.y for a, b in zip(ring, ring[1:] + ring[:1]))
    if area < 0:
        ring.reverse()
    perim = sum((b - a).length for a, b in zip(ring, ring[1:] + ring[:1]))
    step = 0.07 / max(0.5, p.detail)
    n = max(24, int(perim / step))
    seg = [(b - a).length for a, b in zip(ring, ring[1:] + ring[:1])]
    out, k, acc = [], 0, 0.0
    for i in range(n):
        target = i * perim / n
        while acc + seg[k] < target and k < len(seg) - 1:
            acc += seg[k]
            k += 1
        t = (target - acc) / max(seg[k], 1e-9)
        out.append(ring[k].lerp(ring[(k + 1) % len(ring)], t))
    for _ in range(3):
        out = [(out[i - 1] + out[i] * 2.0 + out[(i + 1) % n]) * 0.25 for i in range(n)]
    return out


def _normals2d(poly):
    n = len(poly)
    res = []
    for i in range(n):
        t = poly[(i + 1) % n] - poly[i - 1]
        v = Vector((t.y, -t.x))
        res.append(v.normalized() if v.length > 1e-9 else Vector((1.0, 0.0)))
    return res


def _offset(poly, normals, d):
    return [q + nm * d for q, nm in zip(poly, normals)]


# ---------------------------------------------------------------------------- slab

def _slab(out, poly, z0, T, r, p, nz, top_mat, top_fn, edge_col, base_col, lumpy_top):
    """One felt layer: CDT top inside the roll, rolled border, flat underside."""
    verts, faces, uvs, cols, mats, extra = out
    n = len(poly)
    nrm = _normals2d(poly)
    rr = [r * (1.0 + p.edge_lumps * nz.n(i * 0.21, z0 * 9.0, 4.4)) for i in range(n)]
    inner = [q - nm * (2.0 * rk) for q, nm, rk in zip(poly, nrm, rr)]
    mid = [q - nm * rk for q, nm, rk in zip(poly, nrm, rr)]

    # --- top surface (constrained Delaunay with interior points)
    cell = 0.12 / max(0.5, p.detail)
    xs = [q.x for q in inner]
    ys = [q.y for q in inner]
    rng = random.Random(int(p.seed) * 31 + int(z0 * 1000))
    interior = []
    gx = min(xs)
    while gx < max(xs):
        gy = min(ys)
        while gy < max(ys):
            q = Vector((gx + rng.uniform(-0.3, 0.3) * cell, gy + rng.uniform(-0.3, 0.3) * cell))
            if _inside(q, inner):
                if min((q - b).length for b in inner[::2]) > cell * 0.6:
                    interior.append(q)
            gy += cell
        gx += cell
    cdt = geometry.delaunay_2d_cdt(inner + interior, [], [list(range(n))], 1, 1e-7, True)
    cv, _ce, cf, cov = cdt[0], cdt[1], cdt[2], cdt[3]
    base = len(verts)
    out_of_in = {}
    for o, origs in enumerate(cov):
        for i in origs:
            out_of_in.setdefault(i, o)
    zt = z0 + T
    zone_f = []
    for o, q in enumerate(cv):
        is_edge = any(i < n for i in cov[o])
        dmin = 0.0 if is_edge else min((q - b).length for b in inner[::2])
        h, zf = top_fn(q, dmin, cell) if lumpy_top else (0.0, 0.0)
        verts.append((q.x, q.y, zt + h))
        zone_f.append(zf)
        cols.append(None)
    for o in range(len(cv)):
        cols[base + o] = top_fn.color(cv[o], zone_f[o]) if lumpy_top else top_fn.color(cv[o], 0.0)
    for tri in cf:
        a, b, c = tri
        # CDT returns counter-clockwise triangles in the XY plane: normals point up
        faces.append((base + a, base + b, base + c))
        zf = (zone_f[a] + zone_f[b] + zone_f[c]) / 3.0
        mats.append(M_ACCENT if (lumpy_top and zf > 0.5) else top_mat)
        uvs.extend([(cv[t].x * 0.5, cv[t].y * 0.5) for t in (a, b, c)])
    top_ring = [base + out_of_in[i] for i in range(n)]

    # --- rolled border: from the top edge, over the roll, down to the ground
    prof = [math.pi, 0.75 * math.pi, 0.5 * math.pi, 0.25 * math.pi, 0.0, -0.3 * math.pi, -0.5 * math.pi]
    rings = [top_ring]
    for ph in prof[1:]:
        rb = len(verts)
        for i in range(n):
            c = mid[i]
            ry = 0.9 * rr[i] if math.sin(ph) > 0 else T
            q = c + nrm[i] * (rr[i] * math.cos(ph))
            verts.append((q.x, q.y, zt + ry * math.sin(ph)))
            cols.append(edge_col)
        rings.append(list(range(rb, rb + n)))
    perim = [0.0]
    for i in range(1, n + 1):
        perim.append(perim[-1] + (poly[i % n] - poly[i - 1]).length)
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        v0, v1 = j / (len(rings) - 1), (j + 1) / (len(rings) - 1)
        for i in range(n):
            i2 = (i + 1) % n
            faces.append((r0[i], r1[i], r1[i2], r0[i2]))      # outward-facing roll
            mats.append(M_EDGE)
            u0, u1 = perim[i] * 2.0, perim[i + 1] * 2.0
            uvs.extend(((u0, v0), (u0, v1), (u1, v1), (u1, v0)))

    # --- underside (flat, faces down)
    bot_ring = rings[-1]
    bcdt = geometry.delaunay_2d_cdt(mid, [], [list(range(n))], 1, 1e-7, True)
    bv, bf, bov = bcdt[0], bcdt[2], bcdt[3]
    bb = len(verts)
    remap = {}
    for o, origs in enumerate(bov):
        if origs and origs[0] < n:
            remap[o] = bot_ring[origs[0]]
        else:
            remap[o] = len(verts)
            verts.append((bv[o].x, bv[o].y, z0))
            cols.append(base_col)
    for a, b, c in bf:
        faces.append((remap[a], remap[c], remap[b]))
        mats.append(M_BASE)
        uvs.extend([(bv[t].x * 0.5, bv[t].y * 0.5) for t in (a, c, b)])
    return zt


def _inside(q, poly):
    c = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        a, b = poly[i], poly[j]
        if (a.y > q.y) != (b.y > q.y) and q.x < (b.x - a.x) * (q.y - a.y) / (b.y - a.y + 1e-12) + a.x:
            c = not c
        j = i
    return c


class _TopFn:
    """Height and colour of the top surface: soft bumps plus raised patches."""

    def __init__(self, p, nz):
        self.p, self.nz = p, nz
        self.ca, self.cb, self.cc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c)

    def zone(self, q):
        """(hard mask for the material, soft dome for the height)"""
        p = self.p
        if p.zones <= 0:
            return 0.0, 0.0
        v = self.nz.fbm(q.x / p.zone_scale + 40.0, q.y / p.zone_scale, 1.0, 2)
        thr = 0.55 - p.zones * 1.1
        return smoothstep(thr, thr + 0.05, v), smoothstep(thr, thr + 0.3, v) ** 0.7

    def __call__(self, q, dmin, cell):
        p = self.p
        fade = smoothstep(0.0, cell * 2.5, dmin)
        hard, soft = self.zone(q)
        cushion = p.puff * smoothstep(0.0, 0.45, dmin) ** 0.6        # stuffed felt
        h = (cushion + p.lumps * self.nz.fbm(q.x / p.lump_scale, q.y / p.lump_scale, 2.0, 3) * fade
             + p.zone_height * soft * fade)
        return h, hard * fade

    def color(self, q, z):
        tint = 0.9 + 0.2 * (self.nz.n(q.x * 2.0, q.y * 2.0, 5.0) * 0.5 + 0.5)
        if z > 0.01:
            pick = self.cb if self.nz.n(q.x / (self.p.zone_scale * 2.0) + 90.0, q.y / (self.p.zone_scale * 2.0), 0.0) > 0 else self.cc
            return (self.ca + (pick - self.ca) * min(1.0, z * 1.4)) * tint
        return self.ca * tint


# ---------------------------------------------------------------------------- generator

def generate(p):
    rng = random.Random(int(p.seed))
    nz = Noise(p.seed + 7)
    poly = _outline(p, nz)
    nrm = _normals2d(poly)
    out = ([], [], [], [], [], [])
    edge_col, base_col = to_rgb(p.edge_color), to_rgb(p.base_color)
    topf = _TopFn(p, nz)

    # lower layers first (bigger, thinner), then the top layer
    z = 0.0
    nl = int(p.layers)
    for k in range(nl - 1, 0, -1):
        lp = _offset(poly, nrm, p.layer_offset * k)
        r = min(p.edge_radius * 0.8, p.layer_thickness * 0.6)
        flat = _TopFn(p, nz)
        flat.color = lambda q, zz, c=base_col: c * (0.9 + 0.2 * (nz.n(q.x * 2.0, q.y * 2.0, 15.0) * 0.5 + 0.5))
        z = _slab(out, lp, z, p.layer_thickness, r, p, nz, M_BASE, flat, base_col * 0.9, base_col, False)
        z -= 0.004          # tuck each layer slightly into the one below
    r = min(p.edge_radius, p.thickness * 0.7)
    top_z = _slab(out, poly, z, p.thickness, r, p, nz, M_TOP, topf, edge_col, base_col, True)

    # extras on the top
    inner = _offset(poly, nrm, -(2.5 * r + 0.05))
    xs = [q.x for q in inner]
    ys = [q.y for q in inner]

    def random_inside(margin_pts=inner, near_edge=False):
        for _ in range(200):
            q = Vector((rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))))
            if _inside(q, margin_pts):
                if near_edge and min((q - b).length for b in inner[::3]) > 0.35:
                    continue
                return q
        return Vector((0.0, 0.0))

    lump_c = to_rgb(p.lump_color)
    for c in range(int(p.ball_clusters)):
        q0 = random_inside(near_edge=True)
        for b in range(rng.randint(2, 5)):
            q = q0 + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1))) * p.ball_size * 1.6
            rad = p.ball_size * rng.uniform(0.6, 1.2)
            h, _z = topf(q, min((q - b).length for b in poly[::3]), 0.12)
            cen = Vector((q.x, q.y, top_z + h + rad * 0.55))
            rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
            tint = rng.uniform(0.85, 1.15)
            _ball(out[:5], cen, rad, rot, 0.12, nz, c * 9.0 + b, 1, lump_c * tint, M_LUMP)

    burl_c = to_rgb(p.burlap_color)
    verts, faces, uvs, cols, mats, _x = out
    for k in range(int(p.burlap)):
        q0 = random_inside()
        rad = p.burlap_size * rng.uniform(0.7, 1.2)
        rot = rng.uniform(0.0, TAU)
        m = 10
        ring = []
        for i in range(m):
            a = rot + TAU * i / m
            rk = rad * (1.0 + 0.25 * nz.n(i * 0.7 + k * 5.0, 1.0, 2.0)) * (1.0 if i % 2 else 0.85)
            ring.append(Vector((q0.x + math.cos(a) * rk * 1.2, q0.y + math.sin(a) * rk * 0.8)))
        hb = max(topf(q, min((q - b).length for b in poly[::3]), 0.12)[0] for q in ring + [q0]) + 0.006
        th = 0.008
        b_top = len(verts)
        for q in ring:
            verts.append((q.x, q.y, top_z + hb + th))
            cols.append(burl_c)
        c_top = len(verts)
        verts.append((q0.x, q0.y, top_z + hb + th))
        cols.append(burl_c)
        b_bot = len(verts)
        for q in ring:
            verts.append((q.x, q.y, top_z + hb - 0.01))
            cols.append(burl_c * 0.8)
        for i in range(m):
            i2 = (i + 1) % m
            faces.append((b_top + i, b_top + i2, c_top))
            uvs.extend(((ring[i].x * 2, ring[i].y * 2), (ring[i2].x * 2, ring[i2].y * 2), (q0.x * 2, q0.y * 2)))
            faces.append((b_top + i2, b_top + i, b_bot + i, b_bot + i2))
            uvs.extend(((0, 0), (0, 0), (0, 0.02), (0, 0.02)))
            mats.extend((M_BURLAP, M_BURLAP))

    V = np.array(verts, dtype=float)
    C = np.array([c if c is not None else (0.5, 0.5, 0.5) for c in cols], dtype=float)
    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(C, 0.0, 1.0),
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(mats, dtype=np.int32),
        face_smooth=np.ones(len(faces), dtype=bool),
        materials=MATERIALS,
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in faces))),
    )
