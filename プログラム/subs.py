# 字幕（画面の下に出る会話の枠）の見た目: 字体・形・色・大きさ。台本の「sub」に入れる。
#   何も決めていない台本は、エンジンのまま（ブルアカ風の枠）で、前とまったく同じ絵になる。
#   エンジン（core.py / kit.py）は書きかえない。読み込んだあとで、会話枠を描く関数・下の暗がり・字体を取る関数だけを差しかえる（install）。
#   字体は、この PC に入っているもの（Windows の字体・自分で入れた字体・「自分の素材\字体」に置いたファイル）を使う。字体のファイルは、アプリには入れていない。
#   AI（Gemini）に見た目を提案してもらうときの注文の文と、返事の読み取りも、ここにある（ai_prompt / ai_parse）。
import os, sys, re, json, threading
from functools import lru_cache
import paths

SHAPES = dict(ba='ブルアカ風', box='角の丸い箱', band='帯', plain='文字だけ')
WTS = ('', 'Regular', 'Medium', 'Bold', 'Black')
DEF = dict(shape='ba', font='', wt='', size=100, color=[255, 255, 255], name=[255, 255, 255], edge=[10, 18, 40], stroke=2, shadow=0, fill=[13, 21, 44], op=88, line=[201, 228, 255], align='l', tag=False, all=False)
PRESET = dict(ba={}, box=dict(fill=[16, 22, 40], op=84, line=[120, 205, 255], stroke=0, tag=True), band=dict(fill=[0, 0, 0], op=64, line=[255, 255, 255], stroke=0),
              plain=dict(stroke=5, edge=[14, 22, 48], shadow=4, align='c', op=60))      # 形をえらんだときの、はじめの値
COLS = ('color', 'name', 'edge', 'fill', 'line'); WHITE = (255, 255, 255); DARK = (22, 26, 40)

# ---------- 見た目の指定を、決まった形に直す ----------
def _col(v, d):
    if isinstance(v, str):
        m = re.fullmatch(r'\s*#?([0-9a-fA-F]{6})\s*', v)
        return [int(m[1][i:i + 2], 16) for i in (0, 2, 4)] if m else list(d)
    try: c = [min(255, max(0, int(round(float(x))))) for x in v]
    except Exception: return list(d)
    return c[:3] if len(c) >= 3 else list(d)
def _num(v, d, a, b):
    try: return int(min(b, max(a, round(float(v)))))
    except Exception: return d
FONTID = re.compile(r'[^\\/:*?"<>|#]{1,120}\.(ttf|ttc|otf)#\d{1,2}', re.I)
def clean(d):
    """見た目の指定を、決まった形に直す（知らない項目は捨て、数は範囲におさめる）。標準と同じなら {}"""
    if not isinstance(d, dict) or not d: return {}
    shape = d.get('shape') if d.get('shape') in SHAPES else 'ba'; base = dict(DEF, **PRESET[shape]); o = dict(shape=shape)
    f = d.get('font'); o['font'] = f if isinstance(f, str) and (f in ('', 'serif') or FONTID.fullmatch(f)) else base['font']
    o['wt'] = d.get('wt') if d.get('wt') in WTS else base['wt']; o['size'] = _num(d.get('size'), base['size'], 70, 140)
    for k in COLS: o[k] = _col(d[k], base[k]) if k in d else list(base[k])
    o['stroke'] = _num(d.get('stroke'), base['stroke'], 0, 8); o['shadow'] = _num(d.get('shadow'), base['shadow'], 0, 8); o['op'] = _num(d.get('op'), base['op'], 0, 100)
    o['align'] = d.get('align') if d.get('align') in ('l', 'c') else base['align']; o['tag'] = bool(d.get('tag', base['tag'])); o['all'] = bool(d.get('all', base['all']))
    return {} if o == DEF else o
def _lum(c): return .299 * c[0] + .587 * c[1] + .114 * c[2]
def mix(a, b, t): return tuple(int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3))
def ink(c): return DARK if _lum(c) > 150 else WHITE                       # その色の上にのせて読める字の色
def legible(o):
    """読みにくい組み合わせを直す（AI の案に使う）: 字の色と、その下の色の差をつける"""
    if not o: return o
    o = dict(o)
    if o['shape'] in ('box', 'band') and o['op'] >= 50:
        for k in ('color', 'name'):
            if abs(_lum(o[k]) - _lum(o['fill'])) < 95 and not (k == 'name' and o['tag']): o[k] = list(ink(o['fill']))
        if o['stroke'] and abs(_lum(o['edge']) - _lum(o['color'])) < 60: o['stroke'] = 0
    else:
        if o['shape'] == 'plain': o['stroke'] = max(o['stroke'], 4)
        elif o['stroke'] < 2 and (o['op'] < 60 or abs(_lum(o['color']) - _lum(o['fill'])) < 95): o['stroke'] = 2
        if abs(_lum(o['color']) - _lum(o['edge'])) < 95: o['edge'] = list(ink(o['color']))
    return {} if o == DEF else o

# ---------- 字体 ----------
WINFONTS = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')
def own_fonts(): return os.path.join(paths.OWN, '字体')                  # 自分で足す字体の置き場（.ttf / .otf / .ttc）
def font_dirs(): return [own_fonts(), os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Windows', 'Fonts'), WINFONTS]
def font_path(fid):
    """字体の ID（ファイルの名前#番号）→ (ファイルの場所, 番号)。この PC にないときは None"""
    m = re.fullmatch(r'(.+)#(\d+)', fid or '')
    if not m: return None
    for d in font_dirs():
        p = os.path.join(d, m[1])
        if os.path.isfile(p): return p, int(m[2])
    return None
JA = {'Yu Gothic': '游ゴシック', 'Yu Mincho': '游明朝', 'Meiryo': 'メイリオ', 'MS Gothic': 'ＭＳ ゴシック', 'MS Mincho': 'ＭＳ 明朝', 'BIZ UDGothic': 'BIZ UDゴシック', 'BIZ UDMincho': 'BIZ UD明朝',
      'Kozuka Gothic Pr6N': '小塚ゴシック Pr6N', 'Kozuka Mincho Pr6N': '小塚明朝 Pr6N', 'Kozuka Gothic Pro': '小塚ゴシック Pro', 'Kozuka Mincho Pro': '小塚明朝 Pro', 'HGMaruGothicMPRO': 'HG丸ゴシックM-PRO', 'HGSoeiKakupoptai': 'HG創英角ポップ体',
      'HGSoeiKakugothicUB': 'HG創英角ゴシックUB', 'HGGothicE': 'HGゴシックE', 'HGMinchoE': 'HG明朝E', 'HGKyokashotai': 'HG教科書体', 'HGGyoshotai': 'HG行書体', 'HGSeikaishotaiPRO': 'HG正楷書体-PRO', 'UD Digi Kyokasho N': 'UD デジタル 教科書体'}
STY = {'regular': '', 'r': '', 'bold': ' 太字', 'b': ' 太字', 'light': ' 細字', 'l': ' 細字', 'medium': ' 中太', 'm': ' 中太', 'heavy': ' 極太', 'h': ' 極太', 'black': ' 極太', 'demibold': ' やや太', 'semibold': ' やや太', 'db': ' やや太',
       'extralight': ' 極細', 'el': ' 極細', 'thin': ' 極細', 'extrabold': ' 特太', 'eb': ' 特太'}
SKIP = re.compile(r' UI\b|MS P|MS UI|UDP|Kyokasho N[PK]|Segoe|Symbol|Emoji|Icons|Math|^Adobe (Fan|Fangsong|Gothic|Heiti|Kaiti|Ming|Myungjo|Song)|Malgun|JhengHei|YaHei|SimSun|SimHei|MingLiU|DengXian|FangSong|KaiTi|Batang|Gulim|Dotum|Gungsuh|Noto (Sans|Serif) (SC|TC|HK|KR)|Source Han (Sans|Serif) (SC|TC|HC|K)|PMingLiU|DFKai', re.I)      # 画面用の字体・記号の字体・中国語や韓国語用の字体（かなと漢字は入っているが、日本語の字形ではない）
def _label(fam, sty):
    """字体の名前と太さを、一覧に出す名前に直す（「Yu Gothic Light」「UD Digi Kyokasho N-B」「Kozuka Gothic Pr6N B」のように、名前に太さが入っているものもある）"""
    plain = sty.lower() in ('regular', 'bold', 'normal', '')
    m = re.search(r'[- ](R|B|M|L|H|DB|EL|EB|Light|Medium|Demibold|Semibold|Bold|Heavy|Black|ExtraLight|Thin|ExtraBold)$', fam, re.I)
    if m and plain: fam, sty = fam[:m.start()], m[1]
    return JA.get(fam, fam) + STY.get(sty.lower().replace(' ', ''), ' ' + sty)
def _faces(p):
    """字体のファイルの中身: [番号, 名前, 太さ, 日本語が書けるか]"""
    from PIL import Image, ImageDraw, ImageFont
    def pic(f, ch): im = Image.new('L', (36, 36)); ImageDraw.Draw(im).text((4, 2), ch, font=f, fill=255); return im.tobytes()
    out = []
    for i in range(12 if p.lower().endswith('.ttc') else 1):
        try: f = ImageFont.truetype(p, 24, index=i)
        except Exception: break
        try: fam, sty = f.getname(); nd = pic(f, '\uffff'); jp = all(pic(f, c) != nd for c in 'あ永')
        except Exception: continue
        out.append([i, fam or '', sty or '', bool(jp)])
    return out
_FL = dict(v=None); _FLOCK = threading.Lock()
def _std(face):
    try:
        import compat
        p = os.path.join(WINFONTS, 'NotoSansJP-VF.ttf' if face == 'sans' else 'NotoSerifJP-VF.ttf')
        if os.path.isfile(p) and not os.environ.get('BA_NOFONT'): return 'Noto Sans JP' if face == 'sans' else 'Noto Serif JP'
        q = compat.font_file(face); return os.path.splitext(os.path.basename(q))[0] if q else ''
    except Exception: return ''
def fonts(fresh=False):
    """この PC で使える日本語の字体: [dict(id, label, own, wt)]。先頭の 2 つは、アプリの標準（ゴシック・明朝）"""
    with _FLOCK:
        if _FL['v'] is not None and not fresh: return _FL['v']
        cf = os.path.join(paths.CACHE, '字体一覧.json'); memo = {}
        try: memo = json.load(open(cf, encoding='utf-8'))
        except Exception: pass
        new = {}; seen = set(); files = set(); out = []
        for di, d in enumerate(font_dirs()):
            if not os.path.isdir(d): continue
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f); lo = f.lower()
                if not lo.endswith(('.ttf', '.ttc', '.otf')) or lo in files or lo in ('notosansjp-vf.ttf', 'notoserifjp-vf.ttf'): continue
                try: st = os.stat(p)
                except OSError: continue
                m = memo.get(p); fs = m[2] if m and m[0] == st.st_size and m[1] == int(st.st_mtime) else _faces(p); new[p] = [st.st_size, int(st.st_mtime), fs]; files.add(lo)
                for i, fam, sty, jp in fs:
                    if not jp or not fam or SKIP.search(fam) or 'italic' in sty.lower() or 'oblique' in sty.lower(): continue
                    lab = _label(fam, sty)
                    if lab in seen: continue
                    seen.add(lab); out.append(dict(id=f'{f}#{i}', label=lab, own=di == 0))
        if new != memo:
            try:
                os.makedirs(paths.CACHE, exist_ok=True)
                with open(cf + '.part', 'w', encoding='utf-8') as g: json.dump(new, g, ensure_ascii=False)
                os.replace(cf + '.part', cf)
            except OSError: pass
        out.sort(key=lambda x: (not x['own'], not re.match(r'[^\x00-\x7f]|BIZ|UD ', x['label']), x['label']))
        a, b = _std('sans'), _std('serif')
        _FL['v'] = [dict(id='', label='標準のゴシック' + (f'（{a}）' if a else ''), wt=True), dict(id='serif', label='標準の明朝' + (f'（{b}）' if b else ''), wt=True)] + out
        return _FL['v']
def font_label(fid):
    return next((x['label'] for x in fonts() if x['id'] == fid), (fid or '').split('#')[0])

# ---------- 描く（エンジンを読み込んだプロセスで） ----------
CUR = {}; _o = {}; _lay0 = {}
def install():
    """エンジンを読み込んだプロセスで、1 回だけ（compat.install のあと。apply が呼ぶ）"""
    if _o: return
    import core, kit
    mods = [m for m in (core, kit, sys.modules.get('rig'), sys.modules.get('art')) if m is not None]
    for name, new in (('font', font), ('dialog', dialog), ('_panel', panel)):
        old = getattr(core, name); _o[name] = old
        for m in mods:
            if getattr(m, name, None) is old: setattr(m, name, new)
    _lay0.update(kit.LAY['dlg'])
def _clear():
    """字の絵のためおき（字体が変わると、前の字体の絵が残るので）を捨てる"""
    import core, kit
    for m, names in ((core, ('text',)), (kit, ('label', 'card', 'newsbar', 'stamp')), (sys.modules.get('art'), ('bubble', 'vtext', 'brush', 'crepe_card', 'menu_board', 'omurice_card', 'detonator_card'))):
        for n in names:
            f = getattr(m, n, None) if m else None
            if hasattr(f, 'cache_clear'): f.cache_clear()
    _plate.cache_clear(); _band.cache_clear(); _mkpanel.cache_clear()
def apply(sub):
    """台本の見た目を、これから描く絵に効かせる（proj.build が呼ぶ）。返すもの: 気づいたこと（文字列の並び）"""
    global CUR
    import kit
    install(); s = clean(sub); warns = []
    if s and s['font'] not in ('', 'serif') and not font_path(s['font']):
        warns.append(f"字幕の字体「{s['font'].split('#')[0]}」が、この PC に見つかりません。標準の字体で描きます"); s = clean(dict(s, font=''))
    if s != CUR: CUR = s; _clear()
    kit.LAY['dlg'] = dict(_lay0, chars=geo(s, kit.Y0)['chars']) if s else dict(_lay0)
    return warns
def cap(wide):
    """いまの見た目で、読みやすく出せるセリフの長さ（文字ぶん）"""
    import kit
    return (geo(CUR, kit.Y0)['chars'] if CUR else _lay0.get('chars', 27 if wide else 17)) * (2 if wide else 3)

@lru_cache(maxsize=256)
def _ffont(fid, size):
    from PIL import ImageFont
    r = font_path(fid)
    try: return ImageFont.truetype(r[0], size, index=r[1]) if r else None
    except Exception: return None
def font(size, wt='Bold', face='sans'):
    """core.font のかわり。face が「f:<字体の ID>」なら、その字体。「ほかの文字も同じ字体に」のときは、標準のゴシックのかわりに字幕の字体を返す"""
    f0 = _o['font']
    if face.startswith('f:'): return _ffont(face[2:], size) or f0(size, wt, 'sans')
    if face == 'sans' and CUR.get('all') and CUR.get('font'):
        if CUR['font'] != 'serif': return _ffont(CUR['font'], size) or f0(size, wt, face)
        try: return f0(size, wt, 'serif')
        except Exception: return f0(size, 'Bold', 'serif')
    return f0(size, wt, face)
def _face(s): return 'serif' if s['font'] == 'serif' else ('f:' + s['font'] if s['font'] else 'sans')
def _T(s, txt, size, color, wt, stroke=0, scolor=(0, 0, 0), shadow=0, lh=1.4):
    """字の絵と、そのまわりの余白の幅"""
    import core
    return core.text(txt, int(size), tuple(color), s['wt'] or wt, _face(s), stroke=int(stroke), scolor=tuple(scolor), shadow=int(shadow), lh=lh), int(stroke) + int(shadow) * 3 + 8

def geo(s, y0, k2=1.0):
    """いまの見た目での、字の大きさ・1 行の文字数・枠の位置。k2 = 長いセリフをおさめるための縮め（セリフの字だけ）"""
    import core
    W, H = core.W, core.H; wide = W > H; L = _lay0; shape = s['shape']; maxl = 2 if wide else 3; kb = s['size'] / 100; tagged = bool(s['tag']) and shape in ('box', 'band'); g = {}
    while True:                                                            # 大きすぎて画面からはみ出すときは、おさまるまで小さくする
        bs = max(18, round(47 * kb * k2)); ns = round(56 * (.4 + .6 * kb)); ss = round(34 * (.4 + .6 * kb)); bodyh = (1.5 * (maxl - 1) + 1.05) * round(47 * kb)
        if shape in ('box', 'band'):
            ph = ns + 26; head = (ph * .4 + 16) if tagged else (20 + ns * 1.28 + 8); bh = round(head + bodyh + 24)
            bot = (H if shape == 'band' else H - 30) if wide else y0 + 334; ok = bh <= bot - (y0 - (20 if tagged else 44)); g = dict(ph=ph, bh=bh, bot=bot, top=bot - bh + head)
        elif shape == 'plain': top = y0 + 8 + ns * 1.32 + 6; ok = top + bodyh <= ((H - 14) if wide else y0 + 372); g = dict(top=top)
        else: top = y0 + 114; ok = top + bodyh <= ((H - 14) if wide else y0 + 372); g = dict(top=top)
        if ok or kb <= .7: break
        kb -= .02
    if shape == 'box' and not wide: bx0, bx1, tx, tw = 36, W - 36, 76, 846
    elif shape == 'box': tx = L['x']; tw = L['chars'] * 47; bx0, bx1 = tx - 46, tx + tw + 46
    else: tx = L['x']; tw = L['chars'] * 47; bx0, bx1 = 0, W
    g.update(bs=bs, ns=ns, ss=ss, tx=tx, tw=tw, bx0=bx0, bx1=bx1, chars=max(6, int(tw / bs + .02)), maxl=maxl, tagged=tagged)
    return g
def fit(s, body, y0):
    """セリフを折り返す。決まった行数におさまらない長いセリフは、おさまるまで字を小さくする"""
    import core
    k2 = 1.0
    while True:
        g = geo(s, y0, k2); b = core.wrap(body, g['chars'])
        if b.count('\n') < g['maxl'] or k2 < .62: return g, b
        k2 *= .93

@lru_cache(maxsize=32)
def _mkpanel(y0, a, rgb):
    import core, numpy as np
    W, H = core.W, core.H; y = np.arange(H, dtype=np.float32)[:, None]; al = np.clip((y - (y0 - 110)) / 130, 0, 1) ** 1.3 * a
    p = np.zeros((H, W, 4), np.float32); p[..., 0], p[..., 1], p[..., 2] = rgb[2], rgb[1], rgb[0]; p[..., 3] = 255; p *= al[..., None]
    return p.astype(np.uint8)[y0 - 110:]
def panel(y0, a=.88, rgb=(13, 21, 44)):
    """core._panel のかわり: 画面の下の暗がり。セリフの合間にも出る（kit.py）ので、見た目に合わせた色と濃さにする"""
    s = CUR
    if not s: return _o['_panel'](y0, a, rgb)
    import core
    wide = core.W > core.H
    if s['shape'] in ('ba', 'plain'): a2 = s['op'] / 100; c = tuple(s['fill'])
    else: a2 = .5 if wide else .88; c = (13, 21, 44)                     # 箱・帯: 枠の下に、うすい暗がりをしいておく
    if not wide: a2 = max(a2, .6)                                        # 縦型は、顔を下げた立ち絵の体を見せないように、濃さを保つ
    return _mkpanel(y0, round(a2 * a / .88, 3), c)
@lru_cache(maxsize=32)
def _plate(w, h, r, fill, edge, ew):
    import core
    from PIL import Image, ImageDraw
    q = 2; im = Image.new('RGBA', (w * q, h * q)); d = ImageDraw.Draw(im)
    if ew: d.rounded_rectangle([q, q, w * q - q - 1, h * q - q - 1], r * q, fill=fill, outline=edge, width=ew * q)
    else: d.rounded_rectangle([q, q, w * q - q - 1, h * q - q - 1], r * q, fill=fill)
    return core.from_pil(im.resize((w, h), Image.LANCZOS))
@lru_cache(maxsize=16)
def _band(w, h, fill, edge):
    import core
    from PIL import Image, ImageDraw
    im = Image.new('RGBA', (w, h), fill); ImageDraw.Draw(im).rectangle([0, 0, w, 3], fill=edge); return core.from_pil(im)
def _lenof(s, size, wt, txt): return font(int(size), s['wt'] or wt, _face(s)).getlength(txt)

def dialog(dst, name, sub, body, tt=None, alpha=1.0, y0=1262, ncol=(255, 255, 255), bcol=(255, 255, 255), cps=30, chars=17, x=78, lw=930):
    """core.dialog のかわり。見た目を決めていない台本では、エンジンの会話枠をそのまま呼ぶ"""
    s = CUR
    if not s: return _o['dialog'](dst, name, sub, body, tt, alpha, y0, ncol, bcol, cps, chars, x, lw)
    if alpha <= .003: return
    import core, numpy as np
    paste = core.paste; shape = s['shape']; g, b = fit(s, body, y0); bs, ns, ss, tx, tw = g['bs'], g['ns'], g['ss'], g['tx'], g['tw']
    st = s['stroke']; ec = tuple(s['edge']); sh = s['shadow']; nst = st + 1 if st else 0; c0, n0, l0 = tuple(s['color']), tuple(s['name']), tuple(s['line'])
    nc = n0 if tuple(ncol) == WHITE else tuple(ncol) if n0 == WHITE else mix(n0, l0, .6)                 # 先生の名前など、エンジンが色を変えてくる名前
    bc = c0 if tuple(bcol) == WHITE else tuple(bcol) if c0 == WHITE else mix(c0, l0, .35)                # 心の声
    sc = (120, 205, 255) if l0 == tuple(DEF['line']) and n0 == WHITE else mix(n0, l0, .7)                # 所属の小さい字
    paste(dst, panel(y0), 0, y0 - 110, alpha)
    def put_name(nx, ny, col, subcol, stroke, center=False):
        if not name: return
        n, p = _T(s, name, ns, col, 'Bold', stroke, ec, sh); nw = n.shape[1] - 2 * p; q = None; sw = 0
        if sub: q, p2 = _T(s, sub, ss, subcol, 'Bold', min(stroke, 2), ec, sh); sw = q.shape[1] - 2 * p2 + 24
        if center: nx = nx - (nw + sw) / 2
        paste(dst, n, nx - p, ny - p, alpha)
        if q is not None: paste(dst, q, nx + nw + 24 - p2, ny + (ns - ss) * 1.32 - p2, alpha)
    if shape == 'ba':
        put_name(tx, y0 + 3 + (56 - ns), nc, sc, nst)
        ln = np.zeros((3, lw, 4), np.uint8); ln[...] = (int(l0[2] * .745), int(l0[1] * .745), int(l0[0] * .745), 190); paste(dst, ln, tx - 6, y0 + 88, alpha)
    elif shape == 'plain':
        put_name(tx + tw / 2 if s['align'] == 'c' else tx, y0 + 8, nc, sc, max(nst, 3), s['align'] == 'c')
    else:
        bh, by0 = g['bh'], g['bot'] - g['bh']; fill = tuple(s['fill']) + (round(255 * s['op'] / 100),)
        if shape == 'box': paste(dst, _plate(g['bx1'] - g['bx0'], bh, 26, fill, l0 + (255,), 4), g['bx0'], by0, alpha)
        else: paste(dst, _band(core.W, bh, fill, l0 + (255,)), 0, by0, alpha)
        if name and g['tagged']:                                           # 名札: 枠の上のふちに、色つきの札をかける
            ph = g['ph']; tcol = ink(l0); n, p = _T(s, name, ns, tcol, 'Bold'); nw = n.shape[1] - 2 * p; q = None; sw = 0
            if sub: q, p2 = _T(s, sub, ss, mix(tcol, l0, .25), 'Bold'); sw = q.shape[1] - 2 * p2 + 18
            px = (g['bx0'] + 22) if shape == 'box' else tx - 26; py = by0 - round(ph * .6)
            paste(dst, _plate(int(nw + sw + 56), ph, ph // 2, l0 + (255,), ink(l0) + (70,), 2), px, py, alpha); paste(dst, n, px + 28 - p, py + (ph - ns) / 2 - ns * .1 - p, alpha)
            if q is not None: paste(dst, q, px + 28 + nw + 18 - p2, py + (ph - ss) / 2 - ss * .1 - p2, alpha)
        else: put_name(tx, by0 + 20, nc, sc, nst)
    top = g['top']; step = bs * 1.5
    if tt is not None: k = int(max(0, tt) * cps) + 1; part = b[:k + b[:k].count('\n')]
    else: part = b
    if not part.strip(): return
    if s['align'] == 'c':                                                  # 中央ぞろえ: 1 文字ずつ出しても行が動かないよう、行ごとに、全部出たときの位置に置く
        full = b.split('\n'); cx = tx + tw / 2
        for i, pl in enumerate(part.split('\n')):
            if not pl.strip(): continue
            im, p = _T(s, pl, bs, bc, 'Medium', st, ec, sh); paste(dst, im, cx - _lenof(s, bs, 'Medium', full[i]) / 2 - p, top + i * step - p, alpha)
    else:
        im, p = _T(s, part, bs, bc, 'Medium', st, ec, sh, lh=1.5); paste(dst, im, tx - p, top - p, alpha)

# ---------- AI（Gemini）に見た目を提案してもらう ----------
def ai_fonts(): return fonts()[:26]
def ai_prompt(B):
    """B = dict(title, wide, wish, lines)。字体は番号でえらばせる（名前の書きまちがいを防ぐ）"""
    fl = '\n'.join(f"  {i}: {f['label']}" for i, f in enumerate(ai_fonts())); wish = (B.get('wish') or '').strip()[:300] or 'おまかせ（台本に合うもの）'
    lines = '\n'.join('・' + str(x).replace('\n', ' ')[:60] for x in (B.get('lines') or [])[:6] if str(x).strip()) or '・（まだありません）'
    return f"""あなたは、動画の字幕（画面の下に出る、会話の枠）のデザイナーです。
下の動画に合う字幕の見た目を、方向性のちがう 3 案、JSON で提案してください。

# 動画
題名: {(B.get('title') or '（未定）').strip()[:60]}
画面: {'横長（1920×1080）' if B.get('wide') else '縦長（1080×1920。スマホで見るショート動画）'}
希望: {wish}
セリフの例:
{lines}

# 決められること
shape（形）: "ba" = 画面の下を暗くぼかして、名前・細い線・セリフを置く（ゲームの会話画面ふう） / "box" = 角の丸い箱 / "band" = 画面の端から端までの帯 / "plain" = 枠なしで、ふちどりした文字だけ（テレビの字幕ふう）
font（字体）: 次の番号から 1 つ
{fl}
wt（字の太さ。字体が 0 か 1 のときだけ効く）: "Regular" / "Medium" / "Bold" / "Black"
size（字の大きさ。%）: 80〜125（100 が標準）
color（セリフの字の色）・name_color（名前の色）・edge（字のふちの色）・fill（枠や暗がりの色）・line（飾りの線、箱のふち、名札の色）: "#RRGGBB"
stroke（字のふちの太さ）: 0〜6（plain は 4 以上。箱や帯で、濃い色の上に明るい字なら 0 でよい）
shadow（字の影）: 0〜6
op（枠や暗がりの濃さ。%）: 40〜100
align（セリフの位置）: "l" = 左 / "c" = 中央
tag（名前を、色つきの名札にする。box と band だけ）: true / false

# 守ること
・いちばん大事なのは、読みやすさ。字の色と、その下にくる色（fill か edge）は、明るさをはっきり変える。
・3 案は、形か色づかいが、はっきりちがうものにする。
・label（見た目の名前。10 文字以内）と why（この動画に合う理由。40 文字以内）を、日本語で付ける。

# 出力（下の形の JSON の配列だけ。前置き・説明・Markdown の記号は書かない）
[{{"label": "夕暮れの箱", "why": "あたたかい色で、放課後の空気に合う", "shape": "box", "font": 0, "wt": "Bold", "size": 100, "color": "#FFFFFF", "name_color": "#FFE08A", "edge": "#101828", "fill": "#2A1C30", "line": "#FF9E5A", "stroke": 0, "shadow": 0, "op": 86, "align": "l", "tag": true}}]"""
def ai_parse(text):
    """Gemini の返事から、見た目の案を取り出す: [dict(label, why, sub)]。読み取れなければ、空"""
    t = re.sub(r'```[a-zA-Z]*', '', text or ''); m = re.search(r'\[.*\]', t, re.S); items = None
    for cand in ([m.group(0)] if m else []) + ['[' + ','.join(re.findall(r'\{[^{}]*\}', t)) + ']']:
        try: items = json.loads(cand); break
        except Exception: continue
    fl = ai_fonts(); out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict): continue
        d = dict(it)
        if 'name_color' in d: d['name'] = d.pop('name_color')
        elif 'name' in d and not re.fullmatch(r'\s*#?[0-9a-fA-F]{6}\s*', str(d['name'])): d.pop('name')
        try: i = int(d.get('font')); d['font'] = fl[i]['id'] if 0 <= i < len(fl) else ''
        except Exception: d['font'] = next((f['id'] for f in fl if f['label'] == d.get('font')), '')
        d['all'] = False; d['size'] = _num(d.get('size'), 100, 80, 125)
        s = legible(clean(d)) or dict(DEF)
        out.append(dict(label=str(it.get('label') or SHAPES[s['shape']]).strip()[:16], why=str(it.get('why') or '').strip()[:70], sub=s))
        if len(out) >= 4: break
    return out
