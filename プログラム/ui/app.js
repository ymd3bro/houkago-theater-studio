'use strict';
// 放課後シアター スタジオ: 画面の動き（その1）— 部品 / 台本の保存・元に戻す / 台本の行 / プロパティ / 素材 / えらぶ画面
//   その2（モニター・再生・タイムライン・書き出し・メニュー）は app2.js。
const TOKEN = window.BA_TOKEN;
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, ''); else if (v !== false && v != null) e.setAttribute(k, v);
  }
  for (const c of kids.flat(3)) { if (c == null || c === false) continue; e.append(c.nodeType ? c : document.createTextNode(String(c))); }
  return e;
}
const IC = { play: 'M8 5v14l11-7z', stop: 'M6 6h12v12H6z', first: 'M6 6h2v12H6zm3.5 6 8.5 6V6z', prev: 'M15.41 7.41 14 6l-6 6 6 6 1.41-1.41L10.83 12z', next: 'M10 6 8.59 7.41 13.17 12l-4.58 4.59L10 18l6-6z',
  undo: 'M12.5 8c-2.65 0-5.05.99-6.9 2.6L2 7v9h9l-3.62-3.62c1.39-1.16 3.16-1.88 5.12-1.88 3.54 0 6.55 2.31 7.6 5.5l2.37-.78C21.08 11.03 17.15 8 12.5 8z',
  redo: 'M18.4 10.6C16.55 8.99 14.15 8 11.5 8c-4.65 0-8.58 3.03-9.96 7.22L3.9 16c1.05-3.19 4.05-5.5 7.6-5.5 1.95 0 3.73.72 5.12 1.88L13 16h9V7l-3.6 3.6z',
  trash: 'M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z' };
function ic(n) { const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg'), p = document.createElementNS(NS, 'path'); s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'ic'); p.setAttribute('d', IC[n]); s.append(p); return s; }
async function api(path, body) {
  const r = await fetch(path, { method: body ? 'POST' : 'GET', headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  let j; try { j = await r.json(); } catch (e) { throw new Error('アプリの本体から返事がありません'); }
  if (!r.ok || j.ok === false) throw new Error(j.error || 'エラー'); return j;
}
let toastT; function toast(s, ms = 2800) { const t = $('#toast'); t.textContent = s; t.style.display = 'block'; clearTimeout(toastT); toastT = setTimeout(() => t.style.display = 'none', ms); }
const fail = e => toast('うまくいきませんでした: ' + e.message, 6000);
function ask(msg, ok = 'はい', cancel = 'やめる') {                      // はい・いいえを聞く小さな窓
  return new Promise(res => {
    const m = el('div', { class: 'mask on top' }); const done = v => { m.remove(); document.removeEventListener('keydown', key, true); res(v); };
    const key = e => { if (e.key === 'Escape') { e.stopPropagation(); done(false); } else if (e.key === 'Enter') { e.stopPropagation(); e.preventDefault(); done(true); } };
    document.addEventListener('keydown', key, true);
    m.append(el('div', { class: 'askbox' }, el('div', { class: 'askmsg' }, msg), el('div', { class: 'askbtn' }, el('button', { class: 'btn', onclick: () => done(false) }, cancel), el('button', { class: 'btn pri', onclick: () => done(true) }, ok)))); document.body.append(m);
  });
}
const wd = s => [...(s || '').replace(/\n/g, '')].reduce((a, c) => a + (c.charCodeAt(0) < 0x2000 ? .55 : 1), 0);
const p2 = n => String(n).padStart(2, '0');
const tc = t => { const f = Math.round(Math.max(0, t) * 30); return `${p2(Math.floor(f / 1800))}:${p2(Math.floor(f / 30) % 60)}:${p2(f % 30)}`; };     // 分:秒:コマ（1 秒 = 30 コマ）
const ts = t => `${Math.floor(t / 60)}:${p2(Math.floor(t % 60))}.${Math.floor(t * 10) % 10}`;
const fmtLen = s => `${Math.floor(s / 60) ? Math.floor(s / 60) + '分' : ''}${Math.round(s % 60)}秒`;

// ---------- 状態 ----------
let M = null, P = null, sel = 0, selA = 0, dirty = false, INFO = null, ver = 0, T = 0, tFromRow = true, mode = 'edit', pcache = null, itab = 'row', mtab = 'char', curRow = -1;
const KINDS = { say: 'セリフ', bg: '場面', narr: 'ナレーション', choice: '先生の返事', on: '登場', se: '効果音', pause: '間', black: '暗転', slam: '大きな文字', fx: '画面の動き', bgm: 'BGMを変える', bgmstop: 'BGMを止める', card: 'カード', chapter: '幕の札' };
const KCOL = { say: '#4c8dff', bg: '#3fae78', narr: '#8f73d8', choice: '#b96fcf', on: '#c98a34', se: '#d6b23c', pause: '#5d6573', black: '#4b5260', slam: '#d9584f', fx: '#d67f42', bgm: '#2f9fb0', bgmstop: '#2f9fb0', card: '#a184dc', chapter: '#7f8ba3' };
const cast = id => M.map[id];
const faceUrl = (who, ex) => `/img/face/${who}/${ex || ''}.jpg?v=${M.av || ''}${M.map && M.map[who] && M.map[who].ver ? '-' + M.map[who].ver : ''}`;      // v = 素材が変わったら、小さな絵も読み直す
const bgUrl = n => `/img/bg/${encodeURIComponent(n)}.jpg`;                 // 背景の小さな絵。名前は「BG_〜」（ゲーム）・「自作:〜」（自分の画像）・「色:〜」（アプリが描く）
const bgName = n => (n || '').replace(/^BG_/, '').replace(/^自作:/, '').replace(/^色:/, '色・');
const seName = n => M.syn[n] || (n || '').replace(/^自作:/, '');
const isOwn = n => (n || '').startsWith('自作:');
const exLabel = (c, ex) => { if (!c) return ''; if (!ex) return 'ふつう'; const m = c.ex.find(a => a[0] === ex); return m ? m[1] : ex; };
const bgmTitle = f => { const b = M.bgm.find(x => x.file === f); return b ? (b.own ? `${b.title}（自分の曲）` : b.title ? `${b.title}（${f.replace(/^Theme_/, '')}）` : f) : (f || '').replace(/^自作:/, ''); };
const notGame = n => isOwn(n) || n.startsWith('色:');
const bgGroups = q => q ? [[`見つかった背景`, (l => [...l.filter(notGame), ...l.filter(n => !notGame(n))])(M.bgs.filter(bgMatch(q)))]] :[['自分の背景', M.own.bg], [`よく使う背景（さがすと、ぜんぶ ${M.have.bg} 枚から見つかります）`, M.common.bg], ['色の背景（アプリが描きます。素材がなくても使えます）', M.colors]];      // 背景の一覧の分けかた（素材パネルと、えらぶ窓で同じ）
const noGame = () => M.have.bg ? null : el('div', { class: 'hint pad' }, 'ゲームの背景は、この PC に入っていません。自分の画像（「自分の素材のフォルダー」の「背景」に入れる）か、色の背景が使えます。');
const capOf = r => ((INFO && INFO.cap) || (P.wide ? 54 : 51)) - (r.inner ? 2 : 0);      // 読みやすく出せるセリフの長さ（字幕の字を大きくすると、短くなる）
const rowAt = i => $(`#rows .row[data-i="${i}"]`);
const range = () => [Math.min(sel, selA), Math.max(sel, selA)];
const multi = () => sel !== selA;
const lazy = src => el('img', { src, loading: 'lazy', draggable: 'false' });

// ---------- 音（試聴） ----------
const AU = new Audio(); let auBtn = null;
function play(url, btn) {
  if (auBtn) auBtn.textContent = auBtn.dataset.t; const same = btn && btn === auBtn && !AU.paused; AU.pause(); auBtn = null; if (same) return;
  AU.src = url; AU.play().catch(() => {}); if (btn) { btn.dataset.t = btn.dataset.t || btn.textContent; btn.textContent = '■'; auBtn = btn; }
}
AU.addEventListener('ended', () => { if (auBtn) { auBtn.textContent = auBtn.dataset.t; auBtn = null; } });

// ---------- 台本の保存・元に戻す ----------
function pl() {                                                           // サーバーへ送る形の台本
  if (!pcache) { const q = JSON.parse(JSON.stringify(P)); for (const k of Object.keys(q)) if (k[0] === '_') delete q[k]; const i = q.rows.findIndex(r => r.thumb); if (i >= 0) q.thumb_row = i; else delete q.thumb_row; pcache = q; }
  return pcache;
}
let saveT = null;
const setSave = s => { $('#save').textContent = s; };
function markDirty() { dirty = true; setSave('未保存'); clearTimeout(saveT); saveT = setTimeout(() => { if (dirty && P && P.id) save(true).catch(() => setSave('保存できません')); }, 1500); }
async function save(quiet) {
  if (!P) return; clearTimeout(saveT); const v = ver, r = await api('/api/save', { proj: pl() }); P.id = r.id; if (pcache) pcache.id = r.id;
  if (v === ver) { dirty = false; setSave('保存ずみ'); } localStorage.setItem('last', P.id); if (!quiet) toast('保存しました'); return r.id;
}
let hist = [], hi = -1, lastKey = null, lastT = 0;
function pushHist(key) {
  const s = JSON.stringify(P), now = Date.now(); if (hist[hi] === s) return;
  if (key && key === lastKey && now - lastT < 1200 && hi > 0 && hi === hist.length - 1) hist[hi] = s;       // 同じ欄に続けて打った文字は、ひとまとめ
  else { hist.length = hi + 1; hist.push(s); if (hist.length > 200) hist.shift(); hi = hist.length - 1; }
  lastKey = key; lastT = now;
}
function restore() {
  const keep = { id: P.id, _video: P._video, _vt: P._vt }; P = Object.assign(JSON.parse(hist[hi]), keep); lastKey = null; pcache = null; ver++; sel = Math.max(0, Math.min(sel, P.rows.length - 1)); selA = sel;
  syncTop(); renderRows(); renderInsp(); markDirty(); preview(true);
}
function undo() { if (hi <= 0) return toast('これより前には戻せません'); hi--; restore(); }
function redo() { if (hi >= hist.length - 1) return toast('やり直すものがありません'); hi++; restore(); }
const typingKey = () => { const a = document.activeElement; return a && (a.tagName === 'TEXTAREA' || (a.tagName === 'INPUT' && a.type !== 'checkbox')) ? a : null; };
function changed(redraw) {                                                 // 台本を変えたら必ず呼ぶ。redraw: なし = 文字を打った / 'row' = えらんだ行を描き直す / true = ぜんぶ描き直す
  if (!P) return; pcache = null; ver++; if (PB.on) stopPlay(false); if (mode === 'video') setMode('edit');
  pushHist(redraw ? null : typingKey()); markDirty();
  if (redraw === true) { renderRows(); renderInsp(); } else if (redraw === 'row') { refreshRows(); renderInsp(); }
  else { const a = document.activeElement; if (a && itab === 'row' && $('#pInsp').contains(a)) refreshRows(); }
  preview();
}
function newProject(wide) { return { id: '', title: '', wide: !!wide, bgm: '', bgmvol: .8, tag: '', hook: '', lines: [], accent: [36, 112, 214], auto_stage: true, ...(M.subdef && Object.keys(M.subdef).length ? { sub: JSON.parse(JSON.stringify(M.subdef)) } : {}), rows: [{ k: 'bg', bg: (M.common.bg || [])[0] || M.bgs[0] || '', place: '', look: '' }, { k: 'say', who: '', text: '', ex: '' }] }; }
function syncTop() { $('#title').value = P.title || ''; $('#fmt').value = P.wide ? '1' : '0'; $('#app').className = P.wide ? 'wide' : 'tall'; }
function load(p) {
  stopPlay(false); P = p; P.rows = P.rows || []; if (P.auto_stage === undefined) P.auto_stage = true; sel = selA = Math.max(0, Math.min(1, P.rows.length - 1)); dirty = false; INFO = null; pcache = null; ver++; hist = []; hi = -1; pushHist(null);
  T = 0; curRow = -1; tlFit = true; tlSig = ''; itab = 'row'; setSave(P.id ? '保存ずみ' : ''); $('#pv').removeAttribute('src'); $('#tcNow').textContent = tc(0); $('#tcAll').textContent = ''; $('#pvmsg').textContent = ''; syncTop(); setMode('edit'); renderRows(); renderInsp(); renderTL(); showStatus(); preview(true); pollJob(); setTitle();
}
let titleT = null;
function setTitle() { clearTimeout(titleT); titleT = setTimeout(() => { document.title = (P && P.title ? P.title + ' — ' : '') + '放課後シアター スタジオ'; api('/api/title', { title: P ? P.title || '' : '' }).catch(() => {}); }, 400); }

// ---------- 入力の部品 ----------
function grow(t) { t.style.height = 'auto'; t.style.height = (t.scrollHeight + 2) + 'px'; }
function growAll(root) { const ts_ = $$('textarea', root || $('#rows')); ts_.forEach(t => { t.style.height = 'auto'; }); const hs = ts_.map(t => t.scrollHeight); ts_.forEach((t, i) => { t.style.height = (hs[i] + 2) + 'px'; }); }
function area(r, key, ph, on) { const t = el('textarea', { rows: 1, placeholder: ph || '', spellcheck: 'false' }); t.value = r[key] || ''; t.oninput = () => { r[key] = t.value; grow(t); if (on) on(); changed(); }; return t; }
function text(r, key, ph) { const t = el('input', { type: 'text', placeholder: ph || '', spellcheck: 'false' }); t.value = r[key] || ''; t.oninput = () => { r[key] = t.value; changed(); }; return t; }
function num(r, key, def, step) { const t = el('input', { type: 'number', step: step || .1, min: 0, style: 'width:76px' }); t.value = r[key] ?? def; t.oninput = () => { r[key] = +t.value; changed(); }; return t; }
function sel_(r, key, opts) { const s = el('select', {}, opts.map(o => el('option', { value: o[0] }, o[1]))); s.value = r[key] || ''; s.onchange = () => { r[key] = s.value; changed('row'); }; return s; }
function chk(r, key, label, title, on) { const c = el('input', { type: 'checkbox' }); c.checked = !!r[key]; c.onchange = () => { if (on) on(c.checked); else r[key] = c.checked; changed(on ? true : 'row'); }; return el('label', { class: 'chk', title: title || '' }, c, label); }
const fld = (label, ...c) => el('div', { class: 'f' }, el('label', {}, label), el('div', { class: 'fc' }, c));
const isec = t => el('div', { class: 'isec' }, t);
const sePlay = name => el('button', { class: 'btn sm', title: '聞く', onclick: e => { const n = name(); if (!n) return; if (M.syn[n]) toast('この音はアプリが動画の中で作る音なので、ここでは聞けません（動画には入ります）'); else play(`/media/se/${encodeURIComponent(n)}.wav`, e.currentTarget); } }, '▶');
const openOwn = () => api('/api/open', { what: 'own' }).then(() => toast('開いたフォルダーの「背景」「曲」「効果音」に自分のファイルを入れて、「素材を読み直す」を押すと使えます', 8000)).catch(fail);
function setMeta(m) { m.map = Object.fromEntries(m.cast.map(c => [c.id, c])); M = m; pcache = null; if (!P) return; renderMedia(); renderRows(); renderInsp(); preview(true); }      // 素材の一覧を入れかえて、画面を描き直す
async function reloadMedia(quiet) {                                        // 自分の素材を足したあとなどに、素材の一覧を読み直す
  try { setMeta(await api('/api/reload', {})); if (quiet !== true) toast(`素材を読み直しました（自分の背景 ${M.own.bg.length}・曲 ${M.own.bgm.length}・効果音 ${M.own.se.length}）`); } catch (e) { fail(e); }
}
const ownBar = () => el('div', { class: 'ownbar' }, el('button', { class: 'btn sm', title: '自分の画像や音を入れるフォルダーを開きます', onclick: openOwn }, '自分の素材のフォルダー'), el('button', { class: 'btn sm', title: 'フォルダーに入れたファイルを、一覧に出します', onclick: reloadMedia }, '読み直す'));

// ---------- 台本の行（まん中のパネル） ----------
const kindTag = r => el('span', { class: 'kind', style: `background:${KCOL[r.k] || '#555'}` }, KINDS[r.k] || r.k);
const sum = s => el('span', { class: 'sum' }, s);
function setWho(r, w) { r.who = w; r.ex = ''; delete r.name; changed(true); const i = P.rows.indexOf(r); if (i >= 0) focusRow(i); }
const LIST = {
  say(r, b) {
    const c = cast(r.who), cap = capOf(r), pickW = () => pickChar(w => setWho(r, w));
    const cnt = el('span', { class: 'cnt', title: '文字数 / 1つの会話枠に入る目安' }), upd = () => { const n = Math.ceil(wd(r.text)); cnt.textContent = `${n}/${cap}`; cnt.classList.toggle('over', n > cap); };
    const ta = area(r, 'text', 'セリフ（Ctrl+Enter で次のセリフ）', upd); upd();
    const fl = [c && !c.ex.length && !c.all.length ? (c.doodle ? '' : '声だけ') : exLabel(c, r.ex), r.inner && '心の声', r.shout && '叫ぶ', r.close && '寄り', r.emote, r.se && '♪', r.slam && '文字', r.vfile && '🎤声ファイル', r.thumb && '★サムネ'].filter(Boolean).join('・');
    b.append(c ? el('img', { class: 'face', src: faceUrl(r.who, r.ex), title: 'キャラをえらぶ', onclick: pickW, draggable: 'false' }) : el('div', { class: 'face', onclick: pickW }, '?'),
      el('div', { class: 'who', onclick: pickW, title: 'キャラをえらぶ' }, el('b', {}, c ? (r.name || c.name) : '（だれ？）'), el('small', {}, c ? fl : 'クリックでえらぶ')), ta, cnt);
  },
  bg(r, b) {
    const pk = () => pickBg(n => { r.bg = n; changed(true); });
    b.append(r.bg ? el('img', { class: 'bgth', src: bgUrl(r.bg), onclick: pk, title: '背景をえらぶ', draggable: 'false' }) : el('button', { class: 'btn sm pri', style: 'margin-top:3px', onclick: pk }, '背景をえらぶ'),
      kindTag(r), text(r, 'place', '場所の札（例: シャーレ オフィス）。左上に出ます'), el('span', { class: 'hint', style: 'padding-top:5px;white-space:nowrap' }, bgName(r.bg)));
  },
  narr(r, b) { b.append(kindTag(r), area(r, 'text', '画面の下に出す文（声は付きません）')); },
  choice(r, b) { b.append(kindTag(r), text(r, 'text', '先生の返事（選択肢の枠で出ます。声は付きません）')); },
  slam(r, b) { b.append(kindTag(r), text(r, 'text', '画面に叩きつける文字（短く）')); },
  chapter(r, b) { b.append(kindTag(r), text(r, 'text', '幕の名前（例: 第二幕　消えたプリン）')); },
  card(r, b) { b.append(kindTag(r), text(r, 'title', 'カードの見出し（例: 本日のメニュー）'), el('span', { class: 'hint', style: 'padding-top:5px;white-space:nowrap' }, `中身 ${(r.lines || []).filter(Boolean).length} 行`)); },
  on(r, b) { const ws = r.who || []; b.append(kindTag(r), sum(ws.length ? ws.map(w => cast(w) ? cast(w).name : w).join('、') : '全員が退場')); },
  se(r, b) { b.append(kindTag(r), sum(r.name ? seName(r.name) : '（右のプロパティで、音をえらんでください）')); },
  pause(r, b) { b.append(kindTag(r), sum(`${r.d ?? .6} 秒`)); },
  black(r, b) { b.append(kindTag(r), sum(`${r.d ?? .8} 秒`)); },
  fx(r, b) { b.append(kindTag(r), sum(r.kind === 'flash' ? '白く光る' : '画面が揺れる')); },
  bgm(r, b) { b.append(kindTag(r), sum(r.name ? bgmTitle(r.name) : '（右のプロパティで、曲をえらんでください）')); },
  bgmstop(r, b) { b.append(kindTag(r), sum('ここで BGM を止める')); },
};
function rowEl(r, i) {
  const m = INFO && INFO.marks[i], main = el('div', { class: 'main' }); (LIST[r.k] || ((r, b) => b.append(kindTag(r))))(r, main);
  const e = el('div', { class: `row k-${r.k}` }, el('div', { class: 'grip', draggable: 'true', title: 'つかんで並べかえ' }), el('div', { class: 'no' }, i + 1), el('div', { class: 'tm' }, m ? ts(m.s) : ''), el('div', { class: 'kb', style: `background:${KCOL[r.k] || '#555'}` }), main);
  e.dataset.i = i; return e;
}
function renderRows() {
  const box = $('#rows'), y = box.scrollTop, dl = $('#dropline'), fr = document.createDocumentFragment(); box.textContent = ''; box.append(dl);
  if (!P.rows.length) fr.append(el('div', { class: 'empty' }, '行がありません。上の「＋ セリフ」などで足すか、左の素材をここへドラッグしてください。'));
  P.rows.forEach((r, i) => fr.append(rowEl(r, i))); box.append(fr); growAll(); markSel(); box.scrollTop = y; $('#rowsInfo').textContent = `${P.rows.length} 行`;
}
function refreshRows() { const [a, b] = range(); for (let i = a; i <= b; i++) { const o = rowAt(i); if (o && P.rows[i]) { const n = rowEl(P.rows[i], i); o.replaceWith(n); growAll(n); } } markSel(); }
function markSel() {
  const [a, b] = range(); $$('#rows .row').forEach((e, j) => { e.classList.toggle('sel', j === sel); e.classList.toggle('in', j >= a && j <= b && j !== sel); e.classList.toggle('cur', j === curRow); });
  $$('#tlin .clip').forEach(c => c.classList.toggle('sel', c.dataset.i != null && +c.dataset.i >= a && +c.dataset.i <= b));
}
function selectRow(i, o = {}) {
  if (!P || i < 0 || i >= P.rows.length) return; const same = i === sel && !multi() && !o.shift;
  sel = i; if (!o.shift) selA = i; markSel(); if (o.scroll !== false) { const e = rowAt(i); if (e) e.scrollIntoView({ block: 'nearest' }); }
  if (same && itab === 'row') return; itab = 'row'; renderInsp(); if (PB.on) stopPlay(false);
  if (mode === 'video') { const m = INFO && INFO.marks[i]; if (m) { $('#pvv').currentTime = m.s; setT(m.s, 'video'); } } else { tFromRow = true; preview(true); }
}
function focusRow(i) { const e = rowAt(i), f = e && e.querySelector('textarea,input[type=text]'); if (f) { f.focus(); const n = f.value.length; try { f.setSelectionRange(n, n); } catch (x) {} } else $('#rows').focus(); }
const strip = r => { const q = JSON.parse(JSON.stringify(r)); delete q.thumb; return q; };
function insertRows(rows, at, focus) { at = Math.max(0, Math.min(at, P.rows.length)); P.rows.splice(at, 0, ...rows); selA = at; sel = at + rows.length - 1; itab = 'row'; changed(true); const e = rowAt(sel); if (e) e.scrollIntoView({ block: 'nearest' }); if (focus) focusRow(sel); }
function add(k) {
  const r = { k }, at = P.rows.length ? range()[1] + 1 : 0;
  if (k === 'say') { const prev = P.rows.slice(0, at).filter(x => x.k === 'say' && x.who).map(x => x.who), last = prev[prev.length - 1], other = [...prev].reverse().find(w => w !== last); Object.assign(r, { who: other || last || '', text: '', ex: '' }); }
  if (k === 'bg') Object.assign(r, { bg: '', place: '', look: '' }); if (k === 'on') r.who = [];
  insertRows([r], at, true);
  if (k === 'say' && !r.who) pickChar(w => setWho(r, w));
  if (k === 'bg') pickBg(n => { r.bg = n; changed(true); focusRow(P.rows.indexOf(r)); });
  if (k === 'se') pickSe(n => { r.name = n; changed(true); });
  if (k === 'bgm') pickBgm(f => { r.name = f; changed(true); });
}
function delRows() { if (!P.rows.length) return; const [a, b] = range(); P.rows.splice(a, b - a + 1); sel = selA = Math.max(0, Math.min(a, P.rows.length - 1)); changed(true); }
function dupRows() { if (!P.rows.length) return; const [a, b] = range(); insertRows(P.rows.slice(a, b + 1).map(strip), b + 1); }
function copyRows(quiet) { if (!P.rows.length) return; const [a, b] = range(); localStorage.setItem('clip', JSON.stringify(P.rows.slice(a, b + 1).map(strip))); if (quiet !== true) toast(`${b - a + 1} 行をコピーしました`); }
function cutRows() { if (!P.rows.length) return; copyRows(true); delRows(); }
function pasteRows() { let c; try { c = JSON.parse(localStorage.getItem('clip') || '[]'); } catch (e) { c = []; } if (!c.length) return toast('コピーした行がありません'); insertRows(c, P.rows.length ? range()[1] + 1 : 0); }
function moveRows(d) { const [a, b] = range(); if (!P.rows.length || (d < 0 && a === 0) || (d > 0 && b === P.rows.length - 1)) return; const it = P.rows.splice(a, b - a + 1); P.rows.splice(a + d, 0, ...it); sel += d; selA += d; changed(true); const e = rowAt(sel); if (e) e.scrollIntoView({ block: 'nearest' }); }
function selectAll() { if (!P.rows.length) return; selA = 0; sel = P.rows.length - 1; markSel(); renderInsp(); }

// 行をつかんで並べかえ・素材を台本へドラッグ
let drag = null;
function dropIndex(y) { const rs = $$('#rows .row'); for (let j = 0; j < rs.length; j++) { const rc = rs[j].getBoundingClientRect(); if (y < rc.top + rc.height / 2) return j; } return rs.length; }
function dropLine(k) { const dl = $('#dropline'); if (k == null) { dl.style.display = 'none'; return; } const rs = $$('#rows .row'), top = k < rs.length ? rs[k].offsetTop : (rs.length ? rs[rs.length - 1].offsetTop + rs[rs.length - 1].offsetHeight : 0); dl.style.top = Math.max(0, top - 1) + 'px'; dl.style.display = 'block'; }
function mediaRow(kind, id) { return kind === 'char' ? { k: 'say', who: id, text: '', ex: '' } : kind === 'bg' ? { k: 'bg', bg: id, place: '', look: '' } : kind === 'se' ? { k: 'se', name: id, d: .4 } : { k: 'bgm', name: id }; }
function initRows() {
  const RB = $('#rows');
  RB.addEventListener('mousedown', e => {
    const row = e.target.closest('.row'); if (!row || e.button === 2) return; const i = +row.dataset.i; if (e.target.closest('textarea,input,select')) return;            // 入力欄は、フォーカスが入ったときにえらぶ
    const [a, b] = range(); if (e.target.closest('.grip')) { if (i < a || i > b) selectRow(i); return; }
    selectRow(i, { shift: e.shiftKey }); if (!e.target.closest('button,.face,.who,.bgth')) { e.preventDefault(); RB.focus(); }
  });
  RB.addEventListener('focusin', e => { const row = e.target.closest('.row'); if (!row) return; const i = +row.dataset.i; if (i !== sel || multi()) selectRow(i, { scroll: false }); });
  RB.addEventListener('dblclick', e => { const row = e.target.closest('.row'); if (row && !e.target.closest('textarea,input,button,.face,.who,.bgth')) focusRow(+row.dataset.i); });
  RB.addEventListener('contextmenu', e => { const row = e.target.closest('.row'); if (!row || e.target.closest('textarea,input')) return; e.preventDefault(); const i = +row.dataset.i, [a, b] = range(); if (i < a || i > b) selectRow(i); rowMenu(e.clientX, e.clientY); });
  RB.addEventListener('dragstart', e => { if (!e.target.closest || !e.target.closest('.grip')) return; drag = { type: 'rows' }; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', 'rows'); });
  RB.addEventListener('dragover', e => { if (!drag) return; e.preventDefault(); dropLine(dropIndex(e.clientY)); });
  RB.addEventListener('dragleave', e => { if (!RB.contains(e.relatedTarget)) dropLine(null); });
  RB.addEventListener('drop', e => {
    e.preventDefault(); const k = dropIndex(e.clientY), d = drag; dropLine(null); drag = null; if (!d) return;
    if (d.type === 'media') return insertRows([mediaRow(d.kind, d.id)], k, d.kind === 'char');
    const [a, b] = range(); if (k >= a && k <= b + 1) return; const it = P.rows.splice(a, b - a + 1), k2 = k > b ? k - it.length : k; P.rows.splice(k2, 0, ...it); selA = k2; sel = k2 + it.length - 1; changed(true);
  });
  document.addEventListener('dragend', () => { drag = null; dropLine(null); });
}

// ---------- プロパティ（右下のパネル） ----------
const INSP = {
  say(r, b) {
    const c = cast(r.who), pickW = () => pickChar(w => setWho(r, w));
    b.append(el('div', { class: 'ihead' }, c ? el('img', { class: 'bigface', src: faceUrl(r.who, r.ex), onclick: pickW, title: 'キャラを変える' }) : el('div', { class: 'bigface', onclick: pickW }, '?'),
      el('div', {}, el('div', { class: 'iname' }, c ? (r.name || c.name) : 'キャラがまだです'), el('div', { class: 'hint' }, c ? (c.full && !c.full.endsWith(c.name) ? c.full + ' ・ ' : '') + (c.sub || (c.off ? '声だけ（姿は出ません）' : '')) : 'だれが話すかをえらんでください'),
        el('div', { style: 'margin-top:5px;display:flex;gap:6px;flex-wrap:wrap' }, el('button', { class: 'btn sm', onclick: pickW }, 'キャラを変える…'), c && c.own ? el('button', { class: 'btn sm', title: 'このオリジナルキャラの名前・所属などを直します', onclick: () => ocEdit(r.who) }, 'このキャラを直す…') : c && !c.off && !c.doodle ? el('button', { class: 'btn sm', title: 'この絵をそのまま使って、名前のちがう新しいキャラ（オリジナルキャラ）を作ります。もとのキャラは残ります', onclick: () => ocFrom(r.who) }, '名前を変えて登録…') : null))));
    if (c && (c.ex.length || c.all.length)) {
      b.append(isec('表情'), el('div', { class: 'exg' }, c.ex.map(a => el('div', { class: 'ex' + ((r.ex || 'n') === a[0] ? ' on' : ''), title: a[1], onclick: () => { r.ex = a[0] === 'n' ? '' : a[0]; changed('row'); } }, lazy(faceUrl(r.who, a[0])), a[1]))));
      if (c.all.length) b.append(el('button', { class: 'btn sm', style: 'margin-top:6px', onclick: () => pickEx(r.who, x => { r.ex = x; changed('row'); }) }, `そのほかの表情（${c.all.length}）…` + (r.ex && !c.ex.some(a => a[0] === r.ex) ? ` いま: ${r.ex}` : '')));
    }
    b.append(isec('演出'), el('div', { class: 'chks' }, chk(r, 'inner', '心の声'), chk(r, 'shout', '叫ぶ', '顔に寄って、集中線と揺れが入ります'), chk(r, 'close', '顔に寄る'),
      chk(r, 'thumb', 'サムネイルの絵にする', 'この行の場面を、サムネイル（動画の最初のコマ）に使います', v => { P.rows.forEach(x => { delete x.thumb; }); if (v) r.thumb = true; })),
      fld('感情マーク', sel_(r, 'emote', M.emotes.map(x => [x, x || 'なし']))),
      fld('効果音', el('button', { class: 'btn sm', onclick: () => pickSe(n => { r.se = n; changed('row'); }) }, r.se ? seName(r.se) : 'えらぶ…'), r.se ? sePlay(() => r.se) : null, r.se ? el('button', { class: 'btn sm', onclick: () => { r.se = ''; changed('row'); } }, 'なし') : null),
      fld('大きな文字', text(r, 'slam', 'セリフと同時に叩きつける文字（例: 却下！）')),
      isec('声'), fld('声', el('span', { class: 'hint' }, P.novoice ? '声なしで作る動画です' : r.vfile ? '割り当てた音声ファイル' : c ? c.voice : ''), el('button', { class: 'btn sm', onclick: () => voiceDlg() }, '声の設定…')),
      fld('読みかた', text(r, 'read', '読みまちがえるとき、ひらがなで（字幕は元のまま）')), fld('名前の表示', text(r, 'name', c ? `（空なら「${c.name}」）` : '')),
      fld('話す速さ', num(r, 'rate', 1, .05), el('span', { class: 'hint' }, '1 がふつう。1.2 で速く、0.9 でゆっくり')),
      fld('音声ファイル', r.vfile ? el('span', { class: 'vfn', title: 'この行は、このファイルの声を使います' }, '🎤 ' + (r.vname || r.vfile)) : el('span', { class: 'hint' }, 'ほかのソフトで作った声を使うとき'), el('button', { class: 'btn sm', onclick: () => pickVfile(r) }, r.vfile ? '変える…' : 'えらぶ…'), r.vfile ? el('button', { class: 'btn sm', onclick: () => { delete r.vfile; delete r.vname; changed('row'); } }, '外す') : null),
      fld('', el('button', { class: 'btn sm', onclick: voiceRow }, '▶ この行の声を聞く')));
  },
  bg(r, b) {
    const pk = () => pickBg(n => { r.bg = n; changed(true); });
    b.append(el('div', { class: 'ihead' }, r.bg ? el('img', { class: 'bigbg', src: bgUrl(r.bg), onclick: pk, title: '背景を変える' }) : null, el('div', {}, el('div', { class: 'iname', style: 'font-size:13px;word-break:break-all' }, r.bg || '背景がまだです'), el('button', { class: 'btn sm', style: 'margin-top:5px', onclick: pk }, r.bg ? '背景を変える…' : '背景をえらぶ…'))),
      fld('色あい', sel_(r, 'look', M.looks)),
      fld('天気', (() => { const s = el('select', {}, [['', 'なし'], ['rain', '雨'], ['snow', '雪']].map(o => el('option', { value: o[0] }, o[1]))); s.value = r.rain ? 'rain' : r.snow ? 'snow' : ''; s.onchange = () => { r.rain = s.value === 'rain' ? .8 : 0; r.snow = s.value === 'snow' ? .8 : 0; changed('row'); }; return s; })()),
      fld('切りかえ', sel_(r, 'cut', [['', '白く光る'], ['fade', '黒からゆっくり'], ['none', 'すぐ変わる']])), el('div', { class: 'hint', style: 'margin-top:8px' }, '場所の札（左上に出る文字）は、台本の行に書きます。'));
  },
  narr(r, b) { b.append(el('div', { class: 'hint' }, '画面の下に出る文です。声は付きません。文は台本の行に書きます。')); },
  choice(r, b) { b.append(el('div', { class: 'hint' }, '先生の返事を、選択肢の枠で出します。声は付きません。')); },
  on(r, b) {
    r.who = r.who || []; const max = P.wide ? 6 : 4;
    b.append(el('div', { class: 'chks' }, r.who.map((w, j) => el('span', { class: 'pchip' }, el('img', { src: faceUrl(w, '') }), cast(w) ? cast(w).name : w, el('button', { class: 'btn sm ghost', onclick: () => { r.who.splice(j, 1); changed('row'); } }, '✕'))),
      r.who.length < max ? el('button', { class: 'btn sm', onclick: () => pickChar(w => { if (!r.who.includes(w)) r.who.push(w); changed('row'); }, true) }, '＋ 足す') : null),
      el('div', { class: 'hint', style: 'margin-top:8px' }, r.who.length ? '左から順に並びます。ここにいない人は退場します。この行がある場面では、立ち絵の自動は止まります。' : 'だれもいない ＝ 全員が退場します。'));
  },
  se(r, b) { b.append(fld('音', el('button', { class: 'btn sm', onclick: () => pickSe(n => { r.name = n; changed('row'); }) }, r.name ? seName(r.name) : '効果音をえらぶ…'), sePlay(() => r.name)), fld('そのあとの間', num(r, 'd', .4), el('span', { class: 'hint' }, '秒'))); },
  pause(r, b) { b.append(fld('長さ', num(r, 'd', .6), el('span', { class: 'hint' }, '秒、何もせずに待ちます'))); },
  black(r, b) { b.append(fld('長さ', num(r, 'd', .8), el('span', { class: 'hint' }, '秒、画面を暗くします（時間の経過など）'))); },
  slam(r, b) { b.append(fld('色', sel_(r, 'col', [['', '白'], ...M.slam.slice(1)])), fld('位置', sel_(r, 'pos', [['', '上'], ['mid', '中'], ['low', '下']]))); },
  fx(r, b) { b.append(fld('動き', sel_(r, 'kind', [['', '画面が揺れる'], ['flash', '白く光る']]))); },
  bgm(r, b) { b.append(fld('曲', el('button', { class: 'btn sm', onclick: () => pickBgm(f => { r.name = f; changed('row'); }) }, r.name ? bgmTitle(r.name) : '曲をえらぶ…'), r.name ? el('button', { class: 'btn sm', onclick: e => play(`/media/bgm/${encodeURIComponent(r.name)}.ogg`, e.currentTarget) }, '▶') : null), el('div', { class: 'hint' }, 'ここから曲が変わります。')); },
  bgmstop(r, b) { b.append(el('div', { class: 'hint' }, 'ここで BGM を止めます（静かな場面に）。')); },
  card(r, b) {
    r.lines = r.lines || []; const t = el('textarea', { rows: 3, placeholder: 'カードの中身（1行ずつ）', spellcheck: 'false' }); t.value = r.lines.join('\n'); t.oninput = () => { r.lines = t.value.split('\n'); grow(t); changed(); }; requestAnimationFrame(() => grow(t));
    b.append(isec('中身'), t, fld('出す秒数', num(r, 'd', 3)));
  },
  chapter(r, b) { b.append(fld('小さい文字', text(r, 'sub', '（なくてもよい）')), el('div', { class: 'hint' }, P.wide ? '場面の区切りに、幕の名前を大きく出します。' : 'ショート（縦）では、短い暗転になります。')); },
};
function inspSet(b) {
  const l1 = el('input', { type: 'text', placeholder: '1行め（空なら題名から自動）', spellcheck: 'false' }), l2 = el('input', { type: 'text', placeholder: '2行め', spellcheck: 'false' }); l1.value = (P.lines || [])[0] || ''; l2.value = (P.lines || [])[1] || ''; l1.oninput = l2.oninput = () => { P.lines = [l1.value, l2.value]; changed(); };
  const col = el('input', { type: 'color' }); col.value = '#' + (P.accent || [36, 112, 214]).map(x => x.toString(16).padStart(2, '0')).join(''); col.oninput = () => { P.accent = [1, 3, 5].map(i => parseInt(col.value.substr(i, 2), 16)); changed(); };
  const vol = el('input', { type: 'range', min: .2, max: 1, step: .05, style: 'width:130px' }); vol.value = P.bgmvol || .8; vol.oninput = () => { P.bgmvol = +vol.value; changed(); };
  b.append(isec('BGM'), fld('曲', el('span', {}, P.bgm ? bgmTitle(P.bgm) : 'なし')),
    fld('', el('button', { class: 'btn sm', onclick: () => pickBgm(f => { P.bgm = f; changed('row'); }) }, 'えらぶ…'), P.bgm ? el('button', { class: 'btn sm', onclick: e => play(`/media/bgm/${encodeURIComponent(P.bgm)}.ogg`, e.currentTarget) }, '▶ 聞く') : null, P.bgm ? el('button', { class: 'btn sm', onclick: () => { P.bgm = ''; changed('row'); } }, 'なしにする') : null),
    fld('音量', vol),
    isec('サムネイル（動画の最初のコマ）'), fld('文字', l1, l2), el('div', { class: 'hint' }, '最後の「おしまい」にも出ます。1行は10文字くらいまでが読みやすいです。'),
    fld('最初のひとこと', text(P, 'hook', '（なくてもよい）絵の上に小さく出す文字')), fld('色', col, el('span', { class: 'hint' }, '文字のふち・左上の札の色')), fld('', el('button', { class: 'btn sm', onclick: thumbNow }, 'サムネイルを見る')),
    isec('画面'), fld('左上の札', text(P, 'tag', '（なくてもよい）シリーズ名など。動画のあいだ左上に出ます')), fld('立ち絵', chk(P, 'auto_stage', '話す人を、自動で舞台に出す', '外すと「登場」の行で自分で決めます')));
  subSection(b);                                                           // 字幕（セリフの枠）の見た目（app5.js）
  b.append(isec('声'), fld('声', chk(P, 'novoice', '声なしで作る', 'セリフは字だけを、読むのにちょうどよい秒数だけ出します。声のソフトがなくても作れます')), fld('', el('button', { class: 'btn sm', onclick: () => voiceDlg() }, '声の設定（声のソフト・音声ファイル）…')),
    isec('クレジット（動画の最後）'), fld('声の表記', text(P, 'vcredit', '音声ファイルを使ったとき（例: VOICEROID2:結月ゆかり）')),
    fld('', (() => { const c = el('input', { type: 'checkbox' }); c.checked = P.fan !== false; c.onchange = () => { if (c.checked) delete P.fan; else P.fan = false; changed('row'); }; return el('label', { class: 'chk', title: 'ブルーアーカイブのキャラや素材を使う動画では、入れたままにしてください' }, c, '「ブルーアーカイブ 非公式ファン動画」と入れる'); })()));
}
function inspInfo(b) {
  const I = INFO; if (!I) return b.append(el('div', { class: 'hint' }, '計算しています…'));
  b.append(el('div', { class: 'kv' }, el('label', {}, '長さ'), el('div', {}, `${fmtLen(I.sec)}（${tc(I.sec)}）`), el('label', {}, '大きさ'), el('div', {}, outFmtText() + ' ・ ' + outFmt().codec), el('label', {}, 'セリフ'), el('div', {}, `${I.lines}本` + (I.missing ? `（うち ${I.missing}本は、声をまだ作っていません）` : I.quiet === I.lines && I.lines ? '（声なしで作ります）' : I.quiet ? `（うち ${I.quiet}本は声なし。ほかは作成ずみ）` : '（声はぜんぶ作成ずみ）')), el('label', {}, '行'), el('div', {}, `${P.rows.length} 行`)));
  if (I.missing) b.append(el('button', { class: 'btn sm', onclick: voiceAll }, '声をまとめて作る'), el('div', { class: 'hint', style: 'margin-top:4px' }, '作らなくても、書き出しのときに自動で作ります。先に作ると、再生で声が聞けて、長さも正確になります。'));
  b.append(isec('注意'), I.warns && I.warns.length ? el('ul', { class: 'wl' }, I.warns.map(x => el('li', {}, x))) : el('div', { class: 'hint' }, '注意はありません。'),
    isec('クレジット（動画の最後に自動で入ります）'), el('div', { class: 'cred' }, I.credits || ''), el('button', { class: 'btn sm', style: 'margin-top:6px', onclick: () => copyText(I.credits || '') }, 'コピー（概要欄用）'),
    el('div', { class: 'hint', style: 'margin-top:10px' }, '公開するときは、概要欄にもこのクレジット（声のソフトと話者の名前）を入れてください。VOICEVOX・AivisSpeech の声は表記が必要です。A.I.VOICE や VOICEROID の声は、それぞれの利用規約（個人・非営利の範囲など）を確かめてください。ブルーアーカイブの二次創作ガイドライン（非営利であること、ゲームの素材をそのまま使うだけの動画にしないこと など）も、公開の前に確かめてください。'));
}
function copyText(s) { const ok = () => toast('コピーしました'); if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(s).then(ok, () => fallback()); else fallback(); function fallback() { const t = el('textarea', { style: 'position:fixed;left:-999px' }); t.value = s; document.body.append(t); t.select(); try { document.execCommand('copy'); ok(); } catch (e) {} t.remove(); } }
function renderInsp() {
  $$('#itabs .tab').forEach(t => t.classList.toggle('on', t.dataset.t === itab)); const b = $('#insp'); b.textContent = ''; if (!P) return;
  if (itab === 'set') return inspSet(b); if (itab === 'info') return inspInfo(b);
  if (!P.rows.length) return b.append(el('div', { class: 'hint' }, '行をえらぶと、ここにその行の設定が出ます。'));
  if (multi()) { const [a, c] = range(); return b.append(el('div', { class: 'iname' }, `${c - a + 1} 行をえらんでいます`), el('div', { class: 'hint', style: 'margin:6px 0 12px' }, `${a + 1} 行め 〜 ${c + 1} 行め`), el('div', { class: 'chks' }, el('button', { class: 'btn', onclick: dupRows }, '複製'), el('button', { class: 'btn', onclick: copyRows }, 'コピー'), el('button', { class: 'btn', onclick: cutRows }, '切り取り'), el('button', { class: 'btn', onclick: delRows }, '削除'))); }
  const r = P.rows[sel]; b.append(el('div', { class: 'hint', style: 'margin-bottom:8px' }, `${sel + 1} 行め ・ ${KINDS[r.k] || r.k}`)); (INSP[r.k] || (() => {}))(r, b);
}

// ---------- 素材（左のパネル） ----------
const BGJP = { '教室': 'Class', '部室': 'ClubRoom', 'オフィス': 'Office', '事務': 'Office', '街': 'City|Street|Town|Downtown', '道': 'Road|Street|Way', '夜': 'Night', '夕': 'Sunset', '廊下': 'Corridor|Passage', '屋上': 'Rooftop', '海': 'Beach|Sea', '駅': 'Station', '電車': 'Train|Rail|Subway',
  '店': 'Shop|Store|Market|Cafe|Restaurant|Bar', 'カフェ': 'Cafe', '食堂': 'Cafeteria|Restaurant', '公園': 'Park', '図書': 'Library', '体育館': 'Gym', '校庭': 'Ground|Yard', '学校': 'School|Campus', '砂漠': 'Desert', '雪': 'Snow|Winter|Tundra|Frozen', '森': 'Forest', '山': 'Mountain|Valley',
  '橋': 'Bridge', '広場': 'Plaza|Square', '寮': 'Dormitory|Residence', '部屋': 'Room', '家': 'House|Residence', '会議': 'Meeting|Council', '研究': 'Lab', '病院': 'Hospital|Medical', 'ホテル': 'Hotel', 'プール': 'Pool|Swimming', '祭': 'Festival', '神社': 'Shrine', '温泉': 'Onsen|Spa|Hotspring',
  '地下': 'Underground|Under', '廃墟': 'Ruin', '空': 'Sky', '船': 'Ship|Boat|Deck', 'キャンプ': 'Camp', '台所': 'Kitchen', 'キッチン': 'Kitchen', 'シャーレ': 'Schale|MainOffice', 'アビドス': 'Abydos', 'トリニティ': 'Trinity', 'ゲヘナ': 'Gehenna', 'ミレニアム': 'Millenium', '百鬼夜行': 'Hyakkiyako',
  '山海経': 'Shan', 'レッドウィンター': 'RedWinter|Cherino', 'アリウス': 'Arius', 'ヴァルキューレ': 'Valkyrie', '遊園地': 'Themepark', '劇場': 'Opera|Stage|Theater', '美術館': 'Museum|Art|Exhibition', '雨': 'Rain', 'アロナ': 'Arona', 'ゲーム': 'Game', '倉庫': 'Storage|Warehouse', '屋台': 'FoodCart|Stall', 'ラーメン': 'Ramen' };
const BGKW = ['オフィス', '教室', '部室', '廊下', '屋上', '街', '店', 'カフェ', '公園', '駅', '海', '部屋', '夜', '夕', 'シャーレ', 'トリニティ', 'ゲヘナ', 'ミレニアム', 'アビドス', '百鬼夜行'];
function bgMatch(q) {
  const esc = w => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const ws = q.split(/\s+/).filter(Boolean).map(w => { const k = Object.keys(BGJP).find(k => w.includes(k) || k.includes(w)); return new RegExp(k ? BGJP[k] + '|' + esc(w) : esc(w), 'i'); });      // 自分の背景・色の背景は、日本語の名前のままさがす
  return n => ws.every(re => re.test(n));
}
const usedCast = () => [...new Set(P.rows.flatMap(r => r.k === 'say' ? [r.who] : r.k === 'on' ? r.who || [] : []).filter(w => cast(w)))];
const dragM = (kind, id) => e => { drag = { type: 'media', kind, id }; e.dataTransfer.effectAllowed = 'copy'; e.dataTransfer.setData('text/plain', id); };
function applyChar(id) { const r = P.rows[sel]; if (r && r.k === 'say' && !multi()) setWho(r, id); else insertRows([mediaRow('char', id)], P.rows.length ? range()[1] + 1 : 0, true); }
function applyBg(n) { const r = P.rows[sel]; if (r && r.k === 'bg' && !multi()) { r.bg = n; changed(true); } else insertRows([mediaRow('bg', n)], P.rows.length ? range()[1] + 1 : 0, true); }
const kanaKey = s => String(s).toLowerCase().replace(/[\u3041-\u3096]/g, ch => String.fromCharCode(ch.charCodeAt(0) + 0x60)).replace(/\s+/g, '');       // キャラさがし用: ひらがなで打っても、カタカナの名前に当たるようにする
let bgLimit = 60, seSeq = 0;
const MEDIA = {
  char(body, q) {
    $('#mq').placeholder = '名前・所属でさがす';
    body.append(el('div', { class: 'hint pad' }, 'クリック: えらんだ行がセリフなら、そのキャラを変えます。ほかの行なら、下にセリフを足します。ドラッグで好きな位置にも足せます。'));
    const hit = c => !q || kanaKey([c.name, c.sub, c.full, c.id, c.voice].filter(Boolean).join(' ')).includes(kanaKey(q));
    const tile = c => el('div', { class: 'mt', draggable: 'true', title: (c.full && !c.full.endsWith(c.name) ? c.full : c.name) + (c.sub ? '（' + c.sub + '）' : '') + (c.auto ? '\n抽出した立ち絵から、自動で足したキャラです' : '') + (c.own ? '\nオリジナルキャラです（右クリックで直せます）' : c.off || c.doodle ? '' : '\n右クリック: 名前を変えて、オリジナルキャラとして登録する'), onclick: () => applyChar(c.id), oncontextmenu: e => { e.preventDefault(); if (!c.off && !c.doodle) ocFrom(c.id); }, ondragstart: dragM('char', c.id) }, lazy(faceUrl(c.id, '')), el('span', {}, c.name), c.tag ? el('small', {}, c.tag) : null);
    const sec = (t, list) => { if (list.length) body.append(el('div', { class: 'msec' }, `${t}（${list.length}）`), el('div', { class: 'mgrid' }, list.map(tile))); };
    body.append(el('div', { class: 'ownbar' }, el('button', { class: 'btn sm', title: '自分で用意した絵で、自分だけのキャラを作ります', onclick: () => ocDlg() }, '＋ オリジナルキャラ…'), el('span', { class: 'hint' }, 'モブなどの名前を変えるときは、キャラを右クリック')));
    const all = M.cast.filter(hit); if (!q) { sec('この台本に出ている人', usedCast().map(cast)); sec('オリジナルキャラ', all.filter(c => c.own && !c.off)); }
    if (q) sec('見つかった人', all.filter(c => !c.off)); else { const g = {}, key = c => c.sub || (c.auto ? 'そのほか（新しい生徒・NPC など。自動で追加）' : 'そのほか'); all.filter(c => !c.off && !c.own).forEach(c => (g[key(c)] = g[key(c)] || []).push(c)); Object.entries(g).forEach(([k, v]) => sec(k, v)); }
    sec('声だけの人（姿は出ません）', all.filter(c => c.off)); if (!all.length) body.append(el('div', { class: 'hint pad' }, `見つかりません。ここに出るのは、いま使える ${M.cast.length} 人です（ゲームに新しく来た子は、「抽出」タブで素材を取り出すと、自動で出ます）。`));
  },
  bg(body, q) {
    $('#mq').placeholder = '日本語でもさがせます（例: 教室 夜）';
    body.append(ownBar()); if (!M.have.bg) body.append(noGame()); if (M.have.bg) body.append(el('div', { class: 'kw' }, BGKW.map(k => el('button', { class: 'btn', onclick: () => { $('#mq').value = k; bgLimit = 60; renderMedia(); } }, k))));
    const tile = n => el('div', { class: 'mt', draggable: 'true', title: n + '\nクリック: えらんだ行が場面なら背景を変え、ほかの行なら下に場面を足します', onclick: () => applyBg(n), ondragstart: dragM('bg', n) }, lazy(bgUrl(n)), el('span', {}, bgName(n)));
    for (const [t, list] of bgGroups(q)) {
      if (!list.length && !q) continue; body.append(el('div', { class: 'msec' }, q ? `${t} ${list.length} 枚` : t), el('div', { class: 'mgrid bgs' }, list.slice(0, bgLimit).map(tile)));
      if (list.length > bgLimit) body.append(el('div', { class: 'pad', style: 'text-align:center' }, el('button', { class: 'btn sm', onclick: () => { bgLimit += 120; renderMedia(); } }, `もっと見る（あと ${list.length - bgLimit} 枚）`)));
    }
  },
  bgm(body, q) {
    $('#mq').placeholder = '曲名でさがす';
    const hit = b => !q || (b.file + ' ' + b.title).toLowerCase().includes(q.toLowerCase());
    const li = b => el('div', { class: 'li', draggable: 'true', ondragstart: dragM('bgm', b.file), title: 'ドラッグで「BGMを変える」行を足せます' }, el('button', { class: 'btn sm', onclick: e => play(`/media/bgm/${encodeURIComponent(b.file)}.ogg`, e.currentTarget) }, '▶'), el('span', { class: 'nm' }, b.title || b.file, ' ', el('small', {}, b.len)),
      el('button', { class: 'btn sm', title: 'この動画の BGM にします', onclick: () => { AU.pause(); P.bgm = b.file; changed('row'); toast('BGM を「' + (b.title || b.file) + '」にしました'); } }, '使う'));
    const by = Object.fromEntries(M.bgm.map(b => [b.file, b])), com = M.common.bgm.map(f => by[f]).filter(b => b && hit(b)), mine = M.bgm.filter(b => b.own && hit(b));
    body.append(ownBar()); if (!M.have.bgm) body.append(el('div', { class: 'hint pad' }, 'ゲームの曲は、この PC に入っていません。自分の曲（mp3・ogg・wav など）を「自分の素材のフォルダー」の「曲」に入れると使えます。曲なしでも動画は作れます。'));
    if (mine.length) body.append(el('div', { class: 'msec' }, `自分の曲（${mine.length}）`), el('div', {}, mine.map(li)));
    if (com.length) body.append(el('div', { class: 'msec' }, 'よく使う曲'), el('div', {}, com.map(li)));
    const rest = M.bgm.filter(b => hit(b) && b.file.startsWith('Theme_')); if (rest.length || M.have.bgm) body.append(el('div', { class: 'msec' }, `ぜんぶの曲（${rest.length}）`), el('div', {}, rest.slice(0, q ? 400 : 80).map(li)));
    if (!q && rest.length > 80) body.append(el('div', { class: 'hint pad' }, '上の欄でさがすと、のこりの曲も出ます。'));
  },
  se(body, q) {
    $('#mq').placeholder = '英語の名前でさがす（例: door, bell, run）';
    const addSe = n => insertRows([mediaRow('se', n)], P.rows.length ? range()[1] + 1 : 0);
    const li = (n, label, syn) => el('div', { class: 'li', draggable: 'true', ondragstart: dragM('se', n) }, syn ? null : el('button', { class: 'btn sm', onclick: e => play(`/media/se/${encodeURIComponent(n)}.wav`, e.currentTarget) }, '▶'), el('span', { class: 'nm', title: n }, label || seName(n)), el('button', { class: 'btn sm', title: 'えらんだ行の下に、効果音の行を足します', onclick: () => addSe(n) }, '足す'));
    const syn = Object.entries(M.syn).filter(([k, v]) => !q || (k + v).includes(q)), com = M.common.se.filter(n => !M.syn[n]);
    body.append(ownBar()); if (!M.have.se) body.append(el('div', { class: 'hint pad' }, 'ゲームの効果音は、この PC に入っていません。「アプリが作る音」と、自分の音（「自分の素材のフォルダー」の「効果音」に入れる）が使えます。'));
    if (!q) { if (M.own.se.length) body.append(el('div', { class: 'msec' }, `自分の効果音（${M.own.se.length}）`), el('div', {}, M.own.se.map(n => li(n)))); if (com.length) body.append(el('div', { class: 'msec' }, 'よく使う効果音'), el('div', {}, com.map(n => li(n)))); }
    else { const box = el('div', {}), head = el('div', { class: 'msec' }, 'さがしています…'); body.append(head, box); const my = ++seSeq;
      api('/api/se?q=' + encodeURIComponent(q)).then(r => { if (my !== seSeq) return; head.textContent = `見つかった効果音 ${r.total}` + (r.total > r.list.length ? `（はじめの ${r.list.length} だけ）` : ''); r.list.forEach(n => box.append(li(n))); }).catch(() => {}); }
    if (syn.length) body.append(el('div', { class: 'msec' }, 'アプリが作る音（ここでは聞けません。動画には入ります）'), el('div', {}, syn.map(([k, v]) => li(k, v, true))));
  },
};
function renderMedia() { if (!M || !P) return; $$('#mtabs .tab').forEach(t => t.classList.toggle('on', t.dataset.t === mtab)); $('#mq').parentElement.style.display = mtab === 'ext' ? 'none' : ''; const body = $('#mbody'), y = body.scrollTop; body.textContent = ''; MEDIA[mtab](body, $('#mq').value.trim()); body.scrollTop = y; if (mtab === 'ext') exNext(); }

// ---------- えらぶ画面（まん中に出る窓） ----------
let dFilter = null, dOnClose = null;
function dialog(title, search, build, opt = {}) {
  closeMenu(); $('#dtitle').textContent = title; $('#dlg').className = opt.narrow ? 'narrow' : ''; const q = $('#dq'); q.style.display = search ? '' : 'none'; q.value = ''; q.placeholder = search || ''; dOnClose = opt.onclose || null;
  dFilter = () => { $('#dbody').textContent = ''; build($('#dbody'), q.value.trim()); }; dFilter(); $('#mask').classList.add('on'); if (search) setTimeout(() => q.focus(), 30);
}
function closeDlg() { if (!$('#mask').classList.contains('on')) return; $('#mask').classList.remove('on'); $('#dbody').textContent = ''; AU.pause(); const f = dOnClose; dOnClose = null; if (f) f(); }
function pickChar(cb, stageOnly) {
  dialog('キャラをえらぶ', '名前・所属でさがす', (body, q) => {
    const hit = c => !q || kanaKey([c.name, c.sub, c.full, c.id, c.voice].filter(Boolean).join(' ')).includes(kanaKey(q));
    const item = c => el('div', { class: 'it', onclick: () => { closeDlg(); cb(c.id); } }, lazy(faceUrl(c.id, '')), el('b', {}, c.name), el('span', {}, c.full && !c.full.endsWith(c.name) ? c.full : c.sub || (c.off ? '声だけ' : '')));
    const sec = (t, list) => { if (list.length) body.append(el('div', { class: 'sec' }, t), el('div', { class: 'pick' }, list.map(item))); };
    const all = M.cast.filter(c => hit(c) && !(stageOnly && c.off));
    if (!q) sec('この台本に出ている人', usedCast().map(cast).filter(c => !(stageOnly && c.off)));
    if (q) sec('見つかった人', all.filter(c => !c.off)); else { const g = {}; all.filter(c => !c.off).forEach(c => (g[c.sub || 'そのほか'] = g[c.sub || 'そのほか'] || []).push(c)); Object.entries(g).forEach(([k, v]) => sec(k, v)); }
    sec('声だけの人（姿は出ません。名前はプロパティで変えられます）', all.filter(c => c.off)); if (!all.length) body.append(el('div', { class: 'hint' }, '見つかりません'));
  });
}
function pickEx(who, cb) {
  const c = cast(who);
  dialog(`${c.name} の表情`, '', body => {
    const item = (k, label) => el('div', { class: 'it', onclick: () => { closeDlg(); cb(k === 'n' ? '' : k); } }, lazy(faceUrl(who, k)), el('b', {}, label));
    if (c.ex.length) body.append(el('div', { class: 'sec' }, '名前のついた表情'), el('div', { class: 'pick' }, c.ex.map(a => item(a[0], a[1]))));
    if (c.all.length) body.append(el('div', { class: 'sec' }, 'そのほかの表情'), el('div', { class: 'pick' }, c.all.map(k => item(k, k))));
  });
}
function pickBg(cb) {
  let limit = 120;
  dialog('背景をえらぶ', '日本語でもさがせます（例: 教室 夜）', (body, q) => {
    if (M.have.bg) body.append(el('div', { class: 'kw', style: 'padding:0 0 8px' }, BGKW.map(k => el('button', { class: 'btn', onclick: () => { $('#dq').value = k; limit = 120; dFilter(); } }, k)))); else body.append(noGame());
    for (const [t, list] of bgGroups(q)) {
      if (!list.length && !q) continue; body.append(el('div', { class: 'sec' }, q ? `${t} ${list.length} 枚` : t), el('div', { class: 'pick bgs' }, list.slice(0, limit).map(n => el('div', { class: 'it', onclick: () => { closeDlg(); cb(n); } }, lazy(bgUrl(n)), el('span', {}, bgName(n))))));
      if (list.length > limit) body.append(el('div', { style: 'text-align:center;margin-top:10px' }, el('button', { class: 'btn', onclick: () => { limit += 240; dFilter(); } }, `もっと見る（あと ${list.length - limit} 枚）`)));
    }
  });
}
function pickBgm(cb) {
  dialog('曲をえらぶ', '曲名でさがす', (body, q) => {
    const hit = b => !q || (b.file + ' ' + b.title).toLowerCase().includes(q.toLowerCase());
    const li = b => el('div', { class: 'li' }, el('button', { class: 'btn sm', onclick: e => play(`/media/bgm/${encodeURIComponent(b.file)}.ogg`, e.currentTarget) }, '▶ 聞く'), el('span', { class: 'nm' }, b.title || b.file, ' ', el('small', {}, (b.title ? b.file.replace(/^Theme_/, '') + ' ・ ' : '') + b.len)), el('button', { class: 'btn sm pri', onclick: () => { closeDlg(); cb(b.file); } }, 'これにする'));
    const by = Object.fromEntries(M.bgm.map(b => [b.file, b])), com = M.common.bgm.map(f => by[f]).filter(b => b && hit(b)), mine = M.bgm.filter(b => b.own && hit(b));
    if (!M.have.bgm && !mine.length) body.append(el('div', { class: 'hint' }, '使える曲がまだありません。自分の曲（mp3・ogg・wav など）を「自分の素材のフォルダー」の「曲」に入れて、素材パネルの「読み直す」を押すと、ここに出ます。'), el('div', { style: 'margin-top:8px' }, ownBar()));
    if (mine.length) body.append(el('div', { class: 'sec' }, `自分の曲（${mine.length}）`), el('div', {}, mine.map(li)));
    if (com.length) body.append(el('div', { class: 'sec' }, 'よく使う曲'), el('div', {}, com.map(li)));
    const rest = M.bgm.filter(b => hit(b) && b.file.startsWith('Theme_')); if (rest.length || M.have.bgm) body.append(el('div', { class: 'sec' }, `ぜんぶの曲（${rest.length}）`), el('div', {}, rest.slice(0, q ? 400 : 60).map(li)));
    if (!q && rest.length > 60) body.append(el('div', { class: 'hint', style: 'margin-top:8px' }, '上の欄でさがすと、のこりの曲も出ます。'));
  });
}
function pickSe(cb) {
  let seq = 0;
  dialog('効果音をえらぶ', '英語の名前でさがす（例: door, bell, run）', (body, q) => {
    const li = (n, label) => el('div', { class: 'li' }, el('button', { class: 'btn sm', onclick: e => play(`/media/se/${encodeURIComponent(n)}.wav`, e.currentTarget) }, '▶ 聞く'), el('span', { class: 'nm' }, label || seName(n)), el('button', { class: 'btn sm pri', onclick: () => { closeDlg(); cb(n); } }, 'これにする'));
    const syn = Object.entries(M.syn).filter(([k, v]) => !q || (k + v).includes(q)), com = M.common.se.filter(n => !M.syn[n]);
    if (!q && M.own.se.length) body.append(el('div', { class: 'sec' }, `自分の効果音（${M.own.se.length}）`), el('div', {}, M.own.se.map(n => li(n))));
    if (syn.length) body.append(el('div', { class: 'sec' }, 'アプリが作る音（ここでは聞けません。動画には入ります）'), el('div', {}, syn.map(([k, v]) => el('div', { class: 'li' }, el('span', { class: 'nm' }, v), el('button', { class: 'btn sm pri', onclick: () => { closeDlg(); cb(k); } }, 'これにする')))));
    if (!q) { if (com.length) body.append(el('div', { class: 'sec' }, 'よく使う効果音'), el('div', {}, com.map(n => li(n)))); return; }
    const box = el('div', {}), head = el('div', { class: 'sec' }, 'さがしています…'); body.append(head, box); const my = ++seq;
    api('/api/se?q=' + encodeURIComponent(q)).then(r => { if (my !== seq) return; head.textContent = `見つかった効果音 ${r.total}` + (r.total > r.list.length ? `（はじめの ${r.list.length} だけ）` : ''); r.list.forEach(n => box.append(li(n))); }).catch(() => {});
  });
}
