# オリジナルキャラ（自分で用意した立ち絵のキャラ）を作る・直す・消す。画面の「オリジナルキャラ」の窓から、server.py が呼ぶ。
#   置き場: 自分の素材\キャラ\<フォルダー>\
#     キャラ.json … id（oc_ + 英数字）・name（名前）・sub（所属。自由に書ける）・memo（性格や口調のメモ。AI に台本を書いてもらうときに伝える）・
#                   face（顔のまん中。絵の中の割合 [横, 縦]）・fs（顔の大きさ。絵の高さに対する割合）・voice（仮の声）
#     00.png = ふつう、smile.png = ほほえみ … 表情ごとの絵（透明な背景の PNG に直して保存する。大きさは「ふつう」の絵にそろえる）
#   読む側（台帳に足す・顔の位置・立ち絵を並べる）は compat.py。声は、ほかのキャラと同じく「声の設定」でえらぶ。
#   フォルダーごとほかの PC の同じ場所へコピーすれば、そのまま使える。絵の権利は、使う人が自分で確かめる（自分で描いた絵・使ってよい絵だけを入れる）。
import os, re, json, time, base64, secrets, shutil
import numpy as np, cv2
import compat

GONE = '_消したもの'; MAXH = 2400; MAXB = 24 << 20
def _info(folder, e):
    keep = {k: e[k] for k in ('id', 'name', 'sub', 'memo', 'face', 'fs', 'voice', 'src', 'srcdir', 'srcname') if k in e}; p = os.path.join(folder, compat.OCINFO); tmp = p + '.part'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(keep, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
def _decode(data):
    """画面から届いた絵（data:image/…;base64,…）→ BGRA の絵"""
    m = re.match(r'data:image/[A-Za-z0-9.+-]+;base64,', data or '')
    if not m: raise RuntimeError('絵を読めませんでした（PNG・JPEG・WebP の画像をえらんでください）')
    raw = base64.b64decode(data[m.end():])
    if len(raw) > MAXB: raise RuntimeError('絵のファイルが大きすぎます（1 枚 24 MB まで）')
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None: raise RuntimeError('絵を読めませんでした（PNG・JPEG・WebP の画像をえらんでください）')
    if im.dtype != np.uint8: im = (im / 257).astype(np.uint8) if im.dtype == np.uint16 else im.astype(np.uint8)
    if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    elif im.shape[2] == 3: im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    h, w = im.shape[:2]
    if h < 64 or w < 32: raise RuntimeError('絵が小さすぎます（高さ 64 px 以上の絵をえらんでください）')
    if h > MAXH: im = cv2.resize(im, (max(1, round(w * MAXH / h)), MAXH), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(im)
def cut_bg(im, tol=14):
    """四すみとつながっている、四すみと同じ色のところを透明にする（白い紙に描いた絵・単色の背景の絵むけ）。絵の中の同じ色（白目など）は、つながっていなければ残る"""
    h, w = im.shape[:2]; bgr = np.ascontiguousarray(im[..., :3]); mask = np.zeros((h + 2, w + 2), np.uint8)
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if im[y, x, 3] and not mask[y + 1, x + 1]: cv2.floodFill(bgr, mask, (x, y), 0, (tol,) * 3, (tol,) * 3, 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8))
    a = im[..., 3].copy(); a[mask[1:-1, 1:-1] > 0] = 0
    im = im.copy(); im[..., 3] = np.minimum(a, cv2.GaussianBlur(a, (3, 3), 0)); return im      # ふちを、少しだけなだらかにする
def _fit(im, w, h):
    """ほかの表情の絵を、「ふつう」の絵と同じ大きさにそろえる（形がちがうときは、上をそろえて、まん中に置く）"""
    ih, iw = im.shape[:2]
    if (iw, ih) == (w, h): return im
    k = min(w / iw, h / ih); nw, nh = max(1, round(iw * k)), max(1, round(ih * k)); s = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)
    can = np.zeros((h, w, 4), np.uint8); x0 = (w - nw) // 2; can[:nh, x0:x0 + nw] = s; return can
def _write(p, im):
    ok, buf = cv2.imencode('.png', im, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok: raise RuntimeError('絵を保存できませんでした')
    tmp = p + '.part'; buf.tofile(tmp); os.replace(tmp, p)
def _folder(name, k):
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', name).strip(' ._')[:20] or k; d = os.path.join(compat.OCDIR, base); n = 2
    while os.path.exists(d): d = os.path.join(compat.OCDIR, f'{base}_{n}'); n += 1
    return d
def save(B, exkeys, source=None):
    """作る・直す。B = {id（直すとき）, name, sub, memo, face:[横, 縦]（割合）, fs（割合）, cut（背景の色を消す）, imgs:{表情: data URL（入れかえ） / ''（外す）}}。exkeys = 使える表情の名前。返すもの: ID
    source = {src（もとのキャラの ID）, srcdir（その立ち絵のフォルダー）, srcname（その名前）}: ゲームのキャラ（モブなど）の名前を変えて、新しいキャラとして登録する。
    絵はコピーしない（キャラ.json に、もとの絵の場所を書くだけ）。もとのキャラは、そのまま残る"""
    name = ' '.join(str(B.get('name') or '').split())[:12]; sub = ' '.join(str(B.get('sub') or '').split())[:24]; memo = str(B.get('memo') or '').strip()[:200]
    if not name: raise RuntimeError('キャラの名前を入れてください')
    k = B.get('id'); old = compat.own_chars(True).get(k) if k else None
    if k and not old: raise RuntimeError('そのキャラは、もうありません（一覧を開き直してください）')
    if source or (old and old.get('srcdir')):                                    # 名前を変えて作ったキャラ: 名前・所属・メモだけを書く
        if old and not old.get('srcdir'): raise RuntimeError('このキャラは、自分の絵で作ったキャラです（「直す」で名前を変えられます）')
        if not old:
            sd = str(source.get('srcdir') or '')
            if not sd or not compat.has_sprite(sd): raise RuntimeError('もとのキャラの立ち絵が見つかりません')
            k = 'oc_' + secrets.token_hex(4); os.makedirs(compat.OCDIR, exist_ok=True); folder = _folder(name, k); os.makedirs(folder)
            e = dict(id=k, src=str(source.get('src') or ''), srcdir=sd, srcname=str(source.get('srcname') or '')[:40])
        else: folder = old['folder']; e = dict(old)
        e.update(name=name, sub=sub, memo=memo); _info(folder, e); compat.own_chars(True); return k
    imgs = {x: v for x, v in (B.get('imgs') or {}).items() if x in exkeys and isinstance(v, str)}; stem = lambda x: '00' if x == 'n' else x
    have = set(old['exs']) if old else set(); after = (have | {stem(x) for x, v in imgs.items() if v}) - {stem(x) for x, v in imgs.items() if not v}
    if '00' not in after: raise RuntimeError('「ふつう」の絵をえらんでください（このキャラの、もとになる絵です）')
    new = {stem(x): _decode(v) for x, v in imgs.items() if v}                    # 先にぜんぶ読んでみる（読めない絵があれば、何も変えずにやめる）
    if B.get('cut'): new = {x: cut_bg(im) for x, im in new.items()}
    try: face = [min(1.0, max(0.0, float(v))) for v in (B.get('face') or [.5, .2])[:2]]; fs = min(.5, max(.01, float(B.get('fs') or .06)))
    except Exception: raise RuntimeError('顔の位置が正しくありません')
    if len(face) != 2: raise RuntimeError('顔の位置が正しくありません')
    if not old: k = 'oc_' + secrets.token_hex(4); os.makedirs(compat.OCDIR, exist_ok=True); folder = _folder(name, k); os.makedirs(folder)
    else: folder = old['folder']
    if '00' in new: w, h = new['00'].shape[1], new['00'].shape[0]
    else: w, h = compat.png_size(os.path.join(folder, '00.png'))
    for x, im in new.items(): _write(os.path.join(folder, x + '.png'), _fit(im, w, h))
    if '00' in new:                                                              # 「ふつう」の絵を入れかえた: のこりの絵も、その大きさにそろえ直す
        for x in sorted(have - set(new) - {stem(y) for y, v in imgs.items() if not v}):
            p = os.path.join(folder, x + '.png'); im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
            if im is not None and im.ndim == 3 and im.shape[2] == 4 and (im.shape[1], im.shape[0]) != (w, h): _write(p, _fit(im, w, h))
    for x in (stem(y) for y, v in imgs.items() if not v):
        p = os.path.join(folder, x + '.png')
        if x != '00' and os.path.isfile(p): os.remove(p)
    e = dict(old or {}, id=k, name=name, sub=sub, memo=memo, face=[round(face[0], 4), round(face[1], 4)], fs=round(fs, 4)); _info(folder, e)
    compat.own_chars(True); return k
def remove(k):
    """消す: フォルダーごと「_消したもの」へ動かす（中の絵は残る。元に戻すときは、フォルダーを「キャラ」へ戻す）。アプリが並べた立ち絵の別名も片づける"""
    e = compat.own_chars(True).get(k)
    if not e: raise RuntimeError('そのキャラは、もうありません')
    g = os.path.join(compat.OCDIR, GONE); os.makedirs(g, exist_ok=True)
    dst = os.path.join(g, f"{os.path.basename(e['folder'])}_{time.strftime('%Y%m%d_%H%M%S')}"); os.replace(e['folder'], dst)
    link = os.path.join(compat.TACHIE, k)
    if os.path.isfile(os.path.join(link, compat.LINKMARK)): shutil.rmtree(link, ignore_errors=True)      # 印のあるフォルダー（アプリが作ったもの）だけ
    compat.own_chars(True); return dst
def info(k):
    """窓に出す中身"""
    e = compat.own_chars(True).get(k)
    if not e: raise RuntimeError('そのキャラは、もうありません')
    size = compat.png_size(os.path.join(e['folder'], '00.png')) or [0, 0]
    return dict(id=k, name=e['name'], sub=e.get('sub', ''), memo=e.get('memo', ''), face=e.get('face') or [.5, .2], fs=e.get('fs') or .06, exs=['n' if x == '00' else x for x in e['exs']], size=size, ver=e['mtime'], folder=os.path.basename(e['folder']),
                linked=bool(e.get('srcdir')), srcname=e.get('srcname') or '')
def picture(k, ex):
    e = compat.own_chars().get(k); p = os.path.join(e['folder'], ('00' if ex == 'n' else ex) + '.png') if e else None
    return p if p and os.path.isfile(p) else None
