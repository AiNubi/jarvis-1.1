// THE NEW INTERFACE: hiding the menu, hiding everything, and the page where a hologram is chosen.
(() => {
const {el, hint, open, add} = Menu.kit, body = document.body, reveal = $('#reveal');

// ---- ONLY THE HOLOGRAM ---- his words appear while he speaks and a little after; a small button, Escape or "show everything" brings the rest back
let timer = 0;
const clean = () => body.classList.contains('clean');
function linger() { if (!clean()) return; body.classList.add('words'); clearTimeout(timer); timer = setTimeout(function done() { if (Mouth.talking) timer = setTimeout(done, 1200); else body.classList.remove('words'); }, 7000); }
function bare(on) { if (on) Menu.shut(); body.classList.toggle('clean', on); reveal.hidden = !on; body.classList.remove('words'); if (on) { window.Hologram?.rest(); reveal.focus({preventScroll: true}); } }
$('#clean').onclick = () => bare(true); reveal.onclick = () => bare(false);
new MutationObserver(linger).observe($('#answer'), {childList: true, characterData: true, subtree: true});
addEventListener('keydown', e => {
  if (e.key === 'F2') { e.preventDefault(); if (e.shiftKey) bare(!clean()); else { if (clean()) bare(false); Menu.reveal(!Menu.shown); } }
  else if (e.key === 'Escape' && clean() && !Mouth.talking && !Menu.state.page) bare(false);
}, true);

// ---- THE HOLOGRAMS ----
add('hologram', 'Holograms', '<path d="M5 20h14M8 20l-2-6M16 20l2-6"/><path d="m12 3 5 3v5l-5 3-5-3V6z"/>', () => {
  const H = window.Hologram, list = el('div', {className: 'samples'}), note = el('p', {className: 'hint', textContent: H ? 'Click a sample and he becomes it at once.' : 'Holograms need 3D graphics, which this browser does not give.'}); note.setAttribute('role', 'status');
  const cards = (H?.designs || []).map(d => {
    const c = el('canvas'), b = el('button', {type: 'button', onclick: () => pick(d.id)}, c, el('b', {textContent: d.name}), el('small', {textContent: d.about})); b.dataset.design = d.id; c.setAttribute('aria-hidden', 'true'); return [d.id, c, b];
  });
  const mark = () => cards.forEach(([id, , b]) => b.setAttribute('aria-pressed', String(id === H.chosen)));
  const pick = id => { const d = H.choose(id); note.textContent = `He is now: ${d.name}. I will remember it.`; };
  list.append(...cards.map(c => c[2])); if (H) { mark(); if (body.dataset.rehearsing !== '1') H.rest(); } addEventListener('jarvis-hologram', mark);
  const stop = H && body.isConnected ? setTimeout(() => { if (list.isConnected) halt = H.samples(cards.map(([id, c]) => [id, c])); }, 0) : 0; let halt = null;
  return {leave: () => { clearTimeout(stop); halt?.(); removeEventListener('jarvis-hologram', mark); }, draw: [note, list, hint('Or say \u201cnext hologram\u201d, \u201cshow me the holograms\u201d or \u201cswitch to the black hole\u201d.')]};
});

// ---- THE WORDS ----
const R = s => new RegExp('^\\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|would you|will you)[\\s,]+)*(?:' + s + ')(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', 'i'), THE = '(?:the |your |my |all (?:the |your )?)?';
route('hide menu', R(`(?:hide|close|fold(?: away)?|put away|collapse|remove|turn off) ${THE}menus?(?: bar)?`), () => { cut(); Menu.shut(); Menu.reveal(false); });
route('show menu', R(`(?:show|open|unhide|display|bring back|turn on)(?: me)? ${THE}menus?(?: bar)?`), () => { cut(); if (clean()) bare(false); Menu.reveal(true); });
route('hide all', R('(?:hide|clear) (?:everything|it all|all|(?:all )?(?:the |your )?(?:controls|buttons|interface))|(?:clean|clear|focus) (?:view|mode|screen)|(?:only|just)(?: show)?(?: me)? the hologram'), () => { cut(); bare(true); });
route('show all', R('(?:show|unhide|bring back)(?: me)? (?:everything|it all|(?:all )?(?:the |your )?(?:controls|buttons|interface))(?: back)?|(?:leave|exit|end|stop) (?:clean|clear|focus) (?:view|mode|screen)'), () => { cut(); bare(false); });
route('next hologram', R('(?:(?:show me |give me |use |switch to |change to |try )?(?:the |a )?(?:next|another|different|new)|(?:change|switch) (?:the|your)) hologram'), async () => {
  const H = window.Hologram; if (!H) return false; const i = H.designs.findIndex(d => d.id === H.chosen), d = H.choose(H.designs[(i + 1) % H.designs.length].id); await tell(`${d.name}, sir.`);
});
route('holograms', R(`(?:(?:show me|show|open|see|choose|pick|select|change)\\s+)?${THE}hologram(?:s| page| menu| samples| gallery| choices| designs)(?: page)?`), async () => { if ($('#stages').firstElementChild) return false; await open('hologram'); });
route('hologram', R('(?:(?:use|show|show me|try|pick|choose|select|be|become|turn into|switch to|change to|(?:switch|change|set|turn) (?:the |your )?hologram (?:to|into))\\s+)(.+?)'), async (m, text) => {
  const H = window.Hologram; if (!H || /\b(?:interface|look|theme|skin|style)\b/i.test(text) || !/\bhologram\b|^\W*(?:\w+[\s,]+){0,3}?(?:become|turn into|switch to|change to)\b/i.test(text)) return false;
  const what = m[1].replace(/\b(?:the|a|an|hologram)\b/gi, ' ').trim(), d = what.split(/\s+/).length <= 3 && H.designs.find(d => d.words.test(what)); if (!d) return false;
  H.choose(d.id); await tell(`${d.name}, sir.`);
});
// ---- HIS MENU BY VOICE ---- every page opens and closes by its name, and what stands on an open page can be pressed, in the words people really use
const ASK = '^\\W*(?:(?:hey|ok|okay|now|so|and|then|please|just|jarvis|sorry|can you|could you|would you|will you|can we|let\'?s|i (?:want|need|would like|\'d like) (?:you )?to|i\'d like (?:you )?to|go ahead and)[\\s,]+)*', DONE = '(?:[\\s,]+(?:please|now|again|for me|jarvis|sir|thanks|thank you|right now))*\\W*$', S = s => new RegExp(ASK + s + DONE, 'i');
const ALSO = {recorder: 'record', recording: 'record', recordings: 'record', 'screen recorder': 'record', trip: 'trip', briefing: 'briefing', reminder: 'reminders', timers: 'reminders', calls: 'phone', phone: 'phone', message: 'texts', messages: 'texts', texts: 'texts', text: 'texts', film: 'films', 'film maker': 'films', 'film studio': 'films', 'video maker': 'films', videos: 'library', films: 'library', story: 'story', stories: 'story', sound: 'sound', sounds: 'sound', music: 'sound', objects: '3D objects',
  simulation: 'sims', web: 'web', website: 'web', websites: 'web', 'you tube': 'youtube', note: 'notes', files: 'finder', apps: 'finder', 'file finder': 'finder', hologram: 'hologram', microphone: 'hearing', hearing: 'hearing', health: 'health', adult: 'adult', setting: 'settings', options: 'settings'}; ALSO.objects = 'objects';
Object.assign(ALSO, {'movie maker': 'films', 'make a movie': 'films', 'make film': 'films', 'make films': 'films', movie: 'films', 'make a video': 'films', 'film page': 'films', movies: 'library', 'film library': 'library', 'films library': 'library', 'video library': 'library', 'music studio': 'sound', music: 'sound', songs: 'sound', 'sound effects': 'sound',
  'story maker': 'story', 'story writer': 'story', '3d': 'objects', '3d studio': 'objects', '3d models': 'objects', sculptures: 'objects', 'simulation lab': 'sims', timer: 'reminders', alarms: 'reminders', 'my day': 'briefing', 'web page': 'web', browser: 'web', call: 'phone', telephone: 'phone', headlines: 'news', papers: 'news',
  'app finder': 'finder', programs: 'finder', 'app list': 'finder', documents: 'finder', 'voice recorder': 'record', 'take over': 'hands', takeover: 'hands', 'health check': 'health', preferences: 'settings', configuration: 'settings', movies_: 'library'}); delete ALSO.movies_;
const free = () => !$('#stages').firstElementChild, plain = t => t.toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
function pageOf(words) {                                           // "the recorder menu" -> record; exact names first
  const all = Object.fromEntries([...document.querySelectorAll('#menu button')].map(b => [plain(b.textContent), b.dataset.page])), bare_ = t => t.replace(/^(?:(?:the|my|your|that|this|a) )+/, ''), t = plain(words);
  for (const w of [t, bare_(t), bare_(t).replace(/(?: (?:menu|page|panel|section|tab|screen|window|button))+$/, '')]) { const id = all[w] || all['my ' + w] || Object.hasOwn(ALSO, w) && ALSO[w]; if (id) return id; }
  // as the microphone writes it: "3 D objects", "story studios", "sound studio s menu"
  const loose = s => s.replace(/\b(?:three|3) ?d\b/g, '3d').replace(/(?: (?:menu|page|panel|section|tab|screen|window|button))+$/, '').split(' ').map(x => x.length > 3 ? x.replace(/s$/, '') : x).join(' '), l = loose(bare_(t));
  for (const [name, id] of [...Object.entries(all), ...Object.entries(ALSO)]) if (l && loose(bare_(name)) === l) return id;
  return '';
}
const away_ = '(?:close|hide|shut|exit|leave|dismiss|remove|fold|collapse|clear|get rid of|put away|turn off|take away)(?: down| up| away| out of)?', those = '(?:(?:all|of|the|your|my|those|these|that|this|both|open|other) )*';
route('close menus', S(`${away_} ${those}(?:menus?|pages?|panels?|tabs?|boxes|box)(?: bar)?(?: (?:down|away|off))?`), (m, text) => {
  if (!free() && !Menu.state.page && !Menu.shown) return false; cut(); const page = Menu.state.page, one = page && !/menu/i.test(text); Menu.shut(); if (!one) Menu.reveal(false);
});
route('close page', S('(?:(?:close|hide|shut|exit|leave|dismiss|get rid of|put away)(?: down)? (.+?)|go back|close|exit)'), m => {
  const page = Menu.state.page; if (!page || /\badult mode$/i.test(m[1] || '')) return false; if (m[1] && !/^(?:it|this|that|them|those|these|everything|all)$/i.test(m[1]) && pageOf(m[1]) !== page) return false; cut(); Menu.shut();
});
route('pull menu', S(`(?:show|open|bring|pull|get|give|put|see|display|unhide)(?: me)?(?: up| out| back| on| down)? ${those}menus?(?: bar)?(?: (?:up|out|back|on|down))?`), () => { cut(); if (clean()) bare(false); Menu.reveal(true); });
// what fills the screen makes room by itself, unless something is being made there right now
async function room() {
  if (window.Lab?.state.building || window.Lab?.state.shot || [...document.querySelectorAll('.stage .busy')].some(b => b.offsetParent && !b.hidden)) return false;
  if (window.Web?.on) { if (window.Web.show || !window.Takeover?.watching) await Web.close(); } else document.querySelector('#stages .stage .close')?.click();
  return free();
}
// PULL-DOWN LISTS AND CHOICES BY VOICE: "open the list", "choose sound effect", "pick MiniMax H3 online", "set it to twelve scenes". Only on an open page, and only what stands there.
const COUNT = {one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, twelve: 12, fifteen: 15, twenty: 20, thirty: 30, sixty: 60, ninety: 90}, simple = t => plain(t).split(' ').map(w => COUNT[w] ?? w).join(' ').replace(/^the /, '');
const CHOOSE = S('(?:choose|select|pick|use|switch to|change (?:it |that |this )?to|set (?:it |that |this )?to)(?: the| a)? (.+?)(?: (?:option|choice|from the (?:list|menu)|in the (?:list|menu)))?'), lists = () => [...$('#sheet').querySelectorAll('select,.names')].filter(e => e.offsetParent && !e.disabled);
function choice(text) {                                            // what to do for these words, or null
  const m = CHOOSE.exec(text); if (!m || !Menu.state.page || !free()) return null; const want = simple(m[1]), all = [];
  for (const s of lists()) {
    if (s.matches('select')) for (const o of s.options) all.push([simple(o.textContent), () => { s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true})); return o.textContent; }]);
    else for (const n of s.names || []) all.push([simple(n), () => { s.value = n; s.dispatchEvent(new CustomEvent('chosen', {bubbles: true})); return ''; }]);
  }
  for (const p of $('#sheet').querySelectorAll('label.pick')) if (p.offsetParent) all.push([simple(p.querySelector('b')?.textContent || p.textContent), () => { p.click(); return p.querySelector('b')?.textContent || ''; }]);
  const whole = all.filter(([t]) => t === want), start = want.length > 2 ? all.filter(([t]) => t.startsWith(want)) : [], got = whole.length ? whole : start.length ? start : want.length > 3 ? all.filter(([t]) => (' ' + t + ' ').includes(' ' + want + ' ')) : [];
  return got.length ? {several: got.length > 1 && !whole.length, run: got[0][1]} : null;
}
route('choose', CHOOSE, async (m, text) => {
  const c = choice(text); if (!c) return false; cut();
  if (c.several) { await tell('There are several like that, sir. Say the whole name, please.'); return; }
  const name = c.run(); document.dispatchEvent(new MouseEvent('mousedown')); if (name) show(`${name}, sir.`);
});
const LIST = S('(?:open|show|pull down|drop down|unfold|expand)(?: me)?(?: up| down)? (?:the |that |this )?(first |second |third |fourth |last )?(?:pull ?down|drop ?down|list|choices|options)(?: (?:menu|list|box))?');
route('open list', LIST, m => {
  if (!Menu.state.page || !free()) return false; const all = lists(); if (!all.length) return false; cut();
  const w = (m[1] || '').trim().toLowerCase(), e = w === 'last' ? all.at(-1) : all[{second: 1, third: 2, fourth: 3}[w] || 0]; if (!e) return false;
  e.scrollIntoView({block: 'nearest'}); if (e.matches('select')) e.dispatchEvent(new MouseEvent('mousedown', {bubbles: true, cancelable: true})); else e.click();
});
// registered by skills.js, after the sentences that do more than open a page ("show me my trip" also reads it)
const openByName = () => route('open page', S('(open|show|go|take|switch|bring|pull|give|get|see|start|display)(?: me)?(?: up| back| out| over)?(?: to| into)? (.+?)(?: (?:up|out))?'), async (m, text) => {
  if (/\b(?:app|program)\b/i.test(m[2])) return false; const id = pageOf(m[2]); if (!id) return false;
  if (!free() && !await room()) { await tell('I am still at work here, sir. Say \u201cclose it\u201d first; then I can open that.'); return; }
  cut(); if (clean()) bare(false); await open(id);
});
// "press Save to Downloads", "tick hide Jarvis": only what is on the open page. Anything that deletes, or forgets, stays yours.
route('press', S('(press|click(?: on)?|tap|push|hit|tick|untick|check|uncheck)(?: on)? (?:the |that )?(.+?)(?: (?:button|box|option))?'), async m => {
  if (!Menu.state.page || !free()) return false; const want = plain(m[2]), sheet = $('#sheet'), tick = /tick|check/i.test(m[1]);
  const all = [...sheet.querySelectorAll('button,label.tick')].filter(e => e.offsetParent && !e.disabled).map(e => [plain(e.textContent), e]).filter(([t]) => t && (t === want || want.length > 3 && t.startsWith(want))), exact = all.filter(([t]) => t === want), got = exact.length ? exact : all;
  if (!got.length) return false; const [name, e] = got[0], box = e.matches('label') && e.querySelector('input');
  if (/\b(?:delete|forget|erase|remove|send|call|pay|buy|upload|publish|adult|go ahead)\b/.test(name)) { await tell('That one I leave to your own hand, sir.'); return; }
  if (new Set(got.map(g => g[0])).size > 1 || got.length > 1) { await tell('There are several like that, sir. Please press the one you mean.'); return; }
  cut(); if (box) { const on = !/^un/i.test(m[1]); if (!tick || box.checked !== on) box.click(); } else e.click();
});
// which page a sentence asks for; whether it closes one; which button of the open page it names. For Typing: these stay orders while he types.
const OPENS = S('(?:open|show|go|take|switch|bring|pull|give|get|see|start|display)(?: me)?(?: up| back| out| over)?(?: to| into)? (.+?)(?: (?:up|out))?'), SHUTS = S(`(?:${away_} ${those}(?:menus?|pages?|panels?|tabs?|windows?)|(?:close|exit|leave|shut)(?: (?:it|this|that))?)`), CLOSES = S('(?:close|exit|leave|shut)(?: down)? (.+?)');
const titles = () => [...document.querySelectorAll('#menu button')].map(b => [plain(b.textContent), b.dataset.page]);
const named = text => titles().find(([t]) => t === plain(text.replace(/^\W*(?:(?:jarvis|please|the|my)[\s,]+)+/i, '')))?.[1] || '';
const asked = text => { const m = OPENS.exec(text); return m && !/\b(?:app|program)\b/i.test(m[1]) ? pageOf(m[1]) : named(text); };
const opens = text => { const m = OPENS.exec(text); return /^\W*(?:please |can you |could you )?(?:open|go to)\b/i.test(text) && !!m && !!pageOf(m[1]); };
const closes = text => SHUTS.test(text) || !!Menu.state.page && pageOf(CLOSES.exec(text)?.[1] || '') === Menu.state.page;
const button = text => { const t = plain(text); return t.includes(' ') && [...$('#sheet').querySelectorAll('button')].some(b => b.offsetParent && !b.disabled && plain(b.textContent) === t) ? t : ''; };
route('page name', S('(?:the |my )?[a-z0-9][a-z0-9 ]{2,24}'), async (m, text) => { const id = named(text); if (!id || !free() || !plain(text).includes(' ')) return false; cut(); if (clean()) bare(false); await open(id); });      // "Story studio." is enough
window.Hud = {asked, opens, closes, button, choice, lists: text => LIST.test(text), bare, openByName, get clean() { return clean(); }};
})();
