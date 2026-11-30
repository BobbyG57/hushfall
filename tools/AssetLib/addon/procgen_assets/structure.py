"""Cardboard builder: huts on stilts, open shrines, jetties and rowboats, built the way a model
maker would: folded cardboard panels (flat, with crisp creases only where they fold), dowel and
twig posts wrapped in thread, felt roofs with moss and pom-poms, string and paper bunting.

Material slots so the texture pass can treat each craft material on its own:
  PG_Card    cardboard panels, planks, shingles, hull (flat shaded: crisp folds)
  PG_Wood    dowels, craft sticks and twig posts
  PG_Thread  thread wraps, string and rope
  PG_Felt    felt roofs and the boat's felt lining
  PG_Moss    moss clumps
  PG_Leaves  yarn pom-poms (same as tree foliage)
  PG_Paper   bunting flags (flat shaded)
  PG_Bead    the bell and beads

Origins: huts and shrines stand on z = 0 at their centre (stilts reach below 0 into water or
mud), the door faces -Y. Jetties start at the origin (the shore end) and run toward +Y with the deck
at Deck Height. Boats float with the waterline at z = 0, bow toward +X.
"""

import math
import random

import numpy as np
from mathutils import Vector

from .core import P, MeshResult, Noise, icosphere, to_rgb, TAU

KIND = "BUILD"
LABEL = "Cardboard"
MATERIALS = ["PG_Card", "PG_Wood", "PG_Thread", "PG_Felt", "PG_Moss", "PG_Leaves", "PG_Paper", "PG_Bead", "PG_Clay",
             "PG_Foil", "PG_Lava", "PG_Water"]
M_CARD, M_WOOD, M_THREAD, M_FELT, M_MOSS, M_TUFT, M_PAPER, M_BEAD, M_CLAY, M_FOIL, M_LAVA, M_WATER = range(12)
SMOOTH = {M_CARD: False, M_PAPER: False, M_FOIL: False}

BUILDS = (("HUT", "Hut", "Cardboard hut, optionally on stilts over the water"),
          ("SHRINE", "Shrine", "Open-fronted shrine on thread-wrapped posts, bell and bunting"),
          ("JETTY", "Jetty", "Boardwalk of cardboard planks on twig posts with rope rails"),
          ("BOAT", "Boat", "Small rowboat with a creased cardboard hull and felt lining"),
          ("TOWER", "Water Tower", "Corrugated cardboard tank with a felt cap on braced dowel legs, ladder"),
          ("RACK", "Drying Rack", "Dowel A-frames with a string net and yarn hung over the bar"),
          ("LANTERN", "Lantern", "Layered cardboard lantern with paper windows and a wire handle, can glow"),
          ("FORGE", "Forge", "Open smithy on posts: shingle roof, clay hearth with glowing coals, anvil, tools"),
          ("STALL", "Stall", "Market stall: counter of goods under a striped felt awning or a shingle roof"),
          ("WATCHTOWER", "Watchtower", "Lookout cabin on braced dowel legs, lantern inside, flag on top"),
          ("WELL", "Well", "Clay well with a sealed lid and flame rune, little card roof and crank"),
          ("DUMMY", "Practice Dummy", "Felt and yarn practice dummies on crossed-stick stands"),
          ("SIGNPOST", "Signpost", "Cardboard arrow signs tied to a stick post"),
          ("FENCE", "Fence", "Twig fence tied with twine (Width = length)"),
          ("HAYSTACK", "Haystack", "Plump felt haystack draped with yarn straw"),
          ("CART", "Handcart", "Cardboard handcart with clay wheels and felt sacks"),
          ("LAMPPOST", "Lamppost", "Stick lamppost with a hanging lantern"),
          ("BENCH", "Bench", "Craft-stick bench with a felt cushion"),
          ("FLOWERBOX", "Flower Box", "Craft-stick box of felt flowers"),
          ("BRIDGE", "Footbridge", "Arched cardboard footbridge with stick rails (Width = span)"),
          ("RUIN", "Ruined Wall", "Clay brick wall with an arch, tumbling down at one end, moss and yarn ivy"),
          ("STONE_LANTERN", "Stone Lantern", "Stacked clay garden lantern with a mushroom cap, can glow"),
          ("PILLAR", "Broken Pillar", "Stacked clay drums, the top one fallen, moss and yarn ivy"),
          ("BASALT", "Basalt Columns", "Cluster of soft clay columns, glowing lava between them"),
          ("VENT", "Volcanic Vent", "Lumpy clay mound with a glowing crater (add smoke in the engine)"),
          ("LAVA_CRUST", "Lava Crust", "Glowing resin lava under clay crust plates, bubbles and felt fuzz"),
          ("GATE", "Mountain Gate", "Card gate towers with clay boulders, crumpled-foil gates, wire and a banner"),
          ("ROPE_BRIDGE", "Rope Bridge", "Sagging plank bridge on rope between clay banks, optional lava below"),
          ("MINE", "Mine Entrance", "Clay mound with a timber-framed tunnel, rails and a foil-lined cart"),
          ("HOT_SPRING", "Hot Spring", "Terraced clay pools of glossy resin water with steps"))
ROOFS = (("FELT", "Felt", "Pillowy felt sheet over the roof, wavy hem"),
         ("SHINGLES", "Shingles", "Overlapping cardboard shingles"),
         ("CARD", "Card", "Plain folded cardboard"))

TYPE_PARAM = "build"
PROPS = ("WELL", "DUMMY", "SIGNPOST", "FENCE", "HAYSTACK", "CART", "LAMPPOST", "BENCH", "FLOWERBOX", "BRIDGE", "RUIN",
         "STONE_LANTERN", "PILLAR", "BASALT", "VENT", "LAVA_CRUST", "GATE", "ROPE_BRIDGE", "MINE", "HOT_SPRING")
TYPED_GROUPS = {"House": ("HUT", "SHRINE", "FORGE", "STALL", "WATCHTOWER"), "Jetty": "JETTY", "Boat": "BOAT",
                "Water Tower": ("TOWER", "WATCHTOWER"), "Drying Rack": "RACK",
                "Lantern": ("LANTERN", "LAMPPOST", "STALL", "WATCHTOWER", "WELL"), "Village": ("HUT", "FORGE", "STALL", "WATCHTOWER"),
                "Props": PROPS}

PARAMS = [
    ("Build", [
        P("build", "Build", "ENUM", "HUT", items=BUILDS),
        P("width", "Width", "FLOAT", 2.2, 0.3, 12.0, "Across (m)"),
        P("depth", "Depth", "FLOAT", 2.0, 0.3, 12.0, "Front to back (m); jetty: length"),
        P("height", "Height", "FLOAT", 1.7, 0.2, 8.0, "Wall height (m); boat: hull depth"),
        P("wobble", "Hand-made Wobble", "FLOAT", 0.5, 0.0, 1.0, "Panels a little crooked, planks uneven"),
        P("card_thickness", "Card Thickness", "FLOAT", 0.04, 0.01, 0.2, "Panel thickness (m)"),
    ]),
    ("House", [
        P("roof_style", "Roof", "ENUM", "FELT", items=ROOFS),
        P("roof_pitch", "Roof Pitch", "FLOAT", 38.0, 10.0, 65.0, "Degrees"),
        P("overhang", "Overhang", "FLOAT", 0.25, 0.0, 1.5, "Roof overhang (m)"),
        P("roof_moss", "Roof Moss", "INT", 4, 0, 30, "Felt moss clumps on the roof"),
        P("pompoms", "Pom-poms", "INT", 5, 0, 40, "Yarn pom-poms on the roof"),
        P("stilts", "Stilts", "FLOAT", 0.0, 0.0, 6.0, "Deck height on dowel stilts (0 = on the ground)"),
        P("door", "Door", "BOOL", True),
        P("door_open", "Door Open", "FLOAT", 25.0, 0.0, 110.0, "Degrees"),
        P("windows", "Windows", "INT", 1, 0, 2, "Window openings in the side walls"),
        P("bunting", "Bunting", "BOOL", False, desc="String of paper flags across the front"),
        P("bell", "Bell", "BOOL", False, desc="A little bell under the front of the roof"),
        P("tassels", "Hanging Yarn", "INT", 0, 0, 20, "Yarn strands hanging from the eaves"),
    ]),
    ("Village", [
        P("front_window", "Front Window", "BOOL", False, desc="Hut: window beside the door (door moves left)"),
        P("shutters", "Shutters", "BOOL", False, desc="Hut: card shutters beside the windows"),
        P("chimney", "Chimney", "BOOL", False, desc="Clay chimney through the roof"),
        P("roof_flowers", "Roof Flowers", "INT", 0, 0, 40, "Felt flowers sewn onto the roof"),
        P("pen", "Pen", "BOOL", False, desc="Hut: twig fence pen with a clay trough beside it"),
        P("awning", "Striped Awning", "BOOL", True, desc="Stall: felt awning (off = shingle roof)"),
        P("lantern_string", "Lantern String", "INT", 0, 0, 12, "Paper lanterns strung across the front"),
        P("goods", "Goods", "INT", 8, 0, 30, "Stall: pots, sacks and fruit on the counter"),
        P("flag", "Flag", "BOOL", True, desc="Watchtower: little flag on top"),
        P("foil_cap", "Foil Chimney Cap", "BOOL", False, desc="Crumpled foil on top of the chimney"),
    ]),
    ("Props", [
        P("count", "Count", "INT", 2, 1, 8, "Dummies, signs, sacks or flowers"),
        P("lit", "Lit", "BOOL", True, desc="Lamppost and well: lantern / rune glows (COLOR_1 mask)"),
        P("lava", "Lava", "BOOL", True, desc="Rope bridge: a strip of glowing lava underneath"),
        P("lava_color", "Lava Colour", "COLOR", "#ff7a2a"),
        P("water_color", "Spring Water", "COLOR", "#6cc4c0"),
    ]),
    ("Jetty", [
        P("deck_height", "Deck Height", "FLOAT", 0.5, 0.05, 4.0, "Above the water (m)"),
        P("plank_width", "Plank Width", "FLOAT", 0.28, 0.05, 1.0, "Metres"),
        P("post_spacing", "Post Spacing", "FLOAT", 1.4, 0.4, 6.0, "Metres"),
        P("rails", "Rope Rails", "INT", 1, 0, 2, "Sides with a rope rail"),
        P("rail_height", "Rail Height", "FLOAT", 0.6, 0.2, 1.5, "Metres"),
    ]),
    ("Boat", [
        P("seats", "Seats", "INT", 2, 0, 4, "Plank seats"),
        P("oars", "Oars", "BOOL", True),
    ]),
    ("Water Tower", [
        P("tank_radius", "Tank Radius", "FLOAT", 0.55, 0.15, 3.0, "Metres"),
        P("tank_height", "Tank Height", "FLOAT", 1.1, 0.2, 5.0, "Metres"),
        P("tower_legs", "Leg Height", "FLOAT", 1.8, 0.0, 8.0, "Platform height on braced dowel legs (m)"),
        P("ladder", "Ladder", "BOOL", True),
    ]),
    ("Drying Rack", [
        P("net", "Net", "BOOL", True, desc="String net hung over the bar"),
        P("floats", "Floats", "INT", 5, 0, 20, "Cork floats along the bottom of the net"),
        P("rack_yarn", "Hanging Yarn", "INT", 10, 0, 40, "Yarn strands drying over the bar"),
    ]),
    ("Lantern", [
        P("crush", "Crushed", "FLOAT", 0.0, 0.0, 1.0, "Tilted and skewed, as if washed up"),
        P("lantern_glow", "Glow", "FLOAT", 0.0, 0.0, 1.0, "Paper windows glow (COLOR_1 mask)"),
        P("glow_color", "Glow Colour", "COLOR", "#ffd88a"),
        P("window_color", "Windows", "COLOR", "#b8d8e8"),
    ]),
    ("Colour", [
        P("card_color", "Card", "COLOR", "#b89c74"),
        P("card_color_b", "Card B", "COLOR", "#a48a64"),
        P("wood_color", "Posts", "COLOR", "#5c4a38"),
        P("dowel_color", "Dowels", "COLOR", "#cbb48e"),
        P("thread_color", "Thread", "COLOR", "#7ab0a8"),
        P("thread_color_b", "Thread B", "COLOR", "#3e4e56"),
        P("felt_color", "Felt", "COLOR", "#7fae90"),
        P("moss_color", "Moss", "COLOR", "#6f9e7c"),
        P("pom_color_a", "Pom-pom A", "COLOR", "#6cc0c0"),
        P("pom_color_b", "Pom-pom B", "COLOR", "#e8d48a"),
        P("pom_color_c", "Pom-pom C", "COLOR", "#eef0e8"),
        P("flag_color_a", "Flags A", "COLOR", "#3a6aa0"),
        P("flag_color_b", "Flags B", "COLOR", "#a8c8d8"),
        P("bell_color", "Bell", "COLOR", "#c8a24a"),
        P("clay_color", "Clay", "COLOR", "#8f8a84"),
        P("hay_color", "Hay", "COLOR", "#e0bc5a"),
        P("shutter_color", "Shutters", "COLOR", "#c8584a"),
    ]),
]

PRESETS = {
    "Fisher Hut": dict(build="HUT", width=2.2, depth=2.0, height=1.6, stilts=1.1, roof_style="FELT", roof_moss=5,
                       pompoms=3, windows=1, door_open=25.0, tassels=6),
    "Lakeside Cottage": dict(build="HUT", width=2.4, depth=2.2, height=1.5, stilts=0.0, roof_style="FELT",
                             roof_moss=6, pompoms=8, windows=1, door_open=0.0),
    "Shingle Hut": dict(build="HUT", width=2.0, depth=1.8, height=1.6, stilts=0.0, roof_style="SHINGLES",
                        roof_moss=3, pompoms=2, windows=1, door_open=40.0),
    "Shoreline Shrine": dict(build="SHRINE", width=1.6, depth=1.3, height=1.5, roof_style="SHINGLES", roof_pitch=42.0,
                             roof_moss=2, pompoms=0, bunting=True, bell=True, overhang=0.2),
    "Tide Shrine": dict(build="SHRINE", width=2.2, depth=1.8, height=1.9, roof_style="FELT", roof_pitch=40.0,
                        roof_moss=6, pompoms=6, bunting=True, bell=True, overhang=0.3),
    "Jetty": dict(build="JETTY", width=1.3, depth=4.5, deck_height=0.5, rails=1),
    "Long Boardwalk": dict(build="JETTY", width=1.4, depth=9.0, deck_height=0.35, rails=2, post_spacing=1.6),
    "Rowboat": dict(build="BOAT", width=0.95, depth=2.3, height=0.42, felt_color="#5a6570", seats=2, oars=True),
    "Water Tower": dict(build="TOWER", tank_radius=0.55, tank_height=1.1, tower_legs=1.8, ladder=True,
                        felt_color="#7cc0b8"),
    "Drying Rack": dict(build="RACK", width=1.8, height=1.3, net=True, floats=5, rack_yarn=10),
    "Washed-up Lantern": dict(build="LANTERN", width=0.45, height=0.6, crush=0.6, lantern_glow=0.0),
    "Lit Lantern": dict(build="LANTERN", width=0.45, height=0.7, crush=0.0, lantern_glow=1.0),
    "Cosy Cottage": dict(build="HUT", width=2.2, depth=2.0, height=1.5, roof_style="FELT", roof_pitch=40.0, roof_moss=0,
                         pompoms=0, roof_flowers=16, chimney=True, front_window=True, shutters=True, windows=1,
                         door_open=0.0, felt_color="#6fae5c"),
    "Creature-Care Hut": dict(build="HUT", width=1.8, depth=1.6, height=1.3, roof_style="FELT", roof_moss=3, pompoms=2,
                              windows=1, door_open=30.0, pen=True, felt_color="#7cb860"),
    "Blacksmith's Forge": dict(build="FORGE", width=2.4, depth=2.0, height=1.7, roof_style="SHINGLES", roof_moss=5,
                               pompoms=0, roof_pitch=32.0, moss_color="#6fae4c"),
    "Merchant's Stall": dict(build="STALL", width=1.9, depth=1.3, height=1.6, awning=True, goods=9,
                             flag_color_a="#c8584a", flag_color_b="#f0e8d8"),
    "Lantern-Maker's Stall": dict(build="STALL", width=1.9, depth=1.3, height=1.7, awning=False, goods=4,
                                  roof_style="SHINGLES", roof_moss=1, pompoms=0, lantern_string=5, lantern_glow=1.0,
                                  felt_color="#6fae5c"),
    "Belfry Watchtower": dict(build="WATCHTOWER", width=1.2, tower_legs=3.0, roof_style="FELT", roof_moss=1, pompoms=0,
                              felt_color="#6fae5c", lantern_glow=1.0, flag=True, flag_color_a="#c8584a"),
    "Sealed Well": dict(build="WELL", lit=True),
    "Practice Dummies": dict(build="DUMMY", count=2),
    "Village Signpost": dict(build="SIGNPOST", count=3),
    "Rustic Fence": dict(build="FENCE", width=2.4, height=0.6),
    "Plump Haystack": dict(build="HAYSTACK", width=1.2),
    "Village Handcart": dict(build="CART", width=1.0, count=3),
    "Lamppost": dict(build="LAMPPOST", height=1.9, lit=True),
    "Cosy Bench": dict(build="BENCH", width=1.2),
    "Flower Box": dict(build="FLOWERBOX", width=0.8, count=3),
    "Little Footbridge": dict(build="BRIDGE", width=2.6, depth=0.9),
    "Ruined Wall & Arch": dict(build="RUIN", width=3.0, height=2.2, moss_color="#6fa860", shutter_color="#d8584a"),
    "Stone Lantern": dict(build="STONE_LANTERN", lit=False, moss_color="#6fa860"),
    "Broken Pillar": dict(build="PILLAR", moss_color="#7cae6a"),
    "Volcanic Forge": dict(build="FORGE", width=2.4, depth=2.0, height=1.7, roof_style="SHINGLES", roof_moss=0, pompoms=0,
                           roof_pitch=26.0, card_color="#5a4a3e", card_color_b="#46392f", dowel_color="#4a3a2e",
                           clay_color="#5a5450", foil_cap=True),
    "Ash Watchtower": dict(build="WATCHTOWER", width=1.2, tower_legs=2.6, roof_style="FELT", roof_moss=0, pompoms=0,
                           felt_color="#3e3632", card_color="#5a4a3e", card_color_b="#46392f", dowel_color="#4a3a2e",
                           lantern_glow=1.0, flag=False),
    "Basalt Columns": dict(build="BASALT", width=1.5, height=1.4, clay_color="#3a3634"),
    "Volcanic Vent": dict(build="VENT", width=1.6, height=0.9, clay_color="#3a3634"),
    "Cooling Lava Rock": dict(build="LAVA_CRUST", width=1.5, depth=1.3, clay_color="#3a3634", pom_color_a="#e8742a"),
    "Cooled Lava Crust": dict(build="LAVA_CRUST", width=2.6, depth=0.95, clay_color="#3a3634", pom_color_a="#e8742a"),
    "Mountain Gate": dict(build="GATE", width=2.2, height=2.6, card_color="#5a4a3e", card_color_b="#46392f",
                          clay_color="#5a5450", wood_color="#3e3028", flag_color_a="#c8742a"),
    "Rope & Plank Bridge": dict(build="ROPE_BRIDGE", width=3.2, depth=0.8, lava=True, clay_color="#3a3634",
                                wood_color="#5a4232"),
    "Mine Entrance": dict(build="MINE", width=3.0, height=1.6, clay_color="#3a3634", wood_color="#4a3a2e",
                          card_color="#6a5644", card_color_b="#5a4a3e"),
    "Hot Spring Terraces": dict(build="HOT_SPRING", width=3.0, clay_color="#5a5450", water_color="#6cc4c0"),
}


# ---------------------------------------------------------------------------- mesh builder

class _B:
    def __init__(self, seed):
        self.V, self.F, self.M, self.C, self.G = [], [], [], [], []
        self.glow = (0.0, 0.0, 0.0)                     # glow mask for vertices added while set
        self.nz = Noise(seed + 5)

    def add_v(self, q, col):
        self.V.append((float(q[0]), float(q[1]), float(q[2])))
        self.C.append(col)
        self.G.append(self.glow)
        return len(self.V) - 1

    def add_f(self, idx, mat):
        clean = []
        for i in idx:                                   # drop repeated corners (collapsed bow, poles)
            if not clean or clean[-1] != i:
                clean.append(i)
        if len(clean) > 2 and clean[0] == clean[-1]:
            clean.pop()
        if len(clean) >= 3:
            self.F.append(tuple(clean))
            self.M.append(mat)

    def box(self, c, ax, ay, az, hx, hy, hz, mat, col):
        """Oriented box; axes need not be unit length-normalised by caller (they are here)."""
        ax, ay, az = ax.normalized(), ay.normalized(), az.normalized()
        idx = {}
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    idx[(sx, sy, sz)] = self.add_v(c + ax * (sx * hx) + ay * (sy * hy) + az * (sz * hz), col)
        quads = [((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), ((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)),
                 ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)), ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)),
                 ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), ((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1))]
        hand = ax.cross(ay).dot(az)
        for q in quads:
            f = [idx[k] for k in q]
            self.add_f(f if hand > 0 else list(reversed(f)), mat)

    def stick(self, p0, p1, w, t, mat, col, up=Vector((0, 0, 1))):
        d = p1 - p0
        L = d.length
        if L < 1e-6:
            return
        a = d / L
        side = a.cross(up)
        side = side.normalized() if side.length > 1e-6 else a.orthogonal().normalized()
        self.box((p0 + p1) * 0.5, a, side, a.cross(side) * -1.0 if a.cross(side).z < 0 else a.cross(side),
                 L * 0.5, w * 0.5, t * 0.5, mat, col)

    def prism(self, poly, origin, u, v, n, thick, mat, col):
        """Extrude a 2D polygon (in the u, v plane at origin) by thick along n, centred."""
        u, v, n = u.normalized(), v.normalized(), n.normalized()
        top = [self.add_v(origin + u * a + v * b + n * (thick * 0.5), col) for a, b in poly]
        bot = [self.add_v(origin + u * a + v * b - n * (thick * 0.5), col) for a, b in poly]
        area = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))
        ccw = (area > 0) == (u.cross(v).dot(n) > 0)
        self.add_f(top if ccw else list(reversed(top)), mat)
        self.add_f(list(reversed(bot)) if ccw else bot, mat)
        k = len(poly)
        for i in range(k):
            j = (i + 1) % k
            f = [bot[i], bot[j], top[j], top[i]]
            self.add_f(f if ccw else list(reversed(f)), mat)

    def tube(self, path, radii, sides, mat, col, caps=True):
        n = len(path)
        if n < 2:
            return
        rings = []
        for i, q in enumerate(path):
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
            nn = t.orthogonal().normalized() if i == 0 else (nn - t * nn.dot(t)).normalized()
            bb = t.cross(nn)
            rings.append([self.add_v(q + (nn * math.cos(TAU * j / sides) + bb * math.sin(TAU * j / sides)) * radii[i], col)
                          for j in range(sides)])
        for i in range(n - 1):
            for j in range(sides):
                j2 = (j + 1) % sides
                self.add_f((rings[i][j], rings[i][j2], rings[i + 1][j2], rings[i + 1][j]), mat)
        if caps:
            self.add_f(list(reversed(rings[0])), mat)
            self.add_f(rings[-1], mat)

    def ball(self, c, r, mat, col, lumps=0.15, squash=1.0, sub=1, off=0.0):
        bv, bf = icosphere(sub)
        base = len(self.V)
        for x, y, z in bv:
            rr = r * (1.0 + lumps * self.nz.n(x * 2.3 + off, y * 2.3, z * 2.3))
            self.add_v(c + Vector((x * rr, y * rr, z * rr * squash)), col * (0.9 + 0.12 * max(0.0, z)))
        for f in bf:
            self.add_f(tuple(base + i for i in f), mat)

    def flag(self, top_l, top_r, drop, mat, col, tri=True):
        """Double-sided paper flag hanging from a string."""
        mid = (top_l + top_r) * 0.5 - Vector((0, 0, drop))
        pts = [top_l, top_r, mid] if tri else [top_l, top_r, top_r - Vector((0, 0, drop)), top_l - Vector((0, 0, drop))]
        n = (top_r - top_l).cross(Vector((0, 0, 1))).normalized() * 0.002
        a = [self.add_v(q + n, col) for q in pts]
        b = [self.add_v(q - n, col * 0.92) for q in pts]
        self.add_f(a, mat)
        self.add_f(list(reversed(b)), mat)


def _jit(rng, w, s=1.0):
    return rng.uniform(-1.0, 1.0) * w * s


# ---------------------------------------------------------------------------- pieces

def _wall(B, rng, p, origin, along, length, up_h, normal, openings, col):
    """Cardboard wall split around rectangular openings [(x0, x1, z0, z1)] (relative to origin)."""
    xs = sorted({0.0, length} | {o[0] for o in openings} | {o[1] for o in openings})
    zs = sorted({0.0, up_h} | {o[2] for o in openings} | {o[3] for o in openings})
    up = Vector((0, 0, 1))
    t = p.card_thickness
    for zi in range(len(zs) - 1):
        z0, z1 = zs[zi], zs[zi + 1]
        run = None
        for xi in range(len(xs) - 1):
            x0, x1 = xs[xi], xs[xi + 1]
            cx, cz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
            hole = any(o[0] <= cx <= o[1] and o[2] <= cz <= o[3] for o in openings)
            if not hole:
                run = (run[0], x1) if run else (x0, x1)
            if (hole or xi == len(xs) - 2) and run:
                a0, a1 = run
                c = origin + along * ((a0 + a1) * 0.5) + up * ((z0 + z1) * 0.5)
                B.box(c, along, normal, up, (a1 - a0) * 0.5, t * 0.5, (z1 - z0) * 0.5, M_CARD, col)
                run = None


def _roof(B, rng, p, z_top, W, D, cols):
    """Two folded cardboard panels meeting at a crisp ridge along Y, plus the chosen cover."""
    pitch = math.radians(p.roof_pitch)
    ov = p.overhang
    t = p.card_thickness
    rh = (W * 0.5) * math.tan(pitch)
    ridge = Vector((0.0, 0.0, z_top + rh))
    S = (W * 0.5 + ov) / math.cos(pitch)
    hy = D * 0.5 + ov
    y_ax = Vector((0, 1, 0))
    planes = []
    for sgn in (-1, 1):
        dirv = Vector((sgn * math.cos(pitch), 0.0, -math.sin(pitch)))
        nrm = dirv.cross(y_ax) if sgn > 0 else y_ax.cross(dirv)
        nrm = nrm if nrm.z > 0 else -nrm
        c = ridge + dirv * (S * 0.5 - t * 0.5) + nrm * (t * 0.5)
        B.box(c, dirv, y_ax, nrm, S * 0.5 + t * 0.5, hy, t * 0.5, M_CARD, cols[1])
        planes.append((dirv, nrm))
    top = ridge + Vector((0, 0, t / math.cos(pitch)))
    if p.roof_style == "SHINGLES":
        sh_h = 0.22 * max(0.6, min(1.4, W / 2.0))
        for dirv, nrm in planes:
            rows = max(2, int(S / (sh_h * 0.65)))
            for r_ in range(rows):
                s_along = S - (r_ + 0.5) * (S / rows)
                y = -hy
                while y < hy - 0.02:
                    w = sh_h * rng.uniform(0.75, 1.1)
                    w = min(w, hy - y)
                    c = top + dirv * s_along + nrm * (t * 0.5 + 0.006 * (rows - r_)) + y_ax * (y + w * 0.5)
                    tilt = 0.12
                    a1 = (dirv + nrm * tilt).normalized()
                    yaw = math.radians(_jit(rng, 4.0, p.wobble))
                    ay = y_ax * math.cos(yaw) + a1 * math.sin(yaw)
                    B.box(c, a1, ay, a1.cross(ay) if a1.cross(ay).z > 0 else -a1.cross(ay),
                          (S / rows) * 0.62, w * 0.47, t * 0.3,
                          M_CARD, cols[0] * rng.uniform(0.86, 1.06))
                    y += w
    elif p.roof_style == "FELT":
        _felt_roof(B, rng, p, top, planes, S, hy, t)
    # moss clumps and pom-poms sit on the roof surface
    moss = to_rgb(p.moss_color)
    pal = [to_rgb(p.pom_color_a), to_rgb(p.pom_color_b), to_rgb(p.pom_color_c)]
    cover = 0.12 if p.roof_style == "FELT" else 0.03
    for k in range(int(p.roof_moss)):
        dirv, nrm = planes[rng.randrange(2)]
        c = top + dirv * (S * rng.uniform(0.05, 0.8)) + Vector((0, rng.uniform(-hy, hy) * 0.85, 0)) + nrm * cover
        B.ball(c, rng.uniform(0.12, 0.22) * max(0.7, W / 2.2), M_MOSS, moss * rng.uniform(0.85, 1.1),
               lumps=0.35, squash=0.45, sub=2, off=k * 3.1)
    for k in range(int(p.pompoms)):
        dirv, nrm = planes[rng.randrange(2)]
        c = top + dirv * (S * rng.uniform(0.0, 0.45)) + Vector((0, rng.uniform(-hy, hy) * 0.8, 0)) + nrm * (cover + 0.08)
        B.ball(c, rng.uniform(0.07, 0.11), M_TUFT, pal[rng.randrange(3)] * rng.uniform(0.92, 1.05),
               lumps=0.25, sub=2, off=50 + k * 2.3)
    return top, planes, S, hy


def _felt_roof(B, rng, p, top, planes, S, hy, t):
    """A pillowy felt sheet draped over both roof panels, hem hanging over the eaves in a wavy line."""
    fc = to_rgb(p.felt_color)
    nu, nv = 9, max(6, int(hy * 2 / 0.25))
    T = 0.13 * max(0.7, min(1.6, S))
    nz = B.nz
    prof = []                                          # (along-slope distance, side) from eave to eave
    for sgn_i, (dirv, nrm) in ((0, planes[0]), (1, planes[1])):
        for k in range(nu + 1):
            u = k / nu
            prof.append((S * (1.0 - u) if sgn_i == 0 else S * u, sgn_i, u))
    prof = prof[:nu + 1] + prof[nu + 2:]
    grid_top, grid_bot = [], []
    n_p = len(prof)
    for i, (s_, side, u) in enumerate(prof):
        dirv, nrm = planes[side]
        edge = min(i, n_p - 1 - i) / (n_p * 0.5)
        row_t, row_b = [], []
        for j in range(nv + 1):
            v = j / nv
            y = -hy * 1.02 + 2.04 * hy * v
            ev = min(v, 1 - v) * 2.0
            q = top + dirv * s_ + Vector((0, y, 0))
            hem = 0.0
            if s_ > S * 0.85:                          # the hem droops over the eave in soft waves
                wave = 0.5 + 0.5 * math.sin(y * 5.0 + side * 2.0 + nz.n(y * 1.3, side, 1.0) * 2.0)
                hem = ((s_ - S * 0.85) / (S * 0.15)) * (0.06 + 0.1 * wave)
            q = q - Vector((0, 0, hem))
            puff = (min(1.0, edge * 3.0) * min(1.0, ev * 4.0)) ** 0.5
            quilt = 0.85 + 0.15 * abs(math.sin(y * 3.2)) * abs(math.sin(s_ * 3.2))   # stuffed between stitch lines
            th = T * (0.2 + 0.8 * puff) * quilt * (1.0 + 0.2 * nz.n(q.x * 2, q.y * 2, 3.0))
            row_t.append(B.add_v(q + nrm * (t * 0.3 + th), fc * (0.9 + 0.12 * puff)))
            row_b.append(B.add_v(q + nrm * (t * 0.3), fc * 0.75))
        grid_top.append(row_t)
        grid_bot.append(row_b)
    for i in range(n_p - 1):
        for j in range(nv):
            B.add_f((grid_top[i][j], grid_top[i][j + 1], grid_top[i + 1][j + 1], grid_top[i + 1][j]), M_FELT)
            B.add_f((grid_bot[i][j], grid_bot[i + 1][j], grid_bot[i + 1][j + 1], grid_bot[i][j + 1]), M_FELT)
    ring = [(i, 0) for i in range(n_p)] + [(n_p - 1, j) for j in range(1, nv + 1)] + \
           [(i, nv) for i in range(n_p - 2, -1, -1)] + [(0, j) for j in range(nv - 1, 0, -1)]
    for a in range(len(ring)):
        i0, j0 = ring[a]
        i1, j1 = ring[(a + 1) % len(ring)]
        B.add_f((grid_top[i0][j0], grid_bot[i0][j0], grid_bot[i1][j1], grid_top[i1][j1]), M_FELT)


def _house(B, rng, p, shrine):
    W, D, H = p.width, p.depth, p.height
    t = p.card_thickness
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    cols = (ca, cb)
    up = Vector((0, 0, 1))
    z0 = p.stilts
    dowel, thread_a, thread_b = to_rgb(p.dowel_color), to_rgb(p.thread_color), to_rgb(p.thread_color_b)

    def thread_band(q, r, col):
        B.tube([q - up * 0.04, q + up * 0.04], [r * 1.35, r * 1.35], 8, M_THREAD, col)

    # deck / base platform
    m = 0.25 if z0 > 0 else 0.1
    B.box(Vector((0, 0, z0 - 0.04)), Vector((1, 0, 0)), Vector((0, 1, 0)), up, W * 0.5 + m, D * 0.5 + m, 0.04,
          M_CARD, cb * 0.95)
    if z0 > 0:
        r = 0.05 * max(0.7, min(1.4, W / 2.2))
        xs = [-(W * 0.5 + m - 0.08), (W * 0.5 + m - 0.08)]
        ys = [-(D * 0.5 + m - 0.08), (D * 0.5 + m - 0.08)]
        if W > 2.6:
            xs.insert(1, 0.0)
        posts = [(x, y) for x in xs for y in ys]
        for x, y in posts:
            base = Vector((x + _jit(rng, 0.03, p.wobble), y + _jit(rng, 0.03, p.wobble), -0.5))
            topp = Vector((x, y, z0 - 0.08))
            B.tube([base, topp], [r, r], 8, M_WOOD, dowel * rng.uniform(0.9, 1.05))
            thread_band(topp - up * 0.12, r, thread_a)
            thread_band(Vector((x, y, z0 * 0.35)), r, thread_b)
        for x in xs:                                    # X braces between neighbouring posts
            for y0, y1 in zip(ys, ys[1:]):
                a, b = Vector((x, y0, z0 * 0.3)), Vector((x, y1, z0 - 0.15))
                B.stick(a, b, 0.035, 0.018, M_WOOD, dowel * 0.95)
                B.stick(Vector((x, y0, z0 - 0.15)), Vector((x, y1, z0 * 0.3)), 0.035, 0.018, M_WOOD, dowel * 0.95)
        for y in ys:
            for x0, x1 in zip(xs, xs[1:]):
                B.stick(Vector((x0, y, z0 * 0.3)), Vector((x1, y, z0 - 0.15)), 0.035, 0.018, M_WOOD, dowel * 0.95)
                B.stick(Vector((x0, y, z0 - 0.15)), Vector((x1, y, z0 * 0.3)), 0.035, 0.018, M_WOOD, dowel * 0.95)
    # walls
    X, Y = Vector((1, 0, 0)), Vector((0, 1, 0))
    wob = lambda: math.radians(_jit(rng, 1.5, p.wobble))
    dw, dh = min(0.8, W * 0.36), H * 0.72
    sc = to_rgb(p.shutter_color)
    dcx = -W * 0.2 if p.front_window else 0.0          # door centre (world x)

    def shutters(c_open, along, outward, half_w, z_lo, z_hi):
        if not p.shutters:
            return
        sw = half_w * 0.75
        for sg in (-1, 1):
            q = c_open + along * (sg * (half_w + sw * 0.5 + 0.015)) + outward * (t * 0.9) + up * ((z_lo + z_hi) * 0.5)
            B.box(q, along, outward, up, sw * 0.5, t * 0.3, (z_hi - z_lo) * 0.52, M_CARD, sc * rng.uniform(0.92, 1.05))
    if not shrine:
        rel = W * 0.5 + t * 0.5
        front_open = [(rel + dcx - dw * 0.5, rel + dcx + dw * 0.5, 0.0, dh)] if p.door else []
        if p.front_window:
            wx, ww = W * 0.24, min(0.42, W * 0.18)
            front_open.append((rel + wx - ww, rel + wx + ww, H * 0.42, H * 0.74))
            shutters(Vector((wx, -D * 0.5, z0)), X, -Y, ww, H * 0.42, H * 0.74)
        _wall(B, rng, p, Vector((-W * 0.5 - t * 0.5, -D * 0.5, z0)), X, W + t, H, Y, front_open, ca)
        if p.door and p.door_open > 0:                  # door ajar on its hinge
            a = math.radians(p.door_open)
            hinge = Vector((dcx - dw * 0.5, -D * 0.5, z0))
            dirv = Vector((math.cos(a), -math.sin(a), 0.0))
            B.box(hinge + dirv * (dw * 0.5) + up * (dh * 0.5) - Y * t, dirv, dirv.cross(up), up,
                  dw * 0.5, t * 0.4, dh * 0.5, M_CARD, cb)
    _wall(B, rng, p, Vector((-W * 0.5 - t * 0.5, D * 0.5, z0)), X, W + t, H, Y, [], ca * 0.97)
    win = [(D * 0.5 - 0.25, D * 0.5 + 0.25, H * 0.45, H * 0.75)]
    for k, sx in enumerate((-1, 1)):
        side_h = H if not shrine else H
        opens = win if (k < int(p.windows) and not shrine) else []
        _wall(B, rng, p, Vector((sx * W * 0.5, -D * 0.5, z0)), Y, D, side_h, X, opens, ca * (0.95 + 0.04 * k))
        if opens:
            shutters(Vector((sx * W * 0.5, 0.0, z0)), Y, X * sx, 0.25, H * 0.45, H * 0.75)
    # gable triangles (front and back)
    rh = (W * 0.5) * math.tan(math.radians(p.roof_pitch))
    for yy in ((-D * 0.5,) if shrine else (-D * 0.5, D * 0.5)) + ((D * 0.5,) if shrine else ()):
        B.prism([(-W * 0.5 - t * 0.5, 0.0), (W * 0.5 + t * 0.5, 0.0), (0.0, rh)], Vector((0, yy, z0 + H)), X, up, Y,
                t, M_CARD, cb)
    if shrine:                                          # open front on thread-wrapped posts
        r = 0.055
        for sx in (-1, 1):
            q0 = Vector((sx * (W * 0.5 - 0.02), -D * 0.5, z0))
            B.tube([q0, q0 + up * H], [r, r], 8, M_WOOD, dowel)
            for hh in (0.15, 0.5, 0.85):
                thread_band(q0 + up * (H * hh), r, thread_a if hh != 0.5 else thread_b)
        B.box(Vector((0, -D * 0.5, z0 + H - 0.04)), X, Y, up, W * 0.5 + 0.04, t, 0.05, M_WOOD, dowel * 0.9)
    top, planes, S, hy = _roof(B, rng, p, z0 + H, W, D, cols)
    _roof_extras(B, rng, p, top, planes, S, hy, W, D, z0 + H)
    if p.pen and not shrine:                              # twig pen with a clay trough on the +X side
        x0, x1 = W * 0.5 + 0.05, W * 0.5 + 1.6
        y0, y1 = -D * 0.5, D * 0.5
        for a_, b_ in ((Vector((x0, y0, z0)), Vector((x1, y0, z0))), (Vector((x1, y0, z0)), Vector((x1, y1, z0))),
                       (Vector((x1, y1, z0)), Vector((x0, y1, z0)))):
            _fence(B, rng, p, a_, b_, 0.6)
        _soft_box(B, Vector(((x0 + x1) * 0.5, y0 + 0.4, z0 + 0.12)), 0.35, 0.15, 0.12, to_rgb(p.clay_color))
    # bunting across the front, a bell under the front of the roof, yarn hanging from the eaves
    if p.bunting:
        a, b = Vector((-W * 0.5, -D * 0.5 - 0.08, z0 + H - 0.05)), Vector((W * 0.5, -D * 0.5 - 0.08, z0 + H - 0.05))
        n = max(3, int(W / 0.22))
        pts = [a.lerp(b, i / n) - Vector((0, 0, 0.18 * math.sin(math.pi * i / n))) for i in range(n + 1)]
        B.tube(pts, [0.008] * len(pts), 4, M_THREAD, thread_b, caps=False)
        fa, fb = to_rgb(p.flag_color_a), to_rgb(p.flag_color_b)
        for i in range(n):
            l, r_ = pts[i].lerp(pts[i + 1], 0.12), pts[i].lerp(pts[i + 1], 0.88)
            B.flag(l, r_, 0.13, M_PAPER, (fa if i % 2 == 0 else fb) * rng.uniform(0.92, 1.05), tri=False)
    if p.bell:
        bc = to_rgb(p.bell_color)
        hang = Vector((0.0, -D * 0.5 - 0.02, z0 + H + rh * 0.45))
        bl = 0.16
        B.tube([hang, hang - up * 0.1], [0.008, 0.008], 4, M_THREAD, thread_b)
        prof = [(0.0, 0.0), (0.03, 0.0), (0.05, -0.04), (0.06, -0.1), (0.085, -0.15), (0.09, -bl), (0.075, -bl),
                (0.0, -bl + 0.02)]
        c = hang - up * 0.1
        sides = 12
        rings = []
        for rr, zz in prof:
            rings.append([B.add_v(c + Vector((math.cos(TAU * j / sides) * rr, math.sin(TAU * j / sides) * rr, zz)), bc)
                          for j in range(sides)])
        for i in range(len(rings) - 1):
            for j in range(sides):
                j2 = (j + 1) % sides
                B.add_f((rings[i][j], rings[i + 1][j], rings[i + 1][j2], rings[i][j2]), M_BEAD)
    if p.tassels > 0:
        tc = [to_rgb(p.pom_color_a), to_rgb(p.thread_color), to_rgb(p.felt_color)]
        for k in range(int(p.tassels)):
            dirv, nrm = planes[rng.randrange(2)]
            q = top + dirv * (S * 0.97) + Vector((0, rng.uniform(-hy, hy) * 0.9, 0)) - nrm * 0.02
            L = rng.uniform(0.25, 0.55)
            pts = [q - up * (L * i / 4) + Vector((_jit(rng, 0.02), _jit(rng, 0.02), 0)) * i for i in range(5)]
            B.tube(pts, [0.018] * 5, 5, M_THREAD, tc[rng.randrange(3)])


def _jetty(B, rng, p):
    W, L, h = p.width, p.depth, p.deck_height
    t = p.card_thickness
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    wood, thread_a, thread_b = to_rgb(p.wood_color), to_rgb(p.thread_color), to_rgb(p.thread_color_b)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    y = 0.0
    while y < L - 0.02:                                 # uneven cardboard planks
        w = min(p.plank_width * rng.uniform(0.85, 1.1), L - y)
        yaw = math.radians(_jit(rng, 3.0, p.wobble))
        ax = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        B.box(Vector((_jit(rng, 0.04, p.wobble), y + w * 0.5, h - t * 0.5 + _jit(rng, 0.01, p.wobble))), ax,
              up.cross(ax), up, W * 0.5 * rng.uniform(0.94, 1.04), w * 0.44, t * 0.5, M_CARD,
              (ca if rng.random() < 0.6 else cb) * rng.uniform(0.88, 1.05))
        y += w
    for sx in (-1, 1):                                  # stringers under the planks
        B.box(Vector((sx * W * 0.33, L * 0.5, h - t - 0.05)), Y, X, up, L * 0.5, 0.05, 0.05, M_CARD, cb * 0.85)
    npost = max(2, int(round(L / p.post_spacing)) + 1)
    tops = {-1: [], 1: []}
    for k in range(npost):
        yk = min(L - 0.05, k * L / (npost - 1))
        for sx in (-1, 1):
            rail = p.rails >= (1 if sx > 0 else 2)
            top_z = h + (p.rail_height if rail else 0.15)
            base = Vector((sx * (W * 0.5 + 0.04), yk, -0.7))
            mid = base.lerp(Vector((base.x, yk, top_z)), 0.55) + Vector((_jit(rng, 0.04), _jit(rng, 0.04), 0))
            topq = Vector((base.x + _jit(rng, 0.03), yk + _jit(rng, 0.03), top_z))
            r = rng.uniform(0.04, 0.055)
            B.tube([base, mid, topq], [r * 1.1, r, r * 0.85], 7, M_WOOD, wood * rng.uniform(0.85, 1.1))
            if rng.random() < 0.5:                      # little twig fork at the top
                d = Vector((sx * 0.5, _jit(rng, 0.6), 1.0)).normalized()
                B.tube([topq - up * 0.08, topq - up * 0.08 + d * 0.16], [r * 0.6, r * 0.35], 5, M_WOOD, wood)
            B.tube([Vector((topq.x, yk, h - 0.12)), Vector((topq.x, yk, h + 0.02))], [r * 1.35, r * 1.35], 8,
                   M_THREAD, thread_a if k % 2 else thread_b)
            if rng.random() < 0.4:                      # a tuft of felt moss at the foot of the post
                B.ball(Vector((topq.x, yk, 0.02)), 0.09, M_MOSS, to_rgb(p.moss_color), lumps=0.35, squash=0.6, sub=1)
            if rail:
                tops[sx].append(topq - up * 0.04)
    for sx, pts in tops.items():                        # rope rail sagging between posts
        for a, b in zip(pts, pts[1:]):
            n = 8
            path = [a.lerp(b, i / n) - up * (0.12 * math.sin(math.pi * i / n)) for i in range(n + 1)]
            B.tube(path, [0.02] * len(path), 6, M_THREAD, to_rgb(p.thread_color_b) * 1.4, caps=False)


def _boat(B, rng, p):
    Lh, Bm, Dp = p.depth, p.width, p.height
    t = p.card_thickness
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    felt = to_rgb(p.felt_color)
    ns = 12
    sink = Dp * 0.3                                     # waterline at z = 0

    def section(u, inner):
        x = Lh * 0.5 * u
        b = Bm * 0.5 * math.sqrt(max(0.0, 1.0 - ((u + 0.15) / 1.15) ** 2))
        zk = -sink + Dp * 0.4 * max(0.0, u) ** 3
        zg = -sink + Dp * (1.0 + 0.12 * u * u)
        if inner:
            b = max(0.0, b - t * 1.5)
            zk += t * 1.5
        zc = zk + (zg - zk) * 0.35
        return x, [(-b, zg), (-b * 0.85, zc), (0.0, zk), (b * 0.85, zc), (b, zg)]

    out_rows, in_rows = [], []
    for k in range(ns + 1):
        u = -1.0 + 2.0 * k / ns
        for inner, rows in ((False, out_rows), (True, in_rows)):
            x, sec = section(u, inner)
            row = []
            for i, (y, z) in enumerate(sec):
                if abs(sec[-1][0]) < 1e-6 and i > 2:    # bow tip: share the centre-line vertices
                    row.append(row[4 - i])
                    continue
                row.append(B.add_v(Vector((x, y, z)), (felt if inner else ca) * (0.92 + 0.08 * (z > -sink + Dp * 0.5))))
            rows.append(row)
    for k in range(ns):
        for i in range(4):
            a, b_ = out_rows[k], out_rows[k + 1]
            B.add_f((a[i], a[i + 1], b_[i + 1], b_[i]), M_CARD)        # creased hull panels
            a, b_ = in_rows[k], in_rows[k + 1]
            B.add_f((a[i], b_[i], b_[i + 1], a[i + 1]), M_FELT)        # felt lining
        for edge in (0, 4):                                             # gunwale rim
            o0, o1, i0, i1 = out_rows[k][edge], out_rows[k + 1][edge], in_rows[k][edge], in_rows[k + 1][edge]
            f = (o0, o1, i1, i0) if edge == 0 else (o0, i0, i1, o1)
            B.add_f(f, M_CARD)
    B.add_f(list(reversed(out_rows[0])), M_CARD)                       # transom
    B.add_f(in_rows[0], M_FELT)
    up = Vector((0, 0, 1))
    for s_ in range(int(p.seats)):
        u = -0.55 + 1.0 * (s_ + 0.5) / max(1, int(p.seats))
        x, sec = section(u, True)
        b = abs(sec[0][0])
        B.box(Vector((x, 0.0, -sink + Dp * 0.62)), Vector((0, 1, 0)), Vector((1, 0, 0)), up, b, 0.09, t * 0.6,
              M_CARD, cb)
    if p.oars:
        for sgn in (-1, 1):
            a = Vector((-Lh * 0.15, sgn * Bm * 0.3, -sink + Dp * 0.7))
            b = Vector((Lh * 0.35, sgn * Bm * 0.12, -sink + Dp * 0.68))
            B.tube([a, b], [0.022, 0.022], 6, M_WOOD, to_rgb(p.dowel_color))
            d = (b - a).normalized()
            B.box(b + d * 0.17, d, d.cross(up), up, 0.18, 0.06, 0.012, M_WOOD, to_rgb(p.dowel_color) * 0.95)


def _revolve(B, c, rows, m, mat, col_fn):
    """Solid of revolution: rows of (pole, fn(theta) -> (rho, z)); pole rows collapse to one vertex."""
    idx = []
    for k, (pole, fn) in enumerate(rows):
        if pole:
            rho, z = fn(0.0)
            v = B.add_v(c + Vector((0, 0, z)), col_fn(k))
            idx.append([v] * m)
        else:
            row = []
            for j in range(m):
                th = TAU * j / m
                rho, z = fn(th)
                row.append(B.add_v(c + Vector((math.cos(th) * rho, math.sin(th) * rho, z)), col_fn(k)))
            idx.append(row)
    for k in range(len(rows) - 1):
        for j in range(m):
            j2 = (j + 1) % m
            B.add_f((idx[k][j], idx[k + 1][j], idx[k + 1][j2], idx[k][j2]), mat)


def _tower(B, rng, p):
    R, H, zp = p.tank_radius, p.tank_height, p.tower_legs
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    dowel, ta, tb = to_rgb(p.dowel_color), to_rgb(p.thread_color), to_rgb(p.thread_color_b)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    half = R + 0.15
    if zp > 0.05:
        B.box(Vector((0, 0, zp - 0.03)), X, Y, up, half, half, 0.03, M_CARD, cb)
        r = 0.045
        corners = [(sx * (half - 0.08), sy * (half - 0.08)) for sx in (-1, 1) for sy in (-1, 1)]
        for x, y in corners:
            q0, q1 = Vector((x * 1.06, y * 1.06, -0.15)), Vector((x, y, zp - 0.06))
            B.tube([q0, q1], [r, r], 8, M_WOOD, dowel * rng.uniform(0.92, 1.05))
            for hh in (0.12, 0.55, 0.92):
                q = q0.lerp(q1, hh)
                B.tube([q - up * 0.035, q + up * 0.035], [r * 1.35] * 2, 8, M_THREAD, ta if hh != 0.55 else tb)
        sides = [((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))]
        for (ax, ay), (bx, by) in sides:                  # X braces on all four sides
            a = Vector((ax * (half - 0.08), ay * (half - 0.08), 0.0))
            b = Vector((bx * (half - 0.08), by * (half - 0.08), 0.0))
            for z0, z1 in ((0.12, 0.85), (0.85, 0.12)):
                B.stick(a + up * (zp * z0), b + up * (zp * z1), 0.03, 0.016, M_WOOD, dowel * 0.94)
    # corrugated cardboard tank: alternating radius makes crisp vertical ribs
    n = 72
    rows = []
    for z in (zp, zp + H):
        rows.append([B.add_v(Vector((math.cos(TAU * j / n) * R * (1.0 + 0.012 * (-1) ** j),
                                     math.sin(TAU * j / n) * R * (1.0 + 0.012 * (-1) ** j), z)), ca) for j in range(n)])
    for j in range(n):
        j2 = (j + 1) % n
        B.add_f((rows[0][j], rows[0][j2], rows[1][j2], rows[1][j]), M_CARD)
    B.add_f(list(reversed(rows[0])), M_CARD)
    B.add_f(rows[1], M_CARD)
    for hh in (0.22, 0.78):                               # card bands round the tank
        z = zp + H * hh
        _revolve(B, Vector((0, 0, 0)), [(False, lambda th, z=z: (R * 1.035, z - 0.04)),
                                        (False, lambda th, z=z: (R * 1.035, z + 0.04))], 36, M_CARD, lambda k: cb)
    # felt cap with a wavy hem
    felt = to_rgb(p.felt_color)
    top = zp + H
    wave = lambda th: 0.05 * R * math.sin(5 * th + 1.3) + 0.03 * R * math.sin(9 * th)
    cap = [(True, lambda th: (0.0, top + R * 0.5)),
           (False, lambda th: (R * 0.35, top + R * 0.42)),
           (False, lambda th: (R * 0.75, top + R * 0.25)),
           (False, lambda th: (R * 1.08, top + R * 0.02 + wave(th))),
           (False, lambda th: (R * 1.16, top - R * 0.12 + wave(th) * 1.6)),
           (False, lambda th: (R * 1.1, top - R * 0.16 + wave(th) * 1.6)),
           (False, lambda th: (R * 0.9, top + R * 0.02)),
           (True, lambda th: (0.0, top + R * 0.04))]
    _revolve(B, Vector((0, 0, 0)), cap, 40, M_FELT, lambda k: felt * (1.0 if k < 4 else 0.8))
    # pipe down the side
    a = rng.uniform(0.0, TAU)
    d = Vector((math.cos(a), math.sin(a), 0.0))
    pipe = [d * R * 1.0 + up * (zp + H * 0.15), d * (R + 0.12) + up * (zp + H * 0.08), d * (R + 0.12) + up * 0.25]
    B.tube(pipe, [0.04] * 3, 8, M_CARD, cb * 0.9)
    if p.ladder and zp > 0.3:
        y0, y1 = -(half + 0.45), -(half + 0.04)
        rails = []
        for sx in (-1, 1):
            q0, q1 = Vector((sx * 0.2, y0, 0.0)), Vector((sx * 0.2, y1, zp + 0.2))
            B.tube([q0, q1], [0.025, 0.025], 6, M_WOOD, dowel * 0.9)
            rails.append((q0, q1))
        L = (rails[0][1] - rails[0][0]).length
        for k in range(1, int(L / 0.3) + 1):
            t = k * 0.3 / L
            B.tube([rails[0][0].lerp(rails[0][1], t), rails[1][0].lerp(rails[1][1], t)], [0.017, 0.017], 6, M_WOOD, dowel)


def _rack(B, rng, p):
    L, Hh = p.width, p.height
    dowel, ta, tb = to_rgb(p.dowel_color), to_rgb(p.thread_color), to_rgb(p.thread_color_b)
    up, X = Vector((0, 0, 1)), Vector((1, 0, 0))
    r = 0.03
    for sx in (-1, 1):                                    # A-frame trestles
        top = Vector((sx * L * 0.5, 0.0, Hh))
        feet = [Vector((sx * L * 0.5, sy * Hh * 0.32, 0.0)) for sy in (-1, 1)]
        for f in feet:
            B.tube([f, top + (f - top).normalized() * -0.04], [r, r], 7, M_WOOD, dowel * rng.uniform(0.92, 1.05))
        B.tube([feet[0].lerp(top, 0.35), feet[1].lerp(top, 0.35)], [r * 0.8] * 2, 7, M_WOOD, dowel * 0.95)
        B.tube([top - up * 0.06, top + up * 0.02], [r * 1.6] * 2, 8, M_THREAD, tb)
    bar_z = Hh - 0.02
    B.tube([Vector((-L * 0.5 - 0.12, 0, bar_z)), Vector((L * 0.5 + 0.12, 0, bar_z))], [r, r], 8, M_WOOD, dowel)
    if p.net:
        x0, x1 = -L * 0.42, L * 0.12
        Lh = Hh * 0.62
        string = to_rgb("#e6dcc6")
        nz = B.nz

        def net_pt(u, s, t):                               # s = side (-1/+1), t = 0 at the bar .. 1 at the hem
            x = x0 + (x1 - x0) * u
            y = s * (0.04 + Hh * 0.1 * math.sin(min(1.0, t * 1.6) * math.pi / 2)) + 0.03 * nz.n(u * 4, t * 3, s)
            hem = 0.08 * Hh * math.sin(u * math.pi * 3 + s)
            return Vector((x, y, bar_z + r - (Lh + hem) * t))
        nu, nt = max(6, int((x1 - x0) / 0.09)), 7
        for s in (-1, 1):
            for k in range(1, nt + 1):                     # horizontal strings
                t = k / nt
                B.tube([net_pt(i / 12, s, t) for i in range(13)], [0.007] * 13, 4, M_THREAD, string, caps=False)
        for i in range(nu + 1):                            # vertical strings, over the bar
            u = i / nu
            path = [net_pt(u, -1, 1 - k / 6) for k in range(7)] + [net_pt(u, 1, k / 6) for k in range(1, 7)]
            B.tube(path, [0.007] * len(path), 4, M_THREAD, string, caps=False)
        for s in (-1, 1):
            for k in range(int(p.floats)):
                u = (k + 0.5) / max(1, int(p.floats))
                B.ball(net_pt(u, s, 1.0), 0.04, M_WOOD, to_rgb("#c89a5a"), lumps=0.05, squash=0.8, sub=1)
    cols = [to_rgb(p.pom_color_a), ta, to_rgb(p.felt_color)]
    for k in range(int(p.rack_yarn)):                      # yarn hung over the bar to dry
        x = rng.uniform(L * 0.18, L * 0.45)
        Lh = Hh * rng.uniform(0.3, 0.55)
        col = cols[rng.randrange(3)] * rng.uniform(0.9, 1.05)
        path = []
        for i in range(9):
            t = i / 8
            s = -1 if t < 0.5 else 1
            tt = abs(t - 0.5) * 2
            path.append(Vector((x + 0.01 * i, s * (r + 0.02) * (1 if tt > 0.05 else tt * 20), bar_z + r * 1.2 - Lh * tt ** 1.3)))
        B.tube(path, [0.02] * 9, 5, M_THREAD, col)


def _lantern(B, rng, p):
    s, Hh = p.width, p.height
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    v0 = len(B.V)
    B.box(Vector((0, 0, 0.025)), X, Y, up, s * 0.5, s * 0.5, 0.025, M_CARD, cb)
    B.box(Vector((0, 0, 0.07)), X, Y, up, s * 0.45, s * 0.45, 0.02, M_CARD, ca)
    for k, (w, z, h) in enumerate(((0.55, Hh, 0.03), (0.42, Hh + 0.06, 0.03), (0.28, Hh + 0.12, 0.03), (0.14, Hh + 0.17, 0.025))):
        B.box(Vector((0, 0, z)), X, Y, up, s * w, s * w, h, M_CARD, ca if k % 2 else cb)
    post = 0.035
    inset = s * 0.45 - post
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box(Vector((sx * inset, sy * inset, (0.09 + Hh - 0.03) * 0.5)), X, Y, up, post, post,
                  (Hh - 0.03 - 0.09) * 0.5, M_CARD, cb)
    wc = to_rgb(p.window_color)
    B.glow = tuple(float(c) * p.lantern_glow for c in to_rgb(p.glow_color))
    for ax, n in ((X, Y), (Y, X)):                         # paper windows between the posts
        for sg in (-1, 1):
            B.box(n * (sg * inset) + up * ((0.09 + Hh - 0.03) * 0.5), ax, n, up, inset - post, 0.006,
                  (Hh - 0.12) * 0.5 - 0.01, M_PAPER, wc * rng.uniform(0.95, 1.05))
    if p.lantern_glow > 0:                                # a little glowing wick inside
        B.ball(up * (Hh * 0.45), s * 0.08, M_BEAD, to_rgb(p.glow_color), lumps=0.02, sub=1)
    B.glow = (0.0, 0.0, 0.0)
    handle = [up * (Hh + 0.2) + X * (s * 0.22 * math.cos(math.pi * i / 10)) + up * (s * 0.3 * math.sin(math.pi * i / 10))
              for i in range(11)]
    B.tube(handle, [0.012] * 11, 6, M_WOOD, to_rgb("#8a9098"))
    B.ball(up * (Hh + 0.2) + X * (s * 0.12), s * 0.16, M_MOSS, to_rgb(p.moss_color), lumps=0.35, squash=0.5, sub=2)
    if p.crush > 0:                                       # washed up: tilted and skewed
        a = math.radians(22.0 * p.crush)
        sh = 0.18 * p.crush
        for i in range(v0, len(B.V)):
            x, y, z = B.V[i]
            x += sh * z
            y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
            B.V[i] = (x, y, z + s * 0.5 * math.sin(a))
        B.ball(Vector((s * 0.45, -s * 0.2, 0.03)), s * 0.18, M_MOSS, to_rgb(p.moss_color), lumps=0.35, squash=0.45, sub=2)



# ---------------------------------------------------------------------------- shared village bits

def _soft_box(B, c, hx, hy, hz, col, mat=M_CLAY, sub=2):
    """Rounded clay block (no crisp edges): a superellipsoid-ish lump."""
    bv, bf = icosphere(sub)
    base = len(B.V)
    e = 6.0
    for x, y, z in bv:
        r = (abs(x) ** e + abs(y) ** e + abs(z) ** e) ** (-1.0 / e)
        B.add_v(c + Vector((x * r * hx, y * r * hy, z * r * hz)), col * (0.92 + 0.08 * z))
    for f in bf:
        B.add_f(tuple(base + i for i in f), mat)


def _bevel_box(B, c, hx, hy, hz, bev, col, mat=M_CLAY):
    """Soft clay brick: a box with bevelled edges and corners, smooth shaded (about 44 triangles)."""
    bev = min(bev, hx * 0.45, hy * 0.45, hz * 0.45)
    idx = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                idx[(sx, sy, sz, 0)] = B.add_v(c + Vector((sx * hx, sy * (hy - bev), sz * (hz - bev))), col)
                idx[(sx, sy, sz, 1)] = B.add_v(c + Vector((sx * (hx - bev), sy * hy, sz * (hz - bev))), col)
                idx[(sx, sy, sz, 2)] = B.add_v(c + Vector((sx * (hx - bev), sy * (hy - bev), sz * hz)), col * 1.03)

    def face(keys):
        f = [idx[k] for k in keys]
        pts = [Vector(B.V[i]) for i in f]
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        cen = sum(pts, Vector((0, 0, 0))) / len(pts)
        B.add_f(f if n.dot(cen - c) > 0 else list(reversed(f)), mat)
    for s_ in (-1, 1):
        face([(s_, -1, -1, 0), (s_, 1, -1, 0), (s_, 1, 1, 0), (s_, -1, 1, 0)])
        face([(-1, s_, -1, 1), (1, s_, -1, 1), (1, s_, 1, 1), (-1, s_, 1, 1)])
        face([(-1, -1, s_, 2), (1, -1, s_, 2), (1, 1, s_, 2), (-1, 1, s_, 2)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            face([(sx, sy, -1, 0), (sx, sy, 1, 0), (sx, sy, 1, 1), (sx, sy, -1, 1)])
        for sz in (-1, 1):
            face([(sx, -1, sz, 0), (sx, 1, sz, 0), (sx, 1, sz, 2), (sx, -1, sz, 2)])
    for sy in (-1, 1):
        for sz in (-1, 1):
            face([(-1, sy, sz, 1), (1, sy, sz, 1), (1, sy, sz, 2), (-1, sy, sz, 2)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                face([(sx, sy, sz, 0), (sx, sy, sz, 1), (sx, sy, sz, 2)])


def _flower5(B, c, n, size, col, cc):
    n = n.normalized()
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)
    for k in range(5):
        a = TAU * k / 5
        B.ball(c + (t1 * math.cos(a) + t2 * math.sin(a)) * (size * 0.5), size * 0.36, M_FELT, col, lumps=0.05, sub=0)
    B.ball(c + n * (size * 0.1), size * 0.26, M_FELT, cc, lumps=0.05, sub=0)


def _fence(B, rng, p, a, b, h):
    """Twig fence between a and b: posts every ~0.8 m, two crooked rails, twine at the joints."""
    up = Vector((0, 0, 1))
    wood, tw = to_rgb(p.wood_color), to_rgb("#c8b48a")
    L = (b - a).length
    n = max(1, int(round(L / 0.8)))
    tops = []
    for i in range(n + 1):
        q = a.lerp(b, i / n) + Vector((_jit(rng, 0.03), _jit(rng, 0.03), 0))
        r = rng.uniform(0.025, 0.035)
        top = q + up * (h * rng.uniform(0.95, 1.08)) + Vector((_jit(rng, 0.03), _jit(rng, 0.03), 0))
        B.tube([q - up * 0.1, q.lerp(top, 0.5) + Vector((_jit(rng, 0.015), _jit(rng, 0.015), 0)), top], [r, r * 0.95, r * 0.85],
               6, M_WOOD, wood * rng.uniform(0.85, 1.1))
        tops.append((q, top))
        if rng.random() < 0.4:
            B.ball(q + up * 0.03, 0.07, M_MOSS, to_rgb(p.moss_color), lumps=0.35, squash=0.6, sub=1)
    for hh in (0.4, 0.82):
        for (q0, t0), (q1, t1) in zip(tops, tops[1:]):
            p0, p1 = q0.lerp(t0, hh + _jit(rng, 0.05)), q1.lerp(t1, hh + _jit(rng, 0.05))
            mid = p0.lerp(p1, 0.5) + Vector((_jit(rng, 0.02), _jit(rng, 0.02), _jit(rng, 0.02)))
            B.tube([p0, mid, p1], [0.02] * 3, 5, M_WOOD, wood * rng.uniform(0.9, 1.1))
            B.tube([p0 - up * 0.03, p0 + up * 0.03], [0.04] * 2, 6, M_THREAD, tw)


def _sack(B, rng, c, r, col):
    B.ball(c + Vector((0, 0, r * 0.75)), r, M_FELT, col, lumps=0.12, squash=0.85, sub=1)
    B.ball(c + Vector((0, 0, r * 1.62)), r * 0.32, M_FELT, col * 0.95, lumps=0.2, sub=0)
    B.tube([c + Vector((0, 0, r * 1.38)), c + Vector((0, 0, r * 1.46))], [r * 0.3] * 2, 6, M_THREAD, to_rgb("#c8b48a"))


def _pot(B, c, r, h, col):
    prof = [(True, lambda th: (0.0, 0.0)), (False, lambda th: (r * 0.7, 0.0)), (False, lambda th: (r, h * 0.45)),
            (False, lambda th: (r * 0.65, h * 0.88)), (False, lambda th: (r * 0.75, h)), (False, lambda th: (r * 0.55, h)),
            (True, lambda th: (0.0, h * 0.75))]
    _revolve(B, c, prof, 14, M_CLAY, lambda k: col)


def _small_lantern(B, c, size, lit, p):
    """Little hanging card lantern centred on c (top at c)."""
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    card = to_rgb("#5a4632")
    w, h = size * 0.5, size
    B.box(c - up * 0.015, X, Y, up, w * 1.2, w * 1.2, 0.015, M_CARD, card)
    B.box(c - up * (h + 0.015), X, Y, up, w * 1.15, w * 1.15, 0.015, M_CARD, card)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box(c + X * (sx * w) + Y * (sy * w) - up * (h * 0.5), X, Y, up, 0.012, 0.012, h * 0.5, M_CARD, card)
    if lit:
        B.glow = tuple(float(v) for v in to_rgb(p.glow_color))
    B.box(c - up * (h * 0.5), X, Y, up, w * 0.92, w * 0.92, h * 0.47, M_PAPER,
          to_rgb(p.glow_color) if lit else to_rgb(p.window_color) * 0.8)
    B.glow = (0.0, 0.0, 0.0)


def _chimney(B, p, x, y, z0, z1):
    col = to_rgb(p.clay_color)
    r = 0.13
    prof = [(False, lambda th: (r, z0)), (False, lambda th: (r * 1.02, z1 - 0.06)), (False, lambda th: (r * 1.2, z1 - 0.03)),
            (False, lambda th: (r * 1.18, z1 + 0.03)), (False, lambda th: (r * 0.8, z1 + 0.04)),
            (True, lambda th: (0.0, z1 - 0.05))]
    _revolve(B, Vector((x, y, 0)), prof, 14, M_CLAY, lambda k: col)
    if getattr(p, "foil_cap", False):
        B.ball(Vector((x, y, z1 + 0.08)), r * 1.35, M_FOIL, to_rgb("#b8bcc4"), lumps=0.35, squash=0.7, sub=1)


def _roof_extras(B, rng, p, top, planes, S, hy, W, D, z_eave):
    if p.chimney:
        dirv, nrm = planes[1]
        q = top + dirv * (S * 0.35) + Vector((0, hy * 0.3, 0))
        _chimney(B, p, q.x, q.y, z_eave, top.z + 0.45)
    if p.roof_flowers > 0:
        pal = [to_rgb(p.pom_color_b), to_rgb(p.pom_color_c), to_rgb(p.shutter_color) * 1.15]
        lift = 0.24 if p.roof_style == "FELT" else 0.05
        for k in range(int(p.roof_flowers)):
            dirv, nrm = planes[rng.randrange(2)]
            q = top + dirv * (S * rng.uniform(0.05, 0.9)) + Vector((0, rng.uniform(-hy, hy) * 0.9, 0)) + nrm * lift
            _flower5(B, q, nrm, rng.uniform(0.11, 0.15), pal[rng.randrange(3)], to_rgb(p.pom_color_b) * 0.9)


def _legs(B, rng, p, half, zp):
    up = Vector((0, 0, 1))
    dowel, ta, tb = to_rgb(p.dowel_color), to_rgb(p.thread_color), to_rgb(p.thread_color_b)
    r = 0.045
    for x, y in [(sx * (half - 0.08), sy * (half - 0.08)) for sx in (-1, 1) for sy in (-1, 1)]:
        q0, q1 = Vector((x * 1.08, y * 1.08, -0.15)), Vector((x, y, zp - 0.06))
        B.tube([q0, q1], [r, r], 8, M_WOOD, dowel * rng.uniform(0.92, 1.05))
        for hh in (0.1, 0.5, 0.92):
            q = q0.lerp(q1, hh)
            B.tube([q - up * 0.035, q + up * 0.035], [r * 1.35] * 2, 8, M_THREAD, ta if hh != 0.5 else tb)
    for (ax, ay), (bx, by) in [((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))]:
        a = Vector((ax * (half - 0.08), ay * (half - 0.08), 0.0))
        b = Vector((bx * (half - 0.08), by * (half - 0.08), 0.0))
        for z0, z1 in ((0.1, 0.48), (0.48, 0.1), (0.52, 0.9), (0.9, 0.52)):
            B.stick(a + up * (zp * z0), b + up * (zp * z1), 0.03, 0.016, M_WOOD, dowel * 0.94)


def _felt_sheet(B, origin, au, av, lu, lv, T, col_fn, hem_fn, nu=4, nv=16):
    """Felt sheet: top and bottom surfaces over a u (slope) x v (across) grid, thick edges, hem at u = 1."""
    nrm = au.cross(av).normalized()
    if nrm.z < 0:
        nrm = -nrm
    top, bot = [], []
    for i in range(nu + 1):
        u = i / nu
        rt, rb = [], []
        for j in range(nv + 1):
            v = j / nv
            q = origin + au * (lu * u) + av * (lv * (v - 0.5))
            if i == nu:
                q = q - Vector((0, 0, hem_fn(v)))
            puff = math.sin(math.pi * min(1.0, u * 1.2 + 0.05)) ** 0.5 * math.sin(math.pi * v) ** 0.4
            c = col_fn(u, v)
            rt.append(B.add_v(q + nrm * (T * (0.35 + 0.65 * puff)), c))
            rb.append(B.add_v(q, c * 0.8))
        top.append(rt)
        bot.append(rb)
    for i in range(nu):
        for j in range(nv):
            B.add_f((top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]), M_FELT)
            B.add_f((bot[i][j], bot[i + 1][j], bot[i + 1][j + 1], bot[i][j + 1]), M_FELT)
    ring = [(i, 0) for i in range(nu + 1)] + [(nu, j) for j in range(1, nv + 1)] + \
           [(i, nv) for i in range(nu - 1, -1, -1)] + [(0, j) for j in range(nv - 1, 0, -1)]
    for k in range(len(ring)):
        i0, j0 = ring[k]
        i1, j1 = ring[(k + 1) % len(ring)]
        B.add_f((top[i0][j0], bot[i0][j0], bot[i1][j1], top[i1][j1]), M_FELT)


# ---------------------------------------------------------------------------- village builds

def _forge(B, rng, p):
    W, D, H = p.width, p.depth, p.height
    t = p.card_thickness
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    dowel, clay = to_rgb(p.dowel_color), to_rgb(p.clay_color)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    B.box(Vector((0, 0, 0.03)), X, Y, up, W * 0.5 + 0.1, D * 0.5 + 0.1, 0.03, M_CARD, cb * 0.95)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.box(Vector((sx * (W * 0.5 - 0.05), sy * (D * 0.5 - 0.05), H * 0.5)), X, Y, up, 0.045, 0.045, H * 0.5,
                  M_WOOD, dowel * rng.uniform(0.9, 1.05))
    for sy in (-1, 1):
        B.box(Vector((0, sy * (D * 0.5 - 0.05), H - 0.04)), X, Y, up, W * 0.5, 0.04, 0.04, M_WOOD, dowel * 0.9)
        for sx in (-1, 1):                              # knee braces
            B.stick(Vector((sx * (W * 0.5 - 0.05), sy * (D * 0.5 - 0.05), H * 0.72)),
                    Vector((sx * (W * 0.5 - 0.4), sy * (D * 0.5 - 0.05), H - 0.06)), 0.04, 0.025, M_WOOD, dowel * 0.9)
    _wall(B, rng, p, Vector((-W * 0.5, D * 0.5 - 0.02, 0.06)), X, W, H * 0.92, Y, [], ca * 0.95)
    _wall(B, rng, p, Vector((-W * 0.5 + 0.02, -D * 0.5, 0.06)), Y, D, H * 0.55, X, [], ca)
    top, planes, S, hy = _roof(B, rng, p, H, W, D, (ca, cb))
    # clay hearth with glowing coals, its chimney through the roof
    hx, hy_ = W * 0.22, D * 0.18
    _soft_box(B, Vector((hx, hy_, 0.32)), 0.42, 0.36, 0.3, clay)
    _soft_box(B, Vector((hx, hy_ + 0.08, 0.72)), 0.3, 0.26, 0.24, clay * 0.95)
    B.glow = tuple(float(v) for v in to_rgb("#ff9a3a"))
    for k in range(9):
        B.ball(Vector((hx + _jit(rng, 0.16), hy_ - 0.22 + _jit(rng, 0.06), 0.6 + _jit(rng, 0.03))), rng.uniform(0.04, 0.06),
               M_BEAD, to_rgb("#f0b040") * rng.uniform(0.9, 1.1), lumps=0.1, sub=0)
    B.glow = (0.0, 0.0, 0.0)
    _chimney(B, p, hx, hy_ + 0.12, 0.9, top.z + 0.5)
    # anvil on a stump, tool rack
    ax, ay = -W * 0.12, -D * 0.12
    B.tube([Vector((ax, ay, 0.06)), Vector((ax, ay, 0.42))], [0.16, 0.15], 10, M_WOOD, to_rgb(p.wood_color))
    _soft_box(B, Vector((ax, ay, 0.5)), 0.16, 0.08, 0.08, clay * 0.75)
    B.tube([Vector((ax + 0.14, ay, 0.53)), Vector((ax + 0.3, ay, 0.55))], [0.06, 0.012], 8, M_CLAY, clay * 0.75)
    rx = -W * 0.38
    for sy in (-1, 1):
        B.stick(Vector((rx, D * 0.3 + sy * 0.25, 0.06)), Vector((rx, D * 0.3 + sy * 0.25, 0.95)), 0.035, 0.035, M_WOOD, dowel)
    B.stick(Vector((rx, D * 0.3 - 0.3, 0.85)), Vector((rx, D * 0.3 + 0.3, 0.85)), 0.03, 0.03, M_WOOD, dowel)
    for k in range(3):
        y = D * 0.3 - 0.18 + 0.18 * k
        B.stick(Vector((rx + 0.02, y, 0.85)), Vector((rx + 0.04, y, 0.45)), 0.02, 0.012, M_WOOD, to_rgb("#5a5a5e"))


def _stall(B, rng, p):
    W, D, H = p.width, p.depth, p.height
    t = p.card_thickness
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    dowel, clay = to_rgb(p.dowel_color), to_rgb(p.clay_color)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    ch = 0.75
    B.box(Vector((0, -D * 0.25, ch * 0.5)), X, Y, up, W * 0.5, D * 0.22, ch * 0.5, M_CARD, cb)
    B.box(Vector((0, -D * 0.25, ch + 0.02)), X, Y, up, W * 0.52, D * 0.25, 0.02, M_CARD, ca)
    for sx in (-1, 1):
        for sy, hh in ((-1, H * 0.85), (1, H)):
            q0 = Vector((sx * (W * 0.5 - 0.04), sy * (D * 0.5 - 0.04), 0.0))
            B.tube([q0, q0 + up * hh], [0.04, 0.035], 8, M_WOOD, dowel)
            B.tube([q0 + up * (hh * 0.8 - 0.04), q0 + up * (hh * 0.8 + 0.04)], [0.055] * 2, 8, M_THREAD,
                   to_rgb(p.thread_color))
    if p.awning:
        a0 = Vector((0, D * 0.5 + 0.05, H + 0.02))
        a1 = Vector((0, -D * 0.5 - 0.35, H * 0.8))
        au = (a1 - a0)
        fa, fb = to_rgb(p.flag_color_a), to_rgb(p.flag_color_b)
        stripes = max(4, int(W / 0.25))
        _felt_sheet(B, a0, au.normalized(), X, au.length, W + 0.2, 0.05,
                    lambda u, v: fa if int(v * stripes) % 2 == 0 else fb,
                    lambda v: 0.05 + 0.06 * abs(math.sin(v * stripes * math.pi)), nu=4, nv=stripes * 4)
    else:
        _wall(B, rng, p, Vector((-W * 0.5, D * 0.5 - 0.02, 0.0)), X, W, H, Y, [], ca * 0.95)
        _roof(B, rng, p, H, W, D, (ca, cb))
    goods = int(p.goods)
    for k in range(goods):
        x = -W * 0.42 + W * 0.84 * (k + 0.5) / max(1, goods)
        q = Vector((x + _jit(rng, 0.04), -D * 0.25 + _jit(rng, 0.08), ch + 0.04))
        kind = k % 3
        if kind == 0:
            _pot(B, q, rng.uniform(0.07, 0.1), rng.uniform(0.15, 0.22), clay * rng.uniform(0.8, 1.3))
        elif kind == 1:
            _sack(B, rng, q, rng.uniform(0.07, 0.09), to_rgb("#c8b490") * rng.uniform(0.9, 1.05))
        else:
            for f in range(4):
                B.ball(q + Vector((_jit(rng, 0.06), _jit(rng, 0.06), 0.04 + 0.03 * (f // 3))), 0.04, M_FELT,
                       to_rgb(p.pom_color_b) * rng.uniform(0.9, 1.1), lumps=0.05, sub=1)
    for k in range(3):                                   # sacks on the ground
        _sack(B, rng, Vector((-W * 0.4 + 0.3 * k, -D * 0.6 - 0.1, 0.0)), 0.11, to_rgb("#c8b490") * rng.uniform(0.85, 1.05))
    n = int(p.lantern_string)
    if n > 0:
        a, b = Vector((-W * 0.5, -D * 0.5 - 0.04, H * 0.78)), Vector((W * 0.5, -D * 0.5 - 0.04, H * 0.78))
        pts = [a.lerp(b, i / 12) - up * (0.12 * math.sin(math.pi * i / 12)) for i in range(13)]
        B.tube(pts, [0.008] * 13, 4, M_THREAD, to_rgb(p.thread_color_b), caps=False)
        for i in range(n):
            u = (i + 0.5) / n
            q = a.lerp(b, u) - up * (0.12 * math.sin(math.pi * u))
            _small_lantern(B, q - up * 0.02, 0.16, p.lantern_glow > 0 and (i % 2 == 0), p)


def _watchtower(B, rng, p):
    zp = p.tower_legs
    half = max(0.5, p.width * 0.5)
    ca, cb = to_rgb(p.card_color), to_rgb(p.card_color_b)
    dowel = to_rgb(p.dowel_color)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    _legs(B, rng, p, half, zp)
    B.box(Vector((0, 0, zp - 0.03)), X, Y, up, half + 0.08, half + 0.08, 0.035, M_CARD, cb)
    rail = 0.45
    for ax, n in ((X, Y), (Y, X)):
        for sg in (-1, 1):
            B.box(n * (sg * half) + up * (zp + rail * 0.5), ax, n, up, half, p.card_thickness * 0.5, rail * 0.5, M_CARD, ca)
    ch = 1.05
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = Vector((sx * (half - 0.04), sy * (half - 0.04), zp))
            B.box(q + up * (ch * 0.5), X, Y, up, 0.035, 0.035, ch * 0.5, M_WOOD, dowel)
    pr = type("PR", (), {})()
    for k in ("roof_style", "roof_pitch", "card_thickness", "roof_moss", "pompoms", "moss_color", "pom_color_a",
              "pom_color_b", "pom_color_c", "felt_color", "wobble"):
        setattr(pr, k, getattr(p, k))
    pr.overhang = 0.18
    top, planes, S, hy = _roof(B, rng, pr, zp + ch, half * 2, half * 2, (ca, cb))
    _small_lantern(B, up * (zp + ch - 0.02), 0.32, p.lantern_glow > 0, p)
    if p.flag:
        f0 = top + up * 0.02
        B.tube([f0, f0 + up * 0.55], [0.015, 0.012], 6, M_WOOD, dowel)
        B.flag(f0 + up * 0.55, f0 + up * 0.55 + X * 0.35 + up * -0.12, 0.2, M_PAPER, to_rgb(p.flag_color_a), tri=True)


# ---------------------------------------------------------------------------- props

def _well(B, rng, p):
    clay, ca = to_rgb(p.clay_color), to_rgb(p.card_color)
    dowel = to_rgb(p.dowel_color)
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    R, h = 0.42, 0.5
    prof = [(False, lambda th: (R, 0.0)), (False, lambda th: (R * 1.04, h * 0.5)), (False, lambda th: (R * 1.0, h - 0.04)),
            (False, lambda th: (R * 0.96, h)), (False, lambda th: (R * 0.8, h + 0.02))]
    _revolve(B, Vector((0, 0, 0)), prof, 24, M_CLAY, lambda k: clay)
    lid = [(False, lambda th: (R * 0.82, h)), (False, lambda th: (R * 0.84, h + 0.05)),
           (False, lambda th: (R * 0.6, h + 0.09)), (True, lambda th: (0.0, h + 0.11))]
    _revolve(B, Vector((0, 0, 0)), lid, 24, M_CLAY, lambda k: clay * 0.9)
    if p.lit:                                           # the flame rune glows on the lid
        B.glow = tuple(float(v) for v in to_rgb("#ff8a3a"))
    for k, (dx, dz, r) in enumerate(((0.0, 0.0, 0.05), (0.03, 0.06, 0.035), (-0.02, 0.1, 0.025), (0.0, 0.135, 0.015))):
        B.ball(Vector((dx, -0.05 + dz * 0.6, h + 0.11)), r, M_BEAD, to_rgb("#ff8a3a"), lumps=0.05, squash=0.35, sub=1)
    B.glow = (0.0, 0.0, 0.0)
    for sx in (-1, 1):
        B.box(Vector((sx * (R + 0.04), 0, (h + 1.15) * 0.5)), X, Y, up, 0.035, 0.035, (1.15 + 0.1 - h) * 0.5 + h * 0.5,
              M_WOOD, dowel)
    B.stick(Vector((-R - 0.2, 0, 0.95)), Vector((R + 0.06, 0, 0.95)), 0.03, 0.03, M_WOOD, dowel)
    B.stick(Vector((-R - 0.2, 0, 0.95)), Vector((-R - 0.2, -0.15, 0.85)), 0.025, 0.025, M_WOOD, dowel)
    pr = type("PR", (), {})()
    for k in ("roof_pitch", "card_thickness", "moss_color", "pom_color_a", "pom_color_b", "pom_color_c", "felt_color",
              "wobble"):
        setattr(pr, k, getattr(p, k))
    pr.roof_style, pr.overhang, pr.roof_moss, pr.pompoms = "CARD", 0.12, 0, 0
    _roof(B, rng, pr, 1.2, 2 * R + 0.12, 0.6, (ca, to_rgb(p.card_color_b)))
    _pot(B, Vector((R + 0.35, -0.25, 0.0)), 0.1, 0.17, clay * 1.1)


def _dummy(B, rng, p):
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    dowel, hay = to_rgb(p.dowel_color), to_rgb(p.hay_color)
    tw = to_rgb("#a08a5a")
    n = int(p.count)
    for k in range(n):
        x = (k - (n - 1) * 0.5) * 0.75
        c = Vector((x, 0, 0))
        for a in (0.5, -0.5):                            # crossed stand
            d = Vector((math.cos(a + k), math.sin(a + k), 0.0)) * 0.32
            B.stick(c - d + up * 0.02, c + d + up * 0.02, 0.05, 0.025, M_WOOD, dowel)
        B.box(c + up * 0.55, X, Y, up, 0.03, 0.03, 0.53, M_WOOD, dowel)
        col = hay if k % 2 == 0 else to_rgb(p.pom_color_c)
        B.ball(c + up * 1.05, 0.22, M_FELT, col, lumps=0.1, squash=1.25, sub=2)
        B.ball(c + up * 1.48, 0.13, M_TUFT, hay * 1.05, lumps=0.25, sub=1)
        for sg in (-1, 1):
            a0 = c + up * 1.2 + X * (sg * 0.15)
            a1 = a0 + X * (sg * 0.28) - up * 0.04
            B.tube([a0, a1], [0.05, 0.045], 6, M_THREAD, hay)
            for f in range(4):                              # straw tassel ends
                B.tube([a1, a1 + Vector((sg * 0.08, _jit(rng, 0.05), -0.04 - 0.03 * f))], [0.012, 0.008], 4, M_THREAD, hay * 1.05)
        for f in range(6):                                  # straw skirt
            a = TAU * f / 6
            q = c + up * 0.86 + Vector((math.cos(a), math.sin(a), 0)) * 0.17
            B.tube([q, q + Vector((math.cos(a) * 0.04, math.sin(a) * 0.04, -0.14))], [0.02, 0.012], 4, M_THREAD, hay)
        for z in (0.95, 1.15):                              # twine binding
            B.tube([c + up * (z - 0.02), c + up * (z + 0.02)], [0.215, 0.215], 12, M_THREAD, tw, caps=False)


def _signpost(B, rng, p):
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    ca, dowel = to_rgb(p.card_color), to_rgb(p.dowel_color)
    B.box(up * 0.85, X, Y, up, 0.04, 0.04, 0.85, M_WOOD, dowel)
    B.box(up * 0.015, X, Y, up, 0.3, 0.3, 0.015, M_CARD, to_rgb(p.card_color_b))
    B.ball(up * 0.05, 0.28, M_MOSS, to_rgb(p.moss_color), lumps=0.35, squash=0.25, sub=2)
    for k in range(int(p.count)):
        z = 1.5 - 0.3 * k
        a = rng.uniform(-0.6, 0.6) + (math.pi if k % 2 else 0.0)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        side = up.cross(d)
        L = rng.uniform(0.45, 0.6)
        poly = [(0.0, -0.08), (L - 0.1, -0.08), (L, 0.0), (L - 0.1, 0.08), (0.0, 0.08)]
        B.prism(poly, up * z + d * 0.02, d, up, side, 0.025, M_CARD, ca * rng.uniform(0.9, 1.05))
        B.tube([up * (z - 0.06) - d * 0.0, up * (z + 0.06)], [0.055] * 2, 6, M_THREAD, to_rgb("#a08a5a"))


def _fence_prop(B, rng, p):
    _fence(B, rng, p, Vector((-p.width * 0.5, 0, 0)), Vector((p.width * 0.5, 0, 0)), p.height)


def _haystack(B, rng, p):
    hay = to_rgb(p.hay_color)
    up = Vector((0, 0, 1))
    R = p.width * 0.5
    B.ball(up * (R * 0.55), R, M_FELT, hay * 0.9, lumps=0.08, squash=1.05, sub=2)
    for k in range(int(10 + R * 20)):                    # yarn straw draped from the crown
        a = TAU * k / int(10 + R * 20) + _jit(rng, 0.1)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        pts = [up * (R * 1.55) + d * (R * 0.1)]
        for i in range(1, 7):
            t = i / 6
            ang = t * math.pi * 0.62
            pts.append(up * (R * 0.55) + d * (R * 1.03 * math.sin(ang + 0.15)) + up * (R * math.cos(ang + 0.15) * 1.0))
        B.tube(pts, [0.035 * max(0.6, R)] * 7, 5, M_THREAD, hay * rng.uniform(0.9, 1.12))
    B.tube([up * (R * 0.6), up * (R * 0.72)], [R * 1.02, R * 1.0], 16, M_THREAD, to_rgb("#a08a5a"), caps=False)


def _cart(B, rng, p):
    ca, cb, clay = to_rgb(p.card_color), to_rgb(p.card_color_b), to_rgb(p.clay_color)
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    L, Wd, h = p.width, p.width * 0.62, 0.32
    z = 0.32
    B.box(Vector((0, 0, z)), X, Y, up, L * 0.5, Wd * 0.5, 0.02, M_CARD, cb)
    for ax, n, hl in ((X, Y, L * 0.5), (Y, X, Wd * 0.5)):
        for sg in (-1, 1):
            off = Wd * 0.5 if n is Y else L * 0.5
            B.box(n * (sg * off) + up * (z + h * 0.5), ax, n, up, hl, 0.015, h * 0.5, M_CARD, ca * rng.uniform(0.92, 1.04))
    for sg in (-1, 1):                                    # clay wheels
        prof = [(True, lambda th: (0.0, -0.05)), (False, lambda th: (0.24, -0.05)), (False, lambda th: (0.26, 0.0)),
                (False, lambda th: (0.24, 0.05)), (True, lambda th: (0.0, 0.05))]
        vb = len(B.V)
        _revolve(B, Vector((0, 0, 0)), prof, 20, M_CLAY, lambda k: clay * 0.9)
        for i in range(vb, len(B.V)):                     # stand the wheel up on its edge beside the tray
            x, y, zz = B.V[i]
            B.V[i] = (x, sg * (Wd * 0.5 + 0.06) + zz, y + 0.26)
    for sg in (-1, 1):
        B.stick(Vector((L * 0.5, sg * Wd * 0.3, z)), Vector((L * 0.5 + 0.55, sg * Wd * 0.33, z - 0.12)), 0.035, 0.03, M_WOOD,
                to_rgb(p.dowel_color))
    B.stick(Vector((-L * 0.45, 0, z - 0.02)), Vector((-L * 0.45, 0, 0.0)), 0.03, 0.03, M_WOOD, to_rgb(p.dowel_color))
    for k in range(int(p.count)):
        _sack(B, rng, Vector((_jit(rng, L * 0.3), _jit(rng, Wd * 0.25), z + 0.02)), rng.uniform(0.09, 0.12),
              to_rgb("#c8b490") * rng.uniform(0.85, 1.05))


def _lamppost(B, rng, p):
    up, X = Vector((0, 0, 1)), Vector((1, 0, 0))
    dowel, tw = to_rgb(p.dowel_color), to_rgb("#a08a5a")
    H = p.height
    B.tube([Vector((0, 0, -0.05)), up * H], [0.04, 0.035], 8, M_WOOD, dowel)
    B.tube([up * (H - 0.08), up * (H - 0.08) + X * 0.42], [0.025, 0.022], 6, M_WOOD, dowel)
    B.stick(up * (H * 0.82), up * (H - 0.08) + X * 0.25, 0.025, 0.02, M_WOOD, dowel)
    for z in (0.15, 0.35, H * 0.82):
        B.tube([up * (z - 0.05), up * (z + 0.05)], [0.055] * 2, 8, M_THREAD, tw)
    B.tube([up * (H - 0.08) + X * 0.38, up * (H - 0.2) + X * 0.38], [0.007] * 2, 4, M_THREAD, tw)
    _small_lantern(B, up * (H - 0.2) + X * 0.38, 0.26, p.lit, p)


def _bench(B, rng, p):
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    dowel = to_rgb(p.dowel_color)
    L = p.width
    for k in range(4):                                    # seat slats
        B.box(Vector((0, -0.15 + 0.1 * k, 0.42)), X, Y, up, L * 0.5, 0.04, 0.012, M_WOOD, dowel * rng.uniform(0.92, 1.05))
    for k in range(2):                                    # back slats
        B.box(Vector((0, 0.2, 0.62 + 0.13 * k)), X, Y, up, L * 0.5, 0.012, 0.045, M_WOOD, dowel * rng.uniform(0.92, 1.05))
    for sx in (-1, 1):
        x = sx * (L * 0.5 - 0.08)
        B.stick(Vector((x, -0.2, 0.0)), Vector((x, 0.12, 0.41)), 0.04, 0.02, M_WOOD, dowel)
        B.stick(Vector((x, 0.12, 0.0)), Vector((x, -0.2, 0.41)), 0.04, 0.02, M_WOOD, dowel)
        B.stick(Vector((x, 0.2, 0.0)), Vector((x, 0.22, 0.85)), 0.04, 0.02, M_WOOD, dowel)
        B.tube([Vector((x, -0.04, 0.2)), Vector((x, -0.04, 0.26))], [0.06] * 2, 6, M_THREAD, to_rgb("#a08a5a"))
    B.ball(Vector((L * 0.2, 0.08, 0.6)), 0.17, M_FELT, to_rgb(p.pom_color_c), lumps=0.05, squash=0.45, sub=2)


def _flowerbox(B, rng, p):
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    dowel = to_rgb(p.dowel_color)
    L, Wd, h = p.width, 0.32, 0.24
    for ax, n, hl, off in ((X, Y, L * 0.5, Wd * 0.5), (Y, X, Wd * 0.5, L * 0.5)):
        for sg in (-1, 1):
            for k in range(2):
                B.box(n * (sg * off) + up * (0.06 + 0.12 * k), ax, n, up, hl + 0.02, 0.012, 0.05, M_WOOD,
                      dowel * rng.uniform(0.9, 1.05))
    leaf = [to_rgb(p.felt_color), to_rgb(p.moss_color)]
    for k in range(int(L / 0.12)):
        q = Vector((-L * 0.45 + L * 0.9 * rng.random(), _jit(rng, Wd * 0.3), h))
        B.ball(q, rng.uniform(0.07, 0.1), M_FELT, leaf[k % 2] * rng.uniform(0.9, 1.1), lumps=0.15, squash=0.6, sub=1)
    pal = [to_rgb(p.shutter_color) * 1.1, to_rgb(p.pom_color_b), to_rgb(p.pom_color_c)]
    for k in range(int(p.count) * 2):
        q = Vector((-L * 0.4 + L * 0.8 * rng.random(), _jit(rng, Wd * 0.25), h + 0.08))
        _flower5(B, q, up, 0.08, pal[k % 3], to_rgb(p.pom_color_b) * 0.9)


def _bridge(B, rng, p):
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    ca, cb, dowel = to_rgb(p.card_color), to_rgb(p.card_color_b), to_rgb(p.dowel_color)
    L, Wd = p.width, p.depth
    rise = L * 0.18
    n = max(6, int(L / 0.16))
    arch = lambda u: rise * math.sin(math.pi * u)
    for k in range(n):                                    # planks follow the arch
        u0, u1 = k / n, (k + 1) / n
        x0, x1 = -L * 0.5 + L * u0, -L * 0.5 + L * u1
        z0, z1 = arch(u0), arch(u1)
        d = Vector((x1 - x0, 0, z1 - z0))
        B.box(Vector(((x0 + x1) * 0.5, _jit(rng, 0.02), (z0 + z1) * 0.5 + 0.03)), d, Y, d.cross(Y) * -1.0,
              d.length * 0.46, Wd * 0.5 * rng.uniform(0.95, 1.03), 0.025, M_CARD, (ca if k % 2 else cb) * rng.uniform(0.92, 1.05))
    for sg in (-1, 1):                                    # side stringers, cut from card along the arch
        poly = [(-L * 0.5 + L * i / 16, arch(i / 16) - 0.02) for i in range(17)] + \
               [(-L * 0.5 + L * i / 16, arch(i / 16) * 0.7 - 0.14) for i in range(16, -1, -1)]
        B.prism(poly, Y * (sg * Wd * 0.5), X, up, Y, 0.03, M_CARD, cb * 0.9)
        posts = []
        for i in range(5):
            u = 0.04 + 0.92 * i / 4
            q = Vector((-L * 0.5 + L * u, sg * Wd * 0.5, arch(u)))
            top = q + up * 0.5
            B.box((q + top) * 0.5, X, Y, up, 0.03, 0.03, 0.25, M_WOOD, dowel)
            posts.append(top)
            B.tube([q + up * 0.22, q + up * 0.3], [0.05] * 2, 6, M_THREAD, to_rgb("#a08a5a"))
        for a, b in zip(posts, posts[1:]):
            B.stick(a - up * 0.03, b - up * 0.03, 0.04, 0.02, M_WOOD, dowel)
            B.stick(a - up * 0.03, b - up * 0.4, 0.03, 0.015, M_WOOD, dowel * 0.9)



# ---------------------------------------------------------------------------- entry

def _ivy(B, rng, p, start, length, side=None):
    """A strand of yarn ivy hanging from `start`, felt leaves along it."""
    up = Vector((0, 0, 1))
    ivy, leaf = to_rgb(p.moss_color) * 0.9, to_rgb(p.moss_color) * 1.1
    side = side or Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)).normalized() * 0.05
    pts = [start + side * (i / 6) * math.sin(i) - up * (length * i / 6) for i in range(7)]
    B.tube(pts, [0.012] * 7, 4, M_THREAD, ivy)
    for i in range(1, 7):
        B.ball(pts[i] + Vector((0.03 * (1 if i % 2 else -1), 0.0, 0.0)), 0.035, M_MOSS, leaf * rng.uniform(0.9, 1.1),
               lumps=0.05, squash=0.4, sub=0)


def _ruin(B, rng, p):
    clay = to_rgb(p.clay_color)
    W, H = p.width, p.height
    dep = 0.32
    hb, lb = 0.22, 0.4
    aw, ah = W * 0.36, H * 0.62
    spring = ah - aw * 0.5
    up = Vector((0, 0, 1))

    def in_arch(x, z, pad=0.0):
        if abs(x) > aw * 0.5 + pad:
            return False
        if z < spring:
            return True
        return math.hypot(x, z - spring) < aw * 0.5 + pad

    rows = int(H / hb)
    tops = []
    for r_ in range(rows):
        z = hb * (r_ + 0.5)
        x = -W * 0.5 + (lb * 0.5 if r_ % 2 else 0.0)
        while x < W * 0.5:
            l = min(lb * rng.uniform(0.8, 1.15), W * 0.5 - x)
            cx = x + l * 0.5
            limit = H * (1.0 - 0.5 * (cx + W * 0.5) / W) + 0.15 * math.sin(cx * 3.1)
            if z < limit and not in_arch(cx, z, 0.12) and l > 0.12:
                _bevel_box(B, Vector((cx, _jit(rng, 0.015), z)), l * 0.47, dep * 0.5, hb * 0.46, 0.05,
                           clay * rng.uniform(0.88, 1.08))
                tops.append(Vector((cx, 0.0, z + hb * 0.5)))
            x += l
    for i in range(9):                                     # voussoirs round the arch
        a = math.pi * (i + 0.5) / 9
        c = Vector((math.cos(a) * (aw * 0.5 + 0.12), 0.0, spring + math.sin(a) * (aw * 0.5 + 0.12)))
        vb = len(B.V)
        _bevel_box(B, Vector((0, 0, 0)), 0.13, dep * 0.52, 0.1, 0.04, clay * rng.uniform(0.85, 1.0))
        ca_, sa_ = math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)
        for i in range(vb, len(B.V)):                      # turn each voussoir to face the arch centre
            x, y, zz = B.V[i]
            B.V[i] = (c.x + x * ca_ - zz * sa_, c.y + y, c.z + x * sa_ + zz * ca_)
    moss = to_rgb(p.moss_color)
    best = {}
    for q in tops:                                         # moss along the broken top
        k = int((q.x + W * 0.5) / 0.3)
        if k not in best or q.z > best[k].z:
            best[k] = q
    for q in best.values():
        B.ball(q + up * 0.03, rng.uniform(0.16, 0.22), M_MOSS, moss * rng.uniform(0.85, 1.12), lumps=0.35, squash=0.45, sub=1)
        if rng.random() < 0.5:
            _ivy(B, rng, p, q + Vector((0, -dep * 0.55, 0)), rng.uniform(0.4, 0.9))
        if rng.random() < 0.4:
            _flower5(B, q + up * 0.12, up, 0.09, to_rgb(p.shutter_color) * 1.1 if rng.random() < 0.5 else to_rgb(p.pom_color_b),
                     to_rgb(p.pom_color_b))


def _stone_lantern(B, rng, p):
    clay = to_rgb(p.clay_color)
    up = Vector((0, 0, 1))
    _soft_box(B, up * 0.08, 0.32, 0.32, 0.09, clay)
    _revolve(B, Vector((0, 0, 0)), [(False, lambda th: (0.13, 0.15)), (False, lambda th: (0.11, 0.35)),
                                    (False, lambda th: (0.12, 0.5))], 12, M_CLAY, lambda k: clay * 0.95)
    _soft_box(B, up * 0.54, 0.24, 0.24, 0.05, clay)
    for sx in (-1, 1):
        for sy in (-1, 1):
            _soft_box(B, Vector((sx * 0.17, sy * 0.17, 0.72)), 0.05, 0.05, 0.14, clay * 0.95, sub=1)
    if p.lit:
        B.glow = tuple(float(v) for v in to_rgb(p.glow_color))
        B.ball(up * 0.68, 0.07, M_BEAD, to_rgb(p.glow_color), lumps=0.05, sub=1)
        B.glow = (0.0, 0.0, 0.0)
    cap = [(True, lambda th: (0.0, 1.02)), (False, lambda th: (0.2, 0.99)), (False, lambda th: (0.38, 0.9)),
           (False, lambda th: (0.42, 0.84)), (False, lambda th: (0.34, 0.83)), (True, lambda th: (0.0, 0.86))]
    _revolve(B, Vector((0, 0, 0)), cap, 18, M_CLAY, lambda k: clay)
    B.ball(up * 1.08, 0.08, M_CLAY, clay, lumps=0.05, sub=1)
    moss = to_rgb(p.moss_color)
    for k in range(3):
        a = rng.uniform(0, TAU)
        B.ball(Vector((math.cos(a) * 0.22, math.sin(a) * 0.22, 0.96)), 0.12, M_MOSS, moss, lumps=0.35, squash=0.45, sub=1)
    B.ball(Vector((0.25, -0.1, 0.15)), 0.14, M_MOSS, moss, lumps=0.35, squash=0.5, sub=1)
    _ivy(B, rng, p, Vector((0.3, -0.2, 0.85)), 0.6)


def _pillar(B, rng, p):
    clay = to_rgb(p.clay_color)
    up = Vector((0, 0, 1))
    z = 0.0
    r = 0.24
    for k in range(3):
        h = rng.uniform(0.3, 0.4)
        off = Vector((_jit(rng, 0.02), _jit(rng, 0.02), 0))
        prof = [(True, lambda th, z=z: (0.0, z)), (False, lambda th, z=z: (r * 0.95, z)),
                (False, lambda th, z=z, h=h: (r, z + 0.04)), (False, lambda th, z=z, h=h: (r, z + h - 0.04)),
                (False, lambda th, z=z, h=h: (r * 0.95, z + h)), (True, lambda th, z=z, h=h: (0.0, z + h))]
        _revolve(B, off, prof, 16, M_CLAY, lambda kk, k=k: clay * (0.92 + 0.05 * k))
        z += h
    _soft_box(B, up * (z + 0.1) + Vector((0.04, 0, 0)), r * 0.8, r * 0.85, 0.12, clay * 0.95)   # broken stump of a drum
    vb = len(B.V)                                          # the fallen drum lying beside it
    prof = [(True, lambda th: (0.0, 0.0)), (False, lambda th: (r * 0.95, 0.0)), (False, lambda th: (r, 0.04)),
            (False, lambda th: (r, 0.32)), (False, lambda th: (r * 0.95, 0.36)), (True, lambda th: (0.0, 0.36))]
    _revolve(B, Vector((0, 0, 0)), prof, 16, M_CLAY, lambda k: clay * 0.9)
    for i in range(vb, len(B.V)):
        x, y, zz = B.V[i]
        B.V[i] = (zz + 0.35, y - 0.05, x + r)
    moss = to_rgb(p.moss_color)
    B.ball(up * (z + 0.2), 0.22, M_MOSS, moss, lumps=0.4, squash=0.45, sub=1)
    for k in range(3):
        a = TAU * k / 3 + 0.4
        _ivy(B, rng, p, Vector((math.cos(a) * r * 1.05, math.sin(a) * r * 1.05, z + 0.1)), rng.uniform(0.5, 0.9),
             Vector((math.cos(a), math.sin(a), 0.0)) * 0.03)
    B.ball(Vector((-0.3, 0.1, 0.05)), 0.16, M_MOSS, moss, lumps=0.35, squash=0.5, sub=1)


# ---------------------------------------------------------------------------- Emberridge

def _lava_disc(B, c, rx, ry, h, p, n=20):
    """Glowing resin lava pool: a low lens of PG_Lava with the glow mask on."""
    B.glow = tuple(float(v) for v in to_rgb(p.lava_color))
    col = to_rgb(p.lava_color)
    vb = len(B.V)
    rows = [(0.0, h), (0.5, h * 0.95), (0.85, h * 0.7), (1.0, h * 0.3), (1.02, 0.0)]
    idx = []
    for k, (rr, z) in enumerate(rows):
        if rr == 0.0:
            idx.append([B.add_v(c + Vector((0, 0, z)), col * 1.15)] * n)
            continue
        idx.append([B.add_v(c + Vector((math.cos(TAU * j / n) * rx * rr, math.sin(TAU * j / n) * ry * rr, z)),
                            col * (1.15 - 0.25 * rr)) for j in range(n)])
    for k in range(len(rows) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            B.add_f((idx[k][j], idx[k + 1][j], idx[k + 1][j2], idx[k][j2]), M_LAVA)
    B.glow = (0.0, 0.0, 0.0)


def _lumpy_mound(B, c, R, H, crater_r, crater_d, col, rng, n=28, rings=7):
    """Lumpy clay mound (thumb-pressed, never crisp); an optional crater at the top."""
    nz = B.nz
    rows = []
    for k in range(rings + 1):
        t = k / rings
        rr = R * (1.0 - t) + crater_r * t
        z = H * math.sin(t * math.pi * 0.5) ** 0.8
        rows.append((rr, z))
    if crater_r > 0:
        rows.append((crater_r * 0.8, H - crater_d * 0.4))
        rows.append((crater_r * 0.45, H - crater_d))
    idx = []
    for k, (rr, z) in enumerate(rows):
        row = []
        for j in range(n):
            th = TAU * j / n
            lump = 1.0 + 0.12 * nz.n(math.cos(th) * 2.0 + c.x, math.sin(th) * 2.0 + c.y, k * 0.6)
            row.append(B.add_v(c + Vector((math.cos(th) * rr * lump, math.sin(th) * rr * lump, z * (0.95 + 0.1 * lump))),
                               col * (0.85 + 0.15 * (z / max(H, 1e-6)))))
        idx.append(row)
    for k in range(len(rows) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            B.add_f((idx[k][j], idx[k + 1][j], idx[k + 1][j2], idx[k][j2]), M_CLAY)
    B.add_f(idx[-1], M_CLAY)


def _basalt(B, rng, p):
    clay = to_rgb(p.clay_color)
    R = p.width * 0.5
    r = 0.17
    cols = []
    for ring in range(4):
        n = 1 if ring == 0 else 6 * ring
        for i in range(n):
            a = TAU * i / n + ring * 0.3
            q = Vector((math.cos(a), math.sin(a), 0.0)) * (ring * r * 1.9)
            if q.length < R:
                cols.append(q + Vector((_jit(rng, 0.03), _jit(rng, 0.03), 0.0)))
    for q in cols:                                        # hexagonal soft clay columns, tallest in the middle
        h = p.height * (1.0 - 0.55 * (q.length / max(R, 1e-6))) * rng.uniform(0.75, 1.1)
        rr = r * rng.uniform(0.9, 1.05)
        prof = [(False, lambda th, rr=rr: (rr, 0.0)), (False, lambda th, rr=rr, h=h: (rr * 1.02, h - rr * 0.35)),
                (False, lambda th, rr=rr, h=h: (rr * 0.8, h - rr * 0.06)), (True, lambda th, h=h: (0.0, h))]
        _revolve(B, q, prof, 6, M_CLAY, lambda k: clay * rng.uniform(0.85, 1.05))
    _lava_disc(B, Vector((0, 0, 0.0)), R + 0.1, R + 0.1, 0.06, p)


def _vent(B, rng, p):
    clay = to_rgb(p.clay_color)
    R = p.width * 0.5
    H = p.height
    _lumpy_mound(B, Vector((0, 0, 0)), R, H, R * 0.38, H * 0.35, clay, rng)
    _lava_disc(B, Vector((0, 0, H - H * 0.33)), R * 0.3, R * 0.3, 0.04, p, n=16)
    for k in range(int(6 + R * 6)):                       # clay boulders tumbled round the foot
        a = rng.uniform(0.0, TAU)
        q = Vector((math.cos(a), math.sin(a), 0.0)) * R * rng.uniform(0.75, 1.05)
        s_ = rng.uniform(0.1, 0.2) * max(0.6, R)
        _soft_box(B, q + Vector((0, 0, s_ * 0.6)), s_, s_ * 0.9, s_ * 0.7, clay * rng.uniform(0.8, 1.0), sub=1)


def _lava_crust(B, rng, p):
    clay = to_rgb(p.clay_color)
    W, D = p.width, p.depth
    _lava_disc(B, Vector((0, 0, 0)), W * 0.5, D * 0.5, 0.14, p, n=28)
    placed = []
    for k in range(int(W * D * 9) + 3):                   # clay crust plates floating on the lava
        for _try in range(15):
            q = Vector((rng.uniform(-0.42, 0.42) * W, rng.uniform(-0.38, 0.38) * D, 0.0))
            s_ = rng.uniform(0.13, 0.24)
            if (q.x / (W * 0.5)) ** 2 + (q.y / (D * 0.5)) ** 2 < 0.8 and all((q - c).length > (s_ + sc) * 0.95 for c, sc in placed):
                placed.append((q, s_))
                ed = 1.0 - ((q.x / (W * 0.5)) ** 2 + (q.y / (D * 0.5)) ** 2)
                _soft_box(B, q + Vector((0, 0, 0.1 + 0.05 * ed)), s_, s_ * rng.uniform(0.75, 1.0), 0.05,
                          clay * rng.uniform(0.85, 1.05), sub=1)
                break
    B.glow = tuple(float(v) for v in to_rgb(p.lava_color))
    for k in range(int(W * D * 6)):                       # resin bubbles
        q = Vector((rng.uniform(-0.4, 0.4) * W, rng.uniform(-0.38, 0.38) * D, 0.13))
        B.ball(q, rng.uniform(0.025, 0.05), M_LAVA, to_rgb(p.lava_color) * 1.15, lumps=0.02, squash=0.6, sub=1)
    B.glow = (0.0, 0.0, 0.0)
    fz = to_rgb(p.pom_color_a)
    for k in range(int((W + D) * 4)):                     # felt fuzz along the rim
        a = rng.uniform(0.0, TAU)
        q = Vector((math.cos(a) * W * 0.49, math.sin(a) * D * 0.49, 0.06))
        B.ball(q, rng.uniform(0.035, 0.06), M_FELT, fz * rng.uniform(0.85, 1.1), lumps=0.4, sub=0)


def _foil_panel(B, c, ax, ay, hx, hy, col, rng, nx=8, ny=10):
    """Crumpled foil sheet: a grid pushed in and out along its normal, flat shaded for crisp crumples."""
    ax, ay = ax.normalized(), ay.normalized()
    n = ax.cross(ay).normalized()
    nz = B.nz
    off = rng.uniform(0.0, 50.0)
    for side in (1, -1):
        idx = []
        for i in range(nx + 1):
            row = []
            for j in range(ny + 1):
                u, v = i / nx * 2 - 1, j / ny * 2 - 1
                d = 0.025 * nz.n(u * 2.5 + off, v * 2.5, 1.0) + 0.012 * nz.n(u * 7 + off, v * 7, 4.0)
                q = c + ax * (u * hx) + ay * (v * hy) + n * (d + side * 0.004)
                row.append(B.add_v(q, col * (0.85 + 0.3 * (nz.n(u * 5 + off, v * 5, 9.0) * 0.5 + 0.5))))
            idx.append(row)
        for i in range(nx):
            for j in range(ny):
                f = (idx[i][j], idx[i + 1][j], idx[i + 1][j + 1], idx[i][j + 1])
                B.add_f(f if side > 0 else tuple(reversed(f)), M_FOIL)


def _gate(B, rng, p):
    ca, cb, clay = to_rgb(p.card_color), to_rgb(p.card_color_b), to_rgb(p.clay_color)
    X, Y, up = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    W, H = p.width, p.height
    t = p.card_thickness
    gw = W * 0.5
    for sx in (-1, 1):                                    # tapering card towers
        poly = [(-0.3, 0.0), (0.3, 0.0), (0.2, H), (0.0, H + 0.25), (-0.2, H)]
        for dy in (-0.18, 0.18):
            B.prism(poly, Vector((sx * (gw + 0.3), dy, 0)), X, up, Y, t, M_CARD, ca * rng.uniform(0.85, 1.0))
        for dx in (-0.3, 0.3):
            B.box(Vector((sx * (gw + 0.3) + dx * 0.9, 0, H * 0.45)), Y, X, up, 0.18, t * 0.5, H * 0.45, M_CARD, cb)
        for k in range(4):                                # clay boulders at the foot
            q = Vector((sx * (gw + 0.3) + _jit(rng, 0.35), rng.choice((-0.35, 0.35)) + _jit(rng, 0.08), 0.0))
            s_ = rng.uniform(0.14, 0.24)
            _soft_box(B, q + up * s_ * 0.9, s_ * 0.8, s_ * 0.7, s_, clay * rng.uniform(0.8, 1.0), sub=1)
        B.tube([Vector((sx * (gw + 0.3), -0.2, H * 0.85)), Vector((sx * (gw + 0.3), 0.2, H * 0.85))], [0.03] * 2, 6,
               M_THREAD, to_rgb("#3a3a3e"))
    beam_z = H * 0.82
    B.box(Vector((0, 0, beam_z)), X, Y, up, gw + 0.5, 0.06, 0.06, M_WOOD, to_rgb(p.wood_color))
    for k in range(9):                                    # teeth hanging from the beam
        x = -gw + (k + 0.5) * (2 * gw / 9)
        B.stick(Vector((x, 0.0, beam_z - 0.05)), Vector((x, 0.0, beam_z - 0.25 - 0.05 * (k % 2))), 0.03, 0.02, M_WOOD,
                to_rgb(p.wood_color) * 0.9)
    wire = [Vector((-gw - 0.3, 0, H * 0.95)), Vector((-gw * 0.3, 0.05, H * 0.82)), Vector((gw * 0.3, -0.05, H * 0.95)),
            Vector((gw + 0.3, 0, H * 0.85))]
    B.tube(wire, [0.015] * 4, 5, M_THREAD, to_rgb("#3a3a3e"))
    foil = to_rgb("#9a9ca4")
    for sx in (-1, 1):                                    # crumpled foil gates, slightly open
        a = math.radians(14.0) * sx
        hinge = Vector((sx * gw, 0, 0))
        d = Vector((-math.cos(a) * sx, -math.sin(a) * sx * 0.6, 0.0)).normalized()
        c = hinge + d * (gw * 0.5) + up * (H * 0.36)
        _foil_panel(B, c, d, up, gw * 0.48, H * 0.34, foil * rng.uniform(0.9, 1.05), rng)
        for k in range(5):
            q = hinge + d * (gw * (0.1 + 0.18 * k))
            B.stick(q + up * 0.02, q + up * (H * 0.72 + 0.08 * (k % 2)), 0.025, 0.025, M_WOOD, to_rgb(p.wood_color))
    flag0 = Vector((gw + 0.3, -0.25, H * 0.75))
    B.stick(flag0, flag0 + X * 0.45, 0.025, 0.025, M_WOOD, to_rgb(p.wood_color))
    B.flag(flag0 + X * 0.15, flag0 + X * 0.42, 0.45, M_PAPER, to_rgb(p.flag_color_a), tri=False)


def _rope_bridge(B, rng, p):
    clay, wood = to_rgb(p.clay_color), to_rgb(p.wood_color)
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    L, Wd = p.width, p.depth
    for sx in (-1, 1):                                    # clay banks
        _soft_box(B, Vector((sx * (L * 0.5 + 0.2), 0, 0.12)), 0.7, Wd * 0.9, 0.22, clay * rng.uniform(0.85, 1.0))
    if p.lava:
        _lava_disc(B, Vector((0, 0, -0.05)), L * 0.48, Wd * 1.0, 0.06, p)
    deck_z = 0.32
    sag = L * 0.06
    n = max(8, int(L / 0.14))
    for k in range(n):                                    # planks on the sagging ropes
        u = (k + 0.5) / n
        x = -L * 0.5 + L * u
        z = deck_z - sag * math.sin(math.pi * u)
        B.box(Vector((x, _jit(rng, 0.02), z)), X, Y, up, L / n * 0.38, Wd * 0.5 * rng.uniform(0.92, 1.04), 0.02, M_WOOD,
              wood * rng.uniform(0.85, 1.1))
    tw = to_rgb("#b8a47a")
    for sy in (-1, 1):
        posts = []
        for u in (0.0, 1.0):
            q = Vector((-L * 0.5 + L * u, sy * Wd * 0.55, deck_z - 0.15))
            B.tube([q, q + up * 0.75], [0.035, 0.03], 6, M_WOOD, wood)
            posts.append(q + up * 0.7)
        for zo, sag_k in ((0.0, 1.0), (-0.35, 1.0)):
            pts = [posts[0].lerp(posts[1], i / 14) + up * zo - up * (sag * sag_k * math.sin(math.pi * i / 14)) for i in range(15)]
            B.tube(pts, [0.016] * 15, 5, M_THREAD, tw, caps=False)
        foot = [Vector((-L * 0.5 + L * i / 14, sy * Wd * 0.5, deck_z - sag * math.sin(math.pi * i / 14))) for i in range(15)]
        B.tube(foot, [0.014] * 15, 5, M_THREAD, tw, caps=False)
        for i in range(2, 13, 3):                             # hangers from the hand rope to the deck
            u = i / 14
            a_ = posts[0].lerp(posts[1], u) - up * (sag * math.sin(math.pi * u))
            B.tube([a_, foot[i]], [0.008] * 2, 4, M_THREAD, tw)


def _mine(B, rng, p):
    clay, wood = to_rgb(p.clay_color), to_rgb(p.wood_color)
    up, X, Y = Vector((0, 0, 1)), Vector((1, 0, 0)), Vector((0, 1, 0))
    R, H = p.width * 0.5, p.height
    _lumpy_mound(B, Vector((0, 0.75, 0)), R, H, 0.0, 0.0, clay, rng)
    mouth_y = -0.8
    slope = Vector((0.0, 0.45, 0.89)).normalized()       # lean the opening back with the face of the mound
    poly = [(-0.5, 0.0), (0.5, 0.0), (0.5, 0.75), (0.28, 0.98), (-0.28, 0.98), (-0.5, 0.75)]
    B.prism(poly, Vector((0, mouth_y, 0)), X, slope, X.cross(slope), 0.05, M_CARD, to_rgb("#141210"))
    top = Vector((0, mouth_y, 0)) + slope * 1.05
    for sx in (-1, 1):                                    # timber frame
        B.stick(Vector((sx * 0.6, mouth_y - 0.08, 0.0)), Vector((sx * 0.55, top.y - 0.08, top.z)), 0.08, 0.08, M_WOOD, wood)
        B.stick(Vector((sx * 0.62, mouth_y - 0.12, 0.2)), Vector((sx * 0.15, top.y - 0.1, top.z + 0.1)), 0.06, 0.04,
                M_WOOD, wood * 0.9)
    B.stick(Vector((-0.8, top.y - 0.1, top.z + 0.02)), Vector((0.8, top.y - 0.1, top.z + 0.07)), 0.09, 0.09, M_WOOD, wood)
    for sx in (-1, 1):                                    # rails out of the tunnel
        B.stick(Vector((sx * 0.22, mouth_y, 0.03)), Vector((sx * 0.22, mouth_y - 1.8, 0.03)), 0.025, 0.025, M_FOIL,
                to_rgb("#8a8c92"))
    for k in range(7):
        y = mouth_y - 0.1 - 0.25 * k
        B.box(Vector((0, y, 0.015)), X, Y, up, 0.33, 0.045, 0.015, M_WOOD, wood * rng.uniform(0.85, 1.05))
    cy = mouth_y - 1.2                                    # a little card cart lined with foil
    B.box(Vector((0, cy, 0.25)), X, Y, up, 0.22, 0.3, 0.02, M_CARD, to_rgb(p.card_color_b))
    for ax, n, hl, off in ((X, Y, 0.22, 0.3), (Y, X, 0.3, 0.22)):
        for sg in (-1, 1):
            B.box(Vector((0, cy, 0.4)) + n * (sg * off), ax, n, up, hl, 0.015, 0.15, M_CARD, to_rgb(p.card_color))
    B.ball(Vector((0, cy, 0.5)), 0.2, M_FOIL, to_rgb("#b8bcc4"), lumps=0.35, squash=0.5, sub=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.tube([Vector((sx * 0.24, cy + sy * 0.2, 0.08)), Vector((sx * 0.27, cy + sy * 0.2, 0.08))], [0.07] * 2, 10,
                   M_CLAY, clay * 0.8)
    for k in range(10):                                   # spilled cinders
        q = Vector((_jit(rng, 0.6), mouth_y - rng.uniform(0.1, 1.6), 0.03))
        B.ball(q, rng.uniform(0.03, 0.06), M_CLAY, clay * rng.uniform(0.6, 0.9), lumps=0.3, sub=0)


def _hot_spring(B, rng, p):
    clay = to_rgb("#b8a48a")
    water = to_rgb(p.water_color)
    up = Vector((0, 0, 1))
    tiers = 3
    S = p.width
    for k in range(tiers):                                # stepped basins, each spilling into the next
        cx = (k - 1) * S * 0.32
        cy = (k - 1) * S * 0.12
        z0 = (tiers - 1 - k) * 0.28
        rx, ry = S * 0.3 * (1.0 + 0.1 * k), S * 0.22
        rim_h = 0.22
        vb = len(B.V)
        prof = [(False, lambda th: (1.0, 0.0)), (False, lambda th: (1.04, rim_h * 0.7)), (False, lambda th: (0.98, rim_h)),
                (False, lambda th: (0.86, rim_h)), (False, lambda th: (0.82, rim_h * 0.55)), (True, lambda th: (0.0, rim_h * 0.4))]
        _revolve(B, Vector((0, 0, 0)), prof, 28, M_CLAY, lambda kk: clay * rng.uniform(0.9, 1.05))
        for i in range(vb, len(B.V)):                     # stretch the unit basin into an oval at its tier
            x, y, z = B.V[i]
            B.V[i] = (cx + x * rx, cy + y * ry, z0 + z * (1.0 if z > 0 else 1.0) + (0.0))
        if k < tiers - 1:                                 # clay plinth under the upper basins
            _soft_box(B, Vector((cx, cy, z0 * 0.5)), rx * 0.85, ry * 0.85, z0 * 0.5 + 0.02, clay * 0.9, sub=1)
        wz = z0 + rim_h * 0.82
        vw = len(B.V)
        n = 28
        cen = B.add_v(Vector((cx, cy, wz)), water)
        ring = [B.add_v(Vector((cx + math.cos(TAU * j / n) * rx * 0.85, cy + math.sin(TAU * j / n) * ry * 0.85, wz)), water * 0.95)
                for j in range(n)]
        for j in range(n):
            B.add_f((cen, ring[j], ring[(j + 1) % n]), M_WATER)
        for b_ in range(5):
            B.ball(Vector((cx + _jit(rng, rx * 0.5), cy + _jit(rng, ry * 0.5), wz + 0.01)), 0.02, M_WATER, water * 1.2,
                   lumps=0.02, squash=0.6, sub=0)
    for k in range(4):                                    # clay steps beside the terraces
        q = Vector((-S * 0.62, -S * 0.05 + k * 0.28, 0.1 + k * 0.16))
        _bevel_box(B, q, 0.22, 0.16, 0.1 + k * 0.08, 0.04, clay * rng.uniform(0.85, 1.0))
    for k in range(6):
        a = rng.uniform(0.0, TAU)
        q = Vector((math.cos(a) * S * 0.6, math.sin(a) * S * 0.45, 0.0))
        s_ = rng.uniform(0.12, 0.22)
        _soft_box(B, q + up * s_ * 0.8, s_, s_ * 0.9, s_ * 0.8, to_rgb(p.clay_color) * rng.uniform(0.9, 1.2), sub=1)



_DISPATCH = {"BASALT": _basalt, "VENT": _vent, "LAVA_CRUST": _lava_crust, "GATE": _gate, "ROPE_BRIDGE": _rope_bridge,
             "MINE": _mine, "HOT_SPRING": _hot_spring, "RUIN": _ruin, "STONE_LANTERN": _stone_lantern, "PILLAR": _pillar, "FORGE": _forge, "STALL": _stall, "WATCHTOWER": _watchtower, "WELL": _well, "DUMMY": _dummy,
             "SIGNPOST": _signpost, "FENCE": _fence_prop, "HAYSTACK": _haystack, "CART": _cart, "LAMPPOST": _lamppost,
             "BENCH": _bench, "FLOWERBOX": _flowerbox, "BRIDGE": _bridge}


def generate(p):
    rng = random.Random(int(p.seed))
    B = _B(int(p.seed))
    if p.build in ("HUT", "SHRINE"):
        _house(B, rng, p, p.build == "SHRINE")
    elif p.build == "JETTY":
        _jetty(B, rng, p)
    elif p.build == "TOWER":
        _tower(B, rng, p)
    elif p.build == "RACK":
        _rack(B, rng, p)
    elif p.build == "LANTERN":
        _lantern(B, rng, p)
    elif p.build in _DISPATCH:
        _DISPATCH[p.build](B, rng, p)
    else:
        _boat(B, rng, p)
    V = np.array(B.V, dtype=float)
    cols = np.clip(np.array(B.C, dtype=float), 0.0, 1.0)
    # box-projected UVs per corner, 1 repeat per metre (card, felt and wood all read fine this way)
    uvs = []
    for f in B.F:
        pts = V[list(f)]
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        ax = int(np.argmax(np.abs(n)))
        a, b = ((1, 2), (0, 2), (0, 1))[ax]
        uvs.extend((float(q[a]), float(q[b])) for q in pts)
    return MeshResult(
        verts=V,
        faces=B.F,
        vert_colors=cols,
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(B.M, dtype=np.int32),
        face_smooth=np.array([SMOOTH.get(m, True) for m in B.M], dtype=bool),
        materials=MATERIALS,
        extra_colors={"Glow": np.clip(np.array(B.G, dtype=float), 0.0, 1.0)},
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in B.F)), build=p.build),
    )
