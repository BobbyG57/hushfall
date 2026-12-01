// Draws every blockout map (src/blockout/maps.js) as a top-down picture in docs/blockout/<id>.png,
// coloured the way the game draws them: ground lighter the higher it is, cyan exits, yellow notes and
// puzzle pieces, element colours for things an element opens. Used by WORLD_DESIGN.md.
//   node tools/blockout/atlas.mjs
import { writeFileSync, mkdirSync } from 'node:fs';
import { deflateSync } from 'node:zlib';
import { MAPS } from '../../src/blockout/maps.js';
import { paint, build, K, CS } from '../../src/blockout/grid.js';

const PX = 10, OUT = new URL('../../docs/blockout/', import.meta.url);
mkdirSync(OUT, { recursive: true });
const hex = (h) => [(h >> 16) & 255, (h >> 8) & 255, h & 255];
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
const GROUND = { meadow: 0x7cae5c, ember: 0x7a5a4c, tide: 0x86b8a8, storm: 0x9aa4ae, gloam: 0x5a4c80, interior: 0x77748a };
const EL = { ember: 0xff7a3c, tide: 0x4ab8ff, storm: 0xffe14a, verdant: 0x6fdc5a, gloam: 0xb06cff };
const OBJ = {
  exit: 0x6ff0ff, door: 0x6ff0ff, gate: 0xd8c050, fog: 0x7a3ad8, veil: 0x3a2260, bramble: EL.ember, firewall: EL.tide, cool: 0xb8341a, crack: 0xb0a090,
  bridge: EL.storm, vine: EL.verdant, updraft: 0xe8f0ff, hut: 0xd8c8a0, house: 0xa48660, kilnwall: 0x7a6458, post: 0x8a8f9a, fence: 0x8a6a3a, forge: 0x4a4458, stall: 0xd0562e,
};
const POINT = {
  note: 0xffd24a, npc: 0xffffff, way: 0x6ff0ff, camp: 0xe0404a, wild: 0x8af0a0, dummy: 0xc0a070, chest: 0xffb020, shard: 0xbff4ff, lever: 0xffd24a, plate: 0xffd24a, block: 0xb08850,
  conduit: EL.storm, seed: EL.verdant, brazier: EL.ember, lantern: 0xffe6a8, pedestal: 0xffffff, roost: 0xffffff, bigtree: 0x3f9a3c, well: 0x5a3f78, pen: 0xd8b860, nest: 0xfff2c0, forage: 0xe0405a, shrine: 0xff60ff, door: 0x6ff0ff, post: 0x8a8f9a,
};

function png(w, h, rgb) {
  const raw = Buffer.alloc((w * 3 + 1) * h); for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3); }
  const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
  const crc = (b) => { let c = 0xffffffff; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (t, d) => { const len = Buffer.alloc(4); len.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([len, td, c]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ih), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}

for (const id of Object.keys(MAPS)) {
  const m = paint({ id, ...MAPS[id] }), g = build(m), { C, R } = g, W = C * PX, H = R * PX, img = Buffer.alloc(W * H * 3, 24);
  const objAt = new Map(); for (const o of g.objs) if (o.cells) for (const q of o.cells) objAt.set(q, o);
  const put = (x, y, c) => { if (x < 0 || y < 0 || x >= W || y >= H) return; const i = (y * W + x) * 3; img[i] = c[0]; img[i + 1] = c[1]; img[i + 2] = c[2]; };
  const blend = (i, j) => { const b = m.blend; if (!b) return 0; const t = b.axis === 'x' ? (i + 0.5) / C : b.axis === '-x' ? 1 - (i + 0.5) / C : b.axis === 'z' ? (j + 0.5) / R : 1 - (j + 0.5) / R; const s = Math.min(1, Math.max(0, (t - b.a) / (b.b - b.a))); return s * s * (3 - 2 * s); };
  for (let j = 0; j < R; j++) for (let i = 0; i < C; i++) {
    const q = j * C + i, k = g.kind[q], o = objAt.get(q), base = mix(hex(GROUND[m.palette]), hex(GROUND[m.blend ? m.blend.to : m.palette]), blend(i, j));
    let c;
    if (k === K.VOID) c = [24, 22, 30];
    else if (o && OBJ[o.type]) c = hex(OBJ[o.type]);
    else if (k === K.WALL) c = [96, 94, 104]; else if (k === K.CLIFF) c = [70, 66, 72]; else if (k === K.TREE) c = mix(base, [20, 60, 20], 0.55);
    else if (k === K.WATER) c = [47, 120, 176]; else if (k === K.SHALLOW) c = [98, 178, 214]; else if (k === K.WOOD) c = [162, 124, 80]; else if (k === K.LAVA) c = [255, 106, 26];
    else { c = mix(base, [255, 255, 255], Math.min(0.55, Math.max(0, g.H[q]) * 0.06)); if (k === K.RAMP) c = mix(c, [255, 255, 255], 0.25); if (g.road[q] || k === K.ROAD) c = mix(c, [210, 180, 120], 0.6); }
    const chk = (i + j) & 1 ? 1 : 0.93;
    for (let y = 0; y < PX; y++) for (let x = 0; x < PX; x++) put(i * PX + x, j * PX + y, c.map((v) => Math.round(v * chk * (k === K.RAMP && (x + y) % 4 === 0 ? 0.85 : 1))));
  }
  // single-spot objects as dots; notes as bigger yellow dots
  for (const o of g.objs) {
    if (!o.point || !POINT[o.type]) continue;
    const cx = Math.round(o.x / CS * PX), cy = Math.round(o.z / CS * PX), r = o.type === 'note' || o.type === 'bigtree' || o.type === 'pen' || o.type === 'nest' ? 4 : o.type === 'shard' || o.type === 'way' ? 4 : 3, col = hex(o.type === 'pedestal' || o.type === 'roost' ? EL[o.el] : POINT[o.type]);
    for (let y = -r - 1; y <= r + 1; y++) for (let x = -r - 1; x <= r + 1; x++) { const d = Math.hypot(x, y); if (d <= r) put(cx + x, cy + y, col); else if (d <= r + 1.2) put(cx + x, cy + y, [20, 16, 28]); }
  }
  writeFileSync(new URL(id + '.png', OUT), png(W, H, img));
  console.log(`docs/blockout/${id}.png  ${W} x ${H}`);
}
