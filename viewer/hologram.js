// THE HOLOGRAM. It wakes while Jarvis speaks; in his own window it is always there. hologram-designs.js holds the ones to choose from.
// Chrome never hands a page the sound of its own voice, so the movement comes from the words: one beat for every syllable, as each word is spoken.
import * as THREE from 'three';
import {EffectComposer} from 'three/addons/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/addons/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/addons/postprocessing/UnrealBloomPass.js';
import {ShaderPass} from 'three/addons/postprocessing/ShaderPass.js';
import {DESIGNS, drive} from './hologram-designs.js';

const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const box = document.querySelector('#hologram'), sky = document.querySelector('#galaxy');
let kit = null, beats = [], level = 0, shown = 0, running = false, talking = false, last = 0, spin = 0, until = 0, glitch = 0, reveal = 1;
let chosen = DESIGNS[0]; try { chosen = DESIGNS.find(d => d.id === localStorage.getItem('jarvis-hologram')) || chosen; } catch {}

// A small theatre of light: draws any design, with glow, scan lines, colour fringes and a sweep that builds the picture up. Black is nothing: the page and the desktop add only its light.
export class Theatre {
  constructor(size, ratio) {
    this.renderer = new THREE.WebGLRenderer({antialias: false, powerPreference: 'high-performance'}); this.renderer.setClearColor(0, 1); this.size = 0; this.made = new Map();
    this.scene = new THREE.Scene(); this.camera = new THREE.PerspectiveCamera(38, 1, .1, 50); this.camera.position.z = 9.9;
    this.composer = new EffectComposer(this.renderer, new THREE.WebGLRenderTarget(size, size, {type: THREE.HalfFloatType, samples: 4})); this.bloom = new UnrealBloomPass(new THREE.Vector2(size, size), .5, .55, 0);
    this.finish = new ShaderPass({uniforms: {tDiffuse: {value: null}, t: {value: 0}, v: {value: 0}, glitch: {value: 0}, reveal: {value: 1}, dot_: {value: 0}}, vertexShader: 'varying vec2 at; void main() { at = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: `uniform sampler2D tDiffuse; uniform float t, v, glitch, reveal, dot_; varying vec2 at;
        vec3 fine(vec2 p) { vec2 d = vec2(dot_, -dot_); return .25 * (texture2D(tDiffuse, p + d.xx).rgb + texture2D(tDiffuse, p + d.xy).rgb + texture2D(tDiffuse, p + d.yx).rgb + texture2D(tDiffuse, p + d.yy).rgb); }      // many drawn dots become one on the screen
        float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
        void main() { vec2 uv = at, c = at - .5; float tick = floor(t * 22.), row = floor(at.y * 34.); if (h(vec2(row, tick)) < glitch * .45) uv.x += (h(vec2(tick, row)) - .5) * .16 * glitch;
          float off = .0008 + dot(c, c) * .004 * (1. + v * 2.) + glitch * .008; vec3 col = vec3(fine(uv + vec2(off, 0.)).r, fine(uv).g, fine(uv - vec2(off, 0.)).b);
          col *= .93 + .07 * sin(at.y * 6.2832 * 170.) + .16 * exp(-abs(fract(at.y + t * .13) - .5) * 26.); col *= .985 + .015 * sin(t * 57.);
          float line = reveal * 1.24 - .12, open = 1. - smoothstep(line - .05, line, at.y), wide = 1. - smoothstep(.2, .46, abs(c.x)); col = col * open + vec3(.36, .86, 1.) * exp(-abs(at.y - line) * 110.) * wide * (1. - step(.999, reveal)) * 1.6;
          col = max(vec3(0.), col - .035 - .035 * v); col = 1. - exp(-col * 1.5); col *= 1. - smoothstep(.86, 1., length(c) * 2.); gl_FragColor = vec4(col, 1.);
          #include <colorspace_fragment>
        }`});
    this.composer.addPass(new RenderPass(this.scene, this.camera)); this.composer.addPass(this.bloom); this.composer.addPass(this.finish); this.fit(size, ratio);
  }
  // `ratio` is how finely he is drawn, `shows` how fine the screen is: drawn finer than it shows, every line comes out clean.
  fit(size, ratio, shows = ratio) {
    shows = Math.min(shows, ratio); if (this.size === size && this.ratio === ratio && this.shows === shows) return; Object.assign(this, {size, ratio, shows});
    this.renderer.setPixelRatio(shows); this.renderer.setSize(size, size, false); this.composer.setPixelRatio(ratio); this.composer.setSize(size, size); this.finish.material.uniforms.dot_.value = ratio > shows ? .25 / (size * shows) : 0;
  }
  draw(design, t, v, {scale = 1, glitch = 0, reveal = 1} = {}) {
    if (!this.made.has(design.id)) { const m = design.make(); this.made.set(design.id, m); this.scene.add(m.group); }
    for (const [id, m] of this.made) m.group.visible = id === design.id;
    const m = this.made.get(design.id); m.group.scale.setScalar(scale); drive(m, t, v, this.size * this.ratio / 620, Math.max(1, this.ratio));
    this.bloom.strength = design.bloom.strength * (1 + v * .35); this.bloom.radius = design.bloom.radius; const u = this.finish.material.uniforms; u.t.value = t; u.v.value = v; u.glitch.value = still ? 0 : glitch; u.reveal.value = still ? 1 : reveal;
    this.composer.render();
  }
}

const desk = () => window.Desk?.spot, flat = document.createElement('canvas'), pen = flat.getContext('2d');
// HOW FINE. Up to the detail of an 8K screen (4320 dots high), whatever the screen is. He begins plainly and climbs a step while the picture stays smooth; when it does not, he goes back one and waits before trying again.
let step = 0, quick = 0, slow = 0, wait = 0; try { step = Math.min(3, +localStorage.getItem('jarvis-hologram-detail') || 0); } catch {}
const plain = () => desk() ? 1 : Math.min(devicePixelRatio, 1.5);
function detail(size) { if (window.Gentle) return Math.min(plain(), devicePixelRatio); const low = plain(), top = Math.max(low, Math.min(4320 / innerHeight, 3600 / size)); return low + (desk() ? Math.min(1, step) : (top - low) * step / 3); }
function pace(ms, now) {
  if (ms > 250 || document.hidden || window.Gentle && !window.Light) return; if (ms < 21) { quick++; slow = Math.max(0, slow - .5); } else if (ms > 27) { slow++; quick = 0; }
  const to = slow > 14 && step ? step - 1 : quick > 45 && step < 3 && now > wait ? step + 1 : step; if (to === step) return;
  if (to < step) wait = now + 60000; step = to; quick = slow = 0; try { localStorage.setItem('jarvis-hologram-detail', step); } catch {}
}
function fit() { const s = desk() ? desk().size : box.clientWidth; if (kit && s) kit.fit(s, detail(s), desk() ? 1 : devicePixelRatio); }
// Without a background he is drawn on the desktop itself: each picture goes to the server, which shows only its light.
let sending = false, sent = 0;
function send(now, spot) {
  if (sending || now - sent < 38) return; sent = now; sending = true;
  if (flat.width !== spot.size) flat.width = flat.height = spot.size;
  pen.globalAlpha = 1; pen.fillStyle = '#000'; pen.fillRect(0, 0, spot.size, spot.size); const tint = getComputedStyle(kit.renderer.domElement); pen.filter = tint.filter; pen.globalAlpha = Math.max(shown, .8) * +tint.opacity; pen.drawImage(kit.renderer.domElement, 0, 0, spot.size, spot.size); pen.filter = 'none';
  flat.toBlob(async b => {
    try { const d = await new Promise(f => { const r = new FileReader(); r.onload = () => f(r.result); r.readAsDataURL(b); }); if (desk()) await post('/window/orb', {x: spot.x, y: spot.y, picture: d.split(',')[1]}); } catch {} finally { sending = false; }
  }, 'image/jpeg', .9);
}
function frame(now) {
  const spot = desk(), up = talking || !!document.body.dataset.mood || now < until || !!window.Hud?.clean || window.Menu?.state.page === 'hologram'; fit();      // in the clean view and beside the samples he stays
  if (spot && !up && shown < .02 && reveal >= 1 && now - last < 38) return requestAnimationFrame(frame);      // at rest there is no need for more pictures than the desktop shows
  if (!spot) pace(now - last, now); const dt = Math.min(.05, (now - last) / 1000 || .016); last = now;
  beats = beats.filter(b => now - b.at < 420);
  let want = talking ? .14 : 0;
  for (const b of beats) { const x = (now - b.at) / 1000; if (x > 0) want = Math.max(want, b.loud * Math.min(1, x / .045) * Math.exp(-Math.max(0, x - .045) * 7)); }
  level += (want - level) * Math.min(1, dt * (want > level ? 26 : 10));
  shown += ((up ? 1 : 0) - shown) * Math.min(1, dt * (up ? 6 : 3.5)); glitch *= Math.exp(-dt * 5); reveal = Math.min(1, reveal + dt * .85);
  const v = still ? level * .35 : level; spin += dt * (still ? .12 : 1) * (1 + v * 1.6);
  box.style.opacity = shown.toFixed(3); sky.style.opacity = (1 - .72 * shown).toFixed(3);
  try { kit.draw(chosen, spin, v, {scale: .9 + .1 * shown, glitch, reveal}); } catch (e) { console.warn('hologram', chosen.id, e); running = false; box.hidden = true; return; }
  if (spot) send(now, spot);
  if (up || shown > .01 || spot) return requestAnimationFrame(frame);
  running = false; level = shown = 0; box.hidden = true; sky.style.opacity = '';
}
function ready() { if (!kit) { kit = new Theatre(box.clientWidth || 480, 1); box.append(kit.renderer.domElement); } }
function wake(quiet) {
  if (!quiet) { talking = true; if (!running || shown < .1) glitch = .8; } if (running) return;
  box.hidden = false;
  try { ready(); } catch { talking = false; box.hidden = true; return; }        // no 3D graphics here: he simply speaks
  fit(); running = true; reveal = quiet ? reveal : Math.min(reveal, .35); last = performance.now(); requestAnimationFrame(frame);
}
function choose(id) {
  const d = DESIGNS.find(d => d.id === id); if (!d) return null;
  chosen = d; try { localStorage.setItem('jarvis-hologram', d.id); } catch {}
  reveal = 0; glitch = 1; until = performance.now() + 6000; wake(true); dispatchEvent(new CustomEvent('jarvis-hologram', {detail: d})); return d;
}
// The samples: every design alive in its own little picture, for as long as the page is open.
let small = null;
function samples(list) {                                            // [[id, canvas], ...]; returns what stops them
  const wide = step ? 500 : 250; try { small ||= new Theatre(200, 1.25); small.fit(200, wide / 100, wide / 200); } catch { return null; }
  const all = list.map(([id, canvas]) => { canvas.width = canvas.height = wide; return {d: DESIGNS.find(d => d.id === id), pen: canvas.getContext('2d'), born: 0}; }); let on = true, i = 0, before = 0;
  const tick = now => {
    if (!on) return; requestAnimationFrame(tick); if (now - before < 30 || document.hidden) return; before = now;
    const end = performance.now() + 10;
    for (let k = 0; k < 4; k++) {                                    // half of them each time, and never so many that the page waits
      const s = all[i++ % all.length], t = 3 + now / 1000 * (still ? .12 : 1); s.born ||= now;
      small.draw(s.d, t, still ? .1 : .1 + .32 * Math.max(0, Math.sin(now / 420 + i)) * Math.max(0, Math.sin(now / 1900 + i)), {reveal: (now - s.born) / 900}); s.pen.drawImage(small.renderer.domElement, 0, 0, wide, wide); s.done = true;
      if (performance.now() > end) break;
    }
  };
  requestAnimationFrame(tick); return () => { on = false; };
}
const syllables = w => Math.max(1, (w.toLowerCase().replace(/e\b/, '').match(/[aeiouy]+|\d/g) || []).length);
function word(w, at = performance.now()) { for (let i = 0, n = Math.min(6, syllables(w)); i < n; i++) beats.push({at: at + i * 165, loud: (i ? .62 : .86) + Math.random() * .22}); }

let guess = 0, heard = false;
addEventListener('jarvis-voice', e => {
  const {kind, text = '', at = 0, long = 0} = e.detail;
  if (kind === 'start') {
    wake(); heard = false; clearTimeout(guess);
    guess = setTimeout(() => {                                     // some voices never report their words: keep their usual pace instead
      if (heard || !talking) return;
      let when = performance.now(); for (const w of text.split(/\s+/).slice(1)) { word(w, when); when += syllables(w) * 165 + 60 + (/[.,;:!?]$/.test(w) ? 220 : 0); }
    }, 450);
    word(text.split(/\s+/)[0] || '');
  }
  if (kind === 'word') { if (!heard) beats = []; heard = true; word(text.slice(at, long ? at + long : undefined).split(/\s+/)[0] || ''); }
  if (kind === 'end') { talking = false; clearTimeout(guess); beats = []; }
});
addEventListener('resize', fit);
new ResizeObserver(fit).observe(box);
window.Hologram = {rest: () => wake(true), choose, samples, designs: DESIGNS.map(({id, name, about, words}) => ({id, name, about, words})), get chosen() { return chosen.id; }, get state() { return {talking, running, level, shown, beats: beats.length, chosen: chosen.id, step, drawn: kit ? Math.round(kit.size * kit.ratio) : 0}; }};
setTimeout(() => { if (!running) try { ready(); kit.draw(chosen, 0, 0); } catch {} }, 1200);      // made ready before his first word, so that it does not stumble over it
dispatchEvent(new Event('hologram-ready'));
