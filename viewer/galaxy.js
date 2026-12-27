// The galaxy: every note a star. 3d-force-graph from a CDN, pinned.
import * as THREE from 'three';
window.THREE = {...THREE};                                         // 3d-force-graph then shares this copy
await new Promise((ok, no) => {
  const s = document.createElement('script');
  s.src = 'https://cdn.jsdelivr.net/npm/3d-force-graph@1.81.9/dist/3d-force-graph.min.js';
  s.onload = ok; s.onerror = () => { show('The galaxy could not load; it needs the internet the first time.'); no(new Error('3d-force-graph did not load')); };
  document.head.append(s);
});

const COLOURS = ['#7db7ff', '#ffb86b', '#7ee0b5', '#ff8fa3', '#c89bff', '#f2e07a', '#6fd8e8', '#ff9ee5'];
const groups = [];
const colour = g => { let i = groups.indexOf(g); if (i < 0) i = groups.push(g) - 1; return COLOURS[i % COLOURS.length]; };

const glow = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(.12, 'rgba(255,255,255,.95)'); r.addColorStop(.28, 'rgba(255,255,255,.35)'); r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
})();

const nodes = GRAPH.nodes, links = GRAPH.links;
const near = new Map();                                            // id -> Set of neighbour ids
const join = l => { const a = l.source.id ?? l.source, b = l.target.id ?? l.target;
  for (const [x, y] of [[a, b], [b, a]]) { if (!near.has(x)) near.set(x, new Set()); near.get(x).add(y); } };
links.forEach(join);
nodes.forEach(n => colour(n.group));
let lit = null, chosen = null;

const size = n => 13 + 3 * Math.sqrt((near.get(n.id) || new Set()).size);
const star = n => {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({map: glow, color: colour(n.group), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true}));
  s.scale.setScalar(size(n)); n.star = s; return s;
};
const isLit = l => lit && lit.has(l.source.id ?? l.source) && lit.has(l.target.id ?? l.target);
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

const G = new ForceGraph3D($('#galaxy'), {controlType: 'orbit'})
  .backgroundColor('#000003').showNavInfo(false)
  .nodeThreeObject(star).nodeLabel(n => { const d = document.createElement('div'); d.textContent = n.label; return d.outerHTML; })
  .linkColor(l => isLit(l) ? '#ffe2ad' : '#5b7599').linkOpacity(.35).linkWidth(l => isLit(l) ? .3 : 0)
  .onNodeClick(n => fly(n.id)).onBackgroundClick(() => dim())
  .graphData({nodes, links});
G.d3Force('charge').strength(-90);
G.d3Force('home', alpha => { for (const n of nodes) { n.vx -= n.x * .09 * alpha; n.vy -= n.y * .09 * alpha; n.vz -= n.z * .09 * alpha; } });   // notes without links must not drift out of sight
G.warmupTicks(160);                                                // settle before the first frame
G.cameraPosition({x: 0, y: 40, z: 330});
G.onEngineStop(() => { if (!chosen && !settled) { settled = true; G.zoomToFit(900, 60); } });
let settled = false;
setTimeout(() => { if (!chosen && !settled) G.zoomToFit(reduced ? 0 : 900, 60); }, 600);

const sky = new THREE.BufferGeometry(), P = new Float32Array(3 * 5000), C = new Float32Array(3 * 5000);
for (let i = 0; i < 5000; i++) {
  const v = new THREE.Vector3().randomDirection().multiplyScalar(1600 + Math.random() * 2200), b = .25 + Math.random() ** 3 * .75;
  P.set([v.x, v.y, v.z], 3 * i); C.set([b * (.8 + Math.random() * .2), b * .9, b], 3 * i);
}
sky.setAttribute('position', new THREE.BufferAttribute(P, 3)); sky.setAttribute('color', new THREE.BufferAttribute(C, 3));
G.scene().add(new THREE.Points(sky, new THREE.PointsMaterial({size: 2.1, sizeAttenuation: false, vertexColors: true, transparent: true, depthWrite: false})));
G.camera().far = 12000; G.camera().updateProjectionMatrix();

const orbit = G.controls();                                        // slow idle rotation; it waits while you look at something
orbit.autoRotate = !reduced; orbit.autoRotateSpeed = .35;
let rest = 0;
const hush = ms => { orbit.autoRotate = false; clearTimeout(rest); if (!reduced) rest = setTimeout(() => { if (!chosen) orbit.autoRotate = true; }, ms); };
$('#galaxy').addEventListener('pointerdown', () => hush(8000));
addEventListener('resize', () => G.width(innerWidth).height(innerHeight));

const paint = () => {
  for (const n of nodes) if (n.star) { n.star.material.opacity = !lit || lit.has(n.id) ? 1 : .16; n.star.scale.setScalar(size(n) * (chosen === n.id ? 1.7 : 1)); }
  G.linkColor(G.linkColor()).linkWidth(G.linkWidth());
};
const count = () => { $('#count').textContent = `${nodes.length} notes indexed`; };
count();

function openPanel(n) {
  $('#panel-group').textContent = n.group; $('#panel-title').textContent = n.label; $('#panel-text').textContent = n.excerpt;
  $('#panel-links').replaceChildren(...[...(near.get(n.id) || [])].map(i => { const b = document.createElement('button'); b.textContent = nodes[i].label; b.onclick = () => fly(i); return b; }));
  $('#panel').hidden = false;
}
function fly(i) {
  const n = nodes[i]; if (!n) return;
  chosen = i; lit = new Set([i, ...(near.get(i) || [])]); paint(); openPanel(n); orbit.autoRotate = false;
  const p = new THREE.Vector3(n.x || 0, n.y || 0, n.z || 0), away = p.lengthSq() > 1 ? p.clone().normalize() : new THREE.Vector3(0, 0, 1);
  const to = p.clone().addScaledVector(away, 95);
  G.cameraPosition({x: to.x, y: to.y, z: to.z}, {x: p.x, y: p.y, z: p.z}, reduced ? 0 : 1400);
}
function light(ids) {                                              // four or more sources: the whole cluster, no single star
  chosen = null; lit = new Set(ids); paint(); $('#panel').hidden = true; hush(15000);
  G.zoomToFit(reduced ? 0 : 1400, 110, n => lit.has(n.id));
}
function dim() { chosen = null; lit = null; paint(); $('#panel').hidden = true; hush(1500); }
$('#panel-x').onclick = dim;

// THE ONE DOOR for new notes, viewer side: birth, link, pulse, fly.
function addNote({node, links: fresh, related}) {
  if (nodes[node.id]) return;
  const from = nodes[related];
  const n = {...node, x: (from?.x || 0) + Math.random() - .5, y: (from?.y || 0) + Math.random() - .5, z: (from?.z || 0) + Math.random() - .5};
  nodes.push(n); fresh.forEach(l => { const c = {...l}; links.push(c); join(c); });
  settled = true;
  G.graphData({nodes, links}); count();
  const born = performance.now();
  const pulse = () => {
    const t = (performance.now() - born) / 2600;
    if (n.star) n.star.scale.setScalar(size(n) * (t < 1 ? 1.7 + 3.2 * Math.abs(Math.sin(t * Math.PI * 3)) * (1 - t) : 1.7));
    if (t < 1) requestAnimationFrame(pulse);
  };
  requestAnimationFrame(pulse);
  setTimeout(() => fly(n.id), 700);
}

const sleepers = new Set();                                        // stages that cover the galaxy put it to sleep
window.Galaxy = {
  fly, light, dim, addNote, nodes, links, G,
  sleep(who) { sleepers.add(who); G.pauseAnimation(); },
  wake(who) { if (sleepers.delete(who) && !sleepers.size) G.resumeAnimation(); },
  get asleep() { return sleepers.size > 0; }, get chosen() { return chosen; }, get lit() { return lit && [...lit]; }
};
dispatchEvent(new Event('galaxy-ready'));
