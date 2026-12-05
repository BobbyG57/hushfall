# src/whisker: one Cinderpup, done slowly

A single Kith built to hold up to a macro lens, live in the browser on the game's vendored three.js.
The story of how it got here, pass by pass, is in `docs/whisker/journal.md`. The page is
`whisker.html`.

## How it is made

| File | What it does |
| --- | --- |
| `sdf.js` | Signed distance shapes and smooth joins: the "wool" the pup is sculpted from. |
| `pup.js` | The sculpt. Every proportion is in `P` at the top; face parts are placed relative to the head. Also where each wool colour goes, the bone groups and the fuzz mask. |
| `flame.js` | The tail's felt flame: twelve replacement sculpts, one per stop-motion frame. |
| `mesher.js` | Surface nets: field to triangles, normals from the field. |
| `bake.js` | Per vertex: occlusion, thickness (light through the ears), wool colours, bone weights. |
| `strands.js` | Stray fibres rooted on the baked felt. |
| `fibres.js` | Wool drawn fibre by fibre: a 2D felt tile and a 3D volume of loose fibres. |
| `worker.js`, `fibreWorker.js` | Run the sculpt, bake and fibre drawing off the main thread (about ten seconds). |
| `shaders.js` | All the GLSL: felt, fuzz shells, stray fibres, flame, glass beads, thread, table, far wall, finish. |
| `post.js` | Bloom and the macro lens (depth of field from real optics). |
| `main.js` | The set, the lights, the 12 fps performance, the camera, and `window.__whisker` for the shot tool. |

## Tuning

- `LOOK` in `main.js`: lights, wool palettes, fuzz, strays, lens, tone. Override live with
  `?set={"exposure":1.2}` or `window.__whisker.set({...})`.
- `P` in `pup.js`: the sculpt. Override with `?sculpt={"head":{"r":[2,1.6,1.55]}}`.
- `PERFORM` in `main.js`: the loop (breath, tilt, wag, ear flick, handling jitter).

## Photographing passes

```bash
node tools/whisker/shoot.mjs --q frame=0 --sheet hero,front,side,back,face,top --out pass.png
```

```bash
node tools/whisker/shoot.mjs --q fixed=1 --frames 96 --shot hero --w 960 --h 720 --orbit 0.12 --outdir frames/
```

The first takes a contact sheet; `name@33` in a sheet holds frame 33. The second records the loop.
Needs the game's server on port 8765 and Google Chrome. `python3 tools/whisker/keep.py pass.png p15`
keeps a picture for the journal.

## Speed

Measured in Chrome on the M4: 60 frames a second at 1080p. The shadow is redrawn only when the
puppet changes (12 times a second), the fuzz shell count follows its size on screen, and on a dense
screen the page lowers its resolution only if frames run long (`?fixed` turns that off).
