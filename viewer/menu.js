// THE MENU. Every entry does what a spoken sentence would do; the film studio and the brain can be picked here too.
(() => {
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const nav = $('#menu'), sheet = $('#sheet'), opener = $('#menu-open');
let state = null, page = '', studio = '', leave = null, paper = {topic: 'top', q: ''};
const ICONS = {
  films: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m10 9 5 3-5 3z"/>', library: '<path d="M4 5h6v6H4zM14 5h6v6h-6zM4 15h6v4H4zM14 15h6v4h-6z"/>',
  sims: '<circle cx="12" cy="12" r="2.5"/><ellipse cx="12" cy="12" rx="10" ry="4"/><ellipse cx="12" cy="12" rx="4" ry="10"/>', objects: '<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
  notes: '<path d="M6 3h9l4 4v14H6zM9 11h7M9 15h7"/>', hands: '<path d="m5 3 14 8-6 2-3 6z"/>', adult: '<circle cx="12" cy="12" r="9"/><path d="M8 9v6M12 10.5a1.5 1.5 0 1 1 3 0c0 1-3 2-3 4.500h3"/>',
  news: '<path d="M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-2 2M7 9h7M7 12.5h7M7 16h4"/>', phone: '<path d="M6 3h3l2 5-2.500 1.500a11 11 0 0 0 6 6L16 13l5 2v3a3 3 0 0 1-3 3A15 15 0 0 1 3 6a3 3 0 0 1 3-3z"/>',
  texts: '<path d="M4 5h16v11H11l-5 4v-4H4zM8 9h8M8 12h5"/>',
  settings: '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>'};
const PAGES = {news: 'News', phone: 'Phone calls', texts: 'Text messages', films: 'Make a film', library: 'My films', sims: 'Simulations', objects: '3D objects', notes: 'Notes', hands: 'Take over', adult: 'Adult mode', settings: 'Settings'};

// The entries stand in groups. An entry nobody has placed goes to the last one.
const GROUPS = {Today: ['briefing', 'news', 'reminders', 'trip', 'phone', 'texts'], Create: ['films', 'library', 'story', 'sound', 'objects', 'sims'], 'Watch and record': ['fun', 'web', 'youtube', 'record'], 'Your things': ['notes', 'memory', 'finder', 'hands'], Jarvis: ['looks', 'hologram', 'hearing', 'health', 'adult', 'settings']};
const shelf = Object.fromEntries(Object.keys(GROUPS).map(name => { const tiles = el('div', {className: 'tiles'}), g = el('div', {className: 'group'}, el('h3', {textContent: name}), tiles); g.setAttribute('role', 'group'); g.setAttribute('aria-label', name); nav.append(g); return [name, tiles]; }));
function button(id, label, icon) {
  const b = el('button', {type: 'button', onclick: () => page === id ? shut() : open(id)});
  b.dataset.page = id;
  b.innerHTML = `<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${icon}</svg>`;
  b.append(el('span', {textContent: label})); 
  const [name, ids] = Object.entries(GROUPS).find(([, list]) => list.includes(id)) || ['Jarvis', GROUPS.Jarvis], place = x => { const i = ids.indexOf(x.dataset.page); return i < 0 ? 99 : i; };
  const next = [...shelf[name].children].find(x => place(x) > place(b)); shelf[name].insertBefore(b, next || null);
}
for (const [id, label] of Object.entries(PAGES)) button(id, label, ICONS[id]);
const load = async () => { const s = await get('/menu/state?session=' + SESSION); if (s) state = s; return s; };
function shut() { fold(); leave?.(); leave = null; page = ''; sheet.hidden = true; brief = false; mark(); paint(); }
// THE MENU CAN BE HIDDEN. `keep` is your choice and is remembered; over a film, or beside a page in a small window, it only shows when you ask.
let keep = true, brief = false; try { keep = localStorage.getItem('jarvis-menu') !== 'off'; } catch {}
const busy = () => !!$('#stages').firstElementChild, tight = () => innerWidth < 1000;
function paint() {
  const on = busy() || tight() && page ? brief : keep;
  document.body.classList.toggle('menu', on); opener.textContent = on ? 'Hide menu' : 'Menu'; opener.setAttribute('aria-expanded', String(on));
}
function reveal(on) {
  if (busy()) { if (on && tight() && page) shut(); brief = on; }
  else { keep = on; try { localStorage.setItem('jarvis-menu', on ? 'on' : 'off'); } catch {} if (on && tight() && page) shut(); }
  paint();
}
function mark() { nav.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.page === page)); }
async function open(id) {
  fold(); leave?.(); leave = null;
  page = id; if (tight()) brief = false; mark(); paint();
  if (!await load()) { sheet.replaceChildren(el('p', {textContent: 'My server is not answering, sir.'})); sheet.hidden = false; return; }
  if (page !== id) return;
  const x = el('button', {className: 'x', type: 'button', textContent: '\u00d7', onclick: shut}); x.setAttribute('aria-label', 'Close menu page');
  const made = DRAW[id](); if (made.leave) leave = made.leave;
  sheet.replaceChildren(x, el('h2', {textContent: PAGES[id]}), ...(made.draw || made)); sheet.hidden = false;
  sheet.scrollTop = 0; if (id !== 'settings') sheet.querySelector('textarea,input[type=text]')?.focus();
}
// LISTS TO CHOOSE FROM. Chrome shows its own in a separate little window, which closes the moment his window is placed or cut again.
// These are drawn in the page: they stay until you choose, click elsewhere or press Escape. Every <select> on a page gets one by itself.
let drop = null;
function fold() { if (!drop) return; drop.list.remove(); drop.of.setAttribute('aria-expanded', 'false'); drop = null; }
function unfold(of, items, pick) {
  fold(); if (!items.length) return;
  const list = el('div', {className: 'drop'}, ...items.map(([text, value, on]) => {
    const b = el('button', {type: 'button', textContent: text, onclick: () => { fold(); pick(value); of.focus(); }}); b.setAttribute('role', 'option'); b.setAttribute('aria-selected', !!on); return b; }));
  list.setAttribute('role', 'listbox'); (of.closest('.line') || of).after(list); of.setAttribute('aria-expanded', 'true'); drop = {list, of};
  const on = list.querySelector('[aria-selected=true]'); if (on) list.scrollTop = on.offsetTop - list.offsetTop - 40;
  list.scrollIntoView({block: 'nearest'});
}
const chooseIn = s => unfold(s, [...s.options].map(o => [o.textContent, o.value, o.selected]), v => { if (s.value === v) return; s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); });
// a text box with names to choose from: a click shows them, typing narrows them
function offer(i) {
  const words = i.value.trim().toLowerCase(), all = i.names || [], whole = all.some(n => n.toLowerCase() === words);
  unfold(i, all.filter(n => whole || n.toLowerCase().includes(words)).map(n => [n, n, n.toLowerCase() === words]), v => { i.value = v; i.dispatchEvent(new CustomEvent('chosen', {bubbles: true})); });
}
function named(i) { i.classList.add('names'); i.names = []; i.autocomplete = 'off'; i.setAttribute('aria-expanded', 'false'); return list => { i.names = list; if (i.wanted && i.isConnected) offer(i); }; }
// the same for a date: a month to press a day in; typing the date still works
const ISO = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
function calendar(i, month) {
  const near = i.value || [...(i.form?.querySelectorAll('input[type=date]') || [])].map(x => x.value).find(Boolean), at = month || (near ? new Date(near + 'T12:00') : new Date());
  const y = at.getFullYear(), m = at.getMonth(), today = ISO(new Date()), first = new Date(y, m, 1), days = new Date(y, m + 1, 0).getDate();
  const turnTo = (text, name, by) => { const b = el('button', {type: 'button', textContent: text, onclick: () => { calendar(i, new Date(y, m + by, 1)); drop.list.querySelector(`[aria-label="${name}"]`).focus(); }}); b.setAttribute('aria-label', name); return b; };
  const take = v => { fold(); i.value = v; i.dispatchEvent(new Event('change', {bubbles: true})); i.focus(); };
  const day = n => { const d = new Date(y, m, n), v = ISO(d), b = el('button', {type: 'button', textContent: n, onclick: () => take(v)}); b.dataset.day = v; if (v === today) b.className = 'today'; b.setAttribute('aria-pressed', v === i.value); b.setAttribute('aria-label', d.toLocaleDateString([], {dateStyle: 'full'})); return b; };
  const list = el('div', {className: 'drop cal'}, el('div', {className: 'cal-top'}, turnTo('\u2039', 'Month before', -1), el('b', {textContent: first.toLocaleDateString([], {month: 'long', year: 'numeric'})}), turnTo('\u203a', 'Next month', 1)),
    el('div', {className: 'cal-days'}, ...[0, 1, 2, 3, 4, 5, 6].map(n => el('small', {textContent: new Date(2023, 0, 1 + n).toLocaleDateString([], {weekday: 'short'}).slice(0, 2)})), ...Array.from({length: days}, (_, n) => day(n + 1))),
    el('button', {type: 'button', textContent: 'No date', onclick: () => take('')}));
  list.querySelector('[data-day]').style.gridColumnStart = first.getDay() + 1; list.setAttribute('role', 'group'); list.setAttribute('aria-label', 'Choose a day');
  fold(); (i.closest('.line') || i).after(list); i.setAttribute('aria-expanded', 'true'); drop = {list, of: i}; list.scrollIntoView({block: 'nearest'});
}
sheet.addEventListener('click', e => { if (e.target.matches('input[type=date]') && drop?.of !== e.target) calendar(e.target); });
sheet.addEventListener('input', e => { if (e.target.matches('input[type=date]') && drop?.of === e.target && e.target.value) calendar(e.target); });
sheet.addEventListener('mousedown', e => {
  const s = e.target.closest('select'); if (!s || e.button) return;
  e.preventDefault(); const mine = drop?.of === s; s.focus(); mine ? fold() : chooseIn(s);
});
sheet.addEventListener('click', e => { if (e.target.matches('.names')) { e.target.wanted = true; offer(e.target); } });
sheet.addEventListener('input', e => { if (e.target.matches('.names')) { e.target.wanted = true; offer(e.target); } });
sheet.addEventListener('keydown', e => {
  const t = e.target;
  if (t.matches('select') && (e.key === ' ' || e.key === 'Enter' || e.key === 'F4' || e.altKey && /^Arrow(Up|Down)$/.test(e.key))) { e.preventDefault(); drop?.of === t ? fold() : chooseIn(t); return; }
  if (t.matches('input[type=date]') && (e.key === ' ' || e.key === 'F4' || e.altKey && /^Arrow(Up|Down)$/.test(e.key))) { e.preventDefault(); drop?.of === t ? fold() : calendar(t); return; }
  if (t.dataset.day) {                                             // the arrow keys walk through the days, into the next month too
    const by = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7}[e.key]; if (!by) return; e.preventDefault();
    const d = new Date(t.dataset.day + 'T12:00'); d.setDate(d.getDate() + by); const find = () => drop.list.querySelector(`[data-day="${ISO(d)}"]`);
    if (!find()) calendar(drop.of, d); find().focus(); return;
  }
  if (!/^Arrow(Up|Down)$/.test(e.key) || t.closest('.cal') || t.type === 'date') return;
  const down = e.key === 'ArrowDown';
  if (drop?.list.contains(t)) { e.preventDefault(); (down ? t.nextElementSibling : t.previousElementSibling || drop.of)?.focus(); }
  else if (down && (drop?.of === t || t.matches('.names'))) { e.preventDefault(); if (drop?.of !== t) offer(t); (drop?.list.querySelector('[aria-selected=true]') || drop?.list.firstElementChild)?.focus(); }
});
document.addEventListener('mousedown', e => { if (drop && !drop.list.contains(e.target) && e.target !== drop.of) { drop.of.wanted = false; fold(); } });
const say = text => { shut(); return ask(text); };
const hint = text => el('p', {className: 'hint', textContent: text});
const examples = (box, list) => el('div', {className: 'tags'}, ...list.map(t => el('button', {type: 'button', textContent: t, onclick: () => { box.value = t; box.focus(); }})));

// a box to type in and one button; Enter sends, Shift+Enter makes a new line
function form(label, placeholder, button, send) {
  const box = el('textarea', {rows: 3, placeholder}), go = el('button', {className: 'go', textContent: button});
  const f = el('form', {onsubmit: e => { e.preventDefault(); const t = box.value.trim(); t ? send(t) : box.focus(); }}, el('label', {}, el('span', {textContent: label}), box), go);
  box.onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); f.requestSubmit(); } };
  return {f, box, go};
}
// a part that is not here yet: the button opens the page it comes from
const fetchIt = g => el('a', {className: 'get', href: g[1], target: '_blank', rel: 'noopener noreferrer', textContent: g[0]});
function choices(title, list, now, pick) {
  const set = el('fieldset', {}, el('legend', {textContent: title}));
  for (const o of list) {
    const r = el('input', {type: 'radio', name: title, checked: o.id === now, onchange: () => pick(o)});
    const about = el('small', {textContent: o.about + (o.price ? ` ${o.price[0].toUpperCase() + o.price.slice(1)}.` : '') + (o.why_not ? ` Not ready: ${o.why_not}.` : '')});
    set.append(el('label', {className: 'pick' + (o.why_not ? ' off' : '')}, r, el('span', {}, el('b', {textContent: o.name}), about))); if (o.why_not && o.get) set.append(fetchIt(o.get));
  }
  return set;
}

const ago = at => { const m = Math.max(0, Math.round((Date.now() / 1000 - at) / 60)); return !at ? '' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : m < 2880 ? 'yesterday' : `${Math.round(m / 1440)} days ago`; };
const paperUrl = p => '/news/stories?' + new URLSearchParams(p.q ? {q: p.q} : {topic: p.topic});
const NO_NEWS = {ok: false, topics: [], stories: [], say: 'My server is not answering, sir.'};

let draft = {};                                                    // a text you asked for by voice, waiting to be shown
const DRAW = {
  news() {
    const tags = el('div', {className: 'tags'}), list = el('div', {className: 'list news'}), note = hint(''), box = el('input', {type: 'text', placeholder: 'your town, a team, a company'});
    const aloud = el('button', {type: 'button', className: 'go', textContent: 'Read me the headlines'});
    note.setAttribute('role', 'status'); box.setAttribute('aria-label', 'Search the news'); box.value = paper.q;
    let got = null, live = true; leave = () => { live = false; };
    const load = async next => {
      paper = next; const mine = paper; got = null; aloud.disabled = true; list.replaceChildren(); note.textContent = 'Fetching the papers\u2026';
      const r = await get(paperUrl(mine)) || NO_NEWS;
      if (!live || mine !== paper) return;
      got = r; aloud.disabled = !r.stories.length;
      note.textContent = !r.ok || !r.stories.length ? r.say : (mine.q ? `Latest on \u201c${mine.q}\u201d` : 'BBC and The Guardian') + `, fetched ${r.at}`;
      if (r.topics.length) tags.replaceChildren(...r.topics.map(t => { const b = el('button', {type: 'button', textContent: t.name, onclick: () => { box.value = ''; load({topic: t.id, q: ''}); }}); b.setAttribute('aria-pressed', String(!mine.q && t.id === mine.topic)); return b; }));
      list.replaceChildren(...r.stories.map(s => el('a', {href: s.link, target: '_blank', rel: 'noopener noreferrer'}, el('b', {textContent: s.title}), el('small', {textContent: [s.source, ago(s.at)].filter(Boolean).join(' \u00b7 ')}))));
    };
    aloud.onclick = () => { if (got) { cut(); tell(got.say); } };
    load(paper);
    return [tags, el('form', {className: 'line', onsubmit: e => { e.preventDefault(); const q = box.value.trim(); load({topic: 'top', q}); }}, box, el('button', {textContent: 'Search'})), aloud, note, list];
  },
  phone() {
    const note = hint(''), list = el('div', {className: 'people'}), who = el('input', {type: 'text', placeholder: '+1 555 010 0199'}), name = el('input', {type: 'text', placeholder: 'Name'}), num = el('input', {type: 'text', inputMode: 'tel', placeholder: 'Number'});
    note.setAttribute('role', 'status'); who.setAttribute('aria-label', 'Number to call'); name.setAttribute('aria-label', 'Name'); num.setAttribute('aria-label', 'Number');
    const call = async t => { cut(); const r = await post('/phone/call', {who: t}); note.textContent = r.say; tell(r.say); };
    const fill = async () => {
      const r = await get('/phone/people');
      list.replaceChildren(...(r?.people || []).map(p => {
        const x = el('button', {type: 'button', textContent: 'Remove', onclick: async () => { if (x.textContent === 'Remove') { x.textContent = 'Sure?'; return; } note.textContent = (await post('/phone/remove', {name: p.name})).say; fill(); }});
        x.setAttribute('aria-label', 'Remove ' + p.name);
        return el('div', {}, el('span', {}, el('b', {textContent: p.name}), el('small', {textContent: p.number})), el('button', {type: 'button', className: 'go', textContent: 'Call', onclick: () => call(p.name)}), x);
      }));
    };
    fill();
    return [el('form', {className: 'line', onsubmit: e => { e.preventDefault(); who.value.trim() ? call(who.value) : who.focus(); }}, who, el('button', {className: 'go', textContent: 'Call'})),
      note, list, el('hr'),
      el('form', {onsubmit: async e => { e.preventDefault(); const r = await post('/phone/save', {name: name.value, number: num.value}); note.textContent = r.say; if (r.ok) { name.value = num.value = ''; fill(); } }}, el('span', {textContent: 'Add a person'}), name, num, el('button', {textContent: 'Save person'})),
      hint('I put the number into Phone Link and you press Call there. The call uses your own phone, over Bluetooth. Or say \u201ccall Ana\u201d.')];
  },
  texts() {
    const note = hint(draft.say || ''), who = el('input', {type: 'text', placeholder: 'Name or number', value: draft.who || ''}), names = named(who);
    const what = el('textarea', {rows: 4, placeholder: 'I am running ten minutes late', value: draft.message || '', maxLength: 12000});
    note.setAttribute('role', 'status'); who.setAttribute('aria-label', 'Who to text'); what.setAttribute('aria-label', 'Message'); draft = {};
    get('/phone/people').then(r => names((r?.people || []).map(p => p.name)));
    const copy = el('button', {type: 'button', textContent: 'Copy message', onclick: async () => { try { await navigator.clipboard.writeText(what.value); note.textContent = 'Copied. Paste it into Phone Link.'; } catch { what.select(); note.textContent = 'Press Ctrl+C to copy it.'; } }});
    return [el('form', {onsubmit: async e => {
      e.preventDefault(); if (!who.value.trim()) return who.focus(); if (!what.value.trim()) return what.focus();
      cut(); const r = await post('/phone/text', {who: who.value, message: what.value}); note.textContent = r.say; tell(r.say);
    }}, who, what, el('button', {className: 'go', textContent: 'Open in Phone Link'}), copy), note,
      hint('I never send it: you press Send in Phone Link. If the message is not filled in there, copy it here and paste it. People are saved on the Phone calls page. Or say \u201ctext Ana I am running late\u201d.')];
  },
  films() {
    studio = state.studios.some(s => s.id === studio) ? studio : state.studio;
    const tall = el('input', {type: 'checkbox'});
    const {f, box, go} = form('What should it show? You can also paste a video link and I will make something similar.', 'a lighthouse in a storm', 'Make the film',
      t => { shut(); cut(); show(''); Lab.makeFilm(t, tall.checked, studio); });
    f.addEventListener('submit', e => { const s = state.studios.find(s => s.id === studio); if (!s?.why_not || !s.get) return; e.preventDefault(); e.stopImmediatePropagation(); window.open(s.get[1], '_blank', 'noopener'); }, true);
    const label = () => { const s = state.studios.find(s => s.id === studio); go.textContent = s?.why_not && s.get ? s.get[0] : s?.free ? 'Make the film, free' : `Make the film, ${s?.price || 'paid'}`; };
    f.insertBefore(choices('Film model', state.studios, studio, o => { studio = o.id; label(); }), go);
    f.insertBefore(el('label', {className: 'tick'}, tall, 'Vertical, for a phone'), go); label();
    return [f, hint('For VideoExpress, open the Web studio page. It is optional and needs its own paid subscription or licence.')];
  },
  library() {
    if (!state.films.length) return [hint('No films yet. Make one from \u201cMake a film\u201d.')];
    const names = Object.fromEntries(state.studios.map(s => [s.id, s.name]));
    return [el('div', {className: 'list'}, ...state.films.map(r => el('button', {type: 'button', onclick: () => { shut(); Lab.showFilm(r); }},
      el('b', {textContent: r.title}), el('small', {textContent: names[r.studio || 'higgsfield'] || r.studio}))))];
  },
  sims() {
    const {f, box} = form('What would you like to see working?', 'how planets orbit a star', 'Build it', t => say(/\bsimulat/i.test(t) ? t : 'Show me a simulation of ' + t));
    return [f, examples(box, ['how a black hole bends light', 'a pendulum wave', 'how planets orbit a star']), el('button', {type: 'button', textContent: 'Open my saved simulations', onclick: () => { shut(); Lab.openShelf(); }})];
  },
  objects() {
    const {f, box} = form('What should I design? Include sizes if they matter.', 'a phone stand, 80 mm wide', 'Design it', t => say('Design me ' + t));
    return [f, examples(box, ['a phone stand', 'a small box with a lid', 'a wall hook'])];
  },
  notes() {
    const a = form('Ask your notes', 'When does the shop open?', 'Ask', say), b = form('Remember something new', 'The spare key is with Ana', 'Save note', t => say('Remember that ' + t));
    return [a.f, el('hr'), b.f];
  },
  hands() {
    const {f} = form('What should I do on your screen? I take the mouse and stop before anything is sent, paid or deleted.', 'open Notepad and write a shopping list', 'Take over', t => say('Take over and ' + t));
    return [f, hint('Say \u201cstop\u201d or press Stop at any time. Watch me while I work: the local brain can misread a button.'), el('button', {type: 'button', textContent: 'Open a jigsaw puzzle', onclick: () => say('Open a puzzle')})];
  },
  adult() {
    if (!state.has_adult) return [hint('No adult brain is set in config.json.')];
    return [hint(state.adult ? 'Adult mode is on. This brain is uncensored and cannot see your notes.' : 'An uncensored chat for adults only, on this PC. It cannot see your notes, and it can get facts wrong.'),
      el('button', {type: 'button', className: 'go', textContent: state.adult ? 'Turn adult mode off' : 'I am an adult, turn it on', onclick: async e => { if (state.adult) return say('adult mode off'); if (!e.isTrusted) return; shut(); const r = await post('/menu/adult', {session: SESSION}); await tell(r?.say || 'That did not work, sir.'); }})];
  },
  settings() {
    const note = el('p', {className: 'hint'});
    note.setAttribute('role', 'status');
    const pick = what => async o => { if (o.why_not) { note.textContent = `${o.name} is not ready: ${o.why_not}. The button below it opens the right page. I keep what you had.`; return; } const r = await post('/menu/choose', {what, value: o.id}); if (r.ok && what === 'studio') studio = o.id; note.textContent = r.ok ? `Saved: ${o.name}.` : r.say; };
    const up = hint('Looking\u2026'), where = el('input', {type: 'text', placeholder: 'https://github.com/you/jarvis'}), go = el('button', {type: 'button', textContent: 'Check for upgrades'});
    up.setAttribute('role', 'status'); where.setAttribute('aria-label', 'GitHub address'); let ready = false;
    get('/update/state').then(s => { up.textContent = s?.version ? 'This version: ' + s.version : ''; where.value = s?.address || ''; });
    go.onclick = async () => {
      go.disabled = true; up.textContent = ready ? 'Installing\u2026' : 'Asking GitHub\u2026';
      const r = await post(ready ? '/update/install' : '/update/check'); go.disabled = false;
      up.textContent = r.say + (r.new?.length ? ' ' + r.new.slice(0, 5).join('; ') + '.' : '');
      ready = !!r.new?.length; go.textContent = ready ? 'Install the upgrade' : 'Check for upgrades';
      if (r.restart) { go.disabled = true; await new Promise(f => setTimeout(f, 2500)); for (let i = 0; i < 60 && !await get('/update/state'); i++) await new Promise(f => setTimeout(f, 500)); location.reload(); }
    };
    const upgrades = el('form', {onsubmit: async e => { e.preventDefault(); up.textContent = (await post('/update/link', {address: where.value})).say; }}, el('span', {textContent: 'Upgrades from GitHub'}), el('div', {className: 'line'}, where, el('button', {textContent: 'Link'})), go, up);
    return [choices('Brain', state.brains, state.brain, pick('brain')), choices('Usual film model', state.studios, state.studio, pick('studio')), note,
      choices('Graphics', [{id: 'on', name: 'Gentle', about: 'Goes easy on the graphics card. Best for most PCs.'}, {id: 'off', name: 'Finest', about: 'The finest hologram and full speed. Works the graphics card hard.'}], window.Gentle ? 'on' : 'off', async o => { note.textContent = (await gentle(o.id === 'on')).say; }),
      el('button', {type: 'button', textContent: 'Restart Jarvis', onclick: () => Menu.reborn(note)}), el('button', {type: 'button', textContent: 'Test my voice', onclick: () => { shut(); cut(); tell('Good evening, sir. All systems are online, and I am at your service.'); }}), el('hr'), upgrades];
  }};

async function gentle(on) {
  const r = await post('/gentle/choose', {on}); if (r.ok) window.Gentle = r.on; return {say: r.say || 'I could not change that, sir.'};
}
// Spoken or typed: "gentle mode", "turn gentle mode off".
route('gentle mode', /^\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|turn|switch|go|put|set|use|start|stop|leave|exit|on|off|to|into|in|the|your)[\s,]+)*gentle mode(?:\s+(?:on|off))?(?:[\s,]+(?:please|now|jarvis|sir))*\W*$/i, async (m, text) => {
  const r = await gentle(!/\b(?:off|stop|leave|exit)\b/i.test(m[0])); if (Menu.state.page === 'settings') open('settings'); await tell(r.say);
});

// Spoken or typed: "what's the news", "tech news", "news about space", "call Ana", "dial 555 0100".
const PLEASE = '^\\W*(?:(?:ok|okay|now|please|jarvis|can you|could you)[\\s,]+)*', END = '(?:[\\s,]+(?:please|now|today|jarvis|sir))*\\W*$';
const TOPIC = {tech: 'technology', technology: 'technology', business: 'business', money: 'business', science: 'science', sport: 'sport', sports: 'sport', world: 'world', international: 'world', entertainment: 'culture', culture: 'culture', top: 'top', latest: 'top', "today's": 'top', todays: 'top', morning: 'top'};
async function bulletin(next) {
  const mine = ++turn; cut(); show(''); status('thinking', 'fetching the papers');
  const r = await get(paperUrl(next)) || NO_NEWS;
  if (mine !== turn) return;
  paper = next; if (!$('#stages').firstElementChild) open('news');
  await tell(r.say);
}
route('news about', new RegExp(PLEASE + "(?:(?:what(?:'s| is)|is there|tell me|give me|show me|read me|get me|find me|any)\\s+)*(?:the |any |some )?(?:latest |recent |today'?s )?(?:news|headlines)\\s+(?:about|on|for|from|in)\\s+(?!(?:my|our|me)\\b)(.+?)" + END, 'i'),
  m => { const t = m[1].toLowerCase().replace(/^the /, ''); return bulletin(TOPIC[t] && t !== 'latest' ? {topic: TOPIC[t], q: ''} : {topic: 'top', q: m[1]}); });
route('news', new RegExp(PLEASE + "(?:(?:what(?:'s| is| are)|is there|tell me|give me|show me|read me|read|get me|open|any)\\s+)*(?:the |any |some )?(?:(?:latest|today'?s) )?(?:(" + Object.keys(TOPIC).join('|') + ")\\s+)?(?:news|headlines|top stories)" + END, 'i'),
  m => bulletin({topic: TOPIC[(m[1] || 'top').toLowerCase()], q: ''}));
const NOT_A_PERSON = /^(?:me|it|this|that|these|those|him|her|them|us|a|an|the|off|on|back|out|for|in|my|our|your)\b/i;
route('call', new RegExp(PLEASE + '(call|phone|ring|dial)(?: up)?\\s+(.+?)' + END, 'i'), async m => {
  const who = m[2].trim(), digits = /^\+?[\d\s().\-/]{3,30}$/.test(who);
  if (!digits && (NOT_A_PERSON.test(who) || who.split(/\s+/).length > 3)) return false;                // "call it a day" is only talk
  ++turn; cut(); status('thinking', 'the telephone');
  const r = await post('/phone/call', {who});
  if (r.missing && !$('#stages').firstElementChild) open('phone');
  await tell(r.say);
});
const TEXTING = /^(?:message|messages|messaging|editor|file|files|box|book|books|size|colou?r|to speech|on|in|is|are|was|and|or)\b/i;   // "text messages", "text editor"
route('text', new RegExp(PLEASE + '(?:(?:send|write)\\s+(?:an?\\s+)?(?:text|sms)(?:\\s+message)?\\s+to|(?:send|write)\\s+(?:an?\\s+)?(?:text|sms)(?:\\s+message)?(?=\\s+\\S+\\s+(?:saying|that says))|text|sms)\\s+(.+)$', 'is'), async m => {
  if (TEXTING.test(m[1]) || NOT_A_PERSON.test(m[1])) return false;
  ++turn; cut(); status('thinking', 'your message');
  const r = await post('/phone/text', {what: m[1]});
  if (!$('#stages').firstElementChild) { draft = r; await open('texts'); }
  await tell(r.say);
});
route('open texts', new RegExp(PLEASE + '(?:(?:open|show me|send|write)\\s+)?(?:an?\\s+|the\\s+|my\\s+)?(?:text(?: messages?)?|sms|texts)' + END, 'i'), () => { if ($('#stages').firstElementChild) return false; open('texts'); });

// While a film, simulation or 3D object fills the screen, the menu folds into one button.
opener.onclick = () => reveal(!document.body.classList.contains('menu'));
addEventListener('resize', paint); paint();
new MutationObserver(() => { const on = !!$('#stages').firstElementChild; if (on !== document.body.classList.contains('busy-stage')) { document.body.classList.toggle('busy-stage', on); if (on) shut(); else paint(); } }).observe($('#stages'), {childList: true});
addEventListener('keydown', e => { if (e.key !== 'Escape') return; if (drop) { const {of} = drop; of.wanted = false; fold(); of.focus(); } else if (page) shut(); });
// skills.js and hud.js add their pages here: a name, an icon and what to draw; GROUPS says where the entry stands
const add = (id, label, icon, draw) => { PAGES[id] = label; DRAW[id] = draw; button(id, label, icon); };
// builds every page without showing it, and names those that fail
const rehearse = () => { document.body.dataset.rehearsing = '1'; try { return tryAll(); } finally { delete document.body.dataset.rehearsing; } };
const tryAll = () => Object.keys(PAGES).filter(id => { try { const made = DRAW[id](); made.leave?.(); return !(made.draw || made).length; } catch (e) { console.warn('page', id, e); return true; } }).map(id => PAGES[id]);
window.Menu = {open, shut, reveal, get shown() { return document.body.classList.contains('menu'); }, kit: {el, hint, form, say, open, shut, add, rehearse, named, fetchIt}, get state() { return {page, studio, ...state}; }};
})();
