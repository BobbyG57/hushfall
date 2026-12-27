# Hushfall

A fresh start. The first playable build was cleared out in December 2026; the
writing, art references and 3D models were kept.

## What is here

- `STORY.md`: the story, cast, chapters and how the player learns.
- `WORLD_DESIGN.md`: the plan for a crafted Vael. The playable blockout it
  mentions went with the old build; its map pictures are in `docs/blockout/`.
- `docs/whisker/`: the felt look study (one Cinderpup, pass by pass).
- `docs/old-build/`: the old game's guides, and the source files that hold its
  dialogue, Kith, stats and maps. For reading; they do not run on their own.
- `assets/models/`: the hero and 53 environment pieces (GLB).
- `blender/`: the Blender files for the hero and those pieces.
- `tools/AssetLib/`: the environment asset generators, recipes and image prompts.
- `whisker.html`, `src/whisker/`: the felt Cinderpup, a 3D model built in code.
  To see it, run `python3 server.py` and open http://localhost:8765/whisker.html

## Getting the old build back

The last commit with the complete old game is
`d6209d712cb4dbae5a81215604c327f46c0519ab`. To bring it back on its own branch:

```bash
git switch -c old-build d6209d712cb4dbae5a81215604c327f46c0519ab
```

The finished AssetLib models (280 GLBs and `library.blend`) were last stored in
git just before commit `cbdc979`:

```bash
git archive -o assetlib-models.zip cbdc979^ tools/AssetLib/glb tools/AssetLib/library.blend
```
