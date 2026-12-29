// THE SKILLS: briefing, reminders, files and apps, story studio, YouTube, memory and trip. Their menu pages first, then the words that start them.
(() => {
const {el, hint, form, say, open, shut, add, named, fetchIt} = Menu.kit;
const svg = {briefing: '<circle cx="12" cy="13" r="4"/><path d="M12 3v3M4 13H2M22 13h-2M5 6l2 2M19 6l-2 2M3 20h18"/>', reminders: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M5 3 2 6M19 3l3 3"/>',
  finder: '<path d="M3 6h7l2 2h9v11H3z"/><circle cx="12" cy="13" r="2.500"/><path d="m14 15 2 2"/>', story: '<path d="M12 6C9 4 6 4 3 5v14c3-1 6-1 9 1 3-2 6-2 9-1V5c-3-1-6-1-9 1zM12 6v14"/>',
  youtube: '<rect x="2" y="5" width="20" height="14" rx="4"/><path d="m10 9 5 3-5 3z"/>', memory: '<path d="M12 4a4 4 0 0 0-7 3 4 4 0 0 0-1 7 4 4 0 0 0 8 4 4 4 0 0 0 8-4 4 4 0 0 0-1-7 4 4 0 0 0-7-3zM12 4v14"/>', trip: '<path d="m3 12 18-8-6 17-4-7z"/>'};
const notice = t => { const n = hint(t || ''); n.setAttribute('role', 'status'); return n; };
const input = (label, props) => { const i = el('input', {type: 'text', ...props}); i.setAttribute('aria-label', label); return i; };
const btn = (text, onclick, go) => el('button', {type: 'button', textContent: text, onclick, className: go ? 'go' : ''});
const LOST = {ok: false, say: 'My server is not answering, sir.'};
const date = at => new Date(at * 1000).toLocaleString([], {weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'});
const box = (...kids) => el('div', {className: 'people'}, ...kids);
const row = (title, small, ...buttons) => el('div', {}, el('span', {}, el('b', {textContent: title}), el('small', {textContent: small || ''})), ...buttons);
// a note was changed on disk, so the stars have new numbers: load the page again, then say what was to be said
function again(page, words) { try { sessionStorage.setItem('jarvis-after', JSON.stringify({page, words})); } catch {} location.reload(); }
function twice(text, act) { const b = btn(text, () => { if (b.textContent === text) { b.textContent = 'Sure?'; return; } act(); }); return b; }

// ---- MORNING BRIEFING ----------------------------------------------------------------------
async function briefing() {
  const mine = ++turn; cut(); show(''); status('thinking', 'gathering the morning');
  const r = await get('/brief/now') || LOST;
  if (mine === turn) await tell(r.say);
}
add('briefing', 'Morning briefing', svg.briefing, () => {
  const note = notice(), city = input('Your city', {placeholder: 'Las Vegas, NV'}), cal = input('Private calendar address', {type: 'password', placeholder: 'https://\u2026/basic.ics', autocomplete: 'off'}), have = hint('');
  const fill = async () => { const s = await get('/brief/setup'); if (s) { city.value = s.city; have.textContent = s.calendar ? 'Your calendar is connected.' : 'No calendar yet.'; } };
  const send = (path, body) => async e => { e.preventDefault(); note.textContent = 'One moment\u2026'; const r = await post('/brief/' + path, body()); note.textContent = r.say; cal.value = ''; if (r.ok) fill(); };
  fill();
  return [btn('Brief me now', () => { shut(); briefing(); }, true), note, el('hr'),
    el('form', {onsubmit: send('city', () => ({city: city.value}))}, el('span', {textContent: 'Your city, for the weather'}), el('div', {className: 'line'}, city, el('button', {textContent: 'Save'}))),
    el('form', {onsubmit: send('calendar', () => ({address: cal.value}))}, el('span', {textContent: 'Your calendar\u2019s private address'}), el('div', {className: 'line'}, cal, el('button', {textContent: 'Connect'}))), have,
    hint('In Google Calendar on a computer: Settings, your calendar, Integrate calendar, then copy \u201cSecret address in iCal format\u201d. It is kept only on this PC. Say \u201cgood morning\u201d to hear the briefing.')];
}, 'news');

// ---- REMINDERS AND TIMERS --------------------------------------------------------------------
add('reminders', 'Reminders', svg.reminders, () => {
  const note = notice(), list = box(), {f, box: words} = form('Remind me\u2026', 'in 20 minutes to check the oven', 'Set reminder', async t => {
    const timer = /\btimer\b/i.test(t), r = await post('/remind/add', {text: t, kind: timer ? 'timer' : ''}); note.textContent = r.say; if (r.ok) { words.value = ''; fill(); } });
  const fill = async () => { const r = await get('/remind/list'); list.replaceChildren(...(r?.items || []).map(i => row(i.what || 'Timer', date(i.at), btn('Cancel', async () => { note.textContent = (await post('/remind/cancel', {which: i.id})).say; fill(); })))); };
  fill(); const t = setInterval(fill, 5000);
  return {draw: [f, note, list, hint('When it is time I say it here and a window pops up on this PC, even if Chrome is closed. My own window on the taskbar must stay open.')], leave: () => clearInterval(t)};
}, 'news');
if (!MUTED) setInterval(async () => { if (Mouth.away) return; const r = await fetch('/remind/due', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'}).then(x => x.json()).catch(() => null); for (const t of r?.say || []) { while (Ears.busy()) await new Promise(f => setTimeout(f, 200)); tell(t); } }, 4000);

// ---- FILES AND APPS ----------------------------------------------------------------------------
let looked = null;
add('finder', 'Files and apps', svg.finder, () => {
  const note = notice(looked?.say), list = box();
  const fill = r => list.replaceChildren(...(r?.files || []).map(f => row(f.name, `${f.folder}, ${date(f.at)}`, ...(f.opens ? [btn('Open', async () => { const o = await post('/find/open', {path: f.path}); note.textContent = o.say || ''; }, true)] : []), btn('Show in folder', () => post('/find/show', {path: f.path})))));
  const {f, box: words} = form('Find a file', 'my latest thumbnail', 'Find', async t => { note.textContent = 'Looking\u2026'; const r = await post('/find/files', {q: t}); note.textContent = r.say; fill(r); });
  const which = input('Program', {placeholder: 'Program name'}), apps = named(which);
  get('/find/apps').then(r => apps(r?.apps || []));
  const run = async name => { note.textContent = (await post('/find/app', {name})).say; };
  which.addEventListener('chosen', () => run(which.value));          // a program picked from the list opens at once
  fill(looked); looked = null; words.rows = 2;
  return [el('form', {className: 'line', onsubmit: e => { e.preventDefault(); which.value.trim() ? run(which.value) : which.focus(); }}, which, el('button', {textContent: 'Open'})),
    el('div', {className: 'tags'}, ...['Filmora', 'SimpliGen'].map(a => btn(a, () => run(a)))), f, note, list, hint('SimpliGen is optional; I work without it. It needs its own paid subscription or licence before I can use it.'), hint('Or say \u201copen Filmora\u201d or \u201cfind my latest thumbnail\u201d. I look at file names only.')];
}, 'films');

// ---- STORY STUDIO --------------------------------------------------------------------------------
async function writeStory(idea, scenes, quiet) {
  const mine = ++turn; cut(); show(''); status('thinking', 'writing the story');
  const r = await post('/story/write', {idea, scenes});
  if (mine === turn) { if (!$('#stages').firstElementChild) await open('story'); await tell(r.say); }
  return r;
}
async function filmStory(id, vertical) {
  const r = await post('/story/film', {id, vertical});
  if (r.kind === 'shotjob') { shut(); Lab.follow(r.job); }
  await tell(r.say);
}
add('story', 'Story studio', svg.story, () => {
  const note = notice(), list = el('div'), count = el('select', {}, ...[4, 6, 8, 10, 12].map(n => el('option', {value: n, textContent: `${n} scenes`, selected: n === 8}))), tall = el('input', {type: 'checkbox'});
  count.setAttribute('aria-label', 'How many scenes');
  const {f, box: words, go} = form('What is the story about?', 'a shy dragon who learns to sing', 'Write the script', async t => {
    go.disabled = true; note.textContent = 'Writing\u2026'; const r = await post('/story/write', {idea: t, scenes: +count.value}); go.disabled = false; note.textContent = r.say; if (r.ok) { words.value = ''; fill(); } });
  f.insertBefore(count, go);
  const fill = async () => {
    const r = await get('/story/list');
    list.replaceChildren(...(r?.stories || []).map((s, i) => el('details', {open: i === 0, className: 'story'}, el('summary', {}, el('b', {textContent: s.title}), el('small', {textContent: s.film ? 'Film ready' : s.clips ? `${s.clips} of ${s.scenes.length} scenes filmed` : `${s.scenes.length} scenes`})),
      el('ol', {}, ...s.scenes.map(x => el('li', {}, x.say, el('small', {textContent: x.picture})))),
      el('div', {className: 'tags'}, btn('Copy script', async () => { try { await navigator.clipboard.writeText(s.scenes.map(x => x.say).join('\n\n')); note.textContent = 'Copied.'; } catch { note.textContent = 'Chrome would not copy it. Use Save script.'; } }),
        btn('Narrate it', () => narrateStory(s.id)),
        btn('Save script', async () => { note.textContent = (await post('/story/save', {id: s.id})).say; }),
        ...(s.film ? [btn('Play the film', () => { const film = Menu.state.films?.find(x => x.id === s.film); if (film) { shut(); Lab.showFilm(film); } })] : []), btn(s.film ? 'Film it again' : 'Make the film', () => filmStory(s.id, tall.checked), true)))));
  };
  fill();
  return [f, note, el('label', {className: 'tick'}, tall, 'Vertical film, for Shorts'), list, hint('The film uses LTX on this PC, free, one scene at a time, and joins the scenes. It has no narrator: press Narrate it, save the narration, and add it in Filmora.')];
}, 'films');

// ---- SOUND STUDIO: music, songs, sound effects and narration, all on this PC ------------------------------
let soundJob = '';
async function makeSound(body, quiet) {
  const r = await post('/sound/make', body); if (!r.ok) { await tell(r.say); return r; }
  soundJob = r.job; if (free()) await open('sound'); await tell(r.say + (body.kind === 'voice' ? '' : body.kind === 'effect' ? ' It takes about a minute.' : ' The first one of the day takes a little longer.')); return r;
}
async function narrateStory(id) {
  const r = await get('/story/list'), s = r?.stories?.find(x => !id || x.id === id); if (!s) return tell('I have written no story yet, sir. Say: write a story about a shy dragon.');
  return makeSound({kind: 'voice', title: s.title + ' - narration', text: s.scenes.map(x => x.say).join('\n\n')});
}
setInterval(async () => { if (!soundJob) return; const r = await get('/sound/state'), j = r?.job; if (!r || j?.id === soundJob && j.status === 'running') return; soundJob = ''; if (j && j.status !== 'stopped') tell(j.say); }, 1500);
add('sound', 'Sound studio', '<path d="M9 18V6l11-2v12"/><circle cx="6.500" cy="18" r="2.500"/><circle cx="17.500" cy="16" r="2.500"/>', () => {
  const note = notice(), list = el('div'), pick = (label, ...o) => { const s = el('select', {}, ...o.map(([v, t]) => el('option', {value: v, textContent: t}))); s.setAttribute('aria-label', label); return s; };
  const kind = pick('What to make', ['music', 'Music without singing'], ['song', 'Song with singing'], ['effect', 'Sound effect'], ['voice', 'Narration']), secs = pick('How long'), voice = pick('Voice'), speed = pick('Speed', [1, 'Normal speed'], [.85, 'Slower'], [1.15, 'Faster']);
  const lyrics = el('textarea', {rows: 4, placeholder: 'Your own words for the song, if you have them'}); lyrics.setAttribute('aria-label', 'Your own words for the song');
  const {f, box: words, go} = form('Describe it', '', 'Make it', async t => { const k = kind.value; go.disabled = true; const r = await makeSound({kind: k, text: t, seconds: +secs.value, voice: voice.value, speed: +speed.value, lyrics: k === 'song' ? lyrics.value : ''}); note.textContent = r.say; if (r.get) note.append(' ', fetchIt(r.get)); go.disabled = false; last = ''; fill(); });
  for (const x of [kind, secs, voice, speed, lyrics]) f.insertBefore(x, x === kind ? f.firstChild : go);
  const LONG = {music: [30, 60, 120, 180, 240], song: [60, 90, 120, 180, 240], effect: [2, 5, 10, 20, 30]}, USUAL = {music: 60, song: 90, effect: 5};
  const look = () => {
    const k = kind.value; secs.hidden = k === 'voice'; voice.hidden = speed.hidden = k !== 'voice'; lyrics.hidden = k !== 'song'; words.rows = k === 'voice' ? 6 : 3;
    words.placeholder = {music: 'soft piano and strings for a bedtime story', song: 'a happy song about a red kite', effect: 'rain on a tin roof with far thunder', voice: 'Type or paste the words to read aloud'}[k];
    secs.replaceChildren(...(LONG[k] || []).map(n => el('option', {value: n, textContent: n < 60 ? `${n} seconds` : `${n / 60} minute${n === 60 ? '' : 's'}`, selected: n === USUAL[k]})));
  };
  kind.onchange = look; look();
  let last = '';
  const fill = async () => {
    const r = await get('/sound/state'); if (!r) return; const j = r.job?.status === 'running' ? r.job : null;
    if (!voice.options.length) voice.replaceChildren(...r.voices.map(([v, t]) => el('option', {value: v, textContent: t})));
    if (j) { note.replaceChildren(`${j.steps[j.step]}, ${j.secs} seconds. `, btn('Stop', async () => { note.textContent = (await post('/sound/stop')).say; })); } else if (r.job && note.querySelector('button')) note.textContent = r.job.say;
    const now = r.sounds.map(s => s.id).join(); if (now === last) return; last = now;      // never redraw a player that may be playing
    list.replaceChildren(...r.sounds.map(s => { const play = el('audio', {controls: true, preload: 'none', src: '/sound/play/' + s.id}); play.setAttribute('aria-label', s.title);
      return el('div', {className: 'sound'}, el('b', {textContent: s.title}), el('small', {textContent: `${{music: 'Music', song: 'Song', effect: 'Sound effect', voice: 'Narration by ' + s.voice}[s.kind]}, ${date(s.at)}`}), play,
        el('div', {className: 'tags'}, btn('Save to Downloads', async () => { note.textContent = (await post('/sound/save', {id: s.id})).say; }), ...(s.lyrics ? [el('details', {}, el('summary', {textContent: 'Words'}), el('pre', {textContent: s.lyrics}))] : []))); }));
  };
  fill(); const t = setInterval(fill, 1500);
  return {draw: [f, note, list, hint('Free, on this PC. Or say \u201cmake music for a bedtime story\u201d, \u201cmake a sound effect of rain\u201d or \u201cnarrate the story\u201d.')], leave: () => clearInterval(t)};
}, 'films');

// ---- YOUTUBE ---------------------------------------------------------------------------------------
add('youtube', 'YouTube', svg.youtube, () => {
  const note = notice(), chans = box(), out = el('div', {className: 'news list'}), where = input('Channel address', {placeholder: 'youtube.com/@yourchannel'});
  const link = v => { const a = el('a', {href: 'https://www.youtube.com/watch?v=' + encodeURIComponent(v.id), target: '_blank', rel: 'noopener noreferrer'}, el('b', {textContent: v.title}), el('small', {textContent: `${(v.views ?? 0).toLocaleString()} views, ${v.at}`})); return a; };
  const work = (path, id) => async () => {
    note.textContent = path === 'ideas' ? 'Thinking about your channel\u2026' : 'Asking YouTube\u2026'; out.replaceChildren();
    const r = await post('/youtube/' + path, {which: id}); note.textContent = r.say;
    if (r.ideas) out.append(...r.ideas.map(i => el('button', {type: 'button', onclick: () => { shut(); writeStory(i.title); }, title: 'Write this as a story'}, el('b', {textContent: i.title}), el('small', {textContent: i.why}))));
    else if (r.channels) out.append(...r.channels.flatMap(c => c.videos.map(link)));
  };
  const fill = async () => { const r = await get('/youtube/channels'); chans.replaceChildren(...(r?.channels || []).map(c => row(c.name, '', btn('Stats', work('stats', c.id), true), btn('Ideas', work('ideas', c.id)), twice('Remove', async () => { note.textContent = (await post('/youtube/remove', {id: c.id})).say; fill(); })))); };
  fill();
  return [chans, note, out, el('hr'), el('form', {onsubmit: async e => { e.preventDefault(); note.textContent = 'Asking YouTube\u2026'; const r = await post('/youtube/add', {address: where.value}); note.textContent = r.say; if (r.ok) { where.value = ''; fill(); } }}, el('span', {textContent: 'Add a channel'}), where, el('button', {textContent: 'Add channel'})),
    hint('I see what everybody can see: the 15 newest public videos and their views. Press an idea to turn it into a story.')];
}, 'sims');

// ---- MEMORY AND TRIP ----------------------------------------------------------------------------------
add('memory', 'Memory', svg.memory, () => {
  const note = notice(), list = box();
  get('/memory/facts').then(r => { const f = r?.facts || []; note.textContent = f.length ? `${f.length} thing${f.length > 1 ? 's' : ''} I know about you` : 'Nothing about you yet.'; list.replaceChildren(...f.map(x => row(x.text, '', twice('Forget', async () => { const d = await post('/memory/forget', {file: x.file}); d.ok ? again('memory', d.say) : note.textContent = d.say; })))); });
  const {f} = form('Remember about me', 'My channel MyExampleToons posts every Friday', 'Remember', async t => { const about = /\b(i|i'm|i've|my|me|mine|we|our|us)\b/i.test(t) ? t : 'About me: ' + t; const r = await post('/remember', {text: about}); if (r.ok) { window.Galaxy?.addNote(r); open('memory'); } else note.textContent = r.say; });
  return [f, note, list, hint('I bring these into every chat, except in adult mode. Forgetting moves the note to a \u201cforgotten\u201d folder on this PC.')];
}, 'hands');
add('trip', 'My trip', svg.trip, () => {
  const note = notice(), i = {name: input('Trip', {placeholder: 'Las Vegas'}), leave: input('Leaving', {type: 'date'}), back: input('Coming back', {type: 'date'}), flight: input('Flight', {placeholder: 'Airline, number, time'}), hotel: input('Hotel', {placeholder: 'Name, address, check-in time'}), plans: el('textarea', {rows: 4, placeholder: 'Shows, dinners, people to meet'})};
  const label = (t, x) => el('label', {}, el('span', {textContent: t}), x);
  get('/memory/trip').then(r => { for (const k in i) i[k].value = r?.trip?.[k] || ''; });
  return [el('form', {onsubmit: async e => { e.preventDefault(); const r = await post('/memory/trip', Object.fromEntries(Object.entries(i).map(([k, x]) => [k, x.value]))); r.ok ? again('trip', r.say) : note.textContent = r.say; }},
    label('Where', i.name), el('div', {className: 'line'}, label('Leaving', i.leave), label('Coming back', i.back)), label('Flight', i.flight), label('Hotel', i.hotel), label('Plans', i.plans), el('button', {className: 'go', textContent: 'Save trip'})), note,
    hint('Then ask \u201cwhat time is my flight?\u201d or say \u201cmy trip\u201d. Leave out card and passport numbers.')];
}, 'hands');

// ---- HEALTH CHECK ------------------------------------------------------------------------------------
// the server looks at its own parts; what only the page can see (each page, ears, voice) is looked at here
async function pageSide() {
  const rows = [], bad = (id, name, words) => rows.push({id, name, state: 'broken', say: words}), good = (id, name, words) => rows.push({id, name, state: 'ok', say: words});
  const failed = Menu.kit.rehearse();
  failed.length ? bad('pages', 'Menu pages', `These pages do not open: ${failed.join(', ')}. Press F5; if it stays, tell Claude.`) : good('pages', 'Menu pages', 'Every page opens.');
  const mic = (await navigator.permissions?.query({name: 'microphone'}).catch(() => null))?.state, R = window.SpeechRecognition || window.webkitSpeechRecognition, own = await LocalEars.ready();
  const mics = (await navigator.mediaDevices?.enumerateDevices().catch(() => []) || []).filter(d => d.kind === 'audioinput');
  if (!R && !own.own) bad('ears', 'My ears', 'This browser cannot understand speech. Open me in Chrome.');
  else if (mic === 'denied') bad('ears', 'My ears', 'Chrome blocks the microphone. Click the icon left of the address and allow it.');
  else if (!mics.length) bad('ears', 'My ears', 'No microphone is connected.');
  else if (mic !== 'granted') rows.push({id: 'ears', name: 'My ears', state: 'setup', say: 'Click the microphone button once and allow it.'});
  else good('ears', 'My ears', Mic.name ? `Listening through ${Mic.name}.` : 'The microphone is allowed. Say something to test it.');
  if (own.own) rows.at(-1).say += ' I understand speech on this PC, without the internet.'; else if (rows.at(-1).state === 'ok') rows.at(-1).say += ` I understand speech through Google, over the internet: my own hearing is off, because ${own.why}.`;
  const mouth = await get('/voice/state');
  if (mouth?.own && Own.on) good('voice', 'My voice', `I speak as ${mouth.name}, made on this PC.` + (Mouth.voice ? ` My spare voice is ${Mouth.voice.name}.` : ''));
  else Mouth.voice ? good('voice', 'My voice', `I speak with my spare voice, ${Mouth.voice.name}` + (mouth?.why ? `: ${mouth.why}.` : '.')) : bad('voice', 'My voice', 'Windows gives Chrome no English voice. Add one in Windows Settings, Time and language, Speech.');
  return rows;
}
// \u2713 ready, \u2715 broken or not connected, ! works but wants something from the user
const LAMP = {ok: ['\u2713', 'Ready'], broken: ['\u2715', 'Needs fixing'], off: ['\u2715', 'Not connected'], setup: ['!', 'Needs you']}, lamp = x => x.off ? 'off' : x.state;
function lamps(rows) {
  document.querySelectorAll('#menu button').forEach(b => {
    const r = (rows || []).find(x => x.id === b.dataset.page), s = r ? lamp(r) : ''; b.dataset.health = s; b.title = r?.say || ''; b.setAttribute('aria-description', s ? LAMP[s][1] + '. ' + r.say : '');
  });
}
let checking = null;
async function checkAll() {
  return checking ||= (async () => {
    try { const [r, mine] = await Promise.all([post('/health/run'), pageSide()]); if (!r.rows) return {...r, rows: mine};
      const bad = mine.filter(x => x.state === 'broken'); lamps(r.rows);
      return {...r, rows: [...r.rows, ...mine], say: bad.length ? `${r.say.replace(/ Everything works\.| The rest works\./, '')} ${bad.map(b => `${b.name}: ${b.say}`).join(' ')}` : r.say};
    } finally { checking = null; }
  })();
}
let report = null;
add('health', 'Health check', '<path d="M12 20S3 14 3 8.500A4.500 4.500 0 0 1 12 6a4.500 4.500 0 0 1 9 2.500C21 14 12 20 12 20zM6 11h3l2-3 2 5 1-2h4"/>', () => {
  const note = notice(), list = el('div', {className: 'people health'}), go = btn('Check everything now', () => run(), true);
  const ORDER = {broken: 0, setup: 1, ok: 2};
  const draw = r => {
    note.textContent = r.at ? `Checked ${new Date(r.at * 1000).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'})}. ${r.say}` : r.say || '';
    list.replaceChildren(...[...r.rows].sort((a, b) => ORDER[a.state] - ORDER[b.state]).map(x => {
      const acts = [];
      if (x.fix) acts.push(btn(x.label, async () => { if (x.fix === 'restart') return reborn(note); note.textContent = 'One moment\u2026'; const f = await post('/health/fix', {fix: x.fix}); note.textContent = f.say; if (f.ok && !/^(?:phonelink|bluetooth)$/.test(x.fix)) run(); }, true));
      if (x.go) acts.push(btn('Open page', () => open(x.go), true));
      if (x.state === 'broken') acts.push(btn('Ask Jarvis', async () => { note.textContent = 'Thinking\u2026'; const a = ['pages', 'ears', 'voice'].includes(x.id) ? x : await post('/health/advise', {id: x.id}); note.textContent = a.say; cut(); tell(a.say); }));
      const d = row(x.name, x.say, ...acts); d.dataset.state = lamp(x); d.firstChild.prepend(el('em', {textContent: LAMP[lamp(x)].join(' ')})); return d;
    }));
  };
  const run = async () => { go.disabled = true; note.textContent = 'Checking every part\u2026 this can take half a minute.'; report = await checkAll(); go.disabled = false; draw(report); };
  report ? draw(report) : get('/health/last').then(r => r?.at ? draw(r) : run());
  return [go, note, list, hint('I also check myself after every start and every six hours. In the menu, \u2713 means ready to go, \u2715 means broken or not connected, and ! means it works but needs something from you. I start Ollama and remake my notes folder by myself; anything else I ask first.')];
}, 'settings');
const told = new Set();
async function glance() {                                          // the routine check runs on the server; the page shows its lights and mentions a new fault once
  const r = await get('/health/last'); if (!r?.at || Mouth.away) return;
  lamps(r.rows);
  const fresh = r.rows.filter(x => x.state === 'broken' && !told.has(x.id)); r.rows.forEach(x => x.state === 'broken' ? told.add(x.id) : told.delete(x.id));
  if (fresh.length && !page_() && !Ears.busy() && !Mouth.talking) tell(`Something needs attention, sir. ${fresh[0].name}: ${fresh[0].say}` + (fresh.length > 1 ? ` And ${fresh.length - 1} more, on the Health check page.` : ''));
}
const page_ = () => Menu.state?.page === 'health';
if (!MUTED) { setTimeout(glance, 3000); setInterval(glance, 30000); }

// ---- NO BACKGROUND --------------------------------------------------------------------------------------
// While he floats, his window is cut down to the parts listed here; everything between them is the desktop. A stage keeps the whole panel.
// the outline of a part: a plain rounded box is told by one number; anything else (cut, scooped, unequal corners) as points
function outline(e, r) {
  const c = getComputedStyle(e), names = ['TopLeft', 'TopRight', 'BottomRight', 'BottomLeft'], size = names.map(n => Math.min(parseFloat(c[`border${n}Radius`]) || 0, r.width / 2, r.height / 2)), kind = names.map(n => c[`corner${n}Shape`] || 'round');
  if (size.every(s => s === size[0]) && kind.every(k => k === 'round')) return [Math.min(28, size[0] * 2)];
  const at = [], put = (x, y) => at.push(x, y), W = [[r.left, r.top, 1, 1], [r.right, r.top, -1, 1], [r.right, r.bottom, -1, -1], [r.left, r.bottom, 1, -1]];
  W.forEach(([x, y, sx, sy], i) => {
    const s = size[i], steps = s < 2 ? 0 : kind[i] === 'bevel' ? 1 : 6, scoop = kind[i] === 'scoop', turn = i % 2; if (!steps) return put(x, y);
    for (let k = 0; k <= steps; k++) {                               // clockwise: from the side before this corner to the side after it
      const a = (turn ? steps - k : k) / steps, u = steps === 1 ? a : scoop ? Math.sin(a * Math.PI / 2) : 1 - Math.cos(a * Math.PI / 2), v = steps === 1 ? 1 - a : scoop ? Math.cos(a * Math.PI / 2) : 1 - Math.sin(a * Math.PI / 2); put(x + sx * u * s, y + sy * v * s);
    }
  });
  return [0, at];
}
const Desk = window.Desk = {
  on: false, night: false, whole: false, sent: null, spot: null, last: '', idle: true,
  look() {
    const z = devicePixelRatio, all = !Desk.on || Desk.whole || document.fullscreenElement || $('#stages').firstElementChild, seen = e => { const r = e.getBoundingClientRect(); return r.width > 3 && r.height > 3 && getComputedStyle(e).visibility !== 'hidden' ? r : null; };
    document.body.classList.toggle('bare', !all);
    const parts = all || Desk.night ? [] : [...document.querySelectorAll('#top,#menu,#menu-open,#reveal,#frame button,#sheet,#panel,#drive,#answer,#status,#bar,#grip,#stale,#rec,.hud')].map(e => [seen(e), e]).filter(p => p[0]).map(([r, e]) => [r, ...outline(e, r)]);
    const now = JSON.stringify(parts.map(([r, c, at]) => [...[r.left * z, r.top * z, r.width * z, r.height * z, c * z].map(Math.round), ...at ? [at.map(n => Math.round(n * z))] : []]));
    if (now !== Desk.last) { Desk.last = now; Desk.sent = post('/window/shape', {shapes: JSON.parse(now)}).then(r => r?.ok, () => false).then(ok => { if (!ok) Desk.last = ''; }); }
    // the hologram fills the free space between the menu, an open page and his words
    const sheet = seen($('#sheet')), foot = Math.min(...['#answer', '#status', '#bar'].map(q => seen($(q))?.top ?? innerHeight)), nav = seen($('#menu')), where = document.body.dataset.menu, side = seen($('#hud')), far = where === 'right';
    const left = far ? side?.right + 12 || 8 : (sheet || where !== 'foot' && nav)?.right + 12 || 8, right = Math.min(...[innerWidth, seen($('#panel'))?.left, seen($('#drive'))?.left, far ? (sheet || nav)?.left : side?.left].filter(n => n)), top = (seen($('#days'))?.bottom || 50) + 8;
    const size = Math.floor(Math.min(right - left - 8, foot - top - 8, Math.max(640, Math.min(1200 / z, innerHeight * .66))) * z / 8) * 8;
    const spot = all || size < 120 ? null : {size, x: Math.round((left + right) / 2 * z - size / 2), y: Math.round((top + foot) / 2 * z - size / 2)};
    if (!spot && Desk.spot) post('/window/orb', {}); Desk.spot = spot;
    if (spot) window.Hologram?.rest();
  },
};

// ---- HIS OWN WINDOW ----------------------------------------------------------------------------------
if (APP) {
  document.body.classList.add('app');
  const mini = btn('PC screen', async () => { const r = await post('/window/hide'); if (!r.ok) show(r.say || 'I cannot find my own window, sir.'); }), x = btn('\u00d7', () => post('/window/close'));
  mini.title = 'Switch to the PC screen; the round J button there brings me back'; x.title = 'Close this window'; x.setAttribute('aria-label', x.title);
  const full = btn('Full screen', async () => sized(await post('/window/full')));
  const sized = r => { document.body.classList.toggle('floating', !r?.full); Desk.on = true; Desk.look(); full.textContent = r?.full ? 'Small' : 'Full screen'; };
  const night = btn('Night', async () => dark(await post('/window/night'))), dark = r => { Desk.night = !!r?.night; night.textContent = Desk.night ? 'Day' : 'Night'; night.title = Desk.night ? 'Show the desktop behind me again' : 'Black behind me, for the night'; document.body.classList.toggle('night', Desk.night); Desk.look(); };
  night.id = 'night';
  const grip = el('div', {id: 'grip', title: 'Drag to resize'});
  document.body.append(el('div', {id: 'frame'}, full, mini, x, night), grip); get('/window/state').then(r => { sized(r); dark(r); });
  const drag = path => e => { if (e.button === 0 && !full.textContent.startsWith('Small')) { e.preventDefault(); post(path); } };
  grip.addEventListener('mousedown', drag('/window/size')); $('#top').addEventListener('mousedown', e => { if (!e.target.closest('button,a,input')) drag('/window/move')(e); });
  setInterval(Desk.look, 120); new MutationObserver(Desk.look).observe($('#sheet'), {attributes: true});   post('/window/film', {on: false});                                  // a page that was loaded again is no longer showing a video at full size
  document.addEventListener('fullscreenchange', async () => { await post('/window/film', {on: !!document.fullscreenElement}); Desk.last = ''; Desk.look(); });      // a video at full size is shown whole
  const here = () => { if (document.fullscreenElement) return; const z = devicePixelRatio, side = (outerWidth - innerWidth) / 2; return post('/window/here', document.hidden || side < 0 ? {} : {side: side * z, top: (outerHeight - innerHeight - side) * z}); }; here(); setInterval(here, 5000);
} else if (!MUTED) setInterval(async () => {                         // an old browser tab falls silent while his own window is open
  const s = await get('/window/state'), away = !!s?.open; if (away === Mouth.away) return;
  if (away) { Ears.stop(); cut(); } Mouth.away = away; show(away ? 'I am in my own window now, sir. You can close this tab.' : '');
}, 4000);

// ---- THE BROWSER INSIDE HIM ----------------------------------------------------------------------------
// The website is a real window that the server holds exactly over .web-slot; this side only draws the frame and says where it is.
const Web = window.Web = {
  on: false, last: '', timer: 0, node: null, show: '',
  build() {
    if (Web.node) return; window.Lab?.close?.(); window.Bench?.close?.();
    const slot = el('div', {className: 'web-slot'}, el('p', {textContent: APP ? 'Opening\u2026' : 'The website is open in its own window. Start me from the desktop icon and it will sit right here.'}));
    const where = el('span', {className: 'web-where'}), go = el('input', {type: 'text', placeholder: 'Website, or what I should do on this page', ariaLabel: 'Website or task'}); Web.go = go;
    const line = el('form', {onsubmit: e => { e.preventDefault(); const t = go.value.trim(); if (!t) return; go.value = ''; /^\S+\.[a-z]{2,}(?:[/:?#]\S*)?$/i.test(t) ? Web.open({url: t}) : Web.show ? Web.open({show: Web.show, words: t}) : Takeover.ask(t, 'browser'); }}, go, el('button', {textContent: 'Go'}));
    Web.node = el('section', {className: 'stage web', ariaLabel: 'Browser'}, el('div', {className: 'web-bar'}, btn('Back', () => post('/web/back')), btn('Reload', () => post('/web/reload')),
      ...[['clonevoice', 'CloneVoice'], ['artistly', 'Artistly'], ['videoexpress', 'VideoExpress']].map(([site, name]) => { const b = btn(name, () => Web.open({site})); b.classList.add('web-site'); return b; }), line, btn('Close', () => Web.close())), where, slot);
    $('#stages').append(Web.node); Web.on = true; window.Galaxy?.sleep('web'); Web.slot = slot; Web.where = where; Web.timer = setInterval(Web.place, 200); Web.beat = 0;
  },
  async place() {
    if (!Web.on) return;
    const talk = [$('#answer'), $('#status')].map(e => e.getBoundingClientRect()).filter(b => b.height).map(b => b.top); Web.slot.style.bottom = Math.min(innerHeight - 320, Math.max(90, innerHeight - Math.min(...talk) + 10)) + 'px';      // his words stay readable below the website
    const r = Web.slot.getBoundingClientRect(), z = devicePixelRatio, menu = $('#sheet'), show = APP && menu.hidden && !document.hidden;
    const now = JSON.stringify([[r.left, r.top, r.width, r.height].map(v => v * z), show]); Web.beat++;
    if (now === Web.last && Web.beat % 8) return; Web.last = now;
    const [rect] = JSON.parse(now), s = await post('/web/slot', APP ? {rect, show} : {rect: []});
    if (Web.beat % 16 === 0) { const t = await get('/web/state'); if (t && Web.on) { if (t.open) { Web.where.textContent = `${t.host}  ${t.title}`; Web.gone = 0; } else if (++Web.gone > 2) Web.close(); } }
    return s;
  },
  async open(what, quiet) {
    Menu.shut(); Web.build(); Web.gone = -8; Web.last = '';
    const r = await post('/web/open', what); await Web.place();
    if (!r.ok) { Web.close(); await tell(r.say); return false; }
    Web.show = r.show || ''; Web.node?.classList.toggle('showing', !!r.show); Web.go.placeholder = r.search ? `Search ${r.name}, or type a website` : r.show ? 'Type another website' : 'Website, or what I should do on this page';
    if (!quiet) await tell(r.say + (r.show && Ears.free ? ' While it is on, begin with my name.' : r.show ? '' : ' If it asks you to sign in, please do that yourself.'));
    return true;
  },
  close() { if (!Web.on) return; clearInterval(Web.timer); Web.on = false; Web.show = ''; Web.node.remove(); Web.node = null; Web.last = ''; window.Galaxy?.wake('web'); post('/web/close'); },
};
add('web', 'Web studio', '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>', () => {
  const site = (id, name, words) => el('button', {type: 'button', onclick: () => Web.open({site: id})}, el('b', {textContent: name}), el('small', {textContent: words}));
  const where = input('Website', {placeholder: 'another website, such as canva.com'}), note = notice();
  return [el('div', {className: 'list'}, site('clonevoice', 'CloneVoice', 'voices and narration'), site('artistly', 'Artistly', 'pictures and designs'), site('videoexpress', 'VideoExpress', 'videos')),
    el('form', {className: 'line', onsubmit: async e => { e.preventDefault(); if (!where.value.trim()) return where.focus(); await Web.open({url: where.value}); }}, where, el('button', {textContent: 'Open'})), note,
    hint('These three are optional; I work without them. Each needs its own paid subscription or licence before I can use it.'),
    hint('Sign in once, by yourself; I remember it only on this PC. Then say \u201cin Artistly, make a poster of a red kite\u201d and \u201cgo ahead\u201d. I never type passwords, and I leave every pay, publish, delete and accept button to you. I press a create button once at most, because it may use your credits.')];
}, 'sims');

// ---- RECORDER: the screen, or a voice, written to this PC second by second ---------------------------------
const Rec = window.Rec = {
  on: false, id: '', n: 0, began: 0, rec: null, tracks: [], ctx: null, line: null, meter: null,
  async mic() {                                                       // a microphone that does not answer never holds up the recording
    const got = Rec.mic_(); let late = false; const t = await Promise.race([got, new Promise(r => setTimeout(() => { late = true; r(null); }, 7000))]);
    if (late) got.then(x => x.stop(), () => {}); return t;
  },
  async mic_() {                                                       // the same microphone his ears chose
    await Mic.pick().catch(() => {}); const t = Mic.track?.readyState === 'live' ? Mic.track.clone() : (await Mic.open()).getAudioTracks()[0];
    if (!Ears.on) Mic.release(); return t;
  },
  async start(kind, withMic, him, smooth, silent) {                     // him: he may be seen in the film; otherwise he hides before it begins
    if (Rec.on) return tell(Rec.rec ? 'I am already recording, sir.' : 'Choose a screen in the box, sir, or press Cancel there.');
    const mine = [], away = APP && kind === 'screen' && !him; let hid = false; Rec.on = true; Rec.quit = Rec.deaf = false; Rec.why = ''; Rec.paint();                  // once it runs only his name reaches him, so nothing you say is taken as an order
    try {
      let picture = null, sounds = [];
      if (kind === 'screen') {
        // Chrome draws its box with the screens in the middle of his window, which is cut away while he floats: unseen, it blocks everything. So he is whole until you have chosen.
        if (APP) { Desk.whole = true; Desk.look(); await Desk.sent; show('Starting the recording, sir. If a box appears, click the picture of your screen, then Share.'); }
        const d = await navigator.mediaDevices.getDisplayMedia({video: {displaySurface: 'monitor', frameRate: {ideal: 30, max: 30}, width: {max: smooth ? 2560 : 3840}, height: {max: smooth ? 1440 : 2160}}, audio: !silent, systemAudio: 'include', monitorTypeSurfaces: 'include', surfaceSwitching: 'include'}).finally(() => { Desk.whole = false; if (APP) { show(''); Desk.look(); } });
        mine.push(...d.getTracks()); picture = d.getVideoTracks()[0]; sounds = d.getAudioTracks(); if (Rec.quit) throw Object.assign(new Error('Very well, sir. Nothing was recorded.'), {told: true});
      }
      if (kind === 'voice' || withMic) { const m = await Rec.mic().catch(e => { if (kind === 'voice') throw e; }); if (m) { mine.push(m); sounds.push(m); } else if (kind === 'voice') throw Object.assign(new Error('Your microphone does not answer, sir.'), {told: true}); else Rec.deaf = true; }
      Rec.ctx = new AudioContext(); const mix = Rec.ctx.createMediaStreamDestination(); Rec.meter = Rec.ctx.createAnalyser(); Rec.meter.fftSize = 2048;
      for (const t of sounds) { const s = Rec.ctx.createMediaStreamSource(new MediaStream([t])); s.connect(mix); s.connect(Rec.meter); }
      const [type, ext] = (picture ? [['video/mp4;codecs=avc1.640033,mp4a.40.2', 'mp4'], ['video/mp4', 'mp4'], ['video/webm', 'webm']] : [['audio/mp4;codecs=mp4a.40.2', 'm4a'], ['audio/mp4', 'm4a'], ['audio/webm', 'weba']]).find(([t]) => MediaRecorder.isTypeSupported(t));
      const r = await post('/record/start', {kind, ext, sign: APP && kind === 'screen'}); if (!r.ok) throw Object.assign(new Error(r.say), {told: true});
      Object.assign(Rec, {id: r.id, n: 0, began: Date.now(), tracks: mine, line: Promise.resolve(), lost: false, held: false, ran: 0});
      const rec = Rec.rec = new MediaRecorder(new MediaStream([...(picture ? [picture] : []), ...(sounds.length ? mix.stream.getAudioTracks() : [])]), {mimeType: type, ...(picture ? {videoBitsPerSecond: 12e6} : {}), audioBitsPerSecond: 192000});
      rec.ondataavailable = e => { if (e.data.size) Rec.line = Rec.line.then(() => Rec.send(e.data)); };
      rec.onstop = () => Rec.finish(); if (picture) picture.onended = () => Rec.stop();      // Chrome's own Stop sharing button
      if (APP && kind === 'screen') { shut(); show(''); if (away) { hid = true; await post('/window/hide'); } await new Promise(f => setTimeout(f, 700)); } else { Rec.sign(kind); if (Rec.deaf) show('I am recording without your voice, sir: the microphone does not answer.'); }      // on his own window the Stop button is switch.pyw's, which no recording shows
      Rec.began = Date.now(); rec.start(1000); Rec.paint(); Rec.pulse = setInterval(async () => { const r = await post('/record/beat', {id: Rec.id}); if (!r.ok || !Rec.rec) return; if (r.stop) Rec.stop(); else if (r.pause !== Rec.held && !Rec.asking) Rec.still(r.pause); }, 500);
    } catch (e) {
      mine.forEach(t => t.stop()); Rec.ctx?.close(); Rec.ctx = null; Rec.rec = null; Rec.on = false; if (hid) post('/window/show'); console.warn('recorder', e); Rec.why = `It did not start: ${e.message || e.name}`; Rec.paint(); if (e.told) return tell(e.message);
      if (kind === 'screen' && e.name === 'InvalidStateError') { if (free()) await open('record'); return tell('Press Record screen, sir. Chrome wants that click from you.'); }
      return tell(e.name === 'NotAllowedError' ? (kind === 'screen' ? 'No screen was chosen, sir.' : 'I may not use the microphone, sir. Allow it when Chrome asks.') : e.name === 'NotFoundError' ? 'I find no microphone, sir.' : 'The recording did not start, sir.');
    }
  },
  async send(blob) {
    const all = new Uint8Array(await blob.arrayBuffer());
    for (let i = 0; i < all.length && !Rec.lost; i += 30000) {
      let part = ''; for (const b of all.subarray(i, i + 30000)) part += String.fromCharCode(b); Rec.out = (Rec.out || '') + btoa(part);
      if (Rec.out.length >= 600000 || i + 30000 >= all.length) { const r = await post('/record/piece', {id: Rec.id, n: Rec.n++, data: Rec.out}); Rec.out = ''; if (!r.ok) { Rec.lost = true; Rec.stop(); } else if (r.full) Rec.stop(); }
    }
  },
  sign(kind) {
    const time = el('span'), show = () => { const s = Math.floor(Rec.secs); time.textContent = `${Rec.held ? 'Paused, ' : ''}${kind === 'screen' ? 'Screen' : 'Voice'} ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
    document.body.append(el('div', {id: 'rec'}, el('i'), time, (b => { b.classList.add('hold'); return b; })(btn('\u275a\u275a Pause', () => Rec.hold(!Rec.held))), btn('Stop recording', () => Rec.stop()))); show(); Rec.clock = setInterval(show, 500);
  },
  get secs() { return Rec.ran + (Rec.held ? 0 : (Date.now() - Rec.began) / 1000); },
  still(on) {                                                          // what is paused is simply not in the film
    if (!Rec.rec || Rec.rec.state === 'inactive' || on === Rec.held) return; Rec.ran = Rec.secs; Rec.began = Date.now(); Rec.held = on; on ? Rec.rec.pause() : Rec.rec.resume(); Rec.paint();
    const b = $('#rec .hold'); if (b) b.textContent = on ? '\u25b6 Resume' : '\u275a\u275a Pause';
  },
  async hold(on) { Rec.still(on); Rec.asking = true; await post('/record/hold', {on}); Rec.asking = false; },
  paint() {},                                                         // the open Recorder page: Record while he does not, Stop while he does
  stop() { if (!Rec.rec) Rec.quit = true; else if (Rec.rec.state !== 'inactive') Rec.rec.stop(); },
  async finish() {
    const secs = Rec.secs; clearInterval(Rec.clock); clearInterval(Rec.pulse); $('#rec')?.remove(); Rec.tracks.forEach(t => t.stop()); await Rec.line; Rec.ctx?.close(); Rec.ctx = Rec.meter = Rec.rec = null;
    const lost = Rec.lost, r = await post('/record/end', {id: Rec.id, secs}); Rec.on = false; Rec.paint(); if (APP) await post('/window/show'); if (free()) await open('record'); await tell(lost ? 'The recording stopped early, sir. What was written is kept.' : r.say);
  },
};
// neon tubes: a rounded square, a ring and a symbol, each drawn as a coloured glow with a white-hot line in its middle
const TUBES = {play: '<path d="M42 35v30l26-15z"/>', pause: '<path d="M43 37v26M57 37v26"/>', stop: '<rect x="38" y="38" width="24" height="24" rx="3"/>', dot: '<circle cx="50" cy="50" r="10"/>', mic: '<rect x="44" y="31" width="12" height="22" rx="6"/><path d="M37 47a13 13 0 0 0 26 0M50 60v8"/>'};
function neon(b, symbol, text) {
  if (b.dataset.tube === symbol) return; b.dataset.tube = symbol; b.classList.add('neon');
  const lines = `<rect x="8" y="8" width="84" height="84" rx="11"/><circle cx="50" cy="50" r="29"/><g class="sign">${TUBES[symbol]}</g>`, pic = el('span', {className: 'tube'});
  pic.innerHTML = `<svg viewBox="0 0 100 100" aria-hidden="true"><g class="gas">${lines}</g><g class="core">${lines}</g></svg>`; b.replaceChildren(pic, el('span', {textContent: text}));
}
add('record', 'Recorder', '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>', () => {
  const note = notice(), list = el('div'), tick = (text, on) => { const c = el('input', {type: 'checkbox', checked: on}); return [c, el('label', {className: 'tick'}, c, text)]; };
  const [mic, micRow] = tick('Record my voice too', true), [sound, soundRow] = tick('Record the sound of the PC', true), [hide, hideRow] = tick('Show Jarvis in the recording', false), [smooth, smoothRow] = tick('Smoother movement, less sharp text', false), bar = el('i');
  let last = null; const long = s => s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min` : s >= 60 ? `${Math.floor(s / 60)} min ${s % 60} s` : `${s} s`;
  const fill = async () => {
    const r = await get('/record/state'); if (!r) { note.textContent = OLD; return; } const now = r.recordings.map(x => x.id).join(); if (now === last) return; last = now;
    list.replaceChildren(...r.recordings.map(x => { const play = el(x.kind === 'screen' ? 'video' : 'audio', {controls: true, preload: 'metadata', src: '/record/play/' + x.id}); play.setAttribute('aria-label', x.title);
      const link = (text, run) => el('a', {href: '#', className: 'get', textContent: text, onclick: e => { e.preventDefault(); run(); }}), said = el('small'), where = link('Open the Downloads folder', () => post('/record/folder', {file: where.file})); where.hidden = true;
      const down = link('\u2b07 Download to my Downloads folder', async () => { if (down.busy) return; down.busy = true; said.textContent = 'Saving\u2026'; const r = await post('/record/save', {id: x.id}); down.busy = false; said.textContent = r.say; if (r.ok) { where.file = r.file; where.hidden = false; } });
      return el('div', {className: 'sound'}, el('b', {textContent: x.title}), el('small', {textContent: `${x.secs ? long(x.secs) + ', ' : ''}${(x.size / 1e6).toFixed(x.size < 1e7 ? 1 : 0)} MB${x.cut ? ', stopped early' : ''}`}), play,
        el('div', {className: 'tags'}, down, twice('Delete', async () => { note.textContent = (await post('/record/delete', {id: x.id})).say; fill(); })), said, where); }));
  };
  fill(); const buf = new Uint8Array(2048), t = setInterval(() => { if (!Rec.meter) { bar.style.width = '0'; return; } Rec.meter.getByteTimeDomainData(buf); bar.style.width = Math.min(100, Math.max(...buf.map(v => Math.abs(v - 128))) * 1.6) + '%'; }, 100), again_ = setInterval(fill, 2000);
  const go = btn('Record screen', () => Rec.start('screen', mic.checked, hide.checked, smooth.checked, !sound.checked), true), voice = btn('Record voice only', () => Rec.start('voice'), true), halt = btn('Stop recording', () => Rec.stop(), true), rest = btn('', () => Rec.hold(!Rec.held)), now_ = el('p', {className: 'rec-now'});
  neon(go, 'dot', 'Record screen'); neon(voice, 'mic', 'Record voice only'); neon(halt, 'stop', 'Stop recording'); halt.classList.add('hot'); go.classList.add('hot'); now_.setAttribute('role', 'status');
  let idle_ = [], live_ = null; const paint = () => { for (const c of idle_) c.hidden = !!Rec.rec; if (live_) live_.hidden = !Rec.rec && !Rec.on && !Rec.why; const run = !!Rec.rec; go.disabled = voice.disabled = Rec.on && !run; halt.hidden = rest.hidden = !run; if (bar.parentNode) bar.parentNode.hidden = !run; neon(rest, Rec.held ? 'play' : 'pause', Rec.held ? 'Resume' : 'Pause'); now_.textContent = run ? (Rec.held ? 'Paused. Nothing is being recorded.' : 'Recording now.') : Rec.on ? 'Starting\u2026' : Rec.why || ''; };
  paint(); Rec.paint = paint;
  const card = (title, ...kids) => el('section', {className: 'rec-card'}, el('h3', {textContent: title}), ...kids), idle = [card('Record my screen', micRow, soundRow, hideRow, smoothRow, go), card('Record only my voice', el('small', {textContent: 'No picture, just the microphone.'}), voice)];
  const run_ = card('Recording', now_, el('div', {className: 'meter', title: 'How loud it is'}, bar), el('div', {className: 'rec-row'}, rest, halt)), mine_ = card('My recordings', note, list); idle_ = idle; live_ = run_; paint();
  return {draw: [...idle, run_, mine_,
    hint('Press Record screen: I hide, and your whole screen is recorded. Pause and Stop stay at the top of your screen; you see them, the film does not. Press Stop when you are done, and the film appears here. Close what nobody should see first. Everything stays on this PC. Say \u201crecord my voice\u201d and \u201cJarvis, stop recording\u201d. Tell people when you record them. Netflix and other paid films record as a black picture.')], leave: () => { clearInterval(t); clearInterval(again_); if (Rec.paint === paint) Rec.paint = () => {}; }};
}, 'films');

// ---- ENTERTAINMENT: streaming, sports and music, in a window he places but never controls --------------
let shows = null; const loadShows = async () => shows ||= await get('/web/shows'); loadShows();
const showOf = t => shows?.called[t.toLowerCase().replace(/\+/g, ' plus').replace(/^the\b/, '').replace(/[^a-z0-9]/g, '')];
add('fun', 'Entertainment', '<rect x="2" y="5" width="20" height="13" rx="2"/><path d="m10 9 5 2.500-5 2.500zM8 21h8"/>', () => {
  const what = input('What to look for', {placeholder: 'a film, a song, a team'}), where = el('select'), list = el('div'), note = notice(); where.setAttribute('aria-label', 'Where to look');
  loadShows().then(r => { if (!r) { note.textContent = OLD; return; }
    where.replaceChildren(...r.shows.map(s => el('option', {value: s.id, textContent: s.name, selected: s.id === 'youtube'})));
    list.replaceChildren(...r.groups.flatMap((g, i) => [el('h3', {textContent: g}), el('div', {className: 'tags'}, ...r.shows.filter(s => s.group === i).map(s => btn(s.name, () => Web.open({show: s.id}))))])); });
  const go = () => { if (where.value) Web.open({show: where.value, words: what.value}); }; where.onchange = go;      // a service picked from the list opens at once, with the search if there is one
  return [el('form', {onsubmit: e => { e.preventDefault(); go(); }}, el('div', {className: 'line'}, what, el('button', {textContent: 'Find'})), where), note, list,
    hint('Sign in once to each, by yourself. Paid services need your own subscription. I only place the window: I cannot see or press anything in it. Say \u201cwatch Netflix\u201d, \u201cplay jazz on Spotify\u201d or \u201cclose the browser\u201d.')];
}, 'sims');

// ---- WHAT THE MICROPHONE HEARD -----------------------------------------------------------------------------
add('hearing', 'My hearing', '<path d="M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4"/>', () => {
  const last = hint(''), sound = hint(''), where = hint(''), before = box(); LocalEars.ready().then(r => { where.textContent = r.own ? 'I understand your words on this PC. They never leave it, and I need no internet for it.' : `I understand your words through Google, over the internet, because ${r.why}.`; }); last.id = 'heard';
  const fill = () => {
    last.textContent = Ears.said ? `The microphone last heard: \u201c${Ears.said.text}\u201d` : 'The microphone has heard nothing yet.';
    sound.textContent = Mic.cleaning ? `Noise cancelling is on: ${Mic.cleaning}.` : 'Noise cancelling starts when I listen.';
    before.replaceChildren(...Ears.heard.map(h => row(`\u201c${h.text}\u201d`, h.other?.length ? `Chrome also guessed: ${h.other.join(' / ')}` : '')));
  };
  const t = setInterval(fill, 500); fill();
  return {leave: () => clearInterval(t), draw: [last, before, sound, where, hint('These are your last ten sentences, as the microphone brought them. They are kept nowhere: when I close, they are gone. You can talk over me at any time, or say stop.')]};
}, 'settings');

// ---- THE WORDS -----------------------------------------------------------------------------------------
const P = '^\\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|would you|will you)[\\s,]+)*', Z = '(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', R = s => new RegExp(P + s + Z, 'is');
const free = () => !$('#stages').firstElementChild;
route('good morning', R("(?:good morning|(?:give me |read me |what(?:'s| is) )?(?:my |the |a )?(?:morning |daily )?briefing|brief me)"), () => briefing());
const SITE = {'clone voice': 'clonevoice', clonevoice: 'clonevoice', artistly: 'artistly', 'video express': 'videoexpress', videoexpress: 'videoexpress'}, SITES_ = '(clone ?voice|artistly|video ?express)(?:\\s*(?:\\.|dot)\\s*(?:ai|a i|app))?';
const siteOf = t => SITE[t.toLowerCase()] || t.toLowerCase().replace(' ', '');
route('open site', R('(?:(?:open|start|launch|use|show me|go to)\\s+)?' + SITES_), m => Web.open({site: siteOf(m[1])}));
route('pause recording', R('(pause|hold|resume|continue|unpause|go on with|carry on)(?: the| my| with the)?(?: screen| voice)? ?(?:recording|recorder)'), async m => { if (!Rec.rec) return tell('I am not recording, sir.'); await Rec.hold(/pause|hold/i.test(m[1]) && !/^un/i.test(m[1])); });
route('stop recording', R('(?:stop|end|finish)(?: the| my)?(?: screen| voice)? ?(?:recording|recorder)'), async () => { if (!Rec.on) return tell('I am not recording, sir.'); const asked = !Rec.rec; Rec.stop(); if (asked) await tell('Press Cancel in the box, sir. Nothing is being recorded.'); });
route('record screen', R('(?:start (?:a |the )?)?(?:record|recording|capture)(?:ing)?(?: of)? (?:my |the )?(?:pc |computer )?(?:screen|desktop|display)|(?:start |make |take )?(?:a |the )?screen (?:record(?:ing|er)?|capture)'), () => Rec.start('screen', true));
route('record voice', R('(?:start (?:a |the )?)?(?:record|recording)(?:ing)? (?:my |a |the |some )?(?:voice|audio|voice (?:memo|note|recording))|(?:start |make |take |open )?(?:a |the |new )*voice (?:record(?:ing|er)|memo|note)'), () => Rec.start('voice'));
route('watch', R('(?:(?:open|start|launch|use|go to|watch|play|put on|turn on|listen to|show me|find|search|search for|look for)\\s+)?(?:(.+?)\\s+(?:on|in|with|using)\\s+)?(.+?)'), async (m, text) => {
  await loadShows(); const show = showOf(m[2]); if (!show || m[1] && !/^\W*(?:\w+[\s,]+){0,4}?(?:watch|play|put on|listen to|show me|find|search|look for)\b/i.test(text)) return false;
  await Web.open({show, words: (m[1] || '').replace(/^for\s+/i, '')});
});
route('work in site', new RegExp(P + '(?:in|with|on|using) ' + SITES_ + '[\\s,:]+(.+)$', 'is'), async m => { if (await Web.open({site: siteOf(m[1])}, true)) await Takeover.ask(m[2].trim(), 'browser'); });
route('make in site', new RegExp(P + '((?:make|create|write|generate|design|draw)\\b.+?) (?:in|with|on|using) ' + SITES_ + Z, 'is'), async m => { if (await Web.open({site: siteOf(m[2])}, true)) await Takeover.ask(m[1].trim(), 'browser'); });
route('work in browser', new RegExp(P + '(?:in (?:the|your) browser|on (?:this|the) (?:page|website|site))[\\s,:]+(.+)$', 'is'), async m => { if (!Web.on) return false; await Takeover.ask(m[1].trim(), 'browser'); });
route('close browser', R('(?:close|hide|leave) (?:the |your )?(?:browser|website|web studio|tv|show|movie|film|music|entertainment)'), async () => { if (!Web.on) return false; Web.close(); await tell('Closed, sir. You stay signed in.'); });
route('hide me', R('(?:hide|minimi[sz]e) (?:yourself|jarvis|the window|the screen|window)|go away|(?:show|see|switch to|go to)(?: me)? (?:the |my )?(?:pc|computer|desktop)(?: screen| display)?'), async () => { if (!APP) return false; await post('/window/hide'); });
route('float', R('(?:go )?(?:full ?screen|float(?: on (?:my|the) (?:desktop|screen))?|(?:exit|leave|close) full ?screen|(?:be |get |go )?small(?:er)?|stretch(?: out)?)'), async m => { if (!APP) return false; const now = (await get('/window/state'))?.full, want = !/float|exit|leave|close|small/i.test(m[0]); if (now !== want) $('#frame button').click(); });
route('night', R('(?:turn on |switch to |go to )?(?:the )?(night|dark|day|light)(?: ?time)?(?: mode| display| screen)?(?: on)?'), m => { if (!APP) return false; if (/night|dark/i.test(m[1]) !== Desk.night) $('#night').click(); });
route('show me', R('(?:show yourself|come back|come here|wake up)'), async () => { if (!APP) return false; await post('/window/show'); });
route('health', R("(?:(?:run|do|start)\\s+)?(?:a |the |your )?(?:full |quick |routine )?(?:health|system|systems|self|menu)[- ]?(?:check|test|diagnostics?)(?: up)?|(?:run )?diagnostics|check (?:yourself|everything|(?:all )?(?:the |your )?(?:menus?|systems?))|(?:is|are) (?:everything|you|all systems) (?:working|ready|ok|okay|ready to go)"), async () => {
  const mine = ++turn; cut(); show(''); status('thinking', 'checking every part'); report = await checkAll();
  if (mine !== turn) return; if (free()) await open('health'); await tell(report.say); report = null;
});
route('timer', R('(?:(?:set|start|make|give me)\\s+)?(?:an?\\s+|the\\s+|another\\s+)?((?:(?!\\b(?:cancel|stop|delete|what|how)\\b).){0,50}\\btimer\\b.*\\d.*|(?:(?!\\b(?:cancel|stop|delete|what|how)\\b).){0,50}\\btimer\\s+for\\s.+|(?:\\d+|\\w+)[- ](?:second|minute|hour)\\s+(?:\\w+\\s+)?timer.*)'), async m => { await tell((await post('/remind/add', {text: m[1], kind: 'timer'})).say); });
route('remind me', R('(?:set (?:a|me a) reminder|remind me)\\b\\s*(.*)'), async m => { await tell((await post('/remind/add', {text: m[1]})).say); });
route('what did you hear', R('(?:what|tell me what|show me what) (?:did|have) (?:you|the (?:mic|microphone)) (?:just )?(?:hear|heard)(?: me say)?'), async () => {
  Ears.heard = Ears.heard.filter(h => !/^\W*(?:\w+ )?(?:show me |tell me )?what (?:did|have) (?:you|the)\b.*\bhear/i.test(h.text)); Ears.said = Ears.heard[0]; if (free()) await open('hearing'); await tell(Ears.said ? 'Here is what I heard, sir.' : 'I have heard nothing yet, sir.'); });
route('my reminders', R("(?:(?:what are|what's|show me|read me|list|tell me|do i have)\\s+)?(?:any |my |the )?(?:reminders|timers)(?: (?:do i have|are set|today))?"), async () => { if (free()) open('reminders'); await tell((await get('/remind/list') || LOST).say); });
route('cancel reminder', R('(?:cancel|delete|clear|stop) (?:(all)(?: (?:of )?(?:my|the))?|my|the|that) (timer|reminder)s?(?: (?:to|about|for) (.+?))?'), async m => { const r = await post('/remind/cancel', {which: m[1] ? 'all' : m[3] || '', kind: m[2].toLowerCase()}); if (!r.ok && free()) open('reminders'); await tell(r.say); });
route('write story', R("(?:write|make up|create|draft)(?: me)? (?:an? |the )?(?:(?:new|short|kids'?|kid's|children'?s|bedtime|little)\\s+)*(?:story|script|story script)(?: script)?(?: (?:about|on|where|of|for|called)\\s+(.+?))?"), async m => { m[1] ? await writeStory(m[1]) : (open('story'), await tell('What is it about, sir?')); });
route('film story', R('(?:film|animate|make (?:a |the )?(vertical )?(?:film|movie|video)s? (?:of|from|out of)|turn) (?:the|this|that|my) (?:story|script)(?: into (?:a |an )?(vertical )?(?:film|movie|video))?'), m => filmStory('', !!(m[1] || m[2])));
route('narrate story', R('(?:narrate|read aloud|make (?:a |the )?narration (?:of|for)|record) (?:the|this|that|my) (?:story|script)(?: aloud)?'), () => narrateStory());
route('narrate', R('(?:narrate|(?:make|create|record|generate) (?:me )?(?:an? |the )?(?:narration|voice ?over)(?: (?:of|for|saying|that says))?)[\\s:,]+(.+)'), m => makeSound({kind: 'voice', text: m[1]}));
route('sound effect', R('(?:make|create|generate|give me|i need)(?: me)? (?:an? |the |some )?(?:sound effects?|sfx|sounds?)(?: (?:of|for|like))?\\s+(.+)'), m => makeSound({kind: 'effect', text: m[1]}));
route('the sound effect', R('(?:make|create|generate|give me|i need)(?: me)? (?:an? |the |some )?(.+?) (?:sound effects?|sfx)'), m => makeSound({kind: 'effect', text: m[1]}));
route('music', R('(?:make|create|compose|generate|write)(?: me)? ((?:an? |the |some )?(?:(?!\\b(?:video|film|movie|story|script|simulation|note|reminder)\\b)[\\w\'-]+ ){0,6}?(music|song|tune|melody|jingle|soundtrack|lullaby|beat)\\b(?:.*))'), m => makeSound({kind: /song|jingle|lullaby/i.test(m[2]) && !/instrumental|without (?:singing|words)|no (?:singing|vocals)/i.test(m[1]) ? 'song' : 'music', text: m[1]}));
route('stop sound', R('(?:stop|cancel) (?:making |the )*(?:music|song|sound(?: effect)?|narration)'), async () => { const p = [...document.querySelectorAll('#sheet audio')].filter(a => !a.paused); p.forEach(a => a.pause()); if (!p.length) await tell((await post('/sound/stop')).say); });
route('youtube ideas', R('(?:(?:give me|suggest|what are|find me|any)\\s+)?(?:some |a few |new )*(?:youtube )?(?:video|youtube|channel) ideas(?: (?:for|on) (?:my |the )?(.+?)(?: channel)?)?'), async m => { const mine = ++turn; status('thinking', 'about your channel'); const r = await post('/youtube/ideas', {which: m[1] || ''}); if (r.none && free()) open('youtube'); if (mine === turn) await tell(r.say); });
route('youtube stats', R("(?:(?:how(?:'s| is| are)|what are|show me|give me|check)\\s+)?(?:my |the )?(?:(.+?)\\s+)?(?:youtube|channels?)(?:'s)? ?(?:stats|statistics|numbers|views|channels?|doing)?(?: doing)?"), async (m, text) => { if (!/stat|number|view|doing/i.test(text)) return false; const mine = ++turn; status('thinking', 'asking YouTube'); const r = await post('/youtube/stats', {which: m[1] || ''}); if (r.none && free()) open('youtube'); if (mine === turn) await tell(r.say); });
route('what do you know', R('(?:what|tell me what) do you (?:know|remember) about me|what (?:have i told you|do you know) about (?:me|myself)'), async () => { if (free()) open('memory'); await tell((await get('/memory/facts') || LOST).say); });
route('forget', R('forget (?:that|about|what i said about|what) (.+)'), async () => { if (free()) open('memory'); await tell('Press Forget beside it, sir, so that I lose the right one.'); });
route('trip', R("(?:(?:open|show me|start|turn on|tell me about|what are|what's)\\s+)?(?:my |the )?(?:\\w+ )?trip(?: (?:mode|details|plans?|info))?(?: on)?"), async () => { if (free()) open('trip'); await tell((await get('/memory/trip') || LOST).say); });
route('find file', R("(find|locate|look for|search for|where(?:'s| is| are| did i (?:put|save)))\\s+(?:me\\s+)?(.+)"), async (m, text) => {
  const fileish = /\b(?:files?|folder|pdf|video|videos|picture|pictures|photos?|images?|thumbnails?|screenshots?|documents?|songs?|audio|recordings?|spreadsheet|scripts?|projects?|download(?:s|ed)?)\b/i.test(m[2]);
  if (!fileish && !/^(?:find|locate)/i.test(m[1])) return false;    // "where is my flight" is a question, not a search
  status('thinking', 'looking through your files');
  const r = await post('/find/files', {q: m[2]});
  if (!r.files?.length && !fileish) return false;
  if (r.files?.length && free()) { looked = r; await open('finder'); }
  await tell(r.say);
});
Hud.openByName();
route('open', R('(open|launch|start|run|show me)(?: up)?\\s+(?:the |my )?(.+?)(?: page| app| program)?'), async (m, text) => {
  const what = m[2].trim();
  if (/^show/i.test(m[1]) || what.split(/\s+/).length > 4 || window.Lab?.named(text) || /https?:|\b(?:simulation|puzzle|film|story|and)\b/i.test(what)) return false;
  const r = await post('/find/app', {name: what});
  if (r.missing && !/^(?:open|launch)/i.test(m[1])) return false;
  await tell(r.say);
});

// new files on the disk but an older Jarvis still running: say so, and offer the restart when he knows how
async function reborn(note) {
  const r = await post('/update/restart'); note.textContent = r.say; if (!r.restart) return;
  await new Promise(f => setTimeout(f, 2500)); for (let i = 0; i < 60 && !await get('/update/state'); i++) await new Promise(f => setTimeout(f, 500)); location.reload();
}
Menu.reborn = reborn; Menu.lamps = lamps;
get('/update/state').then(s => {
  if (!s || s.stale === false) return;
  const text = el('span', {textContent: s.stale ? 'I have been upgraded, sir. Restart me to use the new parts.' : OLD});
  text.setAttribute('role', 'status');
  document.body.append(el('div', {id: 'stale'}, text, ...(s.stale ? [btn('Restart now', () => reborn(text), true)] : [])));
});

const after = (() => { try { const a = JSON.parse(sessionStorage.getItem('jarvis-after')); sessionStorage.removeItem('jarvis-after'); return a; } catch { return null; } })();
if (after) open(after.page).then(() => show(after.words));
})();
