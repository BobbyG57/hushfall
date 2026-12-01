# Crafted Vael: maps, structures, exploring and puzzles

A plan for turning the open valley into a crafted world: Lanternrest as a hub,
a short **transition map** between it and every biome, each biome split into a
few small maps, buildings you can walk into, and exploring and puzzles that use
the Kith you already collect.

All of it is **blocked out and playable**. On the title screen choose
**Map blockout (preview)** (or add `?blockout` to the address). It uses your
real hero, Kith, combat and camera, but keeps its own save, so your journey is
never touched. Section 11 explains how to play and edit it.

Nothing in the real game changed except that title-screen entry.

---

## 1. The shape of the world

Today Vael is one 640 x 640 heightfield in five regions, joined by four passes.
It is big and sparse: the lookdev work found that the gap between the game and
the felt reference is level design, not rendering ("the region is big and
sparse, the volcano fills the view").

The crafted version is a **hub with spokes**, built from small maps:

```
                              Stormreach (3 maps)
                                      |
                              [Windstair Foot]          transition, chapter 4
                                      |
 Gloamwood (3 maps) ── [Duskhedge] ── LANTERNREST ── [Cinderwalk] ── Ashfoot ─ The Flows ─ The Crater
     chapter 5          transition    (the hub)        transition          Emberridge, chapter 2
                                    /       |
                     [The Old Stones]   [Reedmouth]                          transition, chapter 3
                     chapter 1, with        |
                     the Shrine of Roots  Mirrormere (3 maps)
```

Rules every map follows:

| Rule | Why |
| --- | --- |
| **A few minutes each.** Roughly 60 to 130 units across, 1 to 2 screens in the fixed view. | Small maps can be dressed densely, which is what the felt look needs. |
| **One idea each.** Ashfoot is height, The Flows is a lava river, Reedmouth is water. | Players remember places by what they did there. |
| **The next map shows itself first.** A crest, a gap in the cliffs, a beacon. | You always know where you are going. |
| **A way home.** A Waystone, or a shortcut that opens from the far side. | Backtracking is short, so coming back later is fun. |
| **Edges you can see.** Cliffs, hedges, water. Never invisible walls. | The current crest-limit already works this way. |
| **Exits fade.** Walk off an edge, a short fade, the next map. | The game already does this between regions; it is cheap and hides loading. |

---

## 2. Transition zones

You asked for a transition between the Lantern Tree and the biomes. Every road
out of Lanternrest now runs through one, and they all follow the same pattern,
which is the first half of the chapter rhythm in STORY.md:

1. **Leave by a gate** you can see from the Lantern Tree.
2. **Arrive.** Someone who lives at the edge (Tamsin the charcoal burner, Fisher
   Ide, a grey villager).
3. **Learn.** The chapter's new enemy, alone (the first Brute, Warder, Wraith).
4. **Prepare.** A warm egg of the counter element in a nest, right before you need it, with a Waystone beside it: the egg goes straight to the pen, and resting at that Waystone hatches it (wild Kith are switched off; Kith come from eggs, see `src/eggs.js`).
5. **Use the counter as a key.** One small element puzzle on the main road.
6. **Threshold.** A Waystone, a vista of the biome, then the Hush veil.

The ground, trees, fog and music **blend from meadow to the biome across the
map**, so you feel the change walking rather than at a loading line.

| Gate | Transition map | Chapter | Its key | Beyond |
| --- | --- | --- | --- | --- |
| North west | **The Old Stones** | 1 | Ember burns brambles (or fight the long way round) | the Shrine of Roots, in the same map |
| East | **Cinderwalk** | 2 | Tide puts out Hush-fire; a kiln to explore | Emberridge (blocked out, 3 maps) |
| South | **Reedmouth** | 3 | Storm wakes a drawbridge; crates make stepping stones | Mirrormere |
| North | **Windstair Foot** | 4 | Verdant grows a vine up a cliff; an updraft | Stormreach |
| West | **Duskhedge** | 5 | Timed lanterns lift the Hush fog; a four-element lock | Gloamwood |

**Where the veil goes.** The veil sits at the *far* end of each transition map,
not at the hub gate. You can walk into Cinderwalk in chapter 1, meet Tamsin,
see the smoke over the crest, and find the veil. That teases the next chapter
and makes the hub feel bigger without adding content.

<img src="docs/blockout/east.png" width="640" alt="Cinderwalk from above">

*Cinderwalk: meadow on the left drying to ash on the right. Tamsin's hut and the
kiln (north), the hot springs (south), the lone Brute on the road, the Hush-fire
in the narrows (blue: it wants Tide), the Waystone, the crest and the veil.*

---

## 3. Biomes as three maps

Each biome becomes three maps with a job each. Emberridge is blocked out:

| Map | Job | Its idea |
| --- | --- | --- |
| **Ashfoot** | fights and exploring | three heights of ground; a gate at the bottom that opens from the top terrace; cracked stone hiding a shard; lava threads to hop |
| **The Flows** | traversal | a lava river: hop the stones, or cool a channel with Tide a stride at a time |
| **The Crater** | the set piece | a rim road, a lava lake, the shrine on its island, the last two strides of causeway still molten |

The others, planned the same way:

| Biome | Map 1 | Map 2 | Map 3 (shrine) | The counter used as a key |
| --- | --- | --- | --- | --- |
| Mirrormere | the Shore | the Drowned Village (walk-in houses half under water) | the Mere Heart | Storm powers winches, lifts and bridges |
| Stormreach | the Stair | the Spires (updrafts between rock towers) | the Summit | Verdant grows vines and roots to climb or hold you against wind |
| Gloamwood | the Hedge Paths | the Sunken Choir (a ruined village under fog) | the Court | every element, and lanterns against the Hush |

<img src="docs/blockout/ember1.png" width="520" alt="Ashfoot from above"> <img src="docs/blockout/ember2.png" width="480" alt="The Flows from above">

---

## 4. Entering structures

Three tiers, chosen by size:

| Tier | Examples | How it works | Cost |
| --- | --- | --- | --- |
| **Walk-in** | Maren's and Wren's houses, Tamsin's hut, the fisher's hut, the Rootkeeper's hut | Walk through the door and the roof fades away. No cut, no loading. Tall things between you and the camera fade too. | almost nothing |
| **Interior map** | the Old Kiln; later caves, mines, towers, the Drowned Village's cellars | A door loads a small map of rooms, like a mini shrine. You come back out at the same door. | one small map |
| **Shrine** | the five shrines | The existing room chains, plus one or two **puzzle rooms** that use the element the region taught. | rooms already exist |

The fixed camera is why walk-in houses work so well: the camera looks north
over the south wall, so walls on the south side of any room are drawn low and
roofs lift. The blockout does that automatically.

<img src="docs/blockout/kiln.png" width="260" alt="The Old Kiln from above">

*The Old Kiln: room 1 has a crate and a plate, room 2 has two braziers, a fight
and a bramble alcove, room 3 has the reward and a lever that opens the side
passage back to the entrance.*

---

## 5. Exploring

**Your Kith are keys.** Your blade already takes the element of the Kith beside
you. In the crafted map it also changes what your blade does to the world:

| Element | Does | Seen in |
| --- | --- | --- |
| Ember | burns brambles, lights braziers | Old Stones, Cinderwalk, the kiln |
| Tide | puts out Hush-fire, cools lava into stone | Cinderwalk, The Flows, the Crater |
| Storm | wakes dead crystals (winches, lifts, bridges) | Reedmouth |
| Verdant | wakes seed pods that grow vines and ramps | Windstair Foot |
| Gloam | (later) shows hidden paths in Gloamwood | not blocked out |
| any strike | lights lanterns for a short while | Duskhedge |
| a heavy attack | breaks cracked stone | Ashfoot |

This is the Pokemon idea of moves that open the world, but without items: it
uses the party you already build, and each region's counter (from the strategy
table in STORY.md) is also the key that gets you through it. Picking your party
at a Waystone becomes part of exploring. A wrong element gives a hint ("They
look ready to burn. (Ember)") instead of nothing.

**Relics are keys too.** The Tidewalker Pearl's double jump reaches ledges three
up (every map should have one you can see early and reach later). Later:
Stormstride could dash through thin Hush barriers, the Hollow Crown could clear
the last of the fog.

Other exploring tools in the blockout:

- **Shortcuts that open from the far side** (Ashfoot's gate, the kiln's loop).
- **One-way drops** home (the Old Stones plateau).
- **Two ways to one goal**, a key or a fight (the Old Stones brambles or camp).
- **Landmarks** you see from the start (the stone ring, the Lantern Tree, the volcano from the crest).
- **Updrafts** as a Stormreach traversal toy.

Not built, worth adding: Pip's rumours as a short "Leads" list (already in
STORY.md), and a map that fills in as you explore.

---

## 6. Puzzles

Simple pieces, combined:

| Piece | Rule |
| --- | --- |
| plate | held down by you or a crate |
| crate | walk into it to push one cell; it sinks into deep water and becomes a stepping stone |
| lever | opens something once, usually from the far side |
| gate, fog, bridge, vine | open when everything in their list is on |
| brazier, crystal, seed pod, pedestal | switched on by the right element |
| lantern | lit by any strike, goes out after a while |
| Hush-fire, brambles, cracked stone, molten rock | cleared by the right element or move |

Principles the blockout follows (and one it learned the hard way):

- **Teach, test, twist.** Brambles are a key in chapter 1, a bonus in chapter 2.
- **Puzzles share rooms with fights.** The kiln's braziers sit in the Husks' room.
- **No softlocks.** The kiln's plate first sat one cell from the wall, and a crate
  pushed one cell too far got stuck for good. Now the plate is against the wall,
  so pushing north always ends on it. Leaving a map also resets its crates.
- **Timing, not twitch.** Duskhedge's lanterns give twenty seconds: a route to
  plan, not a reflex test (Skarn already tests reflexes).
- **Shrine puzzle rooms:** add a `puzzle` room type to `shrine.js` between the
  fights, using the same pieces.

---

## 7. Combat in the crafted map

- Camps are **placed as beats**, not scattered: the lone Brute on the road, a
  Warder on a narrow boardwalk, a Wraith on a stair.
- **Camps wake when you can see them.** In the kiln, Husks behind a shut gate
  used to wake early and hit through the bars; now nothing wakes through walls.
- Fights and puzzles overlap (Duskhedge's camps sit on the lantern route).

---

## 8. What it means for the current code

Keeps working as it is: combat, Kith and Kith eggs, enemies, bosses, shrines,
story, dialogue, saves, both cameras.

Changes, if we build it for real:

1. **Map format.** The blockout grids (`src/blockout/maps.js`) become the layout
   for each map. Blender zone files then dress a map instead of a whole region
   (the existing `blender/zones/*.blend` round trip already works per zone).
2. **Ground.** Either keep heightfield terrain per map (made by
   `make_world.py`, but per map), or build ground from the grid and dress it.
   The felt splat look from `lookdev.html` gets cheaper the smaller the map is.
3. **Saves.** Echo Shards, chests and Waystones get fixed places per map, so
   old saves need a one-time mapping (found shards stay found by id).
4. **Regions.** `world.js` regions become maps; passes become exits.

---

## 9. Decisions I made for you (easy to change)

You were at work, so these are defaults, not settled:

| Decision | Default | Alternative |
| --- | --- | --- |
| Hush-fire in Cinderwalk | a **hard gate**: you need Tide (the springs are right there) | a longer way round, so it is optional |
| Where veils sit | the **far** end of each transition map | at the hub gates |
| Map size | a few minutes each | fewer, bigger maps |
| Between maps | a short fade | seamless streaming (more work) |
| Small houses | walk-in, roof lifts | every door loads an interior |
| Element puzzles | strike with your blade | Bond Arts too (Fire Breath burns brambles) |

Two things I noticed:

- **Your saved options use the free camera**, while the classic overhead view is
  the default. The blockout works in both (the free camera stops at walls).
  The crafted map leans toward the overhead view: roofs lift, south walls stay
  low. Worth deciding which camera is the real one.
- **Maps that run south** (Reedmouth) show less of what is ahead in the fixed
  view. Either keep them narrow or let the camera lean ahead the way you walk.

---

## 10. Suggested build order

1. Play the blockout and mark up what feels right and wrong (edit `maps.js`, it is quick).
2. Pick a camera.
3. Build one spoke for real: Lanternrest, Cinderwalk and Emberridge's three maps,
   dressed in felt. That is chapter 2 end to end.
4. Shrine puzzle rooms in `shrine.js`.
5. The other spokes, one chapter at a time.
6. Leads list and a map that fills in.

---

## 11. Playing and editing the blockout

**Play.** Title screen, **Map blockout (preview)**, then New Game or Continue.
The first time, it copies your real save (your hero and Kith) into its own save
slot and only ever writes that one. **Back to the real game** returns to normal.
Reloading the page resets every puzzle. Add `?blockout=east` to start in one map
(ids: `hub`, `stones`, `east`, `kiln`, `ember1`, `ember2`, `ember3`, `south`,
`north`, `west`). In the browser console, `dbg.map('kiln')` jumps to a map.

**Read it.** Yellow **?** posts explain each idea (press A or Space next to one).
Colours: cyan is a way out, yellow is something to use, the element colours
mean "needs that element", purple is the Hush, each level of ground is a step
brighter. One floor square is 2 x 2 units.

**Kith for the puzzles.** The four pedestals in Oona's grove lend you a Kith of
each element (a blockout tool; in the real game this is your party).

**Edit.** Each map is a `paint(p)` function in `src/blockout/maps.js` using a few
tools (`p.rect`, `p.path`, `p.road`, `p.house`, `p.obj`...). The legend is at the
top of that file. After editing:

```bash
node tools/blockout/check.mjs
```

checks every map: unknown characters, ramps too steep, and anything you cannot
reach from where you arrive (add `-p` and a map id to print its grid).

```bash
node tools/blockout/atlas.mjs
```

redraws the pictures in `docs/blockout/`.

**Files.** `src/blockout/maps.js` (the maps), `grid.js` (painting, heights,
ramps), `area.js` (building a map as a game area: ground, collision, puzzle
pieces), `blockout.js` (moving between maps, lending Kith), `flag.js` (the
`?blockout` switch and its save slot).

### All the maps

| | |
| --- | --- |
| <img src="docs/blockout/hub.png" width="380" alt="Lanternrest"><br>**Lanternrest**, the hub | <img src="docs/blockout/stones.png" width="340" alt="The Old Stones"><br>**The Old Stones**, chapter 1 |
| <img src="docs/blockout/south.png" width="260" alt="Reedmouth"><br>**Reedmouth**, to Mirrormere | <img src="docs/blockout/north.png" width="280" alt="Windstair Foot"><br>**Windstair Foot**, to Stormreach |
| <img src="docs/blockout/west.png" width="380" alt="Duskhedge"><br>**Duskhedge**, to Gloamwood | <img src="docs/blockout/ember3.png" width="320" alt="The Crater"><br>**The Crater**, Emberridge 3 of 3 |
