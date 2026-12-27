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
const R = s => new RegExp('^\\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|would you|will you)[\\s,]+)*' + s + '(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', 'i'), THE = '(?:the |your |my |all (?:the |your )?)?';
route('hide menu', R(`(?:hide|close|fold(?: away)?|put away|collapse|remove|turn off) ${THE}menus?(?: bar)?`), () => { cut(); Menu.shut(); Menu.reveal(false); });
route('show menu', R(`(?:show|open|unhide|display|bring back|turn on)(?: me)? ${THE}menus?(?: bar)?`), () => { cut(); if (clean()) bare(false); Menu.reveal(true); });
route('hide all', R('(?:hide|clear) (?:everything|it all|all|(?:all )?(?:the |your )?(?:controls|buttons|interface))|(?:clean|clear|focus) (?:view|mode|screen)|(?:only|just)(?: show)?(?: me)? the hologram'), () => { cut(); bare(true); });
route('show all', R('(?:show|unhide|bring back)(?: me)? (?:everything|it all|(?:all )?(?:the |your )?(?:controls|buttons|interface))(?: back)?|(?:leave|exit|end|stop) (?:clean|clear|focus) (?:view|mode|screen)'), () => { cut(); bare(false); });
route('next hologram', R('(?:(?:show me |give me |use |switch to |change to |try )?(?:the |a )?(?:next|another|different|new)|(?:change|switch) (?:the|your)) hologram'), async () => {
  const H = window.Hologram; if (!H) return false; const i = H.designs.findIndex(d => d.id === H.chosen), d = H.choose(H.designs[(i + 1) % H.designs.length].id); await tell(`${d.name}, sir.`);
});
route('holograms', R(`(?:(?:show me|show|open|see|choose|pick|select|change)\\s+)?${THE}hologram(?:s| page| menu| samples| gallery| choices| designs)(?: page)?`), async () => { if ($('#stages').firstElementChild) return false; await open('hologram'); });
route('hologram', R('(?:(?:use|show|show me|try|pick|choose|select|be|become|turn into|switch to|change to|(?:switch|change|set|turn) (?:the |your )?hologram (?:to|into))\\s+)(.+?)'), async (m, text) => {
  const H = window.Hologram; if (!H || !/\bhologram\b|^\W*(?:\w+[\s,]+){0,3}?(?:become|turn into|switch to|change to)\b/i.test(text)) return false;
  const what = m[1].replace(/\b(?:the|a|an|hologram)\b/gi, ' ').trim(), d = what.split(/\s+/).length <= 3 && H.designs.find(d => d.words.test(what)); if (!d) return false;
  H.choose(d.id); await tell(`${d.name}, sir.`);
});
window.Hud = {bare, get clean() { return clean(); }};
})();
