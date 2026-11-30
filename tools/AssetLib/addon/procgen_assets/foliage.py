"""Foliage generator: felt ferns, yarn bushes, moss cushions, grass tufts and
hanging cord clusters.

All parts reuse the shared material slots so foliage matches trees and cliffs:
  PG_Frond   flat felt cutouts (fern leaflets, grass blades); built two-sided
             with a few millimetres of thickness so they shade right in any engine
  PG_Leaves  yarn balls (bushes, tufts), same as tree foliage
  PG_Moss    moss cushions and caps, same as cliff moss
  PG_Vine    braided hanging cords, same as cliff cords
  PG_Bark    stems

Origins: ground plants sit on z = 0 at their centre. Hanging clusters hang from
their origin (the attachment point) toward -Z.
"""

import math
import random

import numpy as np
from mathutils import Matrix, Vector

from .core import P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, random_unit, icosphere, TAU
from .tree import Rope, _frames
from .cliff import _ball, _cord

KIND = "FOLIAGE"
LABEL = "Foliage"
MATERIALS = ["PG_Frond", "PG_Leaves", "PG_Moss", "PG_Vine", "PG_Bark", "PG_Petal", "PG_Paper", "PG_Bead"]
M_FROND, M_TUFT, M_MOSS, M_VINE, M_STEM, M_PETAL, M_PAPER, M_BEAD = range(8)

PLANTS = (("FERN", "Fern", "Felt fern with arching fronds"),
          ("BUSH", "Bush", "Mound of yarn balls"),
          ("MOSS", "Moss", "Low moss cushions"),
          ("GRASS", "Grass", "Tuft of felt grass blades"),
          ("HANGING", "Hanging", "Braided cords hanging from a moss cap"),
          ("REEDS", "Reeds", "Cattail reeds: felt blades and fuzzy seed heads on wire stems"),
          ("LILY", "Lily Pads", "Floating stuffed felt pads with a notch, optional lotus flowers"),
          ("PODS", "Pods", "Cluster of stuffed felt pods with pinched seams and bead dots"),
          ("BELLS", "Bells", "Thread-wrapped wire stems arching over, each holding a paper bell flower"),
          ("ROSETTE", "Rosette", "Rings of stuffed felt leaves, like a succulent"),
          ("SPIRALS", "Spirals", "Yarn-wrapped wire stems curling into spirals with a pom-pom at the tip"),
          ("DRIFTWOOD", "Driftwood", "Thread-wrapped wire branch lying on the ground, curled ends, thread wound round it"),
          ("SEAWEED", "Seaweed Mat", "Loops of yarn cord lying on the ground, pearls caught in them"),
          ("HARPS", "Grass Harps", "Felt grass with thread-wrapped wire harp frames strung with thread"),
          ("PIPES", "Pan Pipes", "Bundle of stuffed felt tubes of different heights tied with twine"),
          ("TIERED", "Tiered Bells", "Upright stem with whorls of paper bells and pom-pom clappers"),
          ("CLOVER", "Clover", "Low felt clover leaves with pom-pom flowers"))

# The panel only shows the group that belongs to the chosen plant type.
TYPE_PARAM = "plant"
TYPED_GROUPS = {"Fern": "FERN", "Bush": "BUSH", "Moss": "MOSS", "Grass": "GRASS", "Hanging": "HANGING",
                "Reeds": "REEDS", "Lily Pads": "LILY", "Pods": "PODS", "Bells": "BELLS", "Rosette": "ROSETTE",
                "Spirals": "SPIRALS", "Shore": ("DRIFTWOOD", "SEAWEED"), "Meadow": ("HARPS", "PIPES", "TIERED", "CLOVER")}

PARAMS = [
    ("Plant", [
        P("plant", "Plant", "ENUM", "FERN", items=PLANTS),
        P("size", "Size", "FLOAT", 1.0, 0.1, 6.0, "Overall scale"),
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Mesh density"),
    ]),
    ("Fern", [
        P("fronds", "Fronds", "INT", 9, 1, 30, "Number of fronds"),
        P("frond_length", "Frond Length", "FLOAT", 1.1, 0.1, 3.0, "Metres"),
        P("frond_rise", "Rise", "FLOAT", 62.0, 0.0, 85.0, "Starting angle above the ground (deg)"),
        P("frond_arch", "Arch", "FLOAT", 0.35, 0.0, 1.5, "How much fronds droop toward the tip"),
        P("leaflets", "Leaflet Pairs", "INT", 11, 3, 30, "Leaflets on each side of a frond"),
        P("leaflet_length", "Leaflet Length", "FLOAT", 0.24, 0.05, 0.5, "Relative to the frond"),
        P("leaflet_width", "Leaflet Width", "FLOAT", 0.38, 0.1, 1.0, "Relative to the leaflet length"),
        P("leaflet_angle", "Leaflet Angle", "FLOAT", 60.0, 10.0, 90.0, "Angle from the stem (deg)"),
        P("curl", "Fiddleheads", "FLOAT", 0.15, 0.0, 1.0, "Share of young, curled fronds"),
    ]),
    ("Bush", [
        P("balls", "Balls", "INT", 16, 3, 60, "Yarn balls in the bush"),
        P("bush_height", "Height", "FLOAT", 0.75, 0.3, 1.5, "Height relative to width"),
        P("ball_size", "Ball Size", "FLOAT", 0.42, 0.15, 0.8, "Relative to the bush radius"),
        P("ball_detail", "Ball Detail", "INT", 2, 0, 3, "0 = 20 tris per ball, 1 = 80, 2 = 320"),
        P("lumps", "Lumpiness", "FLOAT", 0.15, 0.0, 0.6, "Surface lumps on each ball"),
        P("berries", "Berries", "INT", 0, 0, 80, "Small accent balls on the surface"),
        P("berry_color", "Berry Colour", "COLOR", "#9b2f2a"),
    ]),
    ("Moss", [
        P("cushions", "Cushions", "INT", 3, 1, 12, "Overlapping moss mounds"),
        P("cushion_height", "Height", "FLOAT", 0.35, 0.1, 1.0, "Relative to width"),
        P("cushion_lumps", "Lumpiness", "FLOAT", 0.25, 0.0, 0.8, "Bumpy surface"),
        P("moss_balls", "Tufts On Top", "INT", 4, 0, 30, "Small yarn balls on the cushions"),
    ]),
    ("Grass", [
        P("blades", "Blades", "INT", 24, 3, 150, "Number of blades"),
        P("blade_length", "Blade Length", "FLOAT", 0.55, 0.05, 2.5, "Metres"),
        P("blade_width", "Blade Width", "FLOAT", 0.045, 0.005, 0.25, "Metres"),
        P("blade_bend", "Bend", "FLOAT", 0.5, 0.0, 1.5, "Outward droop"),
        P("tuft_spread", "Spread", "FLOAT", 0.12, 0.0, 1.5, "Radius the blades grow from (m)"),
        P("blossoms", "Blossoms", "INT", 0, 0, 30, "Pleated paper fan flowers on thin stems"),
    ]),
    ("Reeds", [
        P("reeds", "Reeds", "INT", 9, 1, 60, "Stems with seed heads"),
        P("reed_height", "Height", "FLOAT", 1.4, 0.2, 5.0, "Tallest stem (m)"),
        P("head_size", "Head Size", "FLOAT", 0.05, 0.01, 0.3, "Seed head radius (m)"),
        P("reed_blades", "Blades", "INT", 12, 0, 60, "Long felt blades around the stems"),
        P("reed_spread", "Spread", "FLOAT", 0.3, 0.0, 3.0, "Radius the clump grows from (m)"),
    ]),
    ("Lily Pads", [
        P("pads", "Pads", "INT", 3, 1, 20, "Floating pads"),
        P("pad_size", "Pad Size", "FLOAT", 0.4, 0.05, 2.0, "Largest pad radius (m)"),
        P("pad_spread", "Spread", "FLOAT", 0.7, 0.0, 5.0, "How far pads drift apart (m)"),
        P("lotus", "Flowers", "INT", 1, 0, 6, "Lotus flowers of layered felt petals"),
    ]),
    ("Pods", [
        P("pods", "Pods", "INT", 7, 1, 30, "Stuffed felt pods"),
        P("pod_size", "Pod Size", "FLOAT", 0.18, 0.03, 1.0, "Largest pod radius (m)"),
        P("pod_seams", "Seams", "INT", 5, 0, 10, "Stitched seams pinching each pod"),
        P("pod_dots", "Dots", "INT", 2, 0, 8, "Bead dots on each pod"),
        P("pod_tops", "Top Flowers", "BOOL", False, desc="A little felt flower on top of each pod (cactus)"),
    ]),
    ("Bells", [
        P("bells", "Stems", "INT", 4, 1, 20, "Arching stems, one bell each"),
        P("bell_height", "Height", "FLOAT", 0.9, 0.2, 4.0, "Tallest stem (m)"),
        P("bell_size", "Bell Size", "FLOAT", 0.14, 0.03, 0.6, "Bell length (m)"),
        P("bell_petals", "Petals", "INT", 5, 3, 9, "Folded paper petals per bell"),
        P("bell_head", "Head", "ENUM", "BELL", items=(("BELL", "Paper Bell", "Folded paper bell with a felt cap"),
                                                    ("TRUMPET", "Paper Horn", "Pleated paper trumpet"),
                                                    ("POD", "Rattle Pod", "Stuffed felt pod with bead dots"))),
    ]),
    ("Rosette", [
        P("rosette_leaves", "Leaves", "INT", 9, 3, 24, "Leaves in the outer ring"),
        P("rosette_rings", "Rings", "INT", 3, 1, 6, "Rings of leaves, inner ones more upright"),
        P("rosette_size", "Leaf Length", "FLOAT", 0.3, 0.05, 2.0, "Outer leaf length (m)"),
        P("tulips", "Paper Tulips", "INT", 0, 0, 12, "Folded paper tulips on wire stems above the leaves"),
        P("fans", "Paper Fans", "INT", 0, 0, 8, "Standing pleated paper fan blooms among the leaves"),
    ]),
    ("Shore", [
        P("shore_length", "Length", "FLOAT", 1.4, 0.2, 6.0, "Driftwood length or mat width (m)"),
        P("shore_thickness", "Thickness", "FLOAT", 0.06, 0.01, 0.4, "Branch or cord radius (m)"),
        P("shore_count", "Cords", "INT", 6, 1, 30, "Seaweed: cords in the mat"),
        P("shore_beads", "Pearls", "INT", 6, 0, 40, "Pearls caught in the seaweed or wound into the driftwood"),
    ]),
    ("Meadow", [
        P("meadow_count", "Count", "INT", 3, 1, 20, "Harps, pipes, tiers or clover leaves (x10)"),
        P("meadow_height", "Height", "FLOAT", 0.8, 0.1, 4.0, "Metres"),
        P("meadow_spread", "Spread", "FLOAT", 0.4, 0.0, 3.0, "Radius of the clump (m)"),
    ]),
    ("Spirals", [
        P("spirals", "Stems", "INT", 4, 1, 20, "Curling stems"),
        P("spiral_height", "Height", "FLOAT", 0.8, 0.2, 4.0, "Tallest stem (m)"),
        P("spiral_turns", "Turns", "FLOAT", 1.4, 0.3, 3.0, "Turns of each coil"),
        P("spiral_beads", "Pom-poms Along", "INT", 0, 0, 12, "Little pom-poms along each stem"),
        P("spiral_size", "Coil Size", "FLOAT", 0.14, 0.03, 1.0, "Coil radius (m)"),
    ]),
    ("Hanging", [
        P("cords", "Cords", "INT", 6, 1, 40, "Number of cords"),
        P("cord_length", "Cord Length", "FLOAT", 2.5, 0.2, 15.0, "Longest cord (m)"),
        P("cord_thickness", "Cord Thickness", "FLOAT", 0.06, 0.01, 0.3, "Cord radius (m)"),
        P("cap_size", "Moss Cap", "FLOAT", 0.5, 0.0, 3.0, "Radius of the moss cap at the top (m)"),
        P("cap_tufts", "Cap Tufts", "INT", 3, 0, 20, "Yarn balls on the cap"),
        P("cord_row", "Row Width", "FLOAT", 0.0, 0.0, 20.0, "0 = cluster under a cap; > 0 = cords hang from a line this wide (m), for edges"),
        P("drape_slope", "Drape Slope", "FLOAT", 0.0, 0.0, 0.8, "Cords drift toward -Y as they hang, to follow a leaning face"),
    ]),
    ("Colour", [
        P("color_a", "Colour A", "COLOR", "#3e5f32"),
        P("color_b", "Colour B", "COLOR", "#6b8a4a"),
        P("color_c", "Accent", "COLOR", "#a3542a"),
        P("accent", "Accent Amount", "FLOAT", 0.2, 0.0, 1.0, "Share of parts in the accent colour"),
        P("moss_color", "Moss Colour", "COLOR", "#4f6b2c"),
        P("stem_color", "Stem Colour", "COLOR", "#4d4030"),
        P("flower_color", "Flower Colour", "COLOR", "#f4efe2"),
        P("bead_color", "Bead Colour", "COLOR", "#f0d878"),
    ]),
]

PRESETS = {
    "Felt Fern": {},
    "Rust Fern": dict(color_a="#8a3f1f", color_b="#b5602c", color_c="#5c6b3a", accent=0.12, frond_length=0.8),
    "Fiddlehead Fern": dict(curl=0.6, fronds=7, frond_rise=65.0),
    "Big Fern": dict(size=1.8, fronds=12, leaflets=14),
    "Yarn Bush": dict(plant="BUSH", color_a="#2e4a2c", color_b="#5f7a55", color_c="#a08a2e", accent=0.25),
    "Berry Bush": dict(plant="BUSH", berries=26, color_a="#2f4a2c", color_b="#4e6b43", accent=0.0),
    "Autumn Bush": dict(plant="BUSH", color_a="#7a3a1c", color_b="#b0602a", color_c="#d9a03a", accent=0.3),
    "Moss Cushion": dict(plant="MOSS"),
    "Moss Mound": dict(plant="MOSS", size=2.2, cushions=5, moss_balls=10),
    "Grass Tuft": dict(plant="GRASS"),
    "Tall Grass": dict(plant="GRASS", blades=40, blade_length=1.1, blade_bend=0.8, tuft_spread=0.2,
                       color_a="#6b7a3a", color_b="#9a9a4a", color_c="#b08a3a"),
    "Hanging Cords": dict(plant="HANGING", color_a="#2e4a2c", color_b="#5f7a55", color_c="#a08a2e", accent=0.35),
    "Hanging Moss Long": dict(plant="HANGING", cords=12, cord_length=5.0, cord_thickness=0.05, cap_size=0.8,
                              accent=0.2),
    "Gloam Fern": dict(color_a="#3d2f70", color_b="#5d48a0", color_c="#3fb8a8", accent=0.2),
    "Gloam Bush": dict(plant="BUSH", color_a="#33285c", color_b="#4f3f8a", color_c="#3fb8a8", accent=0.25,
                       berries=14, berry_color="#9ef0ff"),
    "Gloam Moss": dict(plant="MOSS", moss_color="#4a3a8a", color_a="#5a48a0", color_b="#3fb8a8",
                       color_c="#9ef0ff", accent=0.3, moss_balls=8),
    "Gloam Hanging": dict(plant="HANGING", color_a="#3b2f6b", color_b="#5a3f9a", color_c="#3fb8a8",
                          accent=0.3, moss_color="#3a2f6a", cords=9, cord_length=4.0),
    "Rope Vines": dict(plant="HANGING", cap_size=0.0, cap_tufts=0, cord_row=2.0, cords=7, cord_length=4.0,
                       cord_thickness=0.08, color_a="#2e4a2c", color_b="#5f7a55", color_c="#a08a2e", accent=0.35),
    "Long Rope Vines": dict(plant="HANGING", cap_size=0.0, cap_tufts=0, cord_row=4.0, cords=12, cord_length=7.0,
                            cord_thickness=0.08, color_a="#2e4a2c", color_b="#5f7a55", color_c="#a08a2e",
                            accent=0.35),
    "Gloam Rope Vines": dict(plant="HANGING", cap_size=0.0, cap_tufts=0, cord_row=2.5, cords=8, cord_length=5.0,
                             cord_thickness=0.08, color_a="#3b2f6b", color_b="#5a3f9a", color_c="#3fb8a8",
                             accent=0.3),
    "Frost Grass": dict(plant="GRASS", color_a="#8fa0a8", color_b="#b8c4cc", color_c="#e4ecf2"),
    "Frost Moss": dict(plant="MOSS", moss_color="#7d8c96", color_a="#98a6b4", color_b="#c8d2dc",
                       color_c="#dfe8ff", accent=0.3, moss_balls=8),
    "Storm Bush": dict(plant="BUSH", color_a="#4a5c5a", color_b="#6a7c7a", color_c="#dfe8ff", accent=0.25,
                       berries=10, berry_color="#bfe6ff"),
    "Storm Rope Vines": dict(plant="HANGING", cap_size=0.0, cap_tufts=0, cord_row=1.5, cords=4, cord_length=2.6,
                             cord_thickness=0.07, color_a="#a9c1dc", color_b="#dfe6ee", color_c="#e8e0cc",
                             accent=0.3),
    "Cattail Reeds": dict(plant="REEDS", reeds=11, reed_height=1.5, head_size=0.05, reed_blades=14, reed_spread=0.3,
                          color_a="#3f9a88", color_b="#7cae96", color_c="#e0b84a", flower_color="#efe6d2", accent=0.2),
    "Tide Lily Pads": dict(plant="LILY", pads=3, pad_size=0.42, pad_spread=0.8, lotus=1, color_a="#3f8f7c",
                           color_b="#5fa08c", color_c="#e8b84a", flower_color="#f6efe0", accent=0.0),
    "Dew Pods": dict(plant="PODS", pods=8, pod_size=0.18, pod_seams=5, pod_dots=2, color_a="#a6dcd8",
                     color_b="#8ccdc8", color_c="#c4ece6", accent=0.2, bead_color="#f0c850", flower_color="#f6f2e6"),
    "Bell Lanterns": dict(plant="BELLS", bells=4, bell_height=0.9, bell_size=0.15, bell_petals=5,
                          color_a="#7cd0d0", color_b="#9adcd8", stem_color="#8cb0a4", flower_color="#f8f6ee",
                          bead_color="#f0c850", accent=0.0),
    "Leaf Rosette": dict(plant="ROSETTE", rosette_leaves=10, rosette_rings=3, rosette_size=0.42, color_a="#4f9e90",
                         color_b="#62ae9c", accent=0.0),
    "Spiral Fronds": dict(plant="SPIRALS", spirals=4, spiral_height=0.8, spiral_turns=1.4, spiral_size=0.13,
                          color_a="#3f8f8a", color_b="#5ea8a0", color_c="#f0c040", accent=0.0),
    "Marsh Blossoms": dict(plant="GRASS", blades=30, blade_length=0.45, blade_width=0.05, blade_bend=0.3,
                           tuft_spread=0.22, blossoms=6, color_a="#7aa88c", color_b="#9cbca4", color_c="#e8b84a",
                           flower_color="#f4efe2", stem_color="#7a9c88", accent=0.0),
    "Curled Driftwood": dict(plant="DRIFTWOOD", shore_length=1.4, shore_thickness=0.06, shore_beads=3,
                             stem_color="#c8ccc4", color_a="#5fb0a8", color_b="#7cc4bc", accent=0.0,
                             bead_color="#e8c860", flower_color="#f2efe4"),
    "Seaweed Mat": dict(plant="SEAWEED", shore_length=1.0, shore_thickness=0.05, shore_count=7, shore_beads=7,
                        color_a="#2f8f88", color_b="#5ab4ac", color_c="#8ad0c8", accent=0.25,
                        bead_color="#e8d88a", flower_color="#f4f2ea"),
    "Tuned Grass Harps": dict(plant="HARPS", blades=30, blade_length=0.55, blade_width=0.06, blade_bend=0.3,
                              tuft_spread=0.3, meadow_count=2, meadow_height=0.7, meadow_spread=0.15,
                              color_a="#5ea85a", color_b="#8cc070", stem_color="#7a9a6a", bead_color="#f0e6c8",
                              accent=0.0),
    "Pan-Pipe Stalks": dict(plant="PIPES", meadow_count=1, meadow_height=0.75, color_a="#4f9a68", color_b="#9cc88c",
                            color_c="#7cc4c4", flower_color="#f0e6c8", accent=0.0),
    "Rattle Seed Pods": dict(plant="BELLS", bell_head="POD", bells=4, bell_height=0.8, bell_size=0.2,
                             color_a="#e8dcc4", color_b="#d8685a", stem_color="#7a9a6a", flower_color="#f6f2e6",
                             accent=0.0),
    "Horn Flowers": dict(plant="BELLS", bell_head="TRUMPET", bells=3, bell_height=0.8, bell_size=0.2,
                         color_c="#e8b84a", flower_color="#e87a6a", bead_color="#d8685a", stem_color="#7a9a6a"),
    "Tiered Bell-Flowers": dict(plant="TIERED", meadow_count=1, meadow_height=0.8, color_c="#7cb8e0",
                                flower_color="#f4efe2", bead_color="#e8b84a", stem_color="#7a9a6a"),
    "Meadow Blossoms": dict(plant="ROSETTE", rosette_leaves=9, rosette_rings=2, rosette_size=0.32, tulips=7,
                            color_a="#5ea85a", color_b="#7cb870", color_c="#d8584a", flower_color="#f4ead8",
                            bead_color="#7cb8e0", stem_color="#7a9a6a", accent=0.0),
    "Accordion Blooms": dict(plant="ROSETTE", rosette_leaves=7, rosette_rings=1, rosette_size=0.34, fans=3,
                             color_a="#5ea85a", color_b="#7cb870", color_c="#d8584a", flower_color="#f2e2cc",
                             accent=0.0),
    "Clover Patch": dict(plant="CLOVER", meadow_count=3, meadow_spread=0.45, color_a="#5ea85a", color_b="#7cb870",
                         bead_color="#e8b84a", flower_color="#f4efe2", accent=0.0),
    "Heat-Loving Bloom": dict(plant="BELLS", bells=4, bell_height=0.9, bell_size=0.17, bell_petals=5, color_a="#c86a3a",
                              color_b="#a85a32", stem_color="#3a3432", flower_color="#e8a860", bead_color="#e86a2a",
                              accent=0.0),
    "Volcanic Felt Cactus": dict(plant="PODS", pods=5, pod_size=0.2, pod_seams=8, pod_dots=7, pod_tops=True,
                                 color_a="#c08a3a", color_b="#a8582e", color_c="#e8742a", bead_color="#f0b030",
                                 flower_color="#e8742a", accent=0.0),
    "Ash Grass": dict(plant="REEDS", reeds=9, reed_height=1.0, head_size=0.045, reed_blades=18, reed_spread=0.25,
                      color_a="#3a3432", color_b="#8a4a32", color_c="#d89040", flower_color="#c8742a", accent=0.0),
    "Smouldering Fern": dict(plant="SPIRALS", spirals=4, spiral_height=0.6, spiral_turns=1.3, spiral_size=0.12,
                             spiral_beads=5, color_a="#3a3432", color_b="#8a4a32", color_c="#e8742a", accent=0.0),
}

UP = Vector((0.0, 0.0, 1.0))


# ---------------------------------------------------------------------------- shared builders

def _strip(out, centers, across, widths, cols, mat, thick=0.004, puff=0.0):
    """Ribbon (leaflet, blade) along `centers`; two-sided. With puff > 0 the middle
    swells on both sides (lens-shaped cross-section, like stuffed felt)."""
    verts, faces, uvs, vcols, mats = out
    n = len(centers)
    s = [0.0]
    for i in range(1, n):
        s.append(s[-1] + (centers[i] - centers[i - 1]).length)
    wmax = max(max(widths), 1e-4)
    normals = []
    for i in range(n):
        t = centers[min(i + 1, n - 1)] - centers[max(i - 1, 0)]
        nm = across[i].cross(t)
        normals.append(nm.normalized() if nm.length > 1e-9 else UP)
    for side, off in ((1, 0.5 * thick), (-1, -0.5 * thick)):
        base = len(verts)
        for i in range(n):
            o = normals[i] * off
            bulge = normals[i] * (side * puff * widths[i])
            verts.append(tuple(centers[i] - across[i] * (widths[i] * 0.5) + o))
            verts.append(tuple(centers[i] + o + bulge))
            verts.append(tuple(centers[i] + across[i] * (widths[i] * 0.5) + o))
            vcols += [cols[i], cols[i] * 1.04, cols[i]]
        v = wmax * 2.0
        for i in range(n - 1):
            a, b = base + 3 * i, base + 3 * i + 3
            u0, u1 = s[i] * 2.0, s[i + 1] * 2.0
            for c0, v0, v1 in ((0, 0.0, 0.5 * v), (1, 0.5 * v, v)):
                if side > 0:
                    faces.append((a + c0, a + c0 + 1, b + c0 + 1, b + c0))
                    uvs.extend(((u0, v0), (u0, v1), (u1, v1), (u1, v0)))
                else:
                    faces.append((a + c0, b + c0, b + c0 + 1, a + c0 + 1))
                    uvs.extend(((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
                mats.append(mat)


def _tube(out, path, radii, rn, col, mat):
    verts, faces, uvs, vcols, mats = out
    frames = _frames(path)
    n = len(path)
    s = [0.0]
    for i in range(1, n):
        s.append(s[-1] + (path[i] - path[i - 1]).length)
    base = len(verts)
    for i in range(n):
        T, N, B = frames[i]
        for j in range(rn):
            th = TAU * j / rn
            verts.append(tuple(path[i] + (N * math.cos(th) + B * math.sin(th)) * radii[i]))
            vcols.append(col)
    for i in range(n - 1):
        a, b = base + i * rn, base + (i + 1) * rn
        for j in range(rn):
            j2 = (j + 1) % rn
            faces.append((a + j, a + j2, b + j2, b + j))
            mats.append(mat)
            uvs.extend(((j / rn, s[i] * 2), ((j + 1) / rn, s[i] * 2), ((j + 1) / rn, s[i + 1] * 2), (j / rn, s[i + 1] * 2)))
    tip = len(verts)
    verts.append(tuple(path[-1] + frames[-1][0] * radii[-1]))
    vcols.append(col)
    last = base + (n - 1) * rn
    for j in range(rn):
        faces.append((last + j, last + (j + 1) % rn, tip))
        mats.append(mat)
        uvs.extend(((j / rn, s[-1] * 2), ((j + 1) / rn, s[-1] * 2), ((j + 0.5) / rn, s[-1] * 2 + 0.05)))


def _cushion(out, center, radius, height, lumps, noise, off, sub, col_fn, mat, under=0.08):
    """Lumpy flattened mound sitting on z = center.z."""
    verts, faces, uvs, vcols, mats = out
    bv, bf = icosphere(sub)
    base = len(verts)
    for x, y, z in bv:
        rr = 1.0 + lumps * noise.n(x * 1.8 + off, y * 1.8, z * 1.8)
        zz = z * height * rr if z > 0 else z * height * under
        v = center + Vector((x * radius * rr, y * radius * rr, zz))
        verts.append(tuple(v))
        vcols.append(col_fn(v))
    for t0, t1, t2 in bf:
        faces.append((base + t0, base + t1, base + t2))
        mats.append(mat)
        for t in (t0, t1, t2):
            v = verts[base + t]
            uvs.append((v[0] * 1.0, v[1] * 1.0 + v[2] * 0.5))


# ---------------------------------------------------------------------------- plant builders

def _fern(p, rng, nz, out, pick):
    up = UP
    nseg = max(8, int(round(14 * p.detail)))
    leaf_seg = max(3, int(round(4 * p.detail)))
    for f in range(int(p.fronds)):
        az = f * 2.39996 + rng.uniform(-0.3, 0.3)
        young = rng.random() < p.curl
        L = p.frond_length * p.size * rng.uniform(0.75, 1.15) * (0.6 if young else 1.0)
        rise = math.radians(min(88.0, p.frond_rise * rng.uniform(0.8, 1.15) + (15.0 if young else 0.0)))
        horiz = Vector((math.cos(az), math.sin(az), 0.0))
        d0 = horiz * math.cos(rise) + up * math.sin(rise)
        arch = p.frond_arch * rng.uniform(0.8, 1.2)
        start = horiz * (0.03 * p.size)
        straight = 0.6 if young else 1.0
        pts = []
        for k in range(nseg + 1):
            t = k / nseg * straight
            q = start + d0 * (L * t)
            q.z -= arch * L * t * t
            q += horiz.cross(up) * (0.04 * L * nz.n(f * 3.1, t * 2.0, 0.0))
            pts.append(q)
        if young:   # fiddlehead: curl the tip into a shrinking spiral
            T0 = (pts[-1] - pts[-2]).normalized()
            e2 = (T0.cross(horiz.cross(up))).normalized()
            if e2.z > 0:
                e2 = -e2
            R0 = L * 0.12
            p0 = pts[-1]
            for k in range(1, 14):
                ph = k / 13 * 1.7 * math.pi
                Rk = R0 * (1.0 - 0.55 * ph / (2 * math.pi))
                pts.append(p0 + T0 * (Rk * math.sin(ph)) + e2 * (Rk * (1.0 - math.cos(ph))))
        col = pick()
        stem = col * 0.75
        radii = [0.012 * p.size * (1.0 - 0.7 * k / (len(pts) - 1)) for k in range(len(pts))]
        _tube(out, pts, radii, 5, stem, M_FROND)
        # leaflets along the straight part
        frames = _frames(pts[:nseg + 1])
        npairs = int(p.leaflets) if not young else max(3, int(p.leaflets) // 2)
        for k in range(1, npairs + 1):
            t = k / (npairs + 1) * 0.97
            idx = min(nseg, int(round(t * nseg)))
            c = pts[idx]
            T = frames[idx][0]
            side = T.cross(up)
            side = side.normalized() if side.length > 1e-6 else frames[idx][2]
            fup = side.cross(T).normalized()
            prof = math.sin(math.pi * (0.15 + 0.85 * t)) ** 0.6 * (1.0 - 0.35 * t)
            ll = p.leaflet_length * L * prof * rng.uniform(0.9, 1.1)
            if ll < 0.01:
                continue
            for s in (-1.0, 1.0):
                ang = math.radians(p.leaflet_angle) * rng.uniform(0.9, 1.1)
                ldir = (T * math.cos(ang) + side * (s * math.sin(ang)) + fup * 0.12).normalized()
                acr = ldir.cross(fup).normalized()
                cs, ac, ws, cl = [], [], [], []
                for a_i in range(leaf_seg + 1):
                    a = a_i / leaf_seg
                    q = c + ldir * (ll * a) - fup * (ll * 0.22 * a * a)
                    cs.append(q)
                    ac.append(acr)
                    ws.append(p.leaflet_width * ll * (0.35 + 0.65 * math.sin(math.pi * min(0.98, a * 0.9 + 0.08)) ** 0.7) * (1.0 - a ** 3))
                    cl.append(col * (0.85 + 0.3 * a))
                _strip(out, cs, ac, ws, cl, M_FROND, puff=0.16)


def _bush(p, rng, nz, out, pick):
    R = 0.7 * p.size
    Hh = R * p.bush_height * 1.6
    # stem
    _tube(out, [Vector((0, 0, -0.05)), Vector((0, 0, Hh * 0.35))], [0.05 * p.size, 0.035 * p.size], 6,
          to_rgb(p.stem_color), M_STEM)
    balls = [(Vector((0.0, 0.0, Hh * 0.45)), R * p.ball_size * 1.25)]
    for b in range(int(p.balls) - 1):
        d = random_unit(rng)
        d.z = abs(d.z) * 0.9 + 0.05
        d.normalize()
        pos = Vector((d.x * R * 0.72, d.y * R * 0.72, Hh * 0.38 + d.z * Hh * 0.5))
        r = R * p.ball_size * rng.uniform(0.7, 1.12)
        pos.z = max(pos.z, r * 0.55)
        balls.append((pos, r))
    for bi, (bc, br) in enumerate(balls):
        rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
        _ball(out, bc, br, rot, p.lumps, nz, bi * 3.7, int(p.ball_detail), pick(), M_TUFT)
    bcol = to_rgb(p.berry_color)
    for k in range(int(p.berries)):
        d = random_unit(rng)
        d.z = abs(d.z) * 0.8 + 0.1
        d.normalize()
        pos = Vector((d.x * R * 1.02, d.y * R * 1.02, Hh * 0.42 + d.z * Hh * 0.62))
        rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
        _ball(out, pos, 0.035 * p.size * rng.uniform(0.8, 1.2), rot, 0.05, nz, 100 + k, 1,
              bcol * rng.uniform(0.85, 1.1), M_TUFT)


def _moss(p, rng, nz, out, pick):
    mc = to_rgb(p.moss_color)
    sub = 2 if p.detail < 1.5 else 3
    tops = []
    for c in range(int(p.cushions)):
        if c == 0:
            cen, r = Vector((0.0, 0.0, 0.0)), 0.45 * p.size
        else:
            ang = c * 2.39996 + rng.uniform(-0.4, 0.4)
            dist = 0.45 * p.size * rng.uniform(0.45, 0.95)
            cen = Vector((math.cos(ang) * dist, math.sin(ang) * dist, 0.0))
            r = 0.45 * p.size * rng.uniform(0.4, 0.8)
        h = r * p.cushion_height * 2.0 * rng.uniform(0.85, 1.15)
        tint = rng.uniform(0.85, 1.15)
        _cushion(out, cen, r, h, p.cushion_lumps, nz, c * 5.3, sub,
                 lambda v: mc * tint * (0.82 + 0.3 * (nz.n(v.x * 3, v.y * 3, v.z * 3 + 7) * 0.5 + 0.5)), M_MOSS)
        tops.append((cen, r, h))
    for k in range(int(p.moss_balls)):
        cen, r, h = tops[rng.randrange(len(tops))]
        a = rng.uniform(0.0, TAU)
        rr = r * math.sqrt(rng.random()) * 0.7
        z = h * math.sqrt(max(0.0, 1.0 - (rr / r) ** 2)) * 0.9
        pos = cen + Vector((math.cos(a) * rr, math.sin(a) * rr, z))
        rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
        _ball(out, pos, r * rng.uniform(0.12, 0.22), rot, 0.15, nz, 50 + k, 1, pick(), M_TUFT)


def _grass(p, rng, nz, out, pick):
    seg = max(4, int(round(6 * p.detail)))
    for b in range(int(p.blades)):
        a = rng.uniform(0.0, TAU)
        rr = p.tuft_spread * p.size * math.sqrt(rng.random())
        base = Vector((math.cos(a) * rr, math.sin(a) * rr, -0.02))
        out_dir = Vector((math.cos(a), math.sin(a), 0.0))
        if rr < 1e-4:
            out_dir = Vector((math.cos(rng.uniform(0, TAU)), math.sin(rng.uniform(0, TAU)), 0.0))
        lean = math.radians(rng.uniform(5.0, 35.0) * (0.5 + p.blade_bend))
        d0 = (UP * math.cos(lean) + out_dir * math.sin(lean)).normalized()
        L = p.blade_length * p.size * rng.uniform(0.6, 1.15)
        bend = p.blade_bend * rng.uniform(0.6, 1.3)
        acr0 = UP.cross(out_dir).normalized()
        twist = rng.uniform(-0.6, 0.6)
        col = pick()
        cs, ac, ws, cl = [], [], [], []
        for k in range(seg + 1):
            t = k / seg
            q = base + d0 * (L * t) + out_dir * (bend * L * 0.45 * t * t)
            q.z -= bend * L * 0.35 * t * t * t
            cs.append(q)
            ac.append((Matrix.Rotation(twist * t, 3, d0) @ acr0).normalized())
            ws.append(p.blade_width * p.size * (1.0 - t) ** 0.8 + 0.002)
            cl.append(col * (0.75 + 0.35 * t))
        _strip(out, cs, ac, ws, cl, M_FROND, puff=0.12)


def _hanging(p, rng, nz, out, pick):
    braid = Rope(3, 0.8)
    mc = to_rgb(p.moss_color)
    cap = p.cap_size * p.size
    if cap > 0:
        _cushion(out, Vector((0.0, 0.0, -0.02)), cap, cap * 0.5, 0.3, nz, 3.0, 2,
                 lambda v: mc * (0.82 + 0.3 * (nz.n(v.x * 3, v.y * 3, v.z * 3 + 7) * 0.5 + 0.5)), M_MOSS,
                 under=0.7)                       # rounded underside, seen from below
        for k in range(int(p.cap_tufts)):
            a = rng.uniform(0.0, TAU)
            rr = cap * math.sqrt(rng.random()) * 0.6
            pos = Vector((math.cos(a) * rr, math.sin(a) * rr, cap * 0.3))
            rot = Matrix.Rotation(rng.uniform(0.0, TAU), 3, random_unit(rng))
            _ball(out, pos, cap * rng.uniform(0.25, 0.4), rot, 0.18, nz, 20 + k, 1, pick(), M_TUFT)
    row = p.cord_row * p.size
    groups = []
    while row > 0 and len(groups) < int(p.cords):
        gx = rng.uniform(-0.5, 0.5) * row
        for _ in range(rng.randint(1, 3)):                 # cords hang in small bunches
            groups.append(gx + rng.uniform(-0.08, 0.08) * p.size)
    for k in range(int(p.cords)):
        if row > 0:
            top = Vector((groups[k], rng.uniform(-0.04, 0.04) * p.size, 0.0))
        else:
            a = rng.uniform(0.0, TAU)
            rr = max(cap, 0.1) * math.sqrt(rng.random()) * 0.7
            top = Vector((math.cos(a) * rr, math.sin(a) * rr, -cap * 0.25))
        length = p.cord_length * p.size * rng.uniform(0.35, 1.0)
        r = p.cord_thickness * p.size * rng.uniform(0.8, 1.2)
        step = max(0.06, 0.12 / p.detail)
        n = max(4, int(length / step))
        off = rng.uniform(0.0, 100.0)
        path = []
        for i in range(n + 1):
            t = i / n
            sway = Vector((nz.n(off, t * 2.0, 1.0), nz.n(off, t * 2.0, 9.0), 0.0)) * (0.12 * length * t)
            path.append(top + sway + Vector((0.0, -p.drape_slope * length * t, -length * t)))
        _cord(out, path, r, braid, 9, pick(), M_VINE)


# ---------------------------------------------------------------------------- Mirrormere plants

def _lens(out, base, axis, side, length, width, thick, col, mat, cup=0.0, curl=0.0, m=6):
    """Stuffed felt leaf or petal: pointed at both ends, elliptical cross-section, optional cupped
    edges and a tip that curls toward the normal."""
    verts, faces, uvs, vcols, mats = out
    axis = axis.normalized()
    side = (side - axis * side.dot(axis)).normalized()
    nrm = axis.cross(side).normalized()
    rings = (0.1, 0.28, 0.48, 0.68, 0.86)
    vb = len(verts)
    verts.append(tuple(base))
    vcols.append(col * 0.9)
    for u in rings:
        w = width * 0.5 * math.sin(math.pi * u) ** 0.75
        th = thick * 0.5 * math.sin(math.pi * u) ** 0.6
        c = base + axis * (length * u) + nrm * (curl * length * u * u)
        for j in range(m):
            a = TAU * j / m
            x = math.cos(a)
            verts.append(tuple(c + side * (w * x) + nrm * (th * math.sin(a) + cup * w * x * x)))
            vcols.append(col * (0.88 + 0.14 * max(0.0, math.sin(a))))
    verts.append(tuple(base + axis * length + nrm * (curl * length)))
    vcols.append(col * 0.95)
    tip = len(verts) - 1
    for j in range(m):
        j2 = (j + 1) % m
        faces.append((vb, vb + 1 + j2, vb + 1 + j)); mats.append(mat)
        uvs.extend(((0.5, 0.0), (j2 / m, 0.1), (j / m, 0.1)))
    for r in range(len(rings) - 1):
        for j in range(m):
            j2 = (j + 1) % m
            a0 = vb + 1 + r * m
            faces.append((a0 + j, a0 + j2, a0 + m + j2, a0 + m + j)); mats.append(mat)
            uvs.extend(((j / m, rings[r]), (j2 / m, rings[r]), (j2 / m, rings[r + 1]), (j / m, rings[r + 1])))
    last = vb + 1 + (len(rings) - 1) * m
    for j in range(m):
        j2 = (j + 1) % m
        faces.append((last + j, last + j2, tip)); mats.append(mat)
        uvs.extend(((j / m, 0.9), (j2 / m, 0.9), (0.5, 1.0)))


def _bead(out, c, r, col, nz, k):
    _ball(out, c, r, Matrix.Identity(3), 0.02, nz, 300 + k, 1, col, M_BEAD)


def _fan(out, c, nrm, r, pleats, col):
    """Pleated paper fan flower: an accordion ring with crisp creases (PG_Paper, flat shaded)."""
    verts, faces, uvs, vcols, mats = out
    nrm = nrm.normalized()
    t1 = nrm.orthogonal().normalized()
    t2 = nrm.cross(t1)
    n = pleats * 2
    for side, off in ((1, 0.002), (-1, -0.002)):
        vb = len(verts)
        verts.append(tuple(c + nrm * (r * 0.18 + off)))
        vcols.append(col * 0.9)
        for i in range(n):
            a = TAU * i / n
            h = (r * 0.12) if i % 2 == 0 else (-r * 0.05)
            verts.append(tuple(c + (t1 * math.cos(a) + t2 * math.sin(a)) * r + nrm * (h + off)))
            vcols.append(col * (1.0 if i % 2 == 0 else 0.86))
        for i in range(n):
            i2 = (i + 1) % n
            f = (vb, vb + 1 + i, vb + 1 + i2) if side > 0 else (vb, vb + 1 + i2, vb + 1 + i)
            faces.append(f); mats.append(M_PAPER)
            uvs.extend(((0.5, 0.5), (0.5 + 0.5 * math.cos(TAU * i / n), 0.5 + 0.5 * math.sin(TAU * i / n)),
                        (0.5 + 0.5 * math.cos(TAU * i2 / n), 0.5 + 0.5 * math.sin(TAU * i2 / n))))


def _blossoms(p, rng, nz, out, pick):
    fc = to_rgb(p.flower_color)
    acc = to_rgb(p.color_c)
    for k in range(int(p.blossoms)):
        a = rng.uniform(0.0, TAU)
        rr = p.tuft_spread * p.size * math.sqrt(rng.random())
        base = Vector((math.cos(a) * rr, math.sin(a) * rr, -0.02))
        H = p.blade_length * p.size * rng.uniform(0.8, 1.3)
        lean = Vector((math.cos(a), math.sin(a), 0.0)) * (H * rng.uniform(0.05, 0.2))
        top = base + Vector((0.0, 0.0, H)) + lean
        _tube(out, [base, base.lerp(top, 0.5) + lean * 0.2, top], [0.008 * p.size] * 3, 4,
              to_rgb(p.stem_color), M_STEM)
        col = fc if rng.random() > 0.35 else acc
        _fan(out, top, Vector((lean.x * 0.6, lean.y * 0.6, H * 0.4)), 0.07 * p.size * rng.uniform(0.8, 1.2),
             rng.choice((6, 7, 8)), col * rng.uniform(0.94, 1.04))


def _reeds(p, rng, nz, out, pick):
    seg = max(4, int(round(6 * p.detail)))
    acc = to_rgb(p.color_c)
    fc = to_rgb(p.flower_color)
    ca, cb = to_rgb(p.color_a), to_rgb(p.color_b)

    def green():
        return (ca + (cb - ca) * rng.random()) * rng.uniform(0.92, 1.06)
    for k in range(int(p.reeds)):
        a = rng.uniform(0.0, TAU)
        rr = p.reed_spread * p.size * math.sqrt(rng.random())
        base = Vector((math.cos(a) * rr, math.sin(a) * rr, -0.03))
        H = p.reed_height * p.size * rng.uniform(0.65, 1.0)
        lean = Vector((math.cos(a), math.sin(a), 0.0)) * (H * rng.uniform(0.02, 0.12))
        path = [base + Vector((0, 0, H * t)) + lean * (t * t) for t in (0.0, 0.3, 0.6, 0.8, 1.0)]
        _tube(out, path, [0.014 * p.size, 0.012 * p.size, 0.011 * p.size, 0.01 * p.size, 0.004 * p.size], 5,
              green() * 0.85, M_STEM)
        # fuzzy felt seed head: a rounded capsule around the upper stem
        hr = p.head_size * p.size * rng.uniform(0.8, 1.15)
        h0, h1 = 0.68 + rng.uniform(-0.04, 0.04), 0.9
        hp = [base + Vector((0, 0, H * t)) + lean * (t * t) for t in (h0, h0 + 0.02, (h0 + h1) / 2, h1 - 0.02, h1)]
        hrs = [hr * 0.4, hr * 0.85, hr, hr * 0.85, hr * 0.4]
        r_ = rng.random()
        hc = acc if r_ < 0.5 else (fc if r_ < 0.75 else green())
        _tube(out, hp, hrs, 8, hc * rng.uniform(0.92, 1.05), M_PETAL)
    for b in range(int(p.reed_blades)):
        a = rng.uniform(0.0, TAU)
        rr = p.reed_spread * p.size * math.sqrt(rng.random())
        base = Vector((math.cos(a) * rr, math.sin(a) * rr, -0.02))
        out_dir = Vector((math.cos(a), math.sin(a), 0.0))
        lean = math.radians(rng.uniform(4.0, 20.0))
        d0 = (UP * math.cos(lean) + out_dir * math.sin(lean)).normalized()
        L = p.reed_height * p.size * rng.uniform(0.4, 0.8)
        acr0 = UP.cross(out_dir).normalized()
        col = green()
        cs, ac, ws, cl = [], [], [], []
        for k in range(seg + 1):
            t = k / seg
            q = base + d0 * (L * t) + out_dir * (0.25 * L * t ** 2.5)
            cs.append(q)
            ac.append(acr0)
            ws.append(0.05 * p.size * (1.0 - t) ** 0.6 + 0.003)
            cl.append(col * (0.8 + 0.3 * t))
        _strip(out, cs, ac, ws, cl, M_FROND, thick=0.008, puff=0.15)


def _pad(out, c, R, rot, col):
    """Floating felt pad: domed top, rolled stitched rim, flat underside, wedge-shaped notch."""
    verts, faces, uvs, vcols, mats = out
    notch = 0.55
    na = 22
    T = R * 0.09
    prof = [(0.0, T * 1.05), (0.35, T * 1.0), (0.7, T * 0.85), (0.92, T * 0.65), (1.0, T * 0.35),
            (0.97, 0.0), (0.6, -T * 0.05), (0.0, -T * 0.05)]
    rows = []
    for i in range(na + 1):
        a = rot + notch * 0.5 + (TAU - notch) * i / na
        row = []
        for rr, h in prof:
            wob = 1.0 + 0.04 * math.sin(a * 5.0 + rot)
            row.append(len(verts))
            verts.append(tuple(c + Vector((math.cos(a) * R * rr * wob, math.sin(a) * R * rr * wob, h))))
            vcols.append(col * (1.0 if h > 0 else 0.7) * (0.95 + 0.1 * rr))
        rows.append(row)
    for i in range(na):
        for k in range(len(prof) - 1):
            faces.append((rows[i][k], rows[i][k + 1], rows[i + 1][k + 1], rows[i + 1][k]))
            mats.append(M_FROND)
            uvs.extend(((i / na, k / 8), (i / na, (k + 1) / 8), ((i + 1) / na, (k + 1) / 8), ((i + 1) / na, k / 8)))
    for row, flip in ((rows[0], False), (rows[-1], True)):        # close the notch cuts
        f = tuple(reversed(row)) if flip else tuple(row)
        faces.append(f)
        mats.append(M_FROND)
        uvs.extend([(0.5, k / 8) for k in range(len(row))])


def _lily(p, rng, nz, out, pick):
    pc, fc, acc = to_rgb(p.color_a), to_rgb(p.flower_color), to_rgb(p.color_c)
    centres = []
    for k in range(int(p.pads)):
        R = p.pad_size * p.size * (1.0 if k == 0 else rng.uniform(0.5, 0.9))
        for _try in range(20):
            a = rng.uniform(0.0, TAU)
            d = 0.0 if k == 0 else p.pad_spread * p.size * rng.uniform(0.3, 1.0)
            c = Vector((math.cos(a) * d, math.sin(a) * d, 0.0))
            if all((c - q).length > (R + r2) * 0.85 for q, r2 in centres):
                break
        centres.append((c, R))
        _pad(out, c, R, rng.uniform(0.0, TAU), pick())
    for k in range(min(int(p.lotus), len(centres))):
        c, R = centres[k]
        top = c + Vector((rng.uniform(-0.2, 0.2) * R, rng.uniform(-0.2, 0.2) * R, R * 0.09))
        L = R * 0.55
        for ring, (n, tilt, scale) in enumerate(((8, 62.0, 1.0), (6, 38.0, 0.82), (5, 18.0, 0.62))):
            ph = rng.uniform(0.0, TAU)
            for i in range(n):
                a = ph + TAU * i / n
                out_d = Vector((math.cos(a), math.sin(a), 0.0))
                ax = (UP * math.cos(math.radians(tilt)) + out_d * math.sin(math.radians(tilt)))
                _lens(out, top, ax, UP.cross(out_d), L * scale, L * scale * 0.45, L * scale * 0.12,
                      fc * (0.92 + 0.05 * ring), M_PETAL, cup=0.35, curl=-0.08)
        _ball(out, top + Vector((0, 0, L * 0.18)), L * 0.16, Matrix.Identity(3), 0.05, nz, 40 + k, 1, acc, M_PETAL)


def _pod_ball(out, c, r, seams, rot, col, nz, k):
    """Stuffed felt pod: a slightly squashed ball pinched in along `seams` stitched seams."""
    verts, faces, uvs, vcols, mats = out
    nl, na = 8, max(12, seams * 4)
    vb = len(verts)
    verts.append(tuple(c + Vector((0, 0, r * 0.88))))
    vcols.append(col)
    for i in range(1, nl):
        th = math.pi * i / nl
        for j in range(na):
            ph = TAU * j / na + rot
            pinch = 1.0
            if seams > 0:
                x = ((ph * seams / TAU) % 1.0) * 2.0 - 1.0          # 0 at a seam
                pinch = 1.0 - 0.13 * math.exp(-(x * x) / 0.02) * math.sin(th)
            rr = r * pinch * (1.0 + 0.04 * nz.n(math.cos(ph) * 2 + k, math.sin(ph) * 2, math.cos(th) * 2))
            verts.append(tuple(c + Vector((math.sin(th) * math.cos(ph) * rr, math.sin(th) * math.sin(ph) * rr,
                                           math.cos(th) * rr * 0.88))))
            vcols.append(col * (0.85 + 0.15 * pinch + 0.05 * math.cos(th)))
    verts.append(tuple(c + Vector((0, 0, -r * 0.88))))
    vcols.append(col * 0.8)
    bot = len(verts) - 1
    for j in range(na):
        j2 = (j + 1) % na
        faces.append((vb, vb + 1 + j, vb + 1 + j2)); mats.append(M_TUFT)
        uvs.extend(((j / na, 0.0), (j / na, 1 / nl), (j2 / na, 1 / nl)))
    for i in range(nl - 2):
        for j in range(na):
            j2 = (j + 1) % na
            a0 = vb + 1 + i * na
            faces.append((a0 + j, a0 + na + j, a0 + na + j2, a0 + j2)); mats.append(M_TUFT)
            uvs.extend(((j / na, (i + 1) / nl), (j / na, (i + 2) / nl), (j2 / na, (i + 2) / nl), (j2 / na, (i + 1) / nl)))
    last = vb + 1 + (nl - 2) * na
    for j in range(na):
        j2 = (j + 1) % na
        faces.append((last + j, bot, last + j2)); mats.append(M_TUFT)
        uvs.extend(((j / na, 1 - 1 / nl), (j / na, 1.0), (j2 / na, 1 - 1 / nl)))


def _pods(p, rng, nz, out, pick):
    bc, fc = to_rgb(p.bead_color), to_rgb(p.flower_color)
    R = p.pod_size * p.size
    placed = []
    for k in range(int(p.pods)):
        r = R * (1.0 if k == 0 else rng.uniform(0.6, 0.95))
        for _try in range(30):
            a = rng.uniform(0.0, TAU)
            d = 0.0 if k == 0 else R * rng.uniform(0.9, 1.9)
            c = Vector((math.cos(a) * d, math.sin(a) * d, r * 0.8))
            for q, rq in placed:                    # rest on neighbours if they overlap
                dd = (Vector((c.x, c.y, 0)) - Vector((q.x, q.y, 0))).length
                if dd < (r + rq) * 0.8:
                    c.z = max(c.z, q.z + math.sqrt(max(0.0, ((r + rq) * 0.85) ** 2 - dd * dd)) * 0.75)
            if c.z < R * 2.2:
                break
        placed.append((c, r))
        rot = rng.uniform(0.0, TAU)
        _pod_ball(out, c, r, int(p.pod_seams), rot, pick(), nz, k)
        if p.pod_tops:
            top = c + Vector((0, 0, r * 0.86))
            for q in range(5):
                a_ = TAU * q / 5 + rot
                _ball(out, top + Vector((math.cos(a_), math.sin(a_), 0.0)) * (r * 0.17), r * 0.14,
                      Matrix.Diagonal((1.0, 1.0, 0.45)), 0.05, nz, 400 + k * 5 + q, 0, to_rgb(p.color_c), M_PETAL)
            _ball(out, top + Vector((0, 0, r * 0.05)), r * 0.1, Matrix.Identity(3), 0.05, nz, 450 + k, 0,
                  to_rgb(p.bead_color), M_PETAL)
        for d_ in range(int(p.pod_dots)):
            ph = rot + TAU * rng.randrange(max(1, int(p.pod_seams))) / max(1, int(p.pod_seams))
            th = rng.uniform(0.35, 1.1)
            n_ = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th) * 0.88))
            _bead(out, c + n_ * r, r * 0.09, bc if rng.random() < 0.6 else fc, nz, k * 10 + d_)


def _bells(p, rng, nz, out, pick):
    sc, fc, bc = to_rgb(p.stem_color), to_rgb(p.flower_color), to_rgb(p.bead_color)
    for k in range(int(p.bells)):
        a = k * 2.39996 + rng.uniform(-0.4, 0.4)
        rr = 0.06 * p.size * math.sqrt(rng.random()) * (1 if k else 0)
        base = Vector((math.cos(a) * rr, math.sin(a) * rr, -0.02))
        out_d = Vector((math.cos(a), math.sin(a), 0.0))
        H = p.bell_height * p.size * rng.uniform(0.6, 1.0)
        arc = H * rng.uniform(0.25, 0.4)
        path = []
        n = max(8, int(round(12 * p.detail)))
        for i in range(n + 1):
            t = i / n
            if t < 0.6:
                q = base + Vector((0, 0, H * t / 0.6)) + out_d * (arc * 0.15 * (t / 0.6) ** 2)
            else:
                u = (t - 0.6) / 0.4                        # shepherd's crook over the top
                ang = u * math.pi * 0.85
                q = base + out_d * (arc * 0.15 + arc * 0.5 * (1 - math.cos(ang))) + Vector((0, 0, H + arc * 0.5 * math.sin(ang) - (arc * 0.25 * u * u)))
            path.append(q)
        _tube(out, path, [0.014 * p.size] * len(path), 5, sc * rng.uniform(0.9, 1.1), M_VINE)
        tip = path[-1]
        L = p.bell_size * p.size * rng.uniform(0.85, 1.15)
        if p.bell_head != "BELL":
            _bell_head(p, rng, nz, out, pick, tip, L, k)
            continue
        cap_r = L * 0.32
        _ball(out, tip - Vector((0, 0, cap_r * 0.3)), cap_r, Matrix.Diagonal((1.0, 1.0, 0.7)), 0.08, nz, 60 + k, 1,
              pick(), M_PETAL)
        npet = int(p.bell_petals)
        ph = rng.uniform(0.0, TAU)
        verts, faces, uvs, vcols, mats = out
        top_c = tip - Vector((0, 0, cap_r * 0.55))
        for i in range(npet):
            a0 = ph + TAU * i / npet
            dr = Vector((math.cos(a0), math.sin(a0), 0.0))
            tg = Vector((-dr.y, dr.x, 0.0))
            t0 = top_c + dr * cap_r * 0.8
            tipp = top_c + dr * (cap_r * 1.3) - Vector((0, 0, L))
            w = math.sin(math.pi / npet) * cap_r * 1.25
            mid = top_c - Vector((0, 0, L * 0.5)) + dr * (cap_r * 1.05)
            left, right = mid - tg * w + dr * (w * 0.25), mid + tg * w + dr * (w * 0.25)
            for side, off in ((1, 0.0015), (-1, -0.0015)):     # folded paper petal, crisp centre crease
                vb = len(verts)
                for q in (t0, left, tipp, right):
                    verts.append(tuple(q + dr * off))
                    vcols.append(fc * (0.92 if q is left or q is right else 1.0))
                tri = ((vb, vb + 1, vb + 2), (vb, vb + 2, vb + 3)) if side < 0 else ((vb, vb + 2, vb + 1), (vb, vb + 3, vb + 2))
                for f in tri:
                    faces.append(f); mats.append(M_PAPER)
                    uvs.extend(((0.5, 0.0), (0.0, 0.5), (0.5, 1.0))[:3])
        _bead(out, top_c - Vector((0, 0, L * 0.9)), L * 0.07, bc, nz, k)
        _tube(out, [top_c, top_c - Vector((0, 0, L * 0.85))], [0.004 * p.size] * 2, 3, bc, M_VINE)


def _rosette(p, rng, nz, out, pick):
    rings = int(p.rosette_rings)
    L0 = p.rosette_size * p.size
    for r in range(rings):
        n = max(3, int(round(p.rosette_leaves * (1.0 - 0.22 * r))))
        tilt = 78.0 - 22.0 * r                      # degrees from vertical: outer leaves lie low
        L = L0 * (1.0 - 0.2 * r)
        ph = rng.uniform(0.0, TAU)
        col = pick() * (1.0 + 0.06 * r)
        for i in range(n):
            a = ph + TAU * i / n + rng.uniform(-0.08, 0.08)
            od = Vector((math.cos(a), math.sin(a), 0.0))
            t = math.radians(tilt + rng.uniform(-5.0, 5.0))
            ax = UP * math.cos(t) + od * math.sin(t)
            _lens(out, Vector((0, 0, L0 * 0.08 + r * L0 * 0.05)), ax, UP.cross(od), L * rng.uniform(0.9, 1.08),
                  L * 0.42, L * 0.16, col * rng.uniform(0.95, 1.05), M_FROND, cup=0.2, curl=0.06)
    _ball(out, Vector((0, 0, L0 * 0.25)), L0 * 0.12, Matrix.Identity(3), 0.08, nz, 7.0, 1, pick(), M_FROND)
    pal = [to_rgb(p.color_c), to_rgb(p.flower_color), to_rgb(p.bead_color)]
    for k in range(int(p.tulips)):
        a = k * 2.39996 + rng.uniform(-0.3, 0.3)
        od = Vector((math.cos(a), math.sin(a), 0.0))
        H = L0 * rng.uniform(1.3, 2.1)
        top = od * (L0 * 0.25 * rng.random()) + Vector((0, 0, H)) + od * (H * 0.12)
        _tube(out, [Vector((0, 0, L0 * 0.1)), top * 0.5 + od * 0.02, top], [0.012 * p.size] * 3, 5, to_rgb(p.stem_color), M_VINE)
        _tulip(out, top, od * 0.15 + UP, L0 * 0.32, pal[k % 3] * rng.uniform(0.92, 1.05))
    for k in range(int(p.fans)):
        a = k * TAU / max(1, int(p.fans)) + rng.uniform(-0.4, 0.4)
        od = Vector((math.cos(a), math.sin(a), 0.0))
        c = od * (L0 * 0.25) + Vector((0, 0, L0 * 0.55))
        _fan(out, c, od + Vector((0, 0, 0.3)), L0 * 0.5 * rng.uniform(0.85, 1.1), rng.choice((8, 9, 10)),
             pal[k % 2] * rng.uniform(0.92, 1.05))


def _spirals(p, rng, nz, out, pick):
    acc = to_rgb(p.color_c)
    for k in range(int(p.spirals)):
        a = k * 2.39996 + rng.uniform(-0.3, 0.3)
        rr = 0.08 * p.size * math.sqrt(rng.random()) * (1 if k else 0)
        base = Vector((math.cos(a) * rr, math.sin(a) * rr, -0.02))
        od = Vector((math.cos(a), math.sin(a), 0.0))
        H = p.spiral_height * p.size * rng.uniform(0.55, 1.0)
        R0 = p.spiral_size * p.size * rng.uniform(0.7, 1.2)
        turns = p.spiral_turns * rng.uniform(0.8, 1.2)
        path = [base + Vector((0, 0, H * t)) + od * (R0 * 0.1 * t) for t in (0.0, 0.3, 0.6, 0.85)]
        top = path[-1]
        # coil in the vertical plane through od: starts going up, curls outward and in
        n = max(12, int(round(28 * turns * p.detail)))
        cen = top + od * R0
        for i in range(1, n + 1):
            u = i / n
            th = math.pi + u * turns * TAU
            rad = R0 * (1.0 - 0.78 * u)
            path.append(cen + od * (rad * math.cos(th)) + Vector((0, 0, -rad * math.sin(th))))
        radii = [0.03 * p.size * (1.0 - 0.45 * i / len(path)) for i in range(len(path))]
        _tube(out, path, radii, 6, pick(), M_VINE)
        _ball(out, path[-1], 0.045 * p.size * rng.uniform(0.9, 1.2), Matrix.Identity(3), 0.12, nz, 80 + k, 1,
              acc * rng.uniform(0.92, 1.05), M_TUFT)
        for b_ in range(int(p.spiral_beads)):              # pom-poms dotted along the stem
            i = int(len(path) * (b_ + 0.5) / (int(p.spiral_beads) + 1))
            _ball(out, path[i] + Vector((0.025, 0.0, 0.0)) * p.size, 0.03 * p.size, Matrix.Identity(3), 0.15, nz,
                  500 + k * 20 + b_, 0, acc * rng.uniform(0.9, 1.05), M_TUFT)



def _driftwood(p, rng, nz, out, pick):
    L = p.shore_length * p.size
    r = p.shore_thickness * p.size
    sc = to_rgb(p.stem_color)
    n = max(16, int(round(30 * p.detail)))
    path = []
    for i in range(n + 1):
        t = i / n
        x = (t - 0.5) * L
        y = 0.12 * L * math.sin(t * math.pi * 1.3 + 0.4) + 0.04 * L * nz.n(t * 3.0, 1.0, 2.0)
        z = r * 0.9
        for end, tt in ((0.0, t), (1.0, 1.0 - t)):          # both ends curl up and over like a hook
            if tt < 0.18:
                k = (0.18 - tt) / 0.18
                z += L * 0.12 * math.sin(k * math.pi * 0.9) * (1.2 if end else 0.9)
                x += (-1 if end == 0 else 1) * -L * 0.06 * (1 - math.cos(k * math.pi * 0.9))
        path.append(Vector((x, y, z)))
    radii = [r * (0.55 + 0.45 * math.sin(math.pi * min(1.0, 0.1 + 0.9 * i / n)) ** 0.5) for i in range(n + 1)]
    _tube(out, path, radii, 8, sc * rng.uniform(0.95, 1.05), M_STEM)
    fork = int(n * rng.uniform(0.35, 0.6))                    # a short side branch
    d = (path[fork + 1] - path[fork]).normalized().cross(UP) * (1 if rng.random() < 0.5 else -1)
    fp = [path[fork] + (d * (L * 0.18 * k / 4) + UP * (L * 0.06 * (k / 4) ** 2)) for k in range(5)]
    _tube(out, fp, [r * 0.55 * (1 - 0.5 * k / 4) for k in range(5)], 6, sc, M_STEM)
    thread = pick()
    frames = _frames(path)
    helix = []
    turns = L / (r * 6.0)
    for i in range(n * 3 + 1):                                # thread wound loosely round the branch
        t = i / (n * 3)
        k = min(n - 1, int(t * n))
        f = t * n - k
        q = path[k].lerp(path[k + 1], f)
        T, N, B = frames[k]
        a = t * turns * TAU
        rr = radii[k] * 1.08
        helix.append(q + (N * math.cos(a) + B * math.sin(a)) * rr)
    _tube(out, helix, [r * 0.12] * len(helix), 4, thread, M_VINE)
    bc = to_rgb(p.bead_color)
    for k in range(int(p.shore_beads)):
        i = rng.randrange(1, len(helix) - 1)
        _bead(out, helix[i], r * 0.3, bc if rng.random() < 0.5 else to_rgb(p.flower_color), nz, k)


def _seaweed(p, rng, nz, out, pick):
    W = p.shore_length * p.size
    r = p.shore_thickness * p.size * 0.5
    braid = Rope(3, 0.7)
    pts_all = []
    for c in range(int(p.shore_count)):
        a = rng.uniform(0.0, TAU)
        pos = Vector((math.cos(a), math.sin(a), 0.0)) * (W * 0.25 * rng.random())
        hd = rng.uniform(0.0, TAU)
        L = W * rng.uniform(0.6, 1.1)
        n = max(10, int(L / 0.05))
        path = []
        for i in range(n + 1):
            hd += nz.n(c * 7.0, i * 0.15, 3.0) * 0.5
            pos = pos + Vector((math.cos(hd), math.sin(hd), 0.0)) * (L / n)
            if pos.length > W * 0.5:                           # stay on the mat
                hd += math.pi * 0.6
            path.append(Vector((pos.x, pos.y, r * (1.0 + 0.6 * (nz.n(c, i * 0.2, 8.0) * 0.5 + 0.5)))))
        _cord(out, path, r, braid, 6, pick(), M_VINE)
        pts_all += path
    bc, fc = to_rgb(p.bead_color), to_rgb(p.flower_color)
    for k in range(int(p.shore_beads)):
        q = pts_all[rng.randrange(len(pts_all))]
        _bead(out, q + Vector((0, 0, r * 1.2)), r * rng.uniform(1.0, 1.5), fc if rng.random() < 0.65 else bc, nz, k)



def _tulip(out, c, axis, size, col):
    """Folded paper tulip: four pointed petals cupped round the axis, crisp centre creases (PG_Paper)."""
    verts, faces, uvs, vcols, mats = out
    axis = axis.normalized()
    t1 = axis.orthogonal().normalized()
    t2 = axis.cross(t1)
    for i in range(4):
        a = TAU * i / 4 + 0.4
        d = t1 * math.cos(a) + t2 * math.sin(a)
        tg = t1 * -math.sin(a) + t2 * math.cos(a)
        base = c + d * (size * 0.08)
        tip = c + d * (size * 0.32) + axis * size
        mid = c + d * (size * 0.38) + axis * (size * 0.5)
        l, r = mid - tg * (size * 0.24), mid + tg * (size * 0.24)
        for side, off in ((1, 0.0015), (-1, -0.0015)):
            vb = len(verts)
            for q in (base, l, tip, r):
                verts.append(tuple(q + d * off))
                vcols.append(col * (0.9 if q is l or q is r else 1.0))
            tri = ((vb, vb + 2, vb + 1), (vb, vb + 3, vb + 2)) if side > 0 else ((vb, vb + 1, vb + 2), (vb, vb + 2, vb + 3))
            for f in tri:
                faces.append(f); mats.append(M_PAPER); uvs.extend(((0.5, 0.0), (0.0, 0.5), (0.5, 1.0)))


def _bell_head(p, rng, nz, out, pick, tip, L, k):
    """Alternative heads for the arching stems: a pleated paper horn or a stuffed felt rattle pod."""
    verts, faces, uvs, vcols, mats = out
    if p.bell_head == "TRUMPET":
        col = [to_rgb(p.color_c), to_rgb(p.flower_color), to_rgb(p.bead_color)][k % 3] * rng.uniform(0.92, 1.05)
        pleats = 14
        rings = [(0.05, 0.0), (0.12, 0.3), (0.22, 0.6), (0.42, 0.88), (0.5, 1.0)]
        idx = []
        for rr, h in rings:
            row = []
            for j in range(pleats):
                a = TAU * j / pleats
                rad = L * rr * (1.0 if j % 2 == 0 else 0.86)
                row.append(len(verts))
                verts.append(tuple(tip + Vector((math.cos(a) * rad, math.sin(a) * rad, -L * h))))
                vcols.append(col * (1.0 if j % 2 == 0 else 0.86))
            idx.append(row)
        for r in range(len(rings) - 1):
            for j in range(pleats):
                j2 = (j + 1) % pleats
                for f in ((idx[r][j], idx[r + 1][j], idx[r + 1][j2], idx[r][j2]),
                          (idx[r][j], idx[r][j2], idx[r + 1][j2], idx[r + 1][j])):    # two-sided paper
                    faces.append(f); mats.append(M_PAPER); uvs.extend(((0, 0), (0, 1), (1, 1), (1, 0)))
    else:
        col = pick()
        c = tip - Vector((0, 0, L * 0.55))
        _ball(out, c, L * 0.32, Matrix.Diagonal((1.0, 1.0, 1.7)), 0.05, nz, 90 + k, 2, col, M_TUFT)
        for d_ in range(8):
            a = rng.uniform(0.0, TAU)
            z = rng.uniform(-0.8, 0.8)
            q = c + Vector((math.cos(a) * L * 0.32 * math.sqrt(1 - z * z), math.sin(a) * L * 0.32 * math.sqrt(1 - z * z),
                            z * L * 0.54))
            _bead(out, q, L * 0.035, to_rgb(p.flower_color), nz, k * 10 + d_)


def _harps(p, rng, nz, out, pick):
    _grass(p, rng, nz, out, pick)
    wire, string = to_rgb(p.stem_color), to_rgb(p.bead_color)
    for k in range(int(p.meadow_count)):
        a = rng.uniform(0.0, TAU)
        c = Vector((math.cos(a), math.sin(a), 0.0)) * (p.meadow_spread * p.size * rng.random())
        d = Vector((math.cos(a + 1.6), math.sin(a + 1.6), 0.0))
        H = p.meadow_height * p.size * rng.uniform(0.7, 1.0)
        Wd = H * 0.55
        frame = []
        n = 16
        for i in range(n + 1):                               # harp: a post, a curved neck, the other post
            t = i / n
            if t < 0.25:
                q = c - d * (Wd * 0.5) + Vector((0, 0, H * 0.15 + H * 0.75 * t / 0.25))
            elif t < 0.75:
                u = (t - 0.25) / 0.5
                q = c + d * (Wd * (u - 0.5)) + Vector((0, 0, H * 0.9 + H * 0.1 * math.sin(u * math.pi) - H * 0.18 * u))
            else:
                u = (t - 0.75) / 0.25
                q = c + d * (Wd * 0.5) + Vector((0, 0, H * 0.72 - H * 0.57 * u))
            frame.append(q)
        _tube(out, frame, [0.02 * p.size] * len(frame), 6, wire, M_VINE)
        _tube(out, [frame[0], frame[-1]], [0.018 * p.size] * 2, 6, wire, M_VINE)
        for sidx in range(1, 7):                             # strings from the base bar up to the neck
            u = sidx / 7
            lo = frame[0].lerp(frame[-1], u)
            hi = frame[int(4 + u * 8)]
            _tube(out, [lo, hi], [0.004 * p.size] * 2, 3, string, M_BEAD)


def _pipes(p, rng, nz, out, pick):
    for k in range(int(p.meadow_count)):
        a = rng.uniform(0.0, TAU)
        c = Vector((math.cos(a), math.sin(a), 0.0)) * (p.meadow_spread * p.size * rng.random() * (1 if k else 0))
        d = Vector((math.cos(a + 1.6), math.sin(a + 1.6), 0.0))
        n = rng.randint(5, 8)
        r = 0.045 * p.size
        Hm = p.meadow_height * p.size * rng.uniform(0.75, 1.0)
        for i in range(n):                                   # a row of stuffed felt tubes, tallest in the middle
            q = c + d * ((i - (n - 1) * 0.5) * r * 1.9) + Vector((_jit(rng, r * 0.3), _jit(rng, r * 0.3), 0))
            h = Hm * (0.55 + 0.45 * math.sin(math.pi * (i + 0.5) / n)) * rng.uniform(0.9, 1.08)
            col = pick()
            prof = [q + Vector((0, 0, h * t)) for t in (0.0, 0.5, 1.0)]
            _tube(out, prof, [r, r * 1.04, r], 10, col, M_TUFT)
            _ball(out, q + Vector((0, 0, h + r * 0.15)), r * 0.85, Matrix.Identity(3), 0.15, nz, 30 + i + k * 9, 1,
                  to_rgb(p.color_c) * rng.uniform(0.9, 1.08), M_TUFT)
        e = d.cross(UP)
        for z in (0.25, 0.6):                                # twine ties wrapped round the bundle
            span = n * r * 1.9 * 0.5 + r * 0.3
            pts = [c + d * (span * math.cos(TAU * t / 16)) + e * (r * 1.25 * math.sin(TAU * t / 16)) + Vector((0, 0, Hm * z))
                   for t in range(17)]
            _tube(out, pts, [0.012 * p.size] * 17, 5, to_rgb(p.flower_color) * 0.9, M_VINE)


def _tiered(p, rng, nz, out, pick):
    fc, bc = to_rgb(p.flower_color), to_rgb(p.bead_color)
    blue = to_rgb(p.color_c)
    for k in range(int(p.meadow_count)):
        a = rng.uniform(0.0, TAU)
        c = Vector((math.cos(a), math.sin(a), 0.0)) * (p.meadow_spread * p.size * rng.random() * (1 if k else 0))
        H = p.meadow_height * p.size * rng.uniform(0.75, 1.0)
        _tube(out, [c, c + Vector((0, 0, H))], [0.014 * p.size, 0.01 * p.size], 5, to_rgb(p.stem_color), M_VINE)
        tiers = 4
        for t in range(tiers):
            z = H * (0.92 - 0.2 * t)
            n = 3 + t
            L = 0.07 * p.size * (1.0 + 0.25 * t)
            ph = rng.uniform(0.0, TAU)
            for i in range(n):
                aa = ph + TAU * i / n
                d = Vector((math.cos(aa), math.sin(aa), 0.0))
                top = c + Vector((0, 0, z)) + d * (L * 0.6)
                _tube(out, [c + Vector((0, 0, z + L * 0.2)), top], [0.005 * p.size] * 2, 3, to_rgb(p.stem_color), M_VINE)
                _tulip(out, top, Vector((0, 0, -1)) + d * 0.25, L, (blue if (i + t) % 2 else fc) * rng.uniform(0.92, 1.05))
                _bead(out, top - Vector((0, 0, L * 1.05)), L * 0.18, bc, nz, k * 50 + t * 9 + i)


def _clover(p, rng, nz, out, pick):
    verts, faces, uvs, vcols, mats = out
    R = p.meadow_spread * p.size + 0.2
    nleaf = int(p.meadow_count) * 10
    for k in range(nleaf):
        a = rng.uniform(0.0, TAU)
        rr = R * math.sqrt(rng.random())
        c = Vector((math.cos(a) * rr, math.sin(a) * rr, 0.0))
        z = 0.03 * p.size + 0.05 * p.size * (1.0 - rr / R) * rng.random()
        s_ = 0.07 * p.size * rng.uniform(0.85, 1.2)
        col = pick()
        ph = rng.uniform(0.0, TAU)
        lobes = 4 if rng.random() < 0.15 else 3
        for i in range(lobes):                                # rounded lobes: one wide, flat stuffed blob each
            aa = ph + TAU * i / lobes
            d = Vector((math.cos(aa), math.sin(aa), 0.0))
            rot = Matrix.Rotation(aa, 3, "Z") @ Matrix.Diagonal((1.0, 1.25, 0.32))
            _ball(out, c + d * (s_ * 0.72) + Vector((0, 0, z)), s_ * 0.5, rot, 0.04, nz, k * 7 + i, 1,
                  col * rng.uniform(0.94, 1.04), M_FROND)
    flowers = [to_rgb(p.bead_color), to_rgb(p.flower_color)]
    for k in range(int(p.meadow_count) * 3):
        a = rng.uniform(0.0, TAU)
        rr = R * 0.85 * math.sqrt(rng.random())
        c = Vector((math.cos(a) * rr, math.sin(a) * rr, 0.09 * p.size))
        _ball(out, c, 0.045 * p.size, Matrix.Identity(3), 0.25, nz, 200 + k, 1, flowers[k % 2], M_TUFT)


def _jit(rng, w):
    return rng.uniform(-w, w)



def generate(p):
    rng = random.Random(int(p.seed))
    nz = Noise(p.seed + 13)
    pal = (to_rgb(p.color_a), to_rgb(p.color_b), to_rgb(p.color_c))

    def pick():
        if rng.random() < p.accent:
            return pal[2] * rng.uniform(0.9, 1.08)
        return (pal[0] + (pal[1] - pal[0]) * rng.random()) * rng.uniform(0.92, 1.06)

    out = ([], [], [], [], [])
    {"FERN": _fern, "BUSH": _bush, "MOSS": _moss, "GRASS": _grass, "HANGING": _hanging, "REEDS": _reeds,
     "LILY": _lily, "PODS": _pods, "BELLS": _bells, "ROSETTE": _rosette, "SPIRALS": _spirals,
     "DRIFTWOOD": _driftwood, "SEAWEED": _seaweed, "HARPS": _harps, "PIPES": _pipes, "TIERED": _tiered,
     "CLOVER": _clover}[p.plant](p, rng, nz, out, pick)
    if p.plant == "GRASS" and p.blossoms > 0:
        _blossoms(p, rng, nz, out, pick)
    verts, faces, uvs, cols, mats = out
    V = np.array(verts, dtype=float)
    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(np.array(cols, dtype=float), 0.0, 1.0),
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(mats, dtype=np.int32),
        face_smooth=np.array([m_ != M_PAPER for m_ in mats], dtype=bool),     # paper keeps crisp creases
        materials=MATERIALS,
        stats=dict(verts=len(V), tris=int(sum(len(f) - 2 for f in faces))),
    )
