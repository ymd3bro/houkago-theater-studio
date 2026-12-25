'use strict';
// 放課後シアター スタジオ: 画面の動き（その6）— オリジナルキャラ（自分で用意した立ち絵のキャラ）を作る・直す・消す。本体は ownchar.py。
//   名前・所属・メモ・表情ごとの絵・顔の位置を登録すると、キャラの一覧に出て、ほかの生徒と同じように使える。声は「声の設定」でえらぶ。
const OCSLOTS = ['n', 'smile', 'laugh', 'surp', 'angry', 'sad', 'shy', 'worry'];           // はじめから出しておく表情の枠（ほかの表情は「表情の枠を足す」で）
let OC = null;
const ocPic = (id, ex, v) => `/img/oc/${id}/${ex === 'n' ? '00' : ex}.png?v=${v || 0}`;
const ocOpen = () => $('#dtitle').textContent.startsWith('オリジナルキャラを');
function ocDlg() {                                                         // 一覧
  dialog('オリジナルキャラ', '', body => {
    const l = M.cast.filter(c => c.own);
    body.append(el('div', { class: 'hint', style: 'margin-bottom:10px' }, '自分で描いた絵や、使ってよい絵で、自分だけのキャラを作れます。名前・所属・表情ごとの絵を登録すると、キャラの一覧に出て、ほかの生徒と同じようにセリフをしゃべらせられます。'));
    if (l.length) body.append(el('div', { class: 'oclist' }, l.map(c => el('div', { class: 'ocrow' }, lazy(faceUrl(c.id, '')), el('div', { class: 'ocn' }, el('b', {}, c.name), el('small', {}, c.sub || '（所属なし）')), el('span', { class: 'hint' }, c.link ? `絵: ${c.link}` : c.off ? '絵がありません' : `表情 ${c.ex.length}`), el('button', { class: 'btn sm', onclick: () => ocEdit(c.id) }, '直す…')))));
    else body.append(el('div', { class: 'hint pad' }, 'まだ、オリジナルキャラはいません。'));
    body.append(el('div', { style: 'margin-top:12px;display:flex;gap:8px;align-items:center;flex-wrap:wrap' }, el('button', { class: 'btn pri', onclick: () => ocEdit(null) }, '＋ 自分の絵で、新しいキャラを作る'),
      el('button', { class: 'btn', title: 'モブ（スケバン・生徒A など）や、ほかのキャラの絵をそのまま使って、名前のちがう新しいキャラを作ります。もとのキャラは残ります', onclick: () => pickChar(w => ocFrom(w), true) }, '＋ モブなどの名前を変えて作る…')),
      el('div', { class: 'hint', style: 'margin-top:8px' }, '自分の絵は、「自分の素材のフォルダー」の「キャラ」に保存します。名前を変えて作ったキャラは、絵をコピーせず、もとのキャラの絵をそのまま使います。'));
  }, { narrow: true });
}
// いまあるキャラ（モブなど）の名前を変えて、オリジナルキャラとして登録する。絵・表情・顔の位置は、もとのキャラのものをそのまま使う。もとのキャラは、一覧に残る。
//   src = もとのキャラの ID（新しく作るとき）／ d = いまの中身（直すとき。ocEdit から来る）
function ocFrom(src, d) {
  const s = d ? null : cast(src);
  if (!d) { if (!s) return; if (s.own) return ocEdit(src); if (s.off || s.doodle) return toast('このキャラには立ち絵がないので、名前を変えて登録できません'); }
  const sname = d ? d.srcname || 'もとのキャラ' : (s.full && !s.full.endsWith(s.name) ? s.full : s.name), who = d ? d.id : src;
  const hits = !d && P ? P.rows.filter(r => r.who === src || (Array.isArray(r.who) && r.who.includes(src))).length : 0;
  const o = { name: d ? d.name : s.name, sub: d ? d.sub : s.sub || '', memo: d ? d.memo : '', swap: hits > 0, busy: false };
  dialog(d ? '名前を変えたキャラを直す' : '名前を変えて、オリジナルキャラにする', '', body => {
    const inp = (key, max, ph) => { const t = el('input', { type: 'text', maxlength: String(max), placeholder: ph, spellcheck: 'false', style: 'width:100%' }); t.value = o[key]; t.oninput = () => { o[key] = t.value; }; return t; };
    const memo = el('textarea', { rows: 2, maxlength: '200', placeholder: '例: 口は悪いけれど、面倒見がいい。語尾は「〜だぜ」（空でもよい）', style: 'min-height:52px;overflow:auto', spellcheck: 'false' }); memo.value = o.memo; memo.oninput = () => { o.memo = memo.value; };
    const chk = el('input', { type: 'checkbox' }); chk.checked = o.swap; chk.onchange = () => { o.swap = chk.checked; };
    const go = async () => {
      if (!o.name.trim()) return toast('キャラの名前を入れてください'); if (o.busy) return; o.busy = true;
      try {
        const r = await api('/api/oc/save', d ? { id: d.id, name: o.name, sub: o.sub, memo: o.memo } : { src, name: o.name, sub: o.sub, memo: o.memo });
        closeDlg(); setMeta(r.meta); let n = 0;
        if (!d && o.swap && P) { P.rows.forEach(x => { if (x.who === src) { x.who = r.id; delete x.name; n++; } else if (Array.isArray(x.who) && x.who.includes(src)) { x.who = x.who.map(w => w === src ? r.id : w); n++; } }); if (n) changed(true); }
        mtab = 'char'; renderMedia(); toast(d ? `「${o.name.trim()}」を直しました` : `「${o.name.trim()}」を、オリジナルキャラとして登録しました（もとの「${sname}」は、そのまま残っています）` + (n ? `。この台本の ${n} 行を、新しいキャラに置きかえました` : ''), 9000);
      } catch (e) { o.busy = false; fail(e); }
    };
    const del = async () => {
      if (!(await ask(`「${d.name}」を消しますか？\n（もとの「${sname}」は消えません。このキャラを使っている台本では、その人のセリフが出なくなるので、話す人をえらび直してください）`, '消す'))) return;
      try { const r = await api('/api/oc/delete', { id: d.id }); closeDlg(); setMeta(r.meta); toast(`「${d.name}」を消しました`); } catch (e) { fail(e); }
    };
    body.append(el('div', { class: 'ochead' }, lazy(faceUrl(who, '')), el('div', {}, el('b', {}, `もとの絵: ${sname}`), el('div', { class: 'hint' }, d ? 'このキャラは、もとのキャラの絵・表情を、そのまま使っています（絵は、ここでは変えられません）。' : `「${sname}」の絵・表情をそのまま使って、名前のちがう新しいキャラを作ります。もとの「${sname}」は、そのまま一覧に残ります。`))),
      el('div', { class: 'f' }, el('label', {}, '新しい名前'), el('div', { class: 'fc' }, inp('name', 12, '例: アケミ（セリフの名前らんに出ます）'))),
      el('div', { class: 'f' }, el('label', {}, '所属'), el('div', { class: 'fc' }, inp('sub', 24, '例: ゲヘナ学園・不良グループ（名前の横に小さく出ます。空でもよい）'))),
      el('div', { class: 'f' }, el('label', {}, '性格・口調のメモ'), el('div', { class: 'fc' }, memo, el('span', { class: 'hint' }, 'AI に台本を書いてもらうときに、このメモを伝えます。'))),
      hits ? el('label', { class: 'chk', style: 'margin-top:10px' }, chk, `この台本に出ている「${s.name}」（${hits} 行）を、新しいキャラに置きかえる`) : '',
      el('div', { style: 'display:flex;gap:8px;align-items:center;margin-top:14px' }, el('button', { class: 'btn pri', style: 'padding:6px 22px', onclick: go }, d ? '保存する' : 'オリジナルキャラとして登録する'), el('button', { class: 'btn', onclick: () => ocDlg() }, 'オリジナルキャラの一覧'), el('span', { style: 'flex:1' }), d ? el('button', { class: 'btn', onclick: del }, 'このキャラを消す') : ''),
      el('div', { class: 'hint', style: 'margin-top:10px' }, '声は、もとのキャラと同じ声で始まります（メニューの「声・素材 → 声の設定」で、あとから変えられます）。ゲームの素材（立ち絵）がない PC では、このキャラは「声だけの人」になります。'));
  }, { narrow: true });
}
async function ocEdit(id) {
  let d = { id: null, name: '', sub: '', memo: '', face: [.5, .2], fs: .06, exs: [], size: [0, 0], ver: 0 };
  if (id) { try { d = await api('/api/oc/info', { id }); } catch (e) { return fail(e); } }
  if (d.linked) return ocFrom(null, d);                                    // 名前を変えて作ったキャラ: 名前・所属・メモだけを直す
  OC = { ...d, name0: d.name, slots: [...new Set([...OCSLOTS, ...d.exs])], imgs: {}, urls: {}, cut: false, busy: false };      // imgs: 表情 → 新しくえらんだ絵（data URL）/ ''（外す）。入っていない表情は、そのまま
  dialog(id ? 'オリジナルキャラを直す' : 'オリジナルキャラを作る', '', ocBody);
}
function ocBody(body) {
  const o = OC, exn = Object.fromEntries(M.exjp), has = k => (k in o.imgs ? !!o.imgs[k] : o.exs.includes(k)), src = k => o.urls[k] || (o.exs.includes(k) && o.imgs[k] !== '' ? ocPic(o.id, k, o.ver) : '');
  if (o.busy) return body.append(el('div', { class: 'aibox' }, el('b', {}, '保存しています…'), el('div', { class: 'hint', style: 'margin-top:4px' }, '絵を、透明な背景の PNG に直して保存しています。')));
  const inp = (key, max, ph) => { const t = el('input', { type: 'text', maxlength: String(max), placeholder: ph, spellcheck: 'false', style: 'width:100%' }); t.value = o[key]; t.oninput = () => { o[key] = t.value; }; return t; };
  const memo = el('textarea', { rows: 2, maxlength: '200', placeholder: '例: 元気で食いしんぼう。語尾は「〜っス」。先生のことは「先生さん」と呼ぶ（空でもよい）', style: 'min-height:52px;overflow:auto', spellcheck: 'false' }); memo.value = o.memo; memo.oninput = () => { o.memo = memo.value; };
  const pickFile = (k, file) => {
    if (!file) return; if (file.size > 24 * 1048576) return toast('絵のファイルが大きすぎます（1 枚 24 MB まで）'); if (!/^image\/(png|jpeg|webp)$/.test(file.type)) return toast('PNG・JPEG・WebP の画像をえらんでください');
    const rd = new FileReader(); rd.onload = () => { o.imgs[k] = o.urls[k] = rd.result; if (ocOpen()) dFilter(); }; rd.onerror = () => toast('絵を読めませんでした'); rd.readAsDataURL(file);
  };
  const slot = k => {
    const f = el('input', { type: 'file', accept: 'image/png,image/jpeg,image/webp', style: 'display:none' }); f.onchange = () => pickFile(k, f.files[0]);
    return el('div', { class: 'ocslot' + (has(k) ? ' on' : ''), 'data-ex': k }, f, has(k) ? el('img', { src: src(k), draggable: 'false' }) : el('div', { class: 'ocno' }, k === 'n' ? 'かならず要る絵' : 'なし'), el('b', {}, exn[k] || k),
      el('div', {}, el('button', { class: 'btn sm', onclick: () => f.click() }, has(k) ? '変える' : 'えらぶ'), has(k) && k !== 'n' ? el('button', { class: 'btn sm', title: 'この表情の絵を外します', onclick: () => { o.imgs[k] = ''; delete o.urls[k]; dFilter(); } }, '外す') : null));
  };
  const more = el('select', {}, el('option', { value: '' }, '＋ 表情の枠を足す…'), M.exjp.filter(x => !o.slots.includes(x[0])).map(x => el('option', { value: x[0] }, x[1]))); more.onchange = () => { if (more.value) { o.slots.push(more.value); dFilter(); } };
  const cut = el('input', { type: 'checkbox' }); cut.checked = o.cut; cut.onchange = () => { o.cut = cut.checked; };
  const left = el('div', { class: 'occol' }, el('div', { class: 'f' }, el('label', {}, '名前'), el('div', { class: 'fc' }, inp('name', 12, '例: ミナト（セリフの名前らんに出ます）'))),
    el('div', { class: 'f' }, el('label', {}, '所属'), el('div', { class: 'fc' }, inp('sub', 24, '例: ミレニアム・ゲーム開発部（名前の横に小さく出ます。空でもよい）'))),
    el('div', { class: 'f' }, el('label', {}, '性格・口調のメモ'), el('div', { class: 'fc' }, memo, el('span', { class: 'hint' }, 'AI に台本を書いてもらうときに、このメモを伝えます。'))),
    el('div', { class: 'sec', style: 'margin-top:10px' }, '表情ごとの絵'), el('div', { class: 'ocslots' }, o.slots.map(slot)),
    el('div', { style: 'margin-top:8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap' }, more, el('label', { class: 'chk' }, cut, '新しくえらんだ絵の、背景の色を透明にする')),
    el('div', { class: 'hint', style: 'margin-top:6px' }, '絵は、背景が透明な PNG がいちばんきれいです（体ぜんたいか、ひざから上くらいの立ち絵）。白い紙に描いた絵などは、「背景の色を透明にする」に印を付けると、四すみと同じ色のところを消します。表情の絵は、「ふつう」と同じ大きさ・同じ位置で描いたものにしてください。'));
  const right = el('div', { class: 'occol' }, el('div', { class: 'sec' }, '顔の位置'));
  if (src('n')) {
    const im = el('img', { src: src('n'), draggable: 'false' }), box = el('div', { class: 'ocbox' }), wrap = el('div', { class: 'ocface' }, im, box), rg = el('input', { type: 'range', min: '2', max: '30', step: '0.5', style: 'flex:1' });
    const put = () => { const W = im.clientWidth, H = im.clientHeight; if (!W) return; const fs = o.fs * H; box.style.width = box.style.height = 3 * fs + 'px'; box.style.left = o.face[0] * W - 1.5 * fs + 'px'; box.style.top = o.face[1] * H - 1.9 * fs + 'px'; };
    im.onload = put; setTimeout(put, 60); rg.value = o.fs * 100; rg.oninput = () => { o.fs = +rg.value / 100; put(); };
    wrap.onmousedown = e => { const rc = im.getBoundingClientRect(), set = ev => { o.face = [Math.min(1, Math.max(0, (ev.clientX - rc.left) / rc.width)), Math.min(1, Math.max(0, (ev.clientY - rc.top) / rc.height))]; put(); }, up = () => { removeEventListener('mousemove', set); removeEventListener('mouseup', up); }; set(e); addEventListener('mousemove', set); addEventListener('mouseup', up); e.preventDefault(); };
    right.append(wrap, el('div', { style: 'display:flex;gap:8px;align-items:center;margin-top:8px' }, el('span', { class: 'hint' }, 'わくの大きさ'), rg),
      el('div', { class: 'hint', style: 'margin-top:6px' }, '絵をクリック（ドラッグ）して、青いわくの中に、頭がちょうど入るようにしてください。わくの大きさは、つまみで変えます。ここで決めた顔の大きさを目安に、ほかの生徒と並んだときの大きさをそろえます。'));
  } else right.append(el('div', { class: 'hint pad' }, '「ふつう」の絵をえらぶと、ここで顔の位置を決められます。'));
  const saveOc = async () => {
    if (!o.name.trim()) return toast('キャラの名前を入れてください'); if (!has('n')) return toast('「ふつう」の絵をえらんでください（このキャラの、もとになる絵です）');
    o.busy = true; dFilter();
    try {
      const r = await api('/api/oc/save', { id: o.id, name: o.name, sub: o.sub, memo: o.memo, face: o.face, fs: o.fs, cut: o.cut, imgs: o.imgs });
      closeDlg(); setMeta(r.meta); mtab = 'char'; renderMedia(); toast(`「${o.name.trim()}」を${o.id ? '直しました' : '作りました'}。キャラの一覧の「オリジナルキャラ」に出ます。声は、メニューの「声・素材 → 声の設定」でえらべます`, 9000);
    } catch (e) { o.busy = false; fail(e); if (ocOpen()) dFilter(); }
  };
  const del = async () => {
    if (!(await ask(`「${o.name0}」を消しますか？\n（絵のフォルダーは、「キャラ」の中の「_消したもの」へ動かします。このキャラを使っている台本では、その人のセリフが出なくなるので、話す人をえらび直してください）`, '消す'))) return;
    try { const r = await api('/api/oc/delete', { id: o.id }); closeDlg(); setMeta(r.meta); toast(`「${o.name0}」を消しました`); } catch (e) { fail(e); }
  };
  body.append(el('div', { class: 'ocwrap' }, left, right), el('div', { style: 'display:flex;gap:8px;align-items:center;margin-top:14px' }, el('button', { class: 'btn pri', style: 'padding:6px 22px', onclick: saveOc }, o.id ? '保存する' : 'このキャラを作る'), el('button', { class: 'btn', onclick: () => ocDlg() }, '一覧にもどる'),
    el('span', { style: 'flex:1' }), o.id ? el('button', { class: 'btn', onclick: del }, 'このキャラを消す') : null),
    el('div', { class: 'hint', style: 'margin-top:10px' }, '入れる絵は、自分で描いたものか、使ってよいと分かっているものだけにしてください（ほかの人の絵・ほかの作品の絵を、無断で使わないでください）。絵は、この PC の中に保存するだけで、どこにも送りません。'));
}
