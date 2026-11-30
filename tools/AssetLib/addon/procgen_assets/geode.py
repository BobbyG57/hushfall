"""Stitched geode generator: halved felt geodes.

A lumpy felt shell cut in half. The cut face shows rolled felt bands in
rings (outer shell colour, then darker and lighter layers), stepping down into
a hollow bowl lined with small felt balls / beads that can glow.

Felt form rules: every band is a rounded roll, the shell is soft and lumpy,
nothing crisp.

Material slots:
  PG_GeodeShell   outside of the shell
  PG_GeodeBand    the rolled bands on the cut face
  PG_GeodeCavity  the hollow
  PG_GeodeBead    felt balls lining the hollow (glow)

Origin: centre of the geode on the ground. Tilt 0 lies cut-face up; 90 stands
on edge facing -Y.
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector

from .core import P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, random_unit, TAU
from .cliff import _ball

KIND = "GEODE"
LABEL = "Geode"
MATERIALS = ["PG_GeodeShell", "PG_GeodeBand", "PG_GeodeCavity", "PG_GeodeBead"]
M_SHELL, M_BAND, M_CAVITY, M_BEAD = range(4)

FORMS = (("HALF", "Half", "One halved geode"),
         ("PAIR", "Pair", "Both halves side by side"))

PARAMS = [
    ("Shape", [
        P("form", "Form", "ENUM", "HALF", items=FORMS),
        P("size", "Size", "FLOAT", 0.8, 0.1, 6.0, "Width of the geode (m)"),
        P("aspect", "Aspect", "FLOAT", 0.8, 0.4, 1.0, "Oval: depth across relative to width"),
        P("depth", "Shell Depth", "FLOAT", 0.55, 0.2, 1.2, "How deep the shell is, relative to its radius"),
        P("lumps", "Lumpiness", "FLOAT", 0.1, 0.0, 0.4, "Soft lumpy outline and shell"),
        P("tilt", "Tilt", "FLOAT", 50.0, 0.0, 90.0, "0 lies cut-face up, 90 stands on edge"),
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Mesh density"),
    ]),
    ("Bands", [
        P("bands", "Bands", "INT", 3, 1, 6, "Rolled felt rings on the cut face"),
        P("band_width", "Band Width", "FLOAT", 0.42, 0.15, 0.7, "Share of the radius taken by the bands"),
        P("band_height", "Band Roll", "FLOAT", 0.11, 0.0, 0.2, "How round each band is, relative to the radius"),
        P("cavity_depth", "Hollow Depth", "FLOAT", 0.4, 0.1, 0.9, "Depth of the hollow, relative to the radius"),
    ]),
    ("Beads", [
        P("beads", "Beads", "INT", 60, 0, 300, "Felt balls lining the hollow"),
        P("bead_size", "Bead Size", "FLOAT", 0.075, 0.02, 0.2, "Relative to the radius"),
        P("bead_vary", "Bead Variety", "FLOAT", 0.35, 0.0, 0.8, "Size variation"),
        P("glow", "Glow", "FLOAT", 0.5, 0.0, 1.0, "Beads glow (Glow attribute)"),
    ]),
    ("Color", [
        P("shell_color", "Shell", "COLOR", "#77706a"),
        P("band_a", "Band A", "COLOR", "#3b2238"),
        P("band_b", "Band B", "COLOR", "#e6d9c0"),
        P("band_c", "Band C", "COLOR", "#5c3a6c"),
        P("cavity_color", "Hollow", "COLOR", "#4a2a38"),
        P("bead_a", "Bead A", "COLOR", "#f2a32e"),
        P("bead_b", "Bead B", "COLOR", "#e5652a"),
        P("bead_c", "Bead C", "COLOR", "#f5d35a"),
        P("glow_color", "Glow Colour", "COLOR", "#ffb050"),
    ]),
]

PRESETS = {
    "Ember Geode": {},
    "Amethyst Geode": dict(bead_a="#9b4f9a", bead_b="#c46aa8", bead_c="#e3a0c0", band_c="#6a3a7a",
                           cavity_color="#3a2238", glow_color="#e08ad0"),
    "Gloam Geode": dict(shell_color="#3e3854", band_a="#221a3a", band_b="#8fd8d0", band_c="#4f3f8a",
                        cavity_color="#1e1830", bead_a="#6a4fd8", bead_b="#3fc8c0", bead_c="#9ef0ff",
                        glow=0.8, glow_color="#8fe8ff"),
    "Geode Pair": dict(form="PAIR"),
    "Standing Geode": dict(tilt=85.0, size=1.2),
    "Giant Geode": dict(size=2.4, beads=180, bead_size=0.05, bands=4, tilt=70.0),
}


def _half(p, rng, nz, out, glow, R0, seed_off):
    """One halved geode in local space: cut face at z = 0, hollow opening toward +z."""
    verts, faces, uvs, cols, mats = out
    start = len(verts)
    nth = max(24, int(round(40 * p.detail)))
    bands = int(p.bands)
    bw = p.band_width / bands
    fc = 1.0 - p.band_width
    bh = p.band_height * R0
    step = bh * 0.45
    Rx, Ry = R0, R0 * p.aspect

    def rim(th):
        base = 1.0 / math.sqrt((math.cos(th) / Rx) ** 2 + (math.sin(th) / Ry) ** 2)
        return base * (1.0 + p.lumps * nz.n(math.cos(th) * 1.4 + seed_off, math.sin(th) * 1.4, 0.0))

    band_cols = [to_rgb(p.shell_color), to_rgb(p.band_a), to_rgb(p.band_b), to_rgb(p.band_c)]
    cav_col = to_rgb(p.cavity_color)
    cav_d = p.cavity_depth * R0
    floor0 = -bands * step

    # --- cut face: rings from the rim inward (bands, then the hollow), then a pole
    rings_fr = []                       # (fraction of rim radius, z, colour, material)
    per = max(3, int(round(4 * p.detail)))
    for k in range(bands):
        for s in range(per):
            u = s / per
            fr = 1.0 - (k + u) * bw
            z = bh * math.sin(math.pi * u) ** 0.6 - k * step
            rings_fr.append((fr, z, band_cols[k] if k < 4 else band_cols[1 + (k - 1) % 3], M_BAND))
    nc = max(5, int(round(8 * p.detail)))
    for s in range(nc + 1):
        t = s / nc
        fr = fc * (1.0 - t)
        z = floor0 - cav_d * math.sqrt(max(0.0, 1.0 - (1.0 - t) ** 2)) if t > 0 else floor0
        rings_fr.append((max(fr, 1e-4), z, cav_col, M_CAVITY))
    ring_ids = []
    for fr, z, col, mat in rings_fr[:-1]:
        ids = []
        for j in range(nth):
            th = TAU * j / nth
            r = rim(th) * fr
            ids.append(len(verts))
            verts.append((r * math.cos(th), r * math.sin(th), z))
            cols.append(col * (0.92 + 0.12 * (nz.n(math.cos(th) * 3 + seed_off, math.sin(th) * 3, fr * 4) * 0.5 + 0.5)))
            glow.append(0.0)
        ring_ids.append(ids)
    pole = len(verts)
    verts.append((0.0, 0.0, rings_fr[-1][1]))
    cols.append(cav_col * 0.8)
    glow.append(0.0)
    for i in range(len(ring_ids) - 1):
        a_ids, b_ids = ring_ids[i], ring_ids[i + 1]
        mat = rings_fr[i][3] if rings_fr[i][3] == rings_fr[i + 1][3] else rings_fr[i + 1][3]
        for j in range(nth):
            j2 = (j + 1) % nth
            faces.append((a_ids[j], a_ids[j2], b_ids[j2], b_ids[j]))
            mats.append(mat)
            uvs.extend(((verts[a_ids[j]][0], verts[a_ids[j]][1]), (verts[a_ids[j2]][0], verts[a_ids[j2]][1]),
                        (verts[b_ids[j2]][0], verts[b_ids[j2]][1]), (verts[b_ids[j]][0], verts[b_ids[j]][1])))
    last = ring_ids[-1]
    for j in range(nth):
        j2 = (j + 1) % nth
        faces.append((last[j], last[j2], pole))
        mats.append(M_CAVITY)
        uvs.extend(((0, 0), (0, 0), (0, 0)))

    # --- shell: from the rim down to a bottom pole, soft and lumpy
    C = p.depth * R0
    ns = max(5, int(round(8 * p.detail)))
    shell = [ring_ids[0]]
    shell_col = band_cols[0]
    for k in range(1, ns + 1):
        phi = (k / ns) * math.pi / 2
        if k == ns:
            break
        ids = []
        for j in range(nth):
            th = TAU * j / nth
            r = rim(th) * math.cos(phi)
            lump = 1.0 + p.lumps * 0.8 * nz.n(math.cos(th) * 2 + seed_off, math.sin(th) * 2, phi * 2)
            ids.append(len(verts))
            verts.append((r * math.cos(th) * lump, r * math.sin(th) * lump, -C * math.sin(phi) * lump))
            cols.append(shell_col * (0.85 + 0.25 * (nz.n(math.cos(th) * 4, math.sin(th) * 4, phi * 3 + seed_off) * 0.5 + 0.5)))
            glow.append(0.0)
        shell.append(ids)
    bot = len(verts)
    verts.append((0.0, 0.0, -C))
    cols.append(shell_col * 0.8)
    glow.append(0.0)
    for k in range(len(shell) - 1):
        a_ids, b_ids = shell[k], shell[k + 1]
        for j in range(nth):
            j2 = (j + 1) % nth
            faces.append((a_ids[j], b_ids[j], b_ids[j2], a_ids[j2]))
            mats.append(M_SHELL)
            uvs.extend(((j / nth * 3, k * 0.3), (j / nth * 3, (k + 1) * 0.3), ((j + 1) / nth * 3, (k + 1) * 0.3), ((j + 1) / nth * 3, k * 0.3)))
    lastr = shell[-1]
    for j in range(nth):
        j2 = (j + 1) % nth
        faces.append((lastr[j], bot, lastr[j2]))
        mats.append(M_SHELL)
        uvs.extend(((0, 0), (0, 0), (0, 0)))

    # --- beads packed into the hollow
    pal = (to_rgb(p.bead_a), to_rgb(p.bead_b), to_rgb(p.bead_c))
    br0 = p.bead_size * R0
    placed = []
    tries = 0
    while len(placed) < int(p.beads) and tries < int(p.beads) * 25:
        tries += 1
        s = math.sqrt(rng.random()) * 0.95
        th = rng.uniform(0.0, TAU)
        rad = br0 * rng.uniform(1.0 - p.bead_vary, 1.0 + p.bead_vary * 0.5)
        fr = fc * s
        x, y = rim(th) * fr * math.cos(th), rim(th) * fr * math.sin(th)
        z = floor0 - cav_d * math.sqrt(max(0.0, 1.0 - s * s))
        inward = Vector((-x, -y, 0.0))
        c = Vector((x, y, z)) + Vector((0.0, 0.0, rad * 0.55)) + (inward.normalized() * rad * 0.35 * s if inward.length > 1e-6 else Vector())
        if any((c - q).length < (rad + qr) * 0.85 for q, qr in placed):
            continue
        placed.append((c, rad))
    for bi, (c, rad) in enumerate(placed):
        g0 = len(verts)
        col = pal[rng.randrange(3)] * rng.uniform(0.9, 1.08)
        rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
        _ball(out, c, rad, rot, 0.08, nz, bi * 1.7 + seed_off, 1, col, M_BEAD)
        glow.extend([p.glow * rng.uniform(0.7, 1.0)] * (len(verts) - g0))
    return start


def _place(verts, start, tilt, yaw, offset):
    """Tilt about X (opening turns toward -Y), turn about Z, then move."""
    Rt = Matrix.Rotation(math.radians(tilt), 3, "X")
    Rz = Matrix.Rotation(yaw, 3, "Z")
    for i in range(start, len(verts)):
        v = Rz @ (Rt @ Vector(verts[i])) + offset
        verts[i] = tuple(v)


def generate(p):
    rng = random.Random(int(p.seed))
    nz = Noise(p.seed + 9)
    out = ([], [], [], [], [])
    glow = []
    verts = out[0]
    R0 = p.size * 0.5
    halves = [(R0, p.tilt, 0.0, Vector((0.0, 0.0, 0.0)), 0.0)]
    if p.form == "PAIR":
        halves = [(R0, p.tilt, math.radians(rng.uniform(-15, 15)), Vector((-R0 * 1.05, 0.0, 0.0)), 0.0),
                  (R0 * rng.uniform(0.8, 0.95), p.tilt * 0.35, math.radians(rng.uniform(-20, 20)),
                   Vector((R0 * 1.1, R0 * 0.15, 0.0)), 37.0)]
    for R, tilt, yaw, off, so in halves:
        s = _half(p, rng, nz, out, glow, R, so)
        _place(verts, s, tilt, yaw, Vector((0.0, 0.0, 0.0)))
        zmin = min(v[2] for v in verts[s:])
        _place(verts, s, 0.0, 0.0, off + Vector((0.0, 0.0, -zmin - 0.04 * R)))
    verts, faces, uvs, cols, mats = out
    V = np.array(verts, dtype=float)
    gl = to_rgb(p.glow_color)
    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(np.array(cols, dtype=float), 0.0, 1.0),
        extra_colors={"Glow": np.clip(np.array(glow, dtype=float)[:, None] * gl[None, :], 0.0, 1.0)},
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(mats, dtype=np.int32),
        face_smooth=np.ones(len(faces), dtype=bool),
        materials=MATERIALS,
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in faces))),
    )
