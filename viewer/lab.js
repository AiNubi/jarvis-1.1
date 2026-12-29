// THE SIMULATION LAB, page side. Code a model wrote runs only in the sealed iframe; everything it says is shown as text.
(() => {
const HOLD_MS = 2000, PULLING_UP = 'Pulling it up now, sir.';      // a saved one appears two seconds after you asked
const READY_MS = 15000, STATUS_MS = 12000, THUMB_MS = 4000;

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
let stage = null, sim = null, frame = null, controls = [], values = {}, paused = false, view = null;
let keep = null, intro = '', readyAt = 0, fixing = false, watchdog = 0, thumbTimer = 0, reveal = null;
let job = null, film = null, shot = null, titles = [];
const ui = {};

// ---- THE GATE ------------------------------------------------------------------------------
const NATURE = '(?:own )?(?:solar system|galaxy|sun|moon|planet|earth|world|universe|atmosphere|oceans?|sky|climate|hearts?|brains?|eyes?|ears?|lungs?|body|bodies|blood|bones?|muscles?|skin|cells?|dna|immune system|nerves?)\\b';
const MINE = new RegExp(`\\b(?:my|our)\\s+(?!${NATURE})\\w+`, 'i');
function gate(text) {
  if (/\bhow (?:to|many|much)\b/i.test(text) || MINE.test(text)) return false;
  return /\bsimulat(?:e|es|ed|ing|ions?|or)\b/i.test(text) ||
    /^\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|would you)[\s,]+)*(?:show|teach) (?:me|us)\s+(?:(?:please|again|exactly|just)\s+)*(?:how|why|what happens (?:when|if))\b/i.test(text);
}
const NOT_FILMS = /\b(?:web ?sites?|web ?pages?|landing|page|intro|outro|ads?|advert\w*|commercial|trailer|logo|brand|presentation|slides?|reel|channel|youtube|music|email)\b/i;
function filmGate(text) {                                          // "show me a cinematic black hole"
  if (!/\bcinematic\b/i.test(text) || NOT_FILMS.test(text) || MINE.test(text)) return null;
  if (!/^\W*(?:(?:now|please|jarvis|can you|could you)[\s,]+)*(?:show|make|give|create|film|shoot|render|do|a cinematic|cinematic)\b/i.test(text)) return null;
  const vertical = /\bvertical\b/i.test(text);
  const subject = text.replace(/^\W*(?:(?:now|please|jarvis|can you|could you)[\s,]+)*(?:show|make|give|create|film|shoot|render|do)?\s*(?:me|us)?\b/i, '')
    .replace(/\b(?:vertical|cinematic)\b/gi, ' ').replace(/\b(?:shot|film|video|clip|version|view) of\b/i, ' ').replace(/^\s*(?:,|and|an?|the|\s)+/i, '').replace(/[.?!]+$/, '').replace(/\s+/g, ' ').trim();
  return {vertical, subject: /^(?:it|this|that|one|shot|film|video|version)?$/i.test(subject) ? '' : subject};
}

// ---- names on the shelf, checked from anywhere --------------------------------------------
const FILLER = new Set('a an the me my us you your i we it its this that these those one ones please jarvis sir show pull up open bring load put on see simulation simulations saved again back go of to in at by for with and or how why what when does do is are happens some just now lab'.split(' '));
const SAME = {sun: 'star', galaxies: 'galaxy', bends: 'bend', bending: 'bend', orbiting: 'orbit', forming: 'form', forms: 'form', colliding: 'collide', collision: 'collide'};
function keywords(t) {
  const out = new Set();
  for (let w of String(t).toLowerCase().match(/[a-z0-9]+/g) || []) {
    if (FILLER.has(w)) continue;
    w = SAME[w] || w;
    if (w.length > 3 && w.endsWith('ies')) w = w.slice(0, -3) + 'y'; else if (w.length > 3 && /[^sui]s$/.test(w)) w = w.slice(0, -1);
    out.add(SAME[w] || w);
  }
  return out;
}
const VERB = /^\W*(?:(?:now|please|jarvis|can you|could you)[\s,]+)*(?:pull up|bring up|bring back|open(?: up)?|load|show me|put on)\s+(.+?)\W*$/i;
function named(text, list = titles) {                              // -> the saved simulation the words name, or null
  if (/\bmy\b/i.test(text)) return null;
  const m = VERB.exec(text), rest = m ? m[1] : text, said = keywords(rest);
  if (!said.size) return null;
  const alone = m && said.size === 1 && /\b(?:one|again|simulation)\b/i.test(rest);   // "the tornado one"
  let best = null, tie = false;
  for (const s of list) {
    const title = keywords(s.title), all = new Set([...title, ...keywords(s.q)]);
    const hit = [...said].filter(w => all.has(w)).length;
    const exact = title.size === said.size && [...title].every(w => said.has(w));
    if (!(exact && (m || said.size > 1)) && !(m && hit >= 2 && hit / said.size >= .6) && !(alone && hit === 1)) continue;
    const score = (exact ? 2 : 0) + hit / said.size + [...said].filter(w => title.has(w)).length / 10;
    if (best && score === best.score) tie = true;
    if (!best || score > best.score) { best = {score, sim: s}; tie = false; }
  }
  return best && {sim: best.sim, sure: !tie};
}
async function refresh() { const r = await get('/sim/shelf'); if (r) titles = r.sims; return titles; }
refresh();

// ---- THE STAGE ----------------------------------------------------------------------------
function build() {
  if (stage) return;
  window.Bench?.close();
  stage = el('section', 'stage'); stage.id = 'lab';
  ui.room = el('div'); ui.head = el('div', 'head'); ui.title = el('h1'); ui.caption = el('p'); ui.model = el('span', 'chip');
  ui.head.append(ui.title, ui.caption, ui.model);
  ui.side = el('div', 'side'); ui.controls = el('div'); ui.reads = el('div', 'reads'); ui.side.append(ui.controls, ui.reads); ui.side.hidden = true;
  ui.tries = el('div', 'tries'); ui.close = el('button', 'close', 'Close'); ui.close.onclick = close;
  ui.busy = el('div', 'busy'); ui.busy.hidden = true;
  stage.append(ui.room, ui.head, ui.side, ui.tries, ui.busy, ui.close);
  $('#stages').append(stage); $('#panel').hidden = true;
  window.Galaxy?.sleep('lab');
}
function clearRoom() {                                             // take down whatever is on the stage, keep the stage
  clearTimeout(watchdog); clearTimeout(thumbTimer); clearInterval(ui.barTimer); clearTimeout(reveal);
  frame?.remove(); frame = null; sim = null; controls = []; values = {}; paused = false; view = null; keep = null; intro = ''; fixing = false; readyAt = 0;
  ui.cover?.remove(); ui.cover = null; ui.work?.remove(); ui.work = null; ui.shelf?.remove(); ui.shelf = null;
  hideFilm();
  if (!stage) return;
  ui.title.textContent = ui.caption.textContent = ''; ui.model.hidden = true; ui.controls.replaceChildren(); ui.reads.replaceChildren(); ui.side.hidden = true; ui.tries.replaceChildren();
}
function close() {
  if (!stage) return;
  stopBuild(); clearRoom(); stage.remove(); stage = null; ui.card = null;
  window.Galaxy?.wake('lab');
}
function name(text, model) { ui.title.textContent = text || ''; ui.model.textContent = model || ''; ui.model.hidden = !model; }

function loadWindow() {
  const f = el('iframe');
  f.setAttribute('sandbox', 'allow-scripts allow-pointer-lock'); f.title = 'Simulation'; f.referrerPolicy = 'no-referrer';
  f.src = `/sim/w/${sim.id}?v=${sim.v}${window.Gentle ? '&gentle=1' : ''}`;
  const old = frame; frame = f; ui.room.append(f); old?.remove();
  readyAt = 0; fixing = false; clearTimeout(watchdog); clearTimeout(thumbTimer);
  let waited = 0;                                                  // a hidden tab draws no frames, so its time does not count
  const tick = () => {
    if (frame !== f || readyAt || fixing) return;
    if (!document.hidden) waited += 500;
    waited >= READY_MS ? mend('The simulation never called SIM.ready() within 15 seconds.', null) : watchdog = setTimeout(tick, 500);
  };
  watchdog = setTimeout(tick, 500);
}
// THE ONE WAY a simulation gets onto the stage.
function openLab(s, line = '') {
  build(); clearRoom(); sim = s; intro = line;
  name(s.title, s.model); chip(s.model); tries(s.tries); loadWindow();
}
function tries(list) {
  ui.tries.replaceChildren(...(list || []).slice(0, 4).map(t => { const b = el('button', '', t); b.onclick = () => ask(t); return b; }));
}
// THE ONE WAY a saved simulation is opened: he says the line, the stage says LOADING, and it waits for you to finish talking.
function adopt(s, askedAt) {
  tell(PULLING_UP); openLab(s);
  const c = ui.cover = el('div', 'work'), bar = el('div', 'loadbar'), fill = el('i');
  bar.append(fill); c.append(el('div', 'meta', 'LOADING'), el('h1', '', s.title), bar); stage.insertBefore(c, ui.head);
  ui.head.style.visibility = ui.tries.style.visibility = ui.side.style.visibility = 'hidden';
  const step = () => {
    if (ui.cover !== c) return;
    const t = (performance.now() - askedAt) / HOLD_MS;
    fill.style.width = Math.min(t * 100, readyAt ? 100 : 92) + '%';
    if (t >= 1 && (readyAt || t > 8)) { c.remove(); ui.cover = null; showHead(); } else reveal = setTimeout(step, 50);
  };
  step(); refresh();
}
function showHead() { ui.head.style.visibility = ui.tries.style.visibility = ui.side.style.visibility = ''; }

// ---- THE BRIDGE ---------------------------------------------------------------------------
const cmd = m => frame?.contentWindow?.postMessage({type: 'jarvis-sim-cmd', ...m}, '*');   // a sealed window has no origin to name
addEventListener('message', e => {
  if (!frame || e.source !== frame.contentWindow || e.origin !== 'null' || e.data?.type !== 'jarvis-sim') return;
  const m = e.data;
  if (m.ev === 'controls' && Array.isArray(m.controls)) {
    controls = m.controls.slice(0, 40); values = {};
    for (const c of controls) if (c.kind !== 'action') values[c.name] = c.value;
    if (keep) {                                                    // a change never resets what you had dialled in
      const back = {};
      for (const n of Object.keys(keep.values)) if (n in values) { back[n] = keep.values[n]; delete keep.values[n]; }
      if (Object.keys(back).length) { Object.assign(values, back); cmd({cmd: 'set', values: back}); }
    }
    drawControls();
  } else if (m.ev === 'readouts' && Array.isArray(m.readouts)) {
    ui.reads.replaceChildren(...m.readouts.slice(0, 12).map(r => { const d = el('div'); d.append(el('span', '', String(r.label)), el('b', '', String(r.value))); return d; }));
    ui.side.hidden = false;
  } else if (m.ev === 'caption') ui.caption.textContent = String(m.text);
  else if (m.ev === 'paused') { paused = !!m.on; }
  else if (m.ev === 'view') view = {x: +m.x || 0, y: +m.y || 0};
  else if (m.ev === 'ready' && !readyAt) {
    readyAt = performance.now(); clearTimeout(watchdog);
    if (keep) { if (keep.view) cmd({cmd: 'view', ...keep.view}); if (keep.paused) cmd({cmd: 'pause', on: true}); keep = null; }
    if (intro) { const line = intro; intro = ''; quiet().then(() => tell(line)); }
    const id = sim.id, f = frame; thumbTimer = setTimeout(() => { if (frame === f && sim?.id === id) cmd({cmd: 'thumb'}); }, THUMB_MS);
  } else if (m.ev === 'thumb') post('/sim/thumb', {id: sim.id, data: String(m.data)});
  else if (m.ev === 'error') mend(String(m.message), Number.isInteger(m.line) ? m.line : null);
});
const nice = (v, c) => { const d = (String(c.step).split('.')[1] || '').length; return (+v).toFixed(Math.min(d, 4)) + (c.unit ? ' ' + c.unit : ''); };
function drawControls() {
  if (ui.controls.contains(document.activeElement) && ui.controls.dataset.shape === JSON.stringify(controls.map(c => [c.name, c.kind]))) {
    for (const c of controls) ui.controls.querySelectorAll('[data-name]').forEach(n => { if (n.dataset.name === c.name) n.refresh?.(values[c.name]); });
    return;                                                        // do not pull a slider out from under your hand
  }
  ui.controls.dataset.shape = JSON.stringify(controls.map(c => [c.name, c.kind]));
  ui.controls.replaceChildren(...controls.map(c => {
    const d = el('div', 'ctl'); d.dataset.name = c.name;
    const set = v => { values[c.name] = v; cmd({cmd: 'set', values: {[c.name]: v}}); };
    if (c.kind === 'action') { const b = el('button', '', c.label); b.onclick = () => cmd({cmd: 'press', action: c.name}); d.append(b); return d; }
    const lab = el('label', '', String(c.label)), out = el('output'); lab.append(out); d.append(lab);
    if (c.kind === 'slider') {
      const i = el('input'); i.type = 'range'; i.min = c.min; i.max = c.max; i.step = c.step; i.setAttribute('aria-label', c.label);
      d.refresh = v => { if (document.activeElement !== i || !i.matches(':active')) i.value = v; out.textContent = nice(v, c); };
      i.oninput = () => { out.textContent = nice(i.value, c); set(+i.value); }; d.append(i);
    } else {
      const opts = c.kind === 'toggle' ? [true, false] : c.options, row = el('div', 'opts');
      const bs = opts.map(o => { const b = el('button', '', o === true ? 'On' : o === false ? 'Off' : String(o)); b.onclick = () => { set(o); d.refresh(o); }; row.append(b); return b; });
      d.refresh = v => bs.forEach((b, k) => b.setAttribute('aria-pressed', String(String(opts[k]) === String(v)))); d.append(row);
    }
    d.refresh(values[c.name]); return d;
  }));
  ui.side.hidden = !controls.length;
}
function remember() { keep = {values: {...values}, view, paused}; }

async function mend(error, line) {                                 // it repairs itself, twice at most
  if (fixing || !sim) return;
  fixing = true; clearTimeout(watchdog); clearTimeout(thumbTimer);
  const mine = frame, stopBusy = busy('Mending it');
  const r = await post('/sim/fix', {id: sim.id, error, line});
  stopBusy();
  if (frame !== mine) return;
  if (!r.ok) { intro = ''; tell(r.say); return; }                  // fixing stays true: no more attempts on this window
  if (!keep) remember();
  sim = r.sim; name(sim.title, sim.model); chip(sim.model); loadWindow();
}
let busyJob = 0;
function busy(what) {
  const mine = ++busyJob, t0 = performance.now(), paint = () => { if (stage && busyJob === mine) { ui.busy.textContent = `${what} · ${Math.round((performance.now() - t0) / 1000)} s`; ui.busy.hidden = performance.now() - t0 < 1200; } };
  const t = setInterval(paint, 250);
  return () => { clearInterval(t); if (stage && busyJob === mine) ui.busy.hidden = true; };
}

// ---- THE WAIT SHOWS THE REAL WORK ---------------------------------------------------------
function stopBuild() { if (job) { post('/sim/stop', {job: job.id}); job = null; } }
async function watchBuild(id, q, mine) {
  const alone = !frame;
  job = {id}; const me = job;
  build(); clearRoom(); showHead(); refresh();
  const w = ui.work = el('div', 'work'), title = el('h1', '', 'Working it out'), steps = el('div', 'steps'), code = el('pre'), meta = el('div', 'meta');
  w.append(title, steps, code, meta); stage.insertBefore(w, ui.head);
  tell('Give me a moment, sir. I shall build it.');
  let lastSaid = performance.now(), lastStep = -2, misses = 0;
  while (job === me) {
    await new Promise(r => setTimeout(r, 400));
    const s = await get('/sim/job?id=' + id);
    if (job !== me) return;
    if (!s) { if (++misses < 10) continue; job = null; close(); return tell('I have lost the build, sir. Is my server still running?'); }
    misses = 0;
    title.textContent = s.title || 'Working it out'; name('', s.model);
    steps.replaceChildren(...s.steps.map((t, i) => el('span', i === s.step ? 'now' : i < s.step ? 'past' : '', t)));
    code.textContent = s.tail.join('\n'); meta.textContent = `${s.lines} lines · ${Math.floor(s.secs / 60)}:${String(Math.floor(s.secs % 60)).padStart(2, '0')}`;
    if (s.status === 'running') {
      if (performance.now() - lastSaid > STATUS_MS && !Mouth.talking && !Ears.busy()) {
        lastSaid = performance.now();
        const part = s.steps[s.step];
        tell(!part ? 'Still working out the physics, sir.' : s.step !== lastStep ? `Now writing the ${part.toLowerCase()}.` : `Still on the ${part.toLowerCase()}, ${s.lines} lines in.`);
        lastStep = s.step;
      }
      continue;
    }
    job = null;
    if (s.status === 'done') { cut(); refresh(); return openLab(s.sim, s.say); }
    close();
    if (s.status === 'pass') return mine === turn ? brain(q, mine) : undefined;
    if (s.status === 'error') tell(s.say); else show(s.say);
    return;
  }
}

// ---- ONE CALL PER SENTENCE ----------------------------------------------------------------
async function act(r, q, askedAt, mine) {                          // what the server decided, done
  if (r.model) chip(r.model);
  switch (r.kind) {
    case 'open': adopt(r.sim, askedAt); return true;
    case 'job': watchBuild(r.job, q, mine); return true;
    case 'set': cmd({cmd: 'set', values: r.values}); await tell(r.say); return true;
    case 'press': cmd({cmd: 'press', action: r.action}); await tell(r.say); return true;
    case 'pause': cmd({cmd: 'pause', on: r.paused}); await tell(r.say); return true;
    case 'changed':
      if (sim?.id === r.sim.id) { remember(); sim = r.sim; name(sim.title, sim.model); tries(sim.tries); loadWindow(); }
      await tell(r.say); return true;
    case 'shot': return startShot(r.subject, r.vertical);
    case 'close': close(); await tell(r.say); return true;
    case 'brain': return false;
    default: await tell(r.say || 'Something went wrong on my side, sir.'); return true;
  }
}
async function take(text, mine) {                                  // called by ask(), after the voice routes
  const askedAt = performance.now();
  const movie = filmGate(text);
  if (movie && (movie.subject || sim)) return startShot(movie.subject || sim.title, movie.vertical, !movie.subject);
  const hit = named(text);
  if (hit?.sure && hit.sim.id !== sim?.id && !/\b(?:rebuild|from scratch|new version|brand[- ]new)\b/i.test(text)) return act(await post('/sim/open', {id: hit.sim.id}), text, askedAt, mine);
  if (!sim && !gate(text) && !hit) return false;
  const done = stage ? busy('Working on it') : () => {};
  const r = await post('/sim/ask', {q: text, session: SESSION, id: sim?.id, controls: controls.map(c => c.kind === 'action' ? c : {...c, value: values[c.name]}), paused});
  done();
  if (mine !== turn) { if (r.kind === 'job') post('/sim/stop', {job: r.job}); return true; }
  return act(r, text, askedAt, mine);
}

// ---- THE CAMERA ---------------------------------------------------------------------------
const quiet = async () => { while (Mouth.talking || Ears.busy()) await new Promise(r => setTimeout(r, 150)); };
function card(steps, step, title, still) {
  if (!stage) return;
  let box;
  if (sim) { if (!ui.card) { ui.card = el('div', 'shotcard'); stage.insertBefore(ui.card, ui.close); } box = ui.card; }
  else { if (!ui.work) { ui.work = el('div', 'work'); stage.insertBefore(ui.work, ui.head); } box = ui.work; }
  const row = el('div', 'steps'); row.append(...steps.map((t, i) => el('span', i === step ? 'now' : i < step ? 'past' : '', t)));
  const kids = [el(sim ? 'b' : 'h1', '', title), row];
  if (still) { const i = el('img'); i.src = still; i.alt = 'The first frame'; kids.push(i); }
  if (box.dataset.key !== title + step + still) { box.dataset.key = title + step + still; box.replaceChildren(...kids); }
}
function dropCard() { ui.card?.remove(); ui.card = null; if (shot === null && !job) { ui.work?.remove(); ui.work = null; } }
async function startShot(subject, vertical = false, asItStands = !!sim, link = '', studio = '') {
  const context = asItStands && sim ? `${sim.title}. Control values now: ${JSON.stringify(values)}` : '';
  const r = await post('/sim/shot', {subject, vertical, context, link, studio});
  if (r.kind === 'film') { build(); playFilm(r.film); return true; }
  if (r.kind !== 'shotjob') { await tell(r.say); return true; }
  stopBuild(); build(); if (!sim) clearRoom();
  shot = r.job; watchShot(r.job); await tell(link ? 'I shall study it first, sir.' : 'Setting up the shot, sir.');
  return true;
}
async function watchShot(id) {
  let noted = false, misses = 0;
  while (shot === id) {
    const s = await get('/sim/shotjob?id=' + id);
    if (!s) { if (++misses < 10) { await new Promise(r => setTimeout(r, 1000)); continue; } shot = null; dropCard(); return tell('I have lost the shot, sir. Is my server still running?'); }
    misses = 0;
    if (s.status === 'running') {
      card(s.steps, s.step, s.title, s.still ? '/sim/still/' + id : '');
      if (s.note && !noted) { noted = true; quiet().then(() => tell(s.note)); }
      await new Promise(r => setTimeout(r, 1000)); continue;
    }
    shot = null; dropCard();
    if (s.status === 'done') { await quiet(); return stage ? playFilm(s.film) : tell(`Your film is ready, sir. Say: play the ${s.film.title} shot.`); }
    if (stage && !sim && !film && !job) close();
    return s.status === 'error' ? tell(s.say) : undefined;         // a cancel has already been answered
  }
}
function playFilm(rec) {
  hideFilm(); film = rec;
  const v = ui.film = el('video', 'film'); v.loop = true; v.muted = true; v.playsInline = true; v.autoplay = true; v.src = '/sim/film/' + rec.id;
  stage.insertBefore(v, ui.head); ui.side.style.visibility = ui.tries.style.visibility = 'hidden'; name(rec.title, rec.model); ui.caption.textContent = '';
  if (sim) cmd({cmd: 'pause', on: true});
  v.play().catch(() => {}); quiet().then(() => { if (film === rec) tell(rec.say); });
}
function hideFilm() {
  if (!film) return false;
  ui.film.pause(); ui.film.remove(); ui.film = film = null;
  if (stage) { showHead(); if (sim) { name(sim.title, sim.model); cmd({cmd: 'pause', on: false}); } }
  return true;
}

// ---- THE SHELF ON SCREEN ------------------------------------------------------------------
async function openShelf() {
  await refresh(); stopBuild(); build(); clearRoom(); showHead(); name('Simulation lab');
  const g = ui.shelf = el('div', 'shelf');
  g.append(...titles.map(s => {
    const b = el('button'); let pic;
    if (s.pic) { pic = el('img'); pic.src = '/sim/pic?id=' + s.id; pic.alt = ''; } else pic = el('div', 'nopic');
    b.append(pic, el('b', '', s.title), el('small', '', s.model)); b.onclick = async () => { const t = performance.now(); act(await post('/sim/open', {id: s.id}), s.title, t); }; return b;
  }));
  if (!titles.length) g.append(el('p', '', 'Nothing here yet. Say: show me how a black hole bends light.'));
  stage.insertBefore(g, ui.head);
}

// ---- FAST WORDS: no model call --------------------------------------------------------------
const P = '^\\W*(?:(?:ok|okay|now|please|jarvis)[\\s,]+)*', Z = '(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', R = s => new RegExp(P + s + Z, 'i');
const freeze = on => { if (film) on ? ui.film.pause() : ui.film.play(); else if (sim) cmd({cmd: 'pause', on}); else return false; show(on ? 'Paused.' : 'Running.'); };
route('pause', R('pause(?: (?:it|that|this|the (?:simulation|film|video)))?'), () => freeze(true));
route('play', R('(?:play|resume|unpause|carry on|continue)(?: (?:it|the (?:simulation|film|video)))?'), () => freeze(false));
route('replay', R('play (?:it|that|the film) again'), () => { if (!film) return false; ui.film.currentTime = 0; ui.film.play(); });
route('close lab', R('(?:close|leave|exit)(?: (?:the|this))?(?: simulation)? ?(?:lab|simulation|film|it)'), () => { if (!stage) return false; close(); show(''); });
route('open lab', R('(?:open|show me)(?: up)? (?:the|my) (?:simulation )?(?:lab|simulations|shelf|simulation shelf)'), () => openShelf());
route('previous', R('(?:(?:go )?back to |open |show me |pull up |go to )?(?:the )?(?:previous (?:one|simulation)|one before(?: (?:that|this)(?: one)?)?|last simulation)'), async (m, text) => {
  if (!stage && !/simulation/i.test(text)) return false;
  const t = performance.now(); await act(await post('/sim/prev', {id: sim?.id}), text, t);
});
route('film it', R('(?:(?:make|turn) (?:it|this|that)(?: into)?(?: a)? (cinematic|film|movie|vertical)(?: (?:one|film|shot))?|film (?:it|this|that)|make(?: me)? a (vertical)(?: (?:one|film|shot|version)))'), async m => {
  const subject = film?.q || sim?.title;
  if (!subject) return false;
  await startShot(subject, /vertical/i.test(m[0]), !film);
});
route('back to simulation', R('(?:go )?back to the simulation'), () => film && sim ? void hideFilm() : false);
route('save film', R('(?:save|download|copy)(?: (?:it|that|this|the (?:film|shot|video)))?(?: to| in)?(?: my)?(?: downloads?)?(?: folder)?'), async () => film ? void await tell((await post('/sim/shot/save', {id: film.id})).say) : false);
route('play shot', R('(?:play|show me|open) (?:the |that )?(.+?) (?:shot|film|movie)(?: again)?'), async m => {
  const r = await post('/sim/shot/find', {q: m[1]});
  if (r.kind !== 'film') return false;
  build(); if (!sim) clearRoom(); playFilm(r.film);
});
route('cancel shot', R('(?:cancel|stop|forget) the (?:shot|film|render)'), async () => { const r = await post('/sim/shot/cancel'); if (r.ok) { shot = null; dropCard(); if (stage && !sim && !film && !job) close(); } await tell(r.say); });
STOPPERS.push(word => { if (!/stop/i.test(word) || !job) return; close(); });

window.openLab = openLab; window.adopt = adopt;
// "make one like this https://..." or a bare link: he watches it, then films something new in that spirit
function studyGate(text) {
  const m = /https?:\/\/[^\s<>"']+/i.exec(text); if (!m) return null;
  const wish = text.replace(m[0], ' ').replace(/\s+/g, ' ').trim();
  if (wish && !/\b(video|film|movie|clip|shot|study|watch|similar|recreate|ltx|wan|mini ?max|hailuo|higgsfield|like (?:this|that|it))\b/i.test(wish)) return null;
  return {link: m[0], wish, vertical: /\bvertical\b/i.test(wish)};
}
const studyLink = text => { const s = studyGate(text); return s ? startShot(s.wish, s.vertical, false, s.link) : false; };
const makeFilm = (text, vertical, studio) => {                     // the menu: words, a link, or both; the studio is chosen there
  const m = /https?:\/\/[^\s<>"']+/i.exec(text);
  return startShot(m ? text.replace(m[0], ' ').replace(/\s+/g, ' ').trim() : text, vertical, false, m ? m[0] : '', studio);
};
const showFilm = rec => { build(); if (!sim) clearRoom(); playFilm(rec); };
const follow = id => { stopBuild(); build(); if (!sim) clearRoom(); shot = id; watchShot(id); };      // a film started elsewhere, such as a story
window.Lab = {follow, makeFilm, showFilm, studyGate, studyLink, take, gate, filmGate, named, keywords, openLab, adopt, close, openShelf, refresh, cmd,
  get state() { return {open: !!stage, sim, controls, values, paused, view, ready: !!readyAt, fixing, building: !!job, film, shot, loading: !!ui.cover, titles}; }};
})();
