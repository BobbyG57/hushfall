// The Cinderpup, sculpted. Every number that shapes it is in P, in centimetres, so a pass can change
// one thing and be compared with the last. The pup sits facing +z, its seat on the ground at y = 0,
// about 7 cm to the top of its head, the size of a needle-felted figure that fits in a hand.
// Face parts are placed relative to the head's centre, so the head can move without breaking them.
import {
  smin, ssub, ellipsoid, sphere, roundCone, tube, spline, inFrame, axesFromY, eulerAxes,
  add, sub, scl, norm, dot, fbm, vnoise, clamp, smoothstep, mix,
} from './sdf.js';

export const P = {
  // body, sitting: a round pear of chest over wide haunches
  hip: { c: [0, 1.3, -0.55], r: [1.76, 1.32, 1.66] },
  chest: { c: [0, 2.62, 0.45], r: [1.38, 1.42, 1.28], tilt: -0.2 },
  thigh: { c: [1.16, 1.12, -0.45], r: [0.8, 1.0, 1.2], yaw: 0.22 },
  hindFoot: { c: [1.24, 0.34, 0.72], r: [0.56, 0.34, 0.86], yaw: -0.1 },
  frontLeg: { top: [0.66, 2.2, 1.02], bot: [0.7, 0.55, 1.5], r0: 0.5, r1: 0.46 },
  paw: { c: [0.7, 0.4, 1.74], r: [0.6, 0.4, 0.7] },
  toes: { spread: 0.2, r: 0.05 },
  bodyK: 0.9,
  // head: wide and round, with a real snout (parts relative to the head's centre)
  head: { c: [0, 4.84, 0.72], r: [2.0, 1.6, 1.55] },
  cheek: { o: [1.0, -0.46, 0.72], r: 0.84 },
  muzzle: { o: [0, -0.5, 1.5], r: [0.74, 0.56, 0.88] },
  chin: { o: [0, -0.88, 1.3], r: [0.5, 0.3, 0.62] },
  neckK: 0.7,
  // face
  eye: { aim: [0.52, 0.16, 1], r: 0.27, sink: 0.62, socket: 0.012, lid: 0.05 },
  nose: { lift: 0.5, r: [0.34, 0.22, 0.2], tip: 0.13, nostril: 0.05 },
  mouth: { drop: 0.2, w: 0.4, dip: 0.07, lift: 0.05, r: 0.024, sink: 0.35 },
  brow: { aim: [0.4, 0.5, 1], r: 0.1 },
  // ears: triangular, set wide, tipped forward a little
  ear: { o: [1.16, 1.06, -0.28], dir: [0.52, 1, 0.26], face: [0.28, 0, 1], len: 1.14, r0: 0.66, r1: 0.24, flat: 0.56 },
  // tail: rising behind and curling over to the left, the tip turning to flame
  tail: { ctrl: [[0.0, 1.1, -2.05], [0.22, 2.2, -2.6], [0.72, 3.38, -2.38], [1.05, 4.08, -1.7]], r: [0.42, 0.5, 0.47, 0.36] },
  lump: { amp: 0.032, freq: 1.7, amp2: 0.008, freq2: 4.0 },
};

// bones: rest pivots; the page poses them at 12 frames a second
export const BONES = ['root', 'chest', 'head', 'earL', 'earR', 'tail0', 'tail1'];

// find where a ray from inside first leaves a shape
export function surfaceAlong(f, o, dir, maxT = 5) {
  let a = 0, b = maxT;
  for (let i = 0; i < 40; i++) { const m = (a + b) / 2; const d = f(o[0] + dir[0] * m, o[1] + dir[1] * m, o[2] + dir[2] * m); if (d < 0) a = m; else b = m; }
  const t = (a + b) / 2; return [o[0] + dir[0] * t, o[1] + dir[1] * t, o[2] + dir[2] * t];
}
function grad(f, q, e = 0.005) {
  const [x, y, z] = q;
  return norm([f(x + e, y, z) - f(x - e, y, z), f(x, y + e, z) - f(x, y - e, z), f(x, y, z + e) - f(x, y, z - e)]);
}
// a torus round local y
const torusY = (R, r) => (x, y, z) => Math.hypot(Math.hypot(x, z) - R, y) - r;

export function buildPup(p = P) {
  const H = p.head.c, at = (o) => [H[0] + o[0], H[1] + o[1], H[2] + o[2]], mir = (o) => [-o[0], o[1], o[2]];
  // the lumps of hand-made wool, everywhere
  const lump = (x, y, z) => p.lump.amp * fbm(x * p.lump.freq, y * p.lump.freq, z * p.lump.freq, 2, 3) + p.lump.amp2 * vnoise(x * p.lump.freq2, y * p.lump.freq2, z * p.lump.freq2, 11);

  // ---------------- body
  const hip = ellipsoid(p.hip.c, p.hip.r);
  const chest = ellipsoid(p.chest.c, p.chest.r, eulerAxes(p.chest.tilt, 0, 0));
  const thighs = [1, -1].map((s) => ellipsoid([s * p.thigh.c[0], p.thigh.c[1], p.thigh.c[2]], p.thigh.r, eulerAxes(0, s * p.thigh.yaw, 0)));
  const hindFeet = [1, -1].map((s) => ellipsoid([s * p.hindFoot.c[0], p.hindFoot.c[1], p.hindFoot.c[2]], p.hindFoot.r, eulerAxes(0, s * p.hindFoot.yaw, 0)));
  const legs = [1, -1].map((s) => roundCone([s * p.frontLeg.top[0], p.frontLeg.top[1], p.frontLeg.top[2]], [s * p.frontLeg.bot[0], p.frontLeg.bot[1], p.frontLeg.bot[2]], p.frontLeg.r0, p.frontLeg.r1));
  const paws = [1, -1].map((s) => ellipsoid([s * p.paw.c[0], p.paw.c[1], p.paw.c[2]], p.paw.r));
  const bodyRaw = (x, y, z) => {
    let d = smin(hip(x, y, z), chest(x, y, z), p.bodyK);
    d = smin(d, thighs[0](x, y, z), 0.42); d = smin(d, thighs[1](x, y, z), 0.42);
    d = smin(d, hindFeet[0](x, y, z), 0.32); d = smin(d, hindFeet[1](x, y, z), 0.32);
    d = smin(d, legs[0](x, y, z), 0.38); d = smin(d, legs[1](x, y, z), 0.38);
    d = smin(d, paws[0](x, y, z), 0.22); d = smin(d, paws[1](x, y, z), 0.22);
    return d;
  };
  // toe lines: two grooves pressed with the needle over the front of each paw, following its surface
  const bodySurf = (x, y, z) => bodyRaw(x, y, z) + lump(x, y, z);
  const groove = (c, ox, yaw, angles) => {
    const cy = Math.cos(yaw), sy = Math.sin(yaw);
    const o = [c[0] + ox * cy, c[1], c[2] - ox * sy];
    const pts = angles.map((a) => { const dz = Math.cos(a), dy = Math.sin(a); return surfaceAlong(bodySurf, o, norm([dz * sy, dy, dz * cy]), 2); });
    return tube(spline(pts, 10), new Array(10).fill(p.toes.r), 0);
  };
  const toeCuts = [];
  for (const s of [1, -1]) for (const o of [-1, 1]) toeCuts.push(groove([s * p.paw.c[0], p.paw.c[1], p.paw.c[2]], o * p.toes.spread, 0, [1.15, 0.75, 0.35, 0.0, -0.4]));
  for (const s of [1, -1]) for (const o of [-1, 1]) toeCuts.push(groove([s * p.hindFoot.c[0], p.hindFoot.c[1], p.hindFoot.c[2] + 0.2], o * p.toes.spread * 0.95, -s * p.hindFoot.yaw, [1.0, 0.6, 0.25, -0.1]));
  const body = (x, y, z) => {
    let d = bodyRaw(x, y, z);
    if (y < 1.3 && z > -0.2 && d < 0.3) for (const t of toeCuts) d = ssub(d, t(x, y, z), 0.05);
    return d;
  };

  // ---------------- head (before the face is carved)
  const cranium = ellipsoid(H, p.head.r);
  const cheeks = [p.cheek.o, mir(p.cheek.o)].map((o) => sphere(at(o), p.cheek.r));
  const muzzleC = at(p.muzzle.o);
  const muzzle = ellipsoid(muzzleC, p.muzzle.r);
  const chin = ellipsoid(at(p.chin.o), p.chin.r);
  const headRaw = (x, y, z) => {
    let d = smin(cranium(x, y, z), cheeks[0](x, y, z), 0.55); d = smin(d, cheeks[1](x, y, z), 0.55);
    d = smin(d, muzzle(x, y, z), 0.5); d = smin(d, chin(x, y, z), 0.32);
    return d;
  };
  const headSurf = (x, y, z) => headRaw(x, y, z) + lump(x, y, z);   // the felt the face details sit on

  // eyes: glass beads pressed in, the felt pulled up round them in a thin lid
  const eyes = [1, -1].map((s) => {
    const dir = norm([s * p.eye.aim[0], p.eye.aim[1], p.eye.aim[2]]);
    const surf = surfaceAlong(headSurf, H, dir);
    // the bead goes in square to the felt where it sits (not along the aim), so the felt meets it evenly all round
    const axis = norm(add(scl(grad(headRaw, surf), 0.85), scl(dir, 0.15)));
    const inset = p.eye.r * (2 * p.eye.sink - 1);              // sink: share of the bead's diameter inside the felt
    const c = sub(surf, scl(axis, inset));
    const ring = Math.sqrt(Math.max(0.0001, p.eye.r * p.eye.r - inset * inset));
    return { c, r: p.eye.r, dir: axis, surf, ring };
  });
  const sockets = eyes.map((e) => sphere(e.c, e.r + p.eye.socket));
  const lids = eyes.map((e) => inFrame(e.surf, axesFromY(e.dir, [0, 1, 0]), torusY(e.ring - 0.01, p.eye.lid)));

  // nose: a rounded felt triangle at the end of the snout, half pressed into it
  const noseDir = norm([0, p.nose.lift, 1]);
  const noseAt = surfaceAlong(headSurf, muzzleC, noseDir);
  const noseC = sub(noseAt, scl(noseDir, p.nose.r[2] * 0.35));
  const noseAxes = axesFromY([0, 1, 0], noseDir);
  const noseMain = ellipsoid([0, 0, 0], p.nose.r), noseTip = ellipsoid([0, -p.nose.r[1] * 0.5, -0.02], [p.nose.tip, p.nose.tip, p.nose.tip * 1.05]);
  const nostrils = [1, -1].map((s) => sphere([s * p.nose.r[0] * 0.36, -p.nose.r[1] * 0.2, p.nose.r[2] * 0.86], p.nose.nostril));
  const noseLocal = (x, y, z) => { let d = smin(noseMain(x, y, z), noseTip(x, y, z), 0.16); d = ssub(d, nostrils[0](x, y, z), 0.04); d = ssub(d, nostrils[1](x, y, z), 0.04); return d; };
  const noseSdf = inFrame(noseC, noseAxes, noseLocal, 1);
  const noseBounds = { min: sub(noseC, [0.6, 0.6, 0.6]), max: add(noseC, [0.6, 0.6, 0.6]) };

  // mouth: one stitch down from the nose, then a smile out to each side, the thread lying in a groove
  const y0 = noseC[1] - p.nose.r[1] * 0.85, y1 = y0 - p.mouth.drop;
  const onFace = (x, y) => {
    const o = [x * 0.4, y, muzzleC[2] - 0.3], q = surfaceAlong(headSurf, o, norm([x * 0.9, 0, 1]));
    const n = grad(headSurf, q);
    return sub(q, scl(n, p.mouth.r * p.mouth.sink));
  };
  const philtrum = spline([onFace(0, y0 + 0.02), onFace(0, (y0 + y1) / 2), onFace(0, y1)], 8);
  const smile = (s) => spline([onFace(0, y1), onFace(s * p.mouth.w * 0.35, y1 - p.mouth.dip), onFace(s * p.mouth.w * 0.72, y1 - p.mouth.dip * 0.6), onFace(s * p.mouth.w, y1 + p.mouth.lift)], 16);
  const mouthCurves = [philtrum, smile(1), smile(-1)];
  const mouthCuts = mouthCurves.map((c) => tube(c, c.map(() => p.mouth.r * 1.15), 0));
  const head = (x, y, z) => {
    let d = headRaw(x, y, z);
    d = ssub(d, sockets[0](x, y, z), 0.05); d = ssub(d, sockets[1](x, y, z), 0.05);
    d = smin(d, lids[0](x, y, z), 0.05); d = smin(d, lids[1](x, y, z), 0.05);
    if (z > muzzleC[2] - 0.2 && y < y0 + 0.2) for (const m of mouthCuts) d = ssub(d, m(x, y, z), 0.04);
    return d;
  };

  // ---------------- ears
  const earFrames = [1, -1].map((s) => {
    const base = at([s * p.ear.o[0], p.ear.o[1], p.ear.o[2]]);
    const axes = axesFromY([s * p.ear.dir[0], p.ear.dir[1], p.ear.dir[2]], [s * p.ear.face[0], p.ear.face[1], p.ear.face[2]]);
    return { base, axes, s };
  });
  const earShape = roundCone([0, 0, 0], [0, p.ear.len, 0], p.ear.r0, p.ear.r1);
  const earCup = ellipsoid([0, p.ear.len * 0.42, p.ear.r0 * 0.95], [p.ear.r0 * 0.62, p.ear.len * 0.5, p.ear.r0 * 0.55]);
  const earLocal = (x, y, z) => ssub(earShape(x, y, z), earCup(x, y, z), 0.12);
  const ears = earFrames.map((e) => inFrame(e.base, e.axes, earLocal, p.ear.flat));

  // ---------------- tail
  const tailPts = spline(p.tail.ctrl, 28);
  const tailR = tailPts.map((_, i) => { const t = (i / (tailPts.length - 1)) * (p.tail.r.length - 1), k = Math.min(Math.floor(t), p.tail.r.length - 2); return mix(p.tail.r[k], p.tail.r[k + 1], t - k); });
  const tail = tube(tailPts, tailR, 0);

  // ---------------- felting it together
  const groups = (x, y, z, out) => {
    out[0] = body(x, y, z); out[1] = head(x, y, z); out[2] = ears[0](x, y, z); out[3] = ears[1](x, y, z); out[4] = tail(x, y, z);
    let d = smin(out[0], out[1], p.neckK);
    d = smin(d, out[2], 0.28); d = smin(d, out[3], 0.28);
    d = smin(d, out[4], 0.35);
    return d;
  };
  const g = new Float64Array(5);
  const sdf = (x, y, z) => groups(x, y, z, g) + lump(x, y, z);
  const bounds = { min: [-2.9, -0.2, -3.4], max: [2.9, 8.2, 3.4] };

  // bone pivots (rest), for the pose: neck, ear bases, tail joints
  const pivots = {
    root: [0, 0, 0], chest: [0, 2.3, 0.2], head: [0, H[1] - 1.05, H[2] - 0.4],
    earL: earFrames[0].base, earR: earFrames[1].base, tail0: p.tail.ctrl[0], tail1: tailPts[13],
  };

  // ---------------- paint: where each wool colour goes, as soft weights the shader breaks into fibres
  // returns [cream, charcoal, pink, ember] (the rest is rust)
  const ell = (x, y, z, c, r) => Math.hypot((x - c[0]) / r[0], (y - c[1]) / r[1], (z - c[2]) / r[2]);
  const soft = (e, edge, w = 0.12) => 1 - smoothstep(edge - w, edge + w, e);
  const earLocalCoords = (x, y, z, e) => {
    const q = [x - e.base[0], y - e.base[1], z - e.base[2]];
    return [dot(q, e.axes[0]), dot(q, e.axes[1]), dot(q, e.axes[2])];
  };
  const brows = [1, -1].map((s) => surfaceAlong(headSurf, H, norm([s * p.brow.aim[0], p.brow.aim[1], p.brow.aim[2]])));
  const tailT = (x, y, z) => {
    let best = 1e9, bi = 0;
    for (let i = 0; i < tailPts.length; i++) { const q = tailPts[i]; const d = (x - q[0]) ** 2 + (y - q[1]) ** 2 + (z - q[2]) ** 2; if (d < best) { best = d; bi = i; } }
    return bi / (tailPts.length - 1);
  };
  const cheekCs = [at(p.cheek.o), at(mir(p.cheek.o))];
  const paint = (x, y, z, gr) => {
    let gi = 0; for (let i = 1; i < 5; i++) if (gr[i] < gr[gi]) gi = i;   // the group it belongs to most
    let cream = 0, coal = 0, pink = 0, ember = 0;
    if (gi === 1 || gi === 0) {
      // the snout, a little beyond it, and the chin
      cream = Math.max(cream, soft(ell(x, y, z, muzzleC, [p.muzzle.r[0] * 1.32, p.muzzle.r[1] * 1.3, p.muzzle.r[2] * 1.12]), 1, 0.1));
      cream = Math.max(cream, soft(ell(x, y, z, at(p.chin.o), [p.chin.r[0] * 1.6, p.chin.r[1] * 1.8, p.chin.r[2] * 1.4]), 1, 0.15));
      // the lower front of each cheek puff
      for (const c of cheekCs) {
        const inPuff = soft(Math.hypot(x - c[0], y - c[1], z - c[2]) / (p.cheek.r * 1.12), 1, 0.08);
        cream = Math.max(cream, inPuff * smoothstep(c[1] + 0.12, c[1] - 0.12, y) * smoothstep(c[2] - 0.35, c[2] + 0.05, z));
      }
      for (const b of brows) cream = Math.max(cream, soft(Math.hypot(x - b[0], y - b[1], z - b[2]) / p.brow.r, 1, 0.25));
      // a blush of pink on the cheeks
      for (const c of cheekCs) pink = Math.max(pink, 0.5 * soft(ell(x, y, z, [c[0] * 1.18, c[1] + 0.12, c[2] + 0.05], [0.3, 0.2, 0.28]), 1, 0.35));
      // throat, bib and belly
      cream = Math.max(cream, soft(ell(x, y, z, [0, 3.2, 1.3], [0.8, 1.3, 0.9]), 1));
      cream = Math.max(cream, soft(ell(x, y, z, [0, 1.3, 0.95], [0.8, 0.9, 0.85]), 1));
    }
    if (gi === 0) {
      // cinder socks: front paws and hind feet, a ragged top edge
      const rag = 0.08 * vnoise(x * 6, y * 6, z * 6, 5);
      const front = Math.abs(Math.abs(x) - p.paw.c[0]) < 0.75 && z > 0.95 ? smoothstep(0.9, 0.7, y + rag) : 0;
      const hind = ell(Math.abs(x), y, z, p.hindFoot.c, [0.8, 0.66, 1.05]) < 1 ? smoothstep(0.64, 0.46, y + rag) : 0;
      coal = Math.max(front, hind);
    }
    if (gi === 2 || gi === 3) {
      const e = earFrames[gi - 2], [lx, ly, lz] = earLocalCoords(x, y, z, e), t = ly / p.ear.len;
      coal = smoothstep(0.68, 0.8, t + 0.04 * vnoise(x * 7, y * 7, z * 7, 9));
      // the cupped front: cream rim, pink deep inside
      const inner = lz > 0 ? smoothstep(0.02, 0.1, lz) : 0;
      const across = Math.abs(lx) / (mix(p.ear.r0, p.ear.r1, clamp(t, 0, 1)) + 1e-3);
      cream = Math.max(cream, inner * smoothstep(0.98, 0.7, across) * smoothstep(0.02, 0.12, t) * (1 - coal));
      pink = Math.max(pink, inner * smoothstep(0.7, 0.35, across) * smoothstep(0.08, 0.2, t) * smoothstep(0.62, 0.4, t));
    }
    if (gi === 4) ember = smoothstep(0.7, 0.98, tailT(x, y, z));
    return [clamp(cream, 0, 1), clamp(coal, 0, 1), clamp(pink, 0, 1), clamp(ember, 0, 1)];
  };

  // where the felter worked the felt tight (round the eyes, nose and mouth): less loose fuzz there
  const segDist = (q, pts) => { let m = 1e9; for (const a of pts) m = Math.min(m, Math.hypot(q[0] - a[0], q[1] - a[1], q[2] - a[2])); return m; };
  const fuzzMask = (x, y, z) => {
    const q = [x, y, z];
    let m = smoothstep(0.32, 0.75, Math.hypot(x - noseC[0], y - noseC[1], z - noseC[2]));
    for (const e of eyes) m *= smoothstep(e.r + 0.04, e.r + 0.32, Math.hypot(x - e.c[0], y - e.c[1], z - e.c[2]));
    for (const c of mouthCurves) m *= smoothstep(0.04, 0.24, segDist(q, c));
    m *= mix(0.55, 1, smoothstep(0.9, 1.25, ell(x, y, z, muzzleC, p.muzzle.r)));
    return m;
  };

  return { sdf, groups, lump, bounds, eyes, mouthCurves, earFrames, tailPts, tailR, pivots, paint, fuzzMask, brows, noseSdf, noseBounds, noseC, p };
}
