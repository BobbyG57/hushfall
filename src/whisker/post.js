// After the scene is drawn into a high-range buffer: bloom (the flame's glow spilling into the
// lens), then the finish (exposure, film curve, vignette, grain). Depth of field comes later.
import * as THREE from 'three';

const VERT = /* glsl */ `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

// 13-tap downsample (Jimenez, "Next generation post processing in Call of Duty"), with a soft
// threshold on the first level so only light brighter than the paper white blooms
const DOWN = /* glsl */ `
uniform sampler2D tSrc; uniform vec2 uTexel; uniform float uThreshold; uniform float uFirst;
varying vec2 vUv;
vec3 s(vec2 o) { vec3 c = texture2D(tSrc, vUv + o * uTexel).rgb; return (any(isnan(c)) || any(isinf(c))) ? vec3(0.0) : min(c, vec3(64.0)); }
void main() {
  vec3 a = s(vec2(-2, 2)), b = s(vec2(0, 2)), c = s(vec2(2, 2));
  vec3 d = s(vec2(-2, 0)), e = s(vec2(0, 0)), f = s(vec2(2, 0));
  vec3 g = s(vec2(-2, -2)), h = s(vec2(0, -2)), i = s(vec2(2, -2));
  vec3 j = s(vec2(-1, 1)), k = s(vec2(1, 1)), l = s(vec2(-1, -1)), m = s(vec2(1, -1));
  vec3 o = e * 0.125 + (a + c + g + i) * 0.03125 + (b + d + f + h) * 0.0625 + (j + k + l + m) * 0.125;
  if (uFirst > 0.5) {
    float br = max(o.r, max(o.g, o.b));
    float soft = clamp(br - uThreshold + 0.5, 0.0, 1.0); soft = soft * soft * 0.5;
    float w = max(soft, br - uThreshold) / max(br, 1e-4);
    o *= max(w, 0.0);
  }
  gl_FragColor = vec4(o, 1.0);
}`;
const UP = /* glsl */ `
uniform sampler2D tSrc; uniform sampler2D tBase; uniform vec2 uTexel; uniform float uRadius;
varying vec2 vUv;
void main() {
  vec2 t = uTexel * uRadius;
  vec3 c = texture2D(tSrc, vUv + vec2(-t.x, t.y)).rgb + 2.0 * texture2D(tSrc, vUv + vec2(0, t.y)).rgb + texture2D(tSrc, vUv + vec2(t.x, t.y)).rgb
         + 2.0 * texture2D(tSrc, vUv + vec2(-t.x, 0)).rgb + 4.0 * texture2D(tSrc, vUv).rgb + 2.0 * texture2D(tSrc, vUv + vec2(t.x, 0)).rgb
         + texture2D(tSrc, vUv + vec2(-t.x, -t.y)).rgb + 2.0 * texture2D(tSrc, vUv + vec2(0, -t.y)).rgb + texture2D(tSrc, vUv + vec2(t.x, -t.y)).rgb;
  gl_FragColor = vec4(c / 16.0 + texture2D(tBase, vUv).rgb, 1.0);
}`;

// ---------------------------------------------------------------- depth of field (a macro lens)
// The circle of confusion is worked out like a real lens: a focal length from the field of view on
// a full-frame sensor, an aperture from the f-number, focus at a distance. The colour is blurred at
// half size by gathering round each pixel (taps on a sunflower spiral, from a smaller mip where they
// are far apart); a sample only counts if its own blur reaches this pixel, and the background may
// not blur over something nearer and sharper. In focus, the full-size frame shows through untouched.
const COC = /* glsl */ `
uniform sampler2D tDepth; uniform float uNear; uniform float uFar; uniform float uFocus; uniform float uK; uniform float uMaxCoc;
float linDepth(vec2 uv) { float z = texture2D(tDepth, uv).r * 2.0 - 1.0; return 2.0 * uNear * uFar / (uFar + uNear - z * (uFar - uNear)); }
// signed blur radius in full-size pixels: negative in front of the focus, positive behind
float cocAt(vec2 uv) { float d = linDepth(uv); return clamp(uK * (1.0 - uFocus / d), -uMaxCoc, uMaxCoc); }
`;
const PREFILTER = /* glsl */ `
${COC}
uniform sampler2D tSrc; uniform vec2 uTexel;
varying vec2 vUv;
void main() {
  vec3 c = texture2D(tSrc, vUv).rgb;
  c = (any(isnan(c)) || any(isinf(c))) ? vec3(0.0) : min(c, vec3(32.0));
  gl_FragColor = vec4(c, cocAt(vUv) * 0.5);           // half-size pixels from here on
}`;
const TILEMAX = /* glsl */ `
uniform sampler2D tSrc; uniform vec2 uTexel; uniform float uStep;
varying vec2 vUv;
void main() {
  float m = 0.0;
  for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) m = max(m, abs(texture2D(tSrc, vUv + vec2(x, y) * uTexel * uStep).a));
  gl_FragColor = vec4(m);
}`;
const GATHER = /* glsl */ `
uniform sampler2D tSrc; uniform sampler2D tTile; uniform vec2 uTexel; uniform float uLodBias;
varying vec2 vUv;
const int N = 64;
void main() {
  vec4 c0 = texture2D(tSrc, vUv);
  float R = max(texture2D(tTile, vUv).r, abs(c0.a));
  if (R < 0.5) { gl_FragColor = c0; return; }
  float spacing = R * 1.77 / sqrt(float(N));
  float lod = clamp(log2(spacing) - 1.0 + uLodBias, 0.0, 1.5);
  vec3 acc = c0.rgb; float tot = 1.0;
  for (int i = 0; i < N; i++) {
    float r = R * sqrt((float(i) + 0.5) / float(N));
    float a = float(i) * 2.39996323;
    vec2 o = vec2(cos(a), sin(a)) * r;
    vec4 s = textureLod(tSrc, vUv + o * uTexel, lod);
    float ss = abs(s.a);
    if (s.a > c0.a) ss = min(ss, abs(c0.a) * 2.0);        // what lies behind may not blur over what is in front
    float m = smoothstep(r - 1.0, r + 1.0, ss);
    acc += mix(acc / tot, s.rgb, m); tot += 1.0;
  }
  gl_FragColor = vec4(acc / tot, c0.a);
}`;
const COMBINE = /* glsl */ `
${COC}
uniform sampler2D tSharp; uniform sampler2D tBlur;
varying vec2 vUv;
void main() {
  vec3 sharp = texture2D(tSharp, vUv).rgb;
  vec4 b = texture2D(tBlur, vUv);
  float coc = abs(cocAt(vUv));
  float t = max(smoothstep(0.7, 2.2, coc), smoothstep(0.7, 2.2, abs(b.a) * 2.0) * step(b.a, 0.0));
  gl_FragColor = vec4(mix(sharp, b.rgb, t), 1.0);
}`;

export class Post {
  constructor(renderer, finishMat) {
    this.r = renderer; this.finish = finishMat;
    this.scene = new THREE.Scene(); this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.scene.add(this.quad);
    this.down = new THREE.ShaderMaterial({ uniforms: { tSrc: { value: null }, uTexel: { value: new THREE.Vector2() }, uThreshold: { value: 1 }, uFirst: { value: 0 } }, vertexShader: VERT, fragmentShader: DOWN, depthTest: false, depthWrite: false });
    this.up = new THREE.ShaderMaterial({ uniforms: { tSrc: { value: null }, tBase: { value: null }, uTexel: { value: new THREE.Vector2() }, uRadius: { value: 1 } }, vertexShader: VERT, fragmentShader: UP, depthTest: false, depthWrite: false });
    this.levels = 6; this.mips = []; this.ups = [];
    const opt = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
    for (let i = 0; i < this.levels; i++) { this.mips.push(new THREE.WebGLRenderTarget(2, 2, opt)); this.ups.push(new THREE.WebGLRenderTarget(2, 2, opt)); }
    // depth of field
    const cocU = () => ({ tDepth: { value: null }, uNear: { value: 0.5 }, uFar: { value: 400 }, uFocus: { value: 34 }, uK: { value: 100 }, uMaxCoc: { value: 120 } });
    this.cocU = cocU();
    const mk = (frag, extra) => new THREE.ShaderMaterial({ uniforms: { ...extra }, vertexShader: VERT, fragmentShader: frag, depthTest: false, depthWrite: false });
    this.pre = mk(PREFILTER, { ...this.cocU, tSrc: { value: null }, uTexel: { value: new THREE.Vector2() } });
    this.tmax = mk(TILEMAX, { tSrc: { value: null }, uTexel: { value: new THREE.Vector2() }, uStep: { value: 1 } });
    this.gather = mk(GATHER, { tSrc: { value: null }, tTile: { value: null }, uTexel: { value: new THREE.Vector2() }, uLodBias: { value: 0 } });
    this.combine = mk(COMBINE, { ...this.cocU, tSharp: { value: null }, tBlur: { value: null } });
    this.half = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, depthBuffer: false });
    this.tile1 = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
    this.tile2 = this.tile1.clone();
    this.blur = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
    this.out = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
  }
  // lens: { focus (cm), fstop, fov (deg), near, far }, heightPx: the frame's height in pixels
  dof(src, depthTex, lens, heightPx) {
    const fCm = 1.2 / Math.tan((lens.fov * Math.PI) / 360);                // focal length on a 24 mm high sensor
    const A = fCm / lens.fstop;                                            // aperture diameter
    const blurCm = (A * fCm) / Math.max(lens.focus - fCm, 0.01);           // blur on the sensor for something infinitely far
    const K = (blurCm / 2.4) * heightPx * 0.5;                             // as a radius in pixels
    for (const u of [this.pre.uniforms, this.combine.uniforms]) {
      u.tDepth.value = depthTex; u.uNear.value = lens.near; u.uFar.value = lens.far; u.uFocus.value = lens.focus; u.uK.value = K; u.uMaxCoc.value = lens.maxCoc || 36;
    }
    this.pre.uniforms.tSrc.value = src.texture; this.pass(this.pre, this.half);
    this.tmax.uniforms.tSrc.value = this.half.texture; this.tmax.uniforms.uTexel.value.set(1 / this.half.width, 1 / this.half.height); this.tmax.uniforms.uStep.value = 2;
    this.pass(this.tmax, this.tile1);
    this.tmax.uniforms.tSrc.value = this.tile1.texture; this.tmax.uniforms.uTexel.value.set(1 / this.tile1.width, 1 / this.tile1.height); this.tmax.uniforms.uStep.value = 2;
    this.pass(this.tmax, this.tile2);
    const g = this.gather.uniforms; g.tSrc.value = this.half.texture; g.tTile.value = this.tile2.texture; g.uTexel.value.set(1 / this.half.width, 1 / this.half.height);
    this.pass(this.gather, this.blur);
    this.combine.uniforms.tSharp.value = src.texture; this.combine.uniforms.tBlur.value = this.blur.texture;
    this.pass(this.combine, this.out);
    return this.out;
  }
  setSize(w, h) {
    this.half.setSize(Math.max(1, w >> 1), Math.max(1, h >> 1));
    this.tile1.setSize(Math.max(1, w >> 3), Math.max(1, h >> 3)); this.tile2.setSize(Math.max(1, w >> 3), Math.max(1, h >> 3));
    this.blur.setSize(Math.max(1, w >> 1), Math.max(1, h >> 1)); this.out.setSize(w, h);
    for (let i = 0; i < this.levels; i++) {
      const s = 2 ** (i + 1); const mw = Math.max(1, Math.round(w / s)), mh = Math.max(1, Math.round(h / s));
      this.mips[i].setSize(mw, mh); this.ups[i].setSize(mw, mh);
    }
  }
  pass(mat, target) { this.quad.material = mat; this.r.setRenderTarget(target); this.r.render(this.scene, this.cam); }
  bloom(src, threshold) {
    let prev = src, pw = src.width, ph = src.height;
    for (let i = 0; i < this.levels; i++) {
      const u = this.down.uniforms; u.tSrc.value = prev.texture; u.uTexel.value.set(1 / pw, 1 / ph); u.uThreshold.value = threshold; u.uFirst.value = i === 0 ? 1 : 0;
      this.pass(this.down, this.mips[i]); prev = this.mips[i]; pw = prev.width; ph = prev.height;
    }
    let acc = this.mips[this.levels - 1];
    for (let i = this.levels - 2; i >= 0; i--) {
      const u = this.up.uniforms; u.tSrc.value = acc.texture; u.tBase.value = this.mips[i].texture; u.uTexel.value.set(1 / acc.width, 1 / acc.height); u.uRadius.value = 1;
      this.pass(this.up, this.ups[i]); acc = this.ups[i];
    }
    return acc.texture;
  }
}
