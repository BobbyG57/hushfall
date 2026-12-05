// whisker.html: one Cinderpup, done slowly. The page sculpts and bakes the pup (in a worker), sets
// it on a felt ground in a small studio, and photographs it: a soft key with soft shadows, a macro
// lens, a stop-motion clock at 12 frames a second. window.__whisker is the hook the shot tool uses
// (tools/whisker/shoot.mjs) to take the same pictures every pass.
import * as THREE from 'three';
import { P } from './pup.js';
import * as SH from './shaders.js';
import { Post } from './post.js';

const Q = new URLSearchParams(location.search);
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1) * (+Q.get('ss') || 1));
renderer.autoClear = false;
const statusEl = document.getElementById('status');
const say = (t) => { if (statusEl) statusEl.textContent = t; };

// ---------------------------------------------------------------- params anyone can override (?set={json} or the tool)
export const LOOK = {
  clay: Q.has('clay') ? 1 : 0,
  exposure: 1.35,
  grain: 0.018,
  key: { dir: [-0.72, 0.6, 0.4], col: [3.4, 3.1, 2.75], soft: 1.0 },
  sky: [0.2, 0.21, 0.27],
  bounce: [0.2, 0.12, 0.085],
  rim: { dir: [0.62, 0.45, -0.65], col: [1.3, 1.4, 1.65] },
  flame: { col: [1.3, 0.55, 0.12], gain: 2.2, fuzz: 0.16 },
  bloom: { threshold: 1.1, strength: 0.15 },
  lens: { on: 1, fstop: 8, focusOn: 'eye', maxCoc: 36 },
  // wool, linear: dark, mid, light shades of each colour, then rare accent fibres
  wool: {
    rust: [[0.2, 0.04, 0.006], [0.33, 0.078, 0.012], [0.47, 0.155, 0.03]],
    cream: [[0.46, 0.35, 0.22], [0.6, 0.49, 0.33], [0.7, 0.6, 0.43]],
    coal: [[0.018, 0.015, 0.014], [0.04, 0.034, 0.03], [0.085, 0.072, 0.065]],
    pink: [[0.6, 0.27, 0.22], [0.74, 0.4, 0.34], [0.85, 0.53, 0.45]],
    ember: [[0.9, 0.28, 0.04], [1.0, 0.45, 0.08], [1.0, 0.65, 0.2]],
    accent: [[0.78, 0.42, 0.12], [0.7, 0.12, 0.02], [1, 1, 1]],
  },
  feltTile: 1.7,    // cm of felt per tile of the fibre texture
  fuzz: { shells: 24, len: 0.11, tile: 0.55, density: 0.8, lo: 0.46, hi: 0.68, boil: 0.004 },
  bump: 0.004,
  strands: { alpha: 0.9, width: 0.003 },
  noseTint: 0.55,
  thread: { col: [0.035, 0.022, 0.018] },
  groundPal: [[0.022, 0.017, 0.015], [0.045, 0.034, 0.028], [0.085, 0.066, 0.054]],
  groundTile: 3.0,
  bokeh: [0.32, 0.17, 0.06],
  look: [1.35, 1.4], sat: 1.0, contrast: 1.0,
  backTop: [0.018, 0.018, 0.03], horizon: [0.075, 0.05, 0.05],
  eye: { base: [0.012, 0.008, 0.008], gloss: 1.0 },
};
const lin = (c) => new THREE.Color().setRGB(c[0], c[1], c[2]);

// ---------------------------------------------------------------- scene
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(18, 1, 0.5, 400);
const target = new THREE.Vector3(0, 3.7, 0.3);
const view = { yaw: 0.55, pitch: 0.1, dist: 34, fov: 18, tx: 0, ty: 3.7, tz: 0.3 };

const U = {
  uKeyDir: { value: new THREE.Vector3() }, uKeyCol: { value: new THREE.Color() },
  uSky: { value: new THREE.Color() }, uBounce: { value: new THREE.Color() },
  uRimDir: { value: new THREE.Vector3() }, uRimCol: { value: new THREE.Color() },
  uFlamePos: { value: new THREE.Vector3(0.7, 4.2, -2.0) }, uFlameCol: { value: new THREE.Color() },
  uShadow: { value: null }, uShadowMat: { value: new THREE.Matrix4() }, uShadowSoft: { value: 1 },
  uTime: { value: 0 }, uWinDir: { value: new THREE.Vector3() },
  uTop: { value: new THREE.Color() }, uHorizon: { value: new THREE.Color() }, uBokeh: { value: new THREE.Color() },
  uFelt: { value: null }, uFeltScale: { value: 0.5 }, uBump: { value: 0.004 }, uFuzz: { value: null },
  uPal: { value: Array.from({ length: 18 }, () => new THREE.Color()) },
};
function applyLook() {
  shadowDirty = true;
  U.uKeyDir.value.set(...LOOK.key.dir).normalize(); U.uKeyCol.value.copy(lin(LOOK.key.col));
  U.uSky.value.copy(lin(LOOK.sky)); U.uBounce.value.copy(lin(LOOK.bounce));
  U.uRimDir.value.set(...LOOK.rim.dir).normalize(); U.uRimCol.value.copy(lin(LOOK.rim.col));
  U.uFlameCol.value.copy(lin(LOOK.flame.col)); U.uShadowSoft.value = LOOK.key.soft;
  U.uWinDir.value.copy(U.uKeyDir.value);
  const pal = ['rust', 'cream', 'coal', 'pink', 'ember', 'accent'].flatMap((k) => LOOK.wool[k]);
  pal.forEach((c, i) => U.uPal.value[i].setRGB(c[0], c[1], c[2]));
  U.uFeltScale.value = 1 / LOOK.feltTile; U.uBump.value = LOOK.bump;
  for (const m of feltMats) m.uniforms.uClay.value = LOOK.clay;
  if (groundMat) { LOOK.groundPal.forEach((c, i) => groundMat.uniforms.uGPal.value[i].setRGB(...c)); groundMat.uniforms.uGTile.value = LOOK.groundTile; }
  U.uBokeh.value.copy(lin(LOOK.bokeh));
  U.uTop.value.copy(lin(LOOK.backTop)); U.uHorizon.value.copy(lin(LOOK.horizon));
  for (const m of eyeMats) { m.uniforms.uBase.value.copy(lin(LOOK.eye.base)); m.uniforms.uGloss.value = LOOK.eye.gloss; }
}

// bones: matrices from the pose, at rest the identity
const bones = Array.from({ length: 7 }, () => new THREE.Matrix4());
const feltMats = [], eyeMats = [];
let groundMat = null, backMat = null, pupData = null, flameMat = null, shellMat = null, shellMesh = null, flameShellMat = null, strandMat = null;
const flames = [];
const shadowCasters = [];

function feltMaterial(tint = 1) {
  const m = new THREE.ShaderMaterial({
    uniforms: { ...U, uBones: { value: bones }, uClay: { value: 0 }, uTint: { value: tint } },
    vertexShader: SH.feltVert, fragmentShader: SH.feltFrag,
  });
  feltMats.push(m); return m;
}
const depthSkinned = new THREE.ShaderMaterial({ uniforms: { uBones: { value: bones } }, vertexShader: SH.depthVert, fragmentShader: SH.depthFrag });
const depthRigid = new THREE.ShaderMaterial({ uniforms: { uBone: { value: bones[2] } }, vertexShader: SH.depthVertRigid, fragmentShader: SH.depthFrag });

function geometryFrom(b) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(b.position, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(b.normal, 3));
  g.setAttribute('ao', new THREE.BufferAttribute(b.ao, 1));
  if (b.thick) g.setAttribute('thick', new THREE.BufferAttribute(b.thick, 1));
  g.setAttribute('zones', new THREE.BufferAttribute(b.zones, 4));
  g.setAttribute('skinIndex', new THREE.BufferAttribute(b.skinIndex, 4));
  g.setAttribute('skinWeight', new THREE.BufferAttribute(b.skinWeight, 4));
  if (b.fuzz) g.setAttribute('fuzz', new THREE.BufferAttribute(b.fuzz, 1));
  g.setIndex(new THREE.BufferAttribute(b.index, 1));
  g.computeBoundingSphere();
  return g;
}

function buildSet() {
  // the table: charcoal felt, flat under the pup, gently lumpy further out
  groundMat = new THREE.ShaderMaterial({ uniforms: { ...U, uGPal: { value: [new THREE.Color(), new THREE.Color(), new THREE.Color()] }, uOcc: { value: Array.from({ length: 10 }, () => new THREE.Vector4(0, -99, 0, 0)) }, uGTile: { value: 3 } }, vertexShader: SH.groundVert, fragmentShader: SH.groundFrag });
  const gg = new THREE.PlaneGeometry(160, 160, 200, 200).rotateX(-Math.PI / 2);
  const gp = gg.attributes.position;
  const vn = (x, z) => { const s = Math.sin(x * 12.9898 + z * 78.233) * 43758.5453; return s - Math.floor(s); };
  const smooth = (x, z, f) => { const xi = Math.floor(x * f), zi = Math.floor(z * f), xf = x * f - xi, zf = z * f - zi, u = xf * xf * (3 - 2 * xf), v = zf * zf * (3 - 2 * zf);
    return (vn(xi, zi) * (1 - u) + vn(xi + 1, zi) * u) * (1 - v) + (vn(xi, zi + 1) * (1 - u) + vn(xi + 1, zi + 1) * u) * v; };
  for (let i = 0; i < gp.count; i++) {
    const x = gp.getX(i), z = gp.getZ(i), r = Math.hypot(x, z * 0.9);
    const lump = (smooth(x, z, 0.22) - 0.5) * 0.5 + (smooth(x, z, 0.6) - 0.5) * 0.18;
    gp.setY(i, lump * Math.min(1, Math.max(0, (r - 4.5) / 4)));
  }
  gg.computeVertexNormals();
  const ground = new THREE.Mesh(gg, groundMat);
  scene.add(ground);
  backMat = new THREE.ShaderMaterial({ uniforms: { uTop: U.uTop, uHorizon: U.uHorizon, uBokeh: U.uBokeh, uCamR: { value: new THREE.Vector3() }, uCamU: { value: new THREE.Vector3() }, uCamF: { value: new THREE.Vector3() }, uTan: { value: new THREE.Vector2() } }, vertexShader: SH.backVert, fragmentShader: SH.backFrag, depthWrite: false });
  const back = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), backMat); back.frustumCulled = false; back.renderOrder = -1;
  scene.add(back);
}

function buildPupMeshes(data) {
  pupData = data;
  const base = new THREE.Mesh(geometryFrom(data.base), feltMaterial());
  base.frustumCulled = false; base.userData.depth = depthSkinned;
  scene.add(base); shadowCasters.push(base);
  // eyes: glass beads riding on the head bone
  const eyeGeo = new THREE.SphereGeometry(1, 48, 32);
  for (const e of data.eyes) {
    const m = new THREE.ShaderMaterial({ uniforms: { ...U, uBone: { value: bones[2] }, uBase: { value: new THREE.Color() }, uGloss: { value: 1 } }, vertexShader: SH.eyeVert, fragmentShader: SH.eyeFrag });
    eyeMats.push(m);
    const mesh = new THREE.Mesh(eyeGeo, m); mesh.position.set(...e.c); mesh.scale.setScalar(e.r);
    mesh.userData.depth = depthRigid; scene.add(mesh); shadowCasters.push(mesh);
  }
  // the fuzz: instanced shells over the coarser mesh
  const sg = geometryFrom(data.shell), ig = new THREE.InstancedBufferGeometry();
  for (const k in sg.attributes) ig.setAttribute(k, sg.attributes[k]);
  ig.setIndex(sg.index); ig.instanceCount = LOOK.fuzz.shells;
  shellMat = new THREE.ShaderMaterial({
    uniforms: { ...U, uBones: { value: bones }, uShells: { value: LOOK.fuzz.shells }, uFuzzLen: { value: LOOK.fuzz.len }, uFuzzScale: { value: 1 / LOOK.fuzz.tile }, uBoil: { value: new THREE.Vector3() }, uFuzzDensity: { value: 1 }, uFuzzEdge: { value: new THREE.Vector2(0.4, 0.6) } },
    vertexShader: SH.shellVert, fragmentShader: SH.shellFrag, alphaToCoverage: true, transparent: false,
  });
  const shells = new THREE.Mesh(ig, shellMat); shells.frustumCulled = false; shells.renderOrder = 2; shells.userData.noShadow = true;
  scene.add(shells); shellMesh = shells;
  // stray fibres
  const sd = data.strands, sgeo = new THREE.BufferGeometry();
  sgeo.setAttribute('position', new THREE.BufferAttribute(sd.position, 3)); sgeo.setAttribute('tangent', new THREE.BufferAttribute(sd.tangent, 3));
  sgeo.setAttribute('info', new THREE.BufferAttribute(sd.info, 4)); sgeo.setAttribute('root', new THREE.BufferAttribute(sd.root, 4)); sgeo.setAttribute('zones', new THREE.BufferAttribute(sd.zones, 4));
  sgeo.setAttribute('skinIndex', new THREE.BufferAttribute(sd.skinIndex, 4)); sgeo.setAttribute('skinWeight', new THREE.BufferAttribute(sd.skinWeight, 4));
  sgeo.setIndex(new THREE.BufferAttribute(sd.index, 1));
  strandMat = new THREE.ShaderMaterial({
    uniforms: { ...U, uBones: { value: bones }, uPx: { value: 0.001 }, uFibreW: { value: LOOK.strands.width }, uStrandAlpha: { value: LOOK.strands.alpha } },
    vertexShader: SH.strandVert, fragmentShader: SH.strandFrag, transparent: true, depthWrite: true, side: THREE.DoubleSide,
  });
  const strandMesh = new THREE.Mesh(sgeo, strandMat); strandMesh.frustumCulled = false; strandMesh.renderOrder = 4; strandMesh.userData.noShadow = true;
  scene.add(strandMesh);
  // nose: dark felt
  const nose = new THREE.Mesh(geometryFrom(data.nose), feltMaterial(LOOK.noseTint));
  nose.frustumCulled = false; nose.userData.depth = depthSkinned; scene.add(nose); shadowCasters.push(nose);
  // mouth: a dark thread stitched into the groove
  for (const c of data.mouthCurves) {
    const curve = new THREE.CatmullRomCurve3(c.map((q) => new THREE.Vector3(...q)));
    const g = new THREE.TubeGeometry(curve, 60, data.p.mouth.r, 10, false);
    rigidAttrs(g, 2, [0, 1, 0, 0]);
    const tm = new THREE.ShaderMaterial({ uniforms: { ...U, uBones: { value: bones }, uRadius: { value: data.p.mouth.r }, uStitches: { value: Math.max(1, Math.round(curve.getLength() / 0.24)) }, uLength: { value: curve.getLength() }, uThreadCol: { value: lin(LOOK.thread.col) } }, vertexShader: SH.threadVert, fragmentShader: SH.threadFrag });
    const m = new THREE.Mesh(g, tm); m.frustumCulled = false; m.userData.depth = depthSkinned; scene.add(m);
  }
  // the flame: a set of replacement sculpts, one shown per stop-motion frame
  flameMat = new THREE.ShaderMaterial({ uniforms: { ...U, uBones: { value: bones }, uLed: { value: new THREE.Vector3() }, uFlameGain: { value: 1 } }, vertexShader: SH.feltVert, fragmentShader: SH.flameFrag });
  flameShellMat = new THREE.ShaderMaterial({
    uniforms: { ...U, uBones: { value: bones }, uShells: { value: 14 }, uFuzzLen: { value: LOOK.flame.fuzz }, uFuzzScale: { value: 1 / LOOK.fuzz.tile }, uBoil: shellMat.uniforms.uBoil, uLed: flameMat.uniforms.uLed, uFlameGain: flameMat.uniforms.uFlameGain, uFuzzEdge: { value: new THREE.Vector2(0.5, 0.7) } },
    vertexShader: SH.shellVert, fragmentShader: SH.flameShellFrag, alphaToCoverage: true,
  });
  for (const f of data.flames) {
    const geo = geometryFrom(f);
    const m = new THREE.Mesh(geo, flameMat); m.frustumCulled = false; m.visible = false; m.userData.led = f.led;
    const ig = new THREE.InstancedBufferGeometry(); for (const k in geo.attributes) ig.setAttribute(k, geo.attributes[k]); ig.setIndex(geo.index); ig.instanceCount = 14;
    const fs = new THREE.Mesh(ig, flameShellMat); fs.frustumCulled = false; fs.renderOrder = 3; fs.userData.noShadow = true; m.add(fs);
    scene.add(m); flames.push(m);
  }
  const P0 = data.p, H = P0.head.c;
  const occ = [[P0.hip.c, P0.hip.r[0] * 0.95], [P0.chest.c, P0.chest.r[0]], [H, P0.head.r[0] * 0.9],
    [[P0.paw.c[0], P0.paw.c[1], P0.paw.c[2]], P0.paw.r[0]], [[-P0.paw.c[0], P0.paw.c[1], P0.paw.c[2]], P0.paw.r[0]],
    [[P0.hindFoot.c[0], P0.hindFoot.c[1], P0.hindFoot.c[2]], P0.hindFoot.r[0] * 1.1], [[-P0.hindFoot.c[0], P0.hindFoot.c[1], P0.hindFoot.c[2]], P0.hindFoot.r[0] * 1.1],
    [[P0.thigh.c[0], P0.thigh.c[1], P0.thigh.c[2]], P0.thigh.r[1]], [[-P0.thigh.c[0], P0.thigh.c[1], P0.thigh.c[2]], P0.thigh.r[1]]];
  occ.forEach(([c, r], i) => groundMat.uniforms.uOcc.value[i].set(c[0], c[1], c[2], r));
  applyLook();
}
// attributes for a rigid part that rides one bone and is one wool colour
function rigidAttrs(g, bone, zone) {
  const n = g.attributes.position.count;
  const fill = (k, v) => { const a = new Float32Array(n * k.length); for (let i = 0; i < n; i++) a.set(k, i * k.length); g.setAttribute(v, new THREE.BufferAttribute(a, k.length)); };
  fill([1], 'ao'); fill([1], 'thick'); fill(zone, 'zones'); fill([bone, 0, 0, 0], 'skinIndex'); fill([1, 0, 0, 0], 'skinWeight');
  return g;
}

// ---------------------------------------------------------------- shadows from the key
const SHADOW_SIZE = 2048;
const shadowRT = new THREE.WebGLRenderTarget(SHADOW_SIZE, SHADOW_SIZE, { depthTexture: new THREE.DepthTexture(SHADOW_SIZE, SHADOW_SIZE, THREE.FloatType) });
const lightCam = new THREE.OrthographicCamera(-7, 7, 7, -7, 0.1, 60);
U.uShadow.value = shadowRT.depthTexture;
function renderShadow() {
  const d = U.uKeyDir.value;
  lightCam.position.set(0, 3.5, 0).addScaledVector(d, 30); lightCam.lookAt(0, 3.5, 0); lightCam.updateMatrixWorld(); lightCam.updateProjectionMatrix();
  U.uShadowMat.value.multiplyMatrices(lightCam.projectionMatrix, lightCam.matrixWorldInverse);
  const saved = [];
  scene.traverse((o) => { if (o.isMesh) { saved.push([o, o.material, o.visible]); if (o.userData.depth && !o.userData.noShadow) o.material = o.userData.depth; else o.visible = false; } });
  renderer.setRenderTarget(shadowRT); renderer.setClearColor(0xffffff, 1); renderer.clear(); renderer.render(scene, lightCam);
  for (const [o, m, v] of saved) { o.material = m; o.visible = v; }
  renderer.setRenderTarget(null);
}

// ---------------------------------------------------------------- the frame: HDR, then finish
let W = 2, H = 2;
const hdr = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(2, 2, THREE.FloatType) });
const finishMat = new THREE.ShaderMaterial({
  uniforms: { tColor: { value: hdr.texture }, tBloom: { value: null }, uBloom: { value: 0.2 }, uSat: { value: 1 }, uContrast: { value: 1 }, uLook: { value: new THREE.Vector2(1, 1) }, uExposure: { value: 1 }, uRes: { value: new THREE.Vector2() }, uGrain: { value: 0.02 }, uFrame: { value: 0 } },
  vertexShader: SH.postVert, fragmentShader: SH.finishFrag, depthTest: false, depthWrite: false,
});
const postScene = new THREE.Scene(), postCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
const postQuad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), finishMat); postQuad.frustumCulled = false; postScene.add(postQuad);
const post = new Post(renderer, finishMat);

function resize(w, h) {
  W = w; H = h;
  renderer.setSize(w, h, false);
  const pr = renderer.getPixelRatio();
  hdr.setSize(Math.round(w * pr), Math.round(h * pr));
  post.setSize(Math.round(w * pr), Math.round(h * pr));
  camera.aspect = w / h; camera.updateProjectionMatrix();
  finishMat.uniforms.uRes.value.set(w * pr, h * pr);
}
function placeCamera() {
  target.set(view.tx, view.ty, view.tz);
  const cp = Math.cos(view.pitch);
  camera.position.set(target.x + Math.sin(view.yaw) * cp * view.dist, target.y + Math.sin(view.pitch) * view.dist, target.z + Math.cos(view.yaw) * cp * view.dist);
  camera.fov = view.fov; camera.updateProjectionMatrix(); camera.lookAt(target); camera.updateMatrixWorld();
  if (backMat) {
    const e = camera.matrixWorld.elements, bu = backMat.uniforms;
    bu.uCamR.value.set(e[0], e[1], e[2]); bu.uCamU.value.set(e[4], e[5], e[6]); bu.uCamF.value.set(-e[8], -e[9], -e[10]);
    const t = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2); bu.uTan.value.set(t * camera.aspect, t);
  }
}
let frame = 0, shadowFrame = null, shadowDirty = true;
const ledW = new THREE.Vector3();
// focus on the nearer eye, like a macro photographer would
function focusDistance() {
  if (!pupData || LOOK.lens.focusOn !== 'eye') return camera.position.distanceTo(target);
  let best = Infinity;
  for (const e of pupData.eyes) { const p = new THREE.Vector3(...e.c).applyMatrix4(bones[2]); best = Math.min(best, camera.position.distanceTo(p) - e.r * 0.6); }
  return best;
}
function poseFlame() {
  if (!flames.length) return;
  const k = ((frame % flames.length) + flames.length) % flames.length;
  flames.forEach((m, i) => { m.visible = i === k; });
  ledW.set(...flames[k].userData.led).applyMatrix4(bones[6]);
  flameMat.uniforms.uLed.value.copy(ledW);
  flameMat.uniforms.uFlameGain.value = LOOK.flame.gain * (0.92 + 0.16 * fract(Math.sin(frame * 12.9898) * 43758.5453));
  U.uFlamePos.value.copy(ledW).y += 0.3;
}
const fract = (x) => x - Math.floor(x);
function boil() {
  if (!shellMat) return;
  const h = (n) => fract(Math.sin(frame * 91.7 + n * 47.3) * 43758.5453) - 0.5;
  shellMat.uniforms.uBoil.value.set(h(1), h(2), h(3)).multiplyScalar(LOOK.fuzz.boil / LOOK.fuzz.tile * 2);
  // as many shells as it takes for neighbouring shells to sit under a pixel apart on screen, no more
  const pxLen = LOOK.fuzz.len / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / hdr.height * camera.position.distanceTo(target));
  const n = Math.max(8, Math.min(LOOK.fuzz.shells, Math.ceil(pxLen / 0.6)));
  shellMat.uniforms.uShells.value = n; shellMesh.geometry.instanceCount = n; api.shells = n;
  shellMat.uniforms.uFuzzLen.value = LOOK.fuzz.len; shellMat.uniforms.uFuzzScale.value = 1 / LOOK.fuzz.tile; shellMat.uniforms.uFuzzDensity.value = LOOK.fuzz.density; shellMat.uniforms.uFuzzEdge.value.set(LOOK.fuzz.lo, LOOK.fuzz.hi);
}
// ---------------------------------------------------------------- the performance, at 12 frames a second
// An animator's eight-second loop: it breathes the whole time and wags; it tilts its head (the puppy
// question), flicks an ear while thinking about it, comes back, then a quick eager nod. Moves are eased
// the way an animator spaces them, and every frame has a hair of "handling": the puppet is touched
// between frames, so nothing ever returns to exactly the same place.
// the head hangs off the root (so breathing does not scale it) and rides the chest's rise
const PARENT = [-1, 0, 0, 2, 2, 0, 5], PIV = ['root', 'chest', 'head', 'earL', 'earR', 'tail0', 'tail1'];
const _t = new THREE.Matrix4(), _r = new THREE.Matrix4(), _e = new THREE.Euler(), _local = new THREE.Matrix4();
const ease = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const bump = (f, a, b, c, d) => ease(a, b, f) * (1 - ease(c, d, f));    // in over a..b, hold, out over c..d
export const PERFORM = { on: 1, loop: 96, breath: 0.016, tilt: 0.2, wag: 0.13, flick: 0.38, handle: 0.0035 };
function pose(f) {
  if (!pupData) return;
  const A = PERFORM, on = A.on, L = A.loop, k = ((f % L) + L) % L;
  const jit = (b, n) => (fract(Math.sin(f * 78.233 + b * 12.9898 + n * 4.1) * 43758.5453) - 0.5) * 2 * A.handle * on;
  const breath = 0.5 - 0.5 * Math.cos((f / 19) * Math.PI * 2);
  const tilt = bump(k, 28, 35, 58, 65), nod = bump(k, 74, 77, 79, 83) - 0.6 * bump(k, 79, 81, 83, 86);
  const flickL = bump(k, 41, 42, 43, 46), flickR = bump(k, 88, 89, 90, 93);
  const wag = Math.sin((f / 10) * Math.PI * 2), wag1 = Math.sin(((f - 2) / 10) * Math.PI * 2);
  const R = [
    [jit(0, 1), jit(0, 2), jit(0, 3), 1],
    [jit(1, 1), 0, 0, 1 + A.breath * breath * on],
    [(0.08 * nod - 0.02 * breath) * on + jit(2, 1), 0.07 * tilt * on + jit(2, 2), -A.tilt * tilt * on + jit(2, 3), 1],
    [-0.12 * flickL * on, 0, -A.flick * flickL * on + jit(3, 1), 1],
    [-0.12 * flickR * on, 0, A.flick * flickR * on + jit(4, 1), 1],
    [0, 0, A.wag * wag * on + jit(5, 1), 1],
    [0, 0, A.wag * 1.4 * wag1 * on + jit(6, 1), 1],
  ];
  for (let i = 0; i < 7; i++) {
    const p = pupData.pivots[PIV[i]], [rx, ry, rz, sc] = R[i];
    const lift = i === 2 ? A.breath * breath * on * (p[1] - pupData.pivots.chest[1]) : 0;
    _local.makeTranslation(p[0], p[1] + lift, p[2]);
    _r.makeRotationFromEuler(_e.set(rx, ry, rz, 'YXZ')); _local.multiply(_r);
    if (sc !== 1) _local.multiply(_r.makeScale(1 + (sc - 1) * 0.6, sc, sc));
    _local.multiply(_t.makeTranslation(-p[0], -p[1], -p[2]));
    if (PARENT[i] < 0) bones[i].copy(_local); else bones[i].multiplyMatrices(bones[PARENT[i]], _local);
  }
}

function draw() {
  pose(frame); poseFlame();
  placeCamera(); boil();
  if (strandMat) { strandMat.uniforms.uPx.value = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / hdr.height; strandMat.uniforms.uFibreW.value = LOOK.strands.width; strandMat.uniforms.uStrandAlpha.value = LOOK.strands.alpha; }
  // the key's shadow only changes when the puppet does (12 times a second), not when the camera moves
  if (!api.skip?.shadow && (frame !== shadowFrame || shadowDirty)) { renderShadow(); shadowFrame = frame; shadowDirty = false; }
  renderer.setRenderTarget(hdr); renderer.setClearColor(0x000000, 1); renderer.clear(); renderer.render(scene, camera);
  renderer.setRenderTarget(null);
  const lensed = LOOK.lens.on ? post.dof(hdr, hdr.depthTexture, { ...LOOK.lens, fstop: view.fstop || LOOK.lens.fstop, fov: camera.fov, near: camera.near, far: camera.far, focus: focusDistance() }, hdr.height) : hdr;
  finishMat.uniforms.tColor.value = lensed.texture;
  if (!api.skip?.bloom) finishMat.uniforms.tBloom.value = post.bloom(lensed, LOOK.bloom.threshold); finishMat.uniforms.uBloom.value = LOOK.bloom.strength;
  renderer.setRenderTarget(null);
  finishMat.uniforms.uExposure.value = LOOK.exposure; finishMat.uniforms.uSat.value = LOOK.sat; finishMat.uniforms.uLook.value.set(...LOOK.look); finishMat.uniforms.uContrast.value = LOOK.contrast; finishMat.uniforms.uGrain.value = LOOK.grain; finishMat.uniforms.uFrame.value = frame;
  renderer.clear(); renderer.render(postScene, postCam);
}

// ---------------------------------------------------------------- views the tool photographs every pass
export const SHOTS = {
  hero: { yaw: 0.55, pitch: 0.1, dist: 34, fov: 18, tx: 0, ty: 3.7, tz: 0.3 },
  front: { yaw: 0, pitch: 0.06, dist: 34, fov: 18, tx: 0, ty: 3.8, tz: 0.3 },
  side: { yaw: Math.PI / 2, pitch: 0.06, dist: 34, fov: 18, tx: 0, ty: 3.8, tz: 0 },
  back: { yaw: Math.PI * 0.82, pitch: 0.22, dist: 34, fov: 18, tx: 0, ty: 3.8, tz: 0 },
  top: { yaw: 0.3, pitch: 1.05, dist: 34, fov: 18, tx: 0, ty: 3.2, tz: 0 },
  face: { yaw: 0.35, pitch: 0.06, dist: 16, fov: 18, tx: 0, ty: 5.0, tz: 1.2, fstop: 11 },
  low: { yaw: -0.4, pitch: -0.02, dist: 30, fov: 20, tx: 0, ty: 3.4, tz: 0.3 },
  thumb: { yaw: 0.55, pitch: 0.1, dist: 60, fov: 18, tx: 0, ty: 3.7, tz: 0.3 },
};
function setView(name) { const v = SHOTS[name] || SHOTS.hero; Object.assign(view, v); view.fstop = v.fstop || 8; }

// ---------------------------------------------------------------- controls
let drag = null;
canvas.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', (e) => { if (!drag) return; view.yaw -= (e.clientX - drag.x) * 0.006; view.pitch = Math.max(-0.2, Math.min(1.3, view.pitch + (e.clientY - drag.y) * 0.005)); drag = { x: e.clientX, y: e.clientY }; });
canvas.addEventListener('pointerup', () => { drag = null; });
canvas.addEventListener('wheel', (e) => { view.dist = Math.max(8, Math.min(90, view.dist * Math.exp(e.deltaY * 0.001))); e.preventDefault(); }, { passive: false });
window.addEventListener('keydown', (e) => {
  const names = Object.keys(SHOTS); const i = '12345678'.indexOf(e.key); if (i >= 0 && names[i]) setView(names[i]);
  if (e.key === 'c') { LOOK.clay = LOOK.clay ? 0 : 1; applyLook(); }
});

// ---------------------------------------------------------------- boot: bake in a worker
function bake(overrides) {
  return new Promise((res, rej) => {
    const w = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' });
    w.onmessage = (e) => { w.terminate(); if (e.data.error) rej(new Error(e.data.error)); else res(e.data); };
    w.onerror = (e) => { w.terminate(); rej(e); };
    w.postMessage({ overrides });
  });
}
function fibres() {
  return new Promise((res, rej) => {
    const w = new Worker(new URL('./fibreWorker.js', import.meta.url), { type: 'module' });
    w.onmessage = (e) => { w.terminate(); res(e.data); }; w.onerror = (e) => { w.terminate(); rej(e); };
    w.postMessage({});
  });
}
function deepMerge(a, b) { for (const k in b) { if (b[k] && typeof b[k] === 'object' && !Array.isArray(b[k]) && a[k]) deepMerge(a[k], b[k]); else a[k] = b[k]; } return a; }

const api = { ready: false, LOOK, SHOTS, view, P, scene, PERFORM, pinFrame: null, adaptive: !Q.has('fixed') };
window.__whisker = api;
async function boot() {
  const set = Q.get('set'); if (set) deepMerge(LOOK, JSON.parse(set));
  const sculpt = Q.get('sculpt');
  buildSet();
  resize(window.innerWidth, window.innerHeight);
  say('felting the Cinderpup…');
  const t0 = performance.now();
  const [data, wool] = await Promise.all([bake(sculpt ? JSON.parse(sculpt) : null), fibres()]);
  const felt = new THREE.DataTexture(wool.felt, 512, 512, THREE.RGBAFormat);
  felt.wrapS = felt.wrapT = THREE.RepeatWrapping; felt.generateMipmaps = true; felt.minFilter = THREE.LinearMipmapLinearFilter; felt.magFilter = THREE.LinearFilter;
  felt.anisotropy = renderer.capabilities.getMaxAnisotropy(); felt.needsUpdate = true;
  U.uFelt.value = felt;
  const fz = new THREE.Data3DTexture(wool.fuzz, 96, 96, 96); fz.format = THREE.RGBAFormat;
  fz.wrapS = fz.wrapT = fz.wrapR = THREE.RepeatWrapping; fz.minFilter = fz.magFilter = THREE.LinearFilter; fz.unpackAlignment = 1; fz.needsUpdate = true;
  U.uFuzz.value = fz;
  api.bakeMs = Math.round(performance.now() - t0); api.stats = data.stats;
  buildPupMeshes(data);
  say('');
  if (Q.get('view')) setView(Q.get('view'));
  if (Q.has('frame')) api.pinFrame = +Q.get('frame');
  api.ready = true; readyAt = performance.now();
  loop();
}
window.addEventListener('resize', () => resize(window.innerWidth, window.innerHeight));

// on a dense (retina) screen, step the resolution down a little whenever frames run long, never below 1:1
let last = performance.now(), ema = 16.7, since = 0, readyAt = 0;
function adapt(gap) {
  if (api.hold || !api.adaptive || gap > 100 || performance.now() - readyAt < 1500) return;
  ema = ema * 0.94 + gap * 0.06;
  if (++since < 40) return;
  since = 0;
  const pr = renderer.getPixelRatio();
  if (ema > 18.2 && pr > 1.001) { renderer.setPixelRatio(Math.max(1, pr * 0.88)); resize(W, H); ema = 16.7; api.pixelRatio = renderer.getPixelRatio(); }
}
function loop() {
  const now = performance.now(); adapt(now - last); last = now;
  frame = api.pinFrame ?? Math.floor(now / (1000 / 12));
  if (!api.hold) draw();
  requestAnimationFrame(loop);
}

// ---------------------------------------------------------------- the tool's hooks
// debug: find pixels in the high-range buffer that are not finite or are absurdly bright
api.badPixels = (name = 'hero', w = 640, h = 480) => {
  api.hold = true; setView(name); resize(w, h); draw();
  const pw = hdr.width, ph = hdr.height, buf = new Uint16Array(pw * ph * 4);
  renderer.readRenderTargetPixels(hdr, 0, 0, pw, ph, buf);
  const f16 = (b) => { const s = b >> 15, e = (b >> 10) & 31, m = b & 1023; if (e === 31) return m ? NaN : (s ? -Infinity : Infinity); return (s ? -1 : 1) * (e ? (1 + m / 1024) * 2 ** (e - 15) : (m / 1024) * 2 ** -14); };
  const bad = [];
  let max = 0;
  for (let i = 0; i < pw * ph; i++) {
    const r = f16(buf[i * 4]), g = f16(buf[i * 4 + 1]), b = f16(buf[i * 4 + 2]);
    const m = Math.max(r, g, b); if (Number.isFinite(m)) max = Math.max(max, m);
    if (!Number.isFinite(r) || !Number.isFinite(g) || !Number.isFinite(b) || m > 50) bad.push([i % pw, ph - 1 - Math.floor(i / pw), r, g, b]);
  }
  api.hold = false;
  return JSON.stringify({ size: [pw, ph], max, count: bad.length, sample: bad.slice(0, 12) });
};
api.set = (o) => { deepMerge(LOOK, o); applyLook(); };
// frame time: draw n frames at a size, waiting for the GPU after each (a pixel read stalls until done)
api.bench = (w = 1280, h = 720, n = 60, pr = 1) => {
  api.hold = true; renderer.setPixelRatio(pr); setView('hero'); resize(w, h);
  const gl = renderer.getContext(), px = new Uint8Array(4);
  for (let i = 0; i < 5; i++) { frame = i; draw(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
  const t = [];
  for (let i = 0; i < n; i++) { const t0 = performance.now(); frame = i; draw(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); t.push(performance.now() - t0); }
  t.sort((a, b) => a - b); api.hold = false;
  return JSON.stringify({ size: [w * pr, h * pr], median: +t[n >> 1].toFixed(2), p90: +t[Math.floor(n * 0.9)].toFixed(2) });
};
// the real thing: frames drawn by the page's own loop in ms milliseconds at a size, camera orbiting
api.fps = (w = 1920, h = 1080, ms = 3000, pr = 1) => new Promise((res) => {
  renderer.setPixelRatio(pr); setView('hero'); resize(w, h); readyAt = performance.now() - 1500; ema = 16.7;
  let n = 0; const t0 = performance.now(); const gaps = []; let last = t0;
  const tick = () => { const now = performance.now(); gaps.push(now - last); last = now; n++; view.yaw += 0.01;
    if (now - t0 < ms) requestAnimationFrame(tick); else { gaps.sort((a, b) => a - b); res(JSON.stringify({ size: [w * pr, h * pr], endRatio: +renderer.getPixelRatio().toFixed(2), fps: +(n / ((now - t0) / 1000)).toFixed(1), worstGap: +gaps[gaps.length - 2].toFixed(1) })); } };
  requestAnimationFrame(tick);
});
api.timePasses = (w = 1280, h = 720) => {
  // which part costs what: switch parts off one at a time
  const ground = scene.children.find((o) => o.material === groundMat);
  const parts = { all: () => {}, noShadowPass: () => { api.skip = { shadow: 1 }; }, noBloom: () => { api.skip = { bloom: 1 }; }, noGround: () => { ground.visible = false; }, noShells: () => { shellMesh.visible = false; }, noStrands: () => { scene.children.find((o) => o.material === strandMat).visible = false; }, noDof: () => { LOOK.lens.on = 0; } };
  const out = {};
  for (const k in parts) { const saved = LOOK.lens.on; parts[k](); out[k] = JSON.parse(api.bench(w, h, 40)).median; shellMesh.visible = true; scene.children.find((o) => o.material === strandMat).visible = true; LOOK.lens.on = saved; api.skip = null; ground.visible = true; }
  return JSON.stringify(out);
};
// one frame of the performance, for recordings: a view, a stop-motion frame, and a camera drift
api.shotFrame = (name, f, w = 960, h = 720, dyaw = 0, type = 'image/jpeg') => {
  api.hold = true; frame = f; setView(name); view.yaw += dyaw; resize(w, h); draw();
  const url = canvas.toDataURL(type, 0.95); api.hold = false; return url;
};
api.shot = async (name, w = 1200, h = 900) => {
  api.hold = true; if (api.pinFrame != null) frame = api.pinFrame; setView(name); resize(w, h); draw();
  const url = canvas.toDataURL('image/png'); api.hold = false; return url;
};
// a contact sheet: several views in one picture, labelled
api.sheet = async (names, cols = 3, tw = 640, th = 480) => {
  api.hold = true;
  const rows = Math.ceil(names.length / cols);
  const out = document.createElement('canvas'); out.width = cols * tw; out.height = rows * th;
  const ctx = out.getContext('2d');
  for (let i = 0; i < names.length; i++) {
    const [nm, fr] = names[i].split('@');
    frame = fr != null ? +fr : (api.pinFrame ?? frame);
    setView(nm); resize(tw, th); draw();
    ctx.drawImage(canvas, (i % cols) * tw, Math.floor(i / cols) * th, tw, th);
    ctx.fillStyle = 'rgba(255,255,255,0.75)'; ctx.font = '14px sans-serif'; ctx.fillText(names[i], (i % cols) * tw + 8, Math.floor(i / cols) * th + 18);
  }
  api.hold = false; resize(window.innerWidth, window.innerHeight);
  return out.toDataURL('image/png');
};

boot().catch((e) => { say('failed: ' + e.message); console.error(e); api.error = String(e.stack || e); });
