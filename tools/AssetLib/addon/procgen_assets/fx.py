"""Effects generator: Bond Art and projectile effects made the way a stop-motion crew would make them,
from teased wool, felt, yarn, cut-paper confetti and clear resin beads.

Each effect is one mesh. The engine animates it; the mesh carries what it needs:
  COLOR_0  colour (felt/yarn tint)
  COLOR_1  glow mask (Glow): hot or charged parts, for emission
  COLOR_2  FX data (FX): R = 1 on loose bits (confetti, clods, sparks, beads, bats) so a shader or
           particle system can scatter them; G = 0..1 along the effect (from the emitter or the ground
           up) for grow-in, scroll and dissolve; B = a random value per piece for flicker and offsets

Directions: projectiles and streams start at the origin and travel toward +X; ground effects (vines,
dome, dread ring) are centred on the origin, lying on z = 0.

Material slots: PG_FXFelt (wool and felt bodies), PG_FXThread (yarn and thread), PG_FXGlow (hot cores,
eyes), PG_FXBead (resin beads and bubbles), PG_FXDebris (paper and felt confetti, flat shaded),
PG_FXGround (soil and scorch).
"""

import math
import random

import numpy as np
from mathutils import Vector

from .core import P, MeshResult, icosphere, to_rgb, smoothstep, lerp, TAU
from .structure import _B

KIND = "FX"
LABEL = "Effect"
MATERIALS = ["PG_FXFelt", "PG_FXThread", "PG_FXGlow", "PG_FXBead", "PG_FXDebris", "PG_FXGround"]
M_FELT, M_THREAD, M_GLOW, M_BEAD, M_DEBRIS, M_GROUND = range(6)

EFFECTS = (("VINES", "Vines", "Felt vines curling up out of a mound of soil (Vine Snare)"),
           ("FLAME", "Flame Stream", "Cone of teased-wool flame tongues over a scorch mark (Fire Breath)"),
           ("FIREBALL", "Fireball", "Wool fireball with a trail of paper confetti and smoke (Cinder Rain)"),
           ("BOLT", "Lightning", "Branching bolt of twisted yarn with a fuzz burst (Chain Bolt)"),
           ("WAVE", "Wave", "Curling wave of yarn strands with resin spray (Tidal Wave)"),
           ("DOME", "Dome", "Hemisphere of wandering threads and resin beads (Pearl Aegis)"),
           ("BUBBLES", "Bubble Stream", "Stream of resin bubbles and felt puffs (spit attacks)"),
           ("RING", "Spike Ring", "Ring of felt spikes with glowing eyes inside (Dread)"),
           ("BATS", "Bat Swarm", "Wool cloud with felt bats flying out of it (Shadow Strike)"))

PARAMS = [
    ("Effect", [
        P("fx", "Effect", "ENUM", "VINES", items=EFFECTS),
        P("size", "Size", "FLOAT", 1.0, 0.1, 10.0, "Overall scale"),
        P("length", "Length", "FLOAT", 4.0, 0.5, 30.0, "Reach of streams, bolts, waves and trails (m)"),
        P("count", "Count", "INT", 8, 1, 120, "Vines, flame tongues, branches, strands, threads, spikes or bats"),
        P("debris", "Loose Bits", "INT", 60, 0, 600, "Confetti, clods, sparks, beads (FX data R = 1)"),
        P("spread", "Spread", "FLOAT", 0.35, 0.0, 1.5, "How wide streams and trails open up"),
        P("glow", "Glow", "FLOAT", 1.0, 0.0, 1.0, "Strength of the glow mask"),
    ]),
    ("Colour", [
        P("color_a", "Colour A", "COLOR", "#4f8a3a"),
        P("color_b", "Colour B", "COLOR", "#7cb04a"),
        P("color_c", "Accent", "COLOR", "#b8e070"),
        P("glow_color", "Glow Colour", "COLOR", "#7cff6a"),
        P("debris_a", "Bits A", "COLOR", "#3a2e26"),
        P("debris_b", "Bits B", "COLOR", "#8ab060"),
    ]),
]

PRESETS = {
    "Vine Snare": dict(fx="VINES", count=10, debris=45),
    "Fire Breath": dict(fx="FLAME", count=26, debris=120, length=4.0, spread=0.4, color_a="#ffe890", color_b="#ff7a2a",
                        color_c="#c8341a", glow_color="#ff9a3a", debris_a="#ffb040", debris_b="#3a3432"),
    "Cinder Ember": dict(fx="FIREBALL", count=12, debris=160, length=3.2, spread=0.3, color_a="#ffe070", color_b="#ff8a2a",
                         color_c="#c8341a", glow_color="#ffb040", debris_a="#ff7a2a", debris_b="#f0c040"),
    "Chain Bolt": dict(fx="BOLT", count=6, debris=90, length=5.0, glow=0.55, color_a="#9a7aff", color_b="#e0d4ff",
                       color_c="#6a3ae0", glow_color="#a080ff", debris_a="#a8c8ff", debris_b="#e8b0f0"),
    "Tidal Wave": dict(fx="WAVE", count=46, debris=140, length=4.0, size=1.3, color_a="#1f8e94", color_b="#58c0bc",
                       color_c="#eef8f6", glow_color="#6fe0d8", glow=0.25, debris_a="#9ee8e0", debris_b="#f4fbfa"),
    "Rolling Wave": dict(fx="WAVE", count=40, debris=110, length=4.5, size=1.0, spread=0.0, color_a="#1f8e94",
                         color_b="#58c0bc", color_c="#eef8f6", glow_color="#6fe0d8", glow=0.2, debris_a="#9ee8e0",
                         debris_b="#f4fbfa"),
    "Pearl Aegis": dict(fx="DOME", count=70, debris=120, size=1.6, color_a="#e8f6f4", color_b="#8ed8d0", color_c="#4fb0a8",
                        glow_color="#c8f8f0", glow=0.35, debris_a="#f4fbfa", debris_b="#9ee8e0"),
    "Bubble Spit": dict(fx="BUBBLES", count=10, debris=140, length=3.5, spread=0.25, color_a="#8ee0d8", color_b="#f0f8f8",
                        color_c="#4fb8b0", glow_color="#c8f8f0", glow=0.2, debris_a="#e8fbfa", debris_b="#8ee0d8"),
    "Dread Ring": dict(fx="RING", count=80, debris=90, size=1.4, color_a="#2e2440", color_b="#6a5490", color_c="#ff3a3a",
                       glow_color="#ff3a3a", debris_a="#8a5ad8", debris_b="#e0342e"),
    "Shadow Swarm": dict(fx="BATS", count=26, debris=80, length=4.0, color_a="#1c1830", color_b="#2e2648", color_c="#9a7ad8",
                         glow_color="#b08aff", glow=0.6, debris_a="#b08aff", debris_b="#3a2e58"),
}


# ---------------------------------------------------------------------------- builder with FX data

class _FB(_B):
    def __init__(self, seed):
        super().__init__(seed)
        self.D = []
        self.cur = (0.0, 0.0, 0.0)

    def add_v(self, q, col):
        self.D.append(self.cur)
        return super().add_v(q, col)

    def strand(self, path, radii, sides, mat, cols, glows, ts, rnd, loose=0.0, fuzz=0.0, caps=True):
        """Tube with per-ring colour, glow and along-effect value; fuzz roughens the radius like wool."""
        n = len(path)
        if n < 2:
            return
        rings = []
        nn = None
        for i, q in enumerate(path):
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
            t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
            nn = t.orthogonal().normalized() if nn is None else (nn - t * nn.dot(t))
            if nn.length < 1e-6:
                nn = t.orthogonal()
            nn.normalize()
            bb = t.cross(nn)
            self.glow = tuple(float(v) for v in glows[i])
            self.cur = (loose, float(ts[i]), rnd)
            row = []
            for j in range(sides):
                a = TAU * j / sides
                rr = radii[i] * (1.0 + fuzz * self.nz.n(q.x * 9.0 + j, q.y * 9.0, q.z * 9.0))
                row.append(self.add_v(q + (nn * math.cos(a) + bb * math.sin(a)) * rr, cols[i]))
            rings.append(row)
        for i in range(n - 1):
            for j in range(sides):
                j2 = (j + 1) % sides
                self.add_f((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]), mat)
        if caps:
            self.add_f(list(reversed(rings[0])), mat)
            self.add_f(rings[-1], mat)
        self.glow = (0.0, 0.0, 0.0)
        self.cur = (0.0, 0.0, 0.0)

    def fuzzball(self, c, r, col, mat, spiky=0.5, t=0.0, rnd=0.0, loose=0.0, glow=(0.0, 0.0, 0.0), squash=1.0, sub=2):
        """Teased-wool ball: lumpy and spiky."""
        bv, bf = icosphere(sub)
        self.glow = tuple(float(v) for v in glow)
        self.cur = (loose, t, rnd)
        base = len(self.V)
        for x, y, z in bv:
            k = 1.0 + 0.25 * self.nz.n(x * 2 + c.x, y * 2 + c.y, z * 2 + c.z) + spiky * max(0.0, self.nz.n(x * 7 + c.x, y * 7, z * 7)) ** 2 * 2.5
            self.add_v(c + Vector((x, y, z * squash)) * (r * k), col * (0.88 + 0.14 * max(0.0, z)))
        for f in bf:
            self.add_f(tuple(base + i for i in f), mat)
        self.glow = (0.0, 0.0, 0.0)
        self.cur = (0.0, 0.0, 0.0)

    def chip(self, rng, c, size, col, mat=M_DEBRIS, t=0.0, glow=(0.0, 0.0, 0.0)):
        """A loose flat bit of cut paper or felt (FX data R = 1)."""
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        n = n.normalized() if n.length > 1e-6 else Vector((0, 0, 1))
        u = n.orthogonal().normalized()
        v = n.cross(u)
        k = rng.choice((3, 4, 4, 5))
        poly = []
        for i in range(k):
            a = TAU * i / k + rng.uniform(-0.3, 0.3)
            rr = size * rng.uniform(0.6, 1.0)
            poly.append((math.cos(a) * rr, math.sin(a) * rr))
        self.glow = tuple(float(x) for x in glow)
        self.cur = (1.0, t, rng.random())
        self.prism(poly, c, u, v, n, size * 0.12, mat, col)
        self.glow = (0.0, 0.0, 0.0)
        self.cur = (0.0, 0.0, 0.0)

    def leaf(self, c, axis, size, col, loose=0.0, t=0.0, rnd=0.0):
        """Flat stuffed felt leaf, pointed at both ends."""
        axis = axis.normalized()
        side = axis.orthogonal().normalized()
        nrm = axis.cross(side)
        self.cur = (loose, t, rnd)
        rings = (0.15, 0.4, 0.65, 0.88)
        vb = len(self.V)
        self.add_v(c, col)
        for u in rings:
            w = size * 0.24 * math.sin(math.pi * u) ** 0.8
            th = size * 0.05 * math.sin(math.pi * u)
            for j in range(6):
                a = TAU * j / 6
                self.add_v(c + axis * (size * u) + side * (w * math.cos(a)) + nrm * (th * math.sin(a)), col)
        self.add_v(c + axis * size, col)
        tip = len(self.V) - 1
        for j in range(6):
            j2 = (j + 1) % 6
            self.add_f((vb, vb + 1 + j2, vb + 1 + j), M_FELT)
        for r in range(len(rings) - 1):
            for j in range(6):
                j2 = (j + 1) % 6
                a0 = vb + 1 + r * 6
                self.add_f((a0 + j, a0 + j2, a0 + 6 + j2, a0 + 6 + j), M_FELT)
        last = vb + 1 + (len(rings) - 1) * 6
        for j in range(6):
            self.add_f((last + j, last + (j + 1) % 6, tip), M_FELT)
        self.cur = (0.0, 0.0, 0.0)


def _rv(rng, s=1.0):
    return Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * s


def _grad(stops, t):
    """Colour along a list of (t, colour) stops."""
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            return c0 + (c1 - c0) * ((t - t0) / max(1e-6, t1 - t0))
    return stops[-1][1]


# ---------------------------------------------------------------------------- effects

def _vines(B, rng, p):
    s = p.size
    ca, cb, cc, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c), to_rgb(p.glow_color)
    soil = to_rgb(p.debris_a)
    B.fuzzball(Vector((0, 0, 0.02 * s)), 0.75 * s, soil, M_GROUND, spiky=0.15, squash=0.28)
    for k in range(5):
        a = rng.uniform(0, TAU)
        B.fuzzball(Vector((math.cos(a), math.sin(a), 0)) * 0.7 * s, rng.uniform(0.12, 0.22) * s, soil * 0.9, M_GROUND,
                   spiky=0.2, squash=0.5, sub=1)
    for k in range(int(p.count)):
        a = k * 2.39996 + rng.uniform(-0.3, 0.3)
        base = Vector((math.cos(a), math.sin(a), 0.0)) * (0.32 * s * math.sqrt(rng.random())) + Vector((0, 0, 0.1 * s))
        H = s * rng.uniform(0.9, 1.6)
        lean = Vector((math.cos(a), math.sin(a), 0.0)) * (0.25 * s * rng.random())
        top = base + Vector((0, 0, H)) + lean
        pts = []
        for i in range(10):                               # rise
            t = i / 9
            bulge = Vector((math.cos(a + 1.6), math.sin(a + 1.6), 0)) * (0.15 * s * math.sin(math.pi * t))
            pts.append(base.lerp(top, t) + bulge)
        R0 = s * rng.uniform(0.22, 0.38)                  # curl over into a spiral
        d = (Vector((math.cos(a), math.sin(a), 0.0)) + _rv(rng, 0.3)).normalized()
        d.z = 0.0
        d = d.normalized() if d.length > 1e-6 else Vector((1, 0, 0))
        cen = top + d * R0
        turns = rng.uniform(1.0, 1.6)
        for i in range(1, 19):
            u = i / 18
            th = math.pi + u * turns * TAU
            rad = R0 * (1.0 - 0.75 * u)
            pts.append(cen + d * (rad * math.cos(th)) + Vector((0, 0, -rad * math.sin(th))))
        n = len(pts)
        ts = [i / (n - 1) for i in range(n)]
        radii = [0.1 * s * (1.0 - 0.6 * t) for t in ts]
        cols = [(ca + (cb - ca) * t) * rng.uniform(0.92, 1.05) for t in ts]
        glows = [gc * (p.glow * smoothstep(0.6, 1.0, t)) for t in ts]
        B.strand(pts, radii, 7, M_FELT, cols, glows, ts, rng.random(), fuzz=0.25)
        for i in range(3, n - 2, 4):                       # felt leaves along the vine
            B.leaf(pts[i], _rv(rng) + (pts[i] - base).normalized(), 0.18 * s, cc * rng.uniform(0.85, 1.05), t=ts[i])
    for k in range(int(p.debris)):                        # clods and leaves thrown up
        a = rng.uniform(0, TAU)
        q = Vector((math.cos(a), math.sin(a), 0.0)) * (s * rng.uniform(0.4, 1.4)) + Vector((0, 0, s * rng.uniform(0.0, 1.6)))
        if rng.random() < 0.7:
            B.fuzzball(q, s * rng.uniform(0.025, 0.05), soil * rng.uniform(0.8, 1.1), M_GROUND, spiky=0.3, t=q.z / (1.6 * s),
                       rnd=rng.random(), loose=1.0, sub=0)
        else:
            B.leaf(q, _rv(rng), 0.1 * s, cc * rng.uniform(0.85, 1.05), loose=1.0, t=q.z / (1.6 * s), rnd=rng.random())


def _flame(B, rng, p):
    s, L = p.size, p.length
    stops = [(0.0, to_rgb(p.color_a)), (0.3, to_rgb(p.color_b)), (0.7, to_rgb(p.color_c)), (1.0, to_rgb(p.debris_b))]
    gc = to_rgb(p.glow_color)
    for k in range(int(p.count)):
        dirv = Vector((1.0, rng.uniform(-1, 1) * p.spread * 1.3, rng.uniform(-0.6, 1.0) * p.spread)).normalized()
        start = _rv(rng, 0.18 * s) + Vector((0, 0, 0.4 * s))
        reach = L * rng.uniform(0.55, 1.0)
        n = 14
        pts, ts = [], []
        ph = rng.uniform(0, 10)
        for i in range(n):
            t = i / (n - 1)
            q = start + dirv * (reach * t)
            q += Vector((0, B.nz.n(ph, t * 3, 1.0), B.nz.n(ph, t * 3, 7.0) + 0.3 * t * t)) * (0.45 * s * t)
            if t > 0.75:                                   # the tip licks up and curls
                k_ = (t - 0.75) / 0.25
                q += Vector((-0.15 * s * k_ * k_, 0.1 * s * math.sin(ph) * k_, 0.3 * s * k_))
            pts.append(q)
            ts.append(q.x / L)
        radii = [s * 0.1 * (0.35 + 1.2 * math.sin(math.pi * min(1.0, t * 1.25 + 0.08)) ** 0.8) * (1.0 - 0.7 * t) for t in
                 [i / (n - 1) for i in range(n)]]
        cols = [_grad(stops, t) * rng.uniform(0.9, 1.05) for t in ts]
        glows = [gc * (p.glow * (1.0 - smoothstep(0.3, 0.7, t))) for t in ts]
        B.strand(pts, radii, 7, M_FELT, cols, glows, ts, rng.random(), fuzz=0.35)
    scorch = to_rgb("#2a2624")
    for k in range(int(6 + L * 2)):                       # scorched felt on the ground
        x = L * rng.uniform(0.35, 1.0)
        B.fuzzball(Vector((x, rng.uniform(-0.3, 0.3) * L * p.spread, 0.0)), s * rng.uniform(0.2, 0.4), scorch * rng.uniform(0.8, 1.2),
                   M_GROUND, spiky=0.2, squash=0.12, sub=1, t=x / L)
    for k in range(int(p.debris)):                        # sparks
        x = L * rng.uniform(0.05, 1.05)
        q = Vector((x, rng.uniform(-1, 1) * x * p.spread * 1.2, 0.35 * s + rng.uniform(-0.6, 1.0) * x * p.spread))
        q.z = max(0.02, q.z)
        col = to_rgb(p.debris_a) if rng.random() < 0.8 else to_rgb(p.debris_b)
        B.chip(rng, q, s * rng.uniform(0.012, 0.03), col, t=x / L, glow=gc * p.glow if rng.random() < 0.8 else (0, 0, 0))


def _fireball(B, rng, p):
    s, L = p.size, p.length
    gc = to_rgb(p.glow_color)
    stops = [(0.0, to_rgb(p.color_a)), (0.5, to_rgb(p.color_b)), (1.0, to_rgb(p.color_c))]
    B.fuzzball(Vector((0, 0, 0)), 0.42 * s, to_rgb(p.color_a), M_GLOW, spiky=0.8, glow=gc * p.glow)
    for k in range(int(p.count)):                          # flame tufts swept back from the core
        d = Vector((-1.0, rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7))).normalized()
        start = d * (0.2 * s)
        reach = s * rng.uniform(0.5, 1.0)
        pts, ts = [], []
        for i in range(9):
            t = i / 8
            q = start + d * (reach * t) + Vector((0, 0, 0.1 * s * math.sin(t * 3 + k)))
            pts.append(q)
            ts.append(min(1.0, -q.x / L))
        radii = [0.11 * s * (1.0 - 0.8 * (i / 8)) for i in range(9)]
        cols = [_grad(stops, i / 8) for i in range(9)]
        glows = [gc * (p.glow * (1.0 - 0.7 * i / 8)) for i in range(9)]
        B.strand(pts, radii, 6, M_FELT, cols, glows, ts, rng.random(), fuzz=0.35)
    smoke = to_rgb("#5a5654")
    for k in range(5):                                     # grey smoke wisps
        pts, ts = [], []
        off = _rv(rng, 0.15 * s)
        for i in range(12):
            t = i / 11
            x = -L * (0.25 + 0.75 * t)
            q = Vector((x, 0, 0)) + off * (1 + 3 * t) + Vector((0, B.nz.n(k * 3.0, t * 4, 1.0), B.nz.n(k * 3.0, t * 4, 5.0))) * (0.25 * s)
            pts.append(q)
            ts.append(-x / L)
        B.strand(pts, [0.02 * s * (1.0 - 0.6 * (i / 11)) for i in range(12)], 5, M_THREAD, [smoke] * 12, [(0, 0, 0)] * 12, ts,
                 rng.random(), fuzz=0.5)
    pal = [to_rgb(p.debris_a), to_rgb(p.debris_b), to_rgb(p.color_c)]
    for k in range(int(p.debris)):                         # paper confetti trail
        t = rng.random() ** 0.8
        x = -L * t
        r = (0.1 + p.spread * 1.6 * t) * s
        q = Vector((x, rng.uniform(-1, 1) * r, rng.uniform(-1, 1) * r * 0.7))
        B.chip(rng, q, s * rng.uniform(0.03, 0.07) * (1.0 - 0.5 * t), pal[k % 3], t=t,
               glow=gc * (p.glow * 0.6) if rng.random() < 0.35 else (0, 0, 0))


def _bolt(B, rng, p):
    s, L = p.size, p.length
    ca, cb, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.glow_color)

    def jag(a, b, n, amp):
        pts = [a]
        for i in range(1, n):
            q = a.lerp(b, i / n) + Vector((0, rng.uniform(-1, 1), rng.uniform(-1, 1))) * amp
            pts.append(q)
        pts.append(b)
        return pts

    def twisted(pts, r):
        """Two yarn plies twisted round the bolt path."""
        dense = []
        for a, b in zip(pts, pts[1:]):
            for i in range(4):
                dense.append(a.lerp(b, i / 4))
        dense.append(pts[-1])
        ts = [max(0.0, min(1.0, q.x / L)) for q in dense]
        for ply in range(2):
            path = []
            acc = 0.0
            for i, q in enumerate(dense):
                if i:
                    acc += (dense[i] - dense[i - 1]).length
                t = (dense[min(i + 1, len(dense) - 1)] - dense[max(i - 1, 0)]).normalized()
                nn = t.orthogonal().normalized()
                bb = t.cross(nn)
                a = acc / (r * 8.0) * TAU + ply * math.pi
                path.append(q + (nn * math.cos(a) + bb * math.sin(a)) * r)
            cols = [(ca if ply == 0 else cb) * rng.uniform(0.95, 1.05)] * len(path)
            B.strand(path, [r * 0.75] * len(path), 5, M_THREAD, cols, [gc * p.glow] * len(path), ts, rng.random(), fuzz=0.15)
        return dense

    main = jag(Vector((0.2 * s, 0, 0)), Vector((L, rng.uniform(-0.3, 0.3) * s, rng.uniform(-0.2, 0.4) * s)), 12, 0.22 * s)
    dense = twisted(main, 0.03 * s)
    for k in range(int(p.count)):                           # branches, some with twigs of their own
        i = rng.randrange(2, len(main) - 2)
        a = main[i]
        d = Vector((rng.uniform(0.3, 1.0), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
        b = a + d * (L * rng.uniform(0.12, 0.28))
        br = jag(a, b, 5, 0.1 * s)
        twisted(br, 0.018 * s)
        if rng.random() < 0.6:
            j = rng.randrange(1, len(br) - 1)
            d2 = (d + _rv(rng, 0.8)).normalized()
            twisted(jag(br[j], br[j] + d2 * L * 0.1, 3, 0.05 * s), 0.012 * s)
        B.fuzzball(a, 0.05 * s, cb, M_THREAD, spiky=0.8, t=a.x / L, glow=gc * p.glow, sub=1)
    B.fuzzball(Vector((0.1 * s, 0, 0)), 0.28 * s, ca, M_GLOW, spiky=1.0, glow=gc * p.glow)
    pal = [to_rgb(p.debris_a), to_rgb(p.debris_b), cb, to_rgb(p.color_c)]
    for k in range(int(p.debris)):
        q = dense[rng.randrange(len(dense))] + _rv(rng, 0.35 * s)
        B.chip(rng, q, s * rng.uniform(0.02, 0.06), pal[k % 4], t=max(0.0, min(1.0, q.x / L)),
               glow=gc * (p.glow * 0.5) if rng.random() < 0.3 else (0, 0, 0))


def _wave(B, rng, p):
    s, L = p.size, p.length
    H = 1.2 * s
    Wd = 0.9 * s
    ca, cb, cc, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c), to_rgb(p.glow_color)
    curl = p.spread < 0.1                              # Rolling Wave: a lower, S-shaped roller

    def centre(u):
        if curl:
            return Vector((u * L, 0.0, H * 0.55 * math.sin(math.pi * u) ** 1.3 + 0.1 * s))
        if u < 0.68:
            v = u / 0.68
            return Vector((v * L * 0.7, 0.0, H * (0.12 + 0.75 * v * v)))
        v = (u - 0.68) / 0.32                          # the crest curls over and down
        cx, cz, r = L * 0.7, H * 0.55, H * 0.32
        phi = v * math.radians(170)
        return Vector((cx + r * math.sin(phi), 0.0, cz + r * math.cos(phi)))

    tips = []
    for k in range(int(p.count)):
        w = rng.uniform(-0.5, 0.5) * Wd
        off_z = rng.uniform(-0.15, 0.15) * s
        n = 22
        pts, ts = [], []
        ph = rng.uniform(0, 30)
        for i in range(n):
            u = i / (n - 1)
            q = centre(u)
            q += Vector((0.0, w + 0.08 * s * B.nz.n(ph, u * 3, 1.0), off_z * (1.0 - 0.5 * u) + 0.06 * s * B.nz.n(ph, u * 3, 4.0)))
            pts.append(q)
            ts.append(u)
        cols = [_grad([(0.0, ca), (0.55, cb), (0.88, cc), (1.0, cc)], u) * rng.uniform(0.93, 1.05) for u in ts]
        glows = [gc * (p.glow * u) for u in ts]
        B.strand(pts, [0.045 * s * (1.0 - 0.5 * u) for u in ts], 6, M_THREAD, cols, glows, ts, rng.random(), fuzz=0.3)
        tips.append(pts[-1])
    foam = to_rgb(p.debris_b)
    for k in range(18):                                    # white foam along the foot
        u = rng.uniform(0.0, 0.7)
        c0 = centre(u)
        q = Vector((c0.x, c0.y, 0.0)) + Vector((0, rng.uniform(-0.55, 0.55) * Wd, 0.05 * s))
        B.fuzzball(q, s * rng.uniform(0.08, 0.14), foam, M_FELT, spiky=0.6, squash=0.6, t=u, sub=1)
    pal = [to_rgb(p.debris_a), foam]
    for k in range(int(p.debris)):                         # resin spray from the crest
        base = tips[rng.randrange(len(tips))] if tips and rng.random() < 0.6 else centre(rng.random()) + Vector((0, rng.uniform(-0.5, 0.5) * Wd, 0))
        q = base + _rv(rng, 0.45 * s) + Vector((0, 0, 0.2 * s))
        if rng.random() < 0.5:
            B.chip(rng, q, s * rng.uniform(0.02, 0.06), pal[k % 2], mat=M_BEAD, t=min(1.0, q.x / L))
        else:
            B.fuzzball(q, s * rng.uniform(0.012, 0.03), pal[k % 2], M_BEAD, spiky=0.0, t=min(1.0, q.x / L), loose=1.0,
                       rnd=rng.random(), sub=0)


def _dome(B, rng, p):
    R = p.size
    ca, cb, cc, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c), to_rgb(p.glow_color)
    for k in range(int(p.count)):                          # wandering threads over the hemisphere
        ax = _rv(rng).normalized()
        u = ax.orthogonal().normalized()
        v = ax.cross(u)
        a0 = rng.uniform(0, TAU)
        span = rng.uniform(1.2, 3.2)
        pts = []
        for i in range(24):
            a = a0 + span * i / 23
            d = (u * math.cos(a) + v * math.sin(a))
            d += _rv(rng, 0.03)
            if d.z < 0:
                d.z = -d.z * 0.2
            pts.append(d.normalized() * R * (1.0 + 0.015 * B.nz.n(d.x * 4, d.y * 4, d.z * 4)))
        thick = rng.random() < 0.25
        col = (cc if thick else (ca if rng.random() < 0.6 else cb)) * rng.uniform(0.95, 1.05)
        ts = [q.z / R for q in pts]
        B.strand(pts, [(0.012 if thick else 0.005) * R] * 24, 3, M_THREAD, [col] * 24, [gc * (p.glow * 0.6)] * 24, ts,
                 rng.random(), caps=False)
    ring = [Vector((math.cos(TAU * i / 48), math.sin(TAU * i / 48), 0.0)) * R for i in range(49)]
    B.strand(ring, [0.015 * R] * 49, 5, M_THREAD, [cb] * 49, [gc * p.glow] * 49, [0.0] * 49, 0.0, caps=False)
    for k in range(int(p.debris)):                         # resin beads on the web, sand round the foot
        if k % 3 == 0:
            a = rng.uniform(0, TAU)
            q = Vector((math.cos(a), math.sin(a), 0.0)) * R * rng.uniform(0.95, 1.2) + Vector((0, 0, 0.01))
            B.chip(rng, q, R * rng.uniform(0.008, 0.018), to_rgb(p.debris_a) if rng.random() < 0.6 else to_rgb(p.debris_b), t=0.0)
        else:
            d = _rv(rng).normalized()
            d.z = abs(d.z)
            B.fuzzball(d * R, R * rng.uniform(0.008, 0.02), to_rgb(p.debris_a), M_BEAD, spiky=0.0, t=d.z, loose=1.0,
                       rnd=rng.random(), glow=gc * (p.glow * 0.8), sub=0)


def _bubbles(B, rng, p):
    s, L = p.size, p.length
    ca, cb, cc, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c), to_rgb(p.glow_color)

    def path(t):
        return Vector((L * t, 0.0, 0.4 * s + 0.35 * s * math.sin(math.pi * t) - 0.3 * s * t * t))
    for k in range(int(p.count)):                          # thin strands running through the stream
        off = _rv(rng, 0.12 * s)
        pts = [path(i / 15) + off * (1 + 2 * i / 15) + Vector((0, 0.05 * s * math.sin(i + k), 0)) for i in range(16)]
        B.strand(pts, [0.008 * s] * 16, 4, M_THREAD, [cc] * 16, [gc * (p.glow * 0.5)] * 16, [i / 15 for i in range(16)],
                 rng.random(), caps=False)
    for k in range(int(p.debris)):
        t = rng.random() ** 1.3
        r = (0.12 + p.spread * 1.5 * t) * s
        q = path(t) + Vector((0, rng.uniform(-1, 1) * r, rng.uniform(-1, 1) * r * 0.6))
        roll = rng.random()
        if roll < 0.45:                                   # resin bubbles, biggest near the mouth
            B.fuzzball(q, s * rng.uniform(0.03, 0.09) * (1.2 - 0.6 * t), cb * 1.05, M_BEAD, spiky=0.0, t=t, loose=1.0,
                       rnd=rng.random(), glow=gc * (p.glow * 0.4), sub=1)
        elif roll < 0.85:                                 # felt puffs
            B.fuzzball(q, s * rng.uniform(0.03, 0.06), (ca if rng.random() < 0.5 else cb), M_FELT, spiky=0.6, t=t, loose=1.0,
                       rnd=rng.random(), sub=1)
        else:
            B.chip(rng, q, s * rng.uniform(0.015, 0.03), to_rgb(p.debris_a), t=t)


def _ring(B, rng, p):
    R = p.size
    ca, cb, cc, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c), to_rgb(p.glow_color)
    for k in range(24):                                    # felt core of the ring
        a = TAU * k / 24
        B.fuzzball(Vector((math.cos(a), math.sin(a), 0.0)) * R + Vector((0, 0, 0.12 * R)), 0.16 * R, ca, M_FELT, spiky=0.3,
                   squash=0.8, sub=1, t=0.1)
    for k in range(int(p.count)):                          # spikes raking outward and up
        a = rng.uniform(0, TAU)
        rad = Vector((math.cos(a), math.sin(a), 0.0))
        base = rad * R * rng.uniform(0.88, 1.1) + Vector((0, 0, rng.uniform(0.05, 0.25) * R))
        tilt = math.radians(rng.uniform(15, 65))
        d = (rad * math.cos(tilt) + Vector((0, 0, math.sin(tilt))) + _rv(rng, 0.25)).normalized()
        Ls = R * rng.uniform(0.3, 0.6)
        pts = [base + d * (Ls * i / 5) + Vector((0, 0, -0.04 * R * (i / 5) ** 2)) for i in range(6)]
        ts = [min(1.0, q.z / (0.8 * R)) for q in pts]
        cols = [(ca + (cb - ca) * (i / 5)) * rng.uniform(0.9, 1.08) for i in range(6)]
        B.strand(pts, [0.06 * R * (1.0 - i / 5.4) for i in range(6)], 6, M_FELT, cols, [(0, 0, 0)] * 6, ts, rng.random(),
                 fuzz=0.25)
    for k in range(int(p.count * 0.3)):                    # glowing eyes looking inward
        a = rng.uniform(0, TAU)
        rad = Vector((math.cos(a), math.sin(a), 0.0))
        c = rad * R * 0.8 + Vector((0, 0, rng.uniform(0.12, 0.32) * R))
        side = Vector((-rad.y, rad.x, 0.0))
        w, h = 0.07 * R, 0.035 * R
        poly = [(-w, 0.0), (-w * 0.3, h), (w * 0.3, h), (w, 0.0), (w * 0.3, -h), (-w * 0.3, -h)]
        B.glow = tuple(float(v) for v in gc * p.glow)
        B.cur = (0.0, 0.2, rng.random())
        B.prism(poly, c, side, Vector((0, 0, 1)), -rad, 0.01 * R, M_GLOW, cc)
        B.glow = (0.0, 0.0, 0.0)
        B.cur = (0.0, 0.0, 0.0)
    pal = [to_rgb(p.debris_a), to_rgb(p.debris_b)]
    for k in range(int(p.debris)):
        a = rng.uniform(0, TAU)
        q = Vector((math.cos(a), math.sin(a), 0.0)) * R * rng.uniform(0.4, 1.6) + Vector((0, 0, R * rng.uniform(0.0, 0.9)))
        B.chip(rng, q, R * rng.uniform(0.012, 0.03), pal[k % 2], t=q.z / R,
               glow=to_rgb(p.debris_a) * (p.glow * 0.7) if rng.random() < 0.3 else (0, 0, 0))


_BAT = [(0.0, 0.12), (0.2, 0.28), (0.38, 0.2), (0.62, 0.42), (1.0, 0.16), (0.82, 0.02), (0.7, -0.12), (0.52, 0.0),
        (0.38, -0.14), (0.22, -0.04), (0.08, -0.16), (0.0, -0.08)]


def _bats(B, rng, p):
    s, L = p.size, p.length
    ca, cb, cc, gc = to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c), to_rgb(p.glow_color)
    for k in range(26):                                    # the wool cloud, thinning out toward the end
        t = k / 25
        q = Vector((L * 0.75 * t, 0, 0.6 * s)) + _rv(rng, 0.2 * s * (1 + t))
        B.fuzzball(q, s * (0.22 - 0.14 * t) * rng.uniform(0.7, 1.1), (ca if k % 2 else cb) * rng.uniform(0.85, 1.1), M_FELT,
                   spiky=0.9, t=t, sub=1)
    poly = _BAT + [(-x, y) for x, y in reversed(_BAT[1:-1])]
    for k in range(int(p.count)):                          # felt bats flying out of it
        t = rng.random()
        q = Vector((L * t, 0, 0.6 * s)) + _rv(rng, 0.5 * s * (0.4 + t))
        size = s * rng.uniform(0.2, 0.36)
        fwd = (Vector((1.0, 0, 0)) + _rv(rng, 0.6)).normalized()
        up = (Vector((0, 0, 1.0)) + _rv(rng, 0.5)).normalized()
        side = up.cross(fwd).normalized()
        B.cur = (1.0, t, rng.random())
        B.prism([(x * size, y * size) for x, y in poly], q, side, fwd, side.cross(fwd), size * 0.06, M_FELT,
                (cb if rng.random() < 0.4 else cc) * rng.uniform(0.85, 1.1))
        B.cur = (0.0, 0.0, 0.0)
    for k in range(int(p.debris)):                         # purple sparkles
        t = rng.random()
        q = Vector((L * t, 0, 0.6 * s)) + _rv(rng, 0.6 * s)
        B.chip(rng, q, s * rng.uniform(0.008, 0.02), to_rgb(p.debris_a) if rng.random() < 0.7 else to_rgb(p.debris_b), t=t,
               glow=gc * p.glow if rng.random() < 0.6 else (0, 0, 0))


_BUILD = {"VINES": _vines, "FLAME": _flame, "FIREBALL": _fireball, "BOLT": _bolt, "WAVE": _wave, "DOME": _dome,
          "BUBBLES": _bubbles, "RING": _ring, "BATS": _bats}


def generate(p):
    rng = random.Random(int(p.seed))
    B = _FB(int(p.seed))
    _BUILD[p.fx](B, rng, p)
    V = np.array(B.V, dtype=float)
    cols = np.clip(np.array(B.C, dtype=float), 0.0, 1.0)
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
        vert_colors=cols,
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(B.M, dtype=np.int32),
        face_smooth=np.array([m != M_DEBRIS for m in B.M], dtype=bool),
        materials=MATERIALS,
        extra_colors={"Glow": np.clip(np.array(B.G, dtype=float), 0.0, 1.0),
                      "FX": np.clip(np.array(B.D, dtype=float), 0.0, 1.0)},
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in B.F)), fx=p.fx),
    )
