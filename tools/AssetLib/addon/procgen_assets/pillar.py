"""Kith pillars: element-specific puzzle pillars, each holding a crystal. Every element has a dormant
state and an active state (same silhouette, so the game can swap one for the other when the right Kith
wakes it):

  EMBER    stacked felt basalt columns on a ring of felt balls, a crater cup with a crystal;
           active: glowing lava seams down between the columns, sparks
  VERDANT  a twisted felt trunk on splayed roots, two branching hands cupping the crystal;
           active: vines wind up the trunk with felt leaves and white flowers, leaves sprout
  STORM    a stepped felt tower with a tall back fin and two horns holding the crystal;
           active: glowing yarn lightning wraps the tower, sparks
  TIDE     an S-shaped felt wave curling over the crystal, cattails and shells at its foot;
           active: a glowing channel runs down the wave, resin droplets
  GLOAM    two felt strands twisted together, splitting into crescent horns round the crystal;
           active: lavender wool wisps swirl round it, felt moths flutter out

Colours: COLOR_0. Glow (COLOR_1): the active crystal and the active effects. FX data (COLOR_2): R = 1 on
loose bits (sparks, droplets, moths), G = 0..1 from the ground up (for a fill-up animation when it wakes),
B = random per piece. Origin at the centre of the base on z = 0.
"""

import math
import random

import numpy as np
from mathutils import Vector

from .core import P, MeshResult, to_rgb, smoothstep, TAU
from .fx import _FB, _BAT
from .structure import _bevel_box, _revolve

KIND = "PILLAR"
LABEL = "Kith Pillar"
MATERIALS = ["PG_PillarFelt", "PG_PillarCrystal", "PG_PillarDetail", "PG_PillarGlow", "PG_FXDebris"]
M_FELT, M_CRYSTAL, M_DETAIL, M_GLOW, M_DEBRIS = range(5)

ELEMENTS = (("EMBER", "Ember", "Stacked felt basalt columns with a crater cup"),
            ("VERDANT", "Verdant", "Twisted felt trunk with two hands cupping the crystal"),
            ("STORM", "Storm", "Stepped felt tower with two horns"),
            ("TIDE", "Tide", "S-shaped felt wave curling over the crystal"),
            ("GLOAM", "Gloam", "Two twisted felt strands opening into crescent horns"))
STATES = (("DORMANT", "Dormant", "Asleep: no glow, no effects"),
          ("ACTIVE", "Active", "Woken: glowing crystal and the element's effects"))

PARAMS = [
    ("Pillar", [
        P("element", "Element", "ENUM", "EMBER", items=ELEMENTS),
        P("state", "State", "ENUM", "DORMANT", items=STATES),
        P("scale", "Scale", "FLOAT", 1.0, 0.2, 5.0, "Overall size (1 = about 2 m tall)"),
        P("effects", "Effect Amount", "FLOAT", 1.0, 0.0, 2.0, "Active: how much vine, lightning, wisp, spark"),
    ]),
    ("Colour", [
        P("color_a", "Felt A", "COLOR", "#2a2826"),
        P("color_b", "Felt B", "COLOR", "#5a5654"),
        P("accent", "Accent", "COLOR", "#6f8a3a"),
        P("crystal", "Crystal", "COLOR", "#7a1e14"),
        P("glow_color", "Glow", "COLOR", "#ff8a2a"),
    ]),
]

_COLS = {
    "EMBER": dict(color_a="#242220", color_b="#5c5856", accent="#c8642a", crystal="#7a1e14", glow_color="#ff8a2a"),
    "VERDANT": dict(color_a="#5a3e2a", color_b="#7a5a3e", accent="#6f8a3a", crystal="#2f5a30", glow_color="#7cff6a"),
    "STORM": dict(color_a="#5e6672", color_b="#7a828e", accent="#9aa2b0", crystal="#6a5a7a", glow_color="#c8d8ff"),
    "TIDE": dict(color_a="#a8ccc4", color_b="#d8e8e2", accent="#b8925a", crystal="#1f6a6a", glow_color="#5ff0d8"),
    "GLOAM": dict(color_a="#4a4258", color_b="#6a5e7e", accent="#b89ae0", crystal="#2e1a40", glow_color="#c8a0ff"),
}
PRESETS = {}
for _el, _name in (("EMBER", "Ember"), ("VERDANT", "Verdant"), ("STORM", "Storm"), ("TIDE", "Tide"), ("GLOAM", "Gloam")):
    PRESETS["%s Pillar" % _name] = dict(element=_el, state="DORMANT", **_COLS[_el])
    PRESETS["%s Pillar (Active)" % _name] = dict(element=_el, state="ACTIVE", **_COLS[_el])


# ---------------------------------------------------------------------------- shared

def _crystal(B, c, up, r, h, col, glow, H):
    """Pointed hexagonal crystal (crisp facets: resin is allowed sharp edges)."""
    up = up.normalized()
    u = up.orthogonal().normalized()
    v = up.cross(u)
    B.glow = tuple(float(x) for x in glow)
    B.cur = (0.0, min(1.0, c.z / H), 0.5)
    bot = B.add_v(c - up * (h * 0.22), col * 0.8)
    r0 = [B.add_v(c + (u * math.cos(TAU * i / 6) + v * math.sin(TAU * i / 6)) * r, col * (0.9 + 0.1 * (i % 2))) for i in range(6)]
    r1 = [B.add_v(c + up * (h * 0.62) + (u * math.cos(TAU * i / 6) + v * math.sin(TAU * i / 6)) * (r * 0.92),
                  col * (1.0 + 0.1 * (i % 2))) for i in range(6)]
    top = B.add_v(c + up * h, col * 1.15)
    for i in range(6):
        j = (i + 1) % 6
        B.add_f((bot, r0[j], r0[i]), M_CRYSTAL)
        B.add_f((r0[i], r0[j], r1[j], r1[i]), M_CRYSTAL)
        B.add_f((r1[i], r1[j], top), M_CRYSTAL)
    B.glow = (0.0, 0.0, 0.0)
    B.cur = (0.0, 0.0, 0.0)


def _spline(ctrl, n):
    """Catmull-Rom through control points."""
    out = []
    pts = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(ctrl[-1])
    return out


def _felt_cols(B, pts, ca, cb, moss=None, moss_amt=0.0):
    cols = []
    for q in pts:
        n = B.nz.n(q.x * 3.0, q.y * 3.0, q.z * 3.0)
        c = ca + (cb - ca) * (0.5 + 0.5 * n)
        if moss is not None and moss_amt > 0:
            m = smoothstep(0.1, 0.5, B.nz.n(q.x * 2.2 + 30, q.y * 2.2, q.z * 2.2)) * moss_amt
            c = c + (moss - c) * m
        cols.append(c)
    return cols


def _sparks(B, rng, centre, radius, height, n, cols, glow, H, mat=M_DEBRIS):
    for k in range(n):
        q = centre + Vector((rng.uniform(-1, 1) * radius, rng.uniform(-1, 1) * radius, rng.uniform(0.0, height)))
        B.chip(rng, q, rng.uniform(0.012, 0.03), cols[k % len(cols)], mat=mat, t=min(1.0, q.z / H), glow=glow)


def _flower(B, c, size, col, cc):
    for k in range(5):
        a = TAU * k / 5
        B.ball(c + Vector((math.cos(a), math.sin(a), 0.0)) * (size * 0.5), size * 0.36, M_DETAIL, col, lumps=0.05, squash=0.5, sub=0)
    B.ball(c + Vector((0, 0, size * 0.1)), size * 0.25, M_DETAIL, cc, lumps=0.05, sub=0)


# ---------------------------------------------------------------------------- pillars

def _ember(B, rng, p, s, active):
    ca, cb, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.glow_color)
    H = 1.55 * s
    for k in range(16):                                    # ring of felt balls at the foot
        a = TAU * k / 16 + rng.uniform(-0.05, 0.05)
        B.fuzzball(Vector((math.cos(a), math.sin(a), 0.0)) * (0.6 * s) + Vector((0, 0, 0.1 * s)), 0.15 * s,
                   (ca + (cb - ca) * 0.35) * rng.uniform(0.9, 1.1), M_FELT, spiky=0.35, squash=0.8, sub=1, t=0.05)
    tiers = [(0.47, 11, 0.5, 0.68), (0.34, 9, 0.85, 1.0), (0.2, 6, 1.12, 1.25)]
    col_angles = []
    for ring_r, n, h0, h1 in tiers:                        # hexagonal felt columns, grey at the foot
        ph = rng.uniform(0, TAU)
        for i in range(n):
            a = ph + TAU * i / n
            q = Vector((math.cos(a), math.sin(a), 0.0)) * (ring_r * s)
            h = s * rng.uniform(h0, h1)
            r = s * rng.uniform(0.1, 0.12)
            prof = [(False, lambda th, r=r: (r, 0.05 * s)), (False, lambda th, r=r, h=h: (r * 1.02, h * 0.45)),
                    (False, lambda th, r=r, h=h: (r, h - r * 0.4)), (False, lambda th, r=r, h=h: (r * 0.78, h - 0.02 * s)),
                    (True, lambda th, h=h: (0.0, h))]
            B.cur = (0.0, 0.3, rng.random())
            _revolve(B, q, prof, 6, M_FELT, lambda k, cb=cb, ca=ca: (cb * 0.85 if k == 0 else (ca + (cb - ca) * 0.25 if k == 1 else ca)) *
                     rng.uniform(0.92, 1.08))
            col_angles.append(a)
    crater = [(False, lambda th: (0.27 * s, 0.9 * s)), (False, lambda th: (0.28 * s, 1.42 * s)), (False, lambda th: (0.24 * s, 1.5 * s)),
              (False, lambda th: (0.18 * s, 1.48 * s)), (False, lambda th: (0.15 * s, 1.34 * s)), (True, lambda th: (0.0, 1.32 * s))]
    _revolve(B, Vector((0, 0, 0)), crater, 14, M_FELT, lambda k: ca * rng.uniform(0.9, 1.1))
    crys = to_rgb(p.crystal)
    _crystal(B, Vector((0, 0, 1.36 * s)), Vector((0, 0, 1)), 0.12 * s, 0.36 * s, gc * 1.0 if active else crys,
             gc * 1.0 if active else (0, 0, 0), H)
    if active:                                             # glowing lava seams down between the columns
        stops = (to_rgb("#ffe070"), gc, to_rgb("#c8341a"))
        for k in range(int(9 * p.effects)):
            a = rng.uniform(0, TAU)
            pts = []
            for i in range(12):
                t = i / 11
                z = (1.45 - 1.35 * t) * s
                rr = (0.29 + 0.33 * t) * s + 0.015 * s
                aa = a + 0.18 * math.sin(t * 9 + k)
                pts.append(Vector((math.cos(aa) * rr, math.sin(aa) * rr, z)))
            cols = [stops[0] + (stops[1] - stops[0]) * min(1.0, t * 2) if t < 0.5 else stops[1] + (stops[2] - stops[1]) * (t - 0.5) * 2
                    for t in [i / 11 for i in range(12)]]
            B.strand(pts, [0.025 * s] * 12, 5, M_GLOW, cols, [gc * (1.0 - 0.4 * (i / 11)) for i in range(12)],
                     [q.z / H for q in pts], rng.random(), fuzz=0.3)
        _sparks(B, rng, Vector((0, 0, 1.55 * s)), 0.25 * s, 0.6 * s, int(30 * p.effects), [to_rgb("#ffb040"), to_rgb("#ff7a2a")],
                gc, H)
    return H


def _verdant(B, rng, p, s, active):
    ca, cb, moss, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.accent), to_rgb(p.glow_color)
    H = 2.2 * s
    top_z = 1.35 * s
    for k in range(3):                                     # three felt strands twisted into a trunk
        pts = []
        for i in range(16):
            t = i / 15
            ang = TAU * k / 3 + t * TAU * 0.8
            ar = (0.1 + 0.16 * (1.0 - smoothstep(0.0, 0.25, t))) * s
            pts.append(Vector((math.cos(ang) * ar, math.sin(ang) * ar, t * top_z)))
        B.strand(pts, [0.12 * s * (1.0 - 0.2 * (i / 15)) for i in range(16)], 9, M_FELT, _felt_cols(B, pts, ca, cb, moss, 0.6),
                 [(0, 0, 0)] * 16, [q.z / H for q in pts], rng.random(), fuzz=0.12)
    for k in range(6):                                     # splayed roots
        a = TAU * k / 6 + rng.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        L = s * rng.uniform(0.6, 0.85)
        pts = [d * (0.12 * s) + Vector((0, 0, 0.3 * s)), d * (0.3 * s) + Vector((0, 0, 0.1 * s)), d * (0.6 * L) + Vector((0, 0, 0.05 * s)),
               d * L + Vector((0, 0, 0.06 * s))]
        pts = _spline(pts, 4)
        B.strand(pts, [0.09 * s * (1.0 - 0.75 * i / (len(pts) - 1)) + 0.012 * s for i in range(len(pts))], 7, M_FELT,
                 _felt_cols(B, pts, ca, cb, moss, 0.5), [(0, 0, 0)] * len(pts), [0.02] * len(pts), rng.random(), fuzz=0.12)
    crys_c = Vector((0, 0, 1.78 * s))
    hand_tips = []
    for sx in (-1, 1):                                     # two branching hands cupping the crystal
        ctrl = [Vector((sx * 0.06 * s, 0, top_z - 0.1 * s)), Vector((sx * 0.25 * s, 0, top_z + 0.2 * s)),
                Vector((sx * 0.33 * s, 0.03 * s, 1.78 * s)), Vector((sx * 0.3 * s, 0.0, 2.05 * s)), Vector((sx * 0.17 * s, -0.02 * s, 2.2 * s))]
        pts = _spline(ctrl, 4)
        B.strand(pts, [0.1 * s * (1.0 - 0.7 * i / (len(pts) - 1)) + 0.02 * s for i in range(len(pts))], 8, M_FELT,
                 _felt_cols(B, pts, ca, cb, moss, 0.45), [(0, 0, 0)] * len(pts), [q.z / H for q in pts], rng.random(), fuzz=0.12)
        for f in range(4):                                 # finger twigs curling in toward the crystal
            i = int(len(pts) * (0.45 + 0.13 * f))
            base = pts[min(i, len(pts) - 1)]
            toward = (crys_c - base)
            toward.z = 0.0
            toward = toward.normalized() if toward.length > 1e-6 else Vector((-sx, 0, 0))
            d = (toward * 0.6 + Vector((0, rng.uniform(-0.6, 0.6), 0.8))).normalized()
            fp = [base, base + d * (0.12 * s), base + d * (0.22 * s) + toward * (0.06 * s), base + d * (0.26 * s) + toward * (0.12 * s) - Vector((0, 0, 0.03 * s))]
            fp = _spline(fp, 3)
            B.strand(fp, [0.04 * s * (1.0 - 0.7 * j / (len(fp) - 1)) + 0.006 * s for j in range(len(fp))], 6, M_FELT,
                     _felt_cols(B, fp, ca, cb, moss, 0.3), [(0, 0, 0)] * len(fp), [q.z / H for q in fp], rng.random(), fuzz=0.1)
            hand_tips.append(fp[-1])
    crys = to_rgb(p.crystal)
    _crystal(B, crys_c, Vector((0, 0, 1)), 0.1 * s, 0.34 * s, gc * 0.9 if active else crys, gc if active else (0, 0, 0), H)
    leaf_c = to_rgb("#b8743a")
    for k in range(6):                                     # fallen felt leaves round the foot
        a = rng.uniform(0, TAU)
        q = Vector((math.cos(a), math.sin(a), 0.0)) * (s * rng.uniform(0.25, 0.55)) + Vector((0, 0, 0.03 * s))
        B.leaf(q, Vector((math.cos(a + 1), math.sin(a + 1), 0.05)), 0.16 * s, leaf_c * rng.uniform(0.85, 1.1), t=0.0)
    if active:                                             # vines wind up the trunk, leaves and flowers open
        green = to_rgb("#5ec850")
        for v in range(2):
            pts = []
            for i in range(30):
                t = i / 29
                ang = v * math.pi + t * TAU * 2.2
                ar = (0.22 + 0.08 * (1.0 - t)) * s
                pts.append(Vector((math.cos(ang) * ar, math.sin(ang) * ar, (0.08 + 1.4 * t) * s)))
            B.strand(pts, [0.022 * s] * 30, 5, M_GLOW, [green * 0.9] * 30, [gc * 0.6] * 30, [q.z / H for q in pts], rng.random())
            for i in range(2, 30, 3):
                B.leaf(pts[i], Vector((pts[i].x, pts[i].y, 0.6)), 0.12 * s, green * rng.uniform(0.85, 1.05), t=pts[i].z / H)
                if i % 6 == 2:
                    _flower(B, pts[i] + Vector((pts[i].x, pts[i].y, 0.0)).normalized() * 0.04 * s, 0.07 * s, to_rgb("#f6f2e6"),
                            to_rgb("#e8c040"))
        for q in hand_tips:
            B.leaf(q, Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 1.0)), 0.13 * s, green * 1.05, t=q.z / H)
        _sparks(B, rng, Vector((0, 0, 0.3 * s)), 0.7 * s, 1.9 * s, int(28 * p.effects), [to_rgb("#e8ffb0"), to_rgb("#f6f2e6")], gc * 0.8, H)
    return H


def _storm(B, rng, p, s, active):
    ca, cb, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.glow_color)
    H = 2.6 * s
    fin_y = 0.1 * s
    B.cur = (0.0, 0.4, 0.3)
    _bevel_box(B, Vector((0, fin_y, 1.05 * s)), 0.22 * s, 0.13 * s, 1.05 * s, 0.05 * s, cb, M_FELT)   # the tall back fin
    steps = [(0.34, 0.24, 0.26, 0.26), (0.3, 0.22, 0.24, 0.74), (0.26, 0.2, 0.22, 1.18), (0.21, 0.17, 0.2, 1.56), (0.15, 0.14, 0.17, 1.9)]
    for k, (hx, hy, hz, zc) in enumerate(steps):           # stepped felt blocks in front of it
        B.cur = (0.0, zc * s / H, rng.random())
        _bevel_box(B, Vector((rng.uniform(-0.02, 0.02) * s, fin_y - 0.1 * s - 0.03 * s * k, zc * s)), hx * s, hy * s, hz * s,
                   0.05 * s, (ca + (cb - ca) * (0.3 + 0.12 * k)) * rng.uniform(0.94, 1.06), M_FELT)
    tops = []
    for sx in (-1, 1):                                     # two felt horns
        pts = _spline([Vector((sx * 0.13 * s, fin_y, 1.95 * s)), Vector((sx * 0.14 * s, fin_y, 2.25 * s)),
                       Vector((sx * 0.1 * s, fin_y, 2.55 * s)), Vector((sx * 0.07 * s, fin_y, 2.72 * s))], 4)
        B.strand(pts, [0.085 * s * (1.0 - 0.85 * i / (len(pts) - 1)) + 0.006 * s for i in range(len(pts))], 7, M_FELT,
                 _felt_cols(B, pts, ca, cb), [(0, 0, 0)] * len(pts), [q.z / H for q in pts], rng.random(), fuzz=0.1)
        tops.append(pts[-1])
    crys = to_rgb(p.crystal)
    c = Vector((0, fin_y, 2.3 * s))
    _crystal(B, c - Vector((0, 0, 0.08 * s)), Vector((0, 0, 1)), 0.07 * s, 0.3 * s, to_rgb("#e8f0ff") if active else crys,
             gc if active else (0, 0, 0), H)
    if active:                                             # glowing yarn lightning wraps the tower
        white = to_rgb("#f0f4ff")
        for b in range(int(3 * p.effects)):
            pts = []
            ph = rng.uniform(0, TAU)
            for i in range(26):
                t = i / 25
                ang = ph + t * TAU * 1.4 * (1 if b % 2 else -1)
                rr = (0.42 - 0.18 * t) * s + rng.uniform(-0.05, 0.05) * s
                pts.append(Vector((math.cos(ang) * rr, fin_y - 0.05 * s + math.sin(ang) * rr, (2.45 - 2.3 * t) * s + rng.uniform(-0.05, 0.05) * s)))
            B.strand(pts, [0.014 * s] * 26, 4, M_GLOW, [white] * 26, [gc] * 26, [q.z / H for q in pts], rng.random(), caps=False)
            for j in range(3, 24, 6):                      # little forks
                d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 0.3))).normalized()
                fp = [pts[j], pts[j] + d * 0.08 * s + Vector((0, 0, -0.03 * s)), pts[j] + d * 0.16 * s]
                B.strand(fp, [0.009 * s] * 3, 4, M_GLOW, [white] * 3, [gc] * 3, [q.z / H for q in fp], rng.random(), caps=False)
        _sparks(B, rng, Vector((0, fin_y, 0.2 * s)), 0.55 * s, 2.4 * s, int(40 * p.effects), [white, to_rgb("#a8c0ff")], gc, H)
    return H


def _tide(B, rng, p, s, active):
    ca, cb, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.glow_color)
    H = 1.95 * s
    B.fuzzball(Vector((0.02 * s, 0, 0.06 * s)), 0.42 * s, ca * 0.95, M_FELT, spiky=0.1, squash=0.22, sub=2, t=0.02)
    ctrl = [Vector((0.06, 0, 0.12)), Vector((0.08, 0, 0.5)), Vector((-0.1, 0, 0.92)), Vector((-0.17, 0, 1.32)), Vector((-0.05, 0, 1.66)),
            Vector((0.18, 0, 1.8)), Vector((0.33, 0, 1.66)), Vector((0.3, 0, 1.48)), Vector((0.2, 0, 1.47))]
    spine = _spline([q * s for q in ctrl], 5)
    n = len(spine)
    radii = []
    for i in range(n):
        t = i / (n - 1)
        radii.append(s * (0.3 * (1.0 - t) ** 1.3 + 0.13 * (1.0 - smoothstep(0.75, 1.0, t)) + 0.025))
    cols = [(ca + (cb - ca) * smoothstep(0.1, 0.8, q.z / H)) * (0.95 + 0.05 * B.nz.n(q.x * 3, q.y * 3, q.z * 3)) for q in spine]
    B.strand(spine, radii, 12, M_FELT, cols, [(0, 0, 0)] * n, [q.z / H for q in spine], 0.5, fuzz=0.05)
    crys = to_rgb(p.crystal)
    _crystal(B, Vector((0.13 * s, -0.1 * s, 1.47 * s)), Vector((0.3, -0.35, 1.0)), 0.09 * s, 0.24 * s, gc if active else crys,
             gc if active else (0, 0, 0), H)
    straw, head = to_rgb("#c8a070"), to_rgb(p.accent) * 0.85
    for k in range(5):                                     # cattails at the foot
        b = Vector((-0.28 * s + rng.uniform(-0.06, 0.06) * s, -0.12 * s + rng.uniform(-0.06, 0.06) * s, 0.05 * s))
        h = s * rng.uniform(0.5, 0.78)
        top = b + Vector((rng.uniform(-0.05, 0.05) * s, rng.uniform(-0.05, 0.05) * s, h))
        B.strand([b, b.lerp(top, 0.5), top], [0.008 * s] * 3, 4, M_DETAIL, [straw] * 3, [(0, 0, 0)] * 3, [0.1, 0.2, 0.3], 0.0)
        hp = [b.lerp(top, 0.72), b.lerp(top, 0.8), b.lerp(top, 0.92)]
        B.strand(hp, [0.025 * s, 0.03 * s, 0.022 * s], 6, M_DETAIL, [head] * 3, [(0, 0, 0)] * 3, [0.3] * 3, 0.0)
    shell = to_rgb("#f0e6d6")
    for k in range(3):                                     # scallop shells
        c = Vector((-0.16 * s + 0.1 * s * k, -0.3 * s, 0.07 * s))
        vb = len(B.V)
        B.cur = (0.0, 0.03, 0.2)
        for i in range(9):
            a = -1.2 + 2.4 * i / 8
            for rr in (0.0, 0.07 * s):
                B.add_v(c + Vector((math.sin(a) * rr, -math.cos(a) * rr * 0.5, 0.02 * s * (1 - rr / (0.07 * s)) + 0.01 * s * abs(math.sin(a * 7)))), shell)
        for i in range(8):
            B.add_f((vb + 2 * i, vb + 2 * i + 1, vb + 2 * i + 3, vb + 2 * i + 2), M_DETAIL)
        B.cur = (0.0, 0.0, 0.0)
    if active:                                             # a glowing channel runs down the face of the wave
        chan = []
        for i in range(0, int(n * 0.78)):
            q = spine[n - 1 - int(n * 0.22) - i] if n - 1 - int(n * 0.22) - i >= 0 else spine[0]
            chan.append(q + Vector((0, -1, 0)) * radii[n - 1 - int(n * 0.22) - i] * 0.96)
        if len(chan) > 2:
            B.strand(chan, [0.022 * s] * len(chan), 5, M_GLOW, [gc] * len(chan), [gc] * len(chan), [q.z / H for q in chan], 0.3)
        for k in range(int(35 * p.effects)):               # resin droplets
            q = Vector((rng.uniform(-0.5, 0.6), rng.uniform(-0.4, 0.4), rng.uniform(0.3, 2.0))) * s
            B.fuzzball(q, s * rng.uniform(0.01, 0.025), to_rgb("#d8f8f4"), M_DEBRIS, spiky=0.0, t=q.z / H, loose=1.0,
                       rnd=rng.random(), glow=gc * 0.5, sub=1)
    return H


def _gloam(B, rng, p, s, active):
    ca, cb, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.glow_color)
    H = 2.3 * s
    twist_top = 1.55 * s
    for k in range(2):                                     # two strands, legs apart at the foot, twisted, then horns
        sx = 1 if k == 0 else -1
        pts = []
        for i in range(20):
            t = i / 19
            ang = k * math.pi + t * TAU * 0.85
            ar = (0.1 + 0.1 * (1.0 - smoothstep(0.0, 0.3, t))) * s
            pts.append(Vector((math.cos(ang) * ar, math.sin(ang) * ar * 0.8, t * twist_top)))
        last = pts[-1]
        horn = _spline([last, Vector((sx * 0.26 * s, 0, 1.85 * s)), Vector((sx * 0.33 * s, 0, 2.1 * s)), Vector((sx * 0.22 * s, 0, 2.3 * s))], 4)
        if (horn[1] - last).dot(Vector((sx, 0, 0))) < 0:
            horn = [Vector((-q.x, q.y, q.z)) for q in horn]
        path = pts + horn[1:]
        m = len(path)
        radii = [s * (0.13 if i < 20 else 0.13 * (1.0 - (i - 19) / (m - 19)) + 0.012) for i in range(m)]
        cols = []
        for i, q in enumerate(path):                        # dark streaks along the felt
            streak = 0.5 + 0.5 * math.sin(i * 0.9 + k * 2)
            cols.append((ca + (cb - ca) * (0.4 + 0.3 * streak)) * (0.92 + 0.1 * B.nz.n(q.x * 4, q.y * 4, q.z * 4)))
        B.strand(path, radii, 9, M_FELT, cols, [(0, 0, 0)] * m, [q.z / H for q in path], rng.random(), fuzz=0.08)
    crys = to_rgb(p.crystal)
    _crystal(B, Vector((0, 0, 1.78 * s)), Vector((0, 0, 1)), 0.085 * s, 0.3 * s, to_rgb("#d8c0ff") if active else crys,
             gc if active else (0, 0, 0), H)
    if active:                                             # lavender wool wisps swirl round it, felt moths flutter out
        lav = to_rgb(p.accent)
        for w in range(int(4 * p.effects)):
            pts = []
            ph = rng.uniform(0, TAU)
            for i in range(24):
                t = i / 23
                ang = ph + t * TAU * 1.1
                rr = (0.3 + 0.15 * math.sin(t * 5 + w)) * s
                pts.append(Vector((math.cos(ang) * rr, math.sin(ang) * rr, (0.15 + 1.3 * t) * s)))
            B.strand(pts, [0.04 * s * math.sin(math.pi * (i / 23)) + 0.008 * s for i in range(24)], 6, M_GLOW,
                     [lav * rng.uniform(0.9, 1.1)] * 24, [gc * 0.45] * 24, [q.z / H for q in pts], rng.random(), fuzz=0.6)
        poly = _BAT + [(-x, y) for x, y in reversed(_BAT[1:-1])]
        for k in range(int(8 * p.effects)):
            q = Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.5, 0.5), rng.uniform(0.9, 2.3))) * s
            size = s * rng.uniform(0.05, 0.08)
            fwd = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 0.5))).normalized()
            up = Vector((0, 0, 1))
            side = up.cross(fwd).normalized() if up.cross(fwd).length > 1e-6 else Vector((1, 0, 0))
            B.cur = (1.0, q.z / H, rng.random())
            B.prism([(x * size, y * size) for x, y in poly], q, side, fwd, side.cross(fwd), size * 0.08, M_DEBRIS,
                    lav * rng.uniform(0.7, 1.0))
            B.cur = (0.0, 0.0, 0.0)
    return H


_BUILD = {"EMBER": _ember, "VERDANT": _verdant, "STORM": _storm, "TIDE": _tide, "GLOAM": _gloam}


def generate(p):
    rng = random.Random(int(p.seed))
    B = _FB(int(p.seed))
    _BUILD[p.element](B, rng, p, p.scale, p.state == "ACTIVE")
    V = np.array(B.V, dtype=float)
    uvs = []
    for f in B.F:
        pts = V[list(f)]
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        ax = int(np.argmax(np.abs(n)))
        a, b = ((1, 2), (0, 2), (0, 1))[ax]
        uvs.extend((float(q[a]) * 2.0, float(q[b]) * 2.0) for q in pts)
    return MeshResult(
        verts=V,
        faces=B.F,
        vert_colors=np.clip(np.array(B.C, dtype=float), 0.0, 1.0),
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(B.M, dtype=np.int32),
        face_smooth=np.array([m not in (M_CRYSTAL, M_DEBRIS) for m in B.M], dtype=bool),
        materials=MATERIALS,
        extra_colors={"Glow": np.clip(np.array(B.G, dtype=float), 0.0, 1.0),
                      "FX": np.clip(np.array(B.D, dtype=float), 0.0, 1.0)},
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in B.F)), element=p.element, state=p.state),
    )
