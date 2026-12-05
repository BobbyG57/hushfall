// Wool, drawn fibre by fibre. Two textures, both tiling:
//   felt  (2D, RGBA): the surface of felted wool seen close, a mat of curly fibres lying on top of
//         each other. R = how high in the mat the visible fibre lies, G = its shade, B = a second
//         random number per fibre (which colour it takes where two colours of wool meet), A = cover.
//   fuzz  (3D, RGBA): loose fibres in the air just above the surface, for the shells that make the
//         soft halo. R = cover, G = shade, B = the fibre's own random, A = how far it is along itself.
// Every fibre is a random walk with its own curl, drawn with soft edges, wrapping round the tile.
import { rng } from './sdf.js';

export function feltTile(size = 512, count = 6000, seed = 7) {
  const R = rng(seed);
  const N = size * size;
  const H = new Float32Array(N), S = new Float32Array(N), T = new Float32Array(N), A = new Float32Array(N);
  const stamp = new Int32Array(N).fill(-1), cov = new Float32Array(N);
  const list = new Int32Array(N);
  for (let f = 0; f < count; f++) {
    let x = R() * size, y = R() * size, th = R() * Math.PI * 2, k = (R() - 0.5) * 0.035;
    const L = 30 + R() * R() * 140, rad = 0.8 + R() * R() * 1.2, alpha = 0.7 + R() * 0.3;
    const shade = R(), thr = R(), ht = f / count;
    // crimp: wool's fine regular wave
    const cf = 0.35 + R() * 0.3, ca = 0.05 + R() * 0.07, cp = R() * 6.28;
    let n = 0;
    for (let s = 0; s < L; s += 0.7) {
      th += k + (R() - 0.5) * 0.07 + ca * Math.cos(s * cf + cp) * 0.7 * cf; k += (R() - 0.5) * 0.006; k *= 0.99;
      x += Math.cos(th) * 0.7; y += Math.sin(th) * 0.7;
      const r = rad * (s < 6 ? 0.5 + s / 12 : s > L - 8 ? 0.4 + (L - s) / 13 : 1);   // tapered ends
      const r0 = Math.ceil(r + 1);
      for (let dy = -r0; dy <= r0; dy++) for (let dx = -r0; dx <= r0; dx++) {
        const px = Math.floor(x) + dx, py = Math.floor(y) + dy;
        const d = Math.hypot(px + 0.5 - x, py + 0.5 - y);
        const c = Math.min(1, Math.max(0, r + 0.5 - d));
        if (c <= 0) continue;
        const ix = ((px % size) + size) % size, iy = ((py % size) + size) % size, i = ix + iy * size;
        if (stamp[i] !== f) { stamp[i] = f; cov[i] = 0; list[n++] = i; }
        if (c > cov[i]) cov[i] = c;
      }
    }
    for (let j = 0; j < n; j++) {
      const i = list[j], a = cov[i] * alpha;
      H[i] = H[i] * (1 - a) + ht * a; S[i] = S[i] * (1 - a) + shade * a; T[i] = T[i] * (1 - a) + thr * a; A[i] = A[i] + a * (1 - A[i]);
    }
  }
  const out = new Uint8Array(N * 4);
  for (let i = 0; i < N; i++) {
    const a = Math.max(A[i], 1e-4);
    // colour channels are stored un-premultiplied so a half-covered texel keeps its fibre's values
    out[i * 4] = Math.round(Math.min(1, H[i] / a) * 255);
    out[i * 4 + 1] = Math.round(Math.min(1, S[i] / a) * 255);
    out[i * 4 + 2] = Math.round(Math.min(1, T[i] / a) * 255);
    out[i * 4 + 3] = Math.round(A[i] * 255);
  }
  return out;
}

export function fuzzVolume(n = 96, count = 2600, seed = 11) {
  const R = rng(seed);
  const N = n * n * n;
  const C = new Float32Array(N), S = new Float32Array(N), T = new Float32Array(N), U = new Float32Array(N);
  for (let f = 0; f < count; f++) {
    let x = R() * n, y = R() * n, z = R() * n;
    // a random direction, then a slowly turning curl
    let dx = R() * 2 - 1, dy = R() * 2 - 1, dz = R() * 2 - 1; let l = Math.hypot(dx, dy, dz); dx /= l; dy /= l; dz /= l;
    let cx = (R() - 0.5) * 0.08, cy = (R() - 0.5) * 0.08, cz = (R() - 0.5) * 0.08;
    const L = 25 + R() * 90, rad = 0.7 + R() * 0.55, shade = R(), thr = R();
    for (let s = 0; s < L; s += 0.6) {
      dx += cx + (R() - 0.5) * 0.06; dy += cy + (R() - 0.5) * 0.06; dz += cz + (R() - 0.5) * 0.06;
      l = Math.hypot(dx, dy, dz); dx /= l; dy /= l; dz /= l;
      x += dx * 0.6; y += dy * 0.6; z += dz * 0.6;
      const r = rad * (s > L - 10 ? 0.35 + 0.65 * (L - s) / 10 : 1);
      const r0 = Math.ceil(r + 1);
      for (let k = -r0; k <= r0; k++) for (let j = -r0; j <= r0; j++) for (let i = -r0; i <= r0; i++) {
        const px = Math.floor(x) + i, py = Math.floor(y) + j, pz = Math.floor(z) + k;
        const d = Math.hypot(px + 0.5 - x, py + 0.5 - y, pz + 0.5 - z);
        const c = Math.min(1, Math.max(0, r + 0.5 - d));
        if (c <= 0) continue;
        const id = (((px % n) + n) % n) + n * ((((py % n) + n) % n) + n * (((pz % n) + n) % n));
        if (c > C[id]) { C[id] = c; S[id] = shade; T[id] = thr; U[id] = s / L; }
      }
    }
  }
  const out = new Uint8Array(N * 4);
  for (let i = 0; i < N; i++) { out[i * 4] = Math.round(C[i] * 255); out[i * 4 + 1] = Math.round(S[i] * 255); out[i * 4 + 2] = Math.round(T[i] * 255); out[i * 4 + 3] = Math.round(U[i] * 255); }
  return out;
}
