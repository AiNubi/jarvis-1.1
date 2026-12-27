// THE INTERFACES. Each is one row here: its colours are in skins.css; `menu` is where the menu stands, `form` how its entries look, `gauge` how the displays count.
// Every button, page and little window takes its look from the same few values, so whatever is added later fits in by itself.
(() => {
const {el, hint, open, add} = Menu.kit, body = document.body;
const SKINS = [
  {id: 'command', name: 'Command', about: 'A calm control room: thin cyan lines, square keys and corner marks.', menu: 'right', form: 'stack', gauge: 'bar', core: 'command', words: /\bcommand\b|\bcontrol room\b|\bblueprint\b/i},
  {id: 'ignition', name: 'Ignition', about: 'Orange plates with cut corners, a row of round dials below and the days across the top.', menu: 'foot', form: 'dial', gauge: 'ring', core: 'ignition', words: /\bignition\b|\borange\b|\bfire\b/i},
  {id: 'pulse', name: 'Pulse', about: 'Electric blue: ring keys with pointed tags, and a core that beats with his voice.', menu: 'left', form: 'tag', gauge: 'ring', core: 'pulse', words: /\bpulse\b|\belectric\b|\bblue\b/i},
  {id: 'neon', name: 'Neon', about: 'Glowing glass tubes in turquoise and red, like a sign at night.', menu: 'left', form: 'tile', gauge: 'ring', core: 'neon', words: /\bneon\b/i},
  {id: 'stealth', name: 'Stealth', about: 'Black and red, sharp edges. Everything looks like a cockpit in combat.', menu: 'right', form: 'tile', gauge: 'bar', core: 'stealth', words: /\bstealth\b|\bred\b|\bcombat\b/i},
  {id: 'ghost', name: 'Ghost', about: 'A green terminal with scan lines and keys in brackets.', menu: 'left', form: 'line', gauge: 'bar', core: 'ghost', words: /\bghost\b|\bgreen\b|\bterminal\b|\bmatrix\b/i},
  {id: 'aurora', name: 'Aurora', about: 'Violet and pink glass with soft round keys and northern light.', menu: 'left', form: 'tile', gauge: 'ring', core: 'aurora', words: /\baurora\b|\bviolet\b|\bpurple\b|\bpink\b/i},
  {id: 'titan', name: 'Titan', about: 'Gold on black with scooped corners and dials, like a fine instrument.', menu: 'foot', form: 'dial', gauge: 'ring', core: 'titan', words: /\btitan\b|\bgold(?:en)?\b/i},
  {id: 'original', name: 'Original', about: 'The way Jarvis 1.0 looks, with its coloured 3D icons.', menu: 'left', form: 'tile', gauge: '', core: 'core', words: /\boriginal\b|\bclassic\b|\bfirst\b|\bold\b|\bone point (?:o|zero)\b/i},
];
const keep = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch {} return null; };
if (!keep('jarvis-interface')) { keep('jarvis-interface', SKINS[0].id); keep('jarvis-hologram', SKINS[0].core); }
let skin = SKINS.find(s => s.id === keep('jarvis-interface')) || SKINS[0], shown = keep('jarvis-displays') !== 'off';

// ---- WHERE THINGS STAND ---- over a film, and in a small window, every interface uses the plain place on the left
const nav = $('#menu');
function place() {
  const plain = !!$('#stages').firstElementChild || innerWidth < 1180, now = {skin: skin.id, menu: plain ? 'left' : skin.menu, form: plain && !/line|tile/.test(skin.form) ? 'tile' : skin.form, gauge: skin.gauge};
  for (const [k, v] of Object.entries(now)) if (body.dataset[k] !== v) body.dataset[k] = v;
  body.classList.toggle('hudded', shown && skin.id !== 'original' && innerWidth >= 1360 && innerHeight >= 640 && !plain && !body.classList.contains('clean'));
  const foot = now.menu === 'foot' && body.classList.contains('menu') && !body.classList.contains('clean') ? nav.offsetHeight + 10 : 0; body.style.setProperty('--foot', foot + 'px');
}
function choose(id, quiet) {
  const s = SKINS.find(s => s.id === id); if (!s) return null; skin = s; keep('jarvis-interface', s.id); place(); colours(); build();
  if (!quiet) window.Hologram?.choose(s.core); dispatchEvent(new CustomEvent('jarvis-interface', {detail: s})); return s;
}
// the round J button, the recording bar and the puzzle are drawn elsewhere: they are told the colours
function colours() {
  const c = getComputedStyle(body), of = n => c.getPropertyValue(n).trim(), set = skin.id === 'original' ? {} : {main: of('--c1'), second: of('--c2'), hot: of('--hot'), back: of('--deep'), ink: of('--ink')};
  keep('jarvis-colours', JSON.stringify(set)); if (APP) post('/window/skin', set);
}

// ---- THE DISPLAYS ---- the time, the PC, his voice, what was said, what comes next: all of it real
const hud = el('div', {id: 'hud'}), days = el('div', {id: 'days', className: 'hud'}); hud.setAttribute('aria-hidden', 'true'); days.setAttribute('aria-hidden', 'true'); body.append(hud, days);
let parts = {}, log = [], timer = 0;
const two = n => String(n).padStart(2, '0'), long = s => s >= 86400 ? `${Math.floor(s / 86400)}d ${Math.floor(s % 86400 / 3600)}h` : `${Math.floor(s / 3600)}h ${two(Math.floor(s % 3600 / 60))}m`;
const card = (name, title, ...kids) => el('section', {className: 'hud hud-' + name}, el('h4', {textContent: title}), ...kids);
function gauge(name) {
  const value = el('b', {textContent: '\u2013'}), small = el('small'), box = el('div', {className: 'gauge'});
  if (skin.gauge === 'bar') { const fill = el('i'); box.append(el('span', {textContent: name}), value, el('div', {className: 'rail'}, fill), small); return {box, set(p, text) { value.textContent = p + '%'; fill.style.width = p + '%'; small.textContent = text; box.classList.toggle('high', p >= 90); }}; }
  const R = 2 * Math.PI * 40, ring = el('div', {className: 'ring'}); ring.innerHTML = '<svg viewBox="0 0 100 100"><circle class="back" cx="50" cy="50" r="40"/><circle class="tick" cx="50" cy="50" r="47"/><circle class="fill" cx="50" cy="50" r="40" transform="rotate(-90 50 50)"/><circle class="thin" cx="50" cy="50" r="31"/></svg>';
  const fill = ring.querySelector('.fill'); fill.style.strokeDasharray = `0 ${R}`; ring.append(value); box.append(ring, el('span', {textContent: name}), small);
  return {box, set(p, text) { value.textContent = p; fill.style.strokeDasharray = `${R * p / 100} ${R}`; small.textContent = text; box.classList.toggle('high', p >= 90); }};
}
function build() {
  parts = {time: el('b', {className: 'time'}), sec: el('span', {className: 'sec'}), date: el('div', {className: 'date'}), cpu: gauge('Processor'), memory: gauge('Memory'), disk: gauge('Disk'), line: el('p'), next: el('p', {className: 'next'}), log: el('ol'), wave: el('canvas', {width: 520, height: 84})};
  hud.replaceChildren(card('clock', 'Local time', el('div', {className: 'now'}, parts.time, parts.sec), parts.date), card('pc', 'This PC', el('div', {className: 'gauges'}, parts.cpu.box, parts.memory.box, parts.disk.box), parts.line), card('voice', 'Voice', parts.wave), card('next', 'Coming up', parts.next), card('log', 'Activity', parts.log));
  days.replaceChildren(); parts.day = 0; tell_(); tick(); ask_();
}
function tick() {
  const d = new Date(); if (!parts.time) return;
  const [h, half] = d.toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}).split(/\s/); parts.time.textContent = h; parts.sec.textContent = `${two(d.getSeconds())} ${half || ''}`; parts.date.textContent = d.toLocaleDateString([], {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'});
  if (parts.day !== d.getDate()) { parts.day = d.getDate(); days.replaceChildren(...Array.from({length: new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()}, (_, i) => el('span', {textContent: two(i + 1), className: i + 1 === parts.day ? 'today' : ''}))); }
}
async function ask_() {
  if (!body.classList.contains('hudded') || document.hidden) return; const [v, r] = await Promise.all([get('/vitals/now'), get('/remind/list')]);
  if (v && !v.error) { parts.cpu.set(v.cpu, v.cpu > 80 ? 'working hard' : v.cpu > 30 ? 'busy' : 'calm'); parts.memory.set(v.memory, `${v.memory_gb} of ${v.memory_all} GB`); parts.disk.set(v.disk, `${v.disk_free} GB free`); parts.line.textContent = `On for ${long(v.up)}${v.battery === null ? '' : `, battery ${v.battery}%${v.plugged ? ', charging' : ''}`}, ${navigator.onLine ? 'internet connected' : 'no internet'}`; }
  const next = r?.items?.[0]; parts.next.textContent = next ? `${(next.what || 'A timer').replace(/\.$/, '')}, ${new Date(next.at * 1000).toLocaleString([], {weekday: 'short', hour: 'numeric', minute: '2-digit'})}` : 'No reminders.';
}
function tell_() { parts.log?.replaceChildren(...log.map(([at, text]) => el('li', {}, el('time', {textContent: at}), el('span', {textContent: text})))); }
function note(text) { text = text.replace(/\s+/g, ' ').trim(); if (!text || log[0]?.[1] === text) return; const d = new Date(); log.unshift([`${two(d.getHours())}:${two(d.getMinutes())}`, text.length > 90 ? text.slice(0, 88) + '\u2026' : text]); log.length = Math.min(log.length, 6); tell_(); }
let settle = 0; new MutationObserver(() => { clearTimeout(settle); settle = setTimeout(() => note($('#answer').textContent), 900); }).observe($('#answer'), {childList: true, characterData: true, subtree: true});
let bars = new Array(52).fill(0), quiet = 0;
setInterval(() => {                                                 // his voice, as it is spoken
  const c = parts.wave; if (!c || !body.classList.contains('hudded') || document.hidden) return; const v = window.Hologram?.state.level || 0; bars.push(v * (.55 + Math.random() * .45)); bars.shift(); if (v < .01 && ++quiet > 60) return; if (v >= .01) quiet = 0;
  const g = c.getContext('2d'), s = getComputedStyle(body); g.clearRect(0, 0, 520, 84); bars.forEach((b, i) => { const h = 3 + b * 76; g.fillStyle = s.getPropertyValue(b > .55 ? '--c2' : '--c1'); g.globalAlpha = .35 + .65 * Math.min(1, b * 2 + i / 90); g.fillRect(i * 10, 42 - h / 2, 6, h); });
}, 60);

// ---- THE PAGE ---- each card is a small working piece of that interface, made with its own values
add('looks', 'Interfaces', '<path d="M3 5h18v12H3zM8 21h8M12 17v4"/><circle cx="12" cy="11" r="3"/>', () => {
  const say = el('p', {className: 'hint', textContent: 'Click one and I change into it at once. Everything I can do stays the same.'}); say.setAttribute('role', 'status');
  const cards = SKINS.map(s => { const mini = el('span', {className: 'mini'}, el('i', {className: 'orb'}), el('span', {className: 'minis'}, el('i', {className: 'key on'}), el('i', {className: 'key'}), el('i', {className: 'key'}))); mini.dataset.skin = s.id; mini.setAttribute('aria-hidden', 'true');
    const b = el('button', {type: 'button', onclick: () => { choose(s.id); say.textContent = `This is ${s.name}. I will remember it.`; }}, mini, el('b', {textContent: s.name}), el('small', {textContent: s.about})); b.dataset.look = s.id; return b; });
  const mark = () => cards.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.look === skin.id))), box = el('input', {type: 'checkbox', checked: shown, onchange: () => displays(box.checked)}); mark(); addEventListener('jarvis-interface', mark);
  return {leave: () => removeEventListener('jarvis-interface', mark), draw: [say, el('div', {className: 'samples looks'}, ...cards), el('label', {className: 'tick'}, box, el('span', {textContent: 'Show the displays (time, PC, voice, reminders, activity)'})), hint('Or say \u201cnext interface\u201d, \u201cswitch to the neon interface\u201d or \u201chide the displays\u201d.')]};
});
function displays(on) { shown = on; keep('jarvis-displays', on ? 'on' : 'off'); place(); if (on) ask_(); }

// ---- THE WORDS ----
const R = s => new RegExp('^\\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|would you|will you)[\\s,]+)*(?:' + s + ')(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', 'i'), LOOK = '(?:interface|look|theme|skin|style)';
route('next interface', R(`(?:(?:show me |give me |use |switch to |change to |try )?(?:the |a )?(?:next|another|different|new)|(?:change|switch) (?:the|your)) ${LOOK}`), async () => { const s = choose(SKINS[(SKINS.indexOf(skin) + 1) % SKINS.length].id); await tell(`${s.name}, sir.`); });
route('interfaces', R(`(?:(?:show me|show|open|see|choose|pick|select)\\s+)?(?:the |your |my |all (?:the |your )?)?(?:interfaces|themes|skins|(?:interface|theme|look)s? (?:page|menu|choices|samples))`), async () => { if ($('#stages').firstElementChild) return false; await open('looks'); });
route('interface', R(`(?:use|show me|try|pick|choose|select|become|turn into|switch to|change to|go (?:back )?to|(?:switch|change|set|turn) (?:the |your )?${LOOK} (?:to|into))\\s+(.+?)`), async (m, text) => {
  if (!new RegExp(`\\b${LOOK}\\b`, 'i').test(text)) return false; const what = m[1].replace(new RegExp(`\\b(?:the|a|an|your|${LOOK.slice(3, -1)})\\b`, 'gi'), ' ').trim(), s = what.split(/\s+/).length <= 3 && SKINS.find(s => s.words.test(what)); if (!s) return false; choose(s.id); await tell(`${s.name}, sir.`);
});
route('displays', R('(show|hide|open|close|turn on|turn off|bring back|remove)(?: me)? (?:the |your |my |all (?:the |your )?)?(?:displays?|side displays?|gauges|read ?outs|widgets)'), m => { cut(); displays(/show|open|on|bring/i.test(m[1])); });

new MutationObserver(place).observe(body, {attributes: true, attributeFilter: ['class']}); new MutationObserver(place).observe($('#stages'), {childList: true}); new ResizeObserver(place).observe(nav); addEventListener('resize', place);
place(); build(); setInterval(tick, 1000); setInterval(ask_, 2500); setTimeout(colours, 0);
window.Skins = {choose, displays, list: SKINS.map(({id, name, core}) => ({id, name, core})), get chosen() { return skin.id; }, get displays_() { return shown; }};
})();
