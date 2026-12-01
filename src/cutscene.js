// Short scenes played in the engine: black bars, the HUD hidden, the camera on a set shot or a slow pan,
// timed effects and a name card. Used for story beats, for explaining a place when you first arrive
// (the camera shows the goal or the lock before you set off), and for rewards (chests, hatching).
//
// A scene is a list of steps, run in order:
//   { shot: { pos, look }, t }        move the camera to a fixed shot over t seconds (0 cuts)
//   { for: s, tick: (k, dt) => {} }   run tick every frame for s seconds (k goes 0 to 1)
//   { do: () => {} }                  run once
//   { say: lines }                    dialogue, waits for the player
//   { card: { title, sub }, t }       a name card in the middle of the screen for t seconds
//   { wait: s }
// Steps only present things: whatever a scene rewards is given before it starts, so skipping it
// (B or Esc) never loses anything. `end` always runs, skipped or not.
import * as THREE from 'three';
import { G } from './state.js';
import { input } from './input.js';
import { animate } from './models.js';

const queue = []; let cur = null;
const look = new THREE.Vector3(), from = new THREE.Vector3(), fromLook = new THREE.Vector3(), dir = new THREE.Vector3();
let bars = null, card = null, barK = 0, barOn = false;

function dom() {
  if (bars) return;
  const mk = (css) => { const d = document.createElement('div'); d.style.cssText = css; document.body.appendChild(d); return d; };
  const bar = 'position:fixed;left:0;right:0;height:0;background:#05040a;z-index:40;pointer-events:none;';
  bars = [mk(bar + 'top:0;'), mk(bar + 'bottom:0;')];
  card = mk('position:fixed;left:50%;top:81%;transform:translate(-50%,-50%) scale(.96);z-index:41;pointer-events:none;opacity:0;transition:opacity .3s,transform .3s;text-align:center;color:var(--text,#f3eede);text-shadow:0 2px 12px #000;max-width:80vw;');
}
function bars_(on) { dom(); barOn = on; }
// the bars slide in and out on the game's clock
function slideBars(dt) { if (!bars) return; const k = barK + ((barOn ? 1 : 0) - barK) * Math.min(1, dt * 9); if (Math.abs(k - barK) < 1e-4 && (k === 0 || k === 1)) return; barK = Math.abs(k - (barOn ? 1 : 0)) < 0.002 ? (barOn ? 1 : 0) : k; for (const b of bars) b.style.height = (barK * 10).toFixed(2) + 'vh'; }
function showCard(c) {
  dom();
  card.innerHTML = (c.title ? `<div style="font:600 34px/1.1 var(--serif,Georgia,serif);color:${c.color || 'var(--gold,#ffd98a)'}">${c.title}</div>` : '')
    + (c.sub ? `<div style="font:500 16px/1.45 var(--ui,system-ui,sans-serif);margin-top:${c.title ? 8 : 0}px">${c.sub}</div>` : '');
  card.style.opacity = 1; card.style.transform = 'translate(-50%,-50%) scale(1)';
}
function hideCard() { if (card) { card.style.opacity = 0; card.style.transform = 'translate(-50%,-50%) scale(.96)'; } }

function begin(sc) {
  cur = { ...sc, i: -1, t: 0, waiting: false };
  G.mode = 'cut'; G.ui.setPrompt(null); G.ui.showHud(false); bars_(true); input.clear();
  // the shot starts wherever the camera is now
  const cam = G.camera; cam.getWorldDirection(dir);
  G.shot = { pos: cam.position.clone(), look: cam.position.clone().addScaledVector(dir, 8) };
  next();
}
function next() {
  const c = cur; c.i++; c.t = 0; hideCard();
  const st = c.steps[c.i]; if (!st) { finish(); return; }
  if (st.shot) { from.copy(G.shot.pos); fromLook.copy(G.shot.look); }
  if (st.do) { st.do(); next(); return; }
  if (st.say) { c.waiting = true; G.ui.say(st.say, () => { if (cur !== c) return; c.waiting = false; G.mode = 'cut'; next(); }); return; }
  if (st.card) showCard(st.card);
}
function finish() {
  const c = cur; if (!c) return; cur = null;
  hideCard(); bars_(false); G.shot = null; G.cam.snap = true;
  if (G.ui.dlg) { G.ui.dlg = null; const d = document.getElementById('dialog'); if (d) d.classList.add('hidden'); }
  G.ui.showHud(true); if (G.mode === 'cut' || G.mode === 'dialog') G.mode = 'play'; input.clear();
  try { if (c.end) c.end(); } catch (e) { console.error(e); }
}
const ease = (k) => k * k * (3 - 2 * k);

export const cut = {
  get playing() { return !!cur; },
  // play now if the game is free, otherwise as soon as it is (after a fade, a menu, another scene)
  play(steps, end) { queue.push({ steps, end }); },
  update(dt) {
    slideBars(dt);
    if (!cur) { if (queue.length && G.mode === 'play' && !G.atTitle && G.player && !G.player.dead) begin(queue.shift()); return; }
    const c = cur, st = c.steps[c.i];
    if (!c.waiting && (input.pressed('cancel') || input.pressed('pause'))) { finish(); return; }
    if (!st || c.waiting) return;
    c.t += dt;
    const dur = st.shot ? st.t || 0 : st.for != null ? st.for : st.card ? st.t || 2 : st.wait || 0, k = dur > 0 ? Math.min(1, c.t / dur) : 1;
    if (st.shot) { const e = ease(k); G.shot.pos.lerpVectors(from, st.shot.pos, e); G.shot.look.lerpVectors(fromLook, st.shot.look, e); }
    if (st.tick) st.tick(k, dt);
    if (k >= 1) next();
  },
  // drop anything waiting (a new game, quitting to the title)
  clear() { queue.length = 0; if (cur) finish(); },
};

// ---------------------------------------------------------------- shots around the hero
// a point `d` ahead of the hero, turned by `turn` radians, `h` up from the ground
export function nearHero(d, turn = 0, h = 0) {
  const p = G.player, a = p.yaw + turn;
  const x = p.pos.x + Math.sin(a) * d, z = p.pos.z + Math.cos(a) * d;
  return new THREE.Vector3(x, G.area.heightAt(x, z) + h, z);
}
// a point `ahead` in front of the hero and `side` to their right, `h` up from the ground
export function besideHero(ahead, side, h = 0) {
  const p = G.player, s = Math.sin(p.yaw), c = Math.cos(p.yaw);
  const x = p.pos.x + s * ahead - c * side, z = p.pos.z + c * ahead + s * side;
  return new THREE.Vector3(x, G.area.heightAt(x, z) + h, z);
}

// Wren holds a reward up (a chest, a relic): the camera comes round to the front.
export function rewardScene(title, sub, color = 0xffd98a) {
  const p = G.player, item = new THREE.Mesh(new THREE.OctahedronGeometry(0.28, 0), new THREE.MeshBasicMaterial({ color }));
  let t = 0;
  const hold = (k, dt) => {
    t += dt; if (p.model) animate(p.model, { t, run: 0, pose: 'over', ph: 1 }, dt);   // 'over': both arms raised (the glb hero holds its overhead swing)
    item.position.set(p.pos.x, p.pos.y + 2.3 + Math.min(1, t * 2) * 0.35, p.pos.z); item.rotation.y += dt * 3;
  };
  cut.play([
    { do: () => { item.position.set(p.pos.x, p.pos.y + 2.3, p.pos.z); G.scene.add(item); } },
    { shot: { pos: nearHero(5.4, 0.3, 2.1), look: nearHero(0, 0, 1.9) }, t: 0.5, tick: hold },   // from the front, with room above the head for the reward
    { card: { title, sub }, t: 2.2, tick: hold },
  ], () => { G.scene.remove(item); item.geometry.dispose(); item.material.dispose(); });
}
