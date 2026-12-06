# AssetLib

Procedural, seeded environment assets (stylized ancient trees, felt pines and yarn willows, rocks and
rune stones, stone steps, a modular cliff kit, foliage and marsh plants, felt ground mats, mushrooms
and crystals, cardboard huts, shrines, jetties and boats) plus the Blender add-on that generates them. Every asset is a small recipe (preset + seed +
overrides), so the library can be rebuilt exactly at any time.

![showcase](docs/showcase.png)

Browse everything: open `gallery.html`.

`glb/`, `previews/` and `library.blend` are build outputs and are not in git (they are large and change
on every rebuild). After a fresh clone, run the build once to make them:

```bash
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_library.py
```

## Form rules (what each material looks like as geometry)

Everything in Vael is a handmade miniature, so the shape has to say what it is made of. Textures
come from a separate pass; these rules are about volume. New generators must follow them too.

| Made of | Form | How the generators do it |
|---|---|---|
| Felt or fabric (cliffs, mats, foliage, tufts, moss) | pillowy, stuffed volumes; seams pinch in | cliff blocks bulge between seams (`puff`), mat tops swell like cushions away from the rolled border, raised patches dome, leaflets and blades are lens-shaped |
| Wire (trees) | bent wire: straight runs, hand-made rounded bends, twisted bundles that barely taper | `wire` saves every direction change for discrete bends spread over two steps; trunk, limbs and branches are twisted wire bundles; **Bare Wire Ends** shows thinner bare metal at twig tips (`PG_Wire`). Presets Wool Ball Tree / Plump Wool Tree (braided trunk) put one big felt ball on each tip. **Conifer** foliage stacks stuffed felt skirts with scalloped, drooping edges around the wire trunk (`PG_Conifer`) |
| Clay (rocks, boulders) | thumb-pressed flattish areas, edges never crisp | `presses`: broad, shallow, slightly dished flats with a little clay pushed up round each rim, then smoothing; cuts are off by default and always soft. **Moss Cap** drapes a thick felt blanket with dripping edges over the top (`PG_Moss`, or `PG_Snow` with Cap Material Snow: rounder, sagging drips). **Runes** are pressed into the clay as round channels with a little clay pushed up beside them. **Blockiness** turns the egg into a soft clay block (stair steps) |
| Cardboard (huts, shrines, jetties, boats) | flat panels with crisp creases at the folds | the Cardboard builder (`BUILD`): every panel is a flat-shaded slab, hulls and roofs bend only along hard fold lines; dowels, thread wraps, felt and moss stay soft. Paper (bell petals, fan blossoms, flags) follows the same rule on `PG_Paper` |

## Layout

| Path | What |
|---|---|
| `recipes/<kind>/<name>.json` | The source of truth: one small JSON per asset |
| `glb/<category>/<name>.glb` | Game-ready exports (Y-up, metres, origin at ground) |
| `previews/<category>/<name>.png` | 256 px thumbnails |
| `catalog.json` | Index of every asset: tags, tris, size, materials, sockets, file paths |
| `gallery.html` | Contact sheet of the whole library |
| `library.blend` + `blender_assets.cats.txt` | Blender asset library, one catalog per category |
| `addon/procgen_assets/` | The generator add-on (source) |
| `addon/procgen_assets.zip` | Installable add-on |
| `build_library.py` | Rebuilds glb/, previews/, library.blend, catalog.json, gallery.html, the zip |
| `dev_load.py` | Loads the add-on into a running Blender straight from `addon/` |
| `../../.claude/skills/procgen-assetlib/SKILL.md` | Claude Code skill: teaches sessions in this repo to use the library |

Generated files (`glb/`, `previews/`, `library.blend`, `catalog.json`, `gallery.html`,
the zip) should never be edited by hand: change a recipe or the generator, then rebuild.

## Add or change an asset

1. Add or edit `recipes/<trees|rocks|cliffs|foliage|ground|mushrooms|crystals|geodes|builds>/<name>.json`:
   ```json
   {
     "name": "rock_magma_c",
     "kind": "ROCK",
     "preset": "Magma Rock",
     "seed": 21,
     "overrides": {"plates": 18, "groove_width": 0.12},
     "category": "rocks/magma",
     "tags": ["rock", "volcanic", "glow"]
   }
   ```
   `overrides` keys are the parameter keys in `addon/procgen_assets/tree.py`, `rock.py`, `cliff.py`,
   `foliage.py`, `rug.py`, `mushroom.py`, `crystal.py`, `geode.py`
   (the `P("key", ...)` lines). Names must be unique across the library.
2. Rebuild (about 5 s for everything; `--only` limits exports and renders):
   ```bash
   /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python build_library.py -- --only rock_magma_c
   ```

A quick way to find a good seed: in Blender, add the preset from the ProcGen sidebar,
press New Seed until you like it, then copy the seed (and any slider changes) into a recipe.

## Use the assets

- **Game engine:** import from `glb/`. Material slots: trees `PG_Bark`, `PG_Leaves`, `PG_Wire`,
  `PG_Conifer` (pine skirts), `PG_Snow`; rocks `PG_Rock`, `PG_RockGroove` (plate seams and carved
  runes), `PG_Moss`, `PG_Snow` (caps); cliffs add `PG_Moss`, `PG_Leaves`, `PG_Vine`, `PG_Patch`,
  `PG_Snow` (see Cliff kit). `COLOR_0` is a preview tint / mask,
  rocks carry a seam and rune glow mask in `COLOR_1`. Lantern trees have `<name>_hang_NN` child
  nodes for hanging props.
- **Blender:** Preferences > File Paths > Asset Libraries > add this folder. Assets show up
  in the Asset Browser by category. With the add-on enabled, a dropped-in asset keeps its
  generator settings and can still be tweaked live.
- **Scripts / other Claude sessions:** read `catalog.json`. Claude Code sessions in this repo get the
  `procgen-assetlib` skill (`.claude/skills/procgen-assetlib/SKILL.md` at the repo root); update it when
  the library's layout or workflow changes.

## Cliff kit

![canyon test](docs/canyon_test.png)

Wall-sized cliff faces made to be mixed in a zone without looking copy-pasted: walls (4, 8,
14 m), tall walls (13 m), canyon walls (16 m), low ledges, inner and outer corners, pillars,
plus overgrown, bare, layered and magma variants (`cliffs/...` in the catalog).

The default look follows the canyon reference: near-vertical walls of angular felt-slate blocks
with crooked vertical joints and a few big horizontal breaks, overgrown with real geometry on
its own material slots so felt materials can target each part:

| Slot | What |
|---|---|
| `PG_Rock` | the stone blocks |
| `PG_Moss` | moss draped over ledges and the top (a slightly raised layer) |
| `PG_Leaves` | yarn tufts along the rim (same material as tree foliage) |
| `PG_Vine` | braided cords hanging down the face, tasselled ends |
| `PG_Patch` | burlap-style patches covering some blocks |
| `PG_RockGroove` | cracks between facets (used by the magma variant) |
| `PG_Snow` | the drape and ledge cover when **Cover** is Snow (Storm Cliff, Storm Quilted) |

Overgrowth sliders: Moss (ledges), Moss Spread, Moss Thickness, **Moss Drape** (a thick felt blanket
over the top that hangs over the lip in jagged drips; Drape Length, Drape Thickness), Rim Tufts (per
10 m), Tuft Size, and the green/accent palette. Hanging cords are **not** baked into cliffs any more
(Hanging Cords defaults to 0): place the separate **Rope Vines** foliage on lips and ledges instead,
so they can be moved, swapped or removed per placement.

**Quilted Cliff** / **Gloam Quilted** / **Storm Quilted** presets give the regular grid of stuffed squares (Joint Chance 1:
every block gets a seam).

How they blend:
- **Layers line up between pieces.** Strata sit at fixed heights and each layer's offset comes
  from `layer_seed`, not the piece seed. Keep one `layer_height` and `layer_seed` per zone and
  stand pieces at multiples of `layer_height` (all library cliffs use `layer_seed` 1).
- **Overlap neighbours by about 15-20% of their width.** The sides recede into the back plane,
  so overlaps read as natural cracks.
- **Origin** is the centre of the flat back plane at ground level. In the GLB the face looks
  toward +Z (-Y in Blender). Push the back into terrain or behind the next tier.
- Mix widths, mirror and rotate pieces, add a set-back upper tier now and then, and hide the foot
  with rubble (Rock Cluster, Slab Stack, Huge Angular Boulder).

**Cliff Run (in Blender):** draw a curve along where the wall should go, select it, and press
*Cliff Run Along Curve* in the ProcGen sidebar. It lays overlapping panels of mixed widths along
the curve, bends each one to the curve, snaps them to layer heights, adds set-back tiers and a
rubble skirt. Tweak height, widths, overlap, tiers, rubble and side in the redo panel (F9). The
pieces land in a `CliffRun_<curve>` collection and stay editable like any generated object.

## Foliage

![canyon with foliage](docs/canyon_foliage.png)

One generator, five plant types (the panel only shows the controls for the chosen type):

| Type | What | Material slots |
|---|---|---|
| Fern | arching fronds of felt-cut leaflets, optional curled fiddleheads | `PG_Frond` |
| Bush | mound of yarn balls, optional berries | `PG_Leaves`, `PG_Bark` (hidden stem) |
| Moss | overlapping lumpy cushions with small tufts on top | `PG_Moss`, `PG_Leaves` |
| Grass | tuft of tapered felt blades | `PG_Frond` |
| Hanging | braided cords dropping from a moss cap, or (Row Width > 0) **Rope Vines** hanging from an edge line; Drape Slope follows a leaning face | `PG_Vine`, `PG_Moss`, `PG_Leaves` |

Slots are shared with trees and cliffs, so one set of felt materials covers everything. `PG_Frond`
pieces are two-sided with a few millimetres of thickness, so they shade correctly with or without
backface culling. Ground plants sit on z = 0 at their centre; hanging clusters hang down from their
origin (the attachment point).

Presets: Felt Fern, Rust Fern, Fiddlehead Fern, Big Fern, Yarn Bush, Berry Bush, Autumn Bush,
Moss Cushion, Moss Mound, Grass Tuft, Tall Grass, Hanging Cords, Hanging Moss Long, Rope Vines,
Long Rope Vines, Gloam Rope Vines (attach point at the origin, cords hang toward -Z).
Budgets: grass 0.6k to 1k tris, moss 1.3k to 2.4k, hanging 2k to 7k, ferns 3k to 7k, bushes 5k to
7k (lower Ball Detail to 1 for distant bushes: about a quarter of the tris).

## Ground mats

Felt border rugs that separate the path from the normal ground: thick felt slabs with a blobby
outline, a raised rolled border, a slightly larger base layer peeking out underneath, raised
overlay patches, and optional clusters of yarn lumps and burlap pieces. Shapes: Straight Strip,
Curved Strip (any arc), Blob and Patch. Blocked-out geometry with slots for the texture session:

| Slot | What |
|---|---|
| `PG_Rug` | top surface of the top layer (planar UV, 0.5 repeats per metre) |
| `PG_RugAccent` | raised overlay patches on the top |
| `PG_RugEdge` | rolled border; u runs along the border (2 per metre), v around the roll, for stitch textures |
| `PG_RugBase` | lower layers and undersides |
| `PG_Leaves` / `PG_Patch` | yarn lumps / burlap, shared with foliage and cliffs |

Origin: centre of the mat at ground level, lying on z = 0. Presets: Border Strip, Border Curve,
Long Border, Lumpy Rug, Corner Mat, Blob Mat, Flat Border Patch. Budgets: 1k (patch) to 12k
(8 m border); lower Detail for long runs.

## Stormreach set (snow, pines, rune stones, stairs)

![Stormreach test](docs/stormreach_test.png)

"Stone stairs to the thunder": quilted slate felt cliffs under thick snow, felt pines, rune stones
and clay steps. Shapes follow the Gemini refs made from `docs/gemini_prompts_stormreach.md`.

**Snow** is its own material (`PG_Snow`) everywhere it appears, so a felt snow material can target it.
It is always a thick, puffy layer whose hem hangs in rounded tongues and whose edge rolls over
softly instead of ending in a wall:
- Cliffs: **Cover** Snow turns the drape and ledge cover into snow.
- Rocks: **Cap Material** Snow on the Moss Cap. **Cap Covers** Ends puts the snow on both ends
  along X instead of the top (Snowy Stair Step).
- Pines: **Snow on Skirts** on every tier and **Snow Mound** at the foot.
- Stairs: Stair Run's **Snow Banks** (below).

**Pines** (tree Foliage: Conifer): overlapping cones of stuffed felt on a twisted wire trunk. Each cone
has round scallops cut into its hem and hangs over the top of the one below, and a pointed felt cone
sits on top. Sliders: Pine Tiers, Crown Base, Skirt Radius, Skirt Slope, Scallops, Scallop Depth,
Skirt Thickness, Top Cone, Snow on Skirts, Snow Mound. Presets: Small Pine, Pine, Windswept Pine,
Snowy Pine. 10k to 19k tris (snow adds the most).

**Rune stones** (rock Runes group): runes from an Elder-Futhark-like alphabet (plus Hushfall's eye
rune) pressed into the clay after shaping, as round channels with a little clay pushed up beside them.
The mesh gets extra triangles only along the strokes (Carve Detail). Layouts:
- Column: down the front, or front and back.
- Grid: rows of runes on the front of a short stone.
- Band: a dense ring around a boulder.
- Scatter: runes placed at random over the stone.

Groove faces go to `PG_RockGroove`, and the glow mask (`COLOR_1`) spills a little past the channel.
A snow or moss cap never covers the runes. Rock **Blockiness** gives the standing stones their
soft block shape.

Presets:
- Rune Stone, Storm Rune Stone (tall, column).
- Storm Rune Tablet (short, grid).
- Rune Boulder, Storm Rune Boulder (band).

10k to 19k tris.

**Stair steps** (rock presets Stair Step, Storm Stair Step, Snowy Stair Step, Mossy Stair Step) are
soft clay blocks (Blockiness 0.6) with a thumb dent pressed into each tread (**Presses On Top**).
1.3k tris each.

**Stair Run (in Blender):** select a curve and press *Stair Run Along Curve* in the ProcGen sidebar.
It climbs from the curve's first point to its last. Each step is its own generated rock that runs
under the next one. The top step is a deeper landing. In the redo panel (F9):
- Width, Tread, Rise.
- Height From: Rise per step, or the curve's own Z.
- Base: Solid steps reach the ground (free-standing); Slab is thin, for laying into a slope.
- Overlap, Hand-made Wobble, Side Stones per 10 m (snowy boulders and pebbles for Storm presets).
- Rune Markers: a pair of rune stones on the landing, and optionally at the bottom.
- **Snow Banks** (Auto: on for Storm presets) and Bank Size: a continuous thick felt snow bank along
  each edge that follows every tread, rounds over each riser and droops over the side in tongues.
  The banks are plain meshes on `PG_Snow` (`Stair_SnowBank`), not generator objects.
- Reverse.

Pieces land in a `StairRun_<curve>` collection.

**Storm presets** for the other generators, in Stormreach's slate blue, pale blue and frost white:
- Cliffs: Storm Cliff (irregular quilted blocks) and Storm Quilted (a regular grid). Both have
  **Block Tint** (each block a slightly different shade, like a patchwork quilt) and pom-poms in
  white, cream and pale blue.
- Rocks: Snowy Boulder, Storm Slab Stack (slabs shrink upward, **Stack Taper**) and Storm Pebbles.
- Mats: Storm Border.
- Foliage: Frost Grass, Frost Moss, Storm Bush and Storm Rope Vines.
- Crystals: Storm Crystal.

## Kith pillars (puzzles)

Element puzzle pillars, each holding a crystal (generator kind `PILLAR`, recipes in `recipes/pillars/`).
Every element comes as a **dormant** and an **active** pillar with the same silhouette, so the game can
swap one for the other when the right Kith wakes it.

| Element | Dormant | Active adds |
|---|---|---|
| Ember | stacked hexagonal felt columns on a ring of felt balls, a crater cup with a red crystal | glowing lava seams between the columns, sparks |
| Verdant | twisted felt trunk on splayed roots, two branching hands cupping a green crystal, fallen leaves | vines winding up with felt leaves and white flowers, leaves on the hands, sparkles |
| Storm | stepped felt tower with a tall back fin, two horns holding the crystal | glowing yarn lightning wrapping the tower, sparks |
| Tide | S-shaped felt wave curling over a teal crystal, cattails and shells at its foot | a glowing channel down the wave, resin droplets |
| Gloam | two felt strands twisted together, legs apart, opening into crescent horns | lavender wool wisps swirling, felt moths |

When active, the crystal and the effects carry the glow mask (`COLOR_1`).
In the FX data (`COLOR_2`), G runs 0 to 1 from the ground up, for a fill-up animation as the pillar
wakes, and R marks the loose sparks, droplets and moths.

Slots: `PG_PillarFelt`, `PG_PillarCrystal` (flat shaded), `PG_PillarDetail`, `PG_PillarGlow`,
`PG_FXDebris`. Each pillar is about 2 to 2.6 m tall (Scale 1), with the origin at the centre of the
base. 0.6k to 7k tris.

## Effects (Bond Arts)

Effect meshes for the Kith Bond Arts and projectiles, made like stop-motion effects: teased wool, felt,
twisted yarn, cut-paper confetti and clear resin beads (generator kind `FX`, recipes in
`recipes/effects/`). Each effect is one mesh for the engine to animate.

| Preset | Art | What |
|---|---|---|
| Vine Snare | vinesnare | thick felt vines curling into spirals out of a soil mound, glowing tips, clods and leaves thrown up |
| Fire Breath | firebreath | cone of teased-wool flame tongues, yellow to red to smoke, curling tips, scorch mark, sparks |
| Cinder Ember | meteor | spiky wool fireball with swept flame tufts, smoke wisps and a paper confetti trail |
| Chain Bolt | chainbolt | jagged bolt of two twisted yarn plies with branches, a fuzz burst and confetti |
| Tidal Wave, Rolling Wave | tidalwave | a curling (or rolling) wave of yarn strands, foam, resin spray |
| Pearl Aegis | aegis | a dome of wandering threads with resin beads and a sand ring |
| Bubble Spit | tide projectiles | resin bubbles and felt puffs along a stream |
| Dread Ring | dread | ring of felt spikes raking outward with glowing red eyes inside |
| Shadow Swarm | shadowstrike | wool cloud with felt bats flying out, sparkles |

What the engine gets:
- **Glow:** `COLOR_1` is the glow mask.
- **FX data:** `COLOR_2` carries three channels.
  - R is 1 on loose bits (confetti, clods, sparks, beads, bats), for scattering them as particles.
  - G runs 0 to 1 along the effect, or up from the ground. Use it for growing in, scrolling and
    dissolving.
  - B is a random value per piece, for flicker.
- **Directions:** streams and projectiles start at the origin and travel toward +X. Ground effects are
  centred on the origin.

Slots: `PG_FXFelt`, `PG_FXThread`, `PG_FXGlow`, `PG_FXBead`, `PG_FXDebris` (flat shaded) and
`PG_FXGround`. 4k to 16k tris each.

Not built yet from the refs: the skeleton army (characters, not effect geometry).

## Emberridge set (the volcano)

![Emberridge test](docs/emberridge_test.png)

"The mountain that never cooled". Built from the Gemini refs made with `docs/gemini_prompts_emberridge.md`
(the lava lake in the test render is a preview plane).

**Rocks:**
- **Volcanic Boulder**: clay plates with glowing seams and felt fuzz caught in the cracks
  (**Crack Fuzz**).
- **Obsidian Chunk**: crisp faceted resin, the one rock allowed sharp edges.
- **Sulphur Mound**: a shaggy yellow felt crust with pearl crystals.
- **Cinder Path** and **Crater Rim Stones**.

**Heat plants:**
- **Charred Ash Tree**: the bare wire tips glow like embers (**Ember Tips**).
- **Cinder Shrub**.
- **Heat-Loving Bloom**: paper bells in rust and ochre.
- **Volcanic Felt Cactus**: seamed felt pods with a flower on top (**Top Flowers**).
- **Ash Grass**.
- **Smouldering Fern**: yarn spirals with pom-poms along them (**Pom-poms Along**).

**Builds** (cardboard builder), with new slots `PG_Foil` (flat shaded), `PG_Lava` (glow in
`COLOR_1`) and `PG_Water`:

| Build | What |
|---|---|
| Basalt Columns | soft hexagonal clay columns on glowing lava |
| Volcanic Vent | lumpy clay mound with a glowing crater |
| Lava Crust | Cooling Lava Rock and Cooled Lava Crust: resin lava under clay plates, with bubbles and felt fuzz |
| Mountain Gate | card towers, clay boulders, crumpled foil gates, wire and a banner |
| Rope Bridge | sagging planks on rope between clay banks, with lava below |
| Mine Entrance | clay mound with a timber-framed tunnel, rails and a foil-lined cart |
| Hot Spring | terraced clay pools of resin water with steps |

Presets Volcanic Forge (dark card, a foil chimney cap from **Foil Chimney Cap**) and Ash Watchtower.

**Mats**: Volcanic Border, Volcanic Border Curve, Felt Ash Patch.

The teased-wool smoke and steam in the refs are effects for the engine, not meshes.

## Lanternrest set (the meadow village)

![Lanternrest test](docs/lanternrest_test.png)

"Where the songs still linger". Built from the Gemini refs made with `docs/gemini_prompts_lanternrest.md`.

**Trees** (tree generator):
- **Two-Tone Wrap**: the thread wrap spirals in two colours (Bark, Bark B), one per cord, like yarn
  wound round wire.
- **Flowers** and **Tuft Leaves**: little felt flowers (`PG_Petal`) and felt leaves sewn onto the
  tufts.
- Foliage **Felt Leaves** puts single stuffed leaves along the twigs (saplings).
- **Stump** cuts the trunk off under a moss cushion.
- **Lanterns** and **Lit Lanterns** hang cardboard lanterns from the limbs, baked into the mesh. The
  lit ones glow through `COLOR_1`.
- The **Lantern Tree** preset now has a huge two-tone wrapped trunk, a felt canopy with yarn curtains
  and 18 lanterns, one of them lit.

Presets: Meadow Shade Tree, Fruit Tree (red fruit beads), Young Sapling, Tree Stump.

**Singing plants** (foliage): plants that look as if they make music.

| Preset | What |
|---|---|
| Tuned Grass Harps | felt grass with wire harp frames strung with thread |
| Pan-Pipe Stalks | stuffed felt tubes tied with twine |
| Rattle Seed Pods | felt pods with bead dots on arching stems |
| Horn Flowers | pleated paper trumpets |
| Tiered Bell-Flowers | whorls of paper bells with pom-pom clappers |
| Meadow Blossoms | felt rosette with folded paper tulips |
| Accordion Blooms | standing paper fans |
| Clover Patch | felt clover with pom-pom flowers |

The new options behind these:
- Plant types Harps, Pipes, Tiered, Clover.
- Bell heads Paper Bell, Paper Horn, Rattle Pod.
- Rosette Paper Tulips and Paper Fans.

**Village** (cardboard builder):

| Builds | Pieces |
|---|---|
| Buildings | Forge (open smithy, clay hearth with glowing coals, anvil, tools), Stall (striped felt awning or shingle roof, goods, an optional glowing lantern string), Watchtower (braced legs, lit lantern, flag) |
| Props | Well (clay, sealed lid with a glowing flame rune), Practice Dummy, Signpost, Fence, Haystack, Handcart, Lamppost, Bench, Flower Box, Footbridge |
| Ruins | Ruined Wall (soft clay bricks, arch, moss, yarn ivy, flowers), Stone Lantern, Broken Pillar |

Huts gain:
- **Front Window**, card **Shutters** and a clay **Chimney**.
- **Roof Flowers**.
- A twig **Pen** with a trough.

Clay pieces use `PG_Clay`.

**Old stones** (rock generator):
- Runes with **Glyphs** Spirals.
- **Yarn Ivy** trailing from the top.
- **Foot Flowers** in moss tufts.
- A **Stone Ring** arrangement.

Presets: Old Standing Stone, Standing Stone Ring, Spiral Boulder Pile, Earthy Dirt Path (clay with
thumb-pressed footprints and moss along both edges).

**Mats**: Meadow Border, Meadow Border Curve.

The Hush ref (the same village drained to grey, with yarn unravelling) is a colour and shader effect
for the game rather than new geometry.

## Mirrormere set (lake, marsh, cardboard village)

![Mirrormere test](docs/mirrormere_test.png)

"A sky fallen into the reeds". Built from the Gemini refs made with `docs/gemini_prompts_mirrormere.md`
(the water in the test render is a preview mirror plane, not a library asset).

**Lakeside trees** (tree generator):
- **Lakeside Willow**: Foliage **Strands**, bunches of yarn draped over the twigs and hanging to just
  above the ground. Sliders: Bunches per Twig, Strands per Bunch, Strand Length, Strand Radius.
- **Swamp Sage**: arching wire branches hung with **Leaf Chains** (Strand Style), felt leaves on a
  cord with a yarn tassel at the end. Leaf Size sets the leaves.
- **Mangrove**: **Prop Roots** (Base & Roots): roots leave the trunk part way up and arch out and
  down to the ground. Its canopy is clusters of lumpy wool balls.
- **Aqua Scrub**: a small gnarled tree with a striped, twisted thread trunk.
- **Lake Coral**: a stubby branching felt coral with white tips.

**Beads** add pearl beads to tufts or strands, on their own slot `PG_Bead`.

**Marsh plants** (new foliage plant types):

| Type | What | Slots |
|---|---|---|
| Reeds | cattails: wire stems, fuzzy felt seed heads, long felt blades | `PG_Bark`, `PG_Petal`, `PG_Frond` |
| Lily Pads | floating stuffed felt pads with a wedge notch and a rolled rim, layered felt lotus | `PG_Frond`, `PG_Petal` |
| Pods | stuffed felt pods pinched along stitched seams, bead dots | `PG_Leaves`, `PG_Bead` |
| Bells | thread-wrapped wire crooks holding paper bell flowers (folded petals, crisp creases) | `PG_Vine`, `PG_Petal`, `PG_Paper`, `PG_Bead` |
| Rosette | rings of stuffed, cupped felt leaves | `PG_Frond` |
| Spirals | yarn-wrapped wire stems curling into spirals, pom-pom tips | `PG_Vine`, `PG_Leaves` |
| Driftwood | thread-wrapped wire branch lying on the ground, curled ends, thread wound round it | `PG_Bark`, `PG_Vine`, `PG_Bead` |
| Seaweed Mat | loops of yarn cord on the ground with pearls caught in them | `PG_Vine`, `PG_Bead` |

Grass also takes **Blossoms**: pleated paper fan flowers on thin stems. Presets: Cattail Reeds, Tide
Lily Pads, Dew Pods, Bell Lanterns, Leaf Rosette, Spiral Fronds, Marsh Blossoms, Curled Driftwood,
Seaweed Mat. 0.6k to 3.5k tris each.

**Lake stones** (rock generator):
- **Shells & Pearls**: little clay snail and scallop shells on the lower sides and at the foot
  (`PG_Shell`), and pearl beads pressed into the clay and sewn onto the moss (`PG_Bead`).
- Felt moss caps are now shaggy.
- **Cap Covers** One Side lays moss along one edge of a stepping stone.

Presets: Shoreline Rocks, Lake Overgrown Stone, Stepping Stone and Lake Pillar Stone (rounded clay
columns at different heights, for the double-jump crossings).

**Cardboard builder** (new generator, kind `BUILD`), with four builds:
- **Hut**: cardboard walls split around a door (it can stand ajar) and windows, gable ends, and a
  roof folded at a crisp ridge. Roof covers are Felt (a pillowy quilted sheet with a wavy hem),
  Shingles or Card. The roof carries felt moss clumps and yarn pom-poms, with yarn hanging from the
  eaves. It can stand on dowel stilts with X braces and thread wraps.
- **Shrine**: an open front on thread-wrapped posts, with paper bunting and a bell.
- **Jetty**: uneven cardboard planks on twig posts (some forked) with thread wraps, sagging rope
  rails on one or both sides, and moss at the feet.
- **Boat**: a rowboat whose cardboard hull bends only at its creases, with a felt lining, plank
  seats and oars.

Slots:
- `PG_Card` (flat shaded).
- `PG_Wood`, `PG_Thread`, `PG_Felt`, `PG_Moss`.
- `PG_Leaves`, `PG_Paper`, `PG_Bead`.

Origins:
- Huts and shrines stand on z = 0 with the door toward -Y.
- Jetties start at the shore end and run toward +Y.
- Boats float with the waterline at z = 0.

Three more builds: **Water Tower** (a corrugated card tank with a felt cap on braced dowel legs, with a ladder
and pipe), **Drying Rack** (dowel A-frames with a string net, cork floats and yarn hung over the bar) and
**Lantern** (layered card with paper windows and a wire handle; Crushed tilts it as if washed up, and Glow
lights the windows through the `COLOR_1` mask).

Presets: Fisher Hut, Lakeside Cottage, Shingle Hut, Shoreline Shrine, Tide Shrine, Jetty, Long
Boardwalk, Rowboat, Water Tower, Drying Rack, Washed-up Lantern, Lit Lantern. 0.3k (boat) to 5.5k tris.

**Ground mats**: Tide Border, Tide Border Curve, Sandy Shore Mat.

Not built yet from the refs: cotton-wool clouds on wires and the glass buoy.

## Mushrooms and crystals (the Gloamwood set)

![Gloamwood test](docs/gloamwood_test.png)

**Mushrooms** (stuffed felt): puffy caps with a thick rolled rim (own slot `PG_MushRim` and colour) and
radial gills underneath, bending stems with a bulb at the base (giants get twisted fabric folds: Fabric
Folds, Fold Depth, Stem Twist), felt spots, optional skirt ring. Forms: Single, Cluster (on a moss
mound), Giant (mushroom tree with little ones at its foot) and Bracket (shelves for trunks and
cliffs; flat back at y = 0, sticking out toward -Y). Slots: `PG_MushCap`, `PG_MushRim`,
`PG_MushStem`, `PG_MushGill` (glow), `PG_MushSpot` (glow), `PG_Moss`. Presets: Toadstool, Toadstool Cluster,
Brown Cluster, Glow Mushroom, Glow Cluster, Giant Glow Mushroom, Bracket Shelves, Glow Brackets.

**Crystals**: clusters of pointed prisms on a clay or moss base. Style Felt (stuffed facets with
pinched seams, rounded tip) or Resin (flat facets, crisp edges: the one material where crisp is
right). A ring of felt balls (felt style) or shaggy moss tufts (resin) circles the feet (Base Balls).
Slots: `PG_Crystal` (glow), `PG_Rock`, `PG_Moss`, `PG_Leaves`. Presets: Gloam Crystals, Teal Crystals,
Resin Shards, Crystal Spire, Storm Crystal, Ember Crystals.

**Geodes** (stitched felt): a lumpy felt shell cut in half; the cut face shows puffy rolled bands in
rings (shell, dark, light, accent) stepping down into a hollow heaped with felt balls that can glow.
Forms: Half (Tilt 0 lies cut-face up, 90 stands on edge facing -Y) and Pair (both halves). Slots:
`PG_GeodeShell`, `PG_GeodeBand`, `PG_GeodeCavity`, `PG_GeodeBead` (glow). Presets: Ember, Amethyst,
Gloam, Geode Pair, Standing Geode, Giant Geode. About 6.5k tris per half.

Glow everywhere comes from the `Glow` colour attribute (`COLOR_1` in the GLB), so an engine shader can
use it as an emission mask; the Blender materials only preview it.

**Gloam presets** for the other generators: Gloam Twisted and Gloam Bare trees, Gloam Fern, Bush,
Moss and Hanging foliage, Gloam Cliff, Gloam Border mat and Gloam Boulder, all in Gloamwood's
violet, indigo and teal.

Budgets: single mushrooms 1.6k to 1.7k tris, clusters about 10k to 11k, giants 8k, brackets 2.7k;
crystals 0.6k (resin) to 3.3k (felt clusters).

## The add-on

Install `addon/procgen_assets.zip` (Preferences > Get Extensions > Install from Disk), or run
`dev_load.py` in Blender for development. Sidebar (N) > ProcGen: add rocks/trees from presets,
edit sliders live, roll seeds, make variants, export GLB. Scripting:

```python
bpy.ops.procgen.add(kind='TREE', preset='Lantern Tree', seed=42)
obj = bpy.context.active_object
obj.pg_tree.twist = 1.5          # live rebuild
bpy.ops.procgen.add(kind='CLIFF', preset='Cliff Wall', seed=3)   # params on obj.pg_cliff
bpy.ops.procgen.add(kind='FOLIAGE', preset='Rust Fern', seed=5)  # params on obj.pg_foliage
bpy.ops.procgen.add(kind='RUG', preset='Border Curve', seed=2)   # params on obj.pg_rug
bpy.ops.procgen.add(kind='MUSHROOM', preset='Glow Cluster', seed=6)   # obj.pg_mushroom
bpy.ops.procgen.add(kind='CRYSTAL', preset='Gloam Crystals', seed=7)  # obj.pg_crystal
bpy.ops.procgen.add(kind='GEODE', preset='Ember Geode', seed=1)       # obj.pg_geode
bpy.ops.procgen.add(kind='ROCK', preset='Rune Stone', seed=1)     # obj.pg_rock.runes = 6, ...
bpy.ops.procgen.add(kind='BUILD', preset='Fisher Hut', seed=1)     # obj.pg_build.stilts = 1.5, ...
# with a curve active:
bpy.ops.procgen.cliff_run(preset='Cliff Wall', seed=4, height=7.0, tiers=0.4)
bpy.ops.procgen.stair_run(preset='Storm Stair Step', seed=5, rise=0.3, markers='BOTH')
```

Presets: cliffs: Cliff Wall, Cliff Wall Wide, Cliff Wall Narrow, Cliff Tall, Canyon Wall,
Cliff Low Ledge, Cliff Corner Inner, Cliff Corner Outer, Cliff Pillar, Overgrown Cliff, Bare Cliff,
Layered Cliff, Magma Cliff, Storm Cliff, Storm Quilted. Trees: Fuzzy Ancient, Lantern Tree, Ember Twist,
Ash Tree, Elder Giant, Gnarled Olive, Windswept, Small Pine, Pine, Windswept Pine, Snowy Pine. Rocks: Boulder, Huge
Angular Boulder, Lumpy Boulder, Magma Rock, Patchwork Boulder, Jagged Ridge, Slab Stack, Shard Pile,
Rock Cluster, Mossy Boulder, Standing Stone, Crag, Pebble, Low-Poly Stylized, Rune Stone, Rune Boulder,
Storm Rune Stone, Storm Rune Tablet, Storm Rune Boulder, Snowy Boulder, Storm Slab Stack, Storm Pebbles,
Stair Step, Storm Stair Step, Snowy Stair Step, Mossy Stair Step.

Budgets at default detail: trees 15k to 45k tris, single rocks 5k, multi-piece rocks 9k to 10k,
crag 20k, cliff pieces 5k to 20k including overgrowth (8 m wall about 9k, 16 m canyon wall
about 20k, magma cliffs 15k because of a finer grid for clean cracks). Lower Detail, Rim Tufts and
Hanging Cords for cheaper versions.
