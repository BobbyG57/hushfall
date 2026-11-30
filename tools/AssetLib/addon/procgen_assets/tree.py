"""Ancient / gnarled tree generator.

1. Skeleton: a gnarled trunk that splits into a few big limbs, then recursive
   branching (golden-angle placement) with smooth noise wander, sudden elbows,
   upward pull, droop, spread and wind.
2. Rope trunk: the trunk cross-section is the outline of N twisted cords
   (plus a web between them). At the base the cords splay apart and each one
   carries on as a surface root; the main limbs leave at cord positions.
3. Roots: arch along the soil, branch, and dive under at the tips.
4. Tubes: parallel-transport frames; per-loop UVs with even texel density
   (u around, v along, about 1 texture repeat per 1.2 m).
5. Foliage: pom-pom tufts of overlapping lumpy balls at the twig ends,
   each ball with its own sphere UVs and a palette tint.
6. Sockets: optional hang points under near-horizontal limbs (for lanterns).
"""

import math
import random

import numpy as np
from mathutils import Vector, Matrix

from .core import (P, MeshResult, Noise, clamp, smoothstep, lerp, to_rgb, perpendicular,
                   random_unit, icosphere, TAU)

KIND = "TREE"
LABEL = "Tree"
MATERIALS = ["PG_Bark", "PG_Leaves", "PG_Wire", "PG_Conifer", "PG_Snow", "PG_Bead", "PG_Petal", "PG_Card", "PG_Paper",
             "PG_Moss"]

FOLIAGE = (("TUFTS", "Tufts", "Round pom-pom tufts made of lumpy balls"),
           ("CONIFER", "Conifer", "Stacked felt skirts around the trunk, like a pine"),
           ("STRANDS", "Strands", "Hanging yarn strands or felt leaf chains (willow)"),
           ("LEAVES", "Felt Leaves", "Single stuffed felt leaves along the twigs (saplings)"),
           ("NONE", "None", "Bare branches"))

PARAMS = [
    ("Trunk", [
        P("trunk_height", "Trunk Height", "FLOAT", 3.0, 0.3, 20.0, "Height where the trunk splits into limbs"),
        P("trunk_radius", "Trunk Radius", "FLOAT", 0.7, 0.03, 3.0, "Radius above the root flare (m)"),
        P("taper", "Taper", "FLOAT", 0.25, 0.0, 0.9, "How much thinner the trunk is at the split"),
        P("lean", "Lean", "FLOAT", 0.15, 0.0, 1.5, "Overall lean of the trunk"),
        P("gnarl", "Gnarl", "FLOAT", 1.0, 0.0, 3.0, "Snaking, wandering growth"),
        P("gnarl_freq", "Gnarl Frequency", "FLOAT", 1.5, 0.2, 6.0, "Bends per branch"),
        P("kinks", "Elbows", "FLOAT", 0.5, 0.0, 2.5, "Sudden elbow bends"),
        P("wire", "Wire", "FLOAT", 0.8, 0.0, 1.0, "Bent-wire armature: straight runs and hand-made bends (0 = organic curves)"),
        P("wire_tip", "Bare Wire Ends", "FLOAT", 0.15, 0.0, 0.6, "Bare metal wire showing at twig tips (m, own material)"),
        P("tip_glow", "Ember Tips", "FLOAT", 0.0, 0.0, 1.0, "Bare wire ends glow like embers (COLOR_1 mask)"),
        P("tip_color", "Ember Colour", "COLOR", "#ff8a2a"),
        P("strands", "Cords", "INT", 7, 0, 12, "Rope-like cords twisted into the trunk (0 = round)"),
        P("strand_depth", "Cord Depth", "FLOAT", 0.75, 0.0, 1.0, "How separate the cords look"),
        P("twist", "Twist", "FLOAT", 0.8, -3.0, 3.0, "Turns the cords make over the trunk height"),
        P("burls", "Burls", "INT", 2, 0, 16, "Knotty swellings on trunk and limbs"),
        P("burl_size", "Burl Size", "FLOAT", 0.7, 0.1, 3.0, "Relative to the branch radius"),
        P("bark_roughness", "Surface Noise", "FLOAT", 0.04, 0.0, 0.4, "Small lumps on the bark surface"),
    ]),
    ("Base & Roots", [
        P("flare", "Root Flare", "FLOAT", 1.3, 0.0, 4.0, "How far the cords splay apart at the ground"),
        P("flare_height", "Flare Height", "FLOAT", 1.2, 0.05, 5.0, "Metres over which the flare fades"),
        P("roots", "Roots", "INT", 9, 0, 20, "Surface roots"),
        P("root_length", "Root Length", "FLOAT", 4.0, 0.2, 12.0, "Metres"),
        P("root_thickness", "Root Thickness", "FLOAT", 0.55, 0.1, 1.0, "Relative to the trunk radius"),
        P("root_rise", "Root Rise", "FLOAT", 0.7, 0.0, 1.0, "How far roots arch above the soil"),
        P("root_branches", "Side Roots", "INT", 2, 0, 4, "Side roots per root"),
        P("stump", "Stump", "BOOL", False, desc="Cut the trunk off: no crown, a felt moss cap on top"),
        P("root_height", "Prop Roots", "FLOAT", 0.0, 0.0, 0.8,
          "Roots leave the trunk this far up and arch down to the ground (mangrove); 0 = surface roots"),
    ]),
    ("Crown", [
        P("levels", "Branch Levels", "INT", 2, 1, 4, "Recursion depth"),
        P("splits", "Main Limbs", "INT", 3, 1, 6, "Limbs the trunk splits into"),
        P("split_angle", "Limb Angle", "FLOAT", 38.0, 0.0, 85.0, "Degrees from the trunk direction"),
        P("side_branches", "Trunk Branches", "INT", 2, 0, 10, "Extra limbs from the side of the trunk"),
        P("crown_size", "Limb Length", "FLOAT", 4.5, 0.3, 25.0, "Length of the main limbs (m)"),
        P("limb_strands", "Limb Cords", "INT", 3, 0, 6, "Wires twisted into the main limbs"),
        P("branch_strands", "Branch Cords", "INT", 2, 0, 4, "Wires twisted into second-level branches"),
        P("branches", "Branches", "INT", 4, 0, 12, "Child branches per branch"),
        P("branch_angle", "Branch Angle", "FLOAT", 45.0, 5.0, 100.0, "Degrees"),
        P("length_ratio", "Length Ratio", "FLOAT", 0.6, 0.1, 1.0, "Child length / parent length"),
        P("radius_ratio", "Radius Ratio", "FLOAT", 0.6, 0.2, 0.95, "Child radius / parent radius"),
        P("branch_start", "Branch Start", "FLOAT", 0.3, 0.0, 0.9, "Where along a branch children begin"),
        P("upward", "Upward", "FLOAT", 0.55, -1.0, 2.0, "Branches curve toward the sky"),
        P("droop", "Droop", "FLOAT", 0.2, 0.0, 2.0, "Gravity on long thin branches"),
        P("spread", "Spread", "FLOAT", 0.35, -1.0, 2.0, "Push branches away from the trunk"),
        P("wind", "Wind", "FLOAT", 0.0, 0.0, 2.0, "Windswept bias"),
        P("wind_dir", "Wind Direction", "FLOAT", 0.0, 0.0, 360.0, "Degrees around Z"),
    ]),
    ("Foliage", [
        P("foliage", "Foliage", "ENUM", "TUFTS", items=FOLIAGE),
        P("tiers", "Pine Tiers", "INT", 7, 2, 20, "Conifer: stacked felt skirts"),
        P("crown_base", "Crown Base", "FLOAT", 0.22, 0.0, 0.9, "Conifer: where the lowest skirt sits along the trunk"),
        P("crown_width", "Skirt Radius", "FLOAT", 1.8, 0.2, 8.0, "Conifer: radius of the lowest skirt (m)"),
        P("tier_droop", "Skirt Slope", "FLOAT", 0.7, 0.1, 1.5, "Conifer: how far each skirt's hem hangs below its top, relative to its radius"),
        P("scallops", "Scallops", "INT", 11, 0, 24, "Conifer: round lobes cut into each skirt's hem"),
        P("scallop_depth", "Scallop Depth", "FLOAT", 0.1, 0.0, 0.4, "Conifer: depth of the lobes, relative to the skirt radius"),
        P("skirt_thickness", "Skirt Thickness", "FLOAT", 0.1, 0.03, 0.4, "Conifer: felt thickness, relative to the skirt radius"),
        P("top_cone", "Top Cone", "FLOAT", 1.1, 0.0, 3.0, "Conifer: height of the pointed felt top, relative to its radius"),
        P("tier_snow", "Snow on Skirts", "FLOAT", 0.0, 0.0, 1.0, "Conifer: snow layer with rounded drips on each skirt (own material)"),
        P("snow_mound", "Snow Mound", "FLOAT", 0.0, 0.0, 1.5, "Conifer: felt snow mound at the foot, radius relative to the skirts"),
        P("snow_color", "Snow Colour", "COLOR", "#e9eef5"),
        P("tuft_density", "Tufts per Twig", "FLOAT", 1.0, 0.0, 4.0, "Below 1 leaves some twigs bare"),
        P("tuft_size", "Tuft Size", "FLOAT", 0.9, 0.1, 4.0, "Radius of a tuft (m)"),
        P("tuft_balls", "Balls per Tuft", "INT", 7, 1, 16, "Lumpy balls making up each tuft"),
        P("tuft_detail", "Ball Detail", "INT", 1, 0, 3, "0 = 20 tris per ball, 1 = 80, 2 = 320"),
        P("tuft_lumps", "Lumpiness", "FLOAT", 0.18, 0.0, 0.6, "Surface lumps on each ball"),
        P("strand_tufts", "Tufts Too", "BOOL", False, desc="Strands: add wool tufts above the hanging strands"),
        P("leaves_per_twig", "Leaves per Twig", "INT", 4, 1, 12, "Felt Leaves: leaves along each twig"),
        P("tuft_flowers", "Flowers", "INT", 0, 0, 8, "Little felt flowers on each tuft"),
        P("tuft_leaves", "Tuft Leaves", "INT", 0, 0, 8, "Felt leaves poking out of each tuft"),
        P("flower_color", "Flower Colour", "COLOR", "#f4ecd8"),
        P("flower_center", "Flower Centre", "COLOR", "#e8b84a"),
        P("strand_style", "Strand Style", "ENUM", "YARN", items=(("YARN", "Yarn", "Plain hanging yarn strands"),
                                                                ("LEAVES", "Leaf Chains", "Felt leaves along a cord, tassel at the end"))),
        P("strand_bunches", "Bunches per Twig", "FLOAT", 2.0, 0.0, 6.0, "Strands: hanging bunches on each twig"),
        P("strand_count", "Strands per Bunch", "INT", 10, 1, 40, "Strands: strands in each bunch"),
        P("strand_length", "Strand Length", "FLOAT", 2.4, 0.2, 10.0, "Strands: longest strand (m); they stop above the ground"),
        P("strand_radius", "Strand Radius", "FLOAT", 0.035, 0.005, 0.2, "Strands: yarn radius (m)"),
        P("leaf_size", "Leaf Size", "FLOAT", 0.28, 0.05, 1.5, "Leaf chains: length of a felt leaf (m)"),
        P("beads", "Beads", "INT", 0, 0, 20, "Pearl beads on each tuft or bunch (own material)"),
        P("bead_size", "Bead Size", "FLOAT", 0.05, 0.01, 0.3, "Bead radius (m)"),
        P("bead_color", "Bead Colour", "COLOR", "#f2efe4"),
        P("leaf_color_a", "Colour A", "COLOR", "#2e4a2c"),
        P("leaf_color_b", "Colour B", "COLOR", "#5f7a55"),
        P("leaf_color_c", "Accent", "COLOR", "#a08a2e"),
        P("accent", "Accent Amount", "FLOAT", 0.3, 0.0, 1.0, "Share of balls in the accent colour"),
    ]),
    ("Sockets", [
        P("hang_points", "Hang Points", "INT", 0, 0, 40, "Empties under limbs for lanterns etc."),
        P("lanterns", "Lanterns", "INT", 0, 0, 40, "Cardboard lanterns hung from the limbs (baked into the mesh)"),
        P("lit_lanterns", "Lit Lanterns", "INT", 0, 0, 40, "How many of them glow (COLOR_1 mask)"),
        P("lantern_glow", "Glow Colour", "COLOR", "#ffb850"),
        P("hang_spacing", "Min Spacing", "FLOAT", 1.2, 0.2, 10.0, "Minimum distance between hang points"),
    ]),
    ("Bark Colour", [
        P("bark_color", "Bark", "COLOR", "#5a4636"),
        P("bark_color_b", "Bark B", "COLOR", "#6a4e3a"),
        P("two_tone", "Two-Tone Wrap", "FLOAT", 0.0, 0.0, 1.0, "Thread wrap in two colours, spiralling round each limb"),
        P("groove_color", "Grooves", "COLOR", "#241a13"),
        P("moss", "Moss", "FLOAT", 0.0, 0.0, 1.0, "Moss tint on top surfaces and the base"),
        P("moss_color", "Moss Colour", "COLOR", "#4a5d2a"),
    ]),
    ("Mesh", [
        P("detail", "Detail", "FLOAT", 1.0, 0.3, 3.0, "Scales ring and segment counts"),
    ]),
]

PRESETS = {
    "Fuzzy Ancient": {},
    "Lantern Tree": dict(trunk_height=4.2, trunk_radius=0.95, taper=0.3, lean=0.05, gnarl=0.6, kinks=0.3, wire=0.6,
                         strands=10, strand_depth=0.8, twist=0.9, flare=1.7, flare_height=1.4, roots=12,
                         root_length=4.8, root_rise=0.85, root_thickness=0.5, root_branches=1, splits=5,
                         split_angle=44, side_branches=2, crown_size=5.2, levels=2, branches=3, upward=0.3,
                         droop=0.35, limb_strands=4, branch_strands=2, foliage="STRANDS", strand_tufts=True,
                         strand_bunches=0.8, strand_count=5, strand_length=3.4, strand_radius=0.08, tuft_size=1.3,
                         tuft_density=1.5, tuft_balls=6, tuft_detail=1, tuft_lumps=0.25, tuft_leaves=2, beads=2, bead_size=0.07,
                         leaf_color_a="#3f8f86", leaf_color_b="#7fae96", leaf_color_c="#a8c8a0", accent=0.3,
                         bark_color="#8aa486", bark_color_b="#6e5038", two_tone=1.0, groove_color="#3e3a30",
                         hang_points=16, hang_spacing=1.2, lanterns=18, lit_lanterns=1, wire_tip=0.0),
    "Ember Twist": dict(trunk_height=2.6, trunk_radius=0.38, strands=5, strand_depth=0.85,
                        twist=1.6, lean=0.35, gnarl=1.4, kinks=0.8, flare=0.9, roots=6,
                        root_length=1.8, splits=3, split_angle=42, side_branches=2,
                        crown_size=2.6, levels=2, branches=3, upward=0.8, tuft_size=0.5,
                        tuft_balls=5, leaf_color_a="#6e2a12", leaf_color_b="#b2501c",
                        leaf_color_c="#d9902e", accent=0.4),
    "Ash Tree": dict(foliage="NONE", trunk_height=2.2, trunk_radius=0.32, strands=5,
                     strand_depth=0.9, twist=1.3, gnarl=1.2, kinks=0.6, flare=0.8, roots=6,
                     root_length=1.5, root_rise=0.8, splits=4, split_angle=28, side_branches=1,
                     crown_size=3.2, limb_strands=2, branches=3, branch_angle=35, levels=3,
                     upward=0.9, droop=0.0, spread=0.1, length_ratio=0.55,
                     bark_color="#2f2a28", groove_color="#141110"),
    "Elder Giant": dict(trunk_height=4.5, trunk_radius=1.2, taper=0.3, lean=0.05, gnarl=0.8,
                        strands=9, strand_depth=0.7, twist=0.5, burls=6, flare=1.4,
                        flare_height=1.6, roots=12, root_length=6.0, root_thickness=0.45,
                        root_branches=2, splits=4, split_angle=42, side_branches=3,
                        crown_size=7.5, branches=5, length_ratio=0.55, tuft_size=1.3,
                        tuft_balls=8, levels=2),
    "Gnarled Olive": dict(trunk_height=1.6, trunk_radius=0.4, taper=0.2, lean=0.3, gnarl=1.5,
                          kinks=1.2, strands=4, strand_depth=0.6, twist=1.4, burls=6,
                          burl_size=0.9, flare=0.7, roots=5, root_length=1.4, splits=3,
                          split_angle=45, side_branches=1, crown_size=2.6, branches=4,
                          branch_angle=50, upward=0.6, droop=0.1, tuft_size=0.45, tuft_balls=5,
                          leaf_color_a="#556846", leaf_color_b="#8a9a6a", leaf_color_c="#b8b48a",
                          accent=0.2, bark_color="#776b5e", groove_color="#38302a"),
    "Windswept": dict(wind=0.8, wind_dir=0.0, lean=0.3, gnarl=0.9, kinks=0.6, splits=2,
                      side_branches=3, crown_size=3.5, upward=0.15, droop=0.15, spread=0.1,
                      strands=4, twist=1.0, tuft_size=0.6),
    "Gloam Twisted": dict(trunk_height=2.6, trunk_radius=0.45, strands=6, strand_depth=0.85, twist=2.0,
                          wire=0.9, gnarl=1.4, kinks=0.9, flare=1.1, roots=7, root_length=2.8,
                          splits=3, split_angle=40, crown_size=3.6, levels=2, branches=3, upward=0.5,
                          tuft_size=0.6, tuft_balls=5, leaf_color_a="#3b2f6b", leaf_color_b="#5a3f9a",
                          leaf_color_c="#3fb8a8", accent=0.25, bark_color="#2e2840", groove_color="#141020",
                          moss=0.2, moss_color="#4a3d7a"),
    "Gloam Bare": dict(foliage="NONE", trunk_height=2.4, trunk_radius=0.38, strands=5, strand_depth=0.9,
                       twist=1.8, wire=0.95, gnarl=1.5, kinks=1.0, splits=4, split_angle=30, crown_size=3.4,
                       levels=3, branches=3, branch_angle=40, upward=0.7, bark_color="#2a2338",
                       groove_color="#110d1c"),
    "Wool Ball Tree": dict(trunk_height=2.2, trunk_radius=0.35, strands=6, twist=1.6, wire=0.9, levels=2,
                           splits=3, split_angle=35, side_branches=1, branches=2, crown_size=2.8, upward=0.8,
                           tuft_balls=1, tuft_size=0.75, tuft_detail=2, tuft_lumps=0.12, tuft_density=1.0,
                           roots=7, root_length=1.6, flare=0.8, leaf_color_a="#2e2f7a", leaf_color_b="#5a3f9a",
                           leaf_color_c="#2f8f8a", accent=0.4, bark_color="#3a2a40", groove_color="#1a1220"),
    "Plump Wool Tree": dict(trunk_height=2.0, trunk_radius=0.6, strands=3, strand_depth=0.95, twist=2.4,
                            wire=0.85, levels=2, splits=4, split_angle=30, side_branches=0, branches=2,
                            crown_size=2.2, upward=1.0, tuft_balls=1, tuft_size=1.25, tuft_detail=2,
                            tuft_lumps=0.12, roots=8, root_length=1.8, flare=1.0, leaf_color_a="#2e2f7a",
                            leaf_color_b="#3f5f9a", leaf_color_c="#2f8f8a", accent=0.4, bark_color="#3a2a40",
                            groove_color="#1a1220"),
    "Spire Wire Tree": dict(foliage="NONE", trunk_height=3.0, trunk_radius=0.25, strands=5, strand_depth=0.9,
                            twist=2.0, wire=1.0, wire_tip=0.25, gnarl=1.0, kinks=0.6, levels=3, splits=3,
                            split_angle=25, side_branches=2, branches=3, branch_angle=35, crown_size=2.8,
                            upward=1.0, droop=0.0, spread=0.1, roots=8, root_length=1.4, flare=0.7,
                            bark_color="#3a2a40", groove_color="#1a1220"),
    "Pine": dict(foliage="CONIFER", trunk_height=5.4, trunk_radius=0.15, taper=0.5, lean=0.04, gnarl=0.3,
                 kinks=0.1, wire=0.6, strands=5, twist=0.9, flare=0.6, roots=6, root_length=1.1, levels=1,
                 splits=1, split_angle=0.0, side_branches=0, crown_size=0.7, branches=0, upward=1.0, tiers=8,
                 crown_base=0.24, crown_width=1.7, tier_droop=0.7, scallops=11, scallop_depth=0.1,
                 leaf_color_a="#2f5a3a", leaf_color_b="#467a4e", bark_color="#3a342e", groove_color="#1a1612",
                 wire_tip=0.0),
    "Small Pine": dict(foliage="CONIFER", trunk_height=2.8, trunk_radius=0.1, taper=0.5, lean=0.03, gnarl=0.3,
                       kinks=0.1, wire=0.6, strands=4, twist=0.9, flare=0.6, roots=6, root_length=0.7, levels=1,
                       splits=1, split_angle=0.0, side_branches=0, crown_size=0.7, branches=0, upward=1.0, tiers=5,
                       crown_base=0.28, crown_width=1.05, tier_droop=0.65, scallops=10, scallop_depth=0.1,
                       leaf_color_a="#2f5a3a", leaf_color_b="#467a4e", bark_color="#3a342e",
                       groove_color="#1a1612", wire_tip=0.0),
    "Windswept Pine": dict(foliage="CONIFER", trunk_height=4.8, trunk_radius=0.15, taper=0.5, lean=0.4, wind=1.0,
                           gnarl=0.9, kinks=0.5, wire=0.8, strands=5, twist=1.4, flare=0.7, roots=7,
                           root_length=1.4, levels=1, splits=1, split_angle=0.0, side_branches=0, crown_size=0.6,
                           branches=0, upward=0.6, tiers=6, crown_base=0.36, crown_width=1.5, tier_droop=0.6,
                           scallops=9, scallop_depth=0.1, leaf_color_a="#2f5a3a", leaf_color_b="#467a4e",
                           bark_color="#3a342e", groove_color="#1a1612", wire_tip=0.0),
    "Snowy Pine": dict(foliage="CONIFER", trunk_height=5.0, trunk_radius=0.16, taper=0.5, lean=0.03, gnarl=0.3,
                       kinks=0.1, wire=0.6, strands=5, twist=0.9, flare=0.6, roots=5, root_length=0.9, levels=1,
                       splits=1, split_angle=0.0, side_branches=0, crown_size=0.7, branches=0, upward=1.0, tiers=6,
                       crown_base=0.12, crown_width=1.8, tier_droop=0.6, scallops=10, scallop_depth=0.08,
                       tier_snow=0.8, snow_mound=0.75, leaf_color_a="#24463a", leaf_color_b="#2f5a46",
                       bark_color="#3a342e", groove_color="#1a1612", wire_tip=0.0),
    "Lakeside Willow": dict(foliage="STRANDS", trunk_height=2.6, trunk_radius=0.22, taper=0.35, lean=0.35, gnarl=0.8,
                            kinks=0.4, wire=0.7, strands=5, twist=1.0, flare=0.7, roots=7, root_length=1.3,
                            root_thickness=0.4, levels=2, splits=3, split_angle=35, side_branches=1, crown_size=2.4,
                            branches=3, branch_angle=40, upward=0.5, droop=0.5, wire_tip=0.08, strand_bunches=2.0,
                            strand_count=9, strand_length=2.6, strand_radius=0.045, beads=3, bead_size=0.05,
                            leaf_color_a="#3f9e94", leaf_color_b="#62b8ac", leaf_color_c="#8ccfc4", accent=0.25,
                            bark_color="#a3b8a0", groove_color="#6e8a78"),
    "Mangrove": dict(foliage="TUFTS", trunk_height=2.4, trunk_radius=0.22, taper=0.3, lean=0.05, gnarl=0.6, kinks=0.3,
                     wire=0.7, strands=6, twist=0.8, flare=0.15, flare_height=0.4, roots=14, root_length=1.5,
                     root_thickness=0.38, root_height=0.42, root_branches=0, levels=2, splits=4, split_angle=32,
                     side_branches=0, crown_size=1.3, branches=2, upward=0.9, tuft_size=0.6, tuft_balls=8,
                     tuft_detail=2, tuft_lumps=0.22,
                     beads=3, bead_size=0.05, wire_tip=0.0, leaf_color_a="#2f8478", leaf_color_b="#6f9e86",
                     leaf_color_c="#4fa894", accent=0.3, bark_color="#8fa3b0", groove_color="#5c6e7a"),
    "Swamp Sage": dict(foliage="STRANDS", strand_style="LEAVES", trunk_height=2.6, trunk_radius=0.13, taper=0.3,
                       lean=0.05, gnarl=0.3, kinks=0.2, wire=0.8, strands=4, twist=0.8, flare=0.6, roots=6,
                       root_length=0.8, levels=1, splits=4, split_angle=38, side_branches=0, crown_size=1.6,
                       branches=0, upward=-0.2, droop=1.6, spread=0.5, wire_tip=0.0, strand_bunches=1.0,
                       strand_count=3, strand_length=1.7, strand_radius=0.03, leaf_size=0.42, beads=0,
                       leaf_color_a="#4fa8a4", leaf_color_b="#3f8f8c", leaf_color_c="#7cc4bc", accent=0.2,
                       bark_color="#9cb89c", groove_color="#6a8a70"),
    "Aqua Scrub": dict(foliage="TUFTS", trunk_height=1.4, trunk_radius=0.14, taper=0.35, lean=0.5, gnarl=1.4,
                       kinks=0.8, wire=0.8, strands=3, strand_depth=0.9, twist=2.6, flare=0.7, roots=6,
                       root_length=0.9, levels=2, splits=3, split_angle=45, side_branches=1, crown_size=1.2,
                       branches=2, upward=0.7, tuft_size=0.42, tuft_balls=4, beads=2, bead_size=0.035,
                       wire_tip=0.0, leaf_color_a="#3fa0a4", leaf_color_b="#7ab8a8", leaf_color_c="#8aa890",
                       accent=0.3, bark_color="#4a5a62", groove_color="#c8d4d0"),
    "Lake Coral": dict(foliage="TUFTS", trunk_height=0.18, trunk_radius=0.07, taper=0.3, lean=0.05, gnarl=0.5,
                       kinks=0.2, wire=0.2, strands=0, flare=0.0, roots=0, levels=2, splits=5, split_angle=30,
                       side_branches=0, crown_size=0.38, branches=2, branch_angle=30, length_ratio=0.55,
                       radius_ratio=0.75, upward=1.6, droop=0.0, spread=0.2, wire_tip=0.0, tuft_size=0.045,
                       tuft_balls=1, tuft_density=1.0, tuft_detail=1, tuft_lumps=0.05, burls=0, bark_roughness=0.02,
                       leaf_color_a="#f2efe4", leaf_color_b="#e8e6dc", leaf_color_c="#f2efe4", accent=0.0,
                       bark_color="#6cc0b8", groove_color="#4fa8a0", detail=0.8),
    "Meadow Shade Tree": dict(trunk_height=2.4, trunk_radius=0.42, taper=0.3, lean=0.1, gnarl=0.8, kinks=0.4, wire=0.7,
                              strands=7, twist=0.9, flare=1.1, roots=8, root_length=1.8, splits=4, split_angle=46,
                              side_branches=1, crown_size=3.0, levels=2, branches=2, upward=0.45, tuft_size=1.05,
                              tuft_balls=7, tuft_detail=1, tuft_lumps=0.25, tuft_flowers=1, tuft_leaves=2,
                              leaf_color_a="#3f8f7c", leaf_color_b="#6fa888", leaf_color_c="#8cbf9c", accent=0.3,
                              bark_color="#7e9a7c", bark_color_b="#6a5240", two_tone=0.8, groove_color="#3a3428",
                              wire_tip=0.0),
    "Fruit Tree": dict(trunk_height=1.6, trunk_radius=0.22, taper=0.3, lean=0.15, gnarl=1.1, kinks=0.5, wire=0.8,
                       strands=5, strand_depth=0.9, twist=2.2, flare=0.9, roots=7, root_length=1.1, splits=4,
                       split_angle=44, side_branches=1, crown_size=1.7, levels=2, branches=3, upward=0.5,
                       tuft_size=0.62, tuft_balls=7, tuft_detail=1, tuft_lumps=0.2, tuft_flowers=1, tuft_leaves=1,
                       beads=3, bead_size=0.075, bead_color="#d65a48", leaf_color_a="#3f8f7c",
                       leaf_color_b="#6fa888", leaf_color_c="#8cbf9c", accent=0.25, bark_color="#6a5442",
                       bark_color_b="#8a7058", two_tone=0.6, groove_color="#2e241c", wire_tip=0.0),
    "Young Sapling": dict(foliage="LEAVES", trunk_height=1.1, trunk_radius=0.05, taper=0.4, lean=0.1, gnarl=0.6,
                          kinks=0.4, wire=0.8, strands=0, flare=0.0, roots=6, root_length=0.5, root_thickness=0.6,
                          splits=3, split_angle=34, side_branches=1, crown_size=0.65, levels=2, branches=2,
                          upward=0.8, leaf_size=0.16, leaves_per_twig=3, wire_tip=0.03, leaf_color_a="#4fa088",
                          leaf_color_b="#7cb894", leaf_color_c="#9cc8a4", accent=0.2, bark_color="#9cb89c",
                          bark_color_b="#6e5a48", two_tone=0.5, groove_color="#4a5a48"),
    "Tree Stump": dict(stump=True, foliage="NONE", trunk_height=0.55, trunk_radius=0.42, taper=0.1, lean=0.02,
                       gnarl=0.3, wire=0.6, strands=8, twist=0.9, flare=1.5, flare_height=0.5, roots=9,
                       root_length=1.4, root_rise=0.8, bark_color="#7a6048", bark_color_b="#8aa486", two_tone=0.5,
                       groove_color="#2e241c", moss_color="#6f9e5c", wire_tip=0.0),
    "Charred Ash Tree": dict(foliage="NONE", trunk_height=1.6, trunk_radius=0.2, taper=0.4, lean=0.1, gnarl=1.0, kinks=0.6,
                             wire=0.9, strands=5, twist=1.4, flare=1.0, roots=7, root_length=1.3, levels=3, splits=3,
                             split_angle=34, side_branches=1, crown_size=1.6, branches=2, branch_angle=34, upward=0.9,
                             wire_tip=0.14, tip_glow=1.0, tip_color="#ff8a2a", bark_color="#3a3432",
                             groove_color="#1e1a18", two_tone=0.0),
    "Cinder Shrub": dict(trunk_height=0.5, trunk_radius=0.1, taper=0.3, lean=0.05, gnarl=0.8, wire=0.7, strands=3,
                         twist=1.0, flare=0.4, roots=0, levels=2, splits=5, split_angle=30, side_branches=0, crown_size=0.7,
                         branches=1, upward=1.0, tuft_size=0.33, tuft_balls=5, tuft_detail=1, tuft_lumps=0.25, beads=5,
                         bead_size=0.035, bead_color="#f0a030", leaf_color_a="#4a4442", leaf_color_b="#8a4a32",
                         leaf_color_c="#5a5250", accent=0.3, bark_color="#3a3432", groove_color="#1e1a18", wire_tip=0.0),
}

_STEPS = (28, 14, 9, 6, 4)
_RADIAL = (32, 12, 8, 6, 4)


class Branch:
    __slots__ = ("level", "root", "pts", "rad", "s", "frames", "length", "r0", "parent_r",
                 "cords", "cord_depth", "phase0", "burls", "terminal", "uid")

    def __init__(self, level, root=False):
        self.level, self.root = level, root
        self.pts, self.rad, self.s, self.frames = [], [], [], []
        self.length = self.r0 = self.parent_r = 0.0
        self.cords, self.cord_depth, self.phase0 = 0, 0.0, 0.0
        self.burls, self.terminal, self.uid = [], False, 0


def _frames(pts):
    """Parallel-transport frames (T, N, B) with B = T x N."""
    n = len(pts)
    out = []
    N = None
    for i in range(n):
        if n == 1:
            T = Vector((0, 0, 1))
        elif i == 0:
            T = pts[1] - pts[0]
        elif i == n - 1:
            T = pts[-1] - pts[-2]
        else:
            T = pts[i + 1] - pts[i - 1]
        if T.length < 1e-9:
            T = out[-1][0].copy() if out else Vector((0, 0, 1))
        T.normalize()
        if N is None:
            N = perpendicular(T)
        else:
            N = N - T * N.dot(T)
            if N.length < 1e-6:
                N = perpendicular(T)
            N.normalize()
        out.append((T, N.copy(), T.cross(N)))
    return out


class Rope:
    """Outline of K cords of radius a whose centres sit on a circle of radius rho.
    Outer radius is 1 when spread == 0; a web of radius `core` fills between cords."""

    def __init__(self, k, depth):
        self.k = k
        if k <= 1:
            return
        o = 1.0 + (1.0 - depth) * 1.3          # overlap of neighbouring cords
        a_rel = math.sin(math.pi / k) * o
        self.rho = 1.0 / (1.0 + a_rel)
        self.a = self.rho * a_rel
        self.core = self.rho * (0.5 + 0.45 * (1.0 - depth))
        self.step = TAU / k

    def radius(self, th, phase, spread=0.0):
        """Returns (radius multiplier, groove 0..1)."""
        if self.k <= 1:
            return 1.0, 0.0
        rho = self.rho * (1.0 + spread * 0.85)
        a = self.a * (1.0 + spread * 0.3)
        core = self.core * (1.0 + spread * 0.35)
        x = (th - phase) / self.step
        k0 = math.floor(x)
        best = core
        for kk in (k0, k0 + 1):
            d = (x - kk) * self.step
            sd = rho * math.sin(d)
            if -a < sd < a:
                v = rho * math.cos(d) + math.sqrt(a * a - sd * sd)
                if v > best:
                    best = v
        top = rho + a
        groove = clamp(1.0 - (best - core) / max(1e-6, top - core))
        return best, groove

    def angle(self, idx, phase):
        return phase + idx * self.step if self.k > 1 else phase


def generate(p):
    rng = random.Random(int(p.seed))
    wn = Noise(p.seed)          # growth wander
    bn = Noise(p.seed + 31)     # bark lumps
    cn = Noise(p.seed + 57)     # colour
    up = Vector((0, 0, 1))
    levels = int(p.levels)
    R = p.trunk_radius
    twist_rate = p.twist * TAU / max(0.5, p.trunk_height)
    wa = math.radians(p.wind_dir)
    wind_vec = Vector((math.cos(wa), math.sin(wa), 0.0))
    uid_counter = [0]
    min_r = max(0.004, R * 0.025)
    trunk_rope = Rope(int(p.strands), p.strand_depth)

    def steps_for(level):
        return max(3, int(round(_STEPS[min(level, 4)] * p.detail)))

    def radial_for(level):
        return max(3, int(round(_RADIAL[min(level, 4)] * p.detail)))

    # ------------------------------------------------------------------ growth
    def grow(b, start, d, length, r0, r1, steps, gnarl, kinks):
        uid_counter[0] += 1
        b.uid = uid_counter[0]
        b.length, b.r0 = length, r0
        step = length / steps
        pos, d = start.copy(), d.normalized()
        off = rng.uniform(0.0, 500.0)
        lvl_f = b.level / max(1, levels)
        kink_p = kinks * 1.4 / steps
        k = 1.0 / steps
        wire = p.wire
        acc = Vector((0.0, 0.0, 0.0))          # change saved up for the next wire bend
        pending = None                         # second half of a bend (rounds the corner)
        since, next_bend = 0, rng.randint(2, 4)
        for i in range(steps + 1):
            t = i / steps
            r = r1 + (r0 - r1) * (1.0 - t)
            b.pts.append(pos.copy())
            b.rad.append(r)
            b.s.append(i * step)
            if i == steps:
                break
            w = wn.vec(off + t * p.gnarl_freq * 1.6, off * 0.37, 3.7 * b.level)
            w -= d * w.dot(d)
            delta = w * (gnarl * 2.6 * k)
            if kink_p > 0 and rng.random() < kink_p and 0.1 < t < 0.9:
                q = random_unit(rng)
                q -= d * q.dot(d)
                if q.length > 1e-6:
                    a = rng.uniform(0.3, 0.75)
                    d = d * math.cos(a) + q.normalized() * math.sin(a)
            if b.level == 0:
                delta = delta + up * (0.9 * k)
            else:
                delta.z += p.upward * 1.4 * k * (0.6 + t)          # tips curl up more
                delta.z -= p.droop * (0.25 + lvl_f) * 1.6 * k
                h = Vector((pos.x, pos.y, 0.0))
                if h.length > 1e-3:
                    delta = delta + h.normalized() * (p.spread * 1.4 * k)
            if p.wind > 0:
                delta = delta + wind_vec * (p.wind * (0.25 + lvl_f) * 1.6 * k)
            d = d + delta * (1.0 - wire)
            acc = acc + delta * wire
            since += 1
            if pending is not None:
                d = d + pending
                pending = None
            elif wire > 0 and since >= next_bend and t < 0.95:
                q = random_unit(rng)
                q -= d * q.dot(d)
                kick = q.normalized() * math.tan(math.radians(rng.uniform(8.0, 30.0))) * wire if q.length > 1e-6 else q
                total = acc + kick
                d = d + total * 0.5
                pending = total * 0.5
                acc = Vector((0.0, 0.0, 0.0))
                since, next_bend = 0, rng.randint(2, 5)
            d.normalize()
            if pos.z + d.z * step < r * 1.5 and d.z < 0.2:
                d.z = 0.2
                d.normalize()
            pos = pos + d * step
        b.frames = _frames(b.pts)

    def grow_root(b, start, d, length, r0, r1, steps):
        uid_counter[0] += 1
        b.uid = uid_counter[0]
        b.length, b.r0 = length, r0
        step = length / steps
        pos, d = start.copy(), d.normalized()
        off = rng.uniform(0.0, 500.0)
        k = 1.0 / steps
        for i in range(steps + 1):
            t = i / steps
            r = r1 + (r0 - r1) * (1.0 - t) ** 0.85
            b.pts.append(pos.copy())
            b.rad.append(r)
            b.s.append(i * step)
            if i == steps:
                break
            w = wn.vec(off + t * 2.2, off * 0.5, 9.1)
            w.z = 0.0
            d = d + w * (max(0.6, p.gnarl) * 2.2 * k * (1.0 - p.wire))
            if p.wire > 0 and i % 3 == 2 and t < 0.9:
                side = Vector((-d.y, d.x, 0.0))
                if side.length > 1e-6:
                    d = d + side.normalized() * (math.tan(math.radians(rng.uniform(-28.0, 28.0))) * p.wire)
            # centre height: partly above the soil, undulating, diving under at the tip
            target = (r * (p.root_rise * 1.4 - 0.6)
                      + r * 0.3 * p.root_rise * (1.0 - t) * wn.n(off + t * 2.5, 5.0, 1.0)
                      - r0 * 1.3 * smoothstep(0.45, 1.0, t))
            nxt = pos.z + d.z * step
            if nxt < target:
                d.z = clamp((target - pos.z) / step, -0.8, 0.5)
            else:
                d.z -= 3.5 * k
            hz = Vector((d.x, d.y, 0.0))
            if 1e-6 < hz.length < 0.3:
                d = d + hz.normalized() * 0.3
            d.normalize()
            pos = pos + d * step
        b.frames = _frames(b.pts)

    def child(parent, idx, dirv, length, r0, level):
        r0 = min(r0, parent.rad[idx] * 0.9)
        if r0 < min_r or length < 0.05:
            return None
        c = Branch(level)
        c.parent_r = parent.rad[idx]
        r1 = max(min_r * 0.6, r0 * lerp(0.25 if level >= levels else 0.4, 0.75, p.wire))
        grow(c, parent.pts[idx], dirv, length, r0, r1, steps_for(level), p.gnarl, p.kinks)
        return c

    def spawn(b):
        kids = []
        L = b.level + 1
        n = len(b.pts)
        if b.level == 0:
            top = n - 1
            T, N, B = b.frames[top]
            ns = int(p.splits)
            phase_top = twist_rate * b.s[top] + b.phase0
            az0 = rng.uniform(0.0, TAU)
            for kk in range(ns):
                if trunk_rope.k > 1 and ns > 1:   # leave from a cord
                    az = trunk_rope.angle(int(round(kk * trunk_rope.k / ns)) % trunk_rope.k, phase_top)
                    az += rng.uniform(-0.15, 0.15)
                else:
                    az = az0 + TAU * kk / ns + rng.uniform(-0.3, 0.3) * TAU / ns
                if ns > 1:
                    ang = math.radians(p.split_angle) * rng.uniform(0.75, 1.2)
                    r0 = b.rad[top] * ns ** (-1.0 / 2.6) * rng.uniform(0.95, 1.1)
                else:
                    ang = math.radians(p.split_angle) * 0.25
                    r0 = b.rad[top] * 0.95
                dirv = T * math.cos(ang) + (N * math.cos(az) + B * math.sin(az)) * math.sin(ang)
                length = p.crown_size * rng.uniform(0.8, 1.15)
                c = child(b, max(0, top - 2), dirv, length, r0, L)
                if c:
                    kids.append(c)
            nsb = int(p.side_branches)
            for kk in range(nsb):
                u = (kk + rng.uniform(0.2, 0.8)) / nsb
                t = lerp(max(p.branch_start, 0.35), 0.9, u)
                idx = int(t * (n - 1))
                T, N, B = b.frames[idx]
                az = rng.uniform(0.0, TAU)
                ang = math.radians(lerp(p.branch_angle, 80.0, 0.4)) * rng.uniform(0.85, 1.15)
                dirv = T * math.cos(ang) + (N * math.cos(az) + B * math.sin(az)) * math.sin(ang)
                r0 = b.rad[idx] * p.radius_ratio * 0.75 * rng.uniform(0.8, 1.1)
                length = p.crown_size * lerp(0.75, 0.45, u) * rng.uniform(0.8, 1.2)
                c = child(b, idx, dirv, length, r0, L)
                if c:
                    kids.append(c)
            return kids
        cnt = int(p.branches)
        if cnt <= 0:
            return kids
        cnt = max(1, int(round(cnt * rng.uniform(0.75, 1.25))))
        az = rng.uniform(0.0, TAU)
        for kk in range(cnt):
            u = (kk + rng.uniform(0.15, 0.85)) / cnt
            t = lerp(p.branch_start, 0.97, u)
            idx = min(n - 1, max(1, int(round(t * (n - 1)))))
            T, N, B = b.frames[idx]
            az += 2.39996 + rng.uniform(-0.4, 0.4)
            ang = math.radians(p.branch_angle) * rng.uniform(0.7, 1.25)
            dirv = T * math.cos(ang) + (N * math.cos(az) + B * math.sin(az)) * math.sin(ang)
            length = b.length * p.length_ratio * lerp(1.0, 0.55, u) * rng.uniform(0.8, 1.2)
            r0 = b.rad[idx] * p.radius_ratio * rng.uniform(0.85, 1.1)
            c = child(b, idx, dirv, length, r0, L)
            if c:
                kids.append(c)
        return kids

    # trunk
    la = rng.uniform(0.0, TAU)
    lean_vec = Vector((math.cos(la), math.sin(la), 0.0))
    if p.wind > 0:
        lean_vec = (lean_vec * max(0.0, 1.0 - p.wind) + wind_vec * min(1.0, p.wind)).normalized()
    trunk = Branch(0)
    sink = 0.25 * R
    grow(trunk, Vector((0.0, 0.0, -sink)), up + lean_vec * p.lean, p.trunk_height + sink,
         R, R * (1.0 - p.taper), steps_for(0), p.gnarl * 0.5, p.kinks * 0.4)
    trunk.cords, trunk.cord_depth = int(p.strands), p.strand_depth
    trunk.phase0 = rng.uniform(0.0, TAU)

    branches = [trunk]
    queue = [trunk]
    while queue:
        b = queue.pop()
        if b.level >= levels or (p.stump and b.level == 0):
            b.terminal = True
            continue
        kids = spawn(b)
        if not kids:
            b.terminal = True
        for c in kids:
            if c.level == 1:
                c.cords, c.cord_depth = int(p.limb_strands), p.strand_depth * 0.85
            elif c.level == 2 and c.level < levels:
                c.cords, c.cord_depth = int(p.branch_strands), p.strand_depth * 0.8
            c.phase0 = rng.uniform(0.0, TAU)
        branches.extend(kids)
        queue.extend(kids)

    # roots: one per cord (then extras between cords) so the splayed cords become roots
    nroots = int(p.roots)
    if nroots > 0:
        gi = 0
        target_s = sink + p.flare_height * 0.3
        while gi < len(trunk.s) - 1 and trunk.s[gi] < target_s:
            gi += 1
        T, N, B = trunk.frames[gi]
        phase = twist_rate * trunk.s[gi] + trunk.phase0
        kc = trunk_rope.k
        angles = []
        if kc > 1:
            prim = min(nroots, kc)
            for kk in range(prim):
                angles.append((trunk_rope.angle(int(round(kk * kc / prim)) % kc, phase), 1.0))
            extra = nroots - prim
            for kk in range(extra):
                angles.append((trunk_rope.angle(int(round(kk * kc / extra)) % kc, phase)
                               + trunk_rope.step * 0.5, 0.7))
        else:
            a0 = rng.uniform(0.0, TAU)
            angles = [(a0 + TAU * kk / nroots + rng.uniform(-0.3, 0.3), 1.0) for kk in range(nroots)]
        base = trunk.pts[0]
        for th, scale in (angles if p.root_height > 0 else ()):
            # prop roots: leave the trunk part way up and arch out and down to the ground (mangrove)
            th += rng.uniform(-0.08, 0.08)
            rd = N * math.cos(th) + B * math.sin(th)
            h = Vector((rd.x, rd.y, 0.0))
            h = h.normalized() if h.length > 1e-6 else Vector((1, 0, 0))
            sh = trunk.s[-1] * p.root_height * rng.uniform(0.45, 1.0)
            gi2 = 0
            while gi2 < len(trunk.s) - 1 and trunk.s[gi2] < sh:
                gi2 += 1
            start = trunk.pts[gi2] + h * (trunk.rad[gi2] * 0.6)
            reach = p.root_length * rng.uniform(0.7, 1.15) * (0.75 + 0.25 * scale) + trunk.rad[gi2]
            end = Vector((base.x, base.y, -0.06)) + h * reach
            r0 = R * p.root_thickness * rng.uniform(0.8, 1.1) * scale
            rt = Branch(1, root=True)
            uid_counter[0] += 1
            rt.uid = uid_counter[0]
            P1 = start.lerp(end, 0.38)
            P1.z = start.z + 0.12 * reach
            steps = steps_for(1) + 6
            pos = start
            for i in range(steps + 1):
                t = i / steps
                q = start * (1 - t) ** 2 + P1 * (2 * (1 - t) * t) + end * (t * t)
                if p.wire > 0 and 0 < i < steps:
                    side = h.cross(up)
                    q = q + side * (wn.n(th * 5.0, t * 3.0, 2.0) * 0.12 * reach * p.wire * math.sin(math.pi * t))
                rt.pts.append(q)
                rt.rad.append(max(min_r * 0.6, r0 * (0.35 + 0.65 * (1.0 - t) ** 0.6)))
                rt.s.append(0.0 if i == 0 else rt.s[-1] + (q - rt.pts[-2]).length)
            rt.length, rt.r0 = rt.s[-1], r0
            rt.frames = _frames(rt.pts)
            rt.phase0 = rng.uniform(0.0, TAU)
            branches.append(rt)
        for th, scale in (angles if p.root_height <= 0 else ()):
            th += rng.uniform(-0.05, 0.05)
            rd = N * math.cos(th) + B * math.sin(th)
            h = Vector((rd.x, rd.y, 0.0))
            h = h.normalized() if h.length > 1e-6 else Vector((1, 0, 0))
            start = Vector((base.x, base.y, 0.0)) + h * (R * 0.35) + up * (R * 0.8 + p.flare_height * 0.3)
            dirv = h * math.cos(0.75) - up * math.sin(0.75)
            length = p.root_length * rng.uniform(0.7, 1.25) * (0.65 + 0.35 * scale)
            r0 = R * p.root_thickness * rng.uniform(0.85, 1.1) * scale
            rt = Branch(1, root=True)
            grow_root(rt, start, dirv, length, r0, max(min_r * 0.6, r0 * 0.08), steps_for(1) + 4)
            rt.phase0 = rng.uniform(0.0, TAU)
            branches.append(rt)
            for _ in range(int(p.root_branches)):
                if length < 0.6:
                    break
                idx = int(len(rt.pts) * rng.uniform(0.3, 0.65))
                T2 = rt.frames[idx][0]
                side = T2.cross(up).normalized() * (1 if rng.random() < 0.5 else -1)
                a = rng.uniform(0.45, 0.95)
                cd = T2 * math.cos(a) + side * math.sin(a)
                sub = Branch(2, root=True)
                r0s = rt.rad[idx] * rng.uniform(0.5, 0.7)
                grow_root(sub, rt.pts[idx], Vector((cd.x, cd.y, -0.1)),
                          length * rng.uniform(0.35, 0.55), r0s, max(min_r * 0.6, r0s * 0.1),
                          steps_for(2) + 2)
                branches.append(sub)

    # burls
    for b in branches:
        if b.root or b.level > 1:
            continue
        nb = int(p.burls) if b.level == 0 else int(p.burls) // 2
        for _ in range(nb):
            sb = b.length * rng.uniform(0.12, 0.85)
            size = p.burl_size * b.r0 * rng.uniform(0.6, 1.4)
            b.burls.append((sb, rng.uniform(0.0, TAU), max(size, 1e-3), rng.uniform(0.12, 0.3)))

    # ------------------------------------------------------------------ tubes
    verts, groove, faces, uvs = [], [], [], []
    bark_mats = []
    tone_map = {}
    tip_map = {}
    glow_map = {}

    def tube(b):
        n = len(b.pts)
        is_trunk = b.level == 0 and not b.root
        rope = trunk_rope if is_trunk else Rope(b.cords, b.cord_depth)
        if is_trunk:
            Rn = max(radial_for(0), int(rope.k * 8 * p.detail))
        elif b.root:
            Rn = radial_for(b.level) if b.level > 1 else max(8, radial_for(1))
        elif rope.k > 1:
            Rn = max(radial_for(b.level), int(rope.k * 6 * p.detail))
        else:
            Rn = radial_for(b.level)
        cs = [math.cos(TAU * j / Rn) for j in range(Rn)]
        sn = [math.sin(TAU * j / Rn) for j in range(Rn)]
        A = 1.4 + b.r0 * 4.0
        along = 0.5 / (2.0 * b.r0 + 0.3)
        rough = p.bark_roughness * (0.8 if b.root else 1.0 / (1.0 + b.level * 0.5))
        u_rep = max(1, int(round(TAU * b.r0 / 1.2)))
        v_den = TAU * b.r0 / u_rep
        base = len(verts)
        fh = max(0.05, p.flare_height)
        bare_from = (b.length - p.wire_tip) if (p.wire_tip > 0 and b.terminal and not b.root and b.level > 0) else None
        for i in range(n):
            c = b.pts[i]
            T, N, B = b.frames[i]
            r, s = b.rad[i], b.s[i]
            phase = twist_rate * s + b.phase0
            mult, spread = 1.0, 0.0
            if is_trunk:
                e = math.exp(-max(0.0, s - sink) / fh)
                if rope.k > 1:
                    spread = p.flare * e
                else:
                    mult = 1.0 + p.flare * e
            elif b.root:
                mult = 1.0 + 0.25 * math.exp(-s / (b.r0 * 2.0 + 1e-4))
            else:
                pr = b.parent_r * 0.6
                mult = 1.0 + 0.3 * smoothstep(0.0, pr + 1e-4, s) * math.exp(-max(0.0, s - pr) / (b.r0 * 1.2 + 1e-4))
            fin = 1.0 * math.exp(-s / (b.r0 * 4.0 + 1e-4)) if b.root and b.level == 1 else 0.0
            for j in range(Rn):
                th = TAU * j / Rn
                rm, g = rope.radius(th, phase, spread)
                tb = th + phase
                ca, sa = math.cos(tb), math.sin(tb)
                lump = bn.n(ca * A + b.uid * 13.1, sa * A, s * along) if rough > 0 else 0.0
                burl = 0.0
                for sb, tb0, size, amp in b.burls:
                    ds = (s - sb) / size
                    if -3.0 < ds < 3.0:
                        dth = (th - tb0 + math.pi) % TAU - math.pi
                        burl += amp * math.exp(-(ds * ds + (dth * r / size) ** 2) * 1.5)
                rr = r * mult * rm * (1.0 + burl) * (1.0 + rough * lump)
                if bare_from is not None and s > bare_from:
                    rr = r * 0.55                       # the wrapping stops: thinner bare wire
                    if p.tip_glow > 0:
                        tip_map[len(verts)] = 1.0
                o = (N * cs[j] + B * sn[j]) * rr
                if fin > 0.0:
                    o.z *= 1.0 + fin
                if p.two_tone > 0:
                    tone_map[len(verts)] = smoothstep(-0.35, 0.35, math.cos(
                        math.pi * (th - phase) / (rope.step if rope.k > 1 else math.pi) + math.pi * (b.uid % 2)))
                verts.append(c + o)
                groove.append(clamp(g * 0.85 - burl * 0.6 + max(0.0, -lump) * rough * 4.0))
        vco = [s / v_den for s in b.s]
        for i in range(n - 1):
            r0i, r1i = base + i * Rn, base + (i + 1) * Rn
            for j in range(Rn):
                j2 = (j + 1) % Rn
                faces.append((r0i + j, r0i + j2, r1i + j2, r1i + j))
                bark_mats.append(2 if (bare_from is not None and 0.5 * (b.s[i] + b.s[i + 1]) > bare_from) else 0)
                u0, u1 = j / Rn * u_rep, (j + 1) / Rn * u_rep
                uvs.extend(((u0, vco[i]), (u1, vco[i]), (u1, vco[i + 1]), (u0, vco[i + 1])))
        # rounded tip
        T = b.frames[-1][0]
        last = base + (n - 1) * Rn
        tip = len(verts)
        verts.append(b.pts[-1] + T * (b.rad[-1] * lerp(0.7, 0.2, p.wire)))   # wire ends are cut blunt
        groove.append(0.2)
        for j in range(Rn):
            j2 = (j + 1) % Rn
            faces.append((last + j, last + j2, tip))
            bark_mats.append(2 if bare_from is not None else 0)
            u0, u1 = j / Rn * u_rep, (j + 1) / Rn * u_rep
            uvs.extend(((u0, vco[-1]), (u1, vco[-1]), ((u0 + u1) * 0.5, vco[-1] + 0.12)))
        # start cap (hidden inside the parent / under the soil; keeps the mesh closed)
        bot = len(verts)
        verts.append(b.pts[0] - b.frames[0][0] * (0.02 if is_trunk else b.rad[0] * 0.3))
        groove.append(0.5)
        for j in range(Rn):
            j2 = (j + 1) % Rn
            faces.append((base + j2, base + j, bot))
            bark_mats.append(0)
            uvs.extend(((0.0, 0.0), (0.0, 0.0), (0.0, 0.0)))

    for b in branches:
        tube(b)
    n_bark_verts = len(verts)
    n_bark_faces = len(faces)
    mats = list(bark_mats)
    smooth = [True] * n_bark_faces

    # ------------------------------------------------------------------ foliage
    leaf_cols = []
    if (p.foliage == "TUFTS" or (p.foliage == "STRANDS" and p.strand_tufts)) and p.tuft_density > 0:
        anchors = []
        for b in branches:
            if b.root or not b.terminal or b.level == 0:
                continue
            cnt = int(math.floor(p.tuft_density + rng.random()))
            T = b.frames[-1][0]
            for kk in range(cnt):
                if kk == 0:
                    pos = b.pts[-1] + T * (p.tuft_size * 0.25)
                else:
                    t = rng.uniform(0.45, 0.85)
                    idx = int(t * (len(b.pts) - 1))
                    pos = b.pts[idx] + random_unit(rng) * (p.tuft_size * 0.3)
                anchors.append((pos, p.tuft_size * rng.uniform(0.8, 1.2)))
        if anchors:
            ln = Noise(p.seed + 77)
            cen = Vector((0, 0, 0))
            for a, _ in anchors:
                cen += a
            cen /= len(anchors)
            bv, bf = icosphere(int(p.tuft_detail))
            pal = (to_rgb(p.leaf_color_a), to_rgb(p.leaf_color_b), to_rgb(p.leaf_color_c))
            nballs = int(p.tuft_balls)
            for ti, (a, size) in enumerate(anchors):
                # ball layout: one core ball, the rest on the upper/outer shell
                out = a - cen
                out.z = 0.0
                out = out.normalized() if out.length > 1e-6 else Vector((1, 0, 0))
                balls = [(a, size * 0.62)]
                for _ in range(nballs - 1):
                    d = random_unit(rng)
                    d.z = abs(d.z) * 0.8 - 0.15
                    d = (d + out * 0.35).normalized()
                    balls.append((a + d * size * rng.uniform(0.4, 0.55), size * rng.uniform(0.38, 0.55)))
                for bi, (bc, br) in enumerate(balls):
                    roll = rng.random()
                    col = pal[2] if roll < p.accent else (pal[0] if rng.random() < 0.5 else pal[1])
                    col = col * rng.uniform(0.9, 1.08)
                    rot = Matrix.Rotation(rng.uniform(0, TAU), 3, random_unit(rng))
                    off = (ti * 31 + bi) * 3.17
                    vbase = len(verts)
                    dirs = []
                    for x, y, z in bv:
                        dv = rot @ Vector((x, y, z))
                        rr = 1.0 + p.tuft_lumps * ln.n(dv.x * 2.2 + off, dv.y * 2.2, dv.z * 2.2)
                        v = bc + Vector((dv.x, dv.y, dv.z * 0.9)) * (br * rr)
                        verts.append(v)
                        dirs.append((x, y, z))
                        w = v - cen
                        w = w.normalized() if w.length > 1e-6 else up
                        sh = 0.8 + 0.2 * clamp(w.dot(dv) * 0.5 + 0.5)
                        leaf_cols.append(col * sh)
                    # sphere UVs in the ball's own frame, ~1 repeat per 1.2 m like the bark
                    reps = max(1, int(round(TAU * br / 1.2)))
                    for t0, t1, t2 in bf:
                        faces.append((vbase + t0, vbase + t1, vbase + t2))
                        tri_uv = []
                        for tt in (t0, t1, t2):
                            x, y, z = dirs[tt]
                            tri_uv.append([math.atan2(y, x) / TAU + 0.5, math.acos(clamp(z, -1, 1)) / math.pi])
                        us = [q[0] for q in tri_uv]
                        if max(us) - min(us) > 0.5:          # fix the wrap seam per face
                            for q in tri_uv:
                                if q[0] < 0.5:
                                    q[0] += 1.0
                        for q in tri_uv:
                            uvs.append((q[0] * reps, q[1] * reps * 0.5))
                        mats.append(1)
                        smooth.append(True)

    bead_v, bead_f = icosphere(1)
    bead_c = to_rgb(p.bead_color)

    def bead(center, rad):
        vb = len(verts)
        for x, y, z in bead_v:
            verts.append(center + Vector((x, y, z)) * rad)
            leaf_cols.append(bead_c * (0.92 + 0.08 * max(0.0, z)))
        for t0, t1, t2 in bead_f:
            faces.append((vb + t0, vb + t1, vb + t2))
            for tt in (t0, t1, t2):
                x, y, z = bead_v[tt]
                uvs.append((math.atan2(y, x) / TAU + 0.5, math.acos(clamp(z, -1, 1)) / math.pi))
            mats.append(5)
            smooth.append(True)

    def felt_leaf(c, axis, out, size, col, mat=1):
        """A stuffed felt leaf: a lens with an elliptical cross-section, pointed at both ends."""
        axis = axis.normalized()
        side = axis.cross(out)
        side = side.normalized() if side.length > 1e-6 else axis.orthogonal().normalized()
        nrm = side.cross(axis).normalized()
        m_ = 6
        rings = (0.12, 0.3, 0.5, 0.7, 0.88)
        vb = len(verts)
        verts.append(c)
        leaf_cols.append(col * 0.9)
        for u in rings:
            w = size * 0.22 * math.sin(math.pi * u) ** 0.8
            th_ = size * 0.06 * math.sin(math.pi * u) ** 0.6
            q = c + axis * (size * u)
            for j in range(m_):
                a_ = TAU * j / m_
                verts.append(q + side * (w * math.cos(a_)) + nrm * (th_ * math.sin(a_)))
                leaf_cols.append(col * (0.88 + 0.14 * max(0.0, math.sin(a_))))
        verts.append(c + axis * size)
        leaf_cols.append(col * 0.9)
        tip = len(verts) - 1
        for j in range(m_):
            j2 = (j + 1) % m_
            faces.append((vb, vb + 1 + j2, vb + 1 + j)); uvs.extend(((0.5, 0.0), (j2 / m_, 0.1), (j / m_, 0.1)))
            mats.append(mat); smooth.append(True)
        for r_ in range(len(rings) - 1):
            for j in range(m_):
                j2 = (j + 1) % m_
                a0 = vb + 1 + r_ * m_
                faces.append((a0 + j, a0 + j2, a0 + m_ + j2, a0 + m_ + j))
                uvs.extend(((j / m_, rings[r_]), (j2 / m_, rings[r_]), (j2 / m_, rings[r_ + 1]), (j / m_, rings[r_ + 1])))
                mats.append(mat); smooth.append(True)
        last = vb + 1 + (len(rings) - 1) * m_
        for j in range(m_):
            j2 = (j + 1) % m_
            faces.append((last + j, last + j2, tip)); uvs.extend(((j / m_, 0.9), (j2 / m_, 0.9), (0.5, 1.0)))
            mats.append(mat); smooth.append(True)

    ico0 = icosphere(0)

    def blob(center, rad, col, mat, squash=None):
        """Small low-poly felt blob (petal, flower centre); squash = (axis, factor)."""
        vb = len(verts)
        bv0, bf0 = ico0
        for x, y, z in bv0:
            d = Vector((x, y, z))
            if squash is not None:
                ax, f = squash
                d = d - ax * (d.dot(ax) * (1.0 - f))
            verts.append(center + d * rad)
            leaf_cols.append(col * (0.92 + 0.08 * max(0.0, z)))
        for t0, t1, t2 in bf0:
            faces.append((vb + t0, vb + t1, vb + t2))
            uvs.extend(((0.0, 0.0), (1.0, 0.0), (0.5, 1.0)))
            mats.append(mat)
            smooth.append(True)

    def flower(c, nrm, size):
        nrm = nrm.normalized()
        t1 = nrm.orthogonal().normalized()
        t2 = nrm.cross(t1)
        fc, cc = to_rgb(p.flower_color), to_rgb(p.flower_center)
        ph = rng.uniform(0.0, TAU)
        for k in range(5):
            a = ph + TAU * k / 5
            d = t1 * math.cos(a) + t2 * math.sin(a)
            blob(c + d * (size * 0.55), size * 0.42, fc * rng.uniform(0.95, 1.05), 6, squash=(nrm, 0.3))
        blob(c + nrm * (size * 0.12), size * 0.3, cc, 6)

    if (p.tuft_flowers > 0 or p.tuft_leaves > 0) and p.tuft_density > 0 and p.foliage in ("TUFTS", "STRANDS"):
        nfol = len(verts) - n_bark_verts
        if nfol > 0:
            fv = verts[n_bark_verts:]
            cen = Vector((0, 0, 0))
            for v in fv[::7]:
                cen += v
            cen /= len(fv[::7])
            n_t = max(1, nfol // (len(icosphere(int(p.tuft_detail))[0]) * max(1, int(p.tuft_balls))))
            pal_l = (to_rgb(p.leaf_color_a), to_rgb(p.leaf_color_b))
            for _ in range(int(p.tuft_flowers) * n_t):
                v = fv[rng.randrange(nfol)]
                d = v - cen
                if d.z < -0.1 * d.length:
                    continue
                flower(v + d.normalized() * 0.02, d, p.tuft_size * 0.16 * rng.uniform(0.85, 1.15))
            for _ in range(int(p.tuft_leaves) * n_t):
                v = fv[rng.randrange(nfol)]
                d = (v - cen).normalized()
                felt_leaf(v - d * 0.05, (d + random_unit(rng) * 0.4), up, p.tuft_size * 0.35 * rng.uniform(0.8, 1.2),
                          pal_l[rng.randrange(2)] * 1.12)

    if p.foliage == "LEAVES":
        pal_l = (to_rgb(p.leaf_color_a), to_rgb(p.leaf_color_b), to_rgb(p.leaf_color_c))
        for b in branches:
            if b.root or not b.terminal or b.level == 0:
                continue
            npl = int(p.leaves_per_twig)
            for k in range(npl + 1):
                t = 1.0 if k == npl else lerp(0.35, 0.92, k / max(1, npl))
                idx = min(len(b.pts) - 1, int(t * (len(b.pts) - 1)))
                T, N, B = b.frames[idx]
                side = (N if k % 2 else -N)
                ax = T if k == npl else (T * 0.6 + side * 0.8 + up * 0.3)
                col = pal_l[2] if rng.random() < p.accent else pal_l[rng.randrange(2)]
                felt_leaf(b.pts[idx], ax, up, p.leaf_size * rng.uniform(0.8, 1.15), col * rng.uniform(0.94, 1.06))

    if p.stump:                                        # felt moss cushion on the cut top
        mc = to_rgb(p.moss_color)
        topc = trunk.pts[-1]
        rt = trunk.rad[-1] * 1.05
        for k in range(5):
            off = random_unit(rng) * (rt * 0.45)
            off.z = abs(off.z) * 0.2
            blob(topc + off + up * (rt * 0.15), rt * rng.uniform(0.35, 0.55), mc * rng.uniform(0.85, 1.1), 9,
                 squash=(up, 0.45))

    if p.foliage in ("TUFTS", "STRANDS") and p.beads > 0 and p.tuft_density > 0 and (p.foliage == "TUFTS" or p.strand_tufts):
        # pearls sewn onto the tufts: find the ball vertices that face outward and up
        nfol = len(verts) - n_bark_verts
        if nfol > 0:
            fv = verts[n_bark_verts:]
            cen = Vector((0, 0, 0))
            for v in fv[::7]:
                cen += v
            cen /= len(fv[::7])
            n_b = int(p.beads) * max(1, nfol // (len(icosphere(int(p.tuft_detail))[0]) * max(1, int(p.tuft_balls))))
            for _ in range(n_b):
                v = fv[rng.randrange(nfol)]
                d = v - cen
                if d.z < -0.2 * d.length:
                    continue
                bead(v + d.normalized() * (p.bead_size * 0.3), p.bead_size * rng.uniform(0.8, 1.2))

    if p.foliage == "STRANDS" and p.strand_bunches > 0:
        # willow: bunches of yarn strands (or felt leaf chains) hanging from the twigs, stopping above the ground
        pal = (to_rgb(p.leaf_color_a), to_rgb(p.leaf_color_b), to_rgb(p.leaf_color_c))
        sn = Noise(p.seed + 63)
        sides = 4
        K = max(5, int(round(8 * p.detail)))
        axis_c = trunk.pts[-1]

        def yarn(pts, rad, col):
            base = len(verts)
            nseg = len(pts)
            fr = _frames(pts)
            for i, q in enumerate(pts):
                T_, N_, B_ = fr[i]
                rr = rad * (0.65 if i == nseg - 1 else 1.0)
                for j in range(sides):
                    a_ = TAU * j / sides
                    verts.append(q + (N_ * math.cos(a_) + B_ * math.sin(a_)) * rr)
                    leaf_cols.append(col * (0.9 + 0.1 * math.cos(a_)))
            for i in range(nseg - 1):
                for j in range(sides):
                    j2 = (j + 1) % sides
                    faces.append((base + i * sides + j, base + (i + 1) * sides + j,
                                  base + (i + 1) * sides + j2, base + i * sides + j2))
                    uvs.extend(((j / sides, i * 0.2), (j / sides, (i + 1) * 0.2),
                                ((j + 1) / sides, (i + 1) * 0.2), ((j + 1) / sides, i * 0.2)))
                    mats.append(1)
                    smooth.append(True)
            tip = len(verts)                                 # close the cut end of the yarn
            verts.append(pts[-1] + fr[-1][0] * rad * 0.4)
            leaf_cols.append(col * 0.9)
            for j in range(sides):
                j2 = (j + 1) % sides
                faces.append((base + (nseg - 1) * sides + j, tip, base + (nseg - 1) * sides + j2))
                uvs.extend(((j / sides, 1.0), (j / sides, 1.0), ((j + 1) / sides, 1.0)))
                mats.append(1)
                smooth.append(True)

        def leaf(c, axis, out, size, col):
            """A stuffed felt leaf: a lens with an elliptical cross-section, pointed at both ends."""
            axis = axis.normalized()
            side = axis.cross(out)
            side = side.normalized() if side.length > 1e-6 else axis.orthogonal().normalized()
            nrm = side.cross(axis).normalized()
            m_ = 6
            rings = (0.12, 0.3, 0.5, 0.7, 0.88)
            vb = len(verts)
            verts.append(c)
            leaf_cols.append(col * 0.9)
            for u in rings:
                w = size * 0.2 * math.sin(math.pi * u) ** 0.8
                th_ = size * 0.06 * math.sin(math.pi * u) ** 0.6
                q = c + axis * (size * u)
                for j in range(m_):
                    a_ = TAU * j / m_
                    verts.append(q + side * (w * math.cos(a_)) + nrm * (th_ * math.sin(a_)))
                    leaf_cols.append(col * (0.88 + 0.14 * max(0.0, math.sin(a_))))
            verts.append(c + axis * size)
            leaf_cols.append(col * 0.9)
            tip = len(verts) - 1
            for j in range(m_):
                j2 = (j + 1) % m_
                faces.append((vb, vb + 1 + j2, vb + 1 + j))
                uvs.extend(((0.5, 0.0), (j2 / m_, 0.1), (j / m_, 0.1)))
                mats.append(1); smooth.append(True)
            for r_ in range(len(rings) - 1):
                for j in range(m_):
                    j2 = (j + 1) % m_
                    a0 = vb + 1 + r_ * m_
                    faces.append((a0 + j, a0 + j2, a0 + m_ + j2, a0 + m_ + j))
                    uvs.extend(((j / m_, rings[r_]), (j2 / m_, rings[r_]), (j2 / m_, rings[r_ + 1]), (j / m_, rings[r_ + 1])))
                    mats.append(1); smooth.append(True)
            last = vb + 1 + (len(rings) - 1) * m_
            for j in range(m_):
                j2 = (j + 1) % m_
                faces.append((last + j, last + j2, tip))
                uvs.extend(((j / m_, 0.9), (j2 / m_, 0.9), (0.5, 1.0)))
                mats.append(1); smooth.append(True)

        for b in branches:
            if b.root or not b.terminal or b.level == 0:
                continue
            cnt = int(math.floor(p.strand_bunches + rng.random()))
            for kk in range(cnt):
                t = 1.0 if kk == 0 else rng.uniform(0.35, 0.9)
                idx = int(t * (len(b.pts) - 1))
                a = b.pts[idx]
                out = a - axis_c
                out.z = 0.0
                out = out.normalized() if out.length > 1e-6 else Vector((1, 0, 0))
                spread_r = p.strand_length * 0.1
                bunch = []
                for si in range(max(1, int(round(p.strand_count * rng.uniform(0.7, 1.2))))):
                    off = random_unit(rng)
                    off.z *= 0.3
                    st0 = a + off * spread_r * rng.random() ** 0.5
                    L = p.strand_length * rng.uniform(0.55, 1.1)
                    L = min(L, st0.z - 0.15)
                    if L < 0.15:
                        continue
                    ph = rng.uniform(0.0, 100.0)
                    pts = []
                    hop = min(0.25, 0.1 * L) * rng.uniform(0.5, 1.2)    # yarn draped over the twig first
                    for k in range(K + 1):
                        tt = k / K
                        sway = sn.n(ph, tt * 2.0, 3.0) * 0.06 * L * tt
                        lift = hop * math.sin(math.pi * min(1.0, tt * 4.0)) * (1.0 if tt < 0.25 else 0.0)
                        q = st0 + out * (hop * min(1.0, tt * 4.0) + 0.06 * L * tt ** 1.5 + sway) + up * (lift - L * max(0.0, tt - 0.08) / 0.92)
                        q = q + out.cross(up) * (sn.n(ph + 9.0, tt * 2.0, 1.0) * 0.05 * L * tt)
                        pts.append(q)
                    roll = rng.random()
                    col = (pal[2] if roll < p.accent else pal[rng.randrange(2)]) * rng.uniform(0.92, 1.06)
                    if p.strand_style == "LEAVES":
                        yarn(pts, p.strand_radius * 0.45, col * 0.85)
                        nl = max(1, int(L / (p.leaf_size * 0.5)))
                        for li in range(nl):
                            q = pts[min(K, int((li + 0.5) / nl * K))]
                            tilt = (-up + out * 0.55 * (1 if li % 2 else -0.2) + out.cross(up) * rng.uniform(-0.3, 0.3))
                            leaf(q, tilt, out, p.leaf_size * rng.uniform(0.85, 1.1), col)
                        end = pts[-1]
                        for ti in range(4):                     # a little yarn tassel at the end
                            d = random_unit(rng)
                            d.z = 0.0
                            tl = p.leaf_size * rng.uniform(0.9, 1.3)
                            tp = [end + d * (p.strand_radius * 0.8) - up * (tl * k2 / 4.0) for k2 in range(5)]
                            yarn(tp, p.strand_radius * 0.5, col * 1.05)
                    else:
                        yarn(pts, p.strand_radius * rng.uniform(0.85, 1.15), col)
                    bunch.append(pts)
                for _ in range(int(p.beads)):
                    if not bunch:
                        break
                    pts = bunch[rng.randrange(len(bunch))]
                    q = pts[rng.randrange(1, len(pts))]
                    bead(q + random_unit(rng) * p.strand_radius, p.bead_size * rng.uniform(0.8, 1.2))

    if p.foliage == "CONIFER":
        # Felt pine: stacked cones of stuffed felt with a scalloped hem, each one hanging over the next,
        # a pointed felt cone on top, optional snow layers with rounded drips and a snow mound at the foot.
        tiers = int(p.tiers)
        L_tr = trunk.s[-1]
        s0 = L_tr * p.crown_base
        pal_a, pal_b = to_rgb(p.leaf_color_a), to_rgb(p.leaf_color_b)
        snow_c = to_rgb(p.snow_color)
        cn2 = Noise(p.seed + 91)
        m = max(32, int(round(48 * p.detail)))
        wang = math.radians(p.wind_dir)
        nsc = max(0, int(p.scallops))

        def trunk_at(sv):
            for ii in range(1, len(trunk.s)):
                if trunk.s[ii] >= sv:
                    w = (sv - trunk.s[ii - 1]) / max(1e-9, trunk.s[ii] - trunk.s[ii - 1])
                    return trunk.pts[ii - 1].lerp(trunk.pts[ii], w), lerp(trunk.rad[ii - 1], trunk.rad[ii], w)
            return trunk.pts[-1].copy(), trunk.rad[-1]

        def rows_mesh(c, rows, mat, col_fn, reps, m=m):
            """rows: list of (pole, fn) where fn(j, th) -> (rho, h); a pole row is one vertex on the axis."""
            idx = []
            for k, (pole, fn) in enumerate(rows):
                if pole:
                    rho, h = fn(0, 0.0)
                    verts.append(c + up * h)
                    leaf_cols.append(col_fn(k, 0.0))
                    idx.append([len(verts) - 1] * m)
                    continue
                row = []
                for j in range(m):
                    th = TAU * j / m
                    rho, h = fn(j, th)
                    verts.append(c + Vector((math.cos(th), math.sin(th), 0.0)) * rho + up * h)
                    leaf_cols.append(col_fn(k, th))
                    row.append(len(verts) - 1)
                idx.append(row)
            for k in range(len(rows) - 1):
                A, B = idx[k], idx[k + 1]
                for j in range(m):
                    j2 = (j + 1) % m
                    u0, u1 = j / m * reps, (j + 1) / m * reps
                    if rows[k][0]:
                        faces.append((A[0], B[j], B[j2]))
                        uvs.extend(((u0, k * 0.25), (u0, (k + 1) * 0.25), (u1, (k + 1) * 0.25)))
                    elif rows[k + 1][0]:
                        faces.append((A[j], B[0], A[j2]))
                        uvs.extend(((u0, k * 0.25), (u0, (k + 1) * 0.25), (u1, k * 0.25)))
                    else:
                        faces.append((A[j], B[j], B[j2], A[j2]))
                        uvs.extend(((u0, k * 0.25), (u0, (k + 1) * 0.25), (u1, (k + 1) * 0.25), (u1, k * 0.25)))
                    mats.append(mat)
                    smooth.append(True)

        # tier sizes, then apex heights spaced by cone size so every skirt overlaps the one below
        Rs, Ds = [], []
        for k in range(tiers):
            t = k / max(1, tiers - 1)
            R = p.crown_width * (1.0 - 0.72 * t ** 0.9) * rng.uniform(0.92, 1.06)
            Rs.append(R)
            Ds.append(p.tier_droop * R)
        lo = s0 + Ds[0]
        hi = L_tr * 0.97
        gaps = [(Ds[k] + Ds[k + 1]) * 0.5 for k in range(tiers - 1)]
        tot = sum(gaps) or 1.0
        svs = [lo]
        for g in gaps:
            svs.append(svs[-1] + (hi - lo) * g / tot)

        for k in range(tiers):
            t = k / max(1, tiers - 1)
            top = k == tiers - 1
            c, r_tr = trunk_at(svs[k])
            R, D = Rs[k], Ds[k]
            T = p.skirt_thickness * R
            r_in = 0.0 if top else r_tr * 0.9
            apex_h = p.top_cone * R if top else 0.0
            ph = rng.uniform(0.0, TAU)
            slen = math.hypot(R, D + apex_h)
            dvec = (R / slen, -(D + apex_h) / slen)          # down the slant
            nvec = ((D + apex_h) / slen, R / slen)           # out of the top surface

            def mid(th, u, ph=ph):
                w = abs(math.sin(nsc * th * 0.5 + ph)) if nsc else 1.0
                lobe = w ** 0.5                                # round lobes, sharp cusps between
                wind = 1.0 + p.wind * 0.3 * math.cos(th - wang)
                sc = p.scallop_depth * R * (lobe - 1.0) * smoothstep(0.55, 1.0, u)
                rr = r_in + (R * wind - r_in) * u + sc * dvec[0]
                hh = apex_h + (-(D + apex_h) * wind) * u + sc * dvec[1]
                return rr, hh

            def surf(u, side, puff=1.0):
                def fn(j, th):
                    rr, hh = mid(th, u)
                    o = side * T * 0.5 * (1.0 + 0.5 * puff * math.sin(math.pi * u))
                    return max(0.0, rr + nvec[0] * o), hh + nvec[1] * o
                return fn

            def roll(side):
                def fn(j, th):
                    rr, hh = mid(th, 1.0)
                    return rr + dvec[0] * T * 0.35 + nvec[0] * side * T * 0.3, hh + dvec[1] * T * 0.35 + nvec[1] * side * T * 0.3
                return fn

            rows = []
            if top:
                rows.append((True, lambda j, th: (0.0, apex_h + T * 0.5)))
            rows += [(False, surf(u, 1.0)) for u in ((0.12 if top else 0.0), 0.4, 0.72, 0.92)]
            rows += [(False, roll(1.0)), (False, roll(-1.0))]
            rows += [(False, surf(u, -1.0)) for u in (0.92, 0.55, 0.15)]
            if top:
                rows.append((True, lambda j, th: (0.0, apex_h - T * 0.6)))
            tint = clamp(0.25 + 0.5 * t + 0.25 * rng.uniform(-1, 1))
            basec = pal_a + (pal_b - pal_a) * tint
            n_top = 5 if top else 4

            def col_fn(kk, thv, basec=basec, n_top=n_top):
                shade = 1.05 if kk < n_top else (0.85 if kk < n_top + 2 else 0.6)
                return basec * shade * (0.92 + 0.12 * (cn2.n(math.cos(thv) * 2, math.sin(thv) * 2, kk) * 0.5 + 0.5))
            reps = max(1, int(round(TAU * R / 1.2)))
            rows_mesh(c, rows, 3, col_fn, reps)

            if p.tier_snow > 0:
                S = p.tier_snow * T * 1.8
                drip = p.tier_snow * R * 0.24
                ms = max(m, (nsc or 8) * 8)

                def tongue_at(th, k=k, ph=ph):
                    x = abs(((nsc * th / TAU + ph / math.pi * 0.5 + 0.5) % 1.0) * 2.0 - 1.0) if nsc else 0.5
                    tongue = math.sqrt(max(0.0, 1.0 - (x / 0.75) ** 2))       # rounded tongue over each lobe
                    return tongue * (0.85 + 0.3 * (cn2.n(math.cos(th) * 3 + k, math.sin(th) * 3, 7.0) * 0.5 + 0.5))

                def ssurf(u, extra):
                    def fn(j, th):
                        rr, hh = mid(th, u)
                        o = T * 0.5 * (1.0 + 0.5 * math.sin(math.pi * u)) + S * extra
                        o *= 1.0 + 0.12 * cn2.n(math.cos(th) * 3, math.sin(th) * 3, u * 4 + k)
                        return max(0.0, rr + nvec[0] * o), hh + nvec[1] * o
                    return fn

                def shang(f_len, out):
                    # between tongues the snow stops short of the hem so the green felt band shows
                    def fn(j, th):
                        tg = tongue_at(th)
                        ue = 0.93 + 0.07 * min(1.0, 1.6 * tg)
                        rr, hh = mid(th, ue)
                        reach = T * 0.35 * min(1.0, 1.6 * tg)
                        L = drip * tg * f_len
                        return (rr + dvec[0] * reach + nvec[0] * (T * 0.5 + S * out),
                                hh + dvec[1] * reach + nvec[1] * (T * 0.5 + S * out) - L)
                    return fn

                srows = []
                if top:
                    srows.append((True, lambda j, th: (0.0, apex_h + T * 0.5 + S)))
                srows += [(False, ssurf(u, 1.0)) for u in ((0.12 if top else 0.0), 0.4, 0.75)]
                srows += [(False, ssurf(0.62, 0.95)), (False, shang(0.5, 0.85)), (False, shang(1.0, 0.5)),
                          (False, shang(0.85, 0.0)), (False, shang(0.15, -0.9))]
                snow_col = lambda kk, thv: snow_c * (0.9 + 0.1 * (cn2.n(math.cos(thv) * 5, math.sin(thv) * 5, kk) * 0.5 + 0.5))
                rows_mesh(c, srows, 4, snow_col, reps, m=ms)

        if p.snow_mound > 0:
            Rm = p.snow_mound * p.crown_width
            Hm = Rm * 0.22
            c0 = trunk.pts[0].copy()
            c0.z = 0.0

            def mound(u):
                def fn(j, th):
                    lump = 1.0 + 0.12 * cn2.n(math.cos(th) * 2.5, math.sin(th) * 2.5, 31.0)
                    return Rm * u * lump, Hm * (1.0 - u * u) ** 0.8 * lump - (0.05 * Rm if u >= 1.0 else 0.0)
                return fn
            mrows = [(True, lambda j, th: (0.0, Hm))] + [(False, mound(u)) for u in (0.3, 0.6, 0.85, 1.0)]
            rows_mesh(c0, mrows, 4, lambda kk, thv: snow_c * 0.95, max(1, int(round(TAU * Rm / 1.2))))

    # ------------------------------------------------------------------ sockets
    sockets = []
    if p.hang_points > 0:
        cands = []
        for b in branches:
            if b.root or b.level == 0 or b.level > 2:
                continue
            for i in range(1, len(b.pts) - 1):
                t = i / (len(b.pts) - 1)
                T = b.frames[i][0]
                if 0.2 < t < 0.85 and abs(T.z) < 0.6 and b.pts[i].z > 1.8:
                    cands.append(b.pts[i] - up * (b.rad[i] * 0.95))
        rng.shuffle(cands)
        for c in cands:
            if all((c - q).length >= p.hang_spacing for q in sockets):
                sockets.append(c)
                if len(sockets) >= p.hang_points:
                    break
    if p.lanterns > 0:
        # cardboard lanterns hung on a wire from the limbs; the first few glow through COLOR_1
        spots = list(sockets)
        if len(spots) < p.lanterns:
            extra = []
            for b in branches:
                if b.root or b.level == 0 or b.level > 2:
                    continue
                for i in range(1, len(b.pts) - 1):
                    t = i / (len(b.pts) - 1)
                    if 0.25 < t < 0.95 and abs(b.frames[i][0].z) < 0.7 and b.pts[i].z > 1.5:
                        extra.append(b.pts[i] - up * (b.rad[i] * 0.95))
            rng.shuffle(extra)
            for c in extra:
                if all((c - q).length >= p.hang_spacing * 0.8 for q in spots):
                    spots.append(c)
                if len(spots) >= p.lanterns:
                    break
        card_c, win_c, wire_c = to_rgb("#4a3a2c"), to_rgb("#c8a870"), to_rgb("#3a3a3a")
        glow_c = to_rgb(p.lantern_glow)
        for li, c in enumerate(spots[:int(p.lanterns)]):
            lit = li < int(p.lit_lanterns)
            drop = rng.uniform(0.25, 0.6)
            w, h = rng.uniform(0.22, 0.27), rng.uniform(0.34, 0.42)
            top = c - up * drop
            vb = len(verts)
            for k in range(5):                         # the hanging wire
                verts.append(c - up * (drop * k / 4) + Vector((0.008, 0, 0)))
                verts.append(c - up * (drop * k / 4) + Vector((-0.004, 0.007, 0)))
                verts.append(c - up * (drop * k / 4) + Vector((-0.004, -0.007, 0)))
                leaf_cols.extend([wire_c] * 3)
            for k in range(4):
                for j in range(3):
                    j2 = (j + 1) % 3
                    faces.append((vb + k * 3 + j, vb + k * 3 + j2, vb + (k + 1) * 3 + j2, vb + (k + 1) * 3 + j))
                    uvs.extend(((0, 0), (1, 0), (1, 1), (0, 1))); mats.append(2); smooth.append(True)
            yaw = rng.uniform(0.0, TAU)
            ax, ay = Vector((math.cos(yaw), math.sin(yaw), 0.0)), Vector((-math.sin(yaw), math.cos(yaw), 0.0))

            def box(cen, hx, hy, hz, col, mat, glow=None):
                b0 = len(verts)
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        for sz in (-1, 1):
                            if glow is not None:
                                glow_map[len(verts)] = glow
                            verts.append(cen + ax * (sx * hx) + ay * (sy * hy) + up * (sz * hz))
                            leaf_cols.append(col)
                quads = ((4, 6, 7, 5), (0, 1, 3, 2), (2, 3, 7, 6), (0, 4, 5, 1), (1, 5, 7, 3), (0, 2, 6, 4))
                for q in quads:
                    faces.append(tuple(b0 + i for i in q)); uvs.extend(((0, 0), (1, 0), (1, 1), (0, 1)))
                    mats.append(mat); smooth.append(False)
            body = top - up * (h * 0.5 + 0.04)
            box(top - up * 0.02, w * 0.62, w * 0.62, 0.02, card_c, 7)                 # cap
            box(body - up * (h * 0.5 + 0.015), w * 0.6, w * 0.6, 0.015, card_c, 7)    # base
            for sx in (-1, 1):                                                        # corner posts
                for sy in (-1, 1):
                    box(body + ax * (sx * w * 0.46) + ay * (sy * w * 0.46), 0.018, 0.018, h * 0.5, card_c, 7)
            box(body, w * 0.45, w * 0.45, h * 0.46, win_c * (1.25 if lit else 0.7), 8,
                glow=tuple(glow_c) if lit else None)                                 # paper windows
    sockets = [("hang_%02d" % (i + 1), tuple(c)) for i, c in enumerate(sockets)]

    # ------------------------------------------------------------------ colour
    V = np.array([tuple(v) for v in verts], dtype=float)
    nrm = _normals(V, faces)
    bark_c, groove_c, moss_c = to_rgb(p.bark_color), to_rgb(p.groove_color), to_rgb(p.moss_color)
    bark_b = to_rgb(p.bark_color_b)
    cols = np.empty((len(V), 3))
    for i in range(n_bark_verts):
        x, y, z = V[i]
        c = bark_c
        if tone_map:
            c = bark_c + (bark_b - bark_c) * (tone_map.get(i, 0.0) * p.two_tone)
        c = c + (groove_c - c) * groove[i]
        c = c * (0.9 + 0.2 * (cn.fbm(x * 0.7, y * 0.7, z * 0.7, 2) * 0.5 + 0.5))
        if p.moss > 0:
            nz = nrm[i, 2]
            m = smoothstep(0.2, 0.7, nz + 0.35 * cn.n(x * 2.5, y * 2.5, z * 2.5))
            m += 0.9 * math.exp(-max(0.0, z) / 0.9) * smoothstep(-0.2, 0.4, cn.n(x * 1.7 + 20, y * 1.7, z * 1.7))
            m = clamp(m * p.moss * 1.2) * 0.9
            c = c + (moss_c - c) * m
        if tip_map.get(i):
            c = to_rgb(p.tip_color)
            glow_map[i] = tuple(to_rgb(p.tip_color) * p.tip_glow)
        cols[i] = c * (1.0 if tip_map.get(i) else lerp(0.6, 1.0, smoothstep(-0.05, 0.4, z)))
    if leaf_cols:
        cols[n_bark_verts:] = np.array(leaf_cols)

    return MeshResult(
        verts=V,
        faces=faces,
        vert_colors=np.clip(cols, 0.0, 1.0),
        loop_uvs=np.array(uvs, dtype=np.float32),
        face_mat=np.array(mats, dtype=np.int32),
        face_smooth=np.array(smooth, dtype=bool),
        materials=MATERIALS,
        sockets=sockets,
        extra_colors={"Glow": _glow_array(len(V), glow_map)},
        stats=dict(verts=len(V), tris=_tri_count(faces), branches=len(branches),
                   bark_tris=_tri_count(faces[:n_bark_faces])),
    )


def _glow_array(n, glow_map):
    g = np.zeros((n, 3))
    for i, c in glow_map.items():
        if i < n:
            g[i] = c
    return g


def _tri_count(faces):
    return sum(len(f) - 2 for f in faces)


def _normals(V, faces):
    acc = np.zeros_like(V)
    tris = []
    for f in faces:
        for k in range(1, len(f) - 1):
            tris.append((f[0], f[k], f[k + 1]))
    t = np.array(tris, dtype=np.int64)
    fn = np.cross(V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]])
    for k in range(3):
        np.add.at(acc, t[:, k], fn)
    ln = np.linalg.norm(acc, axis=1, keepdims=True)
    return acc / np.maximum(ln, 1e-12)
