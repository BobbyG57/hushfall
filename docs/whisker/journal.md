# One whisker: a Cinderpup, done slowly

The experiment (4 December 2026): instead of making a lot quickly, make one thing as well as I can,
taking as many passes as it needs. The one thing is the **Cinderpup**, the first Kith most players
meet ("loyal, loud, and slightly on fire at all times"). In the game today it is eleven boxes and
cones. The goal is a needle-felted miniature that holds up to a macro lens, running live in the
browser on the game's own three.js, so it can go into the game afterwards.

## The bar

Written before the first line of code, so the passes are judged against something fixed. A pass
is only "better" if it moves one of these, and the work is done when every line is a yes.

**It reads as a real object**
1. Someone shown a still for two seconds says "a felted wool puppy", not "a 3D render".
2. Forms are soft, firm and a little lumpy, like wool stabbed into shape. Joins are felted
   together, never two shapes poking through each other. Nothing is perfectly symmetric.
3. The surface is matte wool: fine fuzz on every edge, a few stray fibres catching the light,
   colour made of many fibre shades, never a flat fill. No plastic shine, no facets, no banding.
4. Markings (cream muzzle and bib, charcoal "cinder" socks and ear tips) end in fibres, not lines.

**It has a face you care about**
5. Glass bead eyes, set into the felt, with a crisp catchlight that is the shape of a window.
6. A small felted nose and a stitched mouth. The expression reads as eager and friendly.
7. It looks like a pup at a glance, from any side, at thumbnail size, and like no existing
   character (no stripes, no mane: a felted puppy with a fire tail).

**It is slightly on fire**
8. The tail ends in a tuft of glowing roving that flickers frame by frame and lights the pup
   and the ground warmly.

**It is photographed, not rendered**
9. Soft key light with a soft shadow, warm bounce from below, a rim that makes the fuzz glow.
10. A macro lens: eyes in focus, the far ear and the background soft, a little grain.

**It moves like stop-motion**
11. Twelve frames a second. It breathes, tilts its head, flicks an ear. The fuzz "boils" a little
    between frames, the way wool does when an animator handles it.

**It can go into the game**
12. Live in the browser at 60 frames a second on the M4, built on the game's vendored three.js,
    nothing downloaded at run time.

## Passes

Each pass: what I changed, a picture, what is still wrong. Pictures are in `passes/`.

### Pass 1: the first sculpt
![](passes/p01.jpg)
Signed-distance shapes (ellipsoids, rounded cones) felted together with smooth joins, meshed at half a
millimetre. Clay shading, one soft key light.
**Wrong:** it is a kitten or a fox, not a pup. The muzzle barely sticks out (the one thing that says
"dog"), the ears are lynx-tall, there is a neck, thin long legs, small paws, toe grooves came out as
dimples, the tail is a stub with a lightbulb on it, and there is no nose.

### Pass 2: a snout and a nose
![](passes/p02.jpg)
Longer snout, felted nose with nostrils, chunkier legs and bigger paws, toe grooves that follow the
paw's surface, a stitched mouth.
**Wrong:** the mouth has a tick in the middle like a fang and the thread floats in and out of the felt;
the cream mask runs back to the ears as a band; the beads sit *on* the face, not in it; the tail has
rings; still too much neck.

### Pass 3: the face settles
![](passes/p03.jpg)
Face parts now placed relative to the head (so proportions can change without breaking them), beads
sunk 62% with a thin felt lid pulled up round them, an ω smile laid on the real felt surface in a
groove, the cream mask limited to snout, chin and the front of the cheek puffs. Backdrop by view
direction, so the table no longer has an edge.
**Wrong:** ears are blades from the side, the head is narrower than the haunches (a chibi pup needs the
opposite), the tail still has rings.

### Pass 4: proportions
![](passes/p04.jpg)
Head wider than the haunches, thicker ears set wider, the tail sampled finely (the rings were spline
segments, not lighting).
**Wrong:** the tail is still a felt stick with a yellow cap. It is supposed to be on fire.

### Pass 5: the flame
![](passes/p05.jpg)
A felted flame with a light inside, the way a felter would make one: it glows brightest where the
wool is thinnest and nearest the light. Twelve replacement sculpts, swapped at 12 frames a second
(stop-motion animates fire by replacement). Bloom.
**Wrong:** a white blob over one eye and orange specks by the paws. Found by reading the frame
buffer back: single samples near 65,000 (the top of a half float). Cause: with 4x MSAA, values baked
per vertex were evaluated at pixel centres outside thin triangles and extrapolated far out of range,
so `exp(-thickness)` exploded. Centroid interpolation and clamps fixed it: zero bad pixels, peak 2.5.

### Pass 6: wool
![](passes/p06.jpg)
![](passes/p06-face.jpg)
A felt texture drawn fibre by fibre: 6,000 crimped fibres, each a random walk with soft edges, in a
tile that wraps. Seen from three sides, the fibre lying highest wins. Each fibre carries its own
random number, and where two wool colours meet *each fibre decides for itself* which colour it is,
so the cream mask frays into the rust the way real felt does instead of an airbrushed edge.
**Wrong:** up close the fibres read as hay (too long, too much contrast), the outline is perfectly
smooth (the biggest tell), the mouth thread is a rubber tube, the nose is grey clay, the brow dots
look like paint, the cream is blown out.

### Pass 7: fuzz
![](passes/p07.jpg)
![](passes/p07-face.jpg)
22 shells: the surface drawn again, pushed out a little each time, each keeping only the loose fibres
of a 3D fibre volume that pass through it. Every fibre reaches its own height. Fibres glow when lit
from behind. Shadows looked up per vertex (fine enough for fuzz, 30 times cheaper).
**Wrong:** too dense: it reads as flocked velvet or fleece, not firm needle felt. Fuzz creeps over
the nose and mouth. The flame is a clean candle shape with no fibres at all.

### Pass 8: tamer fuzz, a fibrous flame
![](passes/p08.jpg)
![](passes/p08-face.jpg)
Most fibres now stay short and only a few reach out, face-on you see down between them to the felt,
and the felt round the eyes, nose and mouth is worked tight (no fuzz creeping over the face). The
flame got its own glowing loose fibres.
**Wrong:** it looks like a very good render, not a photograph: a clean beige studio, everything
equally sharp, the flame a flat yellow.

### Pass 9: a macro lens
![](passes/p09-face.jpg)
Depth of field from real optics: focal length from the field of view on a small sensor, f/8 to
f/11, focused on the nearer eye the way a macro photographer would. The far ear and the chest go
soft. First try smeared the subject's colour into swirls along the outline; fixed by limiting how
far a blurred pixel may borrow from coarse copies of the image.
**Wrong:** still a beige void behind it. Nothing says "on a table, in a room".

### Pass 10: a table and a room
![](passes/p10.jpg)
A charcoal felt table, the pup's soft contact shadow on it, the far wall dusky with out-of-focus
lights, moodier light. A film-like tone curve (AgX) instead of a plain one.
**Wrong:** the rust turned salmon pink (AgX desaturates bright colours), and the background lights
are huge beige discs that pull the eye away.

### Pass 11: rust again
![](passes/p11.jpg)
AgX's "punchy" look (a power and saturation in AgX's own space), the wool's blue taken almost to
nothing, which is what makes rust rust and not salmon. The background lights shrunk to the size the
lens would actually blur a far point to, fewer, amber.
**Wrong:** the outline is still too perfect. Real felt always has a few long fibres standing out.

### Pass 12: stray fibres
![](passes/p12.jpg)
![](passes/p12-face.jpg)
Four thousand curling fibres rooted on the felt, each a ribbon one pixel wide that turns to face the
camera. A wool fibre is about 30 microns, far thinner than a pixel, so each is drawn only as opaque as
it is thin. They catch the rim light at the silhouette exactly the way they do in macro photos of
needle felt.
**Wrong:** on the cream they read as grey stubble, a dirty beard. And it is still a statue.

### Pass 13: it moves
![](passes/p13-motion.jpg)
![](cinderpup-loop.webp)
An eight-second loop at 12 frames a second, on seven bones: it breathes the whole time, wags
(the flame swinging with the tail), tilts its head (the puppy question), flicks an ear while it
thinks, comes back, gives a quick eager nod. Every move eased the way an animator spaces one, and
every frame has a hair of "handling" so nothing ever returns to exactly the same place. The fuzz
already boiled.
Found while posing: the bead eyes were carried by the head bone in the wrong order, so they slid out
of their sockets during the tilt.
**Wrong:** at 1080p it ran at 56 frames a second, not 60. Cream strays still grey.

### Pass 14: sixty, and tidy cream
![](passes/p14.jpg)
Speed: the key light's shadow only changes when the puppet does (12 times a second), so it is
redrawn then and not every frame; the number of fuzz shells follows how many pixels the fuzz covers;
fewer shadow taps; a lighter table mesh. On a retina screen the page steps its resolution down only
if frames run long. Measured in Chrome on the M4: 60 at 720p, 60 at 1080p, and a 1280x720 window at
retina density settles at 1.55x and holds 60.
Look: strays on the cream thinned out and lit by the fill from their own root (no more stubble);
the odd rust fibre in the cream made a light one (dark ones read as crumbs); a little less bloom.

## Where it ended

![](passes/final-hero.jpg)
![](passes/final-face.jpg)

Before and after (left: the Cinderpup in the game today, in its felt look):
![](before-after.jpg)

Against the bar:
1. Felted wool puppy at a glance: yes.
2. Soft, firm, lumpy, felted joins, not symmetric: yes (every form carries its own lumps).
3. Matte wool, fuzz on every edge, stray fibres, many fibre shades: yes.
4. Markings end in fibres: yes, every fibre picks its own colour at a boundary.
5. Glass beads with a window catchlight: yes, the cross bar of the window is in each eye.
6. Felt nose, stitched mouth, eager and friendly: yes.
7. A pup from any side and at thumbnail size: yes. The back is the weakest view.
8. Flickering felt flame that lights the pup and table: yes.
9. Soft key and shadow, warm bounce, rim on the fuzz: yes.
10. Macro lens, grain: yes.
11. Twelve frames a second, breathes, tilts, flicks, fuzz boils: yes.
12. 60 frames a second on the M4 on the game's own three.js, nothing downloaded: yes up to 1080p.

What I would still change: the back view is plain (a felter would add a little ruff where the head
meets the back); the curled tail throws a ring-shaped shadow that reads oddly from above; the flame
light casts no shadow of its own. Getting it into the game means a smaller version of the same
recipe: the felt and fuzz shaders on the game's lights, no studio, no lens.

## Looking at it

With the game's server running (`python3 server.py 8765`), open
`http://localhost:8765/whisker.html`. Drag to orbit, scroll to zoom, keys 1 to 8 jump to the shot
views, `c` shows it as grey clay. `?frame=33` holds one frame of the loop. Everything is built in
the page (about ten seconds of sculpting and baking in a worker); nothing is downloaded.
