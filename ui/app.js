// Everything stays inside this function. pywebview adds its own variables to every call from Python, and one with the
// same name out here (such as "keys") would make all those calls fail without a word.
(() => {
'use strict';
const $ = id => document.getElementById(id);
let api, reply = null, thinking = false, holding = false, keyTalk = false, starting = null, question = 0, notice = 0;
let keys = ['F9', 'F10'];

const TOOLS = { open_app: 'App', open_website: 'Website', find_file: 'File search', open_file: 'File', save_file: 'File',
  system_status: 'PC status', search_company: 'LFL documents', add_item: 'Tasks', list_items: 'Tasks', complete_item: 'Tasks',
  discord_voice: 'Discord', send_discord_message: 'Discord', draw_in_paint: 'Paint', media_control: 'Media', click_button: 'Mouse',
  type_text: 'Keyboard', press_keys: 'Keyboard', use_program: 'Screen' };

function add(kind, text) {
  const p = document.createElement('p');
  p.className = kind;
  p.textContent = text;
  $('chat').append(p);
  $('chat').scrollTop = $('chat').scrollHeight;
  return p;
}
function show(state, text) {
  clearTimeout(notice);
  $('orb').dataset.state = state;
  $('status').textContent = text;
  $('status').className = '';
}
const idle = () => show('idle', `Ready. Hold ${keys[0]} to talk in any program.`);
function setBusy(on) {
  thinking = on;
  $('mic').disabled = $('fresh').disabled = $('sleep').disabled = on;
  $('send').hidden = on;
  $('stop').hidden = !on;
}
function row(list, title, small) {
  const li = document.createElement('li'), div = document.createElement('div');
  div.textContent = title;
  if (small) { const s = document.createElement('small'); s.textContent = small; div.append(s); }
  li.append(div);
  $(list).append(li);
  return [li, div];
}
function drawItems(items) {
  $('items').replaceChildren();
  if (!items.length) row('items', 'Nothing yet', 'Try “remind me tomorrow at 10 to…”');
  for (const it of items) {
    const due = it.due ? new Date(it.due).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '';
    const [li, div] = row('items', it.title, [it.kind, due, it.details].filter(Boolean).join(' · '));
    const label = document.createElement('label'), box = document.createElement('input');
    box.type = 'checkbox';
    box.setAttribute('aria-label', 'Done: ' + it.title);
    box.onchange = async () => drawItems(await api.complete(it.id));
    label.append(box, div);
    li.append(label);
  }
}
function drawWake(on) {
  $('wake').setAttribute('aria-pressed', on);
  $('wake').textContent = on ? 'Wake word on' : 'Wake word off';
}

// Called from Python.
window.burdys = (event, data) => ({
  text() { reply ??= add('assistant', ''); reply.textContent = (reply.textContent + data).trimStart(); $('chat').scrollTop = $('chat').scrollHeight; },
  tool() { reply = null; add('tool', `${TOOLS[data.name] || data.name}: ${data.result.split('\n')[0]}`); },
  answer() { if (!reply) add('assistant', data); reply = null; },
  heard() { add('user', data); },
  listening() {
    keyTalk = data === true;
    if (data === 'wait') show('thinking', 'Wait… opening the microphone');
    else if (data) show('listening', `Speak now… release ${keys[0]} when you are done`);
    else if (!thinking && !$('status').className) idle();
  },
  hearing() { if (data) { setBusy(true); show('thinking', 'Understanding what you said…'); } else { setBusy(false); idle(); } },
  thinking() {
    setBusy(data);
    if (data) { reply = null; show('thinking', `Thinking… ${keys[1]} stops me.`); }
    else if ($('orb').dataset.state === 'thinking' && !$('status').className) idle();
  },
  waking() { setBusy(data); if (data) show('thinking', 'Waking up… this can take a minute'); else idle(); },
  speaking() { if (data) show('speaking', `Speaking. ${keys[1]} or a click on the orb stops me.`); else if (!thinking && !holding && !keyTalk) idle(); },
  confirm() { question = data.id; $('question').textContent = data.text; $('confirm').hidden = false; $('deny').focus(); },
  confirm_done() { $('confirm').hidden = true; },
  items() { drawItems(data); },
  wake() { drawWake(data); },
  reminder() { add('assistant', 'Reminder: ' + data.title); },
  notice() {
    $('status').textContent = data;
    clearTimeout(notice);
    if (!thinking) notice = setTimeout(() => { if (!thinking && !holding && !keyTalk) idle(); }, 7000);
  },
  error() { show('idle', data); $('status').className = 'error'; },
}[event]?.());

$('form').onsubmit = e => {
  e.preventDefault();
  const text = $('text').value.trim();
  if (!text || thinking || !api) return;
  $('text').value = '';
  add('user', text);
  api.send(text);
};

async function press() {
  if (holding || keyTalk || thinking || !api) return;
  holding = true;
  $('mic').classList.add('on');
  show('thinking', 'Wait… opening the microphone');
  starting = api.listen();
  if (!await starting) { holding = false; $('mic').classList.remove('on'); }
  else if (holding) show('listening', 'Speak now… release when you are done');
}
async function release() {
  if (!holding) return;
  holding = false;
  $('mic').classList.remove('on');
  if (await starting) api.listen_done(); else idle();
}
$('mic').onpointerdown = e => { $('mic').setPointerCapture(e.pointerId); press(); };
$('mic').onpointerup = $('mic').onpointercancel = release;
$('mic').onkeydown = e => { if (e.code === 'Space' && !e.repeat) { e.preventDefault(); press(); } };
$('mic').onkeyup = e => { if (e.code === 'Space') { e.preventDefault(); release(); } };
$('mic').onblur = release;

$('orb').onclick = () => api?.stop_speaking();
$('stop').onclick = () => api.stop();
$('allow').onclick = () => api.confirm(question, true);
$('deny').onclick = () => api.confirm(question, false);
$('voice').onclick = () => {
  const on = $('voice').getAttribute('aria-pressed') !== 'true';
  $('voice').setAttribute('aria-pressed', on);
  $('voice').textContent = on ? 'Voice on' : 'Voice off';
  api.set_voice(on);
};
$('wake').onclick = () => {
  const on = $('wake').getAttribute('aria-pressed') !== 'true';
  drawWake(on);
  api.set_wake(on);
};
$('language').onchange = () => api.set_language($('language').value);
$('fresh').onclick = async () => { if (await api.new_chat()) { $('chat').replaceChildren(); reply = null; } };
$('sleep').onclick = async () => { if (await api.sleep()) show('asleep', 'Asleep. The graphics card is free. Talk to me to wake me up.'); };

window.addEventListener('pywebviewready', async () => {
  api = window.pywebview.api;
  const s = await api.state();
  $('company').textContent = s.company;
  $('language').value = s.language;
  keys = s.keys;
  $('brain').textContent = `Free AI on this PC: ${s.brain.split('/').pop()}`;
  drawWake(s.wake);
  s.messages.forEach(m => add(m.role, m.content));
  drawItems(s.items);
  for (const f of s.files) row('files', f);
  if (!s.files.length) row('files', 'No documents yet', 'Add files to the knowledge folder');
  for (const f of s.failed) row('files', 'Could not read', f);
  $('text').focus();
});

// Windows would open the window menu with these keys, and nothing could be shown until the next key press.
for (const kind of ['keydown', 'keyup'])
  window.addEventListener(kind, e => { if (e.key === 'F10' || e.key === 'Alt') e.preventDefault(); });
})();
