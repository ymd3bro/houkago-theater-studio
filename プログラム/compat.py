# 素材や声のソフトが足りなくても、動画が作れるようにする層。
#   動画エンジン（core.py / kit.py）は、毎日の動画づくりと共用なので書きかえない。読み込んだあとで、ここの install() が中身を差しかえる。
#   ・背景: ゲームの背景がなくても、「色:紺」などアプリが描く背景と、自分の画像（自分の素材\背景）が使える
#   ・曲・効果音: 自分のファイルが使える。見つからない曲は、無音にする（止まらない）
#   ・立ち絵: 絵がないキャラは「声だけの人」になる
#   ・字: いつもの書体がない PC では、Windows にはじめから入っている書体で代用する
#   ・声: キャラごとに声のソフトを変えられる（voices.py）。行に割り当てた音声ファイルも使える。ソフトがなければ、声なしで作る
#   ・抽出ツール（extract.py）で取り出した素材のフォルダーを、そのまま読める（立ち絵と効果音は、日本語の名前のファイルを「一覧.csv」から引く）
#   自分の素材の名前は「自作:ファイル名（拡張子なし）」、アプリが描く背景は「色:名前」。
#   場所は paths.py。点検用: 環境変数 BA_ASSETS（ゲームの素材の場所）、BA_NOFONT=1（いつもの書体がないことにする）。
import os, sys, re, json, glob, csv, shutil, struct, zlib, threading, time
from functools import lru_cache
import paths, voices

HERE = paths.HERE; DATA = paths.DATA; ROOT = paths.TOP
TACHIE = paths.TACHIE; SEDIR = paths.SEDIR; OWN = paths.OWN; CONF = paths.CONF
OWNSUB = dict(bg='背景', bgm='曲', se='効果音')
IMG = ('.jpg', '.jpeg', '.png', '.webp', '.bmp'); AUD = ('.ogg', '.mp3', '.wav', '.m4a', '.flac', '.opus')
MY, COL = '自作:', '色:'
COLORS = {'紺': ((12, 18, 46), (40, 66, 128), (90, 130, 220)), '空': ((96, 160, 232), (226, 240, 255), (255, 255, 255)), '朝': ((255, 210, 166), (255, 246, 226), (255, 255, 255)), '夕やけ': ((64, 48, 112), (248, 150, 84), (255, 214, 150)),
          '夜': ((4, 6, 18), (24, 32, 76), (70, 80, 160)), '白': ((230, 234, 242), (252, 253, 255), (255, 255, 255)), '黒': ((6, 6, 8), (26, 26, 32), (60, 60, 70)), '桜': ((248, 186, 208), (255, 236, 242), (255, 255, 255)),
          '森': ((20, 62, 48), (128, 190, 136), (220, 255, 200)), '赤': ((70, 10, 22), (170, 40, 50), (255, 150, 120))}      # 名前: (上の色, 下の色, 光の色)
FB = dict(sans=['YuGothB.ttc', 'meiryob.ttc', 'BIZ-UDGothicB.ttc', 'msgothic.ttc'], serif=['yumindb.ttf', 'BIZ-UDMinchoM.ttc', 'msmincho.ttc'])
WINFONTS = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
LINKMARK = '_このフォルダーはアプリが作りました.txt'                       # 抽出ツールの立ち絵を並べたフォルダーの印（印のないフォルダーには、さわらない）

# ---------- 設定（設定\設定.json） ----------
conf = paths.conf; conf_save = paths.conf_save
def voice_map(): return (conf().get('voice') or {}).get('map') or {}

# ---------- ゲームの素材の場所 ----------
def find_assets():
    """ゲームの素材のフォルダー: 点検用の指定 → 設定でえらんだ場所 → いつもの場所（手元版）→ 抽出ツールが素材を入れた場所。なければ、空の場所"""
    e = os.environ.get('BA_ASSETS')
    if e: return e
    c = conf().get('assets') or ''
    if c and os.path.isdir(c): return c
    if paths.ASSETS0 and os.path.isdir(paths.ASSETS0): return paths.ASSETS0
    try:
        import extract
        r = extract.root()
        if r: return r
    except Exception as e: print('抽出ツールの場所を調べられませんでした:', repr(e))
    return paths.ASSETS0 or paths.NOASSETS
ASSETS = find_assets()
def refresh():
    """素材の場所を調べ直す（「抽出」タブで場所が変わったあとなど）。画面のサーバー用。絵を描く係は、起動し直せば新しい場所を読む"""
    global ASSETS
    ASSETS = find_assets(); se_index.cache_clear(); _tachie_table.cache_clear(); _exs.cache_clear(); own_chars(True); return ASSETS
def assets_sig():
    """素材の一覧が書きかわったかを見るための印（抽出ツールが最後に書くファイルの日時）"""
    out = []
    for n in ('立ち絵一覧.csv', '音楽一覧.csv', '効果音一覧.csv', '背景'):
        try: out.append(os.stat(os.path.join(ASSETS, n)).st_mtime_ns)
        except OSError: out.append(0)
    return (ASSETS, tuple(out))
def assets_ver():
    """素材が変わったことを画面に知らせる印（顔の小さな絵を読み直させる）"""
    p = os.path.join(ASSETS, '立ち絵一覧.csv')
    try: m = int(os.path.getmtime(p))
    except OSError: m = 0
    return f'{abs(hash(ASSETS)) % 100000}-{m}'

# ---------- 自分の素材 ----------
def own(kind):
    """自分の素材: {名前（自作:〜）: ファイルの場所}"""
    d = os.path.join(OWN, OWNSUB[kind]); ext = IMG if kind == 'bg' else AUD; out = {}
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            s, e = os.path.splitext(f)
            if e.lower() in ext and os.path.isfile(os.path.join(d, f)): out.setdefault(MY + s, os.path.join(d, f))
    return out
def own_dirs():
    for s in list(OWNSUB.values()) + ['字体']: os.makedirs(os.path.join(OWN, s), exist_ok=True)      # 字体 = 字幕に使う字体のファイル（subs.py）
    return OWN

# ---------- 背景 ----------
def game_bgs():
    d = os.path.join(ASSETS, '背景')
    return sorted(os.path.splitext(f)[0] for f in os.listdir(d) if f.lower().endswith('.jpg')) if os.path.isdir(d) else []
def bg_path(name):
    if not name or name.startswith(COL): return None
    if name.startswith(MY): return own('bg').get(name)
    p = os.path.join(ASSETS, '背景', name + '.jpg'); return p if os.path.isfile(p) else None
def bg_ok(name): return bool(name) and (name[len(COL):] in COLORS if name.startswith(COL) else bg_path(name) is not None)
def default_bg(): return 'BG_AronaRoom' if bg_path('BG_AronaRoom') else COL + '紺'
def color_bg(name, hh):
    """アプリが描く背景（色のぼかし）。高さ hh、横は 16:9"""
    import numpy as np, cv2
    top, bot, glow = COLORS.get(name) or COLORS['紺']; w = int(hh * 16 / 9); sh, sw = hh // 8, w // 8; rng = np.random.default_rng(sum(map(ord, name)) + 7)
    y = np.linspace(0, 1, sh, dtype=np.float32)[:, None, None] ** 1.2; im = np.repeat(np.array(top[::-1], np.float32) * (1 - y) + np.array(bot[::-1], np.float32) * y, sw, axis=1)
    Y, X = np.mgrid[:sh, :sw].astype(np.float32)
    for _ in range(8):                                                  # やわらかい光の玉を重ねて、のっぺりさせない
        cx, cy, r = rng.random() * sw, rng.random() * sh, (.10 + rng.random() * .2) * sw
        im += np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (2 * r * r))[..., None] * np.array(glow[::-1], np.float32) * (.08 + .12 * rng.random())
    im = cv2.resize(np.clip(im, 0, 255).astype(np.uint8), (w, hh), interpolation=cv2.INTER_CUBIC)
    return np.clip(im.astype(np.int16) + rng.integers(-2, 3, (hh, w, 1), dtype=np.int16), 0, 255).astype(np.uint8)      # 色の段が見えないよう、少しだけざらつかせる
def read_img(p):
    import numpy as np, cv2
    try: return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
    except Exception: return None

_o = {}                                                                  # 差しかえる前の、エンジンの関数
@lru_cache(maxsize=8)
def bgsrc(name):
    import core, cv2
    hh = 2400 if core.H > core.W else 1500; name = name or ''
    if name.startswith(COL): return color_bg(name[len(COL):], hh)
    p = bg_path(name)
    if p and not name.startswith(MY): return getattr(_o['bgsrc'], '__wrapped__', _o['bgsrc'])(name)       # ゲームの背景は、エンジンの作り方のまま
    im = read_img(p) if p else None
    if im is None: return color_bg('紺', hh)
    k = max(hh / im.shape[0], core.W * 1.25 / im.shape[1]); return cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)

# ---------- 曲・効果音 ----------
def bgm_path(pre):
    if not pre: return None
    if pre.startswith(MY): return own('bgm').get(pre)
    fs = [f for f in glob.glob(os.path.join(glob.escape(os.path.join(ASSETS, '音楽')), '*.ogg')) if os.path.basename(f).startswith(pre)]
    return sorted(fs, key=len)[0] if fs else None
@lru_cache(None)
def music(pre):
    import core, numpy as np
    p = bgm_path(pre); x = None
    if p:
        try: x = core.decode(p, 2).reshape(-1, 2)
        except Exception as e: print('曲を読めませんでした:', pre, e)
    if x is None or not len(x): print('曲が見つかりません（無音にします）:', pre); return np.zeros((core.SR, 2), np.float32)
    return x * (10 ** (-21 / 20) / max(1e-6, float(np.sqrt((x ** 2).mean()))))
@lru_cache(None)
def se_index():
    """効果音の名前（英語）-> ファイル。抽出ツールの素材フォルダー（日本語の名前。効果音一覧.csv の「元のファイル」から引く）＋ 英語名のフォルダー（手元版）＋ 自分の効果音"""
    d = {}; p = os.path.join(ASSETS, '効果音一覧.csv'); base = os.path.join(ASSETS, '効果音')
    if os.path.isfile(p) and not os.path.isdir(SEDIR):
        try:
            with open(p, encoding='utf-8-sig', newline='') as f:
                for r in csv.reader(f):
                    if len(r) >= 4 and r[3].lower().endswith('.wav'):
                        q = os.path.join(base, r[0], r[1])
                        if os.path.isfile(q): d.setdefault(os.path.splitext(os.path.basename(r[3].replace('\\', '/')))[0], q)
        except Exception as e: print('効果音一覧.csv を読めませんでした:', repr(e))
    d.update({os.path.splitext(os.path.basename(p))[0]: p for p in glob.glob(os.path.join(glob.escape(SEDIR), '**', '*.wav'), recursive=True)}); d.update(own('se')); return d

# ---------- 立ち絵（エンジンは TACHIE\<キャラのフォルダー>\<表情>.png を読む） ----------
#   抽出ツールの素材フォルダーでは  立ち絵\<キャラ>_<衣装>\<キャラ>_<衣装>_<表情>.png  という名前なので、立ち絵一覧.csv（元のフォルダ → 新しいフォルダ）で引いて、
#   使うキャラのぶんだけ TACHIE に並べる（ハードリンク = 場所を取らない別名。別のドライブならコピー）。
def rawname(x): return re.sub(r'_[^A-Za-z0-9_].*$', '', x).lower()        # 「yuuka_早瀬ユウカ」→ yuuka、「ch0190_羽川ハスミ（体操服）」→ ch0190
@lru_cache(None)
def _tachie_table(path, mtime):
    t = {}; rows = []
    try:
        with open(path, encoding='utf-8-sig', newline='') as f:
            for i, r in enumerate(csv.reader(f)):
                if i and len(r) >= 4 and '更新' not in r[2] and rawname(r[3]) not in t: t[rawname(r[3])] = r[0]; rows.append(tuple(r[:4]))
    except Exception as e: print('立ち絵一覧.csv を読めませんでした:', repr(e))
    return t, tuple(rows)
def _tt():
    p = os.path.join(ASSETS, '立ち絵一覧.csv')
    try: return _tachie_table(p, os.path.getmtime(p))
    except OSError: return {}, ()
def tachie_table(): return _tt()[0]                                      # 元のフォルダーの名前（英数字の部分）-> 抽出ツールの素材フォルダーでの名前
def tachie_rows(): return _tt()[1]                                       # (フォルダー, キャラクター, 衣装, 元のフォルダー) の並び
def sprite_src(d):
    """立ち絵のあるところ -> (フォルダー, ファイル名の頭に付く文字)。なければ None"""
    p = os.path.join(TACHIE, d); mine = os.path.isdir(p)
    if mine and not os.path.exists(os.path.join(p, LINKMARK)): return p, ''
    s = _src0(d)
    if s: return s
    return (p, '') if mine else None
def _src0(d):
    """もとの絵のあるところ（オリジナルキャラのフォルダー / 抽出ツールの素材フォルダー）-> (フォルダー, ファイル名の頭に付く文字)。なければ None"""
    if d.startswith('oc_'):
        e = own_chars().get(d); return (e['folder'], '') if e and e['exs'] else None
    b = tachie_table().get(rawname(d)); q = os.path.join(ASSETS, '立ち絵', b) if b else None
    return (q, b + '_') if q and os.path.isdir(q) else None
def has_sprite(d): return sprite_src(d) is not None
def sprite_file(d, ex):
    s = sprite_src(d); p = os.path.join(s[0], s[1] + ex + '.png') if s else None
    return p if p and os.path.isfile(p) else None
@lru_cache(maxsize=1024)
def _exs(folder, pre, mtime):
    return tuple(sorted(f[len(pre):-4] for f in os.listdir(folder) if f.startswith(pre) and f.lower().endswith('.png')))
def sprite_exs(d):
    s = sprite_src(d)
    try: return list(_exs(s[0], s[1], os.path.getmtime(s[0]))) if s else []
    except OSError: return []
def _place(s, q):
    try: os.link(s, q); return
    except FileExistsError: return
    except OSError: pass
    tmp = f'{q}.{os.getpid()}.part'; shutil.copy2(s, tmp); os.replace(tmp, q)
def link_sprites(d):
    """キャラ 1 人ぶんの立ち絵を、エンジンが読む場所に並べる。もとからあるフォルダー（印がない）は、そのまま使う。返すもの: 使えるか"""
    dst = os.path.join(TACHIE, d); mark = os.path.join(dst, LINKMARK)
    if os.path.isdir(dst) and not os.path.exists(mark): return True
    s = _src0(d)
    if not s: return os.path.isdir(dst)
    src, pre = s; want = {f[len(pre):]: os.path.join(src, f) for f in os.listdir(src) if f.startswith(pre) and f.lower().endswith('.png')}
    try:
        os.makedirs(dst, exist_ok=True)
        if not os.path.exists(mark):
            with open(mark, 'w', encoding='utf-8') as f: f.write('放課後シアター スタジオが、抽出ツールの素材フォルダー（または、自分の素材のオリジナルキャラ）の立ち絵をここに並べました（同じファイルの別名か、コピーです）。\n消しても、次に使うときに作り直します。\n')
        for n, s in want.items():
            q = os.path.join(dst, n); a = os.stat(s)
            if os.path.exists(q):
                z = os.stat(q)
                if z.st_size == a.st_size and int(z.st_mtime) == int(a.st_mtime): continue
                os.remove(q)                                               # 抽出ツールが新しい絵で上書きした: 並べ直す
            _place(s, q)
        for n in os.listdir(dst):
            if n.lower().endswith('.png') and n not in want: os.remove(os.path.join(dst, n))
    except OSError as e: print('立ち絵を並べられませんでした:', dst, repr(e))
    return os.path.isdir(dst)

# ---------- 顔の位置（rigs.json） ----------
#   顔の位置は、絵ごとに測った値を engine\rigs.json に持っている。抽出ツールで取り出した絵は、ゲームの更新で大きさが変わっていることがあるので、
#   配布版では、測ったときの絵の大きさ（engine\sizes.json）と見くらべて、違っていたら測り直す（測れなければ、大きさの比で直す）。結果は 設定\rigs.json にためる。
SAFE = os.path.isfile(os.path.join(paths.ENGINE, 'sizes.json'))
def png_size(p):
    try:
        with open(p, 'rb') as f: b = f.read(24)
        return list(struct.unpack('>II', b[16:24])) if b[:8] == b'\x89PNG\r\n\x1a\n' else None
    except OSError: return None
@lru_cache(None)
def _json(p, mtime):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except Exception: return {}
def _load(p):
    try: return _json(p, os.path.getmtime(p))
    except OSError: return {}
def ship_rigs(): return _load(os.path.join(paths.ENGINE, 'rigs.json'))    # エンジンに付いている値（読むだけ。ここには書かない）
def sizes(): return _load(os.path.join(paths.ENGINE, 'sizes.json'))
_rigmem = {}; _rlock = threading.RLock()
def local_rig(d):
    """このアプリが測ってためた値（設定\\rigs.json）。絵を描く係がていねいに測り直した値があれば、そちらを使う"""
    r = _load(os.path.join(CONF, 'rigs.json')).get(d); return r if r and not r.get('light') else (_rigmem.get(d) or r)
def save_rig(d, r):
    with _rlock:
        _rigmem[d] = r; q = os.path.join(CONF, 'rigs.json')
        try:
            os.makedirs(CONF, exist_ok=True)
            try:
                with open(q, encoding='utf-8') as f: R = json.load(f)
            except Exception: R = {}
            R[d] = r; tmp = f'{q}.{os.getpid()}.part'
            with open(tmp, 'w', encoding='utf-8') as f: json.dump(R, f, ensure_ascii=False, indent=0)
            for i in range(8):                                             # ほかのプロセス（絵を描く係・書き出し）がちょうど読んでいると、置きかえられないことがある: 少し待って、やり直す
                try: os.replace(tmp, q); break
                except PermissionError:
                    if i == 7: os.remove(tmp); raise
                    time.sleep(.04 * (i + 1))
        except OSError as e: print('顔の位置を保存できませんでした:', repr(e))
def _base_png(d):
    for e in ['00', '01'] + sprite_exs(d)[:1]:
        p = sprite_file(d, e)
        if p: return p
    return None
def _scaled(r, k):
    r = dict(r); r['face'] = [round(r['face'][0] * k), round(r['face'][1] * k)]; r['fs'] = max(1, round(r['fs'] * k)); r['split'] = [round(r['split'][0] * k), round(r['split'][1] * k), r['split'][2]]; return r
def _guess(d, size):
    """測れない絵（目を閉じた表情がない など）: 顔は上のほうの真ん中にあるとして置く（測れた絵のまん中あたりの値）。まばたきはしない"""
    exs = sprite_exs(d) or ['00']; w, h = size; fs = max(1, round(max(h * .05, w * .11)))      # 横に広い絵（ロボットなど）は、大きく出すぎないようにする
    return dict(dir=d, face=[round(w * .49), round(h * .2)], fs=fs, split=[w // 2, round(h * .22), 0.0], shut=exs[0], base=exs[0], closed=' '.join(exs), size=[w, h], ex=exs, guess=True)
SHUTS = ('99', 'Eye_Close_01', 'S2_99', 'Eye_Close_S2_01'); _tl = threading.local(); _dlock = {}
def _rigmod():
    """エンジンの測る道具（rig.py）。絵の読み方だけを、こちらのものに差しかえる（いくつかの絵を同時に測れるよう、読み方はスレッドごとに持つ）"""
    import rig
    if not getattr(rig, '_ba', False): rig.exlist = lambda d: sorted(_tl.use); rig.load = lambda d, ex: _tl.load(ex); rig._ba = True
    return rig
def measure(d, light=False):
    """顔の位置を測る（エンジンの rig.measure を、この絵の場所で動かす）。light=True は、目を開けた絵と閉じた絵の 2 枚だけを読む速い測り方（画面の小さな絵用）"""
    import numpy as np
    rig = _rigmod(); s = sprite_src(d); exs = sprite_exs(d)
    if not s or not exs: raise RuntimeError(f'{d}: 立ち絵がありません')
    folder, pre = s; use = exs; now = png_size(_base_png(d) or ''); cut = None; memo = {}
    if light:
        sh = next((c for c in SHUTS if c in exs), None); p = 'S2_' if sh and 'S2_' in sh else ''
        use = [e for e in (p + '00' if p + '00' in exs else next((e for e in exs if e.startswith(p) and e != sh), None), sh) if e]
        if now and now[1] > 1.2 * now[0]: cut = int(now[1] * .62)         # たてに長い絵は、顔のある上のほうだけを見る（速くなる）
    def load(ex):
        if ex in memo: return memo[ex]
        im = rig.imread(os.path.join(folder, pre + ex + '.png'))[:cut].astype(np.float32); im[..., :3] *= im[..., 3:4] / 255
        if len(memo) < 2: memo[ex] = im                                   # はじめの 2 枚（目を開けた絵・閉じた絵）は、あとでもう一度使う
        return im
    _tl.use, _tl.load = use, load
    try: r = rig.measure(d)
    finally: _tl.use = _tl.load = None
    if now: r['size'] = now
    w, h = r['size']; r['ex'] = exs
    if light: r['light'] = True; r['closed'] = r['shut']
    if not (.028 * h <= r['fs'] <= .12 * h and .04 * h < r['face'][1] < .6 * h and 0 < r['face'][0] < w): raise RuntimeError(f'{d}: 測った値が、顔らしくありません')
    return r
def _known_rig(d, now, full=False):
    """もう分かっている顔の位置（ためてある値 → エンジンに付いている値）。絵の大きさが変わっていたら使わない。なければ None"""
    if d.startswith('oc_'):                                               # オリジナルキャラ: 自分で決めた顔の位置（キャラ.json）
        r = own_rig(d)
        if r: return r
    r = local_rig(d)
    if r and not (full and r.get('light')) and (not now or not r.get('size') or not any(r['size']) or r['size'] == now): return r
    r = ship_rigs().get(d); rec = sizes().get(d) or (r or {}).get('size')
    if r and (not now or not rec or not any(rec) or list(rec) == now): return r
    if r and r.get('manual'): return _scaled(r, now[1] / rec[1])          # 手で決めた値は、測り直さずに、大きさの比で直す
    return None
def rig_icon(d):
    """顔の位置（画面の小さな絵用）。知らない絵は、速い測り方で測ってためる"""
    p = _base_png(d); now = png_size(p) if p else None; r = _known_rig(d, now)
    if r or not now: return r or {}
    with _rlock: lk = _dlock.setdefault(d, threading.Lock())
    with lk:                                                              # 同じ絵を、同時に 2 回は測らない
        r = _known_rig(d, now)
        if r: return r
        try: r = measure(d, light=True)
        except Exception: r = dict(_guess(d, now), light=True)
        r['size'] = now; save_rig(d, r); return r
def rig_for(d, force=False):
    """エンジンの rig.rig のかわり。知らない絵（新しい生徒・大きさが変わった絵）は測ってためる。測れなければ、目安の位置に置く"""
    p = _base_png(d); now = png_size(p) if p else None; r = None if force else _known_rig(d, now, full=True)
    if r: return r
    ship = ship_rigs().get(d); rec = sizes().get(d) or (ship or {}).get('size')
    try: m = measure(d)
    except Exception as e:
        if not now: raise
        m = _scaled(ship, now[1] / rec[1]) if ship and rec and any(rec) else _guess(d, now); print('顔の位置を測れなかったので、目安で置きます:', d, str(e)[:120])
    if now: m['size'] = now
    save_rig(d, m); return m
_checked = set()
def ready_char(who):
    """台本に出るキャラの立ち絵を使えるようにする（エンジンを読み込んだプロセスで、組み立ての前に呼ぶ）"""
    import core, cast
    c = cast.CAST.get(who) or {}; d = c.get('dir')
    if not d or who in _checked: return
    _checked.add(who); link_sprites(d)
    if not SAFE: return
    p = os.path.join(TACHIE, d, '00.png'); p = p if os.path.isfile(p) else _base_png(d); now = png_size(p) if p else None; rec = sizes().get(d)
    if not now or not rec or not any(rec) or list(rec) == now: return
    k = now[1] / rec[1]                                                    # 絵の大きさが変わっている: 手で決めてある値（core.CH と台帳）は、比で直す
    for h in (core.CH.get(who), c):
        if not h: continue
        if 'face' in h: h['face'] = (round(h['face'][0] * k), round(h['face'][1] * k))
        if 'fs' in h: h['fs'] = max(1, round(h['fs'] * k))
        if 'split' in h: h['split'] = (round(h['split'][0] * k), round(h['split'][1] * k), h['split'][2])

# ---------- 字 ----------
def font_file(face):
    for n in FB['sans' if face == 'sans' else 'serif']:
        p = os.path.join(WINFONTS, n)
        if os.path.isfile(p): return p
    return None
@lru_cache(None)
def font(size, wt='Bold', face='sans'):
    import core
    from PIL import ImageFont
    p = core.FONTS.get(face)
    if p and os.path.isfile(p): return _o['font'](size, wt, face)
    s = core.FONTS.get('serif')
    if face == 'koz' and s and os.path.isfile(s):                       # 太い明朝（Adobe の書体）がない PC: Noto の明朝のいちばん太い字で
        f = ImageFont.truetype(s, size)
        try: f.set_variation_by_axes([900])
        except Exception: pass
        return f
    p = font_file(face)
    return ImageFont.truetype(p, size) if p else ImageFont.load_default(size)
def mincho(size):
    """サムネイルの字（太い明朝）。なければ、Windows の明朝"""
    from PIL import ImageFont
    p = os.path.join(WINFONTS, 'NotoSerifJP-VF.ttf')
    if os.path.isfile(p) and not os.environ.get('BA_NOFONT'):
        f = ImageFont.truetype(p, size)
        try: f.set_variation_by_axes([900])
        except Exception: pass
        return f
    p = font_file('serif'); return ImageFont.truetype(p, size) if p else ImageFont.load_default(size)

# ---------- キャラ ----------
#   台帳（cast.py）に載っていない立ち絵（ゲームに新しく来た生徒・別の衣装・NPC）は、ここで自動でキャラにする。
#   名前と衣装は 立ち絵一覧.csv から、表情は絵のファイルから、顔の位置は測って（rig_for）決める。声は、同じ人が台帳にいればその声、いなければ仮の声（「声の設定」で変えられる）。
#   いちど見つけたキャラは 設定\自動キャラ.json に覚えておく（素材がない PC で台本を開いても、「声だけの人」として残る）。キャラの ID は「x_ + 元のフォルダーの英数字」。
AUTOF = os.path.join(CONF, '自動キャラ.json'); ALIAS = {}                # ALIAS: 自動のキャラが、あとで台帳に載ったときの読み替え（自動の ID -> 台帳の ID）
def short_name(full):
    m = re.fullmatch(r'([一-龥々〆ヵヶ]+)([ァ-ヴー]{2,})', full); return m[2] if m else full       # 「早瀬ユウカ」→ ユウカ（会話の名前らんは、下の名前だけ）
def auto_cast(CAST):
    try:
        with open(AUTOF, encoding='utf-8') as f: saved = json.load(f)
    except Exception: saved = {}
    for k in [k for k, c in CAST.items() if c.get('auto') or c.get('own')]: del CAST[k]      # オリジナルキャラも外しておく（名前を変えて作ったキャラが、もとのキャラの場所を取ってしまわないように。あとで own_cast が足し直す）
    known = {}
    for k, c in CAST.items():
        d = (c.get('_d') or c).get('dir')
        if d: known.setdefault(rawname(d), k)
    rows = tachie_rows(); byname = {}; new = {}
    for f, ch, co, og in rows:                                           # 台帳にいる人: 同じ人の別の衣装に、名前・所属・声を引きつぐ
        k = known.get(rawname(og))
        if k and (ch not in byname or co == '通常'): byname[ch] = k
    pool = sorted({tuple(ORIG.get(k, c['voice'])[:2]) for k, c in CAST.items() if (c.get('_d') or c).get('dir')}) or [('四国めたん', 'ノーマル')]
    for f, ch, co, og in rows:
        raw = rawname(og); key = 'x_' + raw
        if raw in known or key in CAST or not re.fullmatch(r'[a-z0-9_]{1,40}', raw): continue
        if not os.path.isdir(os.path.join(ASSETS, '立ち絵', f)) and not os.path.isdir(os.path.join(TACHIE, og)): continue
        h = CAST.get(byname.get(ch)); e = saved.get(key) or {}; tag = '' if co == '通常' else co
        if h: v = list(ORIG.get(byname[ch], h['voice']))
        else: a = pool[zlib.crc32(ch.encode('utf-8')) % len(pool)]; v = e.get('voice') or [a[0], a[1], 1.1, 0.0, 1.1]      # 仮の声: 名前から決める（同じ人は、いつも同じ声）
        new[key] = dict(dir=og, name=h['name'] if h else short_name(ch), sub=h.get('sub', '') if h else '', voice=v, full=ch + (f'（{tag}）' if tag else ''), tag=tag, twin=byname.get(ch) or '')
    ALIAS.clear()
    for key, e in saved.items():
        raw = rawname(e.get('dir') or '')
        if raw in known: ALIAS[key] = known[raw]                          # あとから台帳に載った: 台本の中の古い ID は、台帳の ID に読み替える
        elif key not in new and key not in CAST and e.get('name') and e.get('voice'): new[key] = dict(e)       # いまは絵がない: 覚えていた中身のまま残す（声だけの人になる）
    for key, e in sorted(new.items(), key=lambda a: (a[1].get('full') or a[1]['name'], a[0])):
        h = CAST.get(e.get('twin')); exs = sprite_exs(e['dir']); n = next((x for x in ('00', '01') if x in exs), exs[0] if exs else e.get('n') or '00')
        c = dict(dir=e['dir'], name=e['name'], sub=e.get('sub', ''), voice=tuple(e['voice']), ex=dict(n=n), auto=True, full=e.get('full') or e['name'], tag=e.get('tag', ''))
        if h and h.get('words'): c['words'] = h['words']
        e['n'] = n; CAST[key] = c
    keep = {k: dict(dir=e['dir'], name=e['name'], sub=e.get('sub', ''), voice=list(e['voice']), full=e.get('full', ''), tag=e.get('tag', ''), twin=e.get('twin', ''), n=e.get('n', '00')) for k, e in new.items()}
    keep.update({k: e for k, e in saved.items() if k in ALIAS})
    if keep != saved:
        try:
            os.makedirs(CONF, exist_ok=True); tmp = f'{AUTOF}.{os.getpid()}.part'
            with open(tmp, 'w', encoding='utf-8') as f: json.dump(keep, f, ensure_ascii=False, indent=0)
            os.replace(tmp, AUTOF)
        except OSError as e: print('自動キャラを保存できませんでした:', repr(e))
# ---------- オリジナルキャラ（自分で用意した立ち絵のキャラ） ----------
#   置き場: 自分の素材\キャラ\<フォルダー>\ に、キャラ.json（ID・名前・所属・顔の位置・声・メモ）と、表情ごとの絵（00.png = ふつう、smile.png = ほほえみ …）。
#   作る・直す・消すのは ownchar.py（画面の「オリジナルキャラ」の窓から）。ここは読むだけ。ID は「oc_ + 英数字」。
OCDIR = os.path.join(OWN, 'キャラ'); OCINFO = 'キャラ.json'; _oc = None
def own_chars(fresh=False):
    """{ID: 中身}。中身 = キャラ.json の項目 ＋ folder（置き場）＋ exs（ある絵の名前）"""
    global _oc
    if _oc is not None and not fresh: return _oc
    out = {}
    for f in sorted(os.listdir(OCDIR)) if os.path.isdir(OCDIR) else []:
        d = os.path.join(OCDIR, f); p = os.path.join(d, OCINFO)
        if f.startswith('_') or not os.path.isfile(p): continue
        try:
            with open(p, encoding='utf-8') as g: e = json.load(g)
        except Exception as x: print('オリジナルキャラを読めませんでした:', f, repr(x)); continue
        k = e.get('id') if isinstance(e, dict) else None
        if not isinstance(k, str) or not re.fullmatch(r'oc_[a-z0-9]{4,16}', k) or k in out or not str(e.get('name') or '').strip(): continue
        e['folder'] = d; e['exs'] = sorted(x[:-4] for x in os.listdir(d) if x.lower().endswith('.png') and re.fullmatch(r'[A-Za-z0-9_]{1,24}', x[:-4])); e['mtime'] = int(os.path.getmtime(p)); out[k] = e
    _oc = out; return out
def own_rig(d):
    """オリジナルキャラの顔の位置（キャラ.json の face = 絵の中の割合、fs = 顔の大きさ（絵の高さに対する割合））。まばたきはしない"""
    e = own_chars().get(d)
    if not e or not e['exs']: return None
    base = '00' if '00' in e['exs'] else e['exs'][0]; size = png_size(os.path.join(e['folder'], base + '.png'))
    if not size: return None
    w, h = size
    try: f = [min(1.0, max(0.0, float(x))) for x in (e.get('face') or [.5, .2])[:2]]; fs = min(.5, max(.01, float(e.get('fs') or .06)))
    except Exception: f = [.5, .2]; fs = .06
    fx, fy = round(f[0] * w), round(f[1] * h)
    return dict(dir=d, face=[fx, fy], fs=max(2, round(fs * h)), split=[fx, round(fy + .02 * h), 0.0], shut=base, base=base, closed=' '.join(e['exs']), size=[w, h], ex=e['exs'], manual=True)
def own_cast(CAST):
    """オリジナルキャラを、台帳に足す（絵がまだないキャラは「声だけの人」）"""
    for k in [k for k, c in CAST.items() if c.get('own')]: del CAST[k]
    pool = sorted({tuple(ORIG.get(k, c['voice'])[:2]) for k, c in CAST.items() if (c.get('_d') or c).get('dir')}) or [('四国めたん', 'ノーマル')]
    for k, e in own_chars(True).items():
        if k in CAST: continue
        if e.get('srcdir'):                                               # ゲームのキャラ（モブなど）の名前を変えて作ったキャラ: 絵・表情・顔の位置は、もとのキャラのものをそのまま使う（もとのキャラは、台帳に残る）
            sd = str(e['srcdir']); same = lambda x: (x.get('_d') or x).get('dir') == sd and not x.get('own'); sk = e.get('src')
            if sk not in CAST or not same(CAST[sk]): sk = next((x for x, y in CAST.items() if same(y)), None)
            s = CAST.get(sk) or {}; v = e.get('voice'); name = str(e['name']).strip()
            c = {x: y for x, y in s.items() if x not in ('auto', '_d', 'off', 'nopic', 'doodle', 'twin')}
            c.update(dir=sd, name=name[:12], sub=str(e.get('sub') or '').strip()[:24], own=True, full=name[:30], tag='', memo=str(e.get('memo') or '').strip()[:200], ver=e['mtime'], link=str((s.get('full') or s.get('name')) if s else e.get('srcname') or '')[:40] or 'もとのキャラ',
                     voice=tuple(v) if isinstance(v, list) and len(v) == 5 else tuple(ORIG.get(sk, s['voice'])) if s else (pool[0][0], pool[0][1], 1.1, 0.0, 1.1), autoex=bool(s.get('auto')) if s else True)
            c['ex'] = dict(c['ex']) if isinstance(c.get('ex'), dict) and c['ex'] else dict(n='00')
            CAST[k] = c; continue
        exs = e['exs']; n = '00' if '00' in exs else exs[0] if exs else '00'; a = pool[zlib.crc32(k.encode('utf-8')) % len(pool)]; v = e.get('voice')
        c = dict(name=str(e['name']).strip()[:12], sub=str(e.get('sub') or '').strip()[:24], voice=tuple(v) if isinstance(v, list) and len(v) == 5 else (a[0], a[1], 1.1, 0.0, 1.1), ex=dict({x: x for x in exs if x != n}, n=n) if exs else {},
                 own=True, full=str(e['name']).strip()[:30], tag='', memo=str(e.get('memo') or '').strip()[:200], ver=e['mtime'])
        if exs: c['dir'] = k
        else: c['off'] = True
        CAST[k] = c
def alias_rows(P):
    """台本の中の、読み替えのいるキャラの ID を直す"""
    if not ALIAS: return P
    for r in P.get('rows') or []:
        w = r.get('who')
        if isinstance(w, str) and w in ALIAS: r['who'] = ALIAS[w]
        elif isinstance(w, list): r['who'] = [ALIAS.get(x, x) if isinstance(x, str) else x for x in w]
    return P
def fix_cast(CAST):
    """台帳にない立ち絵をキャラに足して、立ち絵がないキャラは「声だけの人」にする（名前と声は使える）。素材の場所が変わったあとに、もう一度呼んでもよい"""
    try: auto_cast(CAST)
    except Exception as e: print('台帳にないキャラを足せませんでした:', repr(e))
    try: own_cast(CAST)
    except Exception as e: print('オリジナルキャラを足せませんでした:', repr(e))
    doodle = os.path.isfile(os.path.join(paths.ENGINE, 'sensei.png'))
    for c in CAST.values():
        if '_d' not in c: c['_d'] = dict(dir=c.get('dir'), off=c.get('off'), doodle=c.get('doodle'))      # 台帳に書いてあった、もとの値
        o = c['_d']; pic = bool(o['dir'] and has_sprite(o['dir'])) or bool(o['doodle'] and doodle)
        for k in ('dir', 'doodle', 'off', 'nopic'): c.pop(k, None)
        if o['dir'] and pic: c['dir'] = o['dir']
        if o['doodle'] and pic: c['doodle'] = True
        if o['off']: c['off'] = o['off']
        if (o['dir'] or o['doodle']) and not pic: c['off'] = True; c['nopic'] = True
    return CAST

# ---------- 声 ----------
ORIG = {}                                                                # 台帳（cast.py）に書いてある、もとの声
def apply_voice(CAST, who, vmap):
    """「声の設定」でそのキャラに別の声をえらんでいたら、台帳の声をそれに差しかえる（えらんでいなければ、もとの声に戻す）"""
    base = ORIG.setdefault(who, CAST[who]['voice']); o = vmap.get(who) or {}; eng = o.get('eng')
    if eng in voices.ENG and o.get('name'):
        same = eng == 'voicevox'
        try: sp = float(o.get('speed') or (base[2] if same else 1.0))
        except Exception: sp = 1.0
        CAST[who]['voice'] = (voices.join(eng, o['name']), o.get('style') or '', min(2.0, max(.5, sp)), base[3] if same else 0.0, base[4] if same else 1.0)
    else: CAST[who]['voice'] = base
    return CAST[who]['voice']
def est(text, speed=1.0):
    """声なしのセリフを出しておく秒数（読む速さの目安）"""
    return round(max(1.0, len(re.sub(r'[\s「」『』（）()…、。！？!?―ー♪☆]', '', text)) * .17 / max(.5, speed) + .6), 2)
def synth(mod):
    """足りない声を作る（エンジンの core.synth のかわり）。声のソフトごとにまとめて作る"""
    import core
    tl = mod.tl; os.makedirs(os.path.join(core.CACHE, 'voice'), exist_ok=True); todo = {}
    for L in tl.lines:
        if L.get('mute') or L.get('vfile'): continue
        p = tl.vpath(L)
        if os.path.exists(p) or any(it['path'] == p for its in todo.values() for it in its): continue
        name, style, speed, pitch, inton = tl.vparam(L); eng, nm = voices.split(name)
        todo.setdefault(eng, []).append(dict(L=L, path=p, name=nm, style=style, speed=speed, pitch=pitch, inton=inton, text=tl.reading(L), pause=L.get('pause', .7)))
    def done(it, kana): print(f"{it['L']['who']:7s} {it['name']}({it['style']}) {tl.vlen(it['L']):4.1f}s | {it['text'][:30]} | {kana[:100]}", flush=True)
    for eng, items in todo.items(): voices.synth(eng, items, core.SR, done, conf())
def credits(S, P):
    """動画の最後に出すクレジット。声のソフトごとに「ソフト:声の名前」、曲、ファン動画の断り書き"""
    import kit
    vl = []
    for L in S.tl.lines:
        if L.get('mute') or L.get('vfile'): continue
        eng, nm = voices.split(S.tl.V[L['who']][0]); lab = f"{voices.ENG[eng]['label']}:{nm}"
        if lab not in vl: vl.append(lab)
    for x in (P.get('vcredit') or '').replace('／', '/').split('/'):       # 自分で割り当てた音声ファイルのぶん（「声の設定」に書いた文）
        if x.strip() and x.strip() not in vl: vl.append(x.strip()[:40])
    per = kit.LAY['cred'][1]; rows = [' / '.join(vl[i:i + per]) for i in range(0, len(vl), per)]; game = []; mine = []
    for b in S.bgms:
        n = b[len(MY):] if b.startswith(MY) else re.sub(r'^Theme_\d+_', '', b); (mine if b.startswith(MY) else game).append(n) if n not in game + mine else None
    if game: rows.append('♪ ' + ' / '.join(game) + '（ブルーアーカイブ）')
    if mine: rows.append('♪ ' + ' / '.join(mine))
    if P.get('fan', True): rows.append('ブルーアーカイブ 非公式ファン動画')
    return '\n'.join(rows) or ' '

# ---------- 差しかえ ----------
_done = False
def install():
    """エンジン（core / kit）を読み込んだプロセスで、1 回だけ呼ぶ（proj.build が呼ぶ）"""
    global _done
    if _done: return
    _done = True
    import core, kit, cast, rig, numpy as np
    mods = [m for m in (core, kit, rig, sys.modules.get('art')) if m is not None]
    def swap(name, new):
        old = getattr(core, name)
        for m in mods:
            if getattr(m, name, None) is old: setattr(m, name, new)
        _o[name] = old
    for m in mods:
        if hasattr(m, 'ASSETS'): m.ASSETS = ASSETS
        if hasattr(m, 'TACHIE'): m.TACHIE = TACHIE
    if os.environ.get('BA_NOFONT'): core.FONTS = {}
    fix_cast(cast.CAST)
    for k, c in cast.CAST.items(): ORIG.setdefault(k, c['voice'])
    swap('bgsrc', bgsrc); swap('music', music); swap('se_index', se_index); swap('font', font); swap('synth', synth)
    vparam0, vpath0 = core.TL.vparam, core.TL.vpath                      # 行に割り当てた音声ファイル（vfile）は、そのファイルを声として使う
    core.TL.vparam = lambda s, L: ('file:' + L['who'], '', 1.0, 0.0, 1.0) if L.get('vfile') else vparam0(s, L)
    core.TL.vpath = lambda s, L: L['vfile'] if L.get('vfile') else vpath0(s, L)
    rig.rig = rig_for                                                    # 顔の位置: エンジンの rigs.json は読むだけにして、新しく測った値は 設定\rigs.json にためる
