# 縦型ショート動画（1080x1920）の共通部品。 使い方: python run.py <s1|s2|s3|s4> <synth|still t..|video|audio|mux|all>
import sys, os, glob, math, subprocess, wave, json, hashlib, re, importlib, urllib.request, urllib.parse
from functools import lru_cache
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio_ffmpeg

def full_speed(proc=None):
    """Windows が、裏で動く仕事を省電力用のコアだけに回して遅くするのを、このプロセス（または proc）ではやめさせる。失敗しても何もしない"""
    try:
        import ctypes; from ctypes import wintypes
        class PPT(ctypes.Structure): _fields_ = [('Version', wintypes.ULONG), ('ControlMask', wintypes.ULONG), ('StateMask', wintypes.ULONG)]
        k = ctypes.WinDLL('kernel32'); k.GetCurrentProcess.restype = wintypes.HANDLE; k.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        s = PPT(1, 0x1, 0); k.SetProcessInformation(int(proc._handle) if proc is not None else k.GetCurrentProcess(), 4, ctypes.byref(s), ctypes.sizeof(s))
    except Exception: pass
full_speed()

W, H = (1920, 1080) if os.environ.get('BA_WIDE') else (1080, 1920)      # BA_WIDE=1 でロング用の横型（run.py が l で始まるモジュールに自動で付ける）
FPS, SR = 30, 44100
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))   # BlueArchive_動画（ここは 制作データ\ショート）
ASSETS = os.path.join(os.path.dirname(ROOT), 'BlueArchive_素材')
TACHIE = os.path.join(os.path.dirname(HERE), '立ち絵_元の名前')   # 台帳（cast.py）の dir の名前の立ち絵。BlueArchive_素材\立ち絵 は、同じ絵に日本語名を付けたもの
CACHE = os.environ.get('BA_CACHE') or os.path.join(HERE, '_cache')
FF = imageio_ffmpeg.get_ffmpeg_exe()
FONTS = {'sans': r'C:\Windows\Fonts\NotoSansJP-VF.ttf', 'serif': r'C:\Windows\Fonts\NotoSerifJP-VF.ttf', 'koz': r'C:\Windows\Fonts\KozMinPr6N-Heavy.otf'}
VV = 'http://127.0.0.1:50021'

# 立ち絵: 顔の中心 / fs=目から顎までの長さ(px) / split=目と口の間の線(x, y, 傾き) / shut=閉じ目の表情 / closed=もともと目を閉じている表情
CH = {
    'hifumi': dict(dir='hihumi_阿慈谷ヒフミ', face=(585, 480), fs=147, split=(585, 506, -.28), shut='Eye_Close_01', closed='03 08 09 10 12 99 Eye_Close_01', name='ヒフミ', sub='補習授業部'),
    'azusa': dict(dir='azusa_白洲アズサ', face=(1265, 655), fs=135, split=(1265, 672, 0), shut='99', closed='07 08 09 99', name='アズサ', sub='補習授業部'),
    'koyuki': dict(dir='ch0198_黒崎コユキ', face=(1170, 405), fs=139, split=(1175, 410, -.26), shut='99', closed='03 04 06 07 08 99', name='コユキ', sub='セミナー'),
    'noa': dict(dir='ch0095_生塩ノア', face=(527, 405), fs=135, split=(527, 418, .15), shut='Eye_Close_01', closed='03 06 99 Eye_Close_01', name='ノア', sub='セミナー'),
    'yuuka': dict(dir='yuuka_早瀬ユウカ', face=(507, 385), fs=102, split=(510, 418, -.3), shut='99', closed='03 99 Eye_Close_01', name='ユウカ', sub='セミナー'),
    'saori': dict(dir='saori_錠前サオリ', face=(735, 460), fs=123, split=(735, 480, -.235), shut='99', closed='12 17 18 25 26 28 99', name='サオリ', sub='アリウススクワッド'),
    'saori2': dict(dir='saori_錠前サオリ', face=(735, 460), fs=123, split=(735, 482, -.235), shut='Eye_Close_S2_01', closed='S2_12 S2_17 S2_18 S2_25 S2_26 S2_27 S2_28', name='サオリ', sub='アリウススクワッド'),
    'atsuko': dict(dir='atsuko_秤アツコ', face=(430, 680), fs=111, split=(430, 690, -.41), shut='S2_99', closed='00 S2_07 S2_99 Eye_Close_S2_01', name='アツコ', sub='アリウススクワッド'),
    'haruna': dict(dir='haruna_黒舘ハルナ', face=(765, 535), fs=124, split=(765, 542, -.3), shut='99', closed='11 13 99', name='ハルナ', sub='美食研究会'),
    'fuuka': dict(dir='fuuka_愛清フウカ', face=(842, 535), fs=134, split=(842, 550, 0), shut='99', closed='03 04 06 07 09 12 13 14 99', name='フウカ', sub='給食部'),
}

# ---------- 基本 ----------
@lru_cache(None)
def font(size, wt='Bold', face='sans'):
    f = ImageFont.truetype(FONTS[face], size)
    if face != 'koz': f.set_variation_by_name(wt)
    return f
def clamp(u, a=0.0, b=1.0): return a if u < a else b if u > b else u
def ease(u): u = clamp(u); return u * u * (3 - 2 * u)
def eout(u): u = clamp(u); return 1 - (1 - u) ** 3
def ein(u): u = clamp(u); return u ** 3
def back(u, c=1.9): u = clamp(u); return 1 + (c + 1) * (u - 1) ** 3 + c * (u - 1) ** 2
def ramp(t, a, b): return clamp((t - a) / (b - a)) if b != a else float(t >= a)
def lerp(a, b, u): return a + (b - a) * u
def pulse(t, a, b, fi=.25, fo=.25): return min(ramp(t, a, a + fi), 1 - ramp(t, b - fo, b))
def imread(p, flag=cv2.IMREAD_UNCHANGED): return cv2.imdecode(np.fromfile(p, np.uint8), flag)
def premul(a):
    a = a.copy(); al = a[..., 3:4].astype(np.float32) / 255; a[..., :3] = (a[..., :3] * al + .5).astype(np.uint8); return a
def from_pil(im): return premul(cv2.cvtColor(np.array(im.convert('RGBA')), cv2.COLOR_RGBA2BGRA))
def canvas(color=(0, 0, 0)): f = np.empty((H, W, 3), np.uint8); f[:] = color[::-1]; return f
def rnd(seed, n=1): return np.random.default_rng(seed).random(n)

def blend(dst, src, alpha=1.0):
    """dst: BGR, src: 乗算済みBGRA（同じ大きさ）"""
    if alpha <= .003: return
    if alpha < .997: src = cv2.convertScaleAbs(src, alpha=alpha)
    inv = cv2.cvtColor(255 - src[..., 3], cv2.COLOR_GRAY2BGR)
    cv2.add(cv2.multiply(dst, inv, scale=1 / 255), np.ascontiguousarray(src[..., :3]), dst=dst)

def paste(dst, src, x, y, alpha=1.0, anchor='lt'):
    h, w = src.shape[:2]
    x -= {'l': 0, 'm': w / 2, 'r': w}[anchor[0]]; y -= {'t': 0, 'm': h / 2, 'b': h}[anchor[1]]
    x, y = int(round(x)), int(round(y)); x0, y0 = max(0, x), max(0, y); x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0: return
    roi = dst[y0:y1, x0:x1].copy(); blend(roi, src[y0 - y:y1 - y, x0 - x:x1 - x], alpha); dst[y0:y1, x0:x1] = roi

def put(dst, src, cx, cy, sc=1.0, rot=0.0, alpha=1.0):
    """中心指定で、拡大・回転して貼る"""
    if alpha <= .003 or sc <= .005: return
    h, w = src.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, sc)
    r = int(math.ceil(math.hypot(w, h) / 2 * sc)) + 2 if rot else 0
    hw, hh = (r, r) if rot else (int(w * sc / 2) + 2, int(h * sc / 2) + 2)
    x0, y0 = max(0, int(cx) - hw), max(0, int(cy) - hh); x1, y1 = min(dst.shape[1], int(cx) + hw + 2), min(dst.shape[0], int(cy) + hh + 2)
    if x1 <= x0 or y1 <= y0: return
    M[0, 2] += cx - w / 2 - x0; M[1, 2] += cy - h / 2 - y0
    o = cv2.warpAffine(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    roi = dst[y0:y1, x0:x1].copy(); blend(roi, o, alpha); dst[y0:y1, x0:x1] = roi

def addlight(dst, layer, x=0, y=0):
    """加算（layer は BGR uint8）"""
    h, w = layer.shape[:2]; x0, y0 = max(0, x), max(0, y); x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0: return
    dst[y0:y1, x0:x1] = cv2.add(dst[y0:y1, x0:x1], layer[y0 - y:y1 - y, x0 - x:x1 - x])

# ---------- 色 ----------
def G(sat=1.0, mul=(1, 1, 1), add=(0, 0, 0), con=1.0): return np.array([sat, *mul, *add, con], np.float32)
def grade(img, g):
    """g = G(彩度, RGB倍率, RGB加算(0-1), コントラスト)"""
    sat, mul, add, con = g[0], g[1:4][::-1], g[4:7][::-1], g[7]
    Lw = np.array([.114, .587, .299], np.float32); M = sat * np.eye(3, dtype=np.float32) + (1 - sat) * np.tile(Lw, (3, 1))
    M = M * (mul * con)[:, None]; off = add * 255 + (1 - con) * 127.5 * mul
    return cv2.transform(img, np.hstack([M, off[:, None]]).astype(np.float32))

@lru_cache(None)
def _vig(power=2.2, rx=.78, ry=.72):
    X, Y = np.meshgrid(np.linspace(-1, 1, W, dtype=np.float32), np.linspace(-1, 1, H, dtype=np.float32))
    return np.clip(np.hypot(X / rx, Y / ry) - .55, 0, 1) ** power
def vignette(img, amt, power=2.2, rx=.78, ry=.72):
    if amt <= .004: return img
    f = 1 - np.minimum(1, amt * _vig(power, rx, ry)); return cv2.multiply(img, cv2.merge([f, f, f]), dtype=cv2.CV_8U)
def fade(img, a, color=(0, 0, 0)):
    if a <= .003: return img
    c = np.empty_like(img); c[:] = color[::-1]; return cv2.addWeighted(img, 1 - min(1, a), c, min(1, a), 0)
def shift(img, dx, dy, sc=1.0):
    if abs(dx) < .3 and abs(dy) < .3 and sc == 1: return img
    M = np.float32([[sc, 0, dx + W / 2 * (1 - sc)], [0, sc, dy + H / 2 * (1 - sc)]]); return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
def shake(t, t0, dur=.5, amp=22, f=31):
    u = t - t0
    if u < 0 or u > dur: return 0.0, 0.0
    a = amp * (1 - u / dur) ** 1.6; return a * math.sin(u * f * 2.1), a * math.cos(u * f * 1.7)

# ---------- 背景 ----------
@lru_cache(None)
def bgsrc(name):
    im = imread(os.path.join(ASSETS, '背景', name + '.jpg'), cv2.IMREAD_COLOR); k = (2400 if H > W else 1500) / im.shape[0]
    im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4); b = cv2.GaussianBlur(im, (0, 0), 2.2)
    return cv2.addWeighted(im, 1.45, b, -.45, 0)
def bgview(name, cx=.5, cy=.5, zoom=1.0, w=W, h=H, blur=0):
    """背景の(cx,cy)[0-1]を画面中央に。zoom=1 で背景の高さ=画面の高さ"""
    im = bgsrc(name); sh, sw = im.shape[:2]; s = max(h / sh, w / sw) * zoom; hw, hh = w / 2 / s, h / 2 / s      # 横型で背景の幅が足りないときは幅に合わせる
    px = min(max(cx * sw, hw), sw - hw); py = min(max(cy * sh, hh), sh - hh)
    o = cv2.warpAffine(im, np.float32([[s, 0, w / 2 - s * px], [0, s, h / 2 - s * py]]), (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return cv2.GaussianBlur(o, (0, 0), blur) if blur else o

# ---------- 立ち絵 ----------
def blinking(t, seed=0):
    p = 3.3 + (seed % 5) * .41; return ((t + seed * 1.37) % p) < .11
@lru_cache(maxsize=36)
def spr(who, ex, shut=False, half=False, full=False):
    d = CH[who]; im = premul(imread(os.path.join(TACHIE, d['dir'], ex + '.png')))
    if not full: im = im[:min(im.shape[0], int(d['face'][1] + d['fs'] * 11))]
    if d.get('post'): im = d['post'](im, ex)
    if shut:
        c = spr(who, d['shut'], False, False, full); x0, y0, sl = d['split']; h, w = im.shape[:2]
        X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        m = np.clip((y0 + sl * (X - x0) - Y) / 4 + .5, 0, 1)[..., None]; im = (c * m + im * (1 - m) + .5).astype(np.uint8)
    if half: im = cv2.resize(im, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
    return im

def sprite(dst, who, ex, x, y, F=170, flip=False, alpha=1.0, rot=0.0, t=None, g=None, clip=None, full=False, sil=None):
    """顔の中心が (x,y)、目から顎までが F px になるように貼る。t を渡すとまばたき。g=色調、sil=シルエット色(RGB)"""
    if alpha <= .003: return
    d = CH[who]; s = F / d['fs']; shut = t is not None and ex not in d['closed'].split() and blinking(t, sum(map(ord, who)))
    half = s < .55; src = spr(who, ex, shut, half, full); k = 2 if half else 1; s2 = s * k; fx, fy = d['face'][0] / k, d['face'][1] / k
    a = math.radians(rot); c, sn = math.cos(a) * s2, math.sin(a) * s2; sx = -1 if flip else 1
    A = np.array([[c * sx, sn], [-sn * sx, c]], np.float32); tr = np.array([x, y], np.float32) - A @ np.array([fx, fy], np.float32)
    h, w = src.shape[:2]; cor = (A @ np.array([[0, w, 0, w], [0, 0, h, h]], np.float32)) + tr[:, None]
    cx0, cy0, cx1, cy1 = clip or (0, 0, dst.shape[1], dst.shape[0])
    x0, y0 = max(cx0, int(cor[0].min())), max(cy0, int(cor[1].min())); x1, y1 = min(cx1, int(cor[0].max()) + 2), min(cy1, int(cor[1].max()) + 2)
    if x1 <= x0 or y1 <= y0: return
    M = np.hstack([A, (tr - np.array([x0, y0], np.float32))[:, None]])
    o = cv2.warpAffine(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    if sil is not None:
        al = o[..., 3:4].astype(np.float32) / 255; o = o.copy(); o[..., :3] = (al * np.array(sil[::-1], np.float32)).astype(np.uint8)
    elif g is not None:
        gg = g.copy(); add = gg[4:7].copy(); gg[4:7] = 0; rgb = grade(np.ascontiguousarray(o[..., :3]), gg)
        if add.any(): rgb = cv2.add(rgb, (o[..., 3:4].astype(np.float32) * add[::-1]).astype(np.uint8))
        o = np.dstack([np.minimum(rgb, o[..., 3:4]), o[..., 3]])
    roi = dst[y0:y1, x0:x1].copy(); blend(roi, o, alpha); dst[y0:y1, x0:x1] = roi

# ---------- 文字 ----------
NG = set('、。！？」』）…―ー,.ぁぃぅぇぉっゃゅょァィゥェォッャュョ♪～!?')
def wrap(s, n):
    out = []
    for para in s.split('\n'):
        line = ''; wd = 0.0
        for ch in para:
            cw = .55 if ord(ch) < 0x2000 else 1.0
            if wd + cw > n + .01 and ch not in NG: out.append(line); line = ''; wd = 0.0
            line += ch; wd += cw
        out.append(line)
    return '\n'.join(out)

@lru_cache(maxsize=400)
def text(s, size, color=(255, 255, 255), wt='Bold', face='sans', stroke=0, scolor=(16, 24, 44), shadow=0, ls=0, lh=1.4, align='l', shcolor=(0, 0, 0), sha=.75):
    """文字の画像（乗算済みBGRA）。色は RGB。"""
    f = font(size, wt, face); lines = s.split('\n'); pad = stroke + shadow * 3 + 8
    def lw(l): return (f.getlength(l) + ls * max(0, len(l) - 1)) if l else 0
    ws = [lw(l) for l in lines]; Wd = int(max(ws)) + pad * 2; step = size * lh; Hd = int(step * len(lines) + size * .25) + pad * 2
    def draw(d, fill, st, sf):
        for i, l in enumerate(lines):
            x = pad + {'l': 0, 'c': (max(ws) - ws[i]) / 2, 'r': max(ws) - ws[i]}[align]; y = pad + i * step
            if ls:
                for ch in l: d.text((x, y), ch, font=f, fill=fill, stroke_width=st, stroke_fill=sf); x += f.getlength(ch) + ls
            else: d.text((x, y), l, font=f, fill=fill, stroke_width=st, stroke_fill=sf)
    im = Image.new('RGBA', (Wd, Hd))
    if shadow:
        sh = Image.new('RGBA', (Wd, Hd)); draw(ImageDraw.Draw(sh), shcolor + (int(255 * sha),), stroke, shcolor + (int(255 * sha),)); im = sh.filter(ImageFilter.GaussianBlur(shadow))
        if shadow >= 4: im = Image.alpha_composite(im, im)
    draw(ImageDraw.Draw(im), color + (255,), stroke, scolor + (255,)); return from_pil(im)

@lru_cache(None)
def _panel(y0, a=.88, rgb=(13, 21, 44)):
    y = np.arange(H, dtype=np.float32)[:, None]; al = np.clip((y - (y0 - 110)) / 130, 0, 1) ** 1.3 * a
    p = np.zeros((H, W, 4), np.float32); p[..., 0], p[..., 1], p[..., 2] = rgb[2], rgb[1], rgb[0]; p[..., 3] = 255; p *= al[..., None]
    return p.astype(np.uint8)[y0 - 110:]

def dialog(dst, name, sub, body, tt=None, alpha=1.0, y0=1262, ncol=(255, 255, 255), bcol=(255, 255, 255), cps=30, chars=17, x=78, lw=930):
    """ブルアカの会話枠に寄せた字幕。tt=セリフが始まってからの秒（1文字ずつ出す）。x=左端、lw=線の長さ、chars=1行の文字数"""
    if alpha <= .003: return
    paste(dst, _panel(y0), 0, y0 - 110, alpha)
    if name:
        n = text(name, 56, ncol, 'Bold', stroke=3, scolor=(14, 24, 50)); paste(dst, n, x - 11, y0 - 8, alpha)
        if sub: paste(dst, text(sub, 34, (120, 205, 255), 'Bold', stroke=2, scolor=(14, 24, 50)), x + n.shape[1] - 8, y0 + 22, alpha)
    ln = np.zeros((3, lw, 4), np.uint8); ln[...] = (190, 170, 150, 190); paste(dst, ln, x - 6, y0 + 88, alpha)
    b = wrap(body, chars)
    if tt is not None:
        k = int(max(0, tt) * cps) + 1; b = b[:k + b[:k].count('\n')]
    if b.strip(): paste(dst, text(b, 47, bcol, 'Medium', stroke=2, scolor=(10, 18, 40), lh=1.5), x - 10, y0 + 104, alpha)

def caption(dst, s, y, size=52, color=(255, 255, 255), alpha=1.0, face='sans', wt='Bold', stroke=4, shadow=5, x=W / 2, ls=0, scolor=(16, 24, 44)):
    paste(dst, text(s, size, color, wt, face, stroke=stroke, shadow=shadow, ls=ls, align='c', scolor=scolor), x, y, alpha, 'mm')

# ---------- 光・粒・雨・集中線 ----------
def bokeh(dst, t, n=46, color=(255, 214, 150), seed=7, amt=1.0, rise=38, size=(5, 22), area=(0, 0, W, H)):
    """ふわふわ上る光の粒（加算）"""
    if amt <= .01: return
    q = 4; L = np.zeros((H // q, W // q, 3), np.uint8); R = np.random.default_rng(seed).random((n, 6)); x0, y0, x1, y1 = area
    for a, b, c, d, e, f in R:
        yy = (y1 - ((b * (y1 - y0) + t * rise * (.5 + c)) % (y1 - y0 + 80)) + 40); xx = x0 + a * (x1 - x0) + math.sin(t * (.4 + d) + e * 6.3) * 26
        r = lerp(size[0], size[1], d ** 2); br = (.45 + .55 * math.sin(t * (1.2 + 2 * e) + f * 6.3) ** 2) * amt * (.5 + .5 * f)
        cv2.circle(L, (int(xx / q), int(yy / q)), max(1, int(r / q)), tuple(int(v * br) for v in color[::-1]), -1, cv2.LINE_AA)
    L = cv2.GaussianBlur(L, (0, 0), 1.6); addlight(dst, cv2.resize(L, (W, H), interpolation=cv2.INTER_LINEAR))

@lru_cache(None)
def _rain(seed, n, lmin, lmax, wd, ang=.14):
    R = np.random.default_rng(seed); T = np.zeros((H, W), np.uint8)
    for _ in range(n):
        x, y, l = R.integers(-80, W + 80), R.integers(0, H), R.integers(lmin, lmax); b = int(R.integers(70, 200)); dx = int(l * ang)
        for oy in (0, -H, H): cv2.line(T, (x, y + oy), (x - dx, y + l + oy), b, wd, cv2.LINE_AA)
    return T
def rain(dst, t, amt=1.0, color=(215, 225, 240)):
    if amt <= .01: return
    for seed, n, lmin, lmax, wd, sp, a in ((1, 230, 50, 120, 1, 2300, .55), (2, 110, 90, 190, 2, 3100, .8), (3, 34, 150, 260, 3, 3900, .7)):
        T = _rain(seed, n, lmin, lmax, wd); o = int(t * sp) % H; L = np.roll(T, o, axis=0) if o else T
        L = cv2.convertScaleAbs(L, alpha=a * amt); addlight(dst, cv2.merge([cv2.convertScaleAbs(L, alpha=c / 255) for c in color[::-1]]))

@lru_cache(None)
def _snow(seed, n, rmin, rmax):
    R = np.random.default_rng(seed); T = np.zeros((H, W), np.uint8)
    for _ in range(n):
        x, y, r, b = int(R.integers(0, W)), int(R.integers(0, H)), int(round(R.uniform(rmin, rmax))), int(R.integers(150, 255))
        for oy in (0, -H, H):
            for ox in (0, -W, W): cv2.circle(T, (x + ox, y + oy), r, b, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(T, (0, 0), max(.6, rmax * .28))
def snow(dst, t, amt=1.0, color=(245, 248, 255)):
    """降る雪（3 層。奥の層ほど小さく、ゆっくり落ちる。左右に少しゆれる）"""
    if amt <= .01: return
    for seed, n, rmin, rmax, sp, sway, a in ((11, 260, 1.5, 3.0, 70, 18, .55), (12, 120, 3.0, 5.0, 115, 30, .8), (13, 40, 5.5, 9.0, 170, 46, .9)):
        T = _snow(seed, n, rmin, rmax); L = np.roll(np.roll(T, int(t * sp) % H, axis=0), int(sway * math.sin(t * .7 + seed)) % W, axis=1)
        L = cv2.convertScaleAbs(L, alpha=a * amt); addlight(dst, cv2.merge([cv2.convertScaleAbs(L, alpha=c / 255) for c in color[::-1]]))

def speedlines(dst, t, cx=W / 2, cy=H / 2, inner=.42, amt=1.0, color=(255, 255, 255), n=90, fps=12):
    """集中線。inner=中央の空き（画面短辺に対する割合）"""
    R = np.random.default_rng(int(t * fps) + 11); im = Image.new('L', (W // 2, H // 2), 0); d = ImageDraw.Draw(im); far = 1400
    for _ in range(n):
        a = R.random() * 6.2832; wdt = .008 + R.random() * .03; r0 = (inner + R.random() * .22) * W / 2
        p = [(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a - wdt) * far, cy + math.sin(a - wdt) * far), (cx + math.cos(a + wdt) * far, cy + math.sin(a + wdt) * far)]
        d.polygon([(x / 2, y / 2) for x, y in p], fill=255)
    m = cv2.resize(np.array(im), (W, H), interpolation=cv2.INTER_LINEAR); o = np.zeros((H, W, 4), np.uint8)
    for i, c in enumerate(color[::-1]): o[..., i] = (m.astype(np.uint16) * c // 255).astype(np.uint8)
    o[..., 3] = m; blend(dst, o, amt)

def sparkle_img(r, color=(255, 255, 255)):
    return _spark(int(r), tuple(color))
@lru_cache(None)
def _spark(r, color):
    q = 4; n = r * 2 * q + 8; im = Image.new('RGBA', (n, n)); d = ImageDraw.Draw(im); c = n / 2; R = r * q
    pts = []
    for i in range(8): a = i * math.pi / 4; rr = R if i % 2 == 0 else R * .16; pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
    d.polygon(pts, fill=color + (255,)); im = im.resize((n // q, n // q), Image.LANCZOS); return from_pil(im)
def sparkles(dst, t, pts, color=(255, 255, 255), amt=1.0):
    """pts: [(x, y, 大きさ, 位相)]。きらきら"""
    for x, y, r, ph in pts:
        u = (t * 1.3 + ph) % 1.0; a = math.sin(u * math.pi) ** 1.5 * amt
        if a > .02: put(dst, sparkle_img(r, color), x, y, .4 + .8 * math.sin(u * math.pi), rot=20 * u, alpha=a)

# ---------- タイムライン ----------
class TL:
    def __init__(s, voices, read=None, words=()):
        s.V = voices; s.READ = read or {}; s.WORDS = list(words); s.t = 0.0; s.lines = []; s.m = {}; s.ses = []; s.bgms = []; s.loops = []; s.end = 0.0
    # 声
    def reading(s, L):
        if L.get('read') is not None: return L['read']
        if L['text'] in s.READ: return s.READ[L['text']]
        t = L['text'].replace('\n', '')
        for a, b in list(L.get('words', ())) + s.WORDS: t = t.replace(a, b)          # words=そのキャラだけの読み替え（cast.py の words）
        t = re.sub('[『』「」（）()☆♪]', '', t); t = re.sub('――|―', '、', t); t = re.sub(r'(^|[。！？\s…])は、(?=は)', r'\1', t); t = re.sub('…+', '、', t); t = re.sub('[！!]？', '？', t); t = re.sub('、([。！？])', r'\1', t); return t.strip('、 　')
    def vparam(s, L):
        name, style, speed, pitch, inton = s.V[L['who']]; return (name, L.get('style', style), round(speed * L.get('rate', 1.0), 3), round(pitch + L.get('dp', 0.0), 3), round(inton * L.get('di', 1.0), 3))
    def vpath(s, L): return os.path.join(CACHE, 'voice', hashlib.sha1(repr((s.vparam(L), s.reading(L))).encode()).hexdigest()[:16] + '.wav')
    def vlen(s, L):
        if L.get('mute'): return L.get('dur', 1.0)
        p = s.vpath(L)
        if os.path.exists(p):
            with wave.open(p) as w: return w.getnframes() / w.getframerate()
        return len(s.reading(L)) * .15 / s.vparam(L)[2] + .3
    def say(s, who, txt, gap=.3, at=None, wait=True, **kw):
        t0 = s.t if at is None else at; L = dict(who=who, text=txt, t0=t0, **kw); L['t1'] = t0 + s.vlen(L); s.lines.append(L)
        if wait: s.t = L['t1'] + gap
        return L
    def wait(s, d): s.t += d; return s.t
    def mark(s, k, dt=0.0): s.m[k] = s.t + dt; return s.m[k]
    def se(s, name, vol=1.0, at=None, dt=0.0, pan=0.0): s.ses.append(((s.t if at is None else at) + dt, name, vol, pan))
    def bgm(s, pre, vol=1.0, at=None, start=0.0, fi=.4, fo=1.2, duck=.45):
        t0 = s.t if at is None else at; s.bgm_stop(t0, fo); s.bgms.append(dict(pre=pre, t0=t0, t1=None, vol=vol, start=start, fi=fi, fo=fo, duck=duck))
    def bgm_stop(s, at=None, fo=1.2):
        if s.bgms and s.bgms[-1]['t1'] is None: s.bgms[-1]['t1'] = (s.t if at is None else at) + fo; s.bgms[-1]['fo'] = fo
    def loop(s, name, t0, t1, vol=1.0, fi=.6, fo=.8, keys=None): s.loops.append(dict(name=name, t0=t0, t1=t1, vol=vol, fi=fi, fo=fo, keys=keys))
    def finish(s, pad=.0): s.end = s.t + pad; return s
    def cur(s, t, hold=.7):
        """いま字幕に出すセリフと、始まってからの秒"""
        best = None
        for L in s.lines:
            if L['t0'] <= t and not L.get('nosub'): best = L if best is None or L['t0'] >= best['t0'] else best
        if best is None: return None, 0
        nxt = min([L['t0'] for L in s.lines if L['t0'] > best['t0'] and not L.get('nosub')] + [1e9])
        if t >= min(nxt, best['t1'] + best.get('hold', hold)): return None, 0
        return best, t - best['t0']
    def talking(s, t, who): return any(L['who'] == who and L['t0'] <= t < L['t1'] for L in s.lines)
    def last(s, who=None): return [L for L in s.lines if who is None or L['who'] == who][-1]

def hop(t, t0, amp=16, dur=.28):
    """話し始めの小さなはずみ（下向きが正）"""
    u = (t - t0) / dur; return -amp * math.sin(u * math.pi) if 0 < u < 1 else 0.0

# ---------- 声 ----------
def vv(path, method='GET', body=None, **q):
    u = VV + path + ('?' + urllib.parse.urlencode(q) if q else '')
    r = urllib.request.Request(u, method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(r, timeout=600).read()
def synth(mod):
    tl = mod.tl; os.makedirs(os.path.join(CACHE, 'voice'), exist_ok=True); sp = {}
    for s in json.loads(vv('/speakers')):
        for st in s['styles']: sp[(s['name'], st['name'])] = st['id']
    for L in tl.lines:
        if L.get('mute'): continue
        p = tl.vpath(L)
        if os.path.exists(p): continue
        name, style, speed, pitch, inton = tl.vparam(L); sid = sp[(name, style)]; rd = tl.reading(L)
        q = json.loads(vv('/audio_query', 'POST', text=rd, speaker=sid))
        q.update(speedScale=speed, pitchScale=pitch, intonationScale=inton, volumeScale=1.0, pauseLengthScale=L.get('pause', .7), prePhonemeLength=.05, postPhonemeLength=.1, outputSamplingRate=SR, outputStereo=False)
        open(p + '.part', 'wb').write(vv('/synthesis', 'POST', body=q, speaker=sid)); os.replace(p + '.part', p)
        print(f'{L["who"]:7s} {name}({style}) {tl.vlen(L):4.1f}s | {rd[:30]} | {q.get("kana", "")[:100]}', flush=True)

# ---------- 音 ----------
def tone(f, d, dec, a=1.0): t = np.arange(int(SR * d)) / SR; return a * np.sin(2 * np.pi * f * t) * np.exp(-t * dec)
def tsec(d): return np.arange(int(SR * d)) / SR
def mixdown(*p):
    o = np.zeros(int(SR * max(s + len(x) / SR for s, x in p)) + 2)
    for s, x in p: i = int(s * SR); o[i:i + len(x)] += x
    return o
def lowpass(x, fc):
    X = np.fft.rfft(x); fq = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X / (1 + (fq / fc) ** 4), len(x))
def highpass(x, fc):
    X = np.fft.rfft(x); fq = np.fft.rfftfreq(len(x), 1 / SR); return np.fft.irfft(X * (1 - 1 / (1 + (fq / fc) ** 4)), len(x))
def reverb(x, tail=1.6, mix=.35, seed=4):
    n = int(SR * tail); r = np.random.default_rng(seed).standard_normal(n) * np.exp(-np.arange(n) / SR * (5.5 / tail)); r = lowpass(r, 4200); r /= np.sqrt((r ** 2).sum())
    N = len(x) + n; y = np.fft.irfft(np.fft.rfft(x, N) * np.fft.rfft(r, N), N); return np.concatenate([x, np.zeros(n)]) + mix * y
def piano(f, d=3.0, a=.2):
    t = tsec(d); x = sum(np.sin(2 * np.pi * f * k * (1 + .0004 * k * k) * t) * np.exp(-t * (1.1 + .55 * k)) / k ** 1.25 for k in range(1, 8))
    return a * x * (1 - np.exp(-t * 260))
SYN = {}
def syn(name):
    def deco(fn): SYN[name] = fn; return fn
    return deco
@syn('pop')
def _pop(): q = tsec(.13); return .30 * np.sin(2 * np.pi * (520 * q + 2600 * q * q)) * np.exp(-q * 30)
@syn('pon')
def _pon(): return mixdown((0, tone(880, .35, 16, .22) + tone(1760, .35, 22, .07)), (.0, tone(1320, .3, 20, .06)))
@syn('impact')
def _impact(): q = tsec(.6); r = np.random.default_rng(1); return .62 * np.sin(2 * np.pi * (48 * q + 9 * (1 - np.exp(-q * 22)))) * np.exp(-q * 8) + .22 * r.standard_normal(len(q)) * np.exp(-q * 45)
@syn('don')
def _don(): q = tsec(.9); r = np.random.default_rng(2); return .75 * np.sin(2 * np.pi * (62 * q + 14 * (1 - np.exp(-q * 30)))) * np.exp(-q * 6) + .35 * lowpass(r.standard_normal(len(q)), 1800) * np.exp(-q * 30)
@syn('whoosh')
def _whoosh(): q = tsec(.45); x = np.convolve(np.random.default_rng(1).standard_normal(len(q)), np.ones(12) / 12, 'same'); return .35 * x * np.sin(np.pi * q / .45) ** 2
@syn('sparkle')
def _sparkle(): return mixdown(*[(i * .07, tone(f, 1.0, 5.5, .085) + tone(f * 2.01, 1.0, 9, .03)) for i, f in enumerate((1568, 1976, 2349, 2637, 3136))])
@syn('shine')
def _shine(): return reverb(mixdown(*[(i * .05, tone(f, 1.6, 3.2, .06) + tone(f * 2, 1.6, 6, .02)) for i, f in enumerate((1047, 1319, 1568, 2093, 2637, 3136, 4186))]), 1.8, .5)
@syn('sting')
def _sting():
    q = tsec(2.2); r = np.random.default_rng(3); x = sum(np.sin(2 * np.pi * f * q * (1 + .004 * np.sin(2 * np.pi * 5 * q + i))) for i, f in enumerate((233, 247, 349, 370, 466, 494, 698))) / 7
    x = x * np.exp(-q * 1.3) * (1 - np.exp(-q * 400)) + .35 * lowpass(r.standard_normal(len(q)), 900) * np.exp(-q * 14); return reverb(.55 * x, 1.4, .4)
@syn('click')
def _click(): q = tsec(.09); r = np.random.default_rng(5); return .5 * r.standard_normal(len(q)) * np.exp(-q * 160) + .4 * np.sin(2 * np.pi * 2200 * q) * np.exp(-q * 110)
@syn('heel')
def _heel():
    q = tsec(.5); r = np.random.default_rng(6); x = .55 * highpass(r.standard_normal(len(q)), 1500) * np.exp(-q * 190) + .5 * np.sin(2 * np.pi * 1250 * q) * np.exp(-q * 85) + .35 * np.sin(2 * np.pi * 180 * q) * np.exp(-q * 45)
    return reverb(x, 1.3, .55, 9)
@syn('chiin')
def _chiin(): return reverb(tone(2093, 2.6, 1.6, .2) + tone(5274, 2.6, 2.6, .07) + tone(4186, 2.6, 2.2, .05), 1.6, .3)
@syn('off')
def _off(): q = tsec(.35); return .4 * np.sin(2 * np.pi * (3200 * np.exp(-q * 14)) * q) * np.exp(-q * 16) + .25 * np.random.default_rng(8).standard_normal(len(q)) * np.exp(-q * 60)

@lru_cache(None)
def se_index(): return {os.path.splitext(os.path.basename(p))[0]: p for p in glob.glob(os.path.join(os.path.dirname(HERE), '効果音_英語名', '**', '*.wav'), recursive=True)}
def decode(p, ch=1): return np.frombuffer(subprocess.run([FF, '-v', 'error', '-i', p, '-ac', str(ch), '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32)
@lru_cache(None)
def snd(name):
    if name in SYN: return np.asarray(SYN[name](), np.float32)
    p = se_index().get(name)
    if not p: print('効果音が見つかりません:', name); return np.zeros(10, np.float32)
    x = decode(p); return x * (.5 / max(1e-4, np.abs(x).max()))
@lru_cache(None)
def music(pre):
    fs = [f for f in glob.glob(os.path.join(ASSETS, '音楽', '*.ogg')) if os.path.basename(f).startswith(pre)]; x = decode(sorted(fs, key=len)[0], 2).reshape(-1, 2)
    return x * (10 ** (-21 / 20) / np.sqrt((x ** 2).mean()))

def audio(mod):
    tl = mod.tl; n = int(tl.end * SR); out = np.zeros((n, 2), np.float32); duck = np.ones(n, np.float32); vox = np.zeros(n, np.float32)
    raw = {}
    for L in tl.lines:
        if L.get('mute'): continue
        with wave.open(tl.vpath(L)) as w: x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
        raw.setdefault(tl.vparam(L)[0], []).append((L, x))
    for spk, xs in raw.items():
        al = np.concatenate([x for _, x in xs]); act = al[np.abs(al) > .01]; g = 10 ** (-15.0 / 20) / np.sqrt((act ** 2).mean()); print(spk, f'{len(xs)}本 音量x{g:.2f}')
        for L, x in xs:
            a = int(L['t0'] * SR); x = x[:max(0, n - a)] * g * L.get('vol', 1.0)
            if L.get('fx'): x = L['fx'](x)[:max(0, n - a)]
            vox[a:a + len(x)] += x; duck[max(0, a - int(.1 * SR)):a + len(x) + int(.15 * SR)] = 0
    k = int(.12 * SR); c = np.cumsum(np.concatenate([np.full(k, duck[0]), duck, np.full(k, duck[-1])]), dtype=np.float64); duck = ((c[2 * k:] - c[:-2 * k]) / (2 * k))[:n].astype(np.float32)
    for b in tl.bgms:
        x = music(b['pre']); t1 = b['t1'] if b['t1'] is not None else tl.end; a = int(b['t0'] * SR); m = min(int((t1 - b['t0']) * SR), n - a)
        if m <= 0: continue
        s0 = int(b['start'] * SR); y = np.take(x, np.arange(s0, s0 + m) % len(x), axis=0) * b['vol']
        fi, fo = max(1, int(b['fi'] * SR)), max(1, min(m, int(b['fo'] * SR))); y[:fi] *= np.linspace(0, 1, fi)[:, None]; y[-fo:] *= np.linspace(1, 0, fo)[:, None]
        y *= (b['duck'] + (1 - b['duck']) * duck[a:a + m])[:, None]; out[a:a + m] += y; print(f"BGM {b['t0']:5.1f}-{t1:5.1f} {b['pre']}")
    for lp in tl.loops:
        x = snd(lp['name']); a = int(lp['t0'] * SR); m = min(int((lp['t1'] - lp['t0']) * SR), n - a)
        if m <= 0: continue
        xf = min(len(x) // 4, int(.4 * SR)); body = x.copy(); body[:xf] = body[:xf] * np.linspace(0, 1, xf) + x[-xf:] * np.linspace(1, 0, xf); body = body[:-xf]
        y = np.take(body, np.arange(m) % len(body)) * lp['vol']; fi, fo = max(1, int(lp['fi'] * SR)), max(1, min(m, int(lp['fo'] * SR))); y[:fi] *= np.linspace(0, 1, fi); y[-fo:] *= np.linspace(1, 0, fo)
        if lp['keys']: ts, vs = zip(*lp['keys']); y *= np.interp(lp['t0'] + np.arange(m) / SR, ts, vs).astype(np.float32)
        out[a:a + m] += y[:, None]
    out += vox[:, None]
    for t0, name, vol, pan in tl.ses:
        x = (snd(name) if isinstance(name, str) else name) * vol * .8; a = int(t0 * SR); x = x[:max(0, n - a)].astype(np.float32)
        out[a:a + len(x), 0] += x * (1 - max(0, pan)); out[a:a + len(x), 1] += x * (1 + min(0, pan))
    if hasattr(mod, 'post_audio'): out = mod.post_audio(out)
    out = np.tanh(out * 1.3) * .72; fo = int(.25 * SR); out[-fo:] *= np.linspace(1, 0, fo)[:, None]
    print('peak', float(np.abs(out).max()), 'rms dB', float(20 * np.log10(np.sqrt((out ** 2).mean()))))
    with wave.open(os.path.join(CACHE, mod.KEY + '_mix.wav'), 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype('<i2').tobytes())

# ---------- 書き出し ----------
def chunk(a):
    name, k, f0, f1 = a; cv2.setNumThreads(1); mod = importlib.import_module(name); p = os.path.join(CACHE, f'{mod.KEY}_seg{k:03d}.mp4')
    pr = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', str(getattr(mod, 'CRF', 20)), '-threads', '2', '-pix_fmt', 'yuv420p',
                           '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', p], stdin=subprocess.PIPE); full_speed(pr)
    for i in range(f0, f1): pr.stdin.write(np.ascontiguousarray(mod.frame(i / FPS)).tobytes())
    pr.stdin.close()
    if pr.wait(): raise RuntimeError(f'encode failed: {p}')
    return k
def video(mod, name):
    from concurrent.futures import ProcessPoolExecutor, as_completed
    for p in glob.glob(os.path.join(CACHE, f'{mod.KEY}_seg*.mp4')): os.remove(p)
    n = int(round(mod.tl.end * FPS)); step = 90; jobs = [(name, k, a, min(n, a + step)) for k, a in enumerate(range(0, n, step))]
    with ProcessPoolExecutor(10) as ex:
        fs = [ex.submit(chunk, j) for j in jobs]
        for d, x in enumerate(as_completed(fs), 1): x.result()
    with open(os.path.join(CACHE, mod.KEY + '_list.txt'), 'w') as g: g.writelines(f"file '{mod.KEY}_seg{j[1]:03d}.mp4'\n" for j in jobs)
    print('video', n, 'frames')
def outdir(mod): return os.path.join(ROOT, getattr(getattr(mod, 'S', None), 'dir', 'ショート'))      # kit の Long は ロング フォルダへ
def mux(mod):
    out = os.path.join(outdir(mod), mod.OUT)
    subprocess.run([FF, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', os.path.join(CACHE, mod.KEY + '_list.txt'), '-i', os.path.join(CACHE, mod.KEY + '_mix.wav'), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
    print(out, f'{os.path.getsize(out) / 1048576:.1f} MiB', f'{mod.tl.end:.1f}s')
def still(mod, ts, cols=None, scale=.25):
    ims = [cv2.resize(mod.frame(float(x)), None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) for x in ts]
    for im, x in zip(ims, ts): cv2.putText(im, str(x), (6, 22), 0, .6, (0, 0, 0), 4); cv2.putText(im, str(x), (6, 22), 0, .6, (0, 255, 255), 1)
    cols = cols or min(len(ims), 8)
    while len(ims) % cols: ims.append(np.zeros_like(ims[0]))
    sheet = np.vstack([np.hstack(ims[i:i + cols]) for i in range(0, len(ims), cols)]); p = os.path.join(CACHE, mod.KEY + '_still.jpg'); cv2.imencode('.jpg', sheet, [1, 88])[1].tofile(p); print(p)
def info(mod):
    for L in mod.tl.lines: print(f"{L['t0']:6.2f}-{L['t1']:6.2f} {L['who']:7s} {L['text'][:40]!r}")
    print('marks', {k: round(v, 2) for k, v in mod.tl.m.items()}); print('end', round(mod.tl.end, 2))
