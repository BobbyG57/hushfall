---
name: procgen-assetlib
description: Find, pull, and generate stylized environment assets (ancient trees, felt pines, boulders, magma rocks, glowing rune stones, stone stair steps and stair runs, slab stacks, rock clusters, modular cliff walls, ferns, bushes, moss, grass, hanging cords, cattail reeds, lily pads, marsh flowers, yarn willows, mangroves, driftwood, felt ground mats / path borders, mushrooms, glowing crystals, stitched geodes, snow, cardboard huts / shrines / jetties / rowboats, and every biome's variants: Lanternrest, Emberridge, Mirrormere, Stormreach, Gloamwood) from the GameForFun AssetLib, a seeded procedural library with GLB exports, a catalog.json index and a Blender generator add-on. Use when the user wants trees, pines, rocks, rune stones, stairs, cliffs, foliage, water plants, ground mats, mushrooms, crystals, geodes or cardboard buildings, docks and boats for the game (any biome), new variants or presets of them, or asks what environment assets exist.
---

# ProcGen AssetLib

Library root: `tools/AssetLib` in this repo (absolute: `/Users/robertthomas/GameForFun/tools/AssetLib`).
Read its `README.md` for detail. All paths below are relative to the library root.

## Form rules (follow them when tuning or adding generators)

Vael is a handmade miniature; geometry must show the material (textures are a separate pass):
- Felt / fabric: pillowy, stuffed volumes, seams pinch in (cliff `puff`, mat `puff`, lens-shaped
  leaflets). Never flat slabs with hard edges.
- Wire (trees): straight runs with hand-made rounded bends, twisted bundles that barely taper
  (`wire`, default 0.8). Smooth organic curves are the exception (`wire` 0).
- Clay (rocks, boulders): thumb-pressed flattish areas, edges never crisp (`presses`, `soften`);
  avoid sharp cuts and crack-line noise. Runes are round channels pressed into the clay; stair steps
  are soft clay blocks (`block`).
- Pines: stuffed felt skirts (tree `foliage` CONIFER) on a wire trunk. Snow is a separate felt layer
  (`PG_Snow`) wherever it appears.
- Cardboard and paper (`BUILD` generator; paper petals, fan blossoms, flags): flat panels, crisp
  creases only at folds (flat-shaded `PG_Card` / `PG_Paper`); dowels, thread, felt stay soft.
- Resin (crystal style RESIN): crisp cut facets are correct for this material only.

## Find an asset

`glb/`, `previews/` and `library.blend` are local build outputs, not tracked in git. If they are missing
(a fresh clone), run the headless build below with no `--only` before using them.

Read `catalog.json`. Each entry in `assets` has:
`name, kind (TREE|ROCK|CLIFF|FOLIAGE|RUG|MUSHROOM|CRYSTAL|GEODE|BUILD|FX|PILLAR), category, tags, preset, seed, overrides, recipe, glb, preview, blend,
tris, verts, size_m {width_x, depth_y, height_z} (Blender Z-up metres), materials, sockets`.

Filter by `category` (e.g. `trees/lantern`, `trees/storm`, `rocks/magma`, `rocks/runes`, `rocks/steps`, `rocks/storm`, `cliffs/storm`, `cliffs/walls`, `cliffs/tall`, `cliffs/corners`, `foliage/ferns`, `foliage/hanging`, `ground/mats`, `mushrooms/glow`, `crystals/gloam`). Biome tags:
`gloamwood`, `meadow`, `stormreach`, `emberridge`), `tags`, `tris` or `size_m`.
To look at candidates, Read the `preview` PNGs (paths are relative to the library root).
`gallery.html` is a contact sheet for humans.

## Pull an asset into the game

Copy or import the `glb` file. Conventions (also in `catalog.json` > `conventions`):
- Y-up, metres, origin at ground level under the trunk / rock base. Buried roots dip below 0.
- Material slots: trees `PG_Bark`, `PG_Leaves`, `PG_Wire`, `PG_Conifer` (pine skirts), `PG_Snow`;
  rocks `PG_Rock`, `PG_RockGroove` (seams and carved runes), `PG_Moss` / `PG_Snow` (caps); cliffs
  `PG_Rock`, `PG_RockGroove`, `PG_Moss` (draped moss), `PG_Leaves` (rim tufts), `PG_Vine` (hanging
  braided cords), `PG_Patch` (burlap patches), `PG_Snow` (drape and ledges when `cover` is SNOW); foliage `PG_Frond` (fern leaflets, grass blades,
  two-sided) plus the shared `PG_Leaves`, `PG_Moss`, `PG_Vine`, `PG_Bark`; ground mats `PG_Rug`,
  `PG_RugAccent` (raised patches), `PG_RugEdge` (rolled border, UVs along it), `PG_RugBase`;
  rocks with a moss cap add `PG_Moss`; mushrooms `PG_MushCap`, `PG_MushRim`, `PG_MushStem`, `PG_MushGill`,
  `PG_MushSpot`; crystals `PG_Crystal` (+ `PG_Leaves` ball ring); geodes
  `PG_GeodeShell`, `PG_GeodeBand`, `PG_GeodeCavity`, `PG_GeodeBead`.
- Glow: `COLOR_1` (the `Glow` attribute) is an emission mask on rock seams, carved runes, cliff
  cracks, mushroom gills and spots, crystals and geode beads.
  Trees also have `PG_Wire` (bare wire twig ends). Bark UVs: u around, v along, about 1 repeat per 1.2 m. Tuft balls: sphere UVs. Rocks: cube projection.
- `COLOR_0` = preview tint/masks; rocks: `COLOR_1` = seam and rune glow mask.
- Sockets: child nodes named `<name>_hang_NN` (lantern hang points) on Lantern Trees.
- Ground mats: felt border rugs for path edges; centre at ground level, lying on z = 0.
- Foliage: ground plants sit on z = 0 at their centre; hanging clusters hang down from their
  origin (attach it to a ledge or branch).
- Cardboard builds: huts and shrines stand on z = 0 (door toward -Y, stilts reach below 0); jetties
  start at the origin and run toward +Y; boats float with the waterline at z = 0, bow toward +X.
  Slots `PG_Card`, `PG_Wood`, `PG_Thread`, `PG_Felt`, `PG_Moss`, `PG_Leaves`, `PG_Paper`, `PG_Bead`.
  Lily pads float on z = 0. Plants add `PG_Petal`, `PG_Paper`, `PG_Bead`; rocks add `PG_Bead`, `PG_Shell`.
- Cliffs: origin at the centre of the flat back plane at ground level; the face looks toward +Z
  in the GLB. To build a zone, mix widths, overlap neighbours by 15-20% of their width, stand them
  at multiples of `layer_height`, and keep one `layer_seed` (library cliffs all use 1) so strata
  line up. Hide the foot with rubble rocks. Cliffs no longer bake hanging cords: place `Rope Vines`
  foliage (category `foliage/hanging`, origin = attach point) on lips and ledges. Default cliffs follow the canyon look (angular slate
  blocks, moss, rim tufts, hanging cords); Layered and Magma are alternative styles. See the
  README's Cliff kit section.

Never edit files in `glb/`, `previews/`, `library.blend`, `catalog.json` or `gallery.html` by hand.

## Make a new asset or variant

1. Add `recipes/<trees|rocks|cliffs|foliage|ground|mushrooms|crystals|geodes|builds|effects|pillars>/<name>.json` with `name, kind, preset, seed, overrides, category, tags`.
   Names must be unique. Valid `overrides` keys are the `P("key", ...)` parameters in
   `addon/procgen_assets/tree.py`, `rock.py`, `cliff.py`, `foliage.py`, `rug.py` (kind RUG), `mushroom.py`
   `crystal.py` or `geode.py`; presets are the `PRESETS`
   dicts there (kind BUILD lives in `structure.py`, picked with `build`: HUT, SHRINE, JETTY, BOAT, TOWER, RACK, LANTERN, FORGE, STALL, WATCHTOWER, WELL, DUMMY,
   SIGNPOST, FENCE, HAYSTACK, CART, LAMPPOST, BENCH, FLOWERBOX, BRIDGE, RUIN, STONE_LANTERN, PILLAR, BASALT, VENT,
   LAVA_CRUST, GATE, ROPE_BRIDGE, MINE, HOT_SPRING).
   Effects: kind FX (`fx.py`), picked with `fx`: VINES, FLAME, FIREBALL, BOLT, WAVE, DOME, BUBBLES, RING, BATS
   (presets named after the Bond Arts). COLOR_1 = glow; COLOR_2 = FX data (R loose bits, G 0..1 along the effect,
   B random per piece). Streams travel toward +X.
   Kith puzzle pillars: kind PILLAR (`pillar.py`), `element` EMBER/VERDANT/STORM/TIDE/GLOAM and `state`
   DORMANT/ACTIVE (same silhouette; presets "<Element> Pillar" and "<Element> Pillar (Active)"). Ember extras: rock `groove_fuzz`, tree `tip_glow`, pods
   `pod_tops`, spirals `spiral_beads`, build `foil_cap`, `lava`.
   Trees also: `two_tone` + `bark_color_b`, `tuft_flowers`, `tuft_leaves`, foliage LEAVES, `stump`, `lanterns` /
   `lit_lanterns`. Foliage also HARPS, PIPES, TIERED, CLOVER, `bell_head` (BELL/TRUMPET/POD), rosette `tulips` /
   `fans`. Rocks also `rune_set` SPIRAL, `ivy`, `foot_flowers`, arrangement RING.
   Foliage picks its plant type with `plant` (FERN, BUSH, MOSS, GRASS, HANGING, REEDS, LILY, PODS,
   BELLS, ROSETTE, SPIRALS, DRIFTWOOD, SEAWEED). Trees: `foliage` STRANDS (willow yarn, or
   `strand_style` LEAVES), `root_height` (mangrove prop roots), `beads`. Rocks: `shells`, `pearls`,
   `cap_mode` SIDE.
   Snow: cliff `cover` SNOW, rock `moss_cap` + `cap_kind` SNOW (`cap_mode` ENDS for step edges), tree
   `tier_snow` / `snow_mound`. Runes: rock `runes` (count), `rune_layout` COLUMN/GRID/BAND/SCATTER,
   `rune_size`, `rune_height`, `rune_width`, `rune_color`, `rune_glow`. Rock `block` (soft clay block),
   `press_top` (tread dents), `stack_taper`; cliff `block_tint` (patchwork shades).
   Same recipe always gives the same mesh, so try a few seeds rather than many overrides.
2. Build headless (does not touch the user's open Blender):
   `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_library.py -- --only <name> [<name> ...]`
   run from the library root. It prints one line per asset and a summary; non-zero exit on failure.
3. Read the new preview PNG to check the result before reporting back.

Budgets at default detail: trees 15k to 45k tris (lower `tuft_balls` / `tuft_detail` / `detail`
for cheaper versions), single rocks 5k (`detail` 4), multi-piece rocks about 10k, cliff pieces
5k to 20k with overgrowth (lower `detail`, `tufts`, `vines` for cheaper versions), foliage 0.6k
(grass) to 7k (bushes, big ferns), ground mats 1k to 12k, mushrooms 1.6k (single) to 11k (clusters),
crystals 0.6k to 3.3k, geodes about 6.5k per half, pines 10k to 19k, rune stones 10k to 19k, stair
steps 1.3k, storm cliffs 9k to 19k, willows and mangroves 30k to 35k, marsh plants 0.6k to 3.5k,
cardboard builds 0.3k to 5.5k.

## Live in Blender (Blender MCP)

Load the add-on from source, then use its operators:
```python
ROOT = "/Users/robertthomas/GameForFun/tools/AssetLib"
exec(open(ROOT + "/dev_load.py").read(), {"PROCGEN_ROOT": ROOT, "__name__": "__main__"})
bpy.ops.procgen.add(kind='ROCK', preset='Magma Rock', seed=7)
obj = bpy.context.active_object
obj.pg_rock.plates = 18          # live rebuild; also pg_tree / pg_cliff / pg_foliage / pg_rug / pg_mushroom / pg_crystal / pg_geode / pg_build
```
Cliff runs: make a curve along the wall line, make it active, then
`bpy.ops.procgen.cliff_run(preset='Cliff Wall', seed=4, height=7.0, tiers=0.4, rubble=1.6, flip=False)`.
The face is on the right of the curve's direction (`flip=True` for the left). Pieces go into a
`CliffRun_<curve>` collection.
Stair runs climb a curve from its first point:
`bpy.ops.procgen.stair_run(preset='Storm Stair Step', seed=5, width=2.2, run=0.9, rise=0.32, base='SOLID', markers='TOP')`
(`height_from='CURVE'` follows a curve drawn rising in 3D; `base='SLAB'` for laying into a slope;
`markers` NONE/TOP/BOTH adds rune stone pairs; `snow_banks` AUTO/ON/OFF adds felt snow banks along both
edges, plain `PG_Snow` meshes). Pieces go into a `StairRun_<curve>` collection.
Skip the exec if the extension is installed (Object has `pg_kind`).

## Changing the generators

Generator code: `addon/procgen_assets/` (`tree.py`, `rock.py`, `cliff.py`, `foliage.py`, `rug.py`, `mushroom.py`,
`crystal.py`, `geode.py`, shared `core.py`). After a change,
rebuild the whole library (no `--only`) and compare previews, since presets and seeds feed
every asset. Don't commit unless the user asks.
