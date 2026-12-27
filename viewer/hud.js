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
const free = () => !$('#stages').firstElementChild, plain = t => t.toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim();
function pageOf(words) {                                           // "the recorder menu" -> record; exact names first
  const all = Object.fromEntries([...document.querySelectorAll('#menu button')].map(b => [plain(b.textContent), b.dataset.page])), bare_ = t => t.replace(/^(?:(?:the|my|your|that|this|a) )+/, ''), t = plain(words);
  for (const w of [t, bare_(t), bare_(t).replace(/ (?:menu|page|panel|section|tab|screen|window)$/, '')]) { const id = all[w] || all['my ' + w] || Object.hasOwn(ALSO, w) && ALSO[w]; if (id) return id; }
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
// registered by skills.js, after the sentences that do more than open a page ("show me my trip" also reads it)
const openByName = () => route('open page', S('(open|show|go|take|switch|bring|pull|give|get|see|start|display)(?: me)?(?: up| back| out| over)?(?: to| into)? (.+?)(?: (?:up|out))?'), async (m, text) => {
  if (/\b(?:app|program)\b/i.test(m[2])) return false; const id = pageOf(m[2]); if (!id) return false;
  if (!free() && window.Web?.show) await Web.close();                // YouTube or a website makes room by itself
  if (!free()) { await tell('Say \u201cclose it\u201d first, sir; then I can open that.'); return; }
  cut(); if (clean()) bare(false); await open(id);
});
// "press Save to Downloads", "tick hide Jarvis": only what is on the open page. Anything that deletes, or forgets, stays yours.
route('press', S('(press|click(?: on)?|tap|push|hit|tick|untick|check|uncheck)(?: on)? (?:the |that )?(.+?)(?: (?:button|box|option))?'), async m => {
  if (!Menu.state.page || !free()) return false; const want = plain(m[2]), sheet = $('#sheet'), tick = /tick|check/i.test(m[1]);
  const all = [...sheet.querySelectorAll('button,label.tick')].filter(e => e.offsetParent && !e.disabled).map(e => [plain(e.textContent), e]).filter(([t]) => t && (t === want || want.length > 3 && t.startsWith(want))), exact = all.filter(([t]) => t === want), got = exact.length ? exact : all;
  if (!got.length) return false; const [name, e] = got[0], box = e.matches('label') && e.querySelector('input');
  if (/\b(?:delete|forget|erase|remove|send|call|pay)\b/.test(name)) { await tell('That one I leave to your own hand, sir.'); return; }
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
window.Hud = {asked, opens, closes, button, bare, openByName, get clean() { return clean(); }};
})();
