"""Cliff kit generator: wall-sized cliff faces that tile into a zone.

The panel is a loft along X of a closed YZ profile (face, rounded lip, top
plateau, flat back, bottom), so the face has even triangle density and
continuous world-scaled UVs. Origin: centre of the back plane at ground level.
The face looks toward -Y; the back plane (y = 0) is meant to sit against
terrain or the next tier.

The face is built from angular blocks: vertical columns with crooked joints,
crossed by a few big horizontal breaks. Each block is a tilted plane with
rounded edges.

Built to blend:
- Horizontal breaks sit at fixed heights (Layer Height) and each layer's
  offset comes from Layer Seed, not the piece seed, so pieces that share the
  layer settings and stand at multiples of Layer Height line up.
- The sides recede into the back plane (Edge Fade) so overlapping pieces meet
  in a natural crevice instead of a seam.
- Bend curves a panel for corners and curved runs.

Overgrowth is real geometry on its own material slots, so felt materials can
target each part: PG_Moss (draped moss on ledges and the top), PG_Leaves
(yarn tufts along the rim, shared with tree foliage), PG_Vine (braided cords
hanging down the face) and PG_Patch (burlap-style patches on some blocks).
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector

from .core import (P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, vertex_normals,
                   tri_edges, neighbor_average, np_smoothstep, icosphere, random_unit, TAU)
from .rock import _taubin
from .tree import Rope, _frames

KIND = "CLIFF"
LABEL = "Cliff"
MATERIALS = ["PG_Rock", "PG_RockGroove", "PG_Moss", "PG_Leaves", "PG_Vine", "PG_Patch", "PG_Snow"]
M_ROCK, M_GROOVE, M_MOSS, M_TUFT, M_VINE, M_PATCH, M_SNOW = range(7)
COVER = (("MOSS", "Moss", "Felt moss"), ("SNOW", "Snow", "White felt snow (own material)"))

SHADING = (("SMOOTH", "Smooth", "Soft, felt / clay look"),
           ("AUTO", "Auto Sharp", "Smooth with crisp edges above Sharp Angle"),
           ("FLAT", "Flat", "Faceted low-poly look"))

PARAMS = [
    ("Shape", [
        P("width", "Width", "FLOAT", 8.0, 1.0, 40.0, "Along the wall (m)"),
        P("height", "Height", "FLOAT", 8.0, 0.5, 40.0, "Height of the face (m)"),
        P("depth", "Depth", "FLOAT", 3.0, 0.5, 15.0, "How far the face stands out from the back plane (m)"),
        P("lean", "Lean Back", "FLOAT", 0.12, -0.5, 1.0, "Face slopes back with height (negative = overhang)"),
        P("bend", "Bend", "FLOAT", 0.0, -150.0, 150.0, "Curve the panel (deg): + inner corner, - outer corner"),
        P("top_rough", "Skyline", "FLOAT", 0.12, 0.0, 0.6, "Raggedness of the top edge (fraction of height)"),
        P("top_rise", "Top Rise", "FLOAT", 0.3, -1.0, 3.0, "Plateau rises toward the back (m)"),
        P("lip", "Lip Round", "FLOAT", 0.4, 0.05, 3.0, "Radius of the rounded top edge (m)"),
        P("edge_fade", "Edge Fade", "FLOAT", 0.18, 0.02, 0.5, "Sides recede into the back so overlaps blend"),
        P("end_drop", "End Drop", "FLOAT", 0.25, 0.0, 0.6, "Sides are lower than the middle"),
        P("sink", "Sink", "FLOAT", 0.5, 0.0, 4.0, "Depth below ground (m)"),
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Mesh density (1 = vertices every 0.18 m)"),
    ]),
    ("Blocks", [
        P("column_width", "Column Width", "FLOAT", 2.0, 0.6, 12.0, "Width of the vertical blocks (m)"),
        P("column_shift", "Column Shift", "FLOAT", 0.8, 0.0, 3.0, "How far blocks step in and out (m)"),
        P("block_tilt", "Block Tilt", "FLOAT", 0.7, 0.0, 2.0, "Each block is a tilted plane: angular faces (m)"),
        P("puff", "Puff", "FLOAT", 0.45, 0.0, 2.0, "Stuffed felt blocks: each bulges between its seams (m)"),
        P("joint_depth", "Joint Depth", "FLOAT", 0.3, 0.0, 1.5, "Vertical cracks between columns (m)"),
        P("joint_wobble", "Joint Wobble", "FLOAT", 0.5, 0.0, 1.5, "How crooked the vertical joints are"),
        P("joint_stagger", "Joint Stagger", "FLOAT", 0.3, 0.0, 1.0, "Joints shift at each horizontal break"),
        P("joint_chance", "Joint Chance", "FLOAT", 0.7, 0.0, 1.0, "Share of blocks with a vertical seam (1 = quilted)"),
        P("bulge", "Bulge", "FLOAT", 0.35, 0.0, 3.0, "Large soft bulges (m)"),
        P("bulge_scale", "Bulge Scale", "FLOAT", 5.0, 0.5, 20.0, "Size of the bulges (m)"),
        P("facets", "Facets", "FLOAT", 0.2, 0.0, 1.0, "Extra flattening into irregular planes"),
        P("facet_size", "Facet Size", "FLOAT", 3.0, 0.5, 10.0, "Size of those planes (m)"),
        P("roughness", "Roughness", "FLOAT", 0.05, 0.0, 0.5, "Small lumps (m)"),
        P("rough_scale", "Rough Scale", "FLOAT", 1.0, 0.1, 5.0, "Size of the lumps (m)"),
        P("base_flare", "Base Flare", "FLOAT", 0.4, 0.0, 3.0, "Bulge at the foot (m)"),
        P("soften", "Soften", "INT", 1, 0, 10, "Smoothing passes for a felt / clay look"),
    ]),
    ("Layers", [
        P("layer_height", "Layer Height", "FLOAT", 3.2, 0.1, 8.0, "Spacing of horizontal breaks (m); keep equal across a zone"),
        P("layer_depth", "Layer Depth", "FLOAT", 0.2, 0.0, 1.5, "Groove at each break (m)"),
        P("layer_shift", "Layer Shift", "FLOAT", 0.3, 0.0, 2.0, "Some layers stand out further (m)"),
        P("layer_wobble", "Layer Wobble", "FLOAT", 0.2, 0.0, 1.0, "Waviness of the break lines (in layers)"),
        P("layer_vary", "Layer Variety", "FLOAT", 0.5, 0.0, 1.5, "Uneven layer thickness (same at the same height)"),
        P("layer_seed", "Layer Seed", "INT", 1, 0, 9999, "Share across a zone so layers match between pieces"),
    ]),
    ("Overgrowth", [
        P("moss", "Moss", "FLOAT", 0.6, 0.0, 1.0, "Draped moss on ledges and the top (own material)"),
        P("moss_spread", "Moss Spread", "FLOAT", 0.35, 0.0, 1.0, "How steep a surface moss still covers"),
        P("moss_thickness", "Moss Thickness", "FLOAT", 0.08, 0.0, 0.5, "Raised moss layer (m)"),
        P("tufts", "Rim Tufts", "FLOAT", 6.0, 0.0, 8.0, "Yarn tufts along the top edge, per 10 m"),
        P("tuft_size", "Tuft Size", "FLOAT", 0.85, 0.1, 3.0, "Radius of a tuft (m)"),
        P("vines", "Hanging Cords", "FLOAT", 0.0, 0.0, 10.0, "Baked-in cords down the face, per 10 m (off: use the separate Rope Vines foliage instead)"),
        P("vine_length", "Cord Length", "FLOAT", 4.5, 0.3, 20.0, "Longest cord (m)"),
        P("vine_thickness", "Cord Thickness", "FLOAT", 0.09, 0.01, 0.4, "Cord radius (m)"),
        P("leaf_color_a", "Green A", "COLOR", "#2e4a2c"),
        P("leaf_color_b", "Green B", "COLOR", "#5f7a55"),
        P("leaf_color_c", "Accent", "COLOR", "#a08a2e"),
        P("accent", "Accent Amount", "FLOAT", 0.3, 0.0, 1.0, "Share of tufts and cords in the accent colour"),
        P("moss_color", "Moss Colour", "COLOR", "#4f6b2c"),
        P("drape", "Moss Drape", "FLOAT", 0.7, 0.0, 1.0, "Thick moss blanket over the top, hanging over the edge"),
        P("drape_length", "Drape Length", "FLOAT", 1.0, 0.1, 5.0, "How far the drips hang down the face (m)"),
        P("drape_thickness", "Drape Thickness", "FLOAT", 0.1, 0.02, 0.5, "Thickness of the moss blanket (m)"),
        P("cover", "Cover", "ENUM", "MOSS", items=COVER, desc="What the drape and ledge cover are made of"),
        P("snow_color", "Snow Colour", "COLOR", "#e9eef5"),
    ]),
    ("Plates & Grooves", [
        P("groove_depth", "Groove Depth", "FLOAT", 0.0, 0.0, 1.5, "Cracks between the facets (m)"),
        P("groove_width", "Groove Width", "FLOAT", 0.15, 0.02, 1.0, "Width of the cracks (m)"),
        P("groove_material", "Groove Material", "BOOL", True,
          desc="Put crack faces on material slot 2 (glow, stitching, ...)"),
        P("groove_glow", "Preview Glow", "FLOAT", 0.0, 0.0, 1.0, "Blender preview only: cracks glow"),
    ]),
    ("Shading", [
        P("shading", "Shading", "ENUM", "SMOOTH", items=SHADING),
        P("sharp_angle", "Sharp Angle", "FLOAT", 45.0, 5.0, 90.0, "Auto Sharp: edges sharper than this"),
    ]),
    ("Color", [
        P("color_a", "Stone A", "COLOR", "#4b4d52"),
        P("color_b", "Stone B", "COLOR", "#35373c"),
        P("mottle", "Mottle", "FLOAT", 0.35, 0.0, 1.0, "Blotchy mix of the two stone colours"),
        P("block_tint", "Block Tint", "FLOAT", 0.0, 0.0, 1.0, "Each block a slightly different shade (patchwork quilt)"),
        P("layer_tint", "Layer Tint", "FLOAT", 0.15, 0.0, 1.0, "Each layer slightly different (matches across pieces)"),
        P("patch_color", "Patch Colour", "COLOR", "#8a7656"),
        P("patchwork", "Patches", "FLOAT", 0.08, 0.0, 1.0, "Share of blocks covered by a patch (own material)"),
        P("groove_color", "Groove Colour", "COLOR", "#262422"),
        P("crevice", "Crevice Dark", "FLOAT", 0.5, 0.0, 1.0, "Darken concave areas"),
        P("edge_wear", "Edge Wear", "FLOAT", 0.3, 0.0, 1.0, "Lighten convex edges"),
        P("ground_ao", "Ground Shade", "FLOAT", 0.5, 0.0, 1.0, "Darken near the ground"),
    ]),
]

_BARE = dict(moss=0.0, tufts=0.0, vines=0.0, patchwork=0.0, drape=0.0)

PRESETS = {
    "Cliff Wall": {},
    "Cliff Wall Wide": dict(width=14.0),
    "Cliff Wall Narrow": dict(width=4.5, edge_fade=0.24),
    "Cliff Tall": dict(width=7.0, height=13.0, depth=3.4, column_shift=1.0, top_rough=0.16, vine_length=5.0),
    "Canyon Wall": dict(width=10.0, height=16.0, depth=3.5, lean=0.04, column_width=2.4, vine_length=8.0),
    "Cliff Low Ledge": dict(width=8.0, height=2.6, depth=2.4, lean=0.1, top_rise=0.1, column_shift=0.5,
                            layer_height=1.3, moss=0.75, vine_length=1.4, tufts=7.0, tuft_size=0.55),
    "Cliff Corner Inner": dict(width=7.0, bend=90.0),
    "Cliff Corner Outer": dict(width=7.0, bend=-90.0, edge_fade=0.14),
    "Cliff Pillar": dict(width=3.4, height=10.0, depth=3.2, edge_fade=0.42, end_drop=0.05, top_rough=0.25,
                         column_width=1.3, lean=0.06, tufts=12.0),
    "Overgrown Cliff": dict(moss=0.9, moss_spread=0.55, tufts=10.0, vine_length=6.0, patchwork=0.12),
    "Bare Cliff": dict(_BARE, drape=0.0),
    "Quilted Cliff": dict(width=6.0, height=6.4, lean=0.03, column_width=1.6, layer_height=1.6, layer_vary=0.0,
                          layer_wobble=0.0, layer_shift=0.05, column_shift=0.05, block_tilt=0.0, puff=0.6,
                          joint_depth=0.25, joint_wobble=0.0, joint_stagger=0.0, joint_chance=1.0, bulge=0.1,
                          facets=0.0, patchwork=0.15, moss=0.0, color_a="#3d3f5c", color_b="#2e3048",
                          patch_color="#4a3a6a", moss_color="#6a4a8a", leaf_color_a="#2e2f7a",
                          leaf_color_b="#5a3f9a", leaf_color_c="#2f8f8a", accent=0.35, drape_length=0.8),
    "Gloam Quilted": dict(width=6.0, height=6.4, lean=0.03, column_width=1.6, layer_height=1.6, layer_vary=0.0,
                          layer_wobble=0.0, layer_shift=0.05, column_shift=0.05, block_tilt=0.0, puff=0.6,
                          joint_depth=0.25, joint_wobble=0.0, joint_stagger=0.0, joint_chance=1.0, bulge=0.1,
                          facets=0.0, patchwork=0.12, moss=0.0, color_a="#2f2a48", color_b="#211d36",
                          patch_color="#4a3f6a", moss_color="#5a3f8a", leaf_color_a="#3b2f6b",
                          leaf_color_b="#5a3f9a", leaf_color_c="#3fb8a8", accent=0.3),
    "Layered Cliff": dict(_BARE, lean=0.35, height=6.0, puff=0.3, column_width=3.2, column_shift=0.7, joint_depth=0.3,
                          joint_stagger=0.7, block_tilt=0.1, layer_height=1.0, layer_depth=0.4,
                          layer_shift=0.55, layer_vary=0.85, layer_wobble=0.12, bulge=0.9, facets=0.25,
                          color_a="#5c5955", color_b="#3f3d3a", layer_tint=0.35),
    "Magma Cliff": dict(_BARE, height=6.0, lean=0.3, puff=0.15, groove_depth=0.35, groove_width=0.3, groove_glow=1.0,
                        facets=0.8, facet_size=2.8, detail=1.7, block_tilt=0.15, column_shift=0.3,
                        joint_depth=0.1, layer_depth=0.1, layer_tint=0.1, crevice=0.35,
                        color_a="#2d2724", color_b="#3d2a22", groove_color="#ff7a1a"),
    "Gloam Cliff": dict(color_a="#2f2a48", color_b="#211d36", moss_color="#4a3d7a", patch_color="#4a3f6a",
                        leaf_color_a="#3b2f6b", leaf_color_b="#5a3f9a", leaf_color_c="#3fb8a8",
                        accent=0.3, groove_color="#1a1528"),
    "Storm Cliff": dict(lean=0.04, column_width=1.8, layer_height=1.7, layer_vary=0.25, layer_wobble=0.1,
                        layer_shift=0.1, column_shift=0.12, block_tilt=0.05, puff=0.7, joint_depth=0.28,
                        joint_wobble=0.15, joint_stagger=0.3, joint_chance=1.0, bulge=0.15, facets=0.0, patchwork=0.0,
                        block_tint=0.35, color_a="#5e6a80", color_b="#46506a", groove_color="#2a2e3a",
                        cover="SNOW", moss=0.4, drape=0.9, drape_length=1.1, drape_thickness=0.2, tufts=4.0, tuft_size=0.6,
                        leaf_color_a="#eef0f2", leaf_color_b="#a9c1dc", leaf_color_c="#e8e0cc", accent=0.3,
                        top_rough=0.08, crevice=0.45),
    "Storm Quilted": dict(width=6.0, height=6.4, lean=0.03, column_width=1.6, layer_height=1.6, layer_vary=0.0,
                          layer_wobble=0.0, layer_shift=0.05, column_shift=0.05, block_tilt=0.0, puff=0.6,
                          joint_depth=0.25, joint_wobble=0.0, joint_stagger=0.0, joint_chance=1.0, bulge=0.1,
                          facets=0.0, patchwork=0.0, block_tint=0.45, color_a="#5e6a80", color_b="#46506a",
                        cover="SNOW", moss=0.4, drape=0.9, drape_length=1.1, drape_thickness=0.2, tufts=4.0, tuft_size=0.6,
                        leaf_color_a="#eef0f2", leaf_color_b="#a9c1dc", leaf_color_c="#e8e0cc", accent=0.3,
                        top_rough=0.05),
}


def _hash01(i, seed):
    x = (int(i) * 374761393 + int(seed) * 668265263 + 1442695041) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((x ^ (x >> 16)) & 0xFFFF) / 65535.0


# ---------------------------------------------------------------------------- overgrowth parts

def _ball(out, center, radius, rot, lumps, noise, off, sub, col, mat):
    verts, faces, uvs, cols, mats = out
    bv, bf = icosphere(sub)
    base = len(verts)
    for x, y, z in bv:
        dv = rot @ Vector((x, y, z))
        rr = 1.0 + lumps * noise.n(dv.x * 2.2 + off, dv.y * 2.2, dv.z * 2.2)
        verts.append(tuple(center + dv * (radius * rr)))
        cols.append(col)
    reps = max(1, int(round(TAU * radius / 1.2)))
    for t0, t1, t2 in bf:
        faces.append((base + t0, base + t1, base + t2))
        mats.append(mat)
        tri = [[math.atan2(bv[t][1], bv[t][0]) / TAU + 0.5, math.acos(clamp(bv[t][2], -1, 1)) / math.pi]
               for t in (t0, t1, t2)]
        if max(q[0] for q in tri) - min(q[0] for q in tri) > 0.5:
            for q in tri:
                if q[0] < 0.5:
                    q[0] += 1.0
        uvs.extend((q[0] * reps, q[1] * reps * 0.5) for q in tri)


def _cord(out, path, r, rope, rn, col, mat):
    """Braided cord along `path` (list of Vector), tasselled flare at the end."""
    verts, faces, uvs, cols, mats = out
    frames = _frames(path)
    n = len(path)
    s = [0.0]
    for k in range(1, n):
        s.append(s[-1] + (path[k] - path[k - 1]).length)
    pitch = r * 9.0
    base = len(verts)
    for i in range(n):
        T, N, B = frames[i]
        t = i / (n - 1)
        rad = r * (1.0 + 0.7 * smoothstep(0.88, 1.0, t))
        phase = TAU * s[i] / pitch
        for j in range(rn):
            th = TAU * j / rn
            rm, g = rope.radius(th, phase)
            verts.append(tuple(path[i] + (N * math.cos(th) + B * math.sin(th)) * (rad * rm)))
            cols.append(col * (1.0 - 0.45 * g))
    vden = TAU * r
    for i in range(n - 1):
        a, b = base + i * rn, base + (i + 1) * rn
        for j in range(rn):
            j2 = (j + 1) % rn
            faces.append((a + j, a + j2, b + j2, b + j))
            mats.append(mat)
            u0, u1 = j / rn, (j + 1) / rn
            uvs.extend(((u0, s[i] / vden), (u1, s[i] / vden), (u1, s[i + 1] / vden), (u0, s[i + 1] / vden)))
    for end, sign in ((n - 1, 1.0), (0, -1.0)):
        T = frames[end][0]
        c = len(verts)
        verts.append(tuple(path[end] + T * (sign * r * 0.6)))
        cols.append(col * 0.8)
        ring = base + end * rn
        for j in range(rn):
            j2 = (j + 1) % rn
            faces.append((ring + j, ring + j2, c) if sign > 0 else (ring + j2, ring + j, c))
            mats.append(mat)
            uvs.extend(((j / rn, 0.0), ((j + 1) / rn, 0.0), ((j + 0.5) / rn, 0.1)))


# ---------------------------------------------------------------------------- generator

def generate(p):
    rng = random.Random(int(p.seed))
    sn = Noise(p.seed)          # shape
    dn = Noise(p.seed + 101)    # detail
    cn = Noise(p.seed + 202)    # colour
    gn = Noise(p.seed + 303)    # overgrowth
    ln = Noise(p.layer_seed + 5003)   # layer wobble: shared by the zone, not the piece

    W, H, DP = p.width, p.height, p.depth
    cell = 0.18 / p.detail
    nu = max(4, int(round(W / cell)))
    Lh = max(0.05, p.layer_height)
    sink = p.sink

    # ---- per-column silhouette ------------------------------------------------
    us = np.linspace(0.0, 1.0, nu + 1)
    xs = (us - 0.5) * W
    fade = np.array([smoothstep(0.0, p.edge_fade, u) * smoothstep(0.0, p.edge_fade, 1.0 - u) for u in us])
    dmul = 0.1 + 0.9 * fade
    ztop = np.array([H * (1.0 + p.top_rough * (sn.fbm(x / (H * 0.9) + 3.1, 0.7, 0.0, 3)
                                               + 0.35 * sn.n(x / 1.3 + 9.0, 2.0, 0.0)))
                     - H * p.end_drop * (1.0 - math.sqrt(max(0.0, f))) ** 1.5 * 2.0
                     for x, f in zip(xs, fade)])
    ztop = np.maximum(ztop, 0.35 * H)

    # ---- facet cells (shared by all columns) ------------------------------------
    n_cells = max(2, int(round(W * (H + sink) / (p.facet_size ** 2))))
    seeds = np.array([[rng.uniform(-W / 2, W / 2), rng.uniform(-sink, H * 1.1)] for _ in range(n_cells)])
    tilts = np.array([[rng.uniform(-0.18, 0.18), rng.uniform(-0.25, 0.1)] for _ in range(n_cells)])

    def face_depth(x, z, f):
        """Depth of the face in front of the back plane, its layer coordinate and block id."""
        zn = clamp(z / H, -0.2, 1.3)
        d = DP * (1.0 - p.lean * max(0.0, zn))
        if p.bulge > 0:
            d += p.bulge * sn.fbm(x / p.bulge_scale, z / p.bulge_scale, 3.3, 3)
        # horizontal breaks: offsets from the zone-wide layer seed so pieces line up
        band = (z / Lh + p.layer_vary * 0.55 * ln.n(z / (Lh * 2.3), 0.5, 0.5)
                + p.layer_wobble * ln.n(x / 7.0, z / 7.0, 3.5))
        k = math.floor(band)
        fr = band - k
        slab = 1.0 - (2.0 * fr - 1.0) ** 6
        along = 0.65 + 0.35 * ln.n(x / 6.0, k * 1.3, 9.0)
        d += p.layer_shift * _hash01(k, p.layer_seed) * along - p.layer_depth * (1.0 - slab)
        bid = -1
        if p.column_shift > 0 or p.joint_depth > 0 or p.block_tilt > 0:
            cw = max(0.3, p.column_width)
            cx = (x / cw + 0.6 * sn.n(x / (cw * 1.7), 0.37 * k, 17.0)
                  + p.joint_wobble * 0.5 * sn.n(z / (cw * 2.5), x / (cw * 6.0), 23.0)
                  + p.joint_stagger * (_hash01(k * 7 + 3, p.seed) - 0.5) + 0.37)
            ci = math.floor(cx)
            fc = cx - ci
            colp = 1.0 - (2.0 * fc - 1.0) ** 12

            def blk(c):
                return 0.5 * (_hash01(c, p.seed) - 0.5) + 0.5 * (_hash01(c * 31 + k * 977, p.seed) - 0.5)
            off = lerp(blk(ci), blk(ci + 1), smoothstep(0.78, 1.0, fc))
            d += p.column_shift * 2.0 * off
            if p.puff > 0:                             # stuffed: domes between the seams
                d += p.puff * (4.0 * fc * (1.0 - fc)) ** 0.6 * (4.0 * fr * (1.0 - fr)) ** 0.6
            if p.block_tilt > 0:                       # each block a tilted plane, rounded at its edges
                tx = _hash01(ci * 53 + k * 7, p.seed + 11) * 2.0 - 1.0
                tz = _hash01(ci * 17 + k * 29, p.seed + 13) * 2.0 - 1.0
                d += p.block_tilt * (tx * (fc - 0.5) + tz * (fr - 0.5)) * colp * slab
            if _hash01(ci * 13 + k * 101, p.seed + 7) > 1.0 - p.joint_chance:
                d -= p.joint_depth * (1.0 - colp)
            bid = ci * 1000 + k
        d = d * f
        d += p.base_flare * math.exp(-max(z, 0.0) / 1.2) * f
        return max(0.12, d), band, bid

    # ---- profile counts (same for every column so the grid is regular) ---------------
    nf = max(6, int(round((float(ztop.max()) + sink) / cell)))
    nl = 3
    nt = max(3, int(round(DP * 0.9 / cell)))
    nb = 2
    nbot = 2
    L = (nf + 1) + nl + nt + nb + (nbot - 1)

    pos = np.zeros((nu + 1, L, 3))
    kind = np.zeros((nu + 1, L), dtype=np.int8)     # 0 face, 1 lip, 2 top, 3 back, 4 bottom
    band_v = np.zeros((nu + 1, L))
    bid_v = np.full((nu + 1, L), -1, dtype=np.int64)
    face_idx = []

    for i in range(nu + 1):
        x, f, zt = xs[i], dmul[i], ztop[i]
        D_t, _b, _id = face_depth(x, zt, f)
        rl = min(p.lip, 0.45 * D_t, (zt + sink) * 0.3)
        j = 0
        for jj in range(nf + 1):
            z = lerp(-sink, zt - rl, jj / nf)
            d, b, bid = face_depth(x, z, f)
            pos[i, j] = (x, -d, z)
            band_v[i, j] = b
            bid_v[i, j] = bid
            face_idx.append((i, j))
            j += 1
        d_lip = -pos[i, j - 1, 1]
        cy, cz = -d_lip + rl, zt - rl
        for jj in range(1, nl + 1):
            a = (jj / nl) * math.pi * 0.5
            pos[i, j] = (x, cy - rl * math.cos(a), cz + rl * math.sin(a))
            kind[i, j] = 1
            band_v[i, j] = pos[i, j, 2] / Lh
            j += 1
        y0, z0 = pos[i, j - 1, 1], pos[i, j - 1, 2]
        for jj in range(1, nt + 1):
            t = jj / nt
            y = lerp(y0, 0.0, t)
            lump = 0.18 * sn.n(x / 1.7, y / 1.7, 40.0) * (1.0 - t) * (t * 4.0 if t < 0.25 else 1.0)
            pos[i, j] = (x, y, z0 + p.top_rise * t + lump)
            kind[i, j] = 2
            band_v[i, j] = pos[i, j, 2] / Lh
            j += 1
        zb = pos[i, j - 1, 2]
        for jj in range(1, nb + 1):
            pos[i, j] = (x, 0.0, lerp(zb, -sink, jj / nb))
            kind[i, j] = 3
            j += 1
        y_front = pos[i, 0, 1]
        for jj in range(1, nbot):
            pos[i, j] = (x, lerp(0.0, y_front, jj / nbot), -sink)
            kind[i, j] = 4
            j += 1
        assert j == L

    # ---- facets: flatten face cells toward tilted planes, crack the borders ---------
    groove = np.zeros((nu + 1, L))
    glow_m = np.zeros((nu + 1, L))
    if face_idx and (p.facets > 0 or p.groove_depth > 0):
        fi = np.array(face_idx)
        fx = pos[fi[:, 0], fi[:, 1], 0]
        fz = pos[fi[:, 0], fi[:, 1], 2]
        fd = -pos[fi[:, 0], fi[:, 1], 1]
        dist = np.sqrt((fx[:, None] - seeds[None, :, 0]) ** 2 + (fz[:, None] - seeds[None, :, 1]) ** 2)
        order = np.argsort(dist, axis=1)
        cid = order[:, 0]
        edge = dist[np.arange(len(fx)), order[:, 1]] - dist[np.arange(len(fx)), order[:, 0]]
        if p.facets > 0:
            plane = fd.copy()
            for k in range(n_cells):
                m = cid == k
                if m.sum() < 3:
                    continue
                A = np.stack([np.ones(m.sum()), fx[m], fz[m]], axis=1)
                coef, *_ = np.linalg.lstsq(A, fd[m], rcond=None)
                coef[1] += tilts[k, 0]
                coef[2] += tilts[k, 1]
                plane[m] = A @ coef
            fade_f = dmul[fi[:, 0]]
            fd = fd + (np.maximum(plane, 0.12) - fd) * p.facets * fade_f
        # edge = d2 - d1 is about twice the distance to the cell border
        below = np_smoothstep(-sink * 0.5, 0.3, fz)
        g = (1.0 - np_smoothstep(0.0, 2.0 * p.groove_width, edge)) * below
        gl = (1.0 - np_smoothstep(0.0, 2.2 * p.groove_width, edge)) ** 5 * below
        fd = np.maximum(0.1, fd - p.groove_depth * g * dmul[fi[:, 0]])
        pos[fi[:, 0], fi[:, 1], 1] = -fd
        if p.groove_depth > 0:
            groove[fi[:, 0], fi[:, 1]] = g
            glow_m[fi[:, 0], fi[:, 1]] = gl

    # ---- rock topology -------------------------------------------------------------------
    V = pos.reshape(-1, 3)
    vid = np.arange((nu + 1) * L).reshape(nu + 1, L)
    quads, quad_ij = [], []
    for i in range(nu):
        for j in range(L):
            j2 = (j + 1) % L
            quads.append((vid[i, j], vid[i + 1, j], vid[i + 1, j2], vid[i, j2]))
            quad_ij.append((i, j, j2))
    caps, cap_c = [], []
    for i, flip in ((0, False), (nu, True)):
        c = len(V) + len(cap_c)
        cap_c.append(pos[i].mean(axis=0))
        for j in range(L):
            j2 = (j + 1) % L
            caps.append((c, vid[i, j2], vid[i, j]) if flip else (c, vid[i, j], vid[i, j2]))
    V = np.concatenate([V, np.array(cap_c)])
    kind_v = np.concatenate([kind.reshape(-1), [3, 3]])
    band_all = np.concatenate([band_v.reshape(-1), [0.0, 0.0]])
    bid_all = np.concatenate([bid_v.reshape(-1), [-1, -1]])
    groove_all = np.concatenate([groove.reshape(-1), [0.0, 0.0]])
    glow_all = np.concatenate([glow_m.reshape(-1), [0.0, 0.0]])
    rock_faces = quads + caps
    tris = np.array([(a, b, c) for a, b, c, d in quads] + [(a, c, d) for a, b, c, d in quads] + caps,
                    dtype=np.int64)
    edges = tri_edges(tris)
    nV = len(V)

    # ---- soften + surface lumps (face, lip and top only) -------------------------------
    if p.soften > 0:
        Vs = _taubin(V, edges, nV, int(p.soften))
        V = np.where((kind_v >= 3)[:, None], V, Vs)
    if p.roughness > 0:
        nrm = vertex_normals(V, tris)
        rs = p.rough_scale
        disp = np.zeros(nV)
        for i in range(nV):
            if kind_v[i] >= 3:
                continue
            x, y, z = V[i]
            disp[i] = dn.fbm(x / rs, y / rs, z / rs, 3) * 0.7
        V = V + nrm * (disp * p.roughness)[:, None]

    # ---- which faces are moss, patch, groove --------------------------------------------
    nq = len(quads)
    Q = np.array(quads, dtype=np.int64)
    qn = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]])
    qn /= np.maximum(np.linalg.norm(qn, axis=1, keepdims=True), 1e-9)
    qc = V[Q].mean(axis=1)
    qkind = np.array([max(kind[i, j], kind[i, j2]) for i, j, j2 in quad_ij])
    face_mat = np.zeros(len(rock_faces), dtype=np.int32)

    if p.patchwork > 0:
        for q in range(nq):
            b = bid_all[Q[q]]
            if qkind[q] == 0 and (b >= 0).all() and len(set(b)) == 1 \
                    and _hash01(int(b[0]), p.seed + 5) < p.patchwork:
                face_mat[q] = M_PATCH
    if p.groove_depth > 0 and p.groove_material:
        for q in range(nq):
            if groove_all[Q[q]].max() > 0.6:
                face_mat[q] = M_GROOVE
    moss_w = np.zeros(nV)
    if p.moss > 0:
        thr = 0.92 - 0.8 * p.moss_spread
        cnt = np.zeros(nV)
        for q in range(nq):
            if qkind[q] >= 3:
                continue
            cx, cy, cz = qc[q]
            score = qn[q, 2] + 0.3 * gn.n(cx / 2.0, cy / 2.0, cz / 2.0 + 9.0)
            gate = gn.n(cx / 5.0 + 50.0, cy / 5.0, cz / 5.0) + (p.moss * 1.6 - 0.8) + (0.35 if qkind[q] == 2 else 0.0)
            if score > thr and gate > 0 and cz > 0.15:
                face_mat[q] = M_SNOW if p.cover == "SNOW" else M_MOSS
                moss_w[Q[q]] += 1.0
            cnt[Q[q]] += 1.0
        moss_w = np.where(cnt > 0, moss_w / np.maximum(cnt, 1), 0.0)
        if p.moss_thickness > 0:
            nrm = vertex_normals(V, tris)
            V = V + nrm * (np.minimum(1.0, moss_w * 1.6) * p.moss_thickness)[:, None]

    # ---- rock UVs (world metres, before bending): u along the wall, v around the profile ---
    arc = np.zeros((nu + 1, L + 1))
    seg = np.linalg.norm(np.diff(np.concatenate([pos, pos[:, :1]], axis=1)[:, :, 1:], axis=1), axis=2)
    arc[:, 1:] = np.cumsum(seg, axis=1)
    loop_uvs = []
    for i in range(nu):
        for j in range(L):
            j2 = j + 1
            loop_uvs += [(xs[i], arc[i, j]), (xs[i + 1], arc[i + 1, j]),
                         (xs[i + 1], arc[i + 1, j2]), (xs[i], arc[i, j2])]
    for i, flip in ((0, False), (nu, True)):
        for j in range(L):
            j2 = (j + 1) % L
            a, b = (j2, j) if flip else (j, j2)
            cc = cap_c[0 if i == 0 else 1]
            loop_uvs += [(cc[1], cc[2]), (pos[i, a, 1], pos[i, a, 2]), (pos[i, b, 1], pos[i, b, 2])]
    loop_uvs = [(u * 0.5, v * 0.5) for u, v in loop_uvs]

    # ---- overgrowth geometry: rim tufts and hanging cords ---------------------------------
    ex = ([], [], [], [], [])          # verts, faces (local), uvs, cols, mats
    pal = (to_rgb(p.leaf_color_a), to_rgb(p.leaf_color_b), to_rgb(p.leaf_color_c))

    def pick_color():
        if rng.random() < p.accent:
            return pal[2] * rng.uniform(0.9, 1.08)
        return (pal[0] if rng.random() < 0.5 else pal[1]) * rng.uniform(0.9, 1.08)

    Vg = V[:(nu + 1) * L].reshape(nu + 1, L, 3)
    inner = [i for i in range(1, nu) if dmul[i] > 0.6] or list(range(1, nu))
    n_tufts = int(round(W / 10.0 * p.tufts * rng.uniform(0.8, 1.2)))
    for t in range(n_tufts):
        i = rng.choice(inner)
        size = p.tuft_size * rng.uniform(0.7, 1.3)
        rim = Vector(Vg[i, nf + nl].tolist())             # front edge of the top
        lift = p.drape_thickness if p.drape > 0 else 0.0
        cen = rim + Vector((0.0, size * 0.25, size * 0.15 + lift))
        nb_ = rng.randint(3, 6)
        balls = [(cen, size * 0.6)]
        for _ in range(nb_ - 1):
            d = random_unit(rng)
            d.z = abs(d.z) * 0.7
            d = (d + Vector((0.0, -0.5, 0.2))).normalized()
            balls.append((cen + d * size * rng.uniform(0.35, 0.55), size * rng.uniform(0.35, 0.55)))
        for bi, (bc, br) in enumerate(balls):
            rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
            _ball(ex, bc, br, rot, 0.18, gn, t * 13.0 + bi * 3.1, 1, pick_color(), M_TUFT)
    n_vines = int(round(W / 10.0 * p.vines * rng.uniform(0.8, 1.2)))
    braid = Rope(3, 0.8)
    vine_cols = []
    while len(vine_cols) < n_vines:
        i0 = rng.choice(inner)
        for _ in range(rng.randint(1, 3)):
            vine_cols.append(min(nu - 1, max(1, i0 + rng.randint(-3, 3))))
    for i in vine_cols[:n_vines]:
        r = p.vine_thickness * rng.uniform(0.8, 1.2)
        length = p.vine_length * rng.uniform(0.35, 1.0)
        off = rng.uniform(0.0, 100.0)
        top = Vector(Vg[i, nf + 1].tolist())
        path = [top + Vector((0.0, -(r + 0.05), 0.0))]
        for j in range(nf, -1, -1):
            pnt = Vg[i, j]
            if top.z - pnt[2] > length or pnt[2] < 0.3:
                break
            sway = 0.12 * gn.n(off, pnt[2] / 1.5, 61.0)
            q = Vector((pnt[0] + sway, pnt[1] - (r + 0.1), pnt[2]))
            if (q - path[-1]).length > 0.05:
                path.append(q)
        if len(path) >= 4:
            _cord(ex, path, r, braid, 9, pick_color(), M_VINE)

    # moss drape: a thick felt blanket over the top that hangs over the lip in jagged drips
    if p.drape > 0:
        nrm_r = vertex_normals(V[:nV], tris)
        Ng = nrm_r[:(nu + 1) * L].reshape(nu + 1, L, 3)
        j_back = nf + nl + nt
        M = max(12, int(round(26 * p.detail)))
        snow = p.cover == "SNOW"
        mc0 = to_rgb(p.snow_color if snow else p.moss_color)
        dmat = M_SNOW if snow else M_MOSS
        ev_, ef_, euv_, ecol_, emat_ = ex
        outer_ids, inner_ids, thick = [], [], []
        sub = 3 if snow else 1                              # finer columns so snow tongues come out round
        cols_x = []
        for i in range(nu):
            for f in range(sub):
                cols_x.append((i, f / sub))
        cols_x.append((nu - 1, 1.0))
        for i0, f in cols_x:
            i1 = min(nu, i0 + 1)
            x = lerp(xs[i0], xs[i1], f)
            fi = lerp(fade[i0], fade[i1], f)
            zt = lerp(ztop[i0], ztop[i1], f)
            tooth = abs(2.0 * ((x / 0.9 + 0.35 * gn.n(x / 2.0, 7.0, 0.0)) % 1.0) - 1.0)   # 1 at a drip
            if snow:                                       # rounded tongues of snow, not spikes
                dd = 1.0 - tooth
                tongue = math.sqrt(max(0.0, 1.0 - (dd / 0.62) ** 2))
                drip = p.drape_length * (0.12 + 0.88 * tongue)
            else:
                drip = p.drape_length * (0.2 + 0.8 * tooth ** 1.5)
            drip *= (0.85 + 0.3 * gn.n(x / 1.3, 3.0, 1.0)) * smoothstep(0.35, 0.8, fi)
            cov = smoothstep(-0.15, 0.15, gn.n(x / 5.0, 11.0, 0.0) + p.drape * 1.6 - 0.8)
            t_i = p.drape_thickness * cov * smoothstep(0.35, 0.8, fi)     # stop before the rounded shoulders
            zstop = zt - drip
            pts_c, nrm_c = [], []
            for j in range(j_back, -1, -1):
                q = Vector(Vg[i0, j].tolist()).lerp(Vector(Vg[i1, j].tolist()), f)
                nqv = Vector(Ng[i0, j].tolist()).lerp(Vector(Ng[i1, j].tolist()), f).normalized()
                if j <= nf and q.z < zstop and pts_c:
                    pr = pts_c[-1]
                    w = clamp((pr.z - zstop) / max(1e-6, pr.z - q.z))
                    pts_c.append(pr.lerp(q, w))
                    nrm_c.append(nrm_c[-1].lerp(nqv, w).normalized())
                    break
                pts_c.append(q)
                nrm_c.append(nqv)
            arc = [0.0]
            for a_, b_ in zip(pts_c, pts_c[1:]):
                arc.append(arc[-1] + (b_ - a_).length)
            total = max(arc[-1], 1e-6)
            col_ids, kk = [], 0
            for k in range(M):
                sk = total * k / (M - 1)
                while kk < len(arc) - 2 and arc[kk + 1] < sk:
                    kk += 1
                w = clamp((sk - arc[kk]) / max(1e-9, arc[kk + 1] - arc[kk])) if len(arc) > 1 else 0.0
                pos = pts_c[kk].lerp(pts_c[min(kk + 1, len(pts_c) - 1)], w)
                nm = nrm_c[kk].lerp(nrm_c[min(kk + 1, len(nrm_c) - 1)], w).normalized()
                lump = 1.0 + (0.1 if snow else 0.25) * gn.n(x / 0.6, sk / 0.6, 21.0)
                col_ids.append(len(ev_))
                ev_.append(tuple(pos + nm * (t_i * lump)))
                ecol_.append(mc0 * (0.8 + 0.3 * (gn.n(x / 0.8, sk / 0.8, 5.0) * 0.5 + 0.5)) * (1.0 - 0.25 * k / M))
                if k == M - 1:
                    inner_ids.append(len(ev_))
                    ev_.append(tuple(pos + nm * (t_i * 0.1)))
                    ecol_.append(mc0 * 0.6)
            outer_ids.append((col_ids, [total * k / (M - 1) for k in range(M)]))
            thick.append(t_i)
        cx_ = [lerp(xs[i0], xs[min(nu, i0 + 1)], f) for i0, f in cols_x]
        for i in range(len(cols_x) - 1):
            if thick[i] < 0.004 and thick[i + 1] < 0.004:
                continue
            (a_ids, a_s), (b_ids, b_s) = outer_ids[i], outer_ids[i + 1]
            for k in range(M - 1):
                ef_.append((a_ids[k], a_ids[k + 1], b_ids[k + 1], b_ids[k]))
                emat_.append(dmat)
                euv_.extend(((cx_[i] * 0.5, a_s[k] * 0.5), (cx_[i] * 0.5, a_s[k + 1] * 0.5),
                             (cx_[i + 1] * 0.5, b_s[k + 1] * 0.5), (cx_[i + 1] * 0.5, b_s[k] * 0.5)))
            ef_.append((a_ids[M - 1], inner_ids[i], inner_ids[i + 1], b_ids[M - 1]))   # thick felt edge
            emat_.append(dmat)
            euv_.extend(((cx_[i] * 0.5, 0.0), (cx_[i] * 0.5, 0.05), (cx_[i + 1] * 0.5, 0.05), (cx_[i + 1] * 0.5, 0.0)))

    ev, ef, euv, ecol, emat = ex
    if ev:
        V = np.concatenate([V, np.array(ev)])
        faces = rock_faces + [tuple(i + nV for i in f) for f in ef]
        loop_uvs = loop_uvs + euv
        face_mat = np.concatenate([face_mat, np.array(emat, dtype=np.int32)])
    else:
        faces = rock_faces
    nAll = len(V)

    # ---- bend around Z (back line becomes an arc) ----------------------------------------
    if abs(p.bend) > 0.5:
        R = W / math.radians(p.bend)
        th = V[:, 0] / R
        rad = R + V[:, 1]
        V = np.stack([rad * np.sin(th), -R + rad * np.cos(th), V[:, 2]], axis=1)

    # ---- colour ----------------------------------------------------------------------------
    VR = V[:nV]
    nrm = vertex_normals(VR, tris)
    lap = neighbor_average(VR, edges, nV) - VR
    el = np.linalg.norm(VR[edges[:, 0]] - VR[edges[:, 1]], axis=1).mean()
    conc = (lap * nrm).sum(axis=1) / max(el, 1e-9)
    for _ in range(2):
        conc = 0.5 * conc + 0.5 * neighbor_average(conc, edges, nV)
    conc = np.clip(conc / (np.percentile(np.abs(conc), 92) + 1e-9), -1.0, 1.0)

    patch_w = np.zeros(nV)
    for q in range(nq):
        if face_mat[q] == M_PATCH:
            patch_w[Q[q]] = 1.0

    ca, cb = to_rgb(p.color_a), to_rgb(p.color_b)
    gc, mc0, pc = to_rgb(p.groove_color), to_rgb(p.snow_color if p.cover == "SNOW" else p.moss_color), to_rgb(p.patch_color)
    cols = np.empty((nAll, 3))
    for i in range(nV):
        x, y, z = VR[i]
        m = cn.fbm(x / 4.0, y / 4.0, z / 4.0, 3)
        c = ca + (cb - ca) * clamp(0.5 + m * 0.9 * p.mottle)
        if p.layer_tint > 0:
            c = c * (1.0 + p.layer_tint * (_hash01(math.floor(band_all[i]) + 77, p.layer_seed) - 0.5))
        if p.block_tint > 0 and bid_all[i] >= 0:
            c = c * (1.0 + p.block_tint * 1.2 * (_hash01(int(bid_all[i]) + 13, p.seed) - 0.5))
        c = c * (0.93 + 0.14 * (cn.n(x / 0.6, y / 0.6, z / 0.6) * 0.5 + 0.5))
        if patch_w[i] > 0:
            c = pc * (0.9 + 0.2 * (cn.n(x / 0.8, y / 0.8, z / 0.8 + 7.0) * 0.5 + 0.5))
        cv = conc[i]
        if cv > 0:
            c = c * (1.0 - p.crevice * 0.7 * cv)
        else:
            c = c + (np.minimum(c * 1.4 + 0.04, 1.0) - c) * (p.edge_wear * -cv)
        if groove_all[i] > 0:
            c = c + (gc - c) * groove_all[i] ** 3
        if moss_w[i] > 0:
            mcol = mc0 * (0.8 + 0.4 * (cn.n(x / 0.8, y / 0.8, z / 0.8 + 3.0) * 0.5 + 0.5))
            c = c + (mcol - c) * min(1.0, moss_w[i] * 1.6)
        if kind_v[i] >= 3:
            c = c * 0.6                                   # hidden back / bottom
        c = c * (1.0 - p.ground_ao * 0.5 * (1.0 - smoothstep(-0.1, 1.6, z)))
        cols[i] = c
    if ev:
        cols[nV:] = np.array(ecol)

    glow = np.zeros((nAll, 3))
    if p.groove_glow > 0:
        glow[:nV] = glow_all[:, None] * gc[None, :] * p.groove_glow

    tri_total = len(tris) + sum(len(f) - 2 for f in faces[len(rock_faces):])
    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(cols, 0.0, 1.0),
        extra_colors={"Glow": glow},
        loop_uvs=np.array(loop_uvs, dtype=np.float32),
        face_mat=face_mat,
        face_smooth=np.full(len(faces), p.shading != "FLAT"),
        sharp_angle=math.radians(p.sharp_angle) if p.shading == "AUTO" else None,
        materials=MATERIALS,
        stats=dict(verts=nAll, tris=int(tri_total), tufts=n_tufts, cords=n_vines),
    )
