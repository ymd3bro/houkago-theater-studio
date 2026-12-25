// 字幕（画面の下に出る会話の枠）の見た目: 「動画の設定」の欄と、AI（Gemini）に提案してもらう窓。描くのは subs.py。
//   台本の「sub」に入る。標準（ブルアカ風）のままなら、台本には何も書かない。
let FONTS = null, fontsBusy = false, subT = null, subSeq = 0, subUrl = '';
const SUBWT = [['', '標準'], ['Regular', '細め'], ['Medium', 'ふつう'], ['Bold', '太い'], ['Black', '極太']];
const subFull = s => Object.assign({}, M.sub.def, s ? M.sub.pre[s.shape] || {} : {}, s || {});      // 足りない項目を、その形のはじめの値でうめる
const subNorm = s => { const o = {}; for (const k of Object.keys(M.sub.def)) o[k] = s[k]; return JSON.stringify(o) === JSON.stringify(M.sub.def) ? null : o; };      // 項目を決まった順にならべる。標準と同じなら null
const subSame = (a, b) => JSON.stringify(subNorm(subFull(a))) === JSON.stringify(subNorm(subFull(b)));
const subCur = () => subFull(P.sub);
function subPut(s, redraw) {                                               // 見た目を変える。redraw = 設定欄を描き直す（形・字体をえらんだとき）
  const o = subNorm(subFull(s)); if (o) P.sub = o; else delete P.sub;
  const y = $('#insp').scrollTop; changed(redraw ? 'row' : undefined); if (redraw) $('#insp').scrollTop = y; subPrev();
}
function subPrev(now) {                                                    // 設定欄の小さな見本（いまの行の場面とセリフで描く）
  clearTimeout(subT); subT = setTimeout(async () => {
    if (!P || itab !== 'set' || !$('#subpv')) return; const my = ++subSeq;
    try { const r = await api('/api/subprev', { proj: pl(), subs: [P.sub || {}], row: sel, crop: 'left', w: 680 }); if (my !== subSeq) return; subUrl = r.urls[0]; const i = $('#subpv'); if (i) { i.src = subUrl; i.classList.remove('wait'); } } catch (e) { const m = $('#subpvmsg'); if (m) m.textContent = '見本を出せませんでした: ' + e.message; }
  }, now ? 30 : 450);
}
async function loadFonts(fresh) {
  if (fontsBusy) return; fontsBusy = true;
  try { FONTS = (await api('/api/fonts' + (fresh ? '?fresh=1' : ''))).list; if (fresh) toast(`字体を読み直しました（${FONTS.length} 個）`); } catch (e) { FONTS = FONTS || []; fail(e); }
  fontsBusy = false; if (itab === 'set') { const y = $('#insp').scrollTop; renderInsp(); $('#insp').scrollTop = y; }
}
function subSection(b) {
  const s = subCur(), set = (k, v, redraw) => { const n = subCur(); n[k] = v; subPut(n, redraw); };
  const hex = c => '#' + c.map(x => (+x).toString(16).padStart(2, '0')).join(''), rgb = h => [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16));
  const col = (k, label, title) => { const i = el('input', { type: 'color' }); i.value = hex(s[k]); i.oninput = () => set(k, rgb(i.value)); return el('label', { class: 'subcol', title: title || '' }, i, label); };
  const rng = (k, min, max, step, unit) => { const i = el('input', { type: 'range', min, max, step, style: 'width:118px' }), v = el('span', { class: 'hint', style: 'min-width:40px' }, s[k] + unit); i.value = s[k]; i.oninput = () => { v.textContent = i.value + unit; set(k, +i.value); }; return [i, v]; };
  const pick = (k, opts, w) => { const e = el('select', w ? { style: `max-width:${w}px` } : {}, opts.map(o => el('option', { value: o[0] }, o[1]))); e.value = s[k]; e.onchange = () => set(k, e.value, true); return e; };
  const boxy = s.shape === 'box' || s.shape === 'band', std = s.font === '' || s.font === 'serif';
  const shapes = el('div', { class: 'shps' }, Object.entries(M.sub.shapes).map(([k, label]) => el('button', { class: 'shp' + (s.shape === k ? ' on' : ''), title: label + '（えらぶと、色や濃さは、その形のはじめの値になります）',
    onclick: () => { if (s.shape !== k) subPut(Object.assign({}, M.sub.pre[k], { shape: k, font: s.font, wt: s.wt, size: s.size, all: s.all }), true); } }, el('i', { class: 'shi ' + k }, el('u', {})), label)));
  let fs;
  if (!FONTS) { fs = el('select', { disabled: true }, el('option', {}, '字体をさがしています…')); loadFonts(); }
  else {
    fs = el('select', { style: 'max-width:186px' }, FONTS.some(f => f.id === s.font) ? null : el('option', { value: s.font }, '（この PC にない字体）' + s.font.split('#')[0]), FONTS.map(f => el('option', { value: f.id }, (f.own ? '★ ' : '') + f.label)));
    fs.value = s.font; fs.onchange = () => set('font', fs.value, true);
  }
  const cb = (k, label, title) => { const c = el('input', { type: 'checkbox' }); c.checked = !!s[k]; c.onchange = () => set(k, c.checked, true); return el('label', { class: 'chk', title: title || '' }, c, label); };
  const pv = el('img', { id: 'subpv', class: 'subpv' + (subUrl ? '' : ' wait'), draggable: 'false', alt: '' }); if (subUrl) pv.src = subUrl;
  const toDef = async () => { const cur = P.sub || null; try { const r = await api('/api/subdef', { sub: cur || {} }); M.subdef = r.subdef && Object.keys(r.subdef).length ? r.subdef : null; toast(M.subdef ? 'これから作る新しい動画は、この見た目で始まります' : '新しい動画の見た目を、標準（ブルアカ風）に戻しました'); const y = $('#insp').scrollTop; renderInsp(); $('#insp').scrollTop = y; } catch (e) { fail(e); } };
  b.append(isec('字幕（セリフの枠）の見た目'), el('div', { class: 'subpvw' }, pv, el('div', { id: 'subpvmsg', class: 'hint' })),
    fld('形', shapes),
    fld('字体', fs, std ? pick('wt', SUBWT) : null),
    fld('', el('button', { class: 'btn sm', title: '開いたフォルダーに、字体のファイル（.ttf / .otf / .ttc）を入れてから「読み直す」を押すと、一覧に ★ つきで出ます', onclick: () => api('/api/open', { what: 'fonts' }).then(() => toast('開いたフォルダーに、字体のファイル（.ttf / .otf / .ttc）を入れて「字体を読み直す」を押すと、使えるようになります', 9000)).catch(fail) }, '字体を足す…'), el('button', { class: 'btn sm', onclick: () => loadFonts(true) }, '字体を読み直す')),
    fld('字の大きさ', rng('size', 70, 140, 5, '%')),
    fld('色', el('div', { class: 'subcols' }, col('color', 'セリフ'), col('name', '名前'), col('edge', '字のふち'), col('fill', boxy ? '枠' : '下の暗がり'), col('line', boxy ? 'ふち・名札' : '飾りの線', '細い線・箱のふち・名札の色'))),
    fld('字のふち', rng('stroke', 0, 8, 1, '')), fld('字の影', rng('shadow', 0, 8, 1, '')), fld(boxy ? '枠の濃さ' : '暗がりの濃さ', rng('op', 0, 100, 2, '%')),
    fld('セリフの位置', pick('align', [['l', '左'], ['c', '中央']])),
    fld('そのほか', boxy ? cb('tag', '名前を名札にする', '名前を、色つきの札にして、枠の上にかけます') : null, cb('all', 'ほかの字も同じ字体に', 'ナレーション・場所の札・左上の札なども、字幕と同じ字体にします（標準のゴシック以外をえらんだとき）')),
    fld('', el('button', { class: 'btn pri', onclick: () => subAiDlg() }, 'AI に提案してもらう…'), el('button', { class: 'btn sm', disabled: !P.sub, onclick: () => subPut({}, true) }, '標準に戻す')),
    fld('', subSame(P.sub, M.subdef) ? el('span', { class: 'hint' }, P.sub ? '新しい動画も、この見た目で始まります' : '') : el('button', { class: 'btn sm', onclick: toDef }, P.sub ? '新しい動画でも、この見た目を使う' : '新しい動画の見た目も、標準に戻す')),
    el('div', { class: 'hint' }, '長いセリフや大きすぎる字は、枠におさまるように、自動で少し小さくなります。字体によっては、出せない記号（♪ や ♡ など）があります。'));
  subPrev();
}

// ---------- AI（Gemini / Claude）に、見た目を提案してもらう ----------
const SA = { wish: '', list: null, urls: [], busy: false, manual: false, out: '', has: false, model: '' };
const subAiBody = () => ({ title: P.title || '', wide: !!P.wide, wish: SA.wish, lines: P.rows.filter(r => r.k === 'say' && (r.text || '').trim()).slice(0, 6).map(r => r.text) });
const subAiOpen = () => $('#dtitle').textContent.startsWith('AI に字幕');
async function subIdeas(list) {                                            // 届いた案を出して、それぞれの見本の絵を描く
  SA.list = list; SA.urls = []; if (subAiOpen()) dFilter();
  try { const r = await api('/api/subprev', { proj: pl(), subs: list.map(x => x.sub), row: sel, w: 760 }); SA.urls = r.urls; } catch (e) { fail(e); }
  if (subAiOpen()) dFilter();
}
async function subAiDlg() {
  if (!P) return; try { await aiLoad(); SA.has = AIP.has; SA.model = AIP.model; } catch (e) { return fail(e); }
  dialog(`AI に字幕の見た目を提案してもらう（${AIP.label}）`, '', body => {
    const wish = el('textarea', { rows: 2, placeholder: '例: ホラー回なので不気味に / かわいくポップに / 落ち着いた映画ふうに（空なら、台本に合わせておまかせ）', style: 'min-height:52px;overflow:auto', spellcheck: 'false' }); wish.value = SA.wish; wish.oninput = () => { SA.wish = wish.value; };
    body.append(el('div', { class: 'f' }, el('label', {}, 'どんな感じに'), el('div', { class: 'fc' }, wish)));
    const send = async () => {
      SA.busy = true; dFilter();
      try { const r = await api('/api/ai/sub', subAiBody()); SA.model = r.model || SA.model; SA.busy = false; await subIdeas(r.list); } catch (e) { SA.busy = false; fail(e); if (subAiOpen()) dFilter(); }
    };
    if (SA.has && !SA.manual) body.append(el('div', { style: 'display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap' }, el('button', { class: 'btn pri', style: 'padding:6px 18px', disabled: SA.busy, onclick: send }, SA.busy ? `${AIP.label} が考えています…（20〜40秒ほど）` : SA.list ? 'ほかの案を出してもらう' : `${AIP.label} に提案してもらう`),
      el('span', { class: 'hint' }, 'モデル: ' + (SA.model || '')), el('span', { style: 'flex:1' }), el('button', { class: 'btn sm', onclick: () => aiSetDlg() }, 'AI の設定…'), el('button', { class: 'btn sm', onclick: () => { SA.manual = true; dFilter(); } }, 'キーを使わない方法')));
    else {
      const out = el('textarea', { rows: 4, placeholder: 'ここに、AI の返事（[ で始まる JSON）を貼り付けます', style: 'min-height:92px;overflow:auto;margin-top:8px', spellcheck: 'false' }); out.value = SA.out; out.oninput = () => { SA.out = out.value; };
      body.append(el('div', { class: 'aibox' }, el('b', {}, SA.has ? 'キーを使わない方法（コピーして貼り付け）' : `${AIP.label} の API キーが、まだ登録されていません`),
        el('div', { class: 'hint', style: 'margin:4px 0 8px' }, SA.has ? '' : `キーを登録すると、ボタン 1 つで案が届きます（${aiFree()}）。登録しなくても、下の方法で使えます（Gemini でも Claude でも同じです）。`),
        el('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;align-items:center' }, SA.has ? el('button', { class: 'btn sm', onclick: () => { SA.manual = false; dFilter(); } }, 'キーを使う方法にもどる') : el('button', { class: 'btn pri', onclick: () => aiSetDlg() }, 'API キーを登録する…'),
          aiCopyBtns('/api/ai/subprompt', subAiBody), el('span', { class: 'hint' }, '② 開いたページに貼り付けて送る → ③ 返事を下に貼り付ける')),
        out, el('div', { style: 'margin-top:8px' }, el('button', { class: 'btn pri', onclick: async () => { if (!SA.out.trim()) return toast('返事を貼り付けてください'); try { const r = await api('/api/ai/subparse', { text: SA.out }); await subIdeas(r.list); } catch (e) { fail(e); } } }, '④ 貼り付けた返事から、案を出す'))));
    }
    if (SA.list) body.append(el('div', { class: 'sideas ' + (P.wide ? 'wide' : 'tall') }, SA.list.map((x, i) => el('div', { class: 'sidea' }, SA.urls[i] ? el('img', { class: 'sipv', src: SA.urls[i], draggable: 'false', alt: '' }) : el('div', { class: 'sipv wait' }, '見本を描いています…'),
      el('div', { class: 'sit' }, el('b', {}, x.label), el('span', { style: 'flex:1' }),
        el('button', { class: 'btn pri', onclick: () => { closeDlg(); itab = 'set'; subPut(x.sub, true); toast(`字幕の見た目を「${x.label}」にしました（「動画の設定」で、あとから直せます。「元に戻す」でも戻せます）`, 7000); } }, 'これにする')),
      x.why ? el('div', {}, x.why) : null, el('div', { class: 'hint' }, `${M.sub.shapes[x.sub.shape]} ・ ${x.font || ''} ・ ${x.sub.size}%`)))));
    body.append(el('div', { class: 'hint', style: 'margin-top:12px' }, `「提案してもらう」を押したときだけ、題名・上に入れた希望・セリフのはじめの数行が、${AICO[AIP.ai]} へ送られます（画像・音・台本のファイルは送りません）。${aiNote()}案は、読みにくくならないように、アプリが色の組み合わせを少し直すことがあります。`));
  });
}
