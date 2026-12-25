'use strict';
// 放課後シアター スタジオ: 画面の動き（その3）— 声の設定 / 音声ファイルを行に割り当てる / セリフをテキストに書き出す / Gemini で台本を書く
//   app.js の部品（el・api・dialog など）を使う。app2.js より先に読みこむ（メニューから呼ばれるため）。

// ---------- 声の設定（声のソフト・キャラごとの声） ----------
const ENGST = { up: '動いています', can: 'この PC にあります（使うときに自動で起動します）', none: 'この PC に見つかりません' };
let VD = null;                                                             // 声の設定の窓に出している中身（声のソフトの様子・変えたキャラの声）
function voiceChanged(who, label) { const c = cast(who); if (c) c.voice = label; pcache = null; renderRows(); renderInsp(); preview(true); }
async function voiceDlg() {
  let r; try { r = await api('/api/engines?fresh=1'); } catch (e) { return fail(e); }
  VD = { info: r, edit: null, list: {}, busy: '' };
  dialog('声の設定', '', body => {
    const I = VD.info, usable = I.engines.filter(e => e.state !== 'none');
    body.append(el('div', { class: 'sec' }, '声のソフト'));
    for (const e of I.engines) body.append(el('div', { class: 'li' }, el('span', { class: 'dot ' + e.state }), el('b', { style: 'width:110px' }, e.label), el('span', { class: 'nm', style: e.state === 'none' ? 'color:var(--sub)' : '' }, ENGST[e.state] || e.state)));
    const dll = el('input', { type: 'text', placeholder: 'AI.Talk.Editor.Api.dll の場所（ふつうは空のままで自動で見つかります）', spellcheck: 'false', style: 'flex:1;min-width:0' }); dll.value = I.aivoice_dll || '';
    body.append(el('div', { class: 'hint', style: 'margin:6px 0 4px' }, 'A.I.VOICE は、A.I.VOICE Editor が入っている PC で使えます。見つからないときだけ、入れた場所の AI.Talk.Editor.Api.dll を下に書いて「確かめる」を押してください。' + (I.aivoice_found ? '（見つかった場所: ' + I.aivoice_found + '）' : '')),
      el('div', { style: 'display:flex;gap:6px' }, dll, el('button', { class: 'btn sm', onclick: async () => { try { VD.info = await api('/api/conf', { aivoice_dll: dll.value }); dFilter(); toast(VD.info.engines.find(e => e.id === 'aivoice').state === 'none' ? 'A.I.VOICE は見つかりませんでした' : 'A.I.VOICE が見つかりました'); } catch (e) { fail(e); } } }, '確かめる')),
      el('div', { class: 'hint', style: 'margin-top:8px' }, 'VOICEROID2 など、ここにないソフトの声を使うとき: そのソフトでセリフを音声ファイルに保存して、行に割り当てます（下のボタン）。声のソフトが 1 つもなくても、「声なしで作る」で動画は作れます。'),
      el('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;margin-top:8px' }, el('button', { class: 'btn', onclick: () => bulkVfile() }, '音声ファイルをまとめて割り当てる…'), el('button', { class: 'btn', onclick: () => linesDlg() }, 'セリフをテキストに書き出す…'),
        (() => { const c = el('input', { type: 'checkbox' }); c.checked = !!P.novoice; c.onchange = () => { if (c.checked) P.novoice = true; else delete P.novoice; changed('row'); preview(true); }; return el('label', { class: 'chk' }, c, 'この動画は、声なしで作る'); })()));

    const who = [...new Set([...usedCast(), ...Object.keys(I.map || {}).filter(w => cast(w))])];
    body.append(el('div', { class: 'sec' }, 'キャラの声（ここで変えると、このアプリのすべての台本に効きます）'));
    if (!who.length) body.append(el('div', { class: 'hint' }, 'この台本には、まだセリフがありません。セリフを足すと、ここに話す人が出ます。'));
    for (const w of who) {
      const c = cast(w), over = (I.map || {})[w], ed = VD.edit && VD.edit.who === w ? VD.edit : null;
      body.append(el('div', { class: 'li vrow' }, el('img', { class: 'vface', src: faceUrl(w, ''), draggable: 'false' }), el('b', { style: 'width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap' }, c.name), el('span', { class: 'nm' }, c.voice || '（声なし）', over ? el('small', {}, ' ・ 変えてあります') : null),
        el('button', { class: 'btn sm', onclick: () => { VD.edit = ed ? null : { who: w, eng: over && over.eng || (usable[0] || {}).id || '', name: over && over.name || '', style: over && over.style || '', speed: over && over.speed || '' }; dFilter(); if (VD.edit) loadVoices(VD.edit.eng); } }, ed ? '閉じる' : '変える…'),
        over ? el('button', { class: 'btn sm', title: 'はじめの声（VOICEVOX）に戻します', onclick: async () => { try { const r = await api('/api/vmap', { who: w }); delete VD.info.map[w]; if (ed) VD.edit = null; voiceChanged(w, r.voice); dFilter(); } catch (e) { fail(e); } } }, '元に戻す') : null));
      if (ed) body.append(voiceEditor(ed, usable));
    }
    body.append(el('div', { class: 'hint', style: 'margin-top:12px' }, '声を変えたあとは、「この行の声を聞く」でたしかめてください。動画の最後のクレジットも、えらんだ声の名前に変わります。VOICEVOX・AivisSpeech の声は、動画と概要欄に話者名の表記が必要です。A.I.VOICE や VOICEROID は、それぞれの利用規約（個人・非営利の範囲、商用のときの手続きなど）を確かめて使ってください。'));
  });
}
async function loadVoices(eng) {                                           // その声のソフトの話者の一覧（はじめの 1 回は、ソフトの起動を待つ）
  if (!eng || VD.list[eng]) return dFilter && dFilter(); VD.busy = eng; dFilter();
  try { VD.list[eng] = (await api('/api/voices', { eng })).list; } catch (e) { VD.list[eng] = null; VD.err = e.message; }
  if (VD.busy === eng) VD.busy = ''; const ed = VD.edit;
  if (ed && ed.eng === eng && VD.list[eng] && !VD.list[eng].some(s => s.name === ed.name)) { const s = VD.list[eng][0]; ed.name = s ? s.name : ''; ed.style = s ? (s.styles[0] || '') : ''; }
  if ($('#mask').classList.contains('on') && $('#dtitle').textContent === '声の設定') dFilter();
}
function voiceEditor(ed, usable) {
  const box = el('div', { class: 'vedit' });
  if (!usable.length) { box.append(el('div', { class: 'hint' }, '使える声のソフトが、この PC に見つかりません。音声ファイルを割り当てるか、「声なしで作る」を使ってください。')); return box; }
  const se = el('select', {}, usable.map(e => el('option', { value: e.id }, e.label))); se.value = ed.eng; se.onchange = () => { ed.eng = se.value; ed.name = ''; ed.style = ''; loadVoices(ed.eng); };
  const list = VD.list[ed.eng]; box.append(el('div', { class: 'f' }, el('label', {}, '声のソフト'), el('div', { class: 'fc' }, se)));
  if (VD.busy === ed.eng) { box.append(el('div', { class: 'hint' }, '声の一覧を読んでいます…（ソフトが止まっているときは、起動に 30 秒ほどかかります）')); return box; }
  if (!list) { box.append(el('div', { class: 'err' }, '声の一覧を読めませんでした: ' + (VD.err || '')), el('button', { class: 'btn sm', style: 'margin-top:6px', onclick: () => { delete VD.list[ed.eng]; loadVoices(ed.eng); } }, 'もう一度ためす')); return box; }
  if (!list.length) { box.append(el('div', { class: 'hint' }, 'このソフトには、使える声が入っていません。')); return box; }
  const sn = el('select', {}, list.map(s => el('option', { value: s.name }, s.name))); sn.value = ed.name; const cur = () => list.find(s => s.name === ed.name) || list[0];
  const ss = el('select', {}, cur().styles.map(x => el('option', { value: x }, x || '（ふつう）'))); ss.value = ed.style; ss.onchange = () => { ed.style = ss.value; };
  sn.onchange = () => { ed.name = sn.value; ed.style = cur().styles[0] || ''; dFilter(); };
  const sp = el('input', { type: 'number', step: '0.05', min: '0.5', max: '2', placeholder: '1', style: 'width:76px' }); sp.value = ed.speed || ''; sp.oninput = () => { ed.speed = sp.value; };
  box.append(el('div', { class: 'f' }, el('label', {}, '声'), el('div', { class: 'fc' }, sn, cur().styles.length > 1 || cur().styles[0] ? ss : null)), el('div', { class: 'f' }, el('label', {}, '話す速さ'), el('div', { class: 'fc' }, sp, el('span', { class: 'hint' }, '空なら、そのキャラのいつもの速さ'))),
    el('div', { style: 'margin-top:6px' }, el('button', { class: 'btn pri sm', onclick: async () => {
      try { const r = await api('/api/vmap', { who: ed.who, eng: ed.eng, name: ed.name, style: ed.style, speed: ed.speed }); VD.info.map = VD.info.map || {}; VD.info.map[ed.who] = { eng: ed.eng, name: ed.name, style: ed.style, speed: ed.speed }; VD.edit = null; voiceChanged(ed.who, r.voice); dFilter(); toast(`${cast(ed.who).name} の声を「${r.voice}」にしました`); } catch (e) { fail(e); }
    } }, 'この声にする')));
  return box;
}

// ---------- 音声ファイルを行に割り当てる（VOICEROID など、ほかのソフトで作った声） ----------
const AUDIO_EXT = '.wav,.mp3,.ogg,.m4a,.flac,.aac,.wma,.opus,audio/*';
async function uploadVoice(f) {
  if (!P.id) await save(true); if (!P.id) throw new Error('先に台本を保存してください');
  const r = await fetch(`/api/vfile?id=${encodeURIComponent(P.id)}&name=${encodeURIComponent(f.name)}`, { method: 'POST', headers: { 'X-Token': TOKEN, 'Content-Type': 'application/octet-stream' }, body: f });
  let j; try { j = await r.json(); } catch (e) { throw new Error('アプリの本体から返事がありません'); }
  if (!r.ok || j.ok === false) throw new Error(j.error || 'エラー'); return j;
}
function chooseFiles(multiple, cb) { const i = el('input', { type: 'file', accept: AUDIO_EXT, style: 'display:none' }); if (multiple) i.multiple = true; i.onchange = () => { const fs = [...i.files]; i.remove(); if (fs.length) cb(fs); }; document.body.append(i); i.click(); }
function pickVfile(r) {
  chooseFiles(false, async fs => { try { const j = await uploadVoice(fs[0]); r.vfile = j.file; r.vname = fs[0].name; changed('row'); toast(`「${fs[0].name}」（${j.sec}秒）を、この行の声にしました`); } catch (e) { fail(e); } });
}
const sayRows = who => P.rows.map((r, i) => ({ r, i })).filter(x => x.r.k === 'say' && (x.r.text || '').trim() && cast(x.r.who) && (!who || x.r.who === who));
function bulkVfile() {
  const S = { who: '', skip: true, files: [], busy: false };
  dialog('音声ファイルをまとめて割り当てる', '', body => {
    const ws = usedCast(), sw = el('select', {}, [el('option', { value: '' }, 'ぜんぶのセリフ'), ...ws.map(w => el('option', { value: w }, cast(w).name + ' のセリフだけ'))]); sw.value = S.who; sw.onchange = () => { S.who = sw.value; dFilter(); };
    const sk = el('input', { type: 'checkbox' }); sk.checked = S.skip; sk.onchange = () => { S.skip = sk.checked; dFilter(); };
    const rows = sayRows(S.who).filter(x => !(S.skip && x.r.vfile)), n = Math.min(rows.length, S.files.length);
    body.append(el('div', { class: 'hint', style: 'margin-bottom:8px' }, 'VOICEROID2 などで、セリフを 1 つずつの音声ファイルに保存してから（文ごとに分けて保存する機能が便利です）、ここでまとめてえらびます。ファイルの名前の順に、上のセリフから 1 つずつ割り当てます。セリフの文は「セリフをテキストに書き出す」で取り出せます。'),
      el('div', { class: 'f' }, el('label', {}, '割り当てる行'), el('div', { class: 'fc' }, sw, el('label', { class: 'chk' }, sk, 'もう音声ファイルがある行はとばす'))),
      el('div', { style: 'display:flex;gap:8px;align-items:center;margin:8px 0' }, el('button', { class: 'btn', onclick: () => chooseFiles(true, fs => { S.files = fs.sort((a, b) => a.name.localeCompare(b.name, 'ja', { numeric: true })); dFilter(); }) }, '音声ファイルをえらぶ…（いくつでも）'), el('span', { class: 'hint' }, S.files.length ? `ファイル ${S.files.length} 個 ／ セリフ ${rows.length} 本` : `セリフ ${rows.length} 本`)));
    if (S.files.length && S.files.length !== rows.length) body.append(el('div', { class: 'warn', style: 'margin-bottom:6px' }, `数が合いません（ファイル ${S.files.length} 個・セリフ ${rows.length} 本）。上から ${n} 本だけ割り当てます。`));
    if (S.files.length) body.append(el('div', { class: 'vmapl' }, rows.slice(0, Math.max(n, 1) + 3).map((x, k) => el('div', { class: 'li' }, el('small', { style: 'width:34px' }, String(x.i + 1)), el('b', { style: 'width:90px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap' }, x.r.name || cast(x.r.who).name), el('span', { class: 'nm' }, x.r.text.replace(/\n/g, ' ')), el('small', { style: 'width:36%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;' + (S.files[k] ? 'color:var(--tc)' : '') }, S.files[k] ? '🎤 ' + S.files[k].name : '（なし）')))),
      el('div', { style: 'margin-top:10px;display:flex;gap:8px;align-items:center' }, el('button', { class: 'btn pri', disabled: S.busy || !n, onclick: async () => {
        S.busy = true; dFilter(); let ok = 0;
        try { for (let k = 0; k < n; k++) { const j = await uploadVoice(S.files[k]); rows[k].r.vfile = j.file; rows[k].r.vname = S.files[k].name; ok++; $('#dtitle').textContent = `割り当てています ${ok} / ${n}`; } }
        catch (e) { fail(e); }
        S.busy = false; if (ok) { changed(true); } closeDlg(); if (ok) toast(`${ok} 本のセリフに、音声ファイルを割り当てました。クレジットの「声の表記」は、動画の設定で書けます`, 8000);
      } }, S.busy ? '割り当てています…' : `この組み合わせで割り当てる（${n} 本）`), el('span', { class: 'hint' }, 'ファイルはアプリの台本フォルダーへコピーされます（元のファイルはそのまま）。')));
  });
}
function linesDlg() {
  const S = { who: '', text: '', n: 0 }; let seq = 0;
  const load = async () => { const my = ++seq; try { const r = await api('/api/lines', { proj: pl(), who: S.who }); if (my !== seq) return; S.text = r.text; S.n = r.n; dFilter(); } catch (e) { fail(e); } };
  dialog('セリフをテキストに書き出す', '', body => {
    const ws = usedCast(), sw = el('select', {}, [el('option', { value: '' }, 'ぜんぶのセリフ'), ...ws.map(w => el('option', { value: w }, cast(w).name + ' のセリフだけ'))]); sw.value = S.who; sw.onchange = () => { S.who = sw.value; load(); };
    const t = el('textarea', { rows: 12, readonly: true, style: 'min-height:260px;overflow:auto', spellcheck: 'false' }); t.value = S.text;
    body.append(el('div', { class: 'hint', style: 'margin-bottom:8px' }, '1 行に 1 つのセリフです（「読みかた」を入れた行は、その読みで出ます）。声のソフトに貼り付けて、1 文ずつの音声ファイルに保存すると、「音声ファイルをまとめて割り当てる」でそのまま使えます。'),
      el('div', { class: 'f' }, el('label', {}, '書き出す行'), el('div', { class: 'fc' }, sw, el('span', { class: 'hint' }, `${S.n} 本`))), t,
      el('div', { style: 'margin-top:10px' }, el('button', { class: 'btn pri', onclick: () => copyText(S.text) }, 'コピー')));
  }, { narrow: true }); load();
}

// ---------- AI（Gemini / Claude）に台本を書いてもらう ----------
const AILEN = [['10', '短い（約30秒・10セリフ）'], ['20', 'ふつう（約1分・20セリフ）'], ['40', '長め（約2分半・40セリフ）'], ['80', '長い（約5分・80セリフ）']];
const AIMOOD = [['comedy', 'コメディ'], ['cozy', 'ほのぼの日常'], ['serious', 'シリアス'], ['moving', '少しいい話'], ['mystery', 'ミステリー風'], ['spooky', '怪談風（こわすぎない）']];
const AIP = { ai: 'gemini', label: 'Gemini', has: false, model: '', provs: [] };          // いま使う AI（アプリ本体の設定の写し）
const AICO = { gemini: 'Google の Gemini', claude: 'Anthropic の Claude' };
const aiTook = r => Object.assign(AIP, { ai: r.ai, label: r.label, has: r.has_key, model: r.model, provs: r.provs || AIP.provs });
async function aiLoad() { return aiTook(await api('/api/ai')); }
const aiNote = () => AIP.ai === 'claude' ? 'Claude の API は、使ったぶんだけ料金がかかります（claude.ai の料金プランとは別の請求です）。個人情報は書かないでください。' : '無料枠では、送った内容が Google の製品の改善に使われることがあるので、個人情報は書かないでください。';
const aiFree = () => AIP.ai === 'claude' ? '使ったぶんだけ有料' : '無料枠あり';
// キーを使わない方法: 注文の文をコピーして、Gemini か Claude のページをいつものブラウザーで開く（返事は自分で貼り付ける）
const aiCopyBtns = (path, body) => [['gemini', 'Gemini'], ['claude', 'Claude']].map(([w, nm]) => el('button', { class: 'btn', onclick: async () => { try { const r = await api(path, body()); copyText(r.prompt); await api('/api/openurl', { what: w }); toast(`注文の文をコピーして、${nm} のページを開きました。貼り付けて送り、返事をコピーして、下の欄に貼り付けてください`, 12000); } catch (e) { fail(e); } } }, `① コピーして ${nm} を開く`));
const AI = { theme: '', cast: null, len: '20', mood: 'comedy', sensei: true, extra: '', out: '', model: '', has: false, busy: false, cut: false, q: '', manual: false };
const aiBody = () => ({ theme: AI.theme, cast: AI.cast, len: AI.len, mood: AI.mood, sensei: AI.sensei, extra: AI.extra, wide: !!P.wide });
async function aiImport(rep) {
  try {
    const r = await api('/api/import', { text: AI.out, wide: P.wide }); if (!r.rows.length) return toast('行に直せるものがありませんでした');
    closeDlg(); const had = (P.title || '').trim(); if (r.title && !had) { P.title = r.title; syncTop(); }          // 自分で付けた題名は、勝手に変えない
    if (rep) { P.rows = r.rows; sel = selA = 0; itab = 'row'; changed(true); } else insertRows(r.rows, P.rows.length ? range()[1] + 1 : 0);
    toast(`${r.rows.length} 行を入れました。AI の文は、読んで直してから使ってください` + (r.title && had && r.title !== had ? `（題名の案: ${r.title}）` : '') + (r.unknown.length ? `（台帳にない名前は「声だけの人」にしました: ${r.unknown.join('、')}）` : ''), 9000);
  } catch (e) { fail(e); }
}
async function aiDlg() {
  if (!P) return; try { await aiLoad(); AI.has = AIP.has; AI.model = AIP.model; } catch (e) { return fail(e); }
  if (!AI.cast) AI.cast = usedCast().filter(w => w !== 'sensei' && w !== 'mob' && !cast(w).doodle).slice(0, 4);
  dialog(`AI で台本を書く（${AIP.label}）`, '', body => {
    const ta = (key, rows, ph) => { const t = el('textarea', { rows, placeholder: ph, style: `min-height:${rows * 21 + 10}px;overflow:auto`, spellcheck: 'false' }); t.value = AI[key]; t.oninput = () => { AI[key] = t.value; }; return t; };
    const pick = (key, opts) => { const s = el('select', {}, opts.map(o => el('option', { value: o[0] }, o[1]))); s.value = AI[key]; s.onchange = () => { AI[key] = s.value; }; return s; };
    const chip = w => el('span', { class: 'chip' }, el('img', { src: faceUrl(w, ''), draggable: 'false' }), cast(w).name, el('button', { class: 'cx', title: '外す', onclick: () => { AI.cast = AI.cast.filter(x => x !== w); dFilter(); } }, '×'));
    const q = el('input', { type: 'text', placeholder: '名前でさがして足す（例: ユウカ）', spellcheck: 'false', style: 'width:230px' }); q.value = AI.q;
    const found = el('span', { class: 'chips' }), find = () => { found.textContent = ''; const k = kanaKey(AI.q); if (!k) return; M.cast.filter(c => c.id !== 'sensei' && c.id !== 'mob' && !AI.cast.includes(c.id) && kanaKey([c.name, c.full, c.sub].join(' ')).includes(k)).slice(0, 8).forEach(c => found.append(el('button', { class: 'btn sm', onclick: () => { if (AI.cast.length >= 8) return toast('キャラは 8 人までです'); AI.cast.push(c.id); AI.q = ''; dFilter(); } }, '＋ ' + c.name))); };
    q.oninput = () => { AI.q = q.value; find(); }; find();
    const sn = el('input', { type: 'checkbox' }); sn.checked = AI.sensei; sn.onchange = () => { AI.sensei = sn.checked; };
    body.append(el('div', { class: 'f' }, el('label', {}, 'お題'), el('div', { class: 'fc' }, ta('theme', 2, '例: 冷蔵庫のプリンが消えた。犯人さがしが始まる（空なら、おまかせ）'))),
      el('div', { class: 'f' }, el('label', {}, '出る人'), el('div', { class: 'fc' }, el('span', { class: 'chips' }, AI.cast.filter(w => cast(w)).map(chip), AI.cast.length ? null : el('span', { class: 'hint' }, '（おまかせ）')), q, found)),
      el('div', { class: 'f' }, el('label', {}, '長さ・雰囲気'), el('div', { class: 'fc' }, pick('len', AILEN), pick('mood', AIMOOD), el('label', { class: 'chk' }, sn, '先生を出す'), el('span', { class: 'hint' }, P.wide ? '横の動画用' : '縦の動画用'))),
      el('div', { class: 'f' }, el('label', {}, '追加の注文'), el('div', { class: 'fc' }, ta('extra', 2, '（なくてもよい）例: 最後はユウカのため息で終わる。場面は 2 つまで'))));
    const send = async () => {
      AI.busy = true; dFilter();
      try { const r = await api('/api/ai/write', aiBody()); AI.out = r.text; AI.cut = !!r.cut; AI.model = r.model || AI.model; } catch (e) { fail(e); }
      AI.busy = false; if ($('#dtitle').textContent.startsWith('AI で台本')) dFilter();
    };
    if (AI.has && !AI.manual) body.append(el('div', { style: 'display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap' }, el('button', { class: 'btn pri', style: 'padding:6px 18px', disabled: AI.busy, onclick: send }, AI.busy ? `${AIP.label} が書いています…（30秒〜1分ほど）` : AI.out ? 'もう一度書いてもらう' : `${AIP.label} に書いてもらう`),
      el('span', { class: 'hint' }, 'モデル: ' + (AI.model || '')), el('span', { style: 'flex:1' }), el('button', { class: 'btn sm', onclick: () => aiSetDlg() }, 'AI の設定…'), el('button', { class: 'btn sm', onclick: () => { AI.manual = true; dFilter(); } }, 'キーを使わない方法')));
    else body.append(el('div', { class: 'aibox' }, el('b', {}, AI.has ? 'キーを使わない方法（コピーして貼り付け）' : `${AIP.label} の API キーが、まだ登録されていません`),
      el('div', { class: 'hint', style: 'margin:4px 0 8px' }, AI.has ? '' : `キーを登録すると、ボタン 1 つで台本が届きます（${aiFree()}）。登録しなくても、下の方法で使えます（Gemini でも Claude でも同じです）。`),
      el('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;align-items:center' }, AI.has ? el('button', { class: 'btn sm', onclick: () => { AI.manual = false; dFilter(); } }, 'キーを使う方法にもどる') : el('button', { class: 'btn pri', onclick: () => aiSetDlg() }, 'API キーを登録する…'),
        aiCopyBtns('/api/ai/prompt', aiBody), el('span', { class: 'hint' }, '② 開いたページに貼り付けて送る → ③ 返事を下に貼り付ける'))));
    const out = el('textarea', { rows: 12, placeholder: AI.has && !AI.manual ? `ここに、${AIP.label} の書いた台本が出ます（その場で直せます）` : 'ここに、AI の返事を貼り付けます', style: 'min-height:240px;overflow:auto;margin-top:10px', spellcheck: 'false' }); out.value = AI.out; out.oninput = () => { AI.out = out.value; };
    body.append(out); if (AI.cut) body.append(el('div', { class: 'warn', style: 'margin-top:4px' }, '長すぎて、途中で切れたようです。長さを短くして、もう一度ためしてください。'));
    body.append(el('div', { style: 'display:flex;gap:8px;margin-top:10px;flex-wrap:wrap' }, el('button', { class: 'btn pri', onclick: () => { if (!AI.out.trim()) return toast('台本がまだありません'); aiImport(false); } }, 'えらんだ行の下に入れる'),
        el('button', { class: 'btn', onclick: async () => { if (!AI.out.trim()) return toast('台本がまだありません'); if (await ask('いまの行をぜんぶ消して、この台本と入れかえますか？\n（「元に戻す」で戻せます）', '入れかえる')) aiImport(true); } }, 'いまの行と入れかえる')),
      el('div', { class: 'hint', style: 'margin-top:10px' }, `「書いてもらう」を押したときだけ、上に入れたお題・キャラの名前・注文の文が ${AICO[AIP.ai]} へ送られます（台本のファイル・画像・音は送りません）。${aiNote()}AI の書いた台本には、まちがいやキャラらしくない言い回しがまざります。読んで直してから使ってください。`));
  });
}
// AI の設定: 使う AI（Gemini / Claude）をえらび、その API キーとモデルを決める
async function aiSetDlg() {
  const S = { models: {}, err: {}, busy: false };
  const open = () => $('#dtitle').textContent === 'AI の設定', cur = () => AIP.provs.find(p => p.id === AIP.ai) || {};
  const loadModels = async () => { const a = AIP.ai; if (!cur().has_key || S.models[a]) return; try { const r = await api('/api/ai/models', { ai: a }); S.models[a] = r.models; S.err[a] = ''; AIP.model = r.model; } catch (e) { S.err[a] = e.message; } if (open()) dFilter(); };
  const refresh = async () => { try { await aiLoad(); } catch (e) { return fail(e); } if (open()) dFilter(); loadModels(); };
  const got = (r, msg) => { aiTook(r); const a = AIP.ai; S.models[a] = r.models && r.models.length ? r.models : null; S.err[a] = r.warn || ''; if (msg) toast(msg, 5000); };
  dialog('AI の設定', '', body => {
    const a = AIP.ai, p = cur(), cl = a === 'claude', L = AIP.label, ms = S.models[a];
    body.append(el('div', { class: 'f' }, el('label', {}, '使う AI'), el('div', { class: 'fc' }, el('span', { style: 'display:inline-flex' }, AIP.provs.map(x => el('span', { class: 'seg' + (x.id === a ? ' on' : ''), onclick: async () => { if (x.id === a) return; try { aiTook(await api('/api/ai/use', { ai: x.id })); dFilter(); loadModels(); } catch (e) { fail(e); } } }, x.label + (x.has_key ? ' ✔' : '')))),
      el('span', { class: 'hint' }, '台本・字幕の見た目の提案・おまかせ作成で使います（✔ = 使える状態）'))));
    if (cl && p.ok === false) body.append(el('div', { class: 'warn', style: 'margin:6px 0' }, 'Claude の API を使うための部品が、このアプリに入っていません。最新の配布版を入れ直すと使えます。「キーを使わない方法」（注文の文をコピーして claude.ai に貼り付け）は、いまでも使えます。'));
    const key = el('input', { type: 'password', placeholder: 'ここに API キーを貼り付け', autocomplete: 'off', spellcheck: 'false', style: 'flex:1;min-width:0' });
    const reg = async () => {
      if (!key.value.trim()) return toast('API キーを貼り付けてください'); S.busy = true;
      try { const r = await api('/api/ai/key', { ai: a, key: key.value.trim() }); key.value = ''; got(r, r.warn ? 'キーを保存しました（確かめは、まだできていません）' : `API キーを登録しました。${L} が使えます`); }
      catch (e) { key.value = ''; fail(e); try { await aiLoad(); } catch (e2) { } } S.busy = false; dFilter();
    };
    body.append(el('div', { class: 'kv' }, el('label', {}, 'API キー'), el('div', {}, p.stored ? el('b', { style: 'color:var(--ok)' }, '登録ずみ') : p.signin ? el('b', { style: 'color:var(--ok)' }, 'この PC のサインインを使っています') : 'まだ登録されていません')),
      el('ol', { class: 'steps' }, cl ? [el('li', {}, '下のボタンで、キーを作るページ（Claude Console）を開く。Console のアカウントでログインします（claude.ai とは別のアカウントです）。'), el('li', {}, '「Create Key」でキーを作って、コピーする。'), el('li', {}, 'このアプリにもどって、下の欄に貼り付けて「登録する」。')]
        : [el('li', {}, '下のボタンで、キーを作るページ（Google AI Studio）を開く。Google アカウントでログインします。'), el('li', {}, '「API キーを作成」でキーを作って、コピーする。'), el('li', {}, 'このアプリにもどって、下の欄に貼り付けて「登録する」。')]),
      el('div', { style: 'margin:6px 0 10px' }, el('button', { class: 'btn', onclick: () => api('/api/openurl', { what: cl ? 'claude_key' : 'key' }).catch(fail) }, 'キーを作るページを開く')),
      el('div', { style: 'display:flex;gap:6px' }, key, el('button', { class: 'btn pri', onclick: reg }, p.stored ? '新しいキーに変える' : '登録する'), p.stored ? el('button', { class: 'btn', onclick: async () => { if (!(await ask(`登録した ${L} の API キーを、このアプリから消しますか？`, '消す'))) return; try { got(await api('/api/ai/key', { ai: a, key: '' })); toast('API キーを消しました'); dFilter(); } catch (e) { fail(e); } } }, 'キーを消す') : null));
    if (cl && !p.stored && p.ok !== false) body.append(el('div', { style: 'margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap' },
      el('button', { class: 'btn sm', onclick: async () => { try { const on = !p.signin; got(await api('/api/ai/signin', { on }), on ? 'この PC のサインインで、Claude が使えます' : 'サインインを使うのをやめました'); dFilter(); } catch (e) { fail(e); } } }, p.signin ? 'サインインを使うのをやめる' : 'キーを入れずに、この PC のサインインを使う'),
      el('span', { class: 'hint' }, 'Anthropic の ant auth login でサインインしてある PC や、環境変数 ANTHROPIC_API_KEY を設定してある PC 向けです')));
    if (p.has_key) {
      if (ms && ms.length) { const s = el('select', {}, ms.map(m => el('option', { value: m }, m))); s.value = ms.includes(p.model) ? p.model : ms[0]; s.onchange = async () => { try { const r = await api('/api/ai/model', { ai: a, model: s.value }); p.model = AIP.model = r.model; toast('モデルを ' + r.model + ' にしました'); } catch (e) { fail(e); } };
        body.append(el('div', { class: 'f', style: 'margin-top:12px' }, el('label', {}, 'モデル'), el('div', { class: 'fc' }, s, el('span', { class: 'hint' }, 'ふつうは、いちばん上のままでかまいません'))));
      } else body.append(el('div', {}, el('div', { class: S.err[a] ? 'err' : 'hint', style: 'margin-top:12px' }, S.err[a] ? 'モデルの一覧を取れませんでした: ' + S.err[a] : 'モデルの一覧を読んでいます…'), S.err[a] ? el('button', { class: 'btn sm', style: 'margin-top:6px', onclick: () => { S.err[a] = ''; S.models[a] = null; dFilter(); loadModels(); } }, 'もう一度ためす') : null, el('div', { class: 'hint', style: 'margin-top:4px' }, 'いま使うモデル: ' + (p.model || ''))));
    }
    body.append(el('div', { class: 'hint', style: 'margin-top:14px' }, 'キーは、この PC の中に、Windows の仕組みで暗号化して保存します（このアプリの画面には、二度と出しません。ほかの人やほかの PC では読めません）。キーは、パスワードと同じように、人に見せないでください。'
      + (cl ? 'Claude の API は、使ったぶんだけ料金がかかります。料金は Claude Console の Billing で確かめられ、ふつうの claude.ai の料金には含まれません（Max・Team などのプランには、API 用のクレジットが付くことがあります）。Claude Opus 5.6 は、送った内容を 30 日間保存する設定の組織でだけ使えます。安全のための仕組みが注文を断ったときは、Anthropic のおすすめの別のモデルが自動で書き直します。'
        : '作ったばかりのキーは、使えるようになるまで 1 分ほどかかることがあります。無料枠には 1 日の回数の上限があり、送った内容が Google の製品の改善に使われることがあります。')));
    setTimeout(() => { if (!p.has_key && !S.busy) key.focus(); }, 30);
  }, { narrow: true });
  refresh();
}

// ---------- 全部 AI におまかせ（おすすめしない機能）----------
//   題名と大まかな内容を入れるだけで、AI が台本を書き、字幕の見た目を決めて、そのまま動画の書き出しまで進む。人の目を通さない動画になるので、窓のいちばん上に注意を出して、読んだ印を付けないと始められない。
const AUTO = { title: '', about: '', wide: false, len: '20', mood: 'comedy', agree: false, busy: false };
const AUTOWARN = ['AI の書く台本は、キャラの口調・呼び方・設定を、よくまちがえます。そのままだと、ファンが見て違和感のある動画になります。',
  '中身を読まずに出した動画は、内容に責任を持てません（不適切な表現や、原作とちがう設定が入っていても、気づけません）。',
  '人の手が入っていない動画を数多く出すと、公式の二次創作ガイドライン（独自性の低いものは不可）や、投稿先のサイトの決まり（大量生産された動画の制限など）に触れるおそれがあります。',
  'できた動画は、公開する前に、かならず最後まで見て、台本を自分で直してください。おすすめは、「AI で台本を書く」で下書きを作り、自分で直してから書き出す使い方です。'];
async function autoDlg() {
  try { await aiLoad(); } catch (e) { return fail(e); }
  const open = () => $('#dtitle').textContent.startsWith('全部 AI におまかせ');
  dialog('全部 AI におまかせ（おすすめしません）', '', body => {
    body.append(el('div', { class: 'warnbox' }, el('b', {}, '⚠ この機能は、おすすめしません'), el('ul', {}, AUTOWARN.map(x => el('li', {}, x)))));
    if (AUTO.busy) return body.append(el('div', { class: 'aibox', id: 'autoBusy' }, el('b', {}, `${AIP.label} が、台本と字幕の見た目を作っています…（1〜2 分ほど）`), el('div', { class: 'hint', style: 'margin-top:4px' }, `題名: ${AUTO.title} ・ ${AUTO.wide ? '横の動画' : '縦の動画'}。できたら、そのまま動画の書き出しを始めます。この窓は、開いたままにしてください。`)));
    const ok = () => AUTO.agree && AUTO.title.trim() && AUTO.about.trim() && AIP.has, upd = () => { go.disabled = !ok(); };
    const ti = el('input', { type: 'text', maxlength: '40', placeholder: '例: 消えたプリン事件', spellcheck: 'false', style: 'width:100%' }); ti.value = AUTO.title; ti.oninput = () => { AUTO.title = ti.value; upd(); };
    const ab = el('textarea', { rows: 4, maxlength: '400', placeholder: '例: ユウカが冷蔵庫に入れておいたプリンが消えた。ノアとコユキが犯人さがしを始めるが、最後に意外な人が名乗り出る。', style: 'min-height:94px;overflow:auto', spellcheck: 'false' }); ab.value = AUTO.about; ab.oninput = () => { AUTO.about = ab.value; upd(); };
    const pick = (key, opts) => { const s = el('select', {}, opts.map(o => el('option', { value: o[0] }, o[1]))); s.value = AUTO[key]; s.onchange = () => { AUTO[key] = s.value; }; return s; };
    const ori = el('span', { style: 'display:inline-flex' }, [[false, '縦（ショート）'], [true, '横（ロング）']].map(([w, t]) => el('span', { class: 'seg' + (AUTO.wide === w ? ' on' : ''), onclick: () => { AUTO.wide = w; dFilter(); } }, t)));
    const ag = el('input', { type: 'checkbox' }); ag.checked = AUTO.agree; ag.onchange = () => { AUTO.agree = ag.checked; upd(); };
    const run = async () => {
      if (!ok()) return; if (J && J.state === 'running') return toast('いま、ほかの動画を書き出しています。終わってから、もう一度ためしてください', 5000);
      if (!(await leaveOk())) return; AUTO.busy = true; dFilter();
      try {
        const r = await api('/api/ai/auto', { title: AUTO.title, about: AUTO.about, wide: AUTO.wide, len: AUTO.len, mood: AUTO.mood });
        const np = newProject(AUTO.wide), bg0 = np.rows[0]; let rows = r.rows; rows.forEach(x => { if (x.k === 'bg' && !x.bg) x.bg = bg0.bg; }); if (!rows.length || rows[0].k !== 'bg') rows = [bg0, ...rows];
        np.title = r.title; np.rows = rows; if (r.sub) np.sub = r.sub; np.auto_ai = r.label;          // auto_ai: おまかせで作った印（書き出しのあとの窓で、もう一度注意を出す）
        AUTO.busy = false; AUTO.agree = false; load(np); closeDlg(); renderMedia(); await build(); await pollJob(); exportDlg();
        toast(`${r.label} が台本を作りました（${rows.length} 行${r.sublabel ? '・字幕「' + r.sublabel + '」' : ''}）。書き出しを始めます。` + (r.note || '') + (r.cut ? '台本が長すぎて、途中で切れたようです。' : '') + (r.unknown.length ? `台帳にない名前は「声だけの人」にしました: ${r.unknown.join('、')}。` : '') + '公開する前に、かならず自分で見て、台本を直してください', 14000);
      } catch (e) { AUTO.busy = false; fail(e); if (open()) dFilter(); }
    };
    const go = el('button', { class: 'btn pri', style: 'padding:6px 22px', onclick: run }, 'おまかせで作る（台本 → 字幕 → 書き出し）');
    body.append(el('div', { class: 'f', style: 'margin-top:12px' }, el('label', {}, '題名'), el('div', { class: 'fc' }, ti)), el('div', { class: 'f' }, el('label', {}, '大まかな内容'), el('div', { class: 'fc' }, ab)),
      el('div', { class: 'f' }, el('label', {}, '動画の形'), el('div', { class: 'fc' }, ori, pick('len', AILEN), pick('mood', AIMOOD))));
    if (!AIP.has) body.append(el('div', { class: 'aibox' }, el('b', {}, `${AIP.label} の API キーが、まだ登録されていません`), el('div', { class: 'hint', style: 'margin:4px 0 8px' }, 'この機能は、API キーの登録が必要です（コピーして貼り付ける方法では使えません）。'), el('button', { class: 'btn pri', onclick: () => aiSetDlg() }, 'API キーを登録する…')));
    else body.append(el('label', { class: 'chk', style: 'display:flex;gap:6px;align-items:flex-start;margin:12px 0 10px' }, ag, el('span', {}, '上の注意を読みました。できた動画は、公開する前に自分で見て、台本を直します。')),
      el('div', { style: 'display:flex;gap:10px;align-items:center;flex-wrap:wrap' }, go, el('span', { class: 'hint' }, `使う AI: ${AIP.label}（${AIP.model || ''}）`), el('span', { style: 'flex:1' }), el('button', { class: 'btn sm', onclick: () => aiSetDlg() }, 'AI の設定…')));
    body.append(el('div', { class: 'hint', style: 'margin-top:12px' }, `「おまかせで作る」を押すと、題名と大まかな内容が ${AICO[AIP.ai]} へ送られ、返ってきた台本で、新しい台本と動画（MP4）を作ります（いま開いている台本は、保存してから閉じます）。声は、声のソフトが入っていれば付き、なければ字だけになります。${aiNote()}このアプリは、動画を投稿しません。`));
    upd();
  });
}
