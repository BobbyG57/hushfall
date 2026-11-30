"""Rock / boulder generator.

Per piece (unit space, scaled to metres at the end):
  icosphere -> domain-warped lumps -> stretch -> Voronoi plates (flatten into
  facets, grooves between them) -> planar fracture cuts -> soften (Taubin
  smoothing, keeps volume) -> weathering -> strata layers -> pinch top
  -> flatten + sink the base
Pieces are then arranged (pile / stack / leaning shards) into one mesh.
Groove faces can go to their own material slot (glowing magma, stitch seams).
"""

import math
import random

import numpy as np

from .core import (P, MeshResult, Noise, icosphere, vertex_normals, tri_edges,
                   neighbor_average, box_uvs, to_rgb, np_smoothstep, TAU)

KIND = "ROCK"
LABEL = "Rock"
MATERIALS = ["PG_Rock", "PG_RockGroove", "PG_Moss", "PG_Snow", "PG_Bead", "PG_Shell", "PG_Petal"]

SHADING = (("AUTO", "Auto Sharp", "Smooth surfaces, crisp fracture edges"),
           ("SMOOTH", "Smooth", "Fully smooth shading (soft, felt-like)"),
           ("FLAT", "Flat", "Faceted low-poly look"))

ARRANGE = (("PILE", "Pile", "Big rock with smaller ones around its base"),
           ("STACK", "Stack", "Pieces stacked on top of each other (slabs)"),
           ("LEAN", "Leaning Shards", "Tall pieces leaning in toward the centre"),
           ("RING", "Stone Ring", "Pieces standing in a circle, like a ring of standing stones"))

RUNE_LAYOUT = (("COLUMN", "Column", "Glyphs stacked down the front (standing stones)"),
               ("GRID", "Grid", "Rows of glyphs on the front (short stones, tablets)"),
               ("BAND", "Band", "A ring of glyphs around the stone"),
               ("SCATTER", "Scatter", "A few glyphs scattered over the sides"))

PARAMS = [
    ("Shape", [
        P("detail", "Detail", "INT", 4, 1, 6, "Subdivision level (1 = 80 tris, 4 = 5k, 6 = 82k per piece)"),
        P("size", "Size", "FLOAT", 1.5, 0.05, 30.0, "Base diameter in metres"),
        P("length", "Length", "FLOAT", 1.25, 0.2, 4.0, "Stretch along X"),
        P("width", "Width", "FLOAT", 1.0, 0.2, 4.0, "Stretch along Y"),
        P("height", "Height", "FLOAT", 0.8, 0.1, 4.0, "Stretch along Z"),
        P("lumps", "Lumpiness", "FLOAT", 0.22, 0.0, 1.0, "Large-scale bulges"),
        P("lump_scale", "Lump Scale", "FLOAT", 1.1, 0.2, 5.0, "Frequency of the bulges"),
        P("warp", "Warp", "FLOAT", 0.35, 0.0, 1.5, "Twists the lumps so they look less blobby"),
        P("block", "Blockiness", "FLOAT", 0.0, 0.0, 1.0, "Rounded clay block instead of an egg (steps, cut stones)"),
        P("pinch_top", "Pinch Top", "FLOAT", 0.0, 0.0, 0.95, "Narrows the top into a ridge (wedge rocks)"),
        P("soften", "Soften", "INT", 3, 0, 12, "Rounds every edge like clay (smoothing passes)"),
    ]),
    ("Clay", [
        P("presses", "Thumb Presses", "INT", 7, 0, 40, "Flattish areas pressed in, like a thumb in clay"),
        P("press_size", "Press Size", "FLOAT", 0.75, 0.1, 1.2, "Radius of a press, relative to the rock"),
        P("press_depth", "Press Depth", "FLOAT", 0.09, 0.0, 0.5, "How deep each press goes, relative to the rock"),
        P("press_rim", "Press Rim", "FLOAT", 0.2, 0.0, 1.0, "Clay pushed up around each press"),
        P("press_top", "Presses On Top", "FLOAT", 0.0, 0.0, 1.0, "Share of presses forced onto the top (tread dents on steps)"),
    ]),
    ("Fractures", [
        P("cuts", "Cuts", "INT", 0, 0, 40, "Planar fracture faces (off by default: clay rocks use presses)"),
        P("cut_depth", "Cut Depth", "FLOAT", 0.3, 0.0, 0.7, "How much each cut shaves off"),
        P("cut_softness", "Edge Softness", "FLOAT", 0.6, 0.0, 1.0, "Rounds the fracture edges"),
        P("cut_upward", "Cut Bias Up", "FLOAT", 0.3, -1.0, 1.0, "Bias cuts toward the top (+) or sides (-)"),
    ]),
    ("Plates & Grooves", [
        P("plates", "Plates", "INT", 0, 0, 60, "Voronoi plates on the surface (0 = off)"),
        P("plate_flatten", "Plate Flatten", "FLOAT", 0.6, 0.0, 1.0, "Turn plates into flat facets"),
        P("pillow", "Pillow", "FLOAT", 0.02, 0.0, 0.2, "Plates bulge in the middle"),
        P("groove_depth", "Groove Depth", "FLOAT", 0.05, 0.0, 0.3, "Depth of the seams between plates"),
        P("groove_width", "Groove Width", "FLOAT", 0.07, 0.005, 0.4, "Width of the seams"),
        P("groove_material", "Groove Material", "BOOL", True,
          desc="Put seam faces on material slot 2 (glow, stitching, ...)"),
        P("groove_fuzz", "Crack Fuzz", "INT", 0, 0, 40, "Tufts of felt fuzz caught in the seams (cooling lava look)"),
        P("fuzz_color", "Fuzz Colour", "COLOR", "#e8742a"),
        P("groove_glow", "Preview Glow", "FLOAT", 0.0, 0.0, 1.0,
          "Blender preview only: seams glow in the groove colour"),
    ]),
    ("Surface", [
        P("roughness", "Roughness", "FLOAT", 0.03, 0.0, 0.3, "Weathering bumps"),
        P("rough_scale", "Rough Scale", "FLOAT", 6.5, 0.5, 30.0, "Size of the weathering bumps"),
        P("craggy", "Cragginess", "FLOAT", 0.45, 0.0, 1.0, "Crack lines vs. soft bumps"),
        P("strata", "Strata", "FLOAT", 0.0, 0.0, 0.3, "Stacked layer grooves"),
        P("strata_count", "Strata Bands", "FLOAT", 7.0, 1.0, 40.0, "Number of layers over the height"),
        P("strata_tilt", "Strata Tilt", "FLOAT", 0.2, 0.0, 1.5, "Tilt of the layers"),
        P("strata_warp", "Strata Warp", "FLOAT", 0.35, 0.0, 2.0, "Wavy, swirling layers"),
    ]),
    ("Runes", [
        P("runes", "Glyphs", "INT", 0, 0, 24, "Rune glyphs carved into the clay and glowing (0 = off)"),
        P("rune_layout", "Layout", "ENUM", "COLUMN", items=RUNE_LAYOUT),
        P("rune_set", "Glyphs", "ENUM", "FUTHARK", items=(("FUTHARK", "Runes", "Straight-stroke runes"),
                                                         ("SPIRAL", "Spirals", "The old stones' spiral mark"))),
        P("rune_faces", "Faces", "INT", 1, 1, 2, "Column: front only, or front and back"),
        P("rune_size", "Glyph Size", "FLOAT", 0.14, 0.03, 0.5, "Glyph height, relative to the stone's height"),
        P("rune_height", "Rune Height", "FLOAT", 0.55, 0.1, 0.9, "Centre of the runes, 0 = base, 1 = top"),
        P("rune_width", "Stroke Width", "FLOAT", 0.13, 0.04, 0.3, "Groove width, relative to the glyph"),
        P("rune_depth", "Carve Depth", "FLOAT", 0.02, 0.0, 0.1, "Relative to the rock size"),
        P("rune_detail", "Carve Detail", "INT", 1, 0, 3, "Extra triangles along the strokes so the grooves stay round"),
        P("rune_color", "Rune Colour", "COLOR", "#9fd8ff"),
        P("rune_glow", "Rune Glow", "FLOAT", 1.0, 0.0, 1.0, "Glow mask strength (exported as COLOR_1)"),
    ]),
    ("Ivy & Flowers", [
        P("ivy", "Yarn Ivy", "INT", 0, 0, 20, "Yarn ivy strands trailing down from the top, with felt leaves"),
        P("foot_flowers", "Foot Flowers", "INT", 0, 0, 30, "Felt flowers in moss tufts round the foot"),
        P("ivy_color", "Ivy Colour", "COLOR", "#6fa860"),
        P("flower_color", "Flower Colour", "COLOR", "#f4ecd8"),
        P("flower_color_b", "Flower Colour B", "COLOR", "#e8b84a"),
    ]),
    ("Shells & Pearls", [
        P("shells", "Shells", "INT", 0, 0, 30, "Little clay shells on the lower sides and at the foot (own material)"),
        P("shell_size", "Shell Size", "FLOAT", 0.09, 0.02, 0.5, "Metres"),
        P("pearls", "Pearls", "INT", 0, 0, 60, "Pearl beads pressed into the clay and the moss (own material)"),
        P("pearl_size", "Pearl Size", "FLOAT", 0.03, 0.005, 0.2, "Radius (m)"),
        P("shell_color", "Shell Colour", "COLOR", "#e6ddcc"),
        P("pearl_color", "Pearl Colour", "COLOR", "#f2efe4"),
        P("pearl_color_b", "Pearl Colour B", "COLOR", "#e8d88a"),
    ]),
    ("Pieces", [
        P("pieces", "Pieces", "INT", 1, 1, 16, "Rocks in this asset"),
        P("arrangement", "Arrangement", "ENUM", "PILE", items=ARRANGE),
        P("piece_min", "Smallest Piece", "FLOAT", 0.3, 0.05, 1.0, "Size of the smallest piece, relative"),
        P("stack_taper", "Stack Taper", "FLOAT", 0.0, 0.0, 0.3, "Stack: each slab smaller than the one below"),
        P("piece_spread", "Spread", "FLOAT", 1.0, 0.2, 3.0, "How far pieces sit from each other"),
    ]),
    ("Ground", [
        P("flatten", "Flatten Base", "FLOAT", 0.55, 0.0, 1.0, "Flat underside so it sits on terrain"),
        P("sink", "Sink", "FLOAT", 0.08, 0.0, 0.6, "Fraction of height below the origin"),
    ]),
    ("Shading", [
        P("shading", "Shading", "ENUM", "SMOOTH", items=SHADING),
        P("sharp_angle", "Sharp Angle", "FLOAT", 38.0, 5.0, 90.0, "Auto Sharp: edges sharper than this"),
    ]),
    ("Color", [
        P("color_a", "Stone A", "COLOR", "#85817a"),
        P("color_b", "Stone B", "COLOR", "#5e5b56"),
        P("mottle", "Mottle", "FLOAT", 0.6, 0.0, 1.0, "Blotchy mix of the two stone colours"),
        P("patch_color", "Patch Colour", "COLOR", "#7a3b2a"),
        P("patchwork", "Patchwork", "FLOAT", 0.0, 0.0, 1.0, "Share of plates in the patch colour"),
        P("groove_color", "Groove Colour", "COLOR", "#2a2826"),
        P("crevice", "Crevice Dark", "FLOAT", 0.3, 0.0, 1.0, "Darken concave areas"),
        P("edge_wear", "Edge Wear", "FLOAT", 0.4, 0.0, 1.0, "Lighten convex edges"),
        P("ground_ao", "Ground Shade", "FLOAT", 0.5, 0.0, 1.0, "Darken near the ground"),
        P("moss", "Moss", "FLOAT", 0.0, 0.0, 1.0, "Moss on upward faces"),
        P("moss_spread", "Moss Spread", "FLOAT", 0.45, 0.0, 1.0, "How far moss creeps down the sides"),
        P("moss_color", "Moss Colour", "COLOR", "#3d5424"),
        P("lichen", "Lichen", "FLOAT", 0.0, 0.0, 1.0, "Pale lichen spots"),
        P("lichen_color", "Lichen Colour", "COLOR", "#b3ae82"),
        P("moss_cap", "Moss Cap", "FLOAT", 0.0, 0.0, 1.0, "Thick moss blanket draped over the top (own material)"),
        P("cap_thickness", "Cap Thickness", "FLOAT", 0.035, 0.005, 0.15, "Relative to the rock size"),
        P("cap_drips", "Cap Drips", "FLOAT", 0.5, 0.0, 1.0, "Jagged drips hanging down the sides"),
        P("cap_kind", "Cap Material", "ENUM", "MOSS", items=(("MOSS", "Moss", "Felt moss"),
                                                            ("SNOW", "Snow", "White felt snow (own material)"))),
        P("cap_mode", "Cap Covers", "ENUM", "TOP", items=(("TOP", "Top", "Blanket over the top"),
                                                          ("ENDS", "Ends", "Both ends along X (snowy stair edges)"),
                                                          ("SIDE", "One Side", "The +X end only (moss along a stepping stone's edge)"))),
        P("snow_color", "Snow Colour", "COLOR", "#e9eef5"),
    ]),
]

PRESETS = {
    "Boulder": {},
    "Chunky Clay Boulder": dict(presses=11, press_size=0.6, press_depth=0.1, cuts=3, size=2.0),
    "Huge Angular Boulder": dict(size=3.2, length=1.15, width=1.05, height=0.9, cuts=9,
                                 cut_depth=0.32, cut_softness=0.45, soften=3, strata=0.06,
                                 strata_count=5, strata_tilt=0.15, strata_warp=0.5,
                                 shading="SMOOTH", color_a="#4a4846", color_b="#2f2e2d"),
    "Lumpy Boulder": dict(size=2.0, lumps=0.35, lump_scale=1.1, warp=0.5, cuts=0, soften=3,
                          strata=0.08, strata_count=6, strata_tilt=0.3, strata_warp=0.7,
                          roughness=0.015, shading="SMOOTH", color_a="#5a5753", color_b="#2f2e2c"),
    "Magma Rock": dict(size=1.4, length=1.05, width=1.0, height=0.95, lumps=0.1, cuts=0,
                       plates=12, plate_flatten=0.85, pillow=0.03, groove_depth=0.08,
                       groove_width=0.09, soften=2, roughness=0.01, shading="SMOOTH",
                       color_a="#2b2522", color_b="#4a2a1e", groove_color="#ff7a1a",
                       groove_glow=1.0, crevice=0.3),
    "Patchwork Boulder": dict(size=1.6, plates=9, plate_flatten=0.35, pillow=0.015,
                              groove_depth=0.015, groove_width=0.025, soften=2,
                              cut_softness=0.4, shading="SMOOTH", patchwork=0.35,
                              color_a="#6b6a68", color_b="#55534f", patch_color="#7a3b2a",
                              groove_color="#3a332c"),
    "Jagged Ridge": dict(size=1.6, length=1.7, width=1.0, height=1.35, pinch_top=0.85, cuts=7,
                         cut_depth=0.25, cut_upward=-0.3, soften=3, plates=6, plate_flatten=0.3,
                         groove_depth=0.012, groove_width=0.03, patchwork=0.3),
    "Slab Stack": dict(pieces=4, arrangement="STACK", size=1.6, length=1.5, width=1.1, height=0.32,
                       cuts=6, cut_depth=0.2, cut_upward=-0.6, cut_softness=0.4, soften=2,
                       lumps=0.12, flatten=0.8, sink=0.04, shading="SMOOTH",
                       color_a="#5d564e", color_b="#3e3a35"),
    "Shard Pile": dict(pieces=8, arrangement="LEAN", size=1.2, length=1.0, width=0.22, height=1.2,
                       cuts=8, cut_depth=0.28, cut_softness=0.6, cut_upward=-0.8, soften=3,
                       lumps=0.1, warp=0.2, strata=0.02, strata_count=4, piece_min=0.55,
                       detail=3,
                       color_a="#4b4640", color_b="#2e2b27"),
    "Rock Cluster": dict(pieces=5, arrangement="PILE", size=1.6, cuts=8, cut_softness=0.35,
                         soften=2, piece_min=0.2, detail=4, color_a="#8a7e6a", color_b="#6b604f"),
    "Mossy Boulder": dict(moss=0.35, moss_cap=0.45, moss_spread=0.55, lichen=0.35, lumps=0.35, cuts=6,
                          cut_softness=0.45, soften=2, color_a="#7b786f", color_b="#56544e"),
    "Standing Stone": dict(length=0.75, width=0.55, height=2.6, cuts=10, cut_depth=0.18,
                           cut_upward=-0.4, lumps=0.2, flatten=0.3, sink=0.12, lichen=0.45,
                           moss=0.2, size=1.2),
    "Crag": dict(length=1.1, width=1.0, height=1.6, cuts=18, cut_depth=0.3, cut_softness=0.6,
                 craggy=0.3, roughness=0.035, rough_scale=3.0, warp=0.7, cut_upward=-0.2,
                 size=2.2, detail=5, soften=3, presses=12, press_size=0.5),
    "Pebble": dict(size=0.25, cuts=2, cut_depth=0.1, cut_softness=0.8, lumps=0.15,
                   roughness=0.015, height=0.55, detail=3, shading="SMOOTH",
                   color_a="#8d8a84", color_b="#6a6762", edge_wear=0.2),
    "Low-Poly Stylized": dict(detail=2, soften=0, shading="FLAT", cuts=7, cut_depth=0.25, cut_softness=0.0, presses=0,
                              roughness=0.0, lumps=0.2, color_a="#8f8a83",
                              color_b="#6f6b66", mottle=0.3, crevice=0.4, edge_wear=0.5),
    "Gloam Boulder": dict(color_a="#3a3456", color_b="#25213a", moss=0.2, moss_cap=0.45, moss_color="#5a3f8a",
                          lichen=0.25, lichen_color="#8fe8f0"),
    "Rune Stone": dict(length=0.8, width=0.55, height=2.4, size=1.2, block=0.45, lumps=0.12, warp=0.3,
                       presses=9, press_size=0.45, press_depth=0.08, cuts=0, pinch_top=0.12, flatten=0.5, sink=0.06,
                       runes=6, rune_layout="COLUMN", rune_size=0.085, rune_height=0.52, rune_width=0.095, lichen=0.15,
                       color_a="#7d7c78", color_b="#5c5b58", rune_color="#9fd8ff"),
    "Rune Boulder": dict(size=1.8, height=0.85, lumps=0.2, presses=9, press_size=0.6, press_depth=0.11, cuts=0,
                         runes=22, rune_layout="BAND", rune_size=0.16, rune_height=0.5, rune_width=0.1, lichen=0.15,
                         rune_color="#9fd8ff"),
    "Storm Rune Stone": dict(length=0.8, width=0.55, height=2.4, size=1.2, block=0.45, lumps=0.12, warp=0.3,
                             presses=9, press_size=0.45, press_depth=0.08, cuts=0, pinch_top=0.12, flatten=0.5,
                             sink=0.06, runes=6, rune_layout="COLUMN", rune_size=0.085, rune_height=0.5,
                             rune_width=0.095, moss_cap=0.24, cap_kind="SNOW", cap_thickness=0.07, cap_drips=0.7,
                             color_a="#6e7889", color_b="#566070", rune_color="#a8dcff"),
    "Storm Rune Tablet": dict(length=0.9, width=0.6, height=1.0, size=1.1, block=0.5, lumps=0.1, warp=0.3,
                              presses=7, press_size=0.45, press_depth=0.08, cuts=0, flatten=0.6, sink=0.05,
                              runes=9, rune_layout="GRID", rune_size=0.15, rune_height=0.52, rune_width=0.1,
                              moss_cap=0.3, cap_kind="SNOW", cap_thickness=0.08, cap_drips=0.7,
                              color_a="#6e7889", color_b="#566070", rune_color="#a8dcff"),
    "Storm Rune Boulder": dict(size=1.8, height=0.85, lumps=0.2, presses=9, press_size=0.6, press_depth=0.11,
                               cuts=0, runes=22, rune_layout="BAND", rune_size=0.16, rune_height=0.47,
                               rune_width=0.1, moss_cap=0.3, cap_kind="SNOW", cap_thickness=0.07, cap_drips=0.6,
                               color_a="#6e7889", color_b="#566070", rune_color="#a8dcff"),
    "Stair Step": dict(size=2.2, length=1.0, width=0.55, height=0.28, detail=3, block=0.6, lumps=0.06, warp=0.2,
                       presses=2, press_top=1.0, press_size=0.45, press_depth=0.08, cuts=0, soften=2, flatten=0.9,
                       sink=0.0, roughness=0.012,
                       color_a="#86827b", color_b="#64605a", edge_wear=0.5),
    "Storm Stair Step": dict(size=2.2, length=1.0, width=0.55, height=0.28, detail=3, block=0.6, lumps=0.06, warp=0.2,
                       presses=2, press_top=1.0, press_size=0.45, press_depth=0.08, cuts=0, soften=2, flatten=0.9,
                       sink=0.0, roughness=0.012,
                       lichen=0.15, lichen_color="#c4d4dc", color_a="#6e7889", color_b="#566070", edge_wear=0.55),
    "Snowy Stair Step": dict(size=2.2, length=1.0, width=0.55, height=0.28, detail=4, block=0.6, lumps=0.06, warp=0.2,
                       presses=2, press_top=1.0, press_size=0.45, press_depth=0.08, cuts=0, soften=2, flatten=0.9,
                       sink=0.0, roughness=0.012, lichen=0.15, lichen_color="#c4d4dc", moss_cap=0.45, cap_mode="ENDS",
                       cap_kind="SNOW", cap_thickness=0.06, cap_drips=0.8, color_a="#6e7889", color_b="#566070",
                       edge_wear=0.55),
    "Mossy Stair Step": dict(size=2.2, length=1.0, width=0.55, height=0.28, detail=3, block=0.6, lumps=0.06, warp=0.2,
                       presses=2, press_top=1.0, press_size=0.45, press_depth=0.08, cuts=0, soften=2, flatten=0.9,
                       sink=0.0, roughness=0.012,
                       moss=0.4, moss_spread=0.3, color_a="#7d7a72", color_b="#5c5952"),
    "Snowy Boulder": dict(size=2.0, height=0.85, lumps=0.2, presses=9, press_size=0.6, press_depth=0.12, cuts=0,
                          moss_cap=0.38, cap_kind="SNOW", cap_thickness=0.075, cap_drips=0.9, lichen=0.2,
                          lichen_color="#c4d4dc", color_a="#6e7889", color_b="#566070"),
    "Storm Slab Stack": dict(pieces=4, arrangement="STACK", stack_taper=0.16, size=1.6, length=1.4, width=1.0,
                             height=0.26, block=0.55, lumps=0.08, presses=4, press_top=0.8, press_size=0.4, cuts=0,
                             soften=2, flatten=0.8, sink=0.04, moss_cap=0.2, cap_kind="SNOW", cap_thickness=0.06,
                             cap_drips=0.6, lichen=0.15, lichen_color="#c4d4dc", color_a="#6e7889",
                             color_b="#566070"),
    "Storm Pebbles": dict(pieces=3, arrangement="PILE", size=0.55, piece_min=0.75, piece_spread=0.7, height=0.75,
                          lumps=0.2, presses=5, press_size=0.6, press_depth=0.12, cuts=0, detail=3,
                          color_a="#6e7889", color_b="#566070"),
    "Shoreline Rocks": dict(pieces=5, arrangement="PILE", size=1.3, height=0.8, lumps=0.25, presses=8, press_size=0.6,
                            press_depth=0.11, cuts=0, piece_min=0.25, piece_spread=0.85, moss_cap=0.14, cap_drips=0.3,
                            cap_thickness=0.03, moss_color="#7a9e7c", shells=4, pearls=6, shell_size=0.16, pearl_size=0.04,
                            color_a="#8aa89f", color_b="#7a978f", mottle=0.4),
    "Lake Overgrown Stone": dict(size=1.5, height=0.95, lumps=0.25, presses=8, press_size=0.6, press_depth=0.1, cuts=0,
                                 moss_cap=0.62, cap_drips=0.7, cap_thickness=0.06, moss_color="#5fae9e",
                                 shells=5, pearls=14, shell_size=0.17, pearl_size=0.045, color_a="#8aa89f",
                                 color_b="#7a978f"),
    "Stepping Stone": dict(size=1.1, length=1.15, width=0.95, height=0.24, block=0.35, lumps=0.1, presses=3,
                           press_top=1.0, press_size=0.5, press_depth=0.1, cuts=0, flatten=0.9, sink=0.05, detail=3,
                           moss_cap=0.6, cap_mode="SIDE", cap_drips=0.5, cap_thickness=0.045, moss_color="#7a9e7c",
                           color_a="#8aa89f", color_b="#7a978f"),
    "Lake Pillar Stone": dict(size=1.0, length=1.0, width=0.9, height=1.8, block=0.22, lumps=0.12, presses=6,
                              press_top=0.4, press_size=0.5, press_depth=0.1, cuts=0, flatten=0.6, sink=0.1,
                              moss_cap=0.12, cap_drips=0.4, cap_thickness=0.035, moss_color="#7a9e7c", pearls=3,
                              pearl_size=0.04, color_a="#8aa89f", color_b="#7a978f"),
    "Old Standing Stone": dict(length=0.7, width=0.5, height=2.0, size=1.0, block=0.35, lumps=0.15, presses=8,
                               press_size=0.5, cuts=0, flatten=0.5, sink=0.06, runes=1, rune_set="SPIRAL",
                               rune_layout="COLUMN", rune_size=0.22, rune_height=0.62, rune_width=0.12, rune_glow=0.0,
                               rune_color="#5c5a56", ivy=3, foot_flowers=5, color_a="#8f8a84", color_b="#77736d"),
    "Standing Stone Ring": dict(pieces=5, arrangement="RING", piece_spread=1.6, length=0.7, width=0.5, height=1.9,
                                size=0.9, block=0.35, lumps=0.15, presses=6, press_size=0.5, cuts=0, flatten=0.5,
                                sink=0.06, detail=3, runes=1, rune_set="SPIRAL", rune_layout="COLUMN", rune_size=0.22,
                                rune_height=0.62, rune_width=0.13, rune_glow=0.0, rune_color="#5c5a56", rune_detail=1,
                                ivy=4, foot_flowers=10, color_a="#8f8a84", color_b="#77736d"),
    "Spiral Boulder Pile": dict(pieces=7, arrangement="PILE", size=1.3, height=0.8, lumps=0.25, presses=8,
                                press_size=0.6, cuts=0, piece_min=0.35, runes=2, rune_set="SPIRAL",
                                rune_layout="SCATTER", rune_size=0.22, rune_width=0.13, rune_glow=0.0,
                                rune_color="#5c5a56", moss_cap=0.2, moss_color="#6fa860", cap_thickness=0.04,
                                foot_flowers=6, color_a="#8f8a84", color_b="#77736d"),
    "Earthy Dirt Path": dict(size=2.0, length=0.55, width=1.0, height=0.07, block=0.55, lumps=0.05, warp=0.2, presses=7,
                             press_top=1.0, press_size=0.18, press_depth=0.05, cuts=0, soften=2, flatten=1.0, sink=0.02,
                             detail=4, moss_cap=0.55, cap_mode="ENDS", cap_drips=0.3, cap_thickness=0.03,
                             moss_color="#6fa860", color_a="#8a7a68", color_b="#76685a", edge_wear=0.3),
    "Volcanic Boulder": dict(size=1.6, height=0.9, lumps=0.15, presses=6, press_size=0.5, cuts=0, plates=9,
                             plate_flatten=0.55, pillow=0.05, groove_depth=0.06, groove_width=0.08, soften=2,
                             groove_color="#ff7a2a", groove_glow=1.0, groove_fuzz=8, fuzz_color="#e8742a",
                             color_a="#3a3432", color_b="#2a2624", crevice=0.35),
    "Obsidian Chunk": dict(size=0.9, height=0.8, lumps=0.1, presses=0, cuts=9, cut_depth=0.28, cut_softness=0.0,
                           soften=0, shading="FLAT", roughness=0.0, color_a="#18161c", color_b="#26222c", mottle=0.2,
                           edge_wear=0.9, crevice=0.2),
    "Sulphur Mound": dict(size=1.6, height=0.75, lumps=0.25, presses=8, press_size=0.55, cuts=0, moss_cap=0.55,
                          cap_drips=0.6, cap_thickness=0.04, moss_color="#e8d040", pearls=10, pearl_size=0.035,
                          pearl_color="#f0e060", pearl_color_b="#e8a030", color_a="#3a3432", color_b="#2e2a28"),
    "Cinder Path": dict(size=2.0, length=0.55, width=1.0, height=0.07, block=0.55, lumps=0.08, warp=0.2, presses=9,
                        press_top=1.0, press_size=0.18, press_depth=0.05, cuts=0, soften=2, flatten=1.0, sink=0.02,
                        detail=4, moss_cap=0.35, cap_mode="ENDS", cap_drips=0.4, cap_thickness=0.03,
                        moss_color="#c8642a", pearls=24, pearl_size=0.025, pearl_color="#2a2624",
                        pearl_color_b="#e0682a", color_a="#3e3632", color_b="#2e2826", edge_wear=0.25),
    "Crater Rim Stones": dict(pieces=6, arrangement="PILE", size=0.9, length=1.2, width=0.9, height=0.22, block=0.3,
                              piece_min=0.6, piece_spread=0.85, lumps=0.1, presses=3, press_top=1.0, cuts=0,
                              flatten=0.9, sink=0.03, detail=3, color_a="#6a625c", color_b="#4a4440"),
}


def _fib_sphere(n, rng):
    """Roughly even points on a sphere, jittered."""
    pts = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        z = 1.0 - 2.0 * (i + 0.5) / n + rng.uniform(-0.6, 0.6) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        a = i * ga + rng.uniform(-0.5, 0.5)
        pts.append((r * math.cos(a), r * math.sin(a), z))
    return np.array(pts)


def _taubin(pts, edges, n, iters):
    for _ in range(iters):
        pts = pts + 0.55 * (neighbor_average(pts, edges, n) - pts)
        pts = pts - 0.58 * (neighbor_average(pts, edges, n) - pts)
    return pts


# Runes drawn as polylines in a 1-tall box (x about -0.3..0.3, y -0.5..0.5): an Elder-Futhark-like
# alphabet of straight strokes (what a rounded tool presses easily into clay) plus Hushfall's eye rune.
_V = ((0.0, -0.5), (0.0, 0.5))
RUNES = {
    "fehu": [_V, ((0, .1), (.24, .38)), ((0, -.15), (.24, .13))],
    "uruz": [((-.2, -.5), (-.2, .5), (.2, .2), (.2, -.5))],
    "thurisaz": [_V, ((0, .25), (.22, 0), (0, -.25))],
    "ansuz": [_V, ((0, .5), (.22, .27)), ((0, .22), (.22, -.01))],
    "raido": [_V, ((0, .5), (.22, .3), (0, .1), (.22, -.5))],
    "kaunan": [((.18, .3), (-.12, .05), (.18, -.2))],
    "gebo": [((-.24, .5), (.24, -.5)), ((.24, .5), (-.24, -.5))],
    "wunjo": [_V, ((0, .5), (.22, .3), (0, .1))],
    "hagalaz": [((-.2, -.5), (-.2, .5)), ((.2, -.5), (.2, .5)), ((-.2, .18), (.2, -.08))],
    "naudiz": [_V, ((-.18, .2), (.18, -.08))],
    "isaz": [_V],
    "jera": [((-.04, .42), (-.24, .2), (-.04, -.02)), ((.04, .02), (.24, -.2), (.04, -.42))],
    "eihwaz": [_V, ((0, .5), (.2, .3)), ((0, -.5), (-.2, -.3))],
    "algiz": [_V, ((0, .08), (-.24, .44)), ((0, .08), (.24, .44))],
    "sowilo": [((-.18, .45), (.16, .14), (-.16, -.14), (.18, -.45))],
    "tiwaz": [_V, ((-.24, .24), (0, .5), (.24, .24))],
    "berkanan": [_V, ((0, .5), (.22, .27), (0, .03), (.22, -.22), (0, -.47))],
    "ehwaz": [((-.2, -.5), (-.2, .5), (0, .22), (.2, .5), (.2, -.5))],
    "mannaz": [((-.2, -.5), (-.2, .5), (.2, .05)), ((.2, -.5), (.2, .5), (-.2, .05))],
    "laguz": [_V, ((0, .5), (.22, .26))],
    "ingwaz": [((0, .3), (.2, 0), (0, -.3), (-.2, 0), (0, .3))],
    "dagaz": [((-.24, .5), (-.24, -.5), (.24, .5), (.24, -.5), (-.24, .5))],
    "othala": [((-.24, -.5), (.2, .05), (0, .38), (-.2, .05), (.24, -.5))],
    "eye": "eye",
}
_SPIRAL = [[(0.38 * u * math.cos(u * 2.3 * TAU), 0.38 * u * math.sin(u * 2.3 * TAU)) for u in
            [i / 28 for i in range(3, 29)]]]


def _glyph(rng, rune_set="FUTHARK"):
    """One rune as an array of stroke segments (S, 2, 2) in the 1-tall box."""
    name = "spiral" if rune_set == "SPIRAL" else rng.choice(tuple(RUNES))
    if name == "spiral":
        polys = _SPIRAL
    elif name == "eye":
        c, r = (0, .1), .22
        ring = [(c[0] + r * math.cos(TAU * k / 12), c[1] + r * math.sin(TAU * k / 12)) for k in range(13)]
        polys = [ring, [(0, c[1] - r), (0, -.5)]]
    else:
        polys = RUNES[name]
    S = [(pl[i], pl[i + 1]) for pl in polys for i in range(len(pl) - 1)]
    a = np.array(S, dtype=float)
    jit = np.array([[rng.uniform(-.025, .025), rng.uniform(-.025, .025)] for _ in range(a.size // 2)]).reshape(a.shape)
    return a + jit


def _rune_layout(p, rng, st):
    """Glyph placements: list of (phi, v, arc_scale, rot, segs in stretched units)."""
    n = int(p.runes)
    if n <= 0:
        return []
    zspan = 2.0 * st[2]
    gh = p.rune_size * zspan
    vc = (2.0 * p.rune_height - 1.0) * st[2]
    out = []

    def arc(phi):
        return math.sqrt((st[0] * math.cos(phi)) ** 2 + (st[1] * math.sin(phi)) ** 2)

    def add(phi, v, rot, h):
        out.append((phi, v, arc(phi), rot, _glyph(rng, p.rune_set) * h))

    if p.rune_layout == "COLUMN":
        faces = [0.0, math.pi][:int(p.rune_faces)]
        for fi, phi in enumerate(faces):
            k = n // len(faces) + (1 if fi < n % len(faces) else 0)
            if k == 0:
                continue
            h = min(gh, 1.6 * st[2] / (k * 1.2))
            top = min(vc + k * 1.2 * h * 0.5, 0.82 * st[2])
            for j in range(k):
                add(phi + rng.uniform(-0.03, 0.03), top - (j + 0.5) * 1.2 * h, rng.uniform(-0.05, 0.05), h)
    elif p.rune_layout == "GRID":
        cols = max(1, int(math.ceil(math.sqrt(n))))
        rows = int(math.ceil(n / cols))
        h = min(gh, 1.5 * st[2] / (rows * 1.2), 2.0 * st[0] / (cols * 0.85))
        dphi = 0.8 * h / max(st[0], 1e-6)
        top = min(vc + rows * 1.2 * h * 0.5, 0.8 * st[2])
        for j in range(n):
            r_, c_ = divmod(j, cols)
            phi = (c_ - (cols - 1) * 0.5) * dphi
            add(phi + rng.uniform(-0.02, 0.02), top - (r_ + 0.5) * 1.2 * h, rng.uniform(-0.05, 0.05), h)
    elif p.rune_layout == "BAND":
        ph0 = rng.uniform(-0.2, 0.2)
        for j in range(n):
            phi = ph0 + TAU * j / n
            add(phi, vc + rng.uniform(-0.05, 0.05) * gh, rng.uniform(-0.08, 0.08), gh)
    else:  # SCATTER
        placed = []
        for j in range(n):
            for _try in range(30):
                phi = rng.uniform(-math.pi, math.pi)
                v = rng.uniform(-0.45, 0.7) * st[2]
                ok = all(((phi - q + math.pi) % TAU - math.pi) ** 2 * arc(phi) ** 2 * 0.6 + (v - w) ** 2 > (1.25 * gh) ** 2
                         for q, w in placed)
                if ok:
                    break
            placed.append((phi, v))
            add(phi, v, rng.uniform(-0.45, 0.45), gh * rng.uniform(0.8, 1.15))
    return out


def _rune_dist(u, glyphs, st):
    """Distance (stretched units) from unit-sphere points u to the nearest rune stroke."""
    d = np.full(len(u), np.inf)
    if not glyphs or len(u) == 0:
        return d
    phi = np.arctan2(u[:, 0], -u[:, 1])
    ring = np.sqrt(np.clip(1.0 - u[:, 2] ** 2, 0.0, 1.0))
    V = u[:, 2] * st[2]
    for phk, vk, rk, rot, segs in glyphs:
        dphi = (phi - phk + math.pi) % TAU - math.pi
        m = np.abs(dphi) < 1.3
        if not m.any():
            continue
        lu = dphi[m] * ring[m] * rk
        lv = V[m] - vk
        c, s = math.cos(rot), math.sin(rot)
        P2 = np.stack([c * lu + s * lv, -s * lu + c * lv], axis=1)
        A, B = segs[:, 0], segs[:, 1]
        ab = B - A
        t = ((P2[:, None, :] - A[None]) * ab[None]).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-12)[None]
        t = np.clip(t, 0.0, 1.0)
        q = A[None] + t[..., None] * ab[None]
        dk = np.linalg.norm(P2[:, None, :] - q, axis=-1).min(axis=1)
        d[m] = np.minimum(d[m], dk)
    return d


def _refine_near(verts, tris, st, dist_fn, reach, target, iters):
    """Split long edges near the rune strokes (keeps a conforming mesh, new verts on the sphere)."""
    st = np.asarray(st, dtype=float)
    for _ in range(iters):
        T = len(tris)
        es = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
        ue, inv = np.unique(es, axis=0, return_inverse=True)
        inv = np.asarray(inv).reshape(-1)
        a, b = verts[ue[:, 0]], verts[ue[:, 1]]
        L = np.linalg.norm((a - b) * st[None, :], axis=1)
        mid = a + b
        mid /= np.linalg.norm(mid, axis=1, keepdims=True)
        cand = np.flatnonzero(L > target)
        if len(cand) == 0:
            break
        near = dist_fn(mid[cand]) < reach + 0.5 * L[cand]
        if not near.any():
            break
        split = np.zeros(len(ue), dtype=bool)
        split[cand[near]] = True
        mid_idx = np.full(len(ue), -1, dtype=np.int64)
        mid_idx[split] = len(verts) + np.arange(int(split.sum()))
        verts = np.concatenate([verts, mid[split]])
        mm = mid_idx[inv.reshape(3, T).T]
        new = []
        for (va, vb, vc), (m0, m1, m2) in zip(tris.tolist(), mm.tolist()):
            k = (m0 >= 0) + (m1 >= 0) + (m2 >= 0)
            if k == 0:
                new.append((va, vb, vc))
            elif k == 3:
                new += [(va, m0, m2), (m0, vb, m1), (m2, m1, vc), (m0, m1, m2)]
            elif k == 1:
                if m0 >= 0:
                    new += [(va, m0, vc), (m0, vb, vc)]
                elif m1 >= 0:
                    new += [(va, vb, m1), (va, m1, vc)]
                else:
                    new += [(va, vb, m2), (m2, vb, vc)]
            else:
                if m2 < 0:
                    new += [(m0, vb, m1), (va, m0, m1), (va, m1, vc)]
                elif m0 < 0:
                    new += [(m2, m1, vc), (va, vb, m1), (va, m1, m2)]
                else:
                    new += [(va, m0, m2), (m0, vb, vc), (m0, vc, m2)]
        tris = np.array(new, dtype=np.int64)
    return verts, tris


def _shell_frame(nn):
    t1 = np.cross(nn, [0.0, 0.0, 1.0]) if abs(nn[2]) < 0.9 else np.cross(nn, [1.0, 0.0, 0.0])
    t1 = t1 / np.linalg.norm(t1)
    return t1, np.cross(nn, t1)


def _shell_spiral(c, nn, size, rng):
    """Little clay snail shell: a tapering tube wound into a low cone, lying on its side."""
    t1, t2 = _shell_frame(nn)
    rot = rng.uniform(0.0, TAU)
    t1, t2 = t1 * math.cos(rot) + t2 * math.sin(rot), -t1 * math.sin(rot) + t2 * math.cos(rot)
    turns, n, m = 2.2, 26, 6
    vs, fs = [], []
    for i in range(n + 1):
        u = i / n
        th = u * turns * TAU
        R = size * 0.42 * (1.0 - 0.8 * u)
        r = size * 0.24 * (1.0 - 0.8 * u) + 0.002
        ctr = c + t1 * (R * math.cos(th)) + t2 * (R * math.sin(th)) + nn * (size * 0.2 + u * size * 0.35)
        rad = t1 * math.cos(th) + t2 * math.sin(th)
        for j in range(m):
            a = TAU * j / m
            vs.append(tuple(ctr + (rad * math.cos(a) + nn * math.sin(a)) * r))
    for i in range(n):
        for j in range(m):
            j2 = (j + 1) % m
            fs.append((i * m + j, i * m + j2, (i + 1) * m + j2))
            fs.append((i * m + j, (i + 1) * m + j2, (i + 1) * m + j))
    return vs, fs


def _shell_scallop(c, nn, size, rng):
    """Little clay scallop shell: a ribbed fan, slightly domed, lying flat on the surface."""
    t1, t2 = _shell_frame(nn)
    rot = rng.uniform(0.0, TAU)
    t1, t2 = t1 * math.cos(rot) + t2 * math.sin(rot), -t1 * math.sin(rot) + t2 * math.cos(rot)
    na, nr, ribs = 14, 4, 7
    vs = [tuple(c + nn * (size * 0.04))]
    for k in range(1, nr + 1):
        rr = size * 0.55 * k / nr
        for j in range(na + 1):
            a = -1.35 + 2.7 * j / na
            rib = 0.06 * size * abs(math.sin(ribs * (a + 1.35) / 2.7 * math.pi)) * (k / nr)
            dome = size * 0.16 * (1.0 - (k / nr) ** 2)
            vs.append(tuple(c + (t2 * math.cos(a) + t1 * math.sin(a)) * rr + nn * (dome + rib + size * 0.02)))
    fs = []
    for j in range(na):
        fs.append((0, 1 + j, 2 + j))
    for k in range(nr - 1):
        a0, a1 = 1 + k * (na + 1), 1 + (k + 1) * (na + 1)
        for j in range(na):
            fs.append((a0 + j, a1 + j, a1 + j + 1))
            fs.append((a0 + j, a1 + j + 1, a0 + j + 1))
    return vs, fs



def _piece(p, seed, size, stretch, detail, runes=False):
    """One rock. Returns (pts metres, tris, groove 0..1, plate id, band or None, rune 0..1)."""
    rng = random.Random(int(seed))
    shape_n = Noise(seed)
    detail_n = Noise(seed + 101)
    color_n = Noise(seed + 202)

    verts, tris = icosphere(int(detail))
    n0 = len(verts)

    # 0. runes: lay out the glyphs and add triangles along the strokes before shaping
    glyphs = []
    if runes and p.runes > 0:
        st0 = np.asarray(stretch, dtype=float)
        glyphs = _rune_layout(p, random.Random(int(seed) * 31 + 7), st0)
        wh = max(1e-4, 0.5 * p.rune_width * p.rune_size * 2.0 * st0[2])
        if p.rune_detail > 0 and glyphs:
            target = wh * (0.0, 1.5, 1.0, 0.7)[int(p.rune_detail)]
            verts, tris = _refine_near(verts, tris, st0, lambda q: _rune_dist(q, glyphs, st0),
                                       2.2 * wh, target, 6)
    n = len(verts)
    edges = tri_edges(tris)

    # 1. warped lumps
    pts = np.empty_like(verts)
    ls, warp, lumps = p.lump_scale, p.warp, p.lumps
    for i, (x, y, z) in enumerate(verts):
        if warp > 0:
            w = shape_n.vec(x * 1.3 + 31.0, y * 1.3, z * 1.3)
            qx, qy, qz = x + w.x * warp * 0.5, y + w.y * warp * 0.5, z + w.z * warp * 0.5
        else:
            qx, qy, qz = x, y, z
        r = 1.0 + lumps * 0.6 * shape_n.fbm(qx * ls, qy * ls, qz * ls, 3)
        pts[i] = (x * r, y * r, z * r)
    if p.block > 0:
        e = 2.0 + 6.0 * p.block                       # superellipsoid: 2 = sphere, 8 = soft box
        a_ = np.abs(verts)
        pts *= (np.sum(a_ ** e, axis=1) ** (-1.0 / e))[:, None]
    st = np.asarray(stretch, dtype=float)
    pts *= st

    # 2. Voronoi plates: flatten each cell toward its own plane, groove the borders
    groove = np.zeros(n)
    plate = np.zeros(n, dtype=np.int64)
    if p.plates > 0:
        seeds = _fib_sphere(int(p.plates), rng)
        dots = verts @ seeds.T                                   # (N, K) on the unit sphere
        order = np.argsort(-dots, axis=1)
        plate = order[:, 0]
        if seeds.shape[0] > 1:
            a1 = np.arccos(np.clip(dots[np.arange(n), order[:, 0]], -1, 1))
            a2 = np.arccos(np.clip(dots[np.arange(n), order[:, 1]], -1, 1))
            edge = a2 - a1                                       # 0 on a border
        else:
            edge = np.ones(n)
        if p.plate_flatten > 0:
            normals_k = seeds / st[None, :]
            normals_k /= np.linalg.norm(normals_k, axis=1, keepdims=True)
            rn = np.linalg.norm(pts, axis=1)
            dirs = pts / np.maximum(rn, 1e-9)[:, None]
            target = rn.copy()
            for k in range(len(seeds)):
                m = plate == k
                if not m.any():
                    continue
                nk = normals_k[k]
                h = np.percentile(pts[m] @ nk, 75)
                cosk = dirs[m] @ nk
                ok = cosk > 0.25
                tk = np.where(ok, h / np.maximum(cosk, 1e-3), rn[m])
                target[m] = np.minimum(tk, rn[m] * 1.4)
            pts = dirs * (rn + (target - rn) * p.plate_flatten)[:, None]
        groove = 1.0 - np_smoothstep(0.0, p.groove_width, edge)
        pillow = np_smoothstep(0.0, 0.45, edge)
        nrm = vertex_normals(pts, tris)
        scale = float(np.mean(st))
        pts += nrm * ((p.pillow * pillow - p.groove_depth * groove) * scale)[:, None]

    # 2b. clay thumb presses: soft dished flats, a little clay pushed up round the rim
    if p.presses > 0:
        sc = float(np.mean(st))
        nrm = vertex_normals(pts, tris)
        for k in range(int(p.presses)):
            want_top = p.press_top > 0 and rng.random() < p.press_top
            for _try in range(40 if want_top else 8):
                i = rng.randrange(n0)
                if nrm[i, 2] > (0.8 if want_top else -0.35):   # press tops and sides, not the underside
                    break
            nh = nrm[i] + np.array([rng.uniform(-0.25, 0.25) for _ in range(3)])
            nh /= np.linalg.norm(nh)
            c = pts[i].copy()
            r = p.press_size * sc * rng.uniform(0.7, 1.3)
            depth = p.press_depth * sc * rng.uniform(0.6, 1.2)
            a = np.array([1.0, 0.0, 0.0]) if abs(nh[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            t1 = a - nh * (a @ nh)
            t1 /= np.linalg.norm(t1)
            t2 = np.cross(nh, t1)
            ang = rng.uniform(0.0, TAU)
            t1, t2 = t1 * math.cos(ang) + t2 * math.sin(ang), -t1 * math.sin(ang) + t2 * math.cos(ang)
            ratio = rng.uniform(0.55, 1.0)               # thumbs are oval
            rel = pts - c
            h = rel @ nh
            u = (rel @ t1) / r
            v = (rel @ t2) / (r * ratio)
            dist = np.sqrt(u * u + v * v)
            foot = (1.0 - np_smoothstep(0.45, 1.0, dist)) * (h > -r)
            target = -depth * (1.0 - 0.15 * np.minimum(dist, 1.0) ** 2)   # nearly flat, faintly dished
            push = np.maximum(0.0, h - target) * foot
            near = np.exp(-(h / (r * 0.6)) ** 2)
            rim = p.press_rim * depth * np.exp(-((dist - 1.0) / 0.25) ** 2) * near
            pts = pts - nh[None, :] * push[:, None] + nh[None, :] * rim[:, None]
            if k % 3 == 2:
                nrm = vertex_normals(pts, tris)

    # 3. fracture planes
    soft = p.cut_softness * 0.12 * float(np.mean(st))
    for _ in range(int(p.cuts)):
        a = rng.uniform(0.0, TAU)
        zc = np.clip(rng.uniform(-0.45, 1.0) + p.cut_upward * 0.45, -0.6, 0.98)
        s = math.sqrt(max(0.0, 1.0 - zc * zc))
        nrm_c = np.array([s * math.cos(a), s * math.sin(a), zc])
        d = pts @ nrm_c
        off = d.max() * (1.0 - p.cut_depth * rng.uniform(0.45, 1.0))
        sd = d - off
        if soft > 1e-6:
            push = 0.5 * (sd + np.sqrt(sd * sd + soft * soft))   # smooth ReLU
        else:
            push = np.maximum(sd, 0.0)
        pts -= nrm_c[None, :] * push[:, None]

    # 4. soften (Taubin smoothing keeps the volume)
    if p.soften > 0:
        pts = _taubin(pts, edges, n, int(p.soften))

    # 4b. carve the runes: a round channel pressed into the clay, a little lip pushed up beside it
    rune = np.zeros((n, 2))
    if glyphs:
        d = _rune_dist(verts, glyphs, np.asarray(stretch, dtype=float))
        x = d / wh
        prof = np.sqrt(np.clip(1.0 - x * x, 0.0, 1.0))
        lip = 0.3 * np.exp(-((x - 1.35) / 0.4) ** 2)
        nrm = vertex_normals(pts, tris)
        pts -= nrm * (2.0 * p.rune_depth * (prof - lip))[:, None]
        rune = np.clip(1.0 - x * x, 0.0, 1.0)
        halo = np.clip(1.0 - (x / 1.7) ** 2, 0.0, 1.0) ** 1.5      # glow spills softly past the channel
        rune = np.maximum(rune, 0.0) + 1e-6 * halo                 # keep halo ordering stable
        rune = np.stack([rune, halo], axis=1)

    # 5. weathering along normals
    if p.roughness > 0:
        nrm = vertex_normals(pts, tris)
        rs, cr = p.rough_scale, p.craggy
        disp = np.empty(n)
        for i, (x, y, z) in enumerate(pts):
            soft_b = detail_n.fbm(x * rs, y * rs, z * rs, 3)
            c1 = abs(detail_n.n(x * rs * 0.6 + 17.0, y * rs * 0.6, z * rs * 0.6))
            c2 = abs(detail_n.n(x * rs * 1.3 + 57.0, y * rs * 1.3, z * rs * 1.3))
            crag = (min(1.0, c1 * 3.0) ** 0.6 - 0.8) + 0.4 * (min(1.0, c2 * 3.0) ** 0.6 - 0.8)
            disp[i] = (1.0 - cr) * soft_b * 0.6 + cr * crag * 1.2
        pts += nrm * (disp * p.roughness)[:, None]

    # 6. strata layers
    band = None
    if p.strata > 0:
        nrm = vertex_normals(pts, tris)
        ta = rng.uniform(0.0, TAU)
        axis = np.array([math.cos(ta) * p.strata_tilt, math.sin(ta) * p.strata_tilt, 1.0])
        axis /= np.linalg.norm(axis)
        h = pts @ axis
        hspan = max(h.max() - h.min(), 1e-6)
        wob = np.array([p.strata_warp * color_n.n(x * 1.5, y * 1.5, z * 1.5 + 9.0) for x, y, z in pts])
        band = (h - h.min()) / hspan * p.strata_count + wob
        f = band - np.floor(band)
        slab = 1.0 - (2.0 * f - 1.0) ** 4
        side = nrm - axis[None, :] * (nrm @ axis)[:, None]
        pts -= side * (p.strata * (1.0 - slab))[:, None]

    # 7. pinch the top into a ridge (narrow along the short horizontal axis)
    if p.pinch_top > 0:
        zmin, zmax = pts[:, 2].min(), pts[:, 2].max()
        t = np.clip((pts[:, 2] - zmin) / max(zmax - zmin, 1e-6), 0, 1) ** 1.2
        ax = 1 if st[1] <= st[0] else 0
        pts[:, ax] *= 1.0 - p.pinch_top * t

    # 8. scale, flatten base, sit on the origin
    pts *= size * 0.5
    zmin, zmax = pts[:, 2].min(), pts[:, 2].max()
    hgt = zmax - zmin
    if p.flatten > 0:
        floor = zmin + hgt * 0.3 * p.flatten
        below = pts[:, 2] < floor
        pts[below, 2] = floor + (pts[below, 2] - floor) * (1.0 - p.flatten) * 0.35
        rim = np_smoothstep(floor + hgt * 0.15, floor, pts[:, 2]) * p.flatten * 0.06
        cxy = (pts[:, :2].max(axis=0) + pts[:, :2].min(axis=0)) * 0.5
        pts[:, :2] -= (pts[:, :2] - cxy) * rim[:, None]
    zmin, zmax = pts[:, 2].min(), pts[:, 2].max()
    hgt = zmax - zmin
    pts[:, 2] -= zmin + p.sink * hgt
    pts[:, :2] -= (pts[:, :2].max(axis=0) + pts[:, :2].min(axis=0)) * 0.5
    return pts, tris, groove, plate, band, rune


def _rot(yaw, tilt_axis_angle=0.0, tilt=0.0):
    cy, sy = math.cos(yaw), math.sin(yaw)
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    if tilt == 0.0:
        return rz
    # tilt about a horizontal axis at angle tilt_axis_angle
    ax = np.array([math.cos(tilt_axis_angle), math.sin(tilt_axis_angle), 0.0])
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    rt = np.eye(3) + math.sin(tilt) * K + (1 - math.cos(tilt)) * (K @ K)
    return rt @ rz


def generate(p):
    rng = random.Random(int(p.seed) * 13 + 5)
    base_stretch = (p.length, p.width, p.height)
    npcs = int(p.pieces)
    parts = []   # (pts, tris, groove, plate, band, rune)

    for i in range(npcs):
        seed_i = int(p.seed) * 7919 + i * 104729 if i else int(p.seed)
        if i == 0 or p.arrangement == "RING":
            size = p.size * (1.0 if i == 0 else rng.uniform(0.8, 1.05))
            st, det = base_stretch, int(p.detail)
        else:
            frac = p.piece_min + (0.85 - p.piece_min) * rng.random()
            if p.arrangement == "STACK":
                frac = 0.7 + 0.3 * rng.random()
                if p.stack_taper > 0:
                    frac = max(0.3, 1.0 - p.stack_taper * i) * (0.9 + 0.1 * frac)
            size = p.size * frac
            st = tuple(s * rng.uniform(0.8, 1.2) for s in base_stretch)
            det = max(1, int(p.detail) - (2 if frac < 0.45 else 1))   # satellites get fewer tris
        parts.append(list(_piece(p, seed_i, size, st, det, runes=(i == 0 or p.arrangement == "RING"))))

    # --- arrangement --------------------------------------------------------
    if npcs > 1:
        def hrad(pts):
            return float(np.max(np.linalg.norm(pts[:, :2], axis=1)))

        if p.arrangement == "STACK":
            ztop = parts[0][0][:, 2].max()
            for i in range(1, npcs):
                pts = parts[i][0]
                R = _rot(rng.uniform(0, TAU), rng.uniform(0, TAU), math.radians(rng.uniform(-6, 6)))
                pts = pts @ R.T
                hgt = pts[:, 2].max() - pts[:, 2].min()
                off = np.array([rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0]) * 0.12 * p.size * p.piece_spread
                pts = pts - np.array([0, 0, pts[:, 2].min()]) + off
                pts[:, 2] += ztop - hgt * 0.22
                ztop = pts[:, 2].max()
                parts[i][0] = pts
        elif p.arrangement == "RING":
            ring_r = p.size * 1.2 * p.piece_spread
            a0 = rng.uniform(0, TAU)
            for i in range(npcs):
                pts = parts[i][0]
                ang = a0 + TAU * i / npcs + rng.uniform(-0.12, 0.12)
                R = _rot(ang + math.pi / 2 + rng.uniform(-0.25, 0.25), ang, math.radians(rng.uniform(-4, 4)))
                pts = pts @ R.T
                pts[:, 2] -= pts[:, 2].min() + p.sink * (pts[:, 2].max() - pts[:, 2].min())
                pts += np.array([math.cos(ang) * ring_r, math.sin(ang) * ring_r, 0.0])
                parts[i][0] = pts
        elif p.arrangement == "LEAN":
            r0 = hrad(parts[0][0])
            ga = rng.uniform(0, TAU)
            for i in range(1, npcs):
                pts = parts[i][0]
                ang = ga + i * TAU / (npcs - 1) + rng.uniform(-0.25, 0.25)
                dist = (r0 * 0.8 + hrad(pts) * 0.55) * p.piece_spread * rng.uniform(0.9, 1.2)
                tilt = math.radians(rng.uniform(22, 48))
                # thin side (local Y) faces the centre, top leans in about the tangent axis
                yaw = ang - math.pi / 2 + rng.uniform(-0.3, 0.3)
                R = _rot(yaw, ang + math.pi / 2, -tilt)
                pts = pts @ R.T
                pts[:, 2] -= pts[:, 2].min() + p.sink * (pts[:, 2].max() - pts[:, 2].min())
                pts += np.array([math.cos(ang) * dist, math.sin(ang) * dist, 0.0])
                parts[i][0] = pts
        else:  # PILE
            r0 = hrad(parts[0][0])
            ga = rng.uniform(0, TAU)
            for i in range(1, npcs):
                pts = parts[i][0]
                R = _rot(rng.uniform(0, TAU))
                pts = pts @ R.T
                ang = ga + i * 2.39996 + rng.uniform(-0.3, 0.3)
                dist = (r0 * 0.75 + hrad(pts) * 0.45) * p.piece_spread * rng.uniform(0.85, 1.2)
                pts += np.array([math.cos(ang) * dist, math.sin(ang) * dist, 0.0])
                parts[i][0] = pts

    # --- merge -----------------------------------------------------------------
    all_pts, all_tris, all_groove, all_plate, all_band, all_rune = [], [], [], [], [], []
    off = 0
    for i, (pts, tris, groove, plate, band, rune) in enumerate(parts):
        all_rune.append(rune)
        all_pts.append(pts)
        all_tris.append(tris + off)
        all_groove.append(groove)
        all_plate.append(plate + i * 1000)
        all_band.append(band if band is not None else np.full(len(pts), np.nan))
        off += len(pts)
    pts = np.concatenate(all_pts)
    tris = np.concatenate(all_tris)
    groove = np.concatenate(all_groove)
    plate = np.concatenate(all_plate)
    band = np.concatenate(all_band)
    rune_all = np.concatenate(all_rune)
    rune, halo = rune_all[:, 0], rune_all[:, 1]
    n = len(pts)

    # --- colour --------------------------------------------------------------------
    color_n = Noise(p.seed + 202)
    nrms = vertex_normals(pts, tris)
    edges = tri_edges(tris)
    unit = pts / (p.size * 0.5)
    lap = neighbor_average(pts, edges, n) - pts
    el = np.linalg.norm(pts[edges[:, 0]] - pts[edges[:, 1]], axis=1).mean()
    conc = (lap * nrms).sum(axis=1) / max(el, 1e-9)
    for _ in range(2):
        conc = 0.5 * conc + 0.5 * neighbor_average(conc, edges, n)
    conc = np.clip(conc / (np.percentile(np.abs(conc), 92) + 1e-9), -1.0, 1.0)

    ca, cb = to_rgb(p.color_a), to_rgb(p.color_b)
    patch_c, groove_c = to_rgb(p.patch_color), to_rgb(p.groove_color)
    moss_c, lich_c = to_rgb(p.moss_color), to_rgb(p.lichen_color)
    rune_c = to_rgb(p.rune_color)
    hgt = pts[:, 2].max() - pts[:, 2].min()
    cols = np.empty((n, 3))
    for i in range(n):
        x, y, z = unit[i]
        m = color_n.fbm(x * 1.4, y * 1.4, z * 1.4, 3)
        t = min(1.0, max(0.0, 0.5 + m * 0.8 * p.mottle))
        c = ca + (cb - ca) * t
        if p.patchwork > 0 and p.plates > 0:
            h = (int(plate[i]) * 2654435761) % 1000 / 1000.0
            if h < p.patchwork:
                c = patch_c * (0.9 + 0.2 * t)
        c = c * (0.92 + 0.16 * (color_n.n(x * 9.0, y * 9.0, z * 9.0) * 0.5 + 0.5))
        if not np.isnan(band[i]):
            c = c * (0.93 + 0.14 * ((int(math.floor(band[i])) * 7919) % 5) / 4.0)
        cv = conc[i]
        if cv > 0:
            c = c * (1.0 - p.crevice * 0.7 * cv)
        else:
            c = c + (np.minimum(c * 1.45 + 0.04, 1.0) - c) * (p.edge_wear * -cv)
        up = nrms[i, 2]
        if p.moss > 0:
            mn = color_n.fbm(x * 2.6 + 40.0, y * 2.6, z * 2.6, 3)
            lo = 0.85 - p.moss_spread * 1.1
            mm = np_smoothstep(lo, lo + 0.25, up + 0.4 * mn)
            mm += max(cv, 0.0) * 0.6 * np_smoothstep(-0.3, 0.2, up) * p.moss_spread
            mm = min(1.0, mm * min(1.0, p.moss * 1.4)) * (0.6 + 0.4 * p.moss)
            mc = moss_c * (0.75 + 0.5 * (color_n.n(x * 6, y * 6, z * 6 + 3.0) * 0.5 + 0.5))
            c = c + (mc - c) * mm
        if p.lichen > 0 and up > -0.3:
            ln = color_n.n(x * 7.0 + 80.0, y * 7.0, z * 7.0)
            thr = 0.75 - p.lichen * 0.55
            sp = np_smoothstep(thr, thr + 0.07, ln) * 0.85
            lc = lich_c * (0.85 + 0.3 * (color_n.n(x * 3, y * 3, z * 3 + 60) * 0.5 + 0.5))
            c = c + (lc - c) * sp
        if groove[i] > 0:
            c = c + (groove_c - c) * groove[i]
        if rune[i] > 0:
            c = c + (rune_c - c) * rune[i] ** 0.8
        g = np_smoothstep(-0.02 * hgt, 0.3 * hgt, pts[i, 2])
        c = c * (1.0 - p.ground_ao * 0.55 * (1.0 - g))
        cols[i] = c

    face_mat = np.zeros(len(tris), dtype=np.int32)
    if p.plates > 0 and p.groove_material and p.groove_depth > 0:
        face_mat[groove[tris].max(axis=1) > 0.6] = 1
    if rune.max() > 0:
        face_mat[rune[tris].max(axis=1) > 0.5] = 1

    glow = None
    if p.groove_glow > 0 and p.plates > 0:
        glow = groove[:, None] ** 0.7 * groove_c[None, :] * p.groove_glow
    if p.rune_glow > 0 and rune.max() > 0:
        rg = halo[:, None] * rune_c[None, :] * p.rune_glow
        glow = rg if glow is None else np.maximum(glow, rg)

    V_out, cols_out = pts, np.clip(cols, 0, 1)
    glow_out = glow if glow is not None else np.zeros((n, 3))
    faces_out = [tuple(int(v) for v in t) for t in tris]
    uvs_out = box_uvs(pts, tris, scale=0.5)
    mats_out = face_mat

    # moss cap: a thick felt blanket over the top with a jagged, dripping edge
    cap_info = None
    inside = np.zeros(n, dtype=bool)
    if p.moss_cap > 0:
        cx = (pts[:, 0].max() + pts[:, 0].min()) * 0.5
        cy = (pts[:, 1].max() + pts[:, 1].min()) * 0.5
        zlo, zhi = pts[:, 2].min(), pts[:, 2].max()
        hn = (pts[:, 2] - zlo) / max(zhi - zlo, 1e-6)
        ang = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)
        cap_n = np.array([color_n.n(x * 2.2 + 90.0, y * 2.2, z * 2.2) for x, y, z in unit])
        snow = p.cap_kind == "SNOW"

        def drips(x):                     # x: 0 at a drip centre, 1 midway between
            if snow:
                return np.sqrt(np.clip(1.0 - (x / 0.6) ** 2, 0.0, 1.0))      # rounded tongues
            return (1.0 - x) ** 3.0                                          # thin moss drips
        if p.cap_mode in ("ENDS", "SIDE"):
            half = max(1e-6, (pts[:, 0].max() - pts[:, 0].min()) * 0.5)
            e = np.abs(pts[:, 0] - cx) / half if p.cap_mode == "ENDS" else (pts[:, 0] - cx) / half
            ylen = max(1e-6, pts[:, 1].max() - pts[:, 1].min())
            tooth = np.abs(2.0 * (((pts[:, 1] - cy) / ylen * 2.5 + 0.3 * cap_n) % 1.0) - 1.0)
            dz = (zhi - pts[:, 2]) / (p.size * 0.5)
            inside = ((e + 0.06 * cap_n > 1.0 - (0.5 if p.cap_mode == "ENDS" else 0.7) * p.moss_cap)
                      & (dz < 0.12 + p.cap_drips * 0.35 * drips(tooth)) & (nrms[:, 2] > -0.35))
        else:
            tooth = np.abs(2.0 * ((ang / TAU * 7.0 + 0.3 * cap_n) % 1.0) - 1.0)      # 0 at a drip
            score = hn + 0.15 * cap_n + p.cap_drips * (0.32 if snow else 0.28) * drips(tooth)
            thr = 1.0 - p.moss_cap * 0.85
            inside = (score > thr) & (nrms[:, 2] > -0.35)
        inside &= halo < 0.02                                                # never cover the runes
        face_in = inside[tris].all(axis=1)
        if face_in.any():
            ct = tris[face_in]
            used = np.unique(ct)
            remap = -np.ones(n, dtype=np.int64)
            remap[used] = np.arange(len(used))
            t = p.cap_thickness * p.size
            # thickness falls off over the last few rings so the felt edge is rounded, not a wall
            lt = remap[ct]
            le = tri_edges(lt)
            dl = set()
            for a_, b_, c_ in lt.tolist():
                dl.update(((a_, b_), (b_, c_), (c_, a_)))
            ring = np.full(len(used), 99.0)
            for u_, v_ in dl:
                if (v_, u_) not in dl:
                    ring[u_] = 0.0
            for _ in range(4):
                np.minimum.at(ring, le[:, 0], ring[le[:, 1]] + 1.0)
                np.minimum.at(ring, le[:, 1], ring[le[:, 0]] + 1.0)
            el_c = float(np.mean(np.linalg.norm(pts[used][le[:, 0]] - pts[used][le[:, 1]], axis=1))) if len(le) else t
            fall = 0.3 + 0.7 * np_smoothstep(0.0, (3.5 if snow else 2.5) * max(t * 0.8, 1e-6), ring * el_c)
            amp = 0.45 if snow else 0.3
            shag = 0.0
            if not snow:                                  # felt moss is shaggy: add a finer lump layer
                shag = np.array([color_n.n(x * 7.0 + 30.0, y * 7.0, z * 7.0) for x, y, z in unit[used]]) * 0.55
            outer = pts[used] + nrms[used] * (t * (1.0 + amp * cap_n[used] + shag) * fall)[:, None]
            inner = pts[used] + nrms[used] * (t * 0.08)
            # the selection follows triangle edges, so the hem zigzags: relax it along the boundary loop
            nxt, prv = {}, {}
            for u_, v_ in dl:
                if (v_, u_) not in dl:
                    nxt[u_], prv[v_] = v_, u_
            bl = np.array([u_ for u_ in nxt if u_ in prv], dtype=np.int64)
            if len(bl):
                bn = np.array([nxt[u_] for u_ in bl]); bp = np.array([prv[u_] for u_ in bl])
                for _ in range(6 if snow else 3):
                    for arr in (outer, inner):
                        arr[bl] = 0.5 * arr[bl] + 0.25 * (arr[bn] + arr[bp])
            bo, bi = n, n + len(used)
            cap_faces = [(bo + remap[a], bo + remap[b], bo + remap[c]) for a, b, c in ct]
            dir_edges = set()
            for a, b, c in ct:
                dir_edges.update(((a, b), (b, c), (c, a)))
            strip = [(bo + remap[u], bi + remap[u], bi + remap[v], bo + remap[v])
                     for u, v in dir_edges if (v, u) not in dir_edges]          # the thick felt edge
            cap_info = (outer, nrms[used])
            cap_c = to_rgb(p.snow_color) if p.cap_kind == "SNOW" else moss_c
            mcol = cap_c[None, :] * (0.8 + 0.3 * (cap_n[used] * 0.5 + 0.5))[:, None]
            V_out = np.concatenate([pts, outer, inner])
            cols_out = np.concatenate([cols_out, np.clip(mcol, 0, 1), np.clip(mcol * 0.7, 0, 1)])
            glow_out = np.concatenate([glow_out, np.zeros((2 * len(used), 3))])
            cap_arr = np.array(cap_faces, dtype=np.int64)
            faces_out = faces_out + [tuple(int(v) for v in f) for f in cap_faces] + [tuple(int(v) for v in f) for f in strip]
            uvs_out = np.concatenate([uvs_out, box_uvs(V_out, cap_arr, scale=0.5), np.zeros((4 * len(strip), 2))])
            mats_out = np.concatenate([face_mat, np.full(len(cap_faces) + len(strip), 3 if p.cap_kind == "SNOW" else 2,
                                                         dtype=np.int32)])

    # yarn ivy trailing down from the top, felt flowers in moss tufts round the foot
    if p.ivy > 0 or p.foot_flowers > 0 or (p.groove_fuzz > 0 and p.plates > 0):
        irng = random.Random(int(p.seed) * 29 + 11)
        ev, ef, ec, em = [], [], [], []
        bv0, bf0 = icosphere(0)
        bv1, bf1 = icosphere(1)

        def blob(c, nrm, sx, sy, sz, col, mat, fine=False):
            nrm = nrm / max(1e-9, np.linalg.norm(nrm))
            t1 = np.cross(nrm, [0.0, 0.0, 1.0]) if abs(nrm[2]) < 0.9 else np.cross(nrm, [1.0, 0.0, 0.0])
            t1 /= np.linalg.norm(t1)
            t2 = np.cross(nrm, t1)
            bv, bf = (bv1, bf1) if fine else (bv0, bf0)
            b0 = len(ev)
            for x, y, z in bv:
                ev.append(tuple(c + t1 * (x * sx) + t2 * (y * sy) + nrm * (z * sz)))
                ec.append(col * (0.9 + 0.1 * max(0.0, z)))
            ef.extend([tuple(b0 + i for i in f) for f in bf])
            em.extend([mat] * len(bf))

        ivy_c = to_rgb(p.ivy_color)
        zmax = pts[:, 2].max()
        hgt_all = max(1e-6, zmax - pts[:, 2].min())
        top_ids = np.flatnonzero(pts[:, 2] > zmax - 0.15 * hgt_all)
        r_ivy = 0.022 * p.size
        for k in range(int(p.ivy)):
            if not len(top_ids):
                break
            j = top_ids[irng.randrange(len(top_ids))]
            q = pts[j].copy()
            a = irng.uniform(0.0, TAU)
            drift = np.array([math.cos(a), math.sin(a), 0.0])
            path = [pts[j] + nrms[j] * r_ivy]
            for step in range(24):
                q = q + np.array([0.0, 0.0, -0.06 * p.size]) + drift * (0.03 * p.size * math.sin(step * 0.7 + k))
                d2 = np.sum((pts - q) ** 2, axis=1)
                jj = int(np.argmin(d2))
                q = pts[jj] + nrms[jj] * r_ivy
                path.append(q)
                if q[2] < 0.05 * hgt_all:
                    break
            for i in range(len(path) - 1):                # the yarn: a thin 4-sided cord
                a0, a1 = path[i], path[i + 1]
                d = a1 - a0
                if np.linalg.norm(d) < 1e-6:
                    continue
                d /= np.linalg.norm(d)
                e1 = np.cross(d, [0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.cross(d, [1.0, 0.0, 0.0])
                e1 /= np.linalg.norm(e1)
                e2 = np.cross(d, e1)
                b0 = len(ev)
                for base in (a0, a1):
                    for ang in range(4):
                        aa = ang * math.pi / 2
                        ev.append(tuple(base + (e1 * math.cos(aa) + e2 * math.sin(aa)) * r_ivy * 0.6))
                        ec.append(ivy_c * 0.85)
                for ang in range(4):
                    a2 = (ang + 1) % 4
                    ef.append((b0 + ang, b0 + a2, b0 + 4 + a2, b0 + 4 + ang))
                    em.append(2)
                if i % 2 == 0:                            # felt leaves either side
                    jj = int(np.argmin(np.sum((pts - a0) ** 2, axis=1)))
                    side = e1 * (1 if i % 4 == 0 else -1)
                    blob(a0 + side * 0.045 * p.size + nrms[jj] * 0.01, nrms[jj], 0.05 * p.size, 0.032 * p.size,
                         0.012 * p.size, ivy_c * irng.uniform(0.9, 1.15), 2)
        if p.groove_fuzz > 0 and p.plates > 0:              # felt fuzz caught in the glowing seams
            gid = np.flatnonzero((groove > 0.5) & (nrms[:, 2] > -0.4))
            fz = to_rgb(p.fuzz_color)
            for k in range(int(p.groove_fuzz)):
                if not len(gid):
                    break
                j = gid[irng.randrange(len(gid))]
                for q in range(3):
                    off = np.array([irng.uniform(-1, 1), irng.uniform(-1, 1), irng.uniform(-1, 1)]) * 0.03 * p.size
                    blob(pts[j] + nrms[j] * 0.02 * p.size + off, nrms[j], 0.04 * p.size, 0.035 * p.size, 0.03 * p.size,
                         fz * irng.uniform(0.85, 1.1), 2)
        foot_r = float(np.max(np.linalg.norm(pts[:, :2], axis=1)))
        fa, fb = to_rgb(p.flower_color), to_rgb(p.flower_color_b)
        moss_c = to_rgb(p.moss_color)
        up_ = np.array([0.0, 0.0, 1.0])
        for k in range(int(p.foot_flowers)):
            a = irng.uniform(0.0, TAU)
            c = np.array([math.cos(a), math.sin(a), 0.0]) * foot_r * irng.uniform(0.85, 1.1)
            if k % 2 == 0:
                blob(c + up_ * 0.02, up_, 0.14 * p.size, 0.11 * p.size, 0.05 * p.size, moss_c * irng.uniform(0.85, 1.1), 2,
                     fine=True)
            fc = fa if irng.random() < 0.6 else fb
            fcen = c + up_ * 0.07 * p.size
            for pi in range(5):
                aa = TAU * pi / 5
                blob(fcen + np.array([math.cos(aa), math.sin(aa), 0.0]) * 0.03 * p.size, up_, 0.025 * p.size,
                     0.025 * p.size, 0.01 * p.size, fc, 6)
            blob(fcen + up_ * 0.008 * p.size, up_, 0.016 * p.size, 0.016 * p.size, 0.012 * p.size, fb * 0.9, 6)
        if ev:
            b0 = len(V_out)
            V_out = np.concatenate([V_out, np.array(ev)])
            cols_out = np.concatenate([cols_out, np.clip(np.array(ec), 0, 1)])
            glow_out = np.concatenate([glow_out, np.zeros((len(ev), 3))])
            new_faces = [tuple(i + b0 for i in f) for f in ef]
            faces_out = list(faces_out) + new_faces
            uvs_out = np.concatenate([uvs_out, np.zeros((sum(len(f) for f in new_faces), 2))])
            mats_out = np.concatenate([mats_out, np.array(em, dtype=np.int32)])

    # shells and pearls: little clay shells on the lower sides and at the foot, pearl beads on clay and moss
    if p.shells > 0 or p.pearls > 0:
        trng = random.Random(int(p.seed) * 17 + 3)
        ev, ef, ec, em = [], [], [], []
        hgt_all = max(1e-6, pts[:, 2].max() - pts[:, 2].min())
        sc_c, p_a, p_b = to_rgb(p.shell_color), to_rgb(p.pearl_color), to_rgb(p.pearl_color_b)
        free = np.flatnonzero(~inside & (nrms[:, 2] > -0.3))
        low = free[(pts[free, 2] < 0.55 * hgt_all) & (nrms[free, 2] < 0.75)]
        foot_r = float(np.max(np.linalg.norm(pts[:, :2], axis=1)))

        def add(vs, fs, col, mat):
            b0 = len(ev)
            ev.extend(vs)
            ec.extend([col * (0.92 + 0.1 * trng.random())] * len(vs))
            ef.extend([tuple(b0 + i for i in f) for f in fs])
            em.extend([mat] * len(fs))

        bv, bf = icosphere(1)
        for k in range(int(p.pearls)):
            r = p.pearl_size * trng.uniform(0.7, 1.25)
            roll = trng.random()
            if roll < 0.2:                                        # a few at the foot
                a = trng.uniform(0.0, TAU)
                c = np.array([math.cos(a), math.sin(a), 0.0]) * foot_r * trng.uniform(0.85, 1.15) + np.array([0, 0, r * 0.8])
            elif cap_info is not None and roll < 0.55:            # some sewn onto the moss
                op, on = cap_info
                i = trng.randrange(len(op))
                c = op[i] + on[i] * (r * 0.4)
            elif len(free):
                i = free[trng.randrange(len(free))]
                c = pts[i] + nrms[i] * (r * 0.35)                 # half pressed into the clay
            else:
                continue
            add([tuple(c + np.array(v) * r) for v in bv], [tuple(f) for f in bf],
                p_a if trng.random() < 0.7 else p_b, 4)
        for k in range(int(p.shells)):
            sz = p.shell_size * trng.uniform(0.7, 1.3)
            if trng.random() < 0.5 or not len(low):
                a = trng.uniform(0.0, TAU)
                c = np.array([math.cos(a), math.sin(a), 0.0]) * foot_r * trng.uniform(0.9, 1.2)
                nn = np.array([trng.uniform(-0.2, 0.2), trng.uniform(-0.2, 0.2), 1.0])
            else:
                i = low[trng.randrange(len(low))]
                c, nn = pts[i].copy(), nrms[i].copy()
            nn = nn / np.linalg.norm(nn)
            vs, fs = (_shell_spiral if trng.random() < 0.5 else _shell_scallop)(c, nn, sz, trng)
            add(vs, fs, sc_c, 5)
        if ev:
            b0 = len(V_out)
            V_out = np.concatenate([V_out, np.array(ev)])
            cols_out = np.concatenate([cols_out, np.clip(np.array(ec), 0, 1)])
            glow_out = np.concatenate([glow_out, np.zeros((len(ev), 3))])
            new_faces = [tuple(i + b0 for i in f) for f in ef]
            faces_out = list(faces_out) + new_faces
            uvs_out = np.concatenate([uvs_out, box_uvs(V_out, np.array([f[:3] for f in new_faces]), scale=2.0)
                                      if all(len(f) == 3 for f in new_faces) else np.zeros((sum(len(f) for f in new_faces), 2))])
            mats_out = np.concatenate([mats_out, np.array(em, dtype=np.int32)])

    return MeshResult(
        verts=V_out,
        faces=faces_out,
        vert_colors=cols_out,
        extra_colors={"Glow": glow_out},
        loop_uvs=uvs_out,
        face_mat=mats_out,
        face_smooth=np.full(len(faces_out), p.shading != "FLAT"),
        sharp_angle=math.radians(p.sharp_angle) if p.shading == "AUTO" else None,
        materials=MATERIALS,
        stats=dict(verts=len(V_out), tris=int(sum(len(f) - 2 for f in faces_out)), pieces=npcs),
    )
