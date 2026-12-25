'use strict';
// 放課後シアター スタジオ: 画面の動き（その2）— モニター・再生 / タイムライン / 台本を開く・読み込む / 書き出し / メニューとキー操作 / パネルの大きさ

// ---------- モニター（見本の絵） ----------
let pvT = null, pvBusy = false, pvWant = null, tlSig = '', tlFit = true, pps = 40;
function preview(now, args) { clearTimeout(pvT); pvT = setTimeout(() => { if (!P || PB.on || mode === 'video') return; pvWant = args || { row: sel }; pump(); }, now ? 20 : 400); }
async function pump() {                                                    // 絵を頼むのは 1 度に 1 枚。待っている間に次の頼みが来たら、いちばん新しいものだけ描く
  if (pvBusy || !pvWant || !P) return; const a = pvWant, v = ver; pvWant = null; pvBusy = true; $('#stage').classList.add('busy');
  try {
    const r = await api('/api/still', Object.assign({ proj: pl() }, a)); if (!PB.on && mode === 'edit') $('#pv').src = r.url; gotInfo(r, v);
    if (a.t == null && !PB.on && mode === 'edit') { tFromRow = true; setT(r.t, 'row'); }
  } catch (e) { $('#pvmsg').textContent = '見本を出せませんでした: ' + e.message; }
  finally { pvBusy = false; if (!pvWant) $('#stage').classList.remove('busy'); pump(); }
}
function gotInfo(r, v) {
  if (!r || !r.marks) return; $('#pvmsg').textContent = ''; INFO = r; $('#tcAll').textContent = ' / ' + tc(r.sec);
  const sig = [v, r.sec, r.tend, r.missing, r.marks.length].join(':');
  if (sig !== tlSig) { tlSig = sig; renderTL(); $$('#rows .row').forEach((e, i) => { const m = r.marks[i]; e.children[2].textContent = m ? ts(m.s) : ''; }); if (itab === 'info') renderInsp(); }
  showStatus();
}
function showStatus() {
  const I = INFO; $('#stInfo').textContent = P ? outFmtText() + ' ・ ' + outFmt().codec + (I ? ` ・ 長さ ${fmtLen(I.sec)} ・ セリフ ${I.lines}本` : '') : '';
  $('#stVoice').textContent = I && I.missing ? `声がまだ ${I.missing}本（クリックでまとめて作る）` : I && I.quiet && !P.novoice ? `声なしのセリフ ${I.quiet}本（クリックで声の設定）` : ''; $('#stWarn').textContent = I && I.warns && I.warns.length ? `⚠ 注意 ${I.warns.length}件` : '';
}
function setT(t, src) {                                                    // 再生ヘッド（赤い線）を動かす
  T = Math.max(0, t); const ph = $('#ph'); if (ph) ph.style.left = (T * pps) + 'px'; $('#tcNow').textContent = tc(T);
  let c = -1; if (INFO) { const ms = INFO.marks; for (let i = 0; i < ms.length; i++) if (ms[i] && ms[i].s <= T + .001) c = i; }
  if (c !== curRow) { const o = rowAt(curRow), n = rowAt(c); if (o) o.classList.remove('cur'); if (n) n.classList.add('cur'); curRow = c; if (n && (src === 'play' || src === 'video') && playing()) n.scrollIntoView({ block: 'nearest' }); }
  if (src === 'scrub') { tFromRow = false; clearTimeout(pvT); pvWant = { t: T }; pump(); }
  if ((src === 'play' || src === 'video') && ph) { const sc = $('#tlscroll'), x = T * pps; if (x < sc.scrollLeft || x > sc.scrollLeft + sc.clientWidth - 40) sc.scrollLeft = Math.max(0, x - 60); }
}
async function voiceRow() {
  const r = P.rows[sel]; if (!r || r.k !== 'say' || !r.text || !cast(r.who)) return toast('声を聞くには、セリフの行をえらんでください');
  if (P.novoice && !r.vfile) return toast('この動画は「声なしで作る」になっています（動画の設定で変えられます）');
  const slow = setTimeout(() => toast('声のエンジンを起動しています（はじめの1回は30秒ほどかかります）', 9000), 2500); $('#stage').classList.add('busy');
  try { const v0 = ver, v = await api('/api/voice', { proj: pl(), row: sel }); play(v.url); gotInfo(v, v0); } catch (x) { fail(x); } finally { clearTimeout(slow); $('#stage').classList.remove('busy'); }
}
let voiceBusy = false;
async function voiceAll() {
  if (!INFO || voiceBusy) return; const todo = INFO.marks.map((m, i) => m && m.t0 != null && !m.v && !m.q ? i : -1).filter(i => i >= 0); if (!todo.length) return toast(INFO.quiet ? '作る声はありません（声なしのセリフは、字だけで出ます）' : '声はぜんぶ作成ずみです');
  voiceBusy = true; const v0 = ver; let n = 0; toast('声のエンジンを準備しています…', 9000);
  try { for (const i of todo) { if (ver !== v0) { toast('台本が変わったので、声の作成を止めました'); break; } const r = await api('/api/voice', { proj: pl(), row: i }); gotInfo(r, v0); n++; $('#stVoice').textContent = `声を作っています ${n} / ${todo.length}`; } if (ver === v0) toast(`声を ${n}本 作りました`); }
  catch (e) { fail(e); } finally { voiceBusy = false; showStatus(); }
}
async function thumbNow() {
  try { if (PB.on) stopPlay(false); setMode('edit'); await save(true); $('#stage').classList.add('busy'); const v0 = ver, r = await api('/api/thumb', { proj: pl() }); clearTimeout(pvT); pvWant = null; $('#pv').src = r.url; gotInfo(r, v0); tFromRow = false; setT(0, 'row'); toast('サムネイルを作って、自作フォルダーにも保存しました'); }
  catch (e) { fail(e); } finally { $('#stage').classList.remove('busy'); }
}

// ---------- 再生 ----------
// 編集中の再生は「かんたん再生」: 声・BGM・効果音は実際の時間どおりに鳴らし、絵はその時刻のコマを描けた分だけ出す（コマ送りになる）。なめらかな動きは、書き出した動画（完成動画）で見る。
const PB = { on: false, base: 0, raf: 0, ev: [], ei: 0, lat: .5, busy: false, ses: [] }, AV = new Audio(), AB = new Audio(); AB.loop = true;
const playing = () => PB.on || (mode === 'video' && !$('#pvv').paused);
function setPlayUI() { const b = $('#tPlay'); b.textContent = ''; b.append(ic(playing() ? 'stop' : 'play')); b.classList.toggle('on', playing()); }
function events() {
  const ev = [], ms = INFO.marks; if (P.bgm) ev.push({ t: 0, k: 'bgm', name: P.bgm });
  P.rows.forEach((r, i) => {
    const m = ms[i]; if (!m) return;
    if (r.k === 'say' && m.t0 != null) { if (m.v) ev.push({ t: m.t0, e: m.t1, k: 'voice', url: (m.f ? `/media/pv/${P.id}/` : '/media/voice/') + m.vf }); if (r.se && !M.syn[r.se]) ev.push({ t: m.t0, k: 'se', name: r.se }); }
    else if (r.k === 'se' && r.name && !M.syn[r.name]) ev.push({ t: m.s, k: 'se', name: r.name });
    else if (r.k === 'bgm' && r.name) ev.push({ t: m.s, k: 'bgm', name: r.name });
    else if (r.k === 'bgmstop') ev.push({ t: m.s, k: 'bgmstop' });
  });
  ev.push({ t: INFO.tend, k: 'bgmstop' }); return ev.sort((a, b) => a.t - b.t);
}
function fire(e, off) {
  if (e.k === 'voice') { AV.src = e.url; if (off > .05) AV.currentTime = off; AV.play().catch(() => {}); }
  else if (e.k === 'se') { const a = new Audio(`/media/se/${encodeURIComponent(e.name)}.wav`); a.volume = .7; a.play().catch(() => {}); PB.ses.push(a); if (PB.ses.length > 8) PB.ses.shift(); }
  else if (e.k === 'bgm') { AB.src = `/media/bgm/${encodeURIComponent(e.name)}.ogg`; AB.volume = Math.min(1, .32 * (P.bgmvol || .8)); if (off > .05) AB.currentTime = off; AB.play().catch(() => {}); }
  else if (e.k === 'bgmstop') AB.pause();
}
function play_() {
  if (!INFO || !P || PB.on) return; AU.pause();
  let t = T; if (tFromRow && INFO.marks[sel] && !multi()) t = INFO.marks[sel].s; if (t >= INFO.sec - .15) t = 0;
  clearTimeout(pvT); pvWant = null; PB.ev = events(); PB.on = true; PB.ei = 0; PB.base = performance.now() - t * 1000; let bgm = null;
  for (const e of PB.ev) { if (e.t > t) break; PB.ei++; if (e.k === 'bgm') bgm = e; else if (e.k === 'bgmstop') bgm = null; else if (e.k === 'voice' && e.e > t + .2) fire(e, t - e.t); }
  if (bgm) fire(bgm, t - bgm.t); if (INFO.missing) toast(`声をまだ作っていないセリフが ${INFO.missing}本 あります（その行は無音です）。「情報」→「声をまとめて作る」で作れます`, 5000);
  setPlayUI(); $('#tlHint').textContent = 'かんたん再生中（絵はコマ送りです。なめらかな動きは、書き出した動画で見られます）'; tick();
}
function tick() {
  if (!PB.on) return; const t = (performance.now() - PB.base) / 1000; if (!INFO || t >= INFO.sec) return stopPlay(true);
  while (PB.ei < PB.ev.length && PB.ev[PB.ei].t <= t) fire(PB.ev[PB.ei++], 0);
  setT(t, 'play');
  if (!PB.busy && !pvBusy) {
    PB.busy = true; const t0 = performance.now(), want = Math.min(INFO.sec - .05, t + PB.lat), v = ver;
    api('/api/still', { proj: pl(), t: want, w: P.wide ? 800 : 450 }).then(r => { if (PB.on && v === ver) $('#pv').src = r.url; PB.lat = Math.min(1.5, PB.lat * .6 + (performance.now() - t0) / 1000 * .4); }).catch(() => {}).finally(() => { PB.busy = false; });
  }
  PB.raf = requestAnimationFrame(tick);
}
function stopPlay(atEnd) {
  if (!PB.on) return; PB.on = false; cancelAnimationFrame(PB.raf); AV.pause(); AB.pause(); PB.ses.forEach(a => a.pause()); PB.ses = []; setPlayUI(); $('#tlHint').textContent = '';
  tFromRow = false; if (atEnd) setT(INFO ? INFO.sec - .05 : 0, 'row'); if (P && mode === 'edit') { pvWant = { t: T }; pump(); }
}
function togglePlay() { if (mode === 'video') { const v = $('#pvv'); if (v.paused) v.play().catch(() => {}); else v.pause(); return; } if (PB.on) stopPlay(false); else play_(); }
function seek(t) { if (!INFO) return; t = Math.min(INFO.sec - .04, Math.max(0, t)); if (PB.on) stopPlay(false); if (mode === 'video') { $('#pvv').currentTime = t; setT(t, 'video'); } else setT(t, 'scrub'); }
function setMode(m) {
  if (m === 'video' && !(P && P._video)) { toast('まだ書き出した動画がありません（右上の「書き出し」で作れます）', 4500); m = 'edit'; }
  if (PB.on) stopPlay(false); const v = $('#pvv'), im = $('#pv'); mode = m;
  if (m === 'video') { v.src = `/media/out/${encodeURIComponent(P._video)}?v=${P._vt || 0}`; v.style.display = ''; im.style.display = 'none'; clearTimeout(pvT); pvWant = null; setT(0, 'video'); $('#tlHint').textContent = '書き出した動画を再生しています（そのあとで台本を変えた分は、入っていません）'; }
  else { if (!v.paused) v.pause(); if (v.getAttribute('src')) { v.removeAttribute('src'); v.load(); } v.style.display = 'none'; im.style.display = ''; $('#tlHint').textContent = ''; }
  $$('#monmode .seg').forEach(b => b.classList.toggle('on', b.dataset.m === m)); setPlayUI();
}
function initMon() {
  const v = $('#pvv'); let raf = 0; const loop = () => { if (mode === 'video' && !v.paused) { setT(v.currentTime, 'video'); raf = requestAnimationFrame(loop); } };
  v.addEventListener('play', () => { setPlayUI(); cancelAnimationFrame(raf); loop(); }); v.addEventListener('pause', () => { setPlayUI(); if (mode === 'video') setT(v.currentTime, 'video'); }); v.addEventListener('ended', setPlayUI);
  v.addEventListener('click', togglePlay); $('#pv').addEventListener('click', () => $('#rows').focus());
  $('#tFirst').append(ic('first')); $('#tPrev').append(ic('prev')); $('#tNext').append(ic('next')); $('#bUndo').append(ic('undo')); $('#bRedo').append(ic('redo')); setPlayUI();
  $('#tFirst').onclick = () => seek(0); $('#tPrev').onclick = () => selectRow(sel - 1); $('#tNext').onclick = () => selectRow(sel + 1); $('#tPlay').onclick = togglePlay;
  $('#bVoice').onclick = voiceRow; $('#bThumb').onclick = thumbNow; $('#bHead').onclick = () => { if (mode === 'video') setMode('edit'); seek(0); };
  $$('#monmode .seg').forEach(b => { b.onclick = () => { setMode(b.dataset.m); if (b.dataset.m === 'edit') preview(true); }; });
}

// ---------- タイムライン ----------
const z2p = v => 2 * Math.pow(150, v / 100), p2z = p => 100 * Math.log(p / 2) / Math.log(150);
function hue(s) { let h = 0; for (const c of String(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
function renderTL() {
  const box = $('#tlin'); box.textContent = ''; const I = INFO; if (!I || !P) return; const sc = $('#tlscroll');
  if (tlFit) { pps = Math.max(2, Math.min(300, (sc.clientWidth - 30) / Math.max(1, I.sec))); tlFit = false; $('#zoom').value = p2z(pps); }
  const W = Math.max(I.sec * pps + 60, sc.clientWidth - 2); box.style.width = W + 'px';
  const step = [.5, 1, 2, 5, 10, 15, 30, 60, 120, 300].find(s => s * pps >= 70) || 600, ru = el('div', { class: 'ruler' });
  for (let t = 0; t * pps < W; t += step) ru.append(el('div', { class: 'tick', style: `left:${t * pps}px` }, `${Math.floor(t / 60)}:${p2(Math.floor(t % 60))}` + (step < 1 ? '.' + Math.round(t * 10) % 10 : '')));
  const tr = {}; for (const n of ['txt', 'say', 'bg', 'se', 'bgm']) tr[n] = el('div', { class: 'trk' });
  box.append(ru, tr.txt, tr.say, tr.bg, tr.se, tr.bgm, el('div', { id: 'ph' }));
  const ms = I.marks, n = Math.min(ms.length, P.rows.length), end = I.tend;
  const nextS = i => { for (let j = i + 1; j < n; j++) if (ms[j]) return ms[j].s; return end; };
  const clip = (t, s, e, cls, label, i, style, title) => { const c = el('div', { class: 'clip ' + cls, style: `left:${s * pps}px;width:${Math.max(4, (e - s) * pps - 1)}px;${style || ''}`, title: title || '' }, label); if (i != null) c.dataset.i = i; tr[t].append(c); return c; };
  const mk = (t, s, label, i, k, title) => clip(t, s, s, 'mk', label, i, `width:auto;max-width:130px;background:${KCOL[k]};` + (k === 'se' ? 'color:#222;' : ''), title);
  clip('txt', 0, Math.min(I.tdur, end), 'fix', 'サムネイル', null, '', '動画の最初に出る、サムネイルの絵'); clip('txt', end, I.sec, 'fix', 'おしまい', null, '', '最後のカード（題名とクレジット）');
  const bgs = [], bgms = []; if (P.bgm) bgms.push({ s: 0, name: P.bgm, i: null });
  for (let i = 0; i < n; i++) {
    const r = P.rows[i], m = ms[i]; if (!m) continue;
    if (r.k === 'say') {
      if (m.t0 == null) continue; const c = cast(r.who);
      clip('say', m.t0, m.t1, '', [c ? el('img', { src: faceUrl(r.who, r.ex), draggable: 'false' }) : null, r.text || ''], i, `background:hsl(${hue(r.who)} 42% 36%);` + (m.v ? '' : 'border-style:dashed;border-color:#cfd6e2;'), `${c ? (r.name || c.name) : ''}「${r.text || ''}」` + (m.v ? '' : '\n（声はまだ作っていません）'));
      if (r.se) mk('se', m.t0, '♪', i, 'se', r.se);
    }
    else if (r.k === 'bg') bgs.push({ s: m.s, i, r });
    else if (r.k === 'bgm') bgms.push({ s: m.s, name: r.name, i });
    else if (r.k === 'bgmstop') bgms.push({ s: m.s, name: '', i });
    else if (r.k === 'se') mk('se', m.s, M.syn[r.name] || (r.name || '効果音').replace(/^SE_/, '').replace(/^自作:/, ''), i, 'se', r.name || '');
    else if (r.k === 'fx' || r.k === 'on') mk('txt', m.s, r.k === 'on' ? '登場' : '動き', i, r.k, KINDS[r.k]);
    else if (r.k !== 'pause') clip('txt', m.s, Math.max(nextS(i), m.s + .3), '', r.k === 'black' ? '暗転' : (r.text || r.title || KINDS[r.k]), i, `background:${KCOL[r.k] || '#555'}`, KINDS[r.k] || '');
  }
  bgs.forEach((g, j) => clip('bg', g.s, j + 1 < bgs.length ? bgs[j + 1].s : end, 'bg', g.r.place || bgName(g.r.bg || '背景なし'), g.i, g.r.bg ? `background-image:url("${bgUrl(g.r.bg)}")` : '', g.r.bg || ''));
  bgms.forEach((g, j) => { if (!g.name) return; const c = clip('bgm', g.s, j + 1 < bgms.length ? bgms[j + 1].s : end, '', '♪ ' + bgmTitle(g.name), g.i, `background:${g.i == null ? '#22707d' : KCOL.bgm}`, g.i == null ? 'この動画の BGM（「動画の設定」で変えられます）' : g.name); if (g.i == null) c.dataset.set = '1'; });
  $('#ph').style.left = (T * pps) + 'px'; markSel();
}
function setPps(p) { const sc = $('#tlscroll'), off = T * pps - sc.scrollLeft; pps = Math.max(2, Math.min(300, p)); $('#zoom').value = p2z(pps); renderTL(); sc.scrollLeft = Math.max(0, T * pps - off); }
function fitTL() { tlFit = true; renderTL(); $('#tlscroll').scrollLeft = 0; }
function initTL() {
  const sc = $('#tlscroll'); let scrub = false;
  const at = e => { if (!INFO) return; seek((e.clientX - $('#tlin').getBoundingClientRect().left) / pps); };
  sc.addEventListener('mousedown', e => {
    if (e.button) return; const rc = sc.getBoundingClientRect(); if (e.clientY > rc.top + sc.clientHeight || e.clientX > rc.left + sc.clientWidth) return;       // スクロールバーの上
    const c = e.target.closest('.clip'); if (c && c.dataset.set) { itab = 'set'; renderInsp(); return; }
    if (c && c.dataset.i != null) { selectRow(+c.dataset.i, { shift: e.shiftKey }); return; } e.preventDefault(); scrub = true; at(e);
  });
  sc.addEventListener('dblclick', e => { const c = e.target.closest('.clip'); if (c && c.dataset.i != null) focusRow(+c.dataset.i); });
  window.addEventListener('mousemove', e => { if (scrub) at(e); }); window.addEventListener('mouseup', () => { scrub = false; });
  sc.addEventListener('scroll', () => { $('#tlheads').scrollTop = sc.scrollTop; });
  sc.addEventListener('wheel', e => { if (e.ctrlKey) { e.preventDefault(); setPps(pps * (e.deltaY < 0 ? 1.2 : 1 / 1.2)); } else if (!e.shiftKey && Math.abs(e.deltaY) > Math.abs(e.deltaX)) { e.preventDefault(); sc.scrollLeft += e.deltaY; } }, { passive: false });
  $('#zoom').oninput = e => setPps(z2p(+e.target.value)); $('#bFit').onclick = fitTL;
}

// ---------- 台本を開く・新しく作る・貼り付けて読み込む ----------
async function leaveOk() { if (dirty && P) { try { await save(true); } catch (e) { return ask('保存できませんでした。このまま移りますか？', '移る'); } } return true; }
async function open_(id) { if (!(await leaveOk())) return; try { load(await api('/api/project?id=' + encodeURIComponent(id))); closeDlg(); localStorage.setItem('last', id); renderMedia(); } catch (e) { fail(e); } }
async function fresh(wide) { if (!(await leaveOk())) return; load(newProject(wide)); closeDlg(); try { await save(true); } catch (e) { fail(e); } renderMedia(); $('#title').focus(); }
async function home() {
  let r; try { r = await api('/api/projects'); } catch (e) { return fail(e); }
  dialog('台本を開く', '', body => {
    body.append(el('div', { style: 'display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap' }, el('button', { class: 'btn pri', onclick: () => fresh(false) }, '＋ 新しいショート（縦）'), el('button', { class: 'btn pri', onclick: () => fresh(true) }, '＋ 新しいロング（横）'), el('span', { style: 'flex:1' }),
      el('button', { class: 'btn', onclick: () => api('/api/open', { what: 'out' }).catch(fail) }, '動画のフォルダーを開く')));
    if (!r.list.length) body.append(el('div', { class: 'hint' }, 'まだ台本がありません。上のボタンで作ってください。'));
    body.append(el('div', { class: 'cards' }, r.list.map(p => el('div', { class: 'card', onclick: () => open_(p.id) }, el('div', { class: 'th', style: `background-image:url("/media/out/${encodeURIComponent(p.id + '_サムネイル.jpg')}?v=${Math.round(p.mtime)}")` }),
      el('div', { class: 'ci' }, el('b', {}, p.title), el('small', {}, `${p.id} ・ ${p.wide ? '横' : '縦'} ・ ${p.rows}行 ・ ${new Date(p.mtime * 1000).toLocaleString('ja-JP', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' })}` + (p.video ? ' ・ 動画あり' : ''))),
      el('button', { class: 'ib x', title: '消す', onclick: async e => { e.stopPropagation(); if (!(await ask(`「${p.title}」を消しますか？\n台本フォルダーの「ごみ箱」に移します。できた動画は消えません。`, '消す'))) return; try { await api('/api/delete', { id: p.id }); } catch (x) { return fail(x); } if (P && P.id === p.id) { P.id = ''; dirty = false; clearTimeout(saveT); setSave(''); } home(); } }, ic('trash'))))));
  });
}
function importDlg() {
  dialog('台本を貼り付けて読み込む', '', body => {
    const t = el('textarea', { rows: 14, style: 'min-height:300px;overflow:auto', spellcheck: 'false', placeholder: '例:\n【シャーレのオフィス】\nユウカ「先生、領収書がまだ出ていませんよ」\n先生「ごめん、いま出すところだったんだ」\n（ユウカは小さくため息をついた）' });
    const go = async rep => {
      try {
        const r = await api('/api/import', { text: t.value, wide: P.wide }); if (!r.rows.length) return toast('行に直せるものがありませんでした');
        closeDlg(); if (r.title && !(P.title || '').trim()) { P.title = r.title; syncTop(); }
        if (rep) { P.rows = r.rows; sel = selA = 0; itab = 'row'; changed(true); } else insertRows(r.rows, P.rows.length ? range()[1] + 1 : 0);
        toast(`${r.rows.length} 行を入れました` + (r.unknown.length ? `。台帳にない名前は「声だけの人」にしました: ${r.unknown.join('、')}` : ''), 8000);
      } catch (e) { fail(e); }
    };
    body.append(el('div', { class: 'hint', style: 'margin-bottom:8px' }, '「名前「セリフ」」や「名前：セリフ」の行はセリフに、【 】や # で始まる行は場面に、それ以外はナレーションになります。長いセリフは文の切れ目で分け、表情は言葉からおおまかに付けます（あとで直せます）。'),
      t, el('div', { style: 'display:flex;gap:8px;margin-top:10px' }, el('button', { class: 'btn pri', onclick: () => go(false) }, 'えらんだ行の下に入れる'), el('button', { class: 'btn', onclick: async () => { if (await ask('いまの行をぜんぶ消して、貼り付けた台本と入れかえますか？\n（「元に戻す」で戻せます）', '入れかえる')) go(true); } }, 'いまの行と入れかえる')));
    setTimeout(() => t.focus(), 30);
  });
}

// ---------- 書き出し ----------
const PH = { check: '台本を確かめています', voicevox: '声のエンジンを起動しています（30秒ほど）', load: '準備しています', synth: '声を作っています', thumb: 'サムネイルを作っています', video: '絵を描いています', audio: '音を合わせています', mux: '1本にまとめています' };
let J = null, jobT = null, jobWas = '', expOpen = false, expForm = false;
const jobPct = j => { const p = j.total ? Math.min(100, 100 * (j.done || 0) / j.total) : 0; return ({ check: 2, voicevox: 4, load: 6, synth: 8 + p * .3, thumb: 40, video: 42 + p * .5, audio: 94, mux: 97 })[j.phase] || 0; };
async function pollJob() {
  clearTimeout(jobT); try { J = await api('/api/job'); } catch (e) { return; } const st = $('#stJob'); st.textContent = '';
  if (J.state === 'running') { const p = jobPct(J); st.append(el('span', { class: 'jb' }, el('i', { style: `width:${p}%` })), `書き出し中 ${Math.round(p)}%（${J.id}）`); jobT = setTimeout(pollJob, 1000); }
  else if (J.state === 'done') { st.textContent = `書き出し完了: ${J.name}`; if (P && P.id === J.id) { P._video = J.name; P._vt = J.t0; if (jobWas === 'running') { toast('動画ができました。モニターの「完成動画」で見られます', 5000); if (mode === 'edit') preview(true); } } }
  else if (J.state === 'error') st.append(el('span', { class: 'warn' }, '書き出しに失敗しました（クリックでくわしく）'));
  if (expOpen && (J.state !== jobWas || J.state === 'running')) renderExport(); jobWas = J.state;
}
function exportDlg() { if (!P) return; expForm = !(J && (J.state === 'running' || ((J.state === 'done' || J.state === 'error') && J.id === P.id))); expOpen = true; dialog('動画を書き出す', '', () => renderExport(), { narrow: true, onclose: () => { expOpen = false; } }); }
function renderExport() {
  const body = $('#dbody'), j = J || {}, I = INFO; body.textContent = '';
  if (j.state === 'running') {
    const p = j.total ? Math.min(100, Math.round(100 * (j.done || 0) / j.total)) : 0;
    return body.append(el('div', { class: 'iname' }, `書き出しています（${j.id}）`), el('div', { style: 'margin-top:8px' }, (PH[j.phase] || j.phase || '') + (j.total && (j.phase === 'synth' || j.phase === 'video') ? ` … ${p}%（${j.done || 0} / ${j.total}）` : '')), el('div', { class: 'bar' }, el('i', { style: `width:${jobPct(j)}%` })),
      el('div', { class: 'hint' }, `${Math.floor(j.elapsed / 60)}分${j.elapsed % 60}秒 たちました` + (j.sec ? `（動画の長さ ${j.sec}秒）` : '') + '。この窓を閉じても、書き出しは続きます。'),
      el('div', { style: 'margin-top:12px' }, el('button', { class: 'btn', onclick: async () => { if (await ask('書き出しをやめますか？', 'やめる', '続ける')) api('/api/cancel', {}).then(pollJob).catch(fail); } }, '書き出しをやめる')));
  }
  if (!expForm && j.state === 'done' && j.id === P.id) {
    return body.append(el('div', { class: 'iname', style: 'margin-bottom:8px' }, 'できました'), el('video', { controls: true, src: `/media/out/${encodeURIComponent(j.name)}?v=${j.t0}` }), el('div', { style: 'margin-top:8px' }, el('b', {}, j.name)), el('div', { class: 'hint' }, `長さ ${j.sec}秒 ・ ${j.mib} MB${j.fmt ? ' ・ ' + j.fmt : ''} ・ サムネイルの画像も、同じフォルダーに保存しました`),
      el('div', { style: 'display:flex;gap:8px;margin-top:10px;flex-wrap:wrap' }, el('button', { class: 'btn pri', onclick: () => api('/api/open', { what: 'out' }).catch(fail) }, 'フォルダーを開く'), el('button', { class: 'btn', onclick: () => { closeDlg(); setMode('video'); } }, 'モニターで見る'), el('button', { class: 'btn', onclick: () => { expForm = true; renderExport(); } }, 'もう一度書き出す…')),
      P.auto_ai ? el('div', { class: 'warnbox', id: 'autoDone', style: 'margin-top:12px' }, el('b', {}, '⚠ この動画は「全部 AI におまかせ」で作りました'), el('div', {}, '台本は、' + P.auto_ai + ' が書いたままです。公開する前に、かならず最後まで見て、台本を自分で直してから、もう一度書き出してください。')) : '',
      el('div', { class: 'hint', style: 'margin-top:12px' }, '公開するときは、概要欄にクレジット（声のソフトと話者の名前。「情報」タブでコピーできます）を入れてください。ブルーアーカイブの二次創作ガイドライン（非営利であること、ゲームの素材をそのまま使うだけの動画にしないこと など）も、公開の前に確かめてください。このアプリは、動画を作るだけで、投稿はしません。'));
  }
  if (!expForm && j.state === 'error' && j.id === P.id) {
    return body.append(el('div', { class: 'iname', style: 'margin-bottom:8px' }, '書き出せませんでした'), el('div', { class: 'err' }, j.error || ''), el('details', { style: 'margin-top:8px' }, el('summary', { class: 'hint' }, 'くわしい記録'), el('div', { class: 'err' }, j.log || '（記録はありません）')), el('div', { style: 'margin-top:12px' }, el('button', { class: 'btn', onclick: () => { expForm = true; renderExport(); } }, 'もう一度ためす…')));
  }
  const F = M.fmt, pick = (key, opts, def = '') => { const s = el('select', {}, opts.map(o => el('option', { value: o[0] }, o[1]))); s.value = opts.some(o => o[0] === String(P[key] || def)) ? String(P[key] || def) : def; s.onchange = () => { if (s.value === def) delete P[key]; else P[key] = key === 'crf' ? +s.value : s.value; changed(); showStatus(); renderExport(); }; return s; };
  const o = outFmt(), big = o.short > 1080, slow = (big ? (o.short > 1440 ? 2.5 : 1.6) : 1) * (o.fps > 30 ? 2 : 1) * (P.codec === 'h265' ? 1.5 : 1), notes = [];
  if (big) notes.push(`${o.short === 2160 ? '4K' : '1440p'} は、1080p で描いた絵を拡大して保存します。絵そのものが細かくなるわけではありませんが、YouTube では、より高い画質の設定で見られるようになります。ファイルは、かなり大きくなります。`);
  if (o.fps > 30) notes.push('60fps は、動きがなめらかになります。絵を描く時間は、約 2 倍です。');
  if (P.codec === 'h265') notes.push('H.265 は、古い PC やスマホでは再生できないことがあります（YouTube への投稿には使えます）。');
  body.append(el('div', { class: 'kv' }, el('label', {}, 'ファイル名'), el('div', {}, `${P.id || '（番号は自動）'}_${(P.title || '無題').trim() || '無題'}.mp4`), el('label', {}, '保存先'), el('div', {}, M.out),
    el('label', {}, '長さ'), el('div', {}, I ? `${fmtLen(I.sec)}（${tc(I.sec)}）` : '—'), el('label', {}, '声'), el('div', {}, I ? (I.missing ? `${I.missing}本は、これから作ります（その分、時間がかかります）` : I.quiet && I.quiet === I.lines ? '声なしで作ります（字だけ）' : I.quiet ? `${I.quiet}本は声なし。ほかは作成ずみ` : 'ぜんぶ作成ずみ') : '—'),
    el('label', {}, '解像度'), el('div', {}, pick('res', F.res)), el('label', {}, 'コマ数'), el('div', {}, pick('fps', F.fps)), el('label', {}, '圧縮の形式'), el('div', {}, pick('codec', F.codec)), el('label', {}, '画質'), el('div', {}, pick('crf', F.crf, '20')),
    el('label', {}, 'できる動画'), el('div', { id: 'expFmt' }, `MP4（${o.codec} / AAC）・ ${o.w}×${o.h}（${P.wide ? '横' : '縦'}）・ ${o.fps}fps`)),
    el('div', { class: 'hint', id: 'expNote', style: notes.length ? 'margin:-4px 0 10px' : 'display:none' }, notes.join(' ')),
    el('ul', { class: 'wl', style: I && I.warns && I.warns.length ? '' : 'display:none' }, ((I && I.warns) || []).map(x => el('li', {}, x))),
    el('div', { style: 'display:flex;gap:8px;align-items:center' }, el('button', { class: 'btn pri', style: 'padding:6px 22px', onclick: build }, '書き出す'), el('span', { class: 'hint' }, `サムネイルの画像もいっしょに作ります。1分の動画で、およそ ${Math.round(2 * slow)}〜${Math.round(3 * slow)} 分かかります。`)));
}
// いまの台本の、書き出しの形式（解像度・コマ数・圧縮の形式）。選択肢は outfmt.py（M.fmt）
const outFmtText = () => { const o = outFmt(); return `${o.w}×${o.h}（${P.wide ? '横' : '縦'}）・ ${o.fps}fps`; };
function outFmt() { const short = +(P.res || 1080) || 1080, long = Math.floor(short * 16 / 9); return { short, w: P.wide ? long : short, h: P.wide ? short : long, fps: +(P.fps || 30) || 30, codec: P.codec === 'h265' ? 'H.265' : 'H.264' }; }
async function build() {
  if (!P.rows.some(r => r.k === 'say' && r.text && cast(r.who))) return toast('セリフが 1 つもありません');
  if (!(P.title || '').trim()) { closeDlg(); $('#title').focus(); return toast('動画の題名を入れてください（画面のいちばん上）'); }
  try { if (PB.on) stopPlay(false); const v = ver, r = await api('/api/build', { proj: pl() }); P.id = r.id; if (pcache) pcache.id = r.id; if (v === ver) { dirty = false; clearTimeout(saveT); setSave('保存ずみ'); } localStorage.setItem('last', P.id); expForm = false; jobWas = ''; pollJob(); } catch (e) { fail(e); }
}
async function quit() { if (!(await ask('アプリを終わりますか？（台本は保存されます）', '終了する'))) return; try { if (PB.on) stopPlay(false); if (dirty && P && P.id) await save(true); await api('/api/quit', {}); } catch (e) {} setTimeout(() => { document.body.textContent = ''; document.body.append(el('div', { class: 'pad' }, '終了しました。このタブは閉じてかまいません。')); }, 600); }

// ---------- メニュー・キー操作 ----------
const ADDS = ['say', 'bg', 'narr', 'choice', null, 'on', 'se', 'pause', 'black', 'slam', 'fx', 'card', 'bgm', 'bgmstop', 'chapter'];
const addItems = () => ADDS.map(k => k ? [k === 'on' ? '登場（舞台に出す人を決める）' : k === 'pause' ? '間（何も起きない時間）' : k === 'chapter' ? '幕の札（ロング向け）' : KINDS[k], k === 'say' ? 'Ctrl+Enter' : '', () => add(k)] : null);
const MENUS = [
  ['ファイル', () => [['新しいショート（縦）', '', () => fresh(false)], ['新しいロング（横）', '', () => fresh(true)], ['台本を開く…', 'Ctrl+O', home], null, ['保存', 'Ctrl+S', () => save().catch(fail)], ['台本を貼り付けて読み込む…', 'Ctrl+I', importDlg], ['AI で台本を書く（Gemini / Claude）…', 'Ctrl+G', () => aiDlg()], ['AI に字幕の見た目を提案してもらう…', '', () => subAiDlg()], ['全部 AI におまかせ（おすすめしません）…', '', () => autoDlg()], null,
    ['動画を書き出す…', 'Ctrl+M', exportDlg], ['動画のフォルダーを開く', '', () => api('/api/open', { what: 'out' }).catch(fail)], ['台本のフォルダーを開く', '', () => api('/api/open', { what: 'scripts' }).catch(fail)], null, ['終了', '', quit]]],
  ['編集', () => [['元に戻す', 'Ctrl+Z', undo], ['やり直す', 'Ctrl+Y', redo], null, ['切り取り', 'Ctrl+X', cutRows], ['コピー', 'Ctrl+C', copyRows], ['貼り付け', 'Ctrl+V', pasteRows], ['複製', 'Ctrl+D', dupRows], ['削除', 'Delete', delRows], null, ['すべての行をえらぶ', 'Ctrl+A', selectAll], ['上へ動かす', 'Alt+↑', () => moveRows(-1)], ['下へ動かす', 'Alt+↓', () => moveRows(1)]]],
  ['行を足す', addItems],
  ['再生', () => [['再生・停止', 'Space', togglePlay], ['最初へ', 'Home', () => seek(0)], ['前の行', '↑', () => selectRow(sel - 1)], ['次の行', '↓', () => selectRow(sel + 1)], null, ['この行の声を聞く', '', voiceRow], ['声をまとめて作る', '', voiceAll], ['サムネイルを見る', '', thumbNow], null,
    ['モニター: 編集中の台本', '', () => { setMode('edit'); preview(true); }], ['モニター: 完成動画', '', () => setMode('video')]]],
  ['声・素材', () => [['声の設定（声のソフト・キャラの声）…', '', () => voiceDlg()], ['音声ファイルをまとめて割り当てる…', '', () => bulkVfile()], ['セリフをテキストに書き出す…', '', () => linesDlg()], null, ['オリジナルキャラ（自分の立ち絵のキャラ）…', '', () => ocDlg()], ['自分の素材のフォルダーを開く', '', openOwn], ['素材を読み直す', '', reloadMedia], ['抽出ツールとの連携（ゲームの素材を取り出す）…', '', () => { mtab = 'ext'; $('#mbody').scrollTop = 0; renderMedia(); exLoad(true); }], null, ['AI の設定（Gemini・Claude の API キー）…', '', () => aiSetDlg()]]],
  ['表示', () => [['タイムライン: 全体を表示', '￥', fitTL], ['タイムライン: 拡大', '＋', () => setPps(pps * 1.3)], ['タイムライン: 縮小', '－', () => setPps(pps / 1.3)], null, ['プロパティ', '', () => { itab = 'row'; renderInsp(); }], ['動画の設定（BGM・サムネイル・字幕の見た目）', '', () => { itab = 'set'; renderInsp(); }], ['情報（長さ・注意・クレジット）', '', () => { itab = 'info'; renderInsp(); }], null, ['パネルの大きさを元に戻す', '', resetLay]]],
  ['ヘルプ', () => [['キー操作の一覧', 'F1', keysDlg], ['このアプリについて', '', aboutDlg]]],
];
let menuOpen = null;
function closeMenu() { $$('.mdrop').forEach(e => e.remove()); $$('.mn').forEach(e => e.classList.remove('on')); if (menuOpen && menuOpen.classList) menuOpen.classList.remove('on'); menuOpen = null; }
function showMenu(items, x, y, anchor) {
  closeMenu(); const d = el('div', { class: 'mdrop' }, items.map(it => it ? el('div', { class: 'mi', onclick: () => { closeMenu(); it[2](); } }, el('span', {}, it[0]), el('small', {}, it[1] || '')) : el('div', { class: 'msep' }))); document.body.append(d);
  d.addEventListener('mousedown', e => e.preventDefault());               // メニューを押しても、文字の欄のカーソルと選択をそのままにする
  d.style.left = Math.max(4, Math.min(x, innerWidth - d.offsetWidth - 4)) + 'px'; d.style.top = Math.max(4, Math.min(y, innerHeight - d.offsetHeight - 4)) + 'px'; menuOpen = anchor || d; if (anchor) anchor.classList.add('on');
}
function textMenu(t, x, y) {                                               // 文字の欄の右クリック（アプリの窓では、ブラウザーのメニューが出ないので、自前で出す）
  const ins = s => { t.focus(); document.execCommand('insertText', false, s); };
  showMenu([['切り取り', 'Ctrl+X', () => { t.focus(); document.execCommand('cut'); }], ['コピー', 'Ctrl+C', () => { t.focus(); document.execCommand('copy'); }],
    ['貼り付け', 'Ctrl+V', () => api('/api/clip', {}).then(r => { if (r.text) ins(t.tagName === 'TEXTAREA' ? r.text : r.text.replace(/[\r\n]+/g, ' ')); else toast('貼り付ける文字がありません'); }).catch(() => toast('ここからは貼り付けられませんでした。Ctrl+V で貼り付けできます'))], null, ['すべて選択', 'Ctrl+A', () => { t.focus(); t.select(); }]], x, y);
}
function rowMenu(x, y) {
  const r = P.rows[sel]; showMenu([['下にセリフを足す', 'Ctrl+Enter', () => add('say')], ['下に場面を足す', '', () => add('bg')], null, ['切り取り', 'Ctrl+X', cutRows], ['コピー', 'Ctrl+C', copyRows], ['貼り付け', 'Ctrl+V', pasteRows], ['複製', 'Ctrl+D', dupRows], null, ['上へ動かす', 'Alt+↑', () => moveRows(-1)], ['下へ動かす', 'Alt+↓', () => moveRows(1)], null,
    ['ここから再生', 'Space', () => { tFromRow = true; if (PB.on) stopPlay(false); if (mode === 'video') setMode('edit'); play_(); }], ...(r && r.k === 'say' ? [['この行の声を聞く', '', voiceRow]] : []), null, ['削除', 'Delete', delRows]], x, y);
}
function initMenus() {
  const bar = $('#menus'); MENUS.forEach(([name, items]) => { const m = el('div', { class: 'mn' }, name); const open = () => { const rc = m.getBoundingClientRect(); showMenu(items(), rc.left, rc.bottom, m); };
    m.addEventListener('mousedown', e => { e.preventDefault(); if (menuOpen === m) closeMenu(); else open(); }); m.addEventListener('mouseenter', () => { if (menuOpen && menuOpen !== m && menuOpen.classList && menuOpen.classList.contains('mn')) open(); }); bar.append(m); });
  document.addEventListener('mousedown', e => { if (menuOpen && !e.target.closest('.mdrop') && !e.target.closest('.mn') && !e.target.closest('#bMore')) closeMenu(); }, true);
  window.addEventListener('blur', closeMenu);
  document.addEventListener('contextmenu', e => {                          // 行の上は行のメニュー（app.js）、文字の欄は文字のメニュー、そのほかは何も出さない
    if (e.defaultPrevented || !e.target.closest) return; const t = e.target.closest('textarea,input:not([type=checkbox]):not([type=range]):not([type=color]):not([type=file])'); e.preventDefault();
    if (t && !t.disabled && !t.readOnly) textMenu(t, e.clientX, e.clientY);
  });
  $('#bMore').onclick = e => { const rc = e.currentTarget.getBoundingClientRect(); showMenu(addItems().slice(5), rc.left, rc.bottom + 2, e.currentTarget); };
}
const KEYS = [['Space', '再生・停止（編集中は「かんたん再生」）'], ['↑ / ↓', '前の行・次の行をえらぶ（Shift で範囲）'], ['Enter', 'えらんだ行の文字を打ちはじめる'], ['Esc', '文字を打つのをやめる・窓を閉じる'], ['Ctrl+Enter', '下にセリフを足す（話す人は、前の2人を交互に）'], ['Alt+↑ / Alt+↓', '行を上・下へ動かす'],
  ['Ctrl+D', '行を複製'], ['Delete', '行を削除'], ['Ctrl+C / X / V', '行をコピー・切り取り・貼り付け'], ['Ctrl+A', 'すべての行をえらぶ'], ['Ctrl+Z / Ctrl+Y', '元に戻す・やり直す'], ['Ctrl+S', '保存（ふだんは自動で保存されます）'], ['Ctrl+O', '台本を開く'], ['Ctrl+I', '台本を貼り付けて読み込む'], ['Ctrl+G', 'AI で台本を書く（Gemini / Claude）'], ['Ctrl+M', '動画を書き出す'],
  ['Home', '再生ヘッドを最初へ'], ['＋ / －', 'タイムラインを拡大・縮小（Ctrl+ホイールでも）'], ['￥', 'タイムラインの全体を表示'], ['F1', 'この一覧']];
function keysDlg() { dialog('キー操作の一覧', '', body => body.append(el('table', { class: 'keys' }, KEYS.map(k => el('tr', {}, el('td', {}, k[0]), el('td', {}, k[1])))), el('div', { class: 'hint', style: 'margin-top:10px' }, '文字を打っている間は、Ctrl+Z などは「打った文字」に効きます。行に効かせたいときは、Esc で入力をやめてから押します。')), { narrow: true }); }
function aboutDlg() {
  dialog('このアプリについて', '', body => body.append(el('div', { style: 'display:flex;gap:14px;align-items:center;margin-bottom:12px' }, el('img', { src: '/ui/logo.png', style: 'width:56px;height:56px' }), el('div', {}, el('div', { class: 'iname' }, '放課後シアター スタジオ'), el('div', { class: 'hint' }, '台本から、声つきの会話劇の動画を作るアプリ（個人のファン活動用）'))),
    el('div', {}, '台本を書くと、立ち絵・背景・声・BGM を組み合わせた動画（MP4）とサムネイルを書き出します。動画づくりは PC の中だけで動き、動画の投稿もしません。'),
    el('div', { style: 'margin-top:8px' }, 'インターネットへ送るのは、AI の機能（台本を書く・字幕の見た目の提案・おまかせ作成）を自分で使ったときだけです。そのとき、入力したお題・キャラの名前・注文の文が、「AI の設定」でえらんだ AI（Google の Gemini か Anthropic の Claude）へ送られます（台本のファイル・画像・音は送りません）。使わなければ、何も送りません。'),
    el('div', { class: 'hint', style: 'margin-top:10px' }, '声の合成: VOICEVOX・AivisSpeech（動画の最後と概要欄に、話者名のクレジットが必要です）、A.I.VOICE（入っている PC だけ）、ほかのソフトで作った音声ファイル（VOICEROID など。それぞれの利用規約の範囲で）。素材: ブルーアーカイブ（公式の二次創作ガイドラインの範囲で、非営利で使ってください）。ゲームの素材がない PC でも、自分の画像・曲と、色の背景で動画を作れます。この exe は入り口で、本体・素材・声のエンジンはこの PC のフォルダーにあるため、exe だけをほかの PC へ持っていっても動きません。')), { narrow: true });
}
const typing = () => { const a = document.activeElement; return !!a && (a.tagName === 'TEXTAREA' || a.tagName === 'SELECT' || (a.tagName === 'INPUT' && !/^(checkbox|range|color)$/.test(a.type))); };
function initKeys() {
  document.addEventListener('keydown', e => {
    if (e.isComposing || e.keyCode === 229 || $('.mask.top') || !P) return;                       // 日本語の変換中・確認の窓が出ている間は、何もしない
    const k = (e.ctrlKey || e.metaKey ? 'c+' : '') + (e.altKey ? 'a+' : '') + (e.shiftKey ? 's+' : '') + (e.key.length === 1 ? e.key.toLowerCase() : e.key), dlg = $('#mask').classList.contains('on');
    if (e.key === 'Escape') { if (menuOpen) return closeMenu(); if (dlg) return closeDlg(); if (typing()) { document.activeElement.blur(); $('#rows').focus(); } return; }
    if (dlg) { if (k === 'c+s' || k === 'c+o') e.preventDefault(); return; }
    const G = { 'c+s': () => save().catch(fail), 'c+o': home, 'c+m': exportDlg, 'c+i': importDlg, 'c+g': () => aiDlg(), 'c+Enter': () => add('say'), 'a+ArrowUp': () => moveRows(-1), 'a+ArrowDown': () => moveRows(1), 'c+d': dupRows, 'F1': keysDlg };
    if (G[k]) { e.preventDefault(); return G[k](); }
    if (typing()) return;
    if (!e.ctrlKey && !e.altKey) { if (e.key === '+' || e.key === ';' || e.key === '=') { e.preventDefault(); return setPps(pps * 1.3); } if (e.key === '-') { e.preventDefault(); return setPps(pps / 1.3); } if (e.key === '\\' || e.key === '¥') { e.preventDefault(); return fitTL(); } }
    const L = { 'c+z': undo, 'c+y': redo, 'c+s+z': redo, 'c+c': copyRows, 'c+x': cutRows, 'c+v': pasteRows, 'c+a': selectAll, 'Delete': delRows, 'ArrowUp': () => selectRow(sel - 1), 'ArrowDown': () => selectRow(sel + 1), 's+ArrowUp': () => selectRow(sel - 1, { shift: true }), 's+ArrowDown': () => selectRow(sel + 1, { shift: true }),
      'Home': () => seek(0), 'Enter': () => focusRow(sel), ' ': togglePlay };
    if (L[k]) { e.preventDefault(); L[k](); }
  });
  document.addEventListener('click', e => { const b = e.target.closest && e.target.closest('button'); if (b) b.blur(); });          // ボタンを押したあとの Space が、もう一度そのボタンを押さないように
  document.addEventListener('mousedown', e => { const p = e.target.closest && e.target.closest('.panel'); if (p && !p.classList.contains('act')) { $$('.panel.act').forEach(x => x.classList.remove('act')); p.classList.add('act'); } });
}

// ---------- パネルの大きさ ----------
const LAY0 = innerWidth >= 1800 ? { lw: 340, rwW: 800, rwT: 960, ih: 400, mw: 460, th: 270 } : { lw: 300, rwW: 540, rwT: 700, ih: 330, mw: 350, th: 236 }; let LAY = Object.assign({}, LAY0);       // 大きい画面では、はじめから広めに
function effLay() {                                                        // 窓が小さいときは、覚えている大きさより小さくして、台本のパネルの幅を残す
  const W = innerWidth, H = innerHeight, e = Object.assign({}, LAY); e.lw = Math.min(e.lw, Math.round(W * .18)); e.rwW = Math.min(e.rwW, Math.round(W * .42)); e.rwT = Math.min(e.rwT, Math.round(W * .44));
  e.mw = Math.min(e.mw, Math.round(e.rwT * .5)); e.th = Math.min(e.th, Math.round(H * .28)); e.ih = Math.min(e.ih, Math.round((H - e.th - 70) * .42)); return e;      // 横長の動画では、モニターの絵が小さくなりすぎないように、プロパティの高さをおさえる
}
function applyLay() { const s = $('#app').style; for (const [k, v] of Object.entries(effLay())) s.setProperty('--' + k, v + 'px'); }
function resetLay() { LAY = Object.assign({}, LAY0); localStorage.removeItem('lay'); applyLay(); afterLay(); }
function afterLay() { if (P) { growAll(); tlFit = true; renderTL(); } }
function initLay() {
  try { Object.assign(LAY, JSON.parse(localStorage.getItem('lay') || '{}')); } catch (e) {} applyLay();
  const G = { g1: () => ['lw', 'x', 1, 200, 560], g2: () => P && P.wide ? ['rwW', 'x', -1, 340, 1100] : ['rwT', 'x', -1, 480, 1300], g3: () => P && P.wide ? ['ih', 'y', -1, 120, 800] : ['mw', 'x', 1, 200, 800], g4: () => ['th', 'y', -1, 110, 600] };
  for (const [id, f] of Object.entries(G)) $('#' + id).addEventListener('mousedown', e => {
    e.preventDefault(); const [key, ax, sg, lo, hi] = f(), s0 = ax === 'x' ? e.clientX : e.clientY, v0 = effLay()[key], g = e.currentTarget; g.classList.add('drag'); document.body.style.cursor = ax === 'x' ? 'col-resize' : 'row-resize';
    const mv = x => { LAY[key] = Math.max(lo, Math.min(hi, v0 + sg * ((ax === 'x' ? x.clientX : x.clientY) - s0))); applyLay(); };
    const up = () => { window.removeEventListener('mousemove', mv); window.removeEventListener('mouseup', up); g.classList.remove('drag'); document.body.style.cursor = ''; localStorage.setItem('lay', JSON.stringify(LAY)); afterLay(); };
    window.addEventListener('mousemove', mv); window.addEventListener('mouseup', up);
  });
  let rz = null; window.addEventListener('resize', () => { applyLay(); clearTimeout(rz); rz = setTimeout(afterLay, 200); });
}

// ---------- はじめ ----------
function initTop() {
  $('#title').oninput = e => { P.title = e.target.value; changed(); setTitle(); };
  $('#fmt').onchange = e => { P.wide = e.target.value === '1'; syncTop(); tlFit = true; changed(true); };
  $('#bExport').onclick = exportDlg; $('#bUndo').onclick = undo; $('#bRedo').onclick = redo; $('#bImport').onclick = importDlg;
  $$('#addbar [data-add]').forEach(b => { b.onclick = () => add(b.dataset.add); });
  $$('#mtabs .tab').forEach(t => { t.onclick = () => { mtab = t.dataset.t; $('#mq').value = ''; bgLimit = 60; $('#mbody').scrollTop = 0; renderMedia(); if (mtab === 'ext') exLoad(true); }; });
  let mqT = null; $('#mq').oninput = () => { clearTimeout(mqT); mqT = setTimeout(() => { bgLimit = 60; renderMedia(); }, 180); };
  $$('#itabs .tab').forEach(t => { t.onclick = () => { itab = t.dataset.t; renderInsp(); }; });
  $('#dq').oninput = () => dFilter && dFilter(); $('#dclose').onclick = closeDlg; $('#mask').addEventListener('mousedown', e => { if (e.target.id === 'mask') closeDlg(); });
  $('#bAi').onclick = () => aiDlg(); $('#stVoice').onclick = () => INFO && INFO.missing ? voiceAll() : voiceDlg(); $('#stWarn').onclick = () => { itab = 'info'; renderInsp(); }; $('#stJob').onclick = exportDlg;
  window.addEventListener('beforeunload', () => { if (dirty && P && P.id) fetch('/api/save', { method: 'POST', keepalive: true, headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' }, body: JSON.stringify({ proj: pl() }) }); });
}
(async () => {
  try {
    initLay(); initMenus(); initKeys(); initRows(); initMon(); initTL(); initTop();
    M = await api('/api/meta'); M.map = Object.fromEntries(M.cast.map(c => [c.id, c]));
    const last = localStorage.getItem('last'), ps = (await api('/api/projects')).list, id = ps.find(p => p.id === last) ? last : (ps[0] && ps[0].id);
    if (id) load(await api('/api/project?id=' + encodeURIComponent(id))); else { load(newProject(false)); home(); }
    renderMedia(); $('#rows').focus();
  } catch (e) { document.body.prepend(el('div', { class: 'err pad' }, '起動できませんでした: ' + e.message)); console.error(e); }
})();
