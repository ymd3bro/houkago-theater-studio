// 「抽出」タブ: 抽出ツール（ブルアカ素材抽出。このアプリとは別のソフト）とのつなぎ。
//   まだないとき … 「GitHub からダウンロード」で配布ページを開く → ダウンロードした zip をアプリが見つけて展開 → 抽出の機能が有効になる
//   あるとき     … このタブから抽出ツールを開く。閉じると、取り出した素材（新しい生徒も）を自動で読み直す
let EX = null, exT = null, exSig = '', exBusy = false, exDir = '', exAssets = '';
const exKey = r => JSON.stringify([r.found, r.dir, r.waiting, r.zip, r.msg, r.running, r.root, r.root_ok, r.last, r.assets, r.picked, r.have, r.ready]);
function exApply(r, force) {
  const was = EX; EX = r;
  if (r.meta) setMeta(r.meta);                                             // 素材が変わった（抽出ツールを閉じた・素材の場所が決まった）
  if (was && !was.found && r.found) toast('抽出ツールが見つかりました。抽出の機能が使えます（「抽出」タブの「抽出ツールを開く」）', 9000);
  if (was && was.running && !r.running) toast(`抽出ツールを閉じたので、素材を読み直しました（立ち絵 ${r.have.pic} 人・背景 ${r.have.bg} 枚）`, 7000);
  const k = exKey(r); if (mtab === 'ext' && (force || k !== exSig)) { exSig = k; renderMedia(); } exSig = k; exNext();
}
function exNext() { clearTimeout(exT); const fast = EX && (EX.waiting || EX.running); if (mtab === 'ext' || fast) exT = setTimeout(() => exLoad(), fast ? 2000 : 6000); }
async function exLoad(force) { if (exBusy) return; try { exApply(await api('/api/extract'), force); } catch (e) { exNext(); } }
async function exDo(op, body, msg) {
  if (exBusy) return; exBusy = true; clearTimeout(exT);
  try { const r = await api('/api/extract/' + op, body || {}); exBusy = false; exApply(r, true); if (msg && !r.cancel) toast(msg, 6000); return r; } catch (e) { exBusy = false; fail(e); exNext(); }
}
async function exDownload() {                                              // 配布ページを、いつものブラウザーで開く。そのあとは、zip が来るのを待つ
  try { await api('/api/openurl', { what: 'extract' }); toast('GitHub のページを開きました。zip をダウンロードすると、このアプリが自動で見つけます', 9000); exLoad(true); } catch (e) { fail(e); }
}
MEDIA.ext = body => {
  const row = (...c) => el('div', { class: 'xrow' }, c), note = (...c) => el('div', { class: 'hint xnote' }, c), path = p => el('div', { class: 'xpath', title: p }, p);
  const box0 = el('div', { class: 'xbox' }); body.append(box0);
  const box = { append: (...c) => box0.append(...c.flat(3).filter(x => x != null && x !== false)) };      // 中身がないもの（null）は、足さない
  const msg = () => EX.msg ? el('div', { class: 'xmsg' + (EX.msg_ok ? ' ok' : '') }, EX.msg) : null;
  if (!EX) { box.append(el('div', { class: 'hint' }, '調べています…')); exLoad(true); return; }
  const h = EX.have || M.have, pickBtn = (label, op) => M.picker ? el('button', { class: 'btn sm', onclick: () => exDo(op, { pick: true }) }, label) : null;
  const typed = (ph, get, set, op, key) => row(el('input', { type: 'text', class: 'xin', placeholder: ph, spellcheck: 'false', value: get(), oninput: e => set(e.target.value) }), el('button', { class: 'btn sm', onclick: () => { const v = get().trim(); if (!v) return toast('フォルダーの場所を入れてください'); exDo(op, { [key]: v }).then(r => { if (r) set(''); }); } }, '決める'));
  if (!EX.found) {
    box.append(el('div', { class: 'xhead' }, '抽出ツールとの連携'),
      el('div', { class: 'xtext' }, 'ゲーム（ブルーアーカイブ PC 版）に入っている立ち絵・背景・曲・効果音を取り出す「ブルアカ素材抽出」と、このアプリをつなぎます。抽出ツールは別のソフトなので、GitHub からダウンロードしてください。'),
      row(el('button', { class: 'btn pri xbig', onclick: exDownload }, 'GitHub からダウンロード')),
      el('ol', { class: 'xsteps' }, el('li', {}, '上のボタンで、GitHub のページを開く'), el('li', {}, '「BlueArchiveAssetExtractor-v….zip」をダウンロードする'), el('li', {}, 'ダウンロードが終わると、このアプリが自動で見つけて展開し、抽出の機能が有効になります')));
    if (EX.waiting) box.append(el('div', { class: 'xwait' }, el('i', { class: 'spin' }), 'ダウンロードを待っています…（終わると、自動で有効になります）', el('button', { class: 'btn sm', style: 'margin-left:auto', onclick: () => exDo('stopwait') }, 'やめる')));
    if (EX.zip && !EX.waiting) box.append(el('div', { class: 'xfound' }, 'ダウンロードずみの zip が見つかりました:', path(EX.zip), row(el('button', { class: 'btn pri', onclick: () => exDo('unpack', {}, '抽出ツールを展開して、使えるようにしました') }, 'この zip を使えるようにする'))));
    box.append(msg());
    box.append(el('div', { class: 'xsub' }, 'もう抽出ツールを持っているとき'), note('「ブルアカ素材抽出.exe」が入っているフォルダーを教えると、つながります。'), row(pickBtn('抽出ツールのフォルダーをえらぶ…', 'dir')), typed('例: D:\\ツール\\ブルアカ素材抽出', () => exDir, v => { exDir = v; }, 'dir', 'dir'));
  } else {
    box.append(el('div', { class: 'xhead ok' }, '✔ 抽出ツールとつながっています'), path(EX.dir),
      row(el('button', { class: 'btn pri xbig', disabled: EX.running ? '' : null, onclick: () => exDo('open', {}, '抽出ツールを開きました。閉じると、取り出した素材を自動で読み直します') }, EX.running ? '抽出ツールを開いています…' : '抽出ツールを開く')),
      EX.running ? el('div', { class: 'xwait' }, el('i', { class: 'spin' }), '抽出ツールを閉じると、素材を自動で読み直します') : note(EX.ready ? '抽出ツールで「新しい素材をさがす」→「取り出す」をすると、ここに反映されます。' : 'はじめて開くときは、抽出ツールが自分の準備（数分・インターネットが必要）をします。'),
      msg(),
      el('div', { class: 'xsub' }, 'ゲームの素材'), EX.assets ? path(EX.assets) : EX.root_ok ? null : note('まだ素材がありません。抽出ツールで「新しい素材をさがす」→「取り出す」をすると、自動でここに出ます。'),
      el('div', { class: 'xstat' }, el('span', {}, el('b', {}, h.pic), ' 人の立ち絵'), el('span', {}, el('b', {}, h.bg), ' 枚の背景'), el('span', {}, el('b', {}, h.bgm), ' 曲'), el('span', {}, el('b', {}, h.se), ' 個の効果音')),
      h.auto ? note(`立ち絵のうち ${h.auto} 人は、台帳にない子（新しい生徒・別の衣装・NPC）を自動で足したものです。ゲームに新しい生徒が来ても、取り出せばキャラの一覧に出ます。`) : null,
      EX.last ? note('最後に取り出した日時: ' + EX.last) : null,
      row(el('button', { class: 'btn sm', onclick: () => reloadMedia(true).then(() => { toast('素材を読み直しました'); exLoad(true); }) }, '素材を読み直す'), EX.assets ? el('button', { class: 'btn sm', onclick: () => exDo('folder', { what: 'assets' }) }, '素材のフォルダーを開く') : null, el('button', { class: 'btn sm', onclick: () => exDo('folder', { what: 'tool' }) }, '抽出ツールのフォルダーを開く')),
      el('div', { class: 'xsub' }, 'そのほか'), row(el('button', { class: 'btn sm', title: '新しい版が出ていないか、GitHub のページで確かめます', onclick: () => api('/api/openurl', { what: 'extract' }).catch(fail) }, '配布ページ（GitHub）を開く'), pickBtn('別の抽出ツールをえらぶ…', 'dir')));
  }
  box.append(el('div', { class: 'xsub' }, '素材のフォルダーを自分で決める'), note(EX.picked ? 'いまは、自分でえらんだフォルダーを使っています。' : 'ふつうは決めなくてかまいません（抽出ツールの「素材のフォルダ」を自動で使います）。別の PC から持ってきた素材を使うときなどに。'),
    row(pickBtn('素材のフォルダーをえらぶ…', 'assets'), EX.picked ? el('button', { class: 'btn sm', onclick: () => exDo('assets', { dir: '' }, '素材の場所を、自動に戻しました') }, '自動に戻す') : null),
    typed('例: D:\\BlueArchive_素材', () => exAssets, v => { exAssets = v; }, 'assets', 'dir'),
    el('div', { class: 'hint xlegal' }, '取り出した素材は、ゲームの会社のものです。公式の二次創作ガイドラインを守って、個人で楽しむ範囲で使ってください。素材そのものを配ることはできません。'));
};
