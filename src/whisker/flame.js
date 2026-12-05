// The flame at the end of the tail, made the way a felter would: a felted flame shape with a small
// light inside, so the wool glows brightest where it is thinnest. Stop-motion animates fire by
// replacement (a set of slightly different sculpts swapped each frame), so this builds a set of
// flames from one seed each, and the page swaps them at 12 frames a second.
import { smin, tube, spline, norm, add, scl, sub, cross, rng, fbm, len } from './sdf.js';

export const FLAME = {
  height: 2.05,       // tip of the main tongue above the tail tip, cm
  baseR: 0.46,        // radius where it wraps the tail tip
  lean: 0.35,         // how far it leans back along the tail
  sway: 0.16,         // how much each replacement differs
  licks: 3,           // side tongues
  lump: 0.035,
  count: 12,          // replacement flames
};

// tip: the tail tip; dir: the tail's direction there
export function buildFlame(tip, dir, seed, f = FLAME) {
  const R = rng(seed * 7919 + 13);
  const up = [0, 1, 0];
  const back = norm([dir[0], 0, dir[2]]);                     // horizontal direction the tail points
  const side = norm(cross(up, back));
  const base = add(tip, scl(dir, -0.12));
  // main tongue: an S-curve, swaying differently in every replacement
  const s1 = (R() - 0.5) * 2 * f.sway, s2 = (R() - 0.5) * 2 * f.sway, s3 = (R() - 0.5) * 2 * f.sway;
  const h = f.height * (0.9 + R() * 0.2);
  const P = (t, swayS, swayB) => add(add(add(base, scl(up, t * h)), scl(side, swayS)), scl(back, swayB + f.lean * t * t * 0.6));
  const main = spline([P(0, 0, 0), P(0.25, s1 * 0.5, 0.05), P(0.5, s1 + s2 * 0.4, 0.08), P(0.75, s2 + s3 * 0.3, 0.05), P(1, s3 * 1.4 + s2, -0.05)], 24);
  const mainR = main.map((_, i) => { const t = i / (main.length - 1); return f.baseR * Math.pow(1 - t, 0.9) * (1 + 0.25 * Math.sin(t * Math.PI)) + 0.018; });
  const parts = [tube(main, mainR, 0)];
  // side licks: smaller tongues peeling off and curling up
  const a0 = R() * Math.PI * 2;
  for (let i = 0; i < f.licks; i++) {
    const a = a0 + (i / f.licks) * Math.PI * 2 + (R() - 0.5) * 0.8;
    const out = add(scl(side, Math.cos(a)), scl(back, Math.sin(a)));
    const lh = h * (0.4 + R() * 0.3), at = 0.2 + R() * 0.25;
    const o = add(base, scl(up, at * h));
    const curl = (R() - 0.5) * 0.3;
    const pts = spline([o, add(add(o, scl(out, 0.32)), scl(up, lh * 0.35)), add(add(o, scl(out, 0.45 + curl)), scl(up, lh * 0.7)), add(add(o, scl(out, 0.38 + curl * 2)), scl(up, lh))], 14);
    const r0 = f.baseR * (0.42 + R() * 0.14);
    parts.push(tube(pts, pts.map((_, k) => r0 * Math.pow(1 - k / (pts.length - 1), 1.1) + 0.015), 0));
  }
  const lumpSeed = 40 + seed;
  const sdf = (x, y, z) => {
    let d = 1e9;
    for (const p of parts) d = smin(d, p(x, y, z), 0.22);
    return d + f.lump * fbm(x * 2.6, y * 2.6, z * 2.6, 2, lumpSeed);
  };
  const bounds = { min: sub(base, [1.7, 0.7, 1.7]), max: add(base, [1.7, h + 0.6, 1.7]) };
  // the light inside sits low in the flame
  const led = add(base, scl(up, h * 0.22));
  return { sdf, bounds, base, height: h, led, up };
}
