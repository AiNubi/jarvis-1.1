// HE TYPES FOR YOU. Every box to type in on a menu page has a small microphone: press it and talk, and he writes your words there.
// Or say "type a shy dragon", "type Ana in the name box", "new line", "delete that", "send it". A box for a password never gets one.
(() => {
const sheet = $('#sheet'), BOX = '#sheet textarea,#sheet input[type=text]', el = Menu.kit.el;
let box = null, before = [], after = [], mine = false, tired = 0;                         // the box he writes in; what stood there, for "delete that"; did he open the microphone for it?
const boxes = () => [...document.querySelectorAll(BOX)].filter(b => b.getClientRects().length && !b.disabled && !b.readOnly);
const nameOf = b => (b.getAttribute('aria-label') || b.closest('label')?.querySelector('span')?.textContent || b.placeholder || 'box').trim();
const web = b => /\.com|https?:/i.test(b.placeholder), phone = b => b.inputMode === 'tel' || /^\+?[\d ]{6,}$/.test(b.placeholder);

// spoken words, as each kind of box wants them
function fit(b, text) {
  text = text.trim();
  if (web(b)) return text.toLowerCase().replace(/[.!?]+$/, '').replace(/\s*\bdot\b\s*/g, '.').replace(/\s*\b(?:forward )?slash\b\s*/g, '/').replace(/\s*\bat(?: sign)?\b\s*/g, '@').replace(/\s*\b(?:dash|hyphen)\b\s*/g, '-').replace(/\s+/g, '');
  if (phone(b)) { const n = text.replace(/\bplus\b/gi, '+').replace(/\bdouble (\w+)/gi, '$1 $1').replace(/\b(zero|oh|one|two|three|four|five|six|seven|eight|nine)\b/gi, w => ({zero: 0, oh: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9})[w.toLowerCase()]); return n.replace(/[^\d+]/g, ''); }
  return b.matches('textarea') ? text : text.replace(/[.]+$/, '');
}
function set(b, value) { b.value = b.maxLength > 0 ? value.slice(0, b.maxLength) : value; b.dispatchEvent(new Event('input', {bubbles: true})); b.scrollTop = b.scrollHeight; }
function put(b, text) {
  const more = fit(b, text); if (!more) return; before.push([b, b.value]); if (before.length > 30) before.shift(); after = [];
  const old = b.value, tight = web(b) || phone(b) || /(^|\s)$/.test(old); set(b, old + (tight ? '' : ' ') + more); b.focus(); b.setSelectionRange?.(b.value.length, b.value.length);
}
function undo() { while (before.length) { const [b, was] = before.pop(); if (b.isConnected) { after.push([b, b.value]); set(b, was); return true; } } return false; }
function redo() { while (after.length) { const [b, was] = after.pop(); if (b.isConnected) { before.push([b, b.value]); set(b, was); return true; } } return false; }
function change(b, value) { if (value === b.value) return; before.push([b, b.value]); if (before.length > 30) before.shift(); after = []; set(b, value); b.focus(); b.setSelectionRange?.(b.value.length, b.value.length); }

// ---- CHANGING WHAT STANDS THERE ---- each returns true when it was such an order; words that are not in the box make it ordinary text again
const bare = s => s.trim().replace(/^["'\u201c\u2018]+|["'\u201d\u2019.,!?;:]+$/g, '').trim(), NUM = {a: 1, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10};
const tidy = s => s.replace(/[ \t]{2,}/g, ' ').replace(/ +([.,!?;:])/g, '$1').replace(/^[ \t]+|[ \t]+$/gm, '').replace(/\n{3,}/g, '\n\n');
function where(b, words) {                                         // every place where these words stand, whatever the capitals and commas between them
  const w = bare(words).match(/[\p{L}\p{N}'\u2019@./-]+/gu); if (!w) return [];
  const re = new RegExp('(?<![\\p{L}\\p{N}])' + w.map(x => x.replace(/[.*+?^${}()|[\]\\/-]/g, '\\$&').replace(/['\u2019]/g, "['\u2019]")).join('[\\s,.;:!?"-]+') + '(?![\\p{L}\\p{N}])', 'giu'); return [...b.value.matchAll(re)].map(m => [m.index, m.index + m[0].length]);
}
function swap(b, places, make) { let v = b.value; for (const [s, e] of [...places].reverse()) v = v.slice(0, s) + make(v.slice(s, e), v, s) + v.slice(e); change(b, places.length && make('x', '', 1) === '' ? tidy(v) : v); return true; }
const like = (old, now) => /^\p{Lu}/u.test(old) ? now[0].toUpperCase() + now.slice(1) : now;
function drop(b, what, n) {                                        // the last words, sentences, lines
  let v = b.value.trimEnd(); const start = {word: /\s+/g, sentence: /[.!?]["'\u201d\u2019)]*\s+|\n+/g, line: /\n/g, paragraph: /\n\s*\n/g}[what];
  for (let i = 0; i < n && v; i++) { const last = [...v.matchAll(start)].pop(); v = last ? v.slice(0, last.index + last[0].length).trimEnd() : ''; }
  change(b, v); return true;
}
let thinking = false;
async function rewrite(b, order) {
  if (thinking || !b.value.trim()) return; thinking = true; const was = b.value; status('thinking', order); clearTimeout(tired);
  const r = await post('/edits/change', {text: was, order}); thinking = false;
  if (r.ok && b.isConnected && b.value === was) { change(b, b.matches('textarea') ? r.text : r.text.replace(/\s*\n\s*/g, ' ')); show(r.say); } else show(r.ok ? 'You went on typing, sir, so I left it as it is.' : r.say); paint(); if (!box) idle();
}
const EDITS = [
  [() => R('(?:undo|go back|bring (?:it|that) back)(?: (?:that|it))?'), b => undo()], [() => R('redo(?: (?:that|it))?'), b => redo()],
  [() => R('(?:delete|erase|remove|scratch|take (?:out|away)) (?:the |my )?last (?:(a|one|two|three|four|five|six|seven|eight|nine|ten|\\d+) )?(word|sentence|line|paragraph)s?'), (b, m) => drop(b, m[2].toLowerCase(), +m[1] || NUM[m[1]?.toLowerCase()] || 1)],
  [() => R('(?:change|replace|correct|swap) (all |every |each )?(?:the )?(?:words? )?(.+?) (?:to|with|by|into|for) (.+?)(?: (everywhere|every time|in every place))?'), (b, m, sure) => { const at = where(b, m[2]); if (!at.length) return sure(m[2]); const now = bare(m[3]); return swap(b, m[1] || m[4] ? at : at.slice(-1), old => like(old, now)); }],
  [() => R('(?:put|add|insert|write|type) (.+?) (before|after|in front of|behind) (?:the )?(?:words? )?(.+?)'), (b, m, sure) => { const at = where(b, m[3]).slice(-1); if (!at.length) return sure(m[3]); const now = bare(m[1]); return swap(b, at, old => /before|front/i.test(m[2]) ? now + ' ' + old : old + ' ' + now); }],
  [() => R('(?:put|add|insert|write|type) (.+?) (?:at|to|in) the (?:beginning|start|front|top)'), (b, m) => { change(b, bare(m[1]) + ' ' + b.value); return true; }],
  [() => R('(?:capitali[sz]e|(?:put|write) in capitals) (?:the )?(?:words? )?(.+?)'), (b, m, sure) => { const at = where(b, m[1]).slice(-1); return at.length ? swap(b, at, old => old.replace(/(^|\s)(\p{L})/gu, (x, s, c) => s + c.toUpperCase())) : sure(m[1]); }],
  [() => R('(?:delete|erase|remove|scratch|take out) (all |every |each )?(?:the )?(?:words? |sentence )?(.+?)(?: (everywhere))?'), (b, m, sure) => { const at = where(b, m[2]); return at.length ? swap(b, m[1] || m[3] ? at : at.slice(-1), () => '') : sure(m[2]); }],
  [() => R('read (?:it|that|this|the (?:box|text))(?: (?:back|aloud|out loud|to me|back to me))*|what (?:did you (?:write|type)|does it say)'), b => { tell(b.value.trim() || 'The box is empty, sir.'); return true; }],
  [() => R('((?:(?:fix|correct|check|improve) (?:the |my |all the )?(?:spelling|grammar|punctuation|mistakes|typos|text|writing)(?: and (?:the )?(?:spelling|grammar|punctuation))?)|(?:make|turn|translate|put|rewrite|reword|rephrase|shorten|simplify|expand|edit) (?:it|this|that|the text|my text)\\b.*)'), (b, m) => { if (!b.value.trim()) return false; rewrite(b, m[1]); return true; }],
];
function edit(b, text) {
  if (!b?.value && !before.length) return false; const plain = /\b(?:word|words)\b/i.test(text);
  for (const [re, run] of EDITS) { const m = re().exec(text.trim()); if (!m) continue; const did = run(b, m, words => plain ? (show(`I do not see \u201c${bare(words)}\u201d in the box, sir.`), true) : false); if (did) return true; }
  return false;
}
function paint() {
  document.querySelectorAll('.dictate').forEach(k => { const on = !!box && k.parentNode.firstElementChild === box; k.setAttribute('aria-pressed', String(on)); k.title = on ? 'Stop typing for me' : 'Speak, and I type it here'; });
  clearTimeout(tired); if (box) tired = setTimeout(end, 90000);      // you may pause to think; after a minute and a half of silence he stops listening
  if (box) status('typing', 'just speak, and say \u201cdone\u201d when you are finished');
}
function begin(b) {
  if (!b) return false; if (box === b) return true; box = b; before = []; b.focus(); cut();
  if (!Ears.on) { mine = true; Ears.start(false); } paint(); return true;
}
function end() { if (!box) return; box = null; const stop = mine && Ears.on && !Ears.free; mine = false; if (stop) Ears.stop(); paint(); idle(); }
function send(b) { const f = b.form; end(); if (f) f.requestSubmit(); else (b.closest('.line')?.querySelector('button:not(.dictate)') || sheet.querySelector('.go'))?.click(); }

const PLEASE = '^\\W*(?:(?:hey|ok|okay|now|so|and|then|just|please|jarvis|can you|could you|would you|will you|i (?:want|need|would like|\'d like) you to|i\'d like you to|go ahead and)[\\s,]+)*', AFTER = '(?:[\\s,]+(?:please|now|jarvis|sir))*\\W*$', R = s => new RegExp(PLEASE + '(?:' + s + ')' + AFTER, 'i');
const DONE = R("done|i(?:'m| am) (?:done|finished)|that(?:'s| is) (?:all|it)|(?:stop|finish|end) (?:typing|writing|dictation|dictating)"), LINE = R('new (?:line|paragraph)|next line'), UNDO = R('(?:delete|scratch|undo|remove|erase) (?:that|it|the last (?:part|one))'), CLEAR = R('(?:clear|empty|delete|erase) (?:it all|everything|all of it|(?:the |this )?(?:box|field|text))'), SEND = R('(?:send|submit) (?:it|this|that)|press (?:the button|enter|go)|go ahead');
// "type ...", "write down ...": the order itself is never written
const TYPE = new RegExp(PLEASE + '(?:type(?: (?:in|this|that|down|out|the following|for me|in the box|in here|here))*|write (?:down|this|that|in the box|the following)|put in|enter)(?:[\\s:,]+|$)', 'i');
// what was heard while he types; false: it was not for the box
function hear(text) {
  text = text.trim();
  if (!box) return false; if (!box.isConnected || !box.getClientRects().length) { end(); return false; }
  if (DONE.test(text)) { end(); return true; }
  if (UNDO.test(text)) { undo(); paint(); return true; }
  if (CLEAR.test(text)) { change(box, ''); paint(); return true; }
  if (SEND.test(text)) { send(box); return true; }
  if (LINE.test(text)) { if (box.matches('textarea')) { before.push([box, box.value]); set(box, box.value + '\n'); } paint(); return true; }
  const called = NAME.test(text), said = called ? text.replace(NAME, '').trim() : text; if (!said) return true;
  if (window.Hud?.asked(said) || window.Hud?.closes(said)) { end(); return false; }      // another page, or away with this one
  const key = window.Hud?.button(said); if (key) { end(); ask('press ' + key); return true; }      // "Write the script": the button of that name
  if (/^\W*(?:press|click|tap|tick|untick) /i.test(said) || window.Hud?.choice(said) || window.Hud?.lists(said)) { end(); return false; }
  if (TYPE.test(said)) { const more = said.replace(TYPE, ''); if (more) put(box, more); paint(); return true; }
  if (edit(box, said)) { paint(); return true; }
  if (called) { end(); return false; }                              // "Jarvis, ..." is an order, not something to write
  put(box, text); paint(); return true;
}

// You SAID which page to open: he goes to its box and waits for your words there. Said hands-free or with one press of the microphone.
async function follow(page) {
  for (let i = 0; i < 25; i++) {
    if (Menu.state.page !== page) { if (i > 5) return; } else if (boxes().length) { begin(first()); if (box) show(`I am typing, sir. Just speak. Say \u201cdone\u201d when you are finished.`); return; }
    await new Promise(f => setTimeout(f, 100));
  }
}
const hands = () => Ears.on && Ears.free;
$('#menu').addEventListener('click', e => { const b = e.target.closest('[data-page]'); if (b && e.isTrusted && hands()) follow(b.dataset.page); });      // hands-free is on and you pressed the page yourself: the same
sheet.addEventListener('pointerdown', e => { if (hands() && e.target.matches(BOX)) begin(e.target); });

// a microphone in the corner of every box, also of those that appear later
function dress() {
  for (const b of document.querySelectorAll(BOX)) {
    if (b.parentNode.classList.contains('typed')) continue;
    const had = document.activeElement === b, at = b.selectionStart, hold = el('span', {className: 'typed'}), key = el('button', {type: 'button', className: 'dictate', title: 'Speak, and I type it here', onclick: e => { e.preventDefault(); box === b ? end() : begin(b); }});
    key.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';
    key.setAttribute('aria-label', 'Speak, and Jarvis types: ' + nameOf(b)); key.setAttribute('aria-pressed', 'false'); b.replaceWith(hold); hold.append(b, key); if (had) { b.focus(); b.setSelectionRange?.(at, at); }
  }
  if (box && (!box.isConnected || sheet.hidden)) end();
}
new MutationObserver(dress).observe(sheet, {childList: true, subtree: true, attributes: true, attributeFilter: ['hidden']}); dress();
sheet.addEventListener('focusin', e => { if (box && e.target !== box && e.target.matches(BOX)) { box = e.target; paint(); } });      // you went to the next box: he goes with you
STOPPERS.push(end); addEventListener('keydown', e => { if (e.key === 'Escape') end(); });

// ---- BY VOICE, OR IN THE LINE BELOW ---- only while a page with a box is open; otherwise the words mean what they always did
const find = name => { const n = name.toLowerCase().replace(/[^a-z0-9 ]/g, '').trim(); return boxes().find(b => nameOf(b).toLowerCase().includes(n)) || boxes().find(b => b.placeholder.toLowerCase().includes(n)); };
const first = () => { const all = boxes(), now = document.activeElement; return all.includes(now) ? now : all.find(b => !b.value) || all[0]; };
const own = (name, pattern, handler) => { route(name, pattern, handler); ROUTES.splice(1, 0, ROUTES.pop()); };      // before "take over", which types in other programs
own('type here', new RegExp(PLEASE + '(?:type|write|put|enter)(?: in)?[\\s:,]+(.+?)[.!?]?$', 'is'), async m => {
  if (!boxes().length) return false; const heard = performance.now() - Ears.spoke < 1500; let text = m[1], b = null; const into = /^(.*\S)\s+(?:in|into|on) (?:the |my )?(.+?) (?:box|field|line)[.!]?$/is.exec(text);
  if (into) { b = find(into[2]); if (!b) { await tell(`I see no ${into[2]} box on this page, sir.`); return; } text = into[1]; }
  else if (TYPE.test(m[0])) text = m[0].replace(TYPE, ''); else return false;      // "write a story" stays an order
  b ||= first(); if (text) put(b, text.replace(/^["\u201c]|["\u201d]$/g, '')); if (heard) begin(b); else show('Typed, sir.');      // you may go on speaking
});
own('open and type', new RegExp(PLEASE + '((?:open|show|go|take|bring|pull|start|switch)\\b.+?)[\\s,]+(?:and then|and|then)[\\s,]+(?:type|write|put in|enter)\\b(?: (?:in|down))?[\\s:,]*(.*)$', 'is'), async m => {      // "open the story studio and type a shy dragon"
  const page = window.Hud?.asked(m[1]); if (!page || $('#stages').firstElementChild) return false; const heard = performance.now() - Ears.spoke < 1500; cut(); await Menu.open(page);
  for (let i = 0; i < 25 && !boxes().length; i++) await new Promise(f => setTimeout(f, 100)); const b = boxes().length && first(); if (!b) return; if (m[2].trim()) put(b, m[2]); if (heard) begin(b);
});
own('dictate', R('(?:start |begin |take )?(?:typing|dictation)(?: for me)?|type (?:for me|what i say|this for me)|let me dictate'), async () => { if (!boxes().length) return false; begin(first()); });
own('type undo', UNDO, () => undo() ? undefined : false);
own('type edit', /^(?=[\s\S]{4,600}$)\W*(?:(?:ok|okay|now|please|jarvis|can you|could you|would you)[\s,]+)*(?:undo\b|redo|go back|bring (?:it|that) back|read (?:it|that|this|the (?:box|text))\b|what (?:did you (?:write|type)|does it say)|(?:delete|erase|remove|scratch|take (?:out|away)|change|replace|correct|swap|put|add|insert|write|type|capitali[sz]e|fix|check|improve|translate|rewrite|reword|rephrase|shorten|simplify|expand|edit) \S|(?:make|turn) (?:it|this|that|the text|my text) )/i, (m, text) => { if (Ears.on && box) return false; const b = first(); return b && b.value && edit(b, text) ? undefined : false; });      // the same orders, typed below or spoken hands-free, while the box has words
window.Typing = {follow, begin, end, hear, put, edit, get on() { return !!box; }, get box() { return box && nameOf(box); }};
})();
