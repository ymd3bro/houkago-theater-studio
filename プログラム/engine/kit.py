# ショート量産用の台本エンジン（core.py の上にのせる）。使い方は README_量産.md と s02.py を見ること。
#   モジュール側:  from kit import *;  S = Short('S02', 'タイトル', bgm='Theme_..');  S.bg(..); S.on(..); S.say(..); ...; S.end();  KEY, OUT, tl, frame = S.export()
#   実行:          python run.py s02 make      （声の合成 → 映像 → 音 → mp4 → 確認用の一覧画像）
import os, re, math, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import *
import core, art, rig as _rig
from cast import CAST, WORDS

WIDE = W > H; CX = W // 2
if WIDE:        # ロング（1920x1080）の配置
    SLOTS = {1: [(960, 400, 122)], 2: [(620, 410, 114), (1300, 410, 114)], 3: [(400, 420, 106), (960, 395, 110), (1520, 420, 106)], 4: [(300, 430, 98), (740, 400, 102), (1180, 430, 98), (1620, 400, 102)],
             5: [(230, 440, 90), (595, 405, 94), (960, 440, 90), (1325, 405, 94), (1690, 440, 90)], 6: [(190, 445, 84), (498, 410, 88), (806, 445, 84), (1114, 410, 88), (1422, 445, 84), (1730, 410, 88)]}
    Y0 = 812
    LAY = dict(ty=470, tgap=176, tsz=(170, 1500), ssz=(160, 1200), tag=(60, 76), place=(44, 136), close=(960, 480, 196, .36), slam=dict(top=200, mid=450, low=680), narr=(940, 30, 46), choice=(905, 26), endy=420, endgap=120, endsz=(104, 1100),
               cred=(900, 4), dlg=dict(x=330, lw=1262, chars=27), news=(724, 1500), prop=(960, 420), label=(960, 700), emin=120, hook=700)
else:           # ショート（1080x1920）の配置
    SLOTS = {1: [(540, 640, 165)], 2: [(295, 650, 134), (795, 650, 134)], 3: [(210, 700, 120), (540, 610, 128), (870, 700, 120)], 4: [(150, 720, 98), (410, 640, 104), (670, 720, 98), (930, 640, 104)]}
    Y0 = 1330
    LAY = dict(ty=720, tgap=190, tsz=(150, 900), ssz=(150, 900), tag=(60, 214), place=(44, 300), close=(540, 740, 222, .52), slam=dict(top=400, mid=760, low=1130), narr=(1440, 17, 50), choice=(1400, 16), endy=720, endgap=124, endsz=(96, 620),
               cred=(1420, 2), dlg=dict(x=78, lw=930, chars=17), news=(1168, 1000), prop=(540, 700), label=(540, 1150), emin=330, hook=1126)
MOOD = dict(blue=((18, 24, 56), (150, 175, 235)), red=((60, 8, 22), (255, 255, 255)), yellow=((250, 214, 70), (255, 255, 255)), dark=((10, 10, 18), (120, 120, 150)),
            pink=((255, 190, 212), (255, 255, 255)), green=((14, 52, 44), (170, 240, 210)), white=((236, 242, 252), (176, 196, 228)), purple=((40, 18, 64), (210, 170, 255)))
SLAMCOL = dict(white=((255, 255, 255), (214, 30, 40)), yellow=((255, 236, 110), (226, 60, 30)), red=((255, 90, 90), (60, 0, 10)), blue=((255, 255, 255), (36, 112, 214)), black=((40, 40, 50), (255, 255, 255)), pink=((255, 220, 235), (226, 60, 120)))
DIM = G(.9, (.8, .8, .86)); NAVY = (6, 8, 18)

def use(who):
    """キャラを core.CH に登録する（顔の位置は rig.py が自動で測る。cast.py に face/fs などがあればそちら）"""
    c = CAST[who]
    if who in CH and 'name' in CH[who] and ('dir' in CH[who] or CH[who].get('doodle') or CH[who].get('off')): return CH[who]
    if c.get('doodle') or c.get('off'): CH[who] = dict(name=c['name'], sub=c.get('sub', ''), doodle=bool(c.get('doodle')), off=bool(c.get('off'))); return CH[who]
    r = _rig.rig(c['dir']); d = dict(dir=c['dir'], face=tuple(r['face']), fs=r['fs'], split=tuple(r['split']), shut=r['shut'], closed=r['closed'], name=c['name'], sub=c.get('sub', ''))
    d.update({k: c[k] for k in ('face', 'fs', 'split', 'shut', 'closed') if k in c}); CH[who] = d; return d
def rawex(who, ex):
    """表情の名前 -> 表情ファイル名。台帳にない名前で、その名のファイルもなければ「ふつう」にする"""
    m = CAST[who].get('ex', {}); n = m.get('n', '00')
    if not ex or ex in m: return m.get(ex or 'n', n)
    return ex if 'dir' not in CAST[who] or os.path.exists(os.path.join(TACHIE, CAST[who]['dir'], ex + '.png')) else n

@lru_cache(None)
def doodle(flip=False):
    im = premul(imread(os.path.join(HERE, 'sensei.png'))); return np.ascontiguousarray(im[:, ::-1]) if flip else im
@lru_cache(None)
def label(s, size=44, bg=(36, 112, 214), fg=(255, 255, 255)):
    q = 2; f = font(size * q, 'Black'); tw = int(f.getlength(s)); w = tw + int(size * 1.1) * q; h = int(size * 1.8) * q; im = Image.new('RGBA', (w + 24 * q, h + 28 * q)); sh = Image.new('RGBA', im.size)
    ImageDraw.Draw(sh).rounded_rectangle([12 * q, 18 * q, 12 * q + w, 18 * q + h], h // 2, fill=(0, 0, 0, 130)); im = sh.filter(ImageFilter.GaussianBlur(6 * q)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([12 * q, 12 * q, 12 * q + w, 12 * q + h], h // 2, fill=bg + (255,), outline=(255, 255, 255, 255), width=3 * q); d.text((12 * q + w / 2, 12 * q + h / 2 - size * .06 * q), s, font=f, fill=fg + (255,), anchor='mm')
    return from_pil(im.resize((im.width // q, im.height // q), Image.LANCZOS))
@lru_cache(None)
def plate(w, h, r=28, fill=(12, 18, 36, 215), edge=(120, 205, 255, 255), ew=4):
    q = 2; im = Image.new('RGBA', (w * q, h * q)); ImageDraw.Draw(im).rounded_rectangle([2 * q, 2 * q, w * q - 2 * q, h * q - 2 * q], r * q, fill=fill, outline=edge, width=ew * q)
    return from_pil(im.resize((w, h), Image.LANCZOS))
@lru_cache(None)
def anger(size=110):
    q = 3; n = size * q; im = Image.new('RGBA', (n, n)); d = ImageDraw.Draw(im); c = n / 2; r = n * .2
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        cx, cy = c + sx * n * .27, c + sy * n * .27; a0 = {(-1, -1): 0, (1, -1): 90, (1, 1): 180, (-1, 1): 270}[(sx, sy)]
        d.arc([cx - r, cy - r, cx + r, cy + r], a0, a0 + 90, fill=(120, 0, 10, 255), width=int(n * .13)); d.arc([cx - r, cy - r, cx + r, cy + r], a0 + 4, a0 + 86, fill=(240, 50, 60, 255), width=int(n * .075))
    return from_pil(im.resize((size, size), Image.LANCZOS))
@lru_cache(None)
def gloom(w=300, h=260):
    im = np.zeros((h, w, 4), np.float32); R = np.random.default_rng(3)
    for i in range(7): x = int(20 + i * (w - 40) / 6 + R.normal() * 6); ln = int(h * (.55 + .4 * R.random())); cv2.line(im, (x, 0), (x, ln), (120, 60, 30, 230), 7, cv2.LINE_AA)
    im[..., :3] *= im[..., 3:4] / 255; return im.astype(np.uint8)
@lru_cache(None)
def puff():
    a = np.zeros((260, 260), np.float32); cv2.circle(a, (130, 130), 78, 1.0, -1); a = cv2.GaussianBlur(a, (0, 0), 16) * .8; return np.dstack([a * 226, a * 232, a * 236, a * 255]).astype(np.uint8)
@lru_cache(None)
def stamp(s='却下', size=300, col=(226, 36, 48)):
    q = 2; n = size * q; im = Image.new('RGBA', (n, n)); d = ImageDraw.Draw(im)
    d.ellipse([10 * q, 10 * q, n - 10 * q, n - 10 * q], outline=col + (255,), width=14 * q); d.ellipse([34 * q, 34 * q, n - 34 * q, n - 34 * q], outline=col + (255,), width=5 * q)
    d.text((n / 2, n / 2 - 6 * q), s, font=font(int(size * (.34 if len(s) <= 2 else .7 / len(s)) * q), 'Black'), fill=col + (255,), anchor='mm')
    a = np.array(im); R = np.random.default_rng(3); k = cv2.resize(R.random((n // 9, n // 9)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC); a[..., 3] = (a[..., 3] * np.clip(k * 2.2 + .12, 0, 1)).astype(np.uint8)
    return from_pil(Image.fromarray(a, 'RGBA').rotate(-14, Image.BICUBIC, expand=True).resize((int(size * 1.24), int(size * 1.24)), Image.LANCZOS))
@lru_cache(None)
def card(title, lines=(), w=640, head=(36, 112, 214), size=40, icon=None):
    """見出しつきの紙・画面のカード（メモ、掲示、スマホ画面、看板など）。lines は文字列か (文字列, RGB) の並び"""
    q = 2; fit = lambda tx, sz, wt: font(max(12, int(sz * min(1.0, (w - 64) / max(1.0, font(sz, wt).getlength(tx))))) * q, wt)       # はみ出す行は、その行だけ文字を小さくする
    need = max([font(size, 'Bold').getlength(l if isinstance(l, str) else l[0]) for l in lines] + [font(int(size * 1.05), 'Black').getlength(title)]) + 64; w = max(w, int(need * .8))      # 大きくはみ出すときは、札も広げる
    q = 2; lh = int(size * 1.6); h = 96 + lh * len(lines) + 40; im = Image.new('RGBA', ((w + 40) * q, (h + 44) * q)); sh = Image.new('RGBA', im.size)
    ImageDraw.Draw(sh).rounded_rectangle([20 * q, 28 * q, (20 + w) * q, (28 + h) * q], 26 * q, fill=(0, 0, 0, 150)); im = sh.filter(ImageFilter.GaussianBlur(9 * q)); d = ImageDraw.Draw(im); K = (44, 48, 62, 255)
    d.rounded_rectangle([20 * q, 16 * q, (20 + w) * q, (16 + h) * q], 26 * q, fill=(250, 252, 255, 255), outline=K, width=6 * q)
    d.rounded_rectangle([20 * q, 16 * q, (20 + w) * q, (16 + 88) * q], 26 * q, fill=head + (255,), outline=K, width=6 * q); d.rectangle([(20 + 3) * q, (16 + 60) * q, (20 + w - 3) * q, (16 + 88) * q], fill=head + (255,)); d.line([20 * q, (16 + 90) * q, (20 + w) * q, (16 + 90) * q], fill=K, width=5 * q)
    d.text(((20 + w / 2) * q, (16 + 43) * q), title, font=fit(title, int(size * 1.05), 'Black'), fill=(255, 255, 255, 255), anchor='mm')
    for i, l in enumerate(lines):
        s_, c_ = (l, (36, 44, 66)) if isinstance(l, str) else l; d.text(((20 + w / 2) * q, (16 + 96 + 22 + lh * i + lh / 2 - 14) * q), s_, font=fit(s_, size, 'Bold'), fill=tuple(c_) + (255,), anchor='mm')
    return from_pil(im.resize((im.width // q, im.height // q), Image.LANCZOS))

@lru_cache(None)
def newsbar(tag, head, w=1000):
    """ニュース番組の下の帯（赤い札＋見出し）"""
    q = 2; h = 104; im = Image.new('RGBA', (w * q, (h + 16) * q)); d = ImageDraw.Draw(im); f1 = font(44 * q, 'Black'); tw = int(f1.getlength(tag)) + 56 * q
    d.rectangle([0, 8 * q, w * q, (h + 8) * q], fill=(14, 22, 52, 235)); d.rectangle([0, 8 * q, w * q, 14 * q], fill=(255, 255, 255, 255)); d.rectangle([0, 14 * q, tw, (h + 8) * q], fill=(214, 36, 48, 255))
    d.text((tw / 2, (14 + (h - 6) / 2 - 3) * q), tag, font=f1, fill=(255, 255, 255, 255), anchor='mm'); sz = int(min(46, (w * q - tw - 60 * q) / max(1, _wd(head)) / q)); d.text((tw + 30 * q, (14 + (h - 6) / 2 - 3) * q), head, font=font(sz * q, 'Bold'), fill=(255, 255, 255, 255), anchor='lm')
    return from_pil(im.resize((w, h + 16), Image.LANCZOS))
@lru_cache(None)
def pic(path, h=900):
    """素材フォルダの画像を小物として使う（ボス画像・スチルなど）。path は BlueArchive_素材 からの相対パス、h=高さ"""
    im = imread(os.path.join(ASSETS, path))
    if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    if im.shape[2] == 3: im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    k = h / im.shape[0]; return premul(cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC))

def _split_title(s, n=9):
    if len(s) <= n: return [s]
    for sep in ('、', '・', '！', '？', '　', ' '):
        i = s.find(sep, 2)
        if 2 < i < len(s) - 2: return [s[:i + (sep in '、！？')].strip(), s[i + 1:].strip()]
    m = re.search(r'[のをにがはで]', s[len(s) // 2 - 2:]); i = len(s) // 2 - 2 + m.end() if m else len(s) // 2; return [s[:i], s[i:]]
def _wd(s): return sum(.58 if ord(c) < 0x2000 else 1.0 for c in s)
@lru_cache(None)
def balance(s, n):
    """2 行になるセリフを、真ん中に近い句読点で折る（横型用。行末に 1〜2 文字だけ残るのを防ぐ）"""
    tot = sum(.55 if ord(c) < 0x2000 else 1.0 for c in s)
    if '\n' in s or tot <= n or tot > 2 * n: return s
    best = None; acc = 0.0; hira = lambda c: '\u3041' <= c <= '\u309f'
    for i, ch in enumerate(s[:-1]):
        acc += .55 if ord(ch) < 0x2000 else 1.0; nx = s[i + 1]
        if nx in core.NG or ch in '「『（' or acc > n or tot - acc > n: continue
        pen = 0 if ch in '、。！？　 …' else 8 if hira(ch) and not hira(nx) and nx not in '」』）' else 16      # 句読点 > かなの後ろ（言葉の切れ目らしい所）> その他
        if best is None or abs(acc - tot / 2) + pen < best[0]: best = (abs(acc - tot / 2) + pen, i + 1)
    return s[:best[1]].rstrip() + '\n' + s[best[1]:].lstrip() if best else s

class Short:
    tdur = 1.2; dir = 'ショート'; pan = .62     # 題字を出す秒数 / 書き出すフォルダ / セリフの合間の下の暗さ（S.pan = 1.0 で会話枠と同じ濃さ）
    def __init__(s, no, title, bgm=None, bgmvol=.8, bgmstart=0.0, lines=None, tag=None, accent=(36, 112, 214), hook=None):
        s.no, s.title = no, title; s.key = no.lower(); s.out = f'{no}_' + re.sub(r'[\\/:*?"<>|]', '', title).strip() + '.mp4'
        s.tl = TL({}, words=list(WORDS)); s.scenes = []; s.pos = {}; s.exs = {}; s.cams = [(0.0, None)]; s.fxs = []; s.narrs = []; s.bgms = []; s.tend = None
        s.tlines = lines or _split_title(title, 14 if WIDE else 9); s.tag = tag if tag is not None else (title if _wd(title) <= 11 else None); s.accent = accent; s.hook = hook; s.Y0 = Y0
        if bgm: s.bgm(bgm, bgmvol, bgmstart)
        s.tl.se('pon', .8, dt=.05); s.tl.wait(s.tdur)
    t = property(lambda s: s.tl.t)
    def export(s): return s.key, s.out, s.tl, s.frame
    thumb = True                               # 冒頭の題字のかわりに、サムネイルの絵（制作データ\サムネイル\<番号>.jpg）をそのまま出す（2026-12-25。ユーザーの案「サムネを動画に組み込む」）
    def _thumb(s):
        """冒頭に出すサムネイルの絵（画面の大きさの BGR）。絵のファイルがない回や、BA_NOTHUMB=1 のときは None（前の筆文字の題字になる）"""
        if not hasattr(s, '_th'):
            s._th = None; d = os.path.join(ROOT, '制作データ', 'サムネイル')
            if s.thumb and not os.environ.get('BA_NOTHUMB'):
                p = next((q for q in (os.path.join(d, '動画用', s.no + '.jpg'), os.path.join(d, s.no + '.jpg')) if os.path.exists(q)), None)
                if p:
                    im = cv2.imdecode(np.fromfile(p, np.uint8), 1)
                    if im is not None and (im.shape[1] > im.shape[0]) == WIDE: s._th = np.ascontiguousarray(cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC) if im.shape[:2] != (H, W) else im)
        return s._th
    # ---- 台本を書くための命令 ----
    def bgm(s, name, vol=.8, start=0.0, fi=.3): s.tl.bgm(name, vol, start=start, fi=fi, duck=.5); s.bgms.append(name)
    def bgm_stop(s, fo=.05): s.tl.bgm_stop(fo=fo)
    def words(s, *pairs): s.tl.WORDS[:0] = list(pairs)
    def bg(s, name, cx=.5, cy=.5, zoom=1.12, g=None, blur=0, place=None, cut='flash', keep=False, rain=0.0, snow=0.0):
        """場面（背景）を変える。keep=True で舞台のキャラを残す。place=左上に出す場所の名前。rain=雨の強さ（0〜1、雨音も入る）。snow=雪の強さ（0〜1、音はなし）"""
        if s.scenes and not keep: s.on()
        s.scenes.append(dict(t=s.t if s.scenes else 0.0, bg=name, cx=cx, cy=cy, zoom=zoom, g=g, blur=blur, place=place, cut=cut if s.scenes else None, rain=rain, snow=snow))
        if len(s.scenes) > 1: s.tl.wait(.25)
    def on(s, *whos, **over):
        """舞台に出すキャラ（左から順）。書かなかったキャラは退場。over: who=(x, y, F) / who=dict(at=(x, y, F), flip=True) / apart=True（2 人を左右に離す。真ん中にカードを出すとき）"""
        for w in s.pos:
            if w not in whos and s.pos[w][-1][1] is not None: s.pos[w].append((s.t, None))
        sls = SLOTS[max(1, len(whos))]
        if over.pop('apart', False) and len(whos) == 2: sls = [(SLOTS[3][0][0], sls[0][1], sls[0][2]), (SLOTS[3][2][0], sls[1][1], sls[1][2])]
        for w, sl in zip(whos, sls):
            use(w); p = list(sl) + [False, None]; o = over.get(w)                          # (x, y, F, 左右反転, シルエット色)
            if WIDE and not o: p[1] += CAST[w].get('low', 0) * p[2] / 114                    # cast.py の low=: 横型では顔を少し下げて、胸もとを会話枠にかける
            if isinstance(o, dict): p[:3] = o.get('at', p[:3]); p[3] = o.get('flip', False); p[4] = o.get('sil')
            elif o: p[:len(o)] = o
            if not s.pos.get(w) or s.pos[w][-1][1] != tuple(p): s.pos.setdefault(w, []).append((s.t, tuple(p)))
            s.exs.setdefault(w, [(0.0, rawex(w, None))])
    def off(s, *whos):
        for w in whos:
            if w in s.pos and s.pos[w][-1][1] is not None: s.pos[w].append((s.t, None))
    def face(s, **ex):
        for w, e in ex.items(): use(w); s.exs.setdefault(w, [(0.0, rawex(w, None))]).append((s.t, rawex(w, e)))
    def _cam(s, v, t=None):
        t = s.t if t is None else t
        if v and len(s.cams) >= 2 and s.cams[-1][1] is None and t - s.cams[-1][0] < .6 and s.cams[-2][1] and s.cams[-2][1]['who'] == v['who'] and s.cams[-2][1]['mood'] == v['mood']: s.cams.pop(); return
        s.cams.append((t, v))
    def close(s, who, mood='blue', shout=False): use(who); s._cam(dict(who=who, mood=mood, shout=shout))
    def wide(s): s._cam(None)
    def say(s, who, text, ex=None, face=None, inner=False, shout=False, close=False, mood=None, slam=None, se=None, emote=None, shake=None, gap=.3, **kw):
        """セリフ。ex=その人の表情、face={ほかの人: 表情}、shout=叫び（寄り＋集中線＋揺れ）、close=寄り、inner=心の声、slam=同時に出す大きな文字、se=効果音、emote=感情マーク"""
        use(who); s.tl.V[who] = CAST[who]['voice']
        if WIDE and sum(.55 if ord(c) < 0x2000 else 1.0 for c in text.replace('\n', '')) > 2 * LAY['dlg']['chars'] - (2 if inner else 0): print('長すぎるセリフ（3 行になります）:', text[:24])
        if ex: s.face(**{who: ex})
        if face: s.face(**face)
        cam = shout or close
        if cam: s._cam(dict(who=who, mood=mood or ('red' if shout else 'blue'), shout=bool(shout)))
        if slam: s.slam(slam)
        if se: s.se(se)
        if emote: s.emote(who, emote)
        if shake or shout: s.shake(shake or 20)
        if shout: kw.setdefault('di', 1.2)
        if inner: kw['inner'] = True
        if CAST[who].get('words') and any(a in text for a, _ in CAST[who]['words']): kw.setdefault('words', tuple(CAST[who]['words']))      # 口ぐせの読み替え（ホシノの「うへ」など）
        L = s.tl.say(who, text, gap=gap, **kw)
        if cam: s._cam(None, L['t1'] + min(gap, .12))
        return L
    def pause(s, d): s.tl.wait(d)
    def se(s, name, vol=1.0, dt=0.0): s.tl.se(name, vol, dt=dt)
    def shake(s, amp=22, dur=.45, dt=0.0): s.fxs.append((s.t + dt, 'shake', dict(amp=amp, dur=dur)))
    def flash(s, col=(255, 255, 255), dur=.22, dt=0.0): s.fxs.append((s.t + dt, 'flash', dict(col=col, dur=dur)))
    def slam(s, text, col='white', pos='top', dur=1.3, size=None, rot=-5, dt=0.0, se='impact', x=None):
        """大きな筆文字を叩きつける。pos: top / mid / low または y 座標"""
        s.fxs.append((s.t + dt, 'slam', dict(text=text, col=col, y=LAY['slam'].get(pos, pos), dur=dur, size=size or int(min(LAY['ssz'][0], LAY['ssz'][1] / max(1, _wd(text)))), rot=rot, x=CX if x is None else x)))
        if se: s.tl.se(se, .8, dt=dt)
    def emote(s, who, kind, dur=1.3, dt=0.0, se='pop'):
        """感情マーク: ！ ？ ！？ … ♪ ♡ / 汗 怒 ☆ ガーン Zzz"""
        s.fxs.append((s.t + dt, 'emote', dict(who=who, kind=kind, dur=dur)))
        if se: s.tl.se(se, .6, dt=dt)
    def label(s, text, x=None, y=None, bg=(36, 112, 214), fg=(255, 255, 255), size=46, dur=2.0, rot=0.0, dt=0.0):
        s.fxs.append((s.t + dt, 'label', dict(text=text, x=LAY['label'][0] if x is None else x, y=LAY['label'][1] if y is None else y, bg=bg, fg=fg, size=size, dur=dur, rot=rot)))
    def prop(s, fn, x=None, y=None, sc=1.0, rot=0.0, dur=2.0, dt=0.0, bob=True, front=True, args=()):
        """小物の絵を出す。fn は乗算済み BGRA を返す関数（art.omurice_card、kit.card など）、args はその引数"""
        s.fxs.append((s.t + dt, 'prop', dict(fn=fn, args=tuple(args), x=LAY['prop'][0] if x is None else x, y=LAY['prop'][1] if y is None else y, sc=sc, rot=rot, dur=dur, bob=bob)))
    def news(s, tag, head, dur=4.0, y=None, dt=0.0, se='SE_News_01'):
        """ニュースの帯を出す（tag=赤い札の文字、head=見出し）"""
        s.fxs.append((s.t + dt, 'news', dict(tag=tag, head=head, dur=dur, y=LAY['news'][0] if y is None else y)))
        if se: s.tl.se(se, .6, dt=dt)
    def narr(s, text, dur=None, wait=True):
        d = dur or max(1.6, len(text) * .1 + .9); s.narrs.append((s.t, s.t + d, text, 'narr'))
        if wait: s.tl.wait(d + .15)
    def choice(s, text, dur=1.5):
        """先生の返事を選択肢の枠で出す（声なし）"""
        s.narrs.append((s.t, s.t + dur, text, 'choice')); s.tl.se('click', .9); s.tl.wait(dur + .1)
    def black(s, dur=.6, col=(0, 0, 0)): s.fxs.append((s.t, 'black', dict(dur=dur, col=col))); s.tl.wait(dur)
    def end(s, pause=.9, card=2.5):
        s.tl.wait(pause); s.tend = s.t; s.tl.bgm_stop(fo=1.2); s.tl.wait(card); s.tl.finish()
        for i, c in enumerate(s.scenes):                                                                    # 雨の場面には雨音
            if c.get('rain'): s.tl.loop('UI_FX_BG_Rain_SemiIndoor_L', c['t'], s.scenes[i + 1]['t'] if i + 1 < len(s.scenes) else s.tend + .8, .5 * c['rain'], fi=.8, fo=.8)
        return s
    # ---- 描画 ----
    @staticmethod
    def _at(lst, t):
        v = None
        for a in lst:
            if a[0] <= t: v = a
            else: break
        return v
    def spoken(s, t):
        for L in s.tl.lines:
            if L['t0'] <= t < L['t1'] + .15: return L
        return None
    def _draw(s, f, w, x, y, F, flip, t, alpha=1.0, g=None, blink=True, sil=None):
        if CH[w].get('doodle'):
            sc = F / 150 * .42; im = doodle(flip); put(f, im, x - 12 * sc * (-1 if flip else 1), y + 226 * sc, sc, alpha=alpha); return
        sprite(f, w, s._at(s.exs[w], t)[1], x, y, F=F, flip=flip, t=t if blink else None, alpha=alpha, g=g, sil=sil)
    def _stage(s, f, t, L, P):
        spk = L['who'] if L else None; st = []
        for w, lst in s.pos.items():
            i = max([k for k, a in enumerate(lst) if a[0] <= t], default=None)
            if i is None: continue
            t0, p = lst[i]; prev = lst[i - 1][1] if i > 0 else None; te = t - t0
            if p is None:
                if prev is None or te > .2: continue
                st.append((w, prev, 1 - te / .2, 0.0)); continue
            if prev is None: side = -1 if p[0] < CX else 1; st.append((w, (p[0] + side * 260 * (1 - eout(te / .35)), p[1], p[2], p[3], p[4]), ramp(te, 0, .18), te))
            else: u = eout(te / .35); st.append((w, (lerp(prev[0], p[0], u), lerp(prev[1], p[1], u), lerp(prev[2], p[2], u), p[3], p[4]), 1.0, te))
        onst = [w for w, *_ in st]; st.sort(key=lambda a: (-int(CAST[a[0]].get('back', 0)), a[0] == spk and not CAST[a[0]].get('back', 0)))      # back=1,2…（大きいほど奥）。奥の人は、話していても前に出さない      # 話している人を手前に。翼の大きい人（cast.py の back=True）は、いつも奥に描く
        for w, (x, y, F, flip, sil), al, te in st:
            talk = w == spk or (L is not None and w in L.get('also', ())); yy = y + (hop(t, L['t0'], 14) if talk else 0); FF = F * (1.04 if talk else 1.0)      # also=いっしょに話している人（say(..., also=('plana',))。2 人で声をそろえるセリフ用）
            s._draw(f, w, x, yy, FF, flip, t, al, None if (talk or spk not in onst) else DIM, sil=sil); P[w] = (x, yy, FF)
    def _close(s, t, cam, L, P):
        bgc, lc = MOOD[cam['mood']]; f = canvas(bgc); Yq, Xq = np.ogrid[:H // 4, :W // 4]; cx, cy, F0, inner = LAY['close']; g = np.clip(1 - np.hypot(Xq * 4 - cx, Yq * 4 - (cy - 20)) / 1150, 0, 1) ** 1.5
        if sum(bgc) < 380: addlight(f, cv2.resize(cv2.merge([g * (40 + bgc[2] * .6), g * (30 + bgc[1] * .6), g * (30 + bgc[0] * .6)]).astype(np.uint8), (W, H)))
        speedlines(f, t, cx, cy, inner, .72 if cam['shout'] else .5, lc, 88); w = cam['who']; sh = cam['shout']
        jx, jy = (6 * math.sin(t * 41), 5 * math.sin(t * 37)) if sh else (0.0, 0.0); F = F0 + (9 * math.sin(t * 9) if sh else 0); y = cy + (hop(t, L['t0'], 10) if L and L['who'] == w else 0)
        s._draw(f, w, cx + jx, y + jy, F, False, t, 1.0, None, blink=not sh); P[w] = (cx, y, F); return vignette(f, .3)
    def _emote(s, f, t, d, a, P):
        if a['who'] not in P or d >= a['dur']: return
        x, y, F = P[a['who']]; ex, ey = min(W - 120, max(120, x + .98 * F)), max(LAY['emin'], y - 1.28 * F); k = a['kind']; al = 1 - ramp(d, a['dur'] - .25, a['dur'])
        if k == '汗':
            for i, ph in enumerate((0.0, .45)): v = (d * 1.4 + ph) % 1.0; put(f, art.sweat(int(F * .42)), ex - i * F * .5 + 30 * v, ey + F * .25 + 90 * v, 1.0, rot=-25, alpha=math.sin(v * math.pi) * al)
        elif k == '怒': put(f, anger(int(F * .8)), ex - F * .15, ey + F * .2, back(d / .18) * (1 + .08 * math.sin(t * 22)), alpha=al)
        elif k == '☆': sparkles(f, t * 1.3, [(x - 1.2 * F, y - .9 * F, int(F * .28), .0), (x + 1.25 * F, y - .7 * F, int(F * .24), .35), (x + .9 * F, y + .9 * F, int(F * .2), .7), (x - 1.0 * F, y + .8 * F, int(F * .18), .2)], (255, 246, 200), al)
        elif k == 'ガーン': put(f, gloom(), x, y - 1.35 * F, F / 150, alpha=ramp(d, 0, .15) * al)
        elif k == 'Zzz':
            for i in range(3): v = (d * .6 + i / 3) % 1.0; paste(f, text('Z', int(F * (.3 + .12 * i)), (255, 255, 255), 'Black', stroke=4, scolor=(40, 60, 120)), ex + 40 * i + 30 * v, ey - 40 * i - 70 * v, math.sin(v * math.pi) * al, 'mm')
        else: put(f, art.bubble(k, int(F * .78), (200, 40, 50) if '！' in k else (60, 70, 100)), ex, ey, back(d / .18), alpha=al)
    def frame(s, t):
        sc = [c for c in s.scenes if c['t'] <= t][-1]; L = s.spoken(t); cam = s._at(s.cams, t)[1]; P = {}
        if cam: f = s._close(t, cam, L, P)
        else:
            f = bgview(sc['bg'], sc['cx'], sc['cy'], sc['zoom'] * (1 + .035 * ease((t - sc['t']) / 9)), blur=sc['blur'])
            if sc['g'] is not None: f = grade(f, sc['g'])
            s._stage(f, t, L, P)
            if sc.get('rain'): rain(f, t, sc['rain'])
            if sc.get('snow'): snow(f, t, sc['snow'])
            f = vignette(f, .22)
        dx = dy = 0.0; fl = []
        for t0, kind, a in s.fxs:
            d = t - t0
            if d < 0: continue
            if kind == 'slam' and d < a['dur']:
                c, ac = SLAMCOL[a['col']]; put(f, art.brush(a['text'], a['size'], c, accent=ac, rot=a['rot']), a['x'], a['y'], 1 + 1.7 * (1 - eout(d / .13)), alpha=min(1, d / .05) * (1 - ramp(d, a['dur'] - .25, a['dur'])))
            elif kind == 'emote': s._emote(f, t, d, a, P)
            elif kind == 'label' and d < a['dur']: put(f, label(a['text'], a['size'], a['bg'], a['fg']), a['x'], a['y'] + 4 * math.sin(t * 3), back(d / .2), a['rot'], alpha=1 - ramp(d, a['dur'] - .2, a['dur']))
            elif kind == 'prop' and d < a['dur']: put(f, a['fn'](*a['args']), a['x'], a['y'] + (6 * math.sin(t * 2.2) if a['bob'] else 0), a['sc'] * back(d / .3), a['rot'] + (1.5 * math.sin(t * 1.6) if a['bob'] else 0), alpha=1 - ramp(d, a['dur'] - .2, a['dur']))
            elif kind == 'news' and d < a['dur']: nw = LAY['news'][1]; paste(f, newsbar(a['tag'], a['head'], nw), lerp(-nw, (W - nw) / 2, eout(d / .3)), a['y'], 1 - ramp(d, a['dur'] - .25, a['dur']), 'lm')
            elif kind == 'shake': x_, y_ = shake(t, t0, a['dur'], a['amp']); dx += x_; dy += y_
            elif kind == 'flash' and d < a['dur']: fl.append(((1 - d / a['dur']) * .7, a['col']))
            elif kind == 'black' and d < a['dur']: fl.append((min(1, d / .12, (a['dur'] - d) / .12), a['col']))
        f = shift(f, dx, dy, 1.02 if (dx or dy) else 1.0)
        for al_, col_ in fl: f = fade(f, al_, col_)
        if sc['cut'] == 'flash' and t - sc['t'] < .2: f = fade(f, 1 - (t - sc['t']) / .2, (255, 252, 240))
        elif sc['cut'] == 'fade' and t - sc['t'] < .5: f = fade(f, 1 - (t - sc['t']) / .5, (0, 0, 0))
        if sc['place'] and .25 < t - sc['t'] < 3.0:
            a = pulse(t - sc['t'], .25, 3.0, .25, .35); tx = text(sc['place'], 40, (255, 255, 255), 'Bold'); px, py = LAY['place']; paste(f, plate(tx.shape[1] + 44, 78, 14, (10, 16, 34, 200), (120, 205, 255, 255), 3), px, py, a); paste(f, tx, px + 14, py + 8, a)
        T = s.tdur; th = s._thumb(); card = 0.0      # card = 冒頭のサムネイルの絵の濃さ（出ている間は、下の暗い帯をかけない）
        if t < T + .3 and not getattr(s, 'cold', False) and th is not None:                                 # 冒頭: サムネイルの絵をそのまま出し、最後に場面へ切りかえる
            a = 1 - ramp(t, T - .05, T + .25); card = a; f = th.copy() if a >= .999 else cv2.addWeighted(th, a, f, 1 - a, 0)
            if s.hook: paste(f, text(s.hook, 46, (255, 236, 150), 'Bold', stroke=4, scolor=(14, 22, 48)), CX, LAY['hook'], a * ramp(t, .15, .35), 'mm')
        elif t < T + .3 and not getattr(s, 'cold', False):                                                  # 題字（サムネイルの絵がない回）
            a = 1 - ramp(t, T - .15, T + .25); f = fade(f, .5 * a, (8, 14, 36)); n = len(s.tlines); ty, tg = LAY['ty'], LAY['tgap']
            for i, ln in enumerate(s.tlines):
                sz = int(min(LAY['tsz'][0], LAY['tsz'][1] / max(1, _wd(ln)))); put(f, art.brush(ln, sz, (255, 255, 255), accent=s.accent, rot=-4), CX, ty + (i - (n - 1) / 2) * tg, 1 + .35 * (1 - eout((t - .08 * i) / .25)), alpha=a * ramp(t, .08 * i, .08 * i + .1))
            if s.hook: paste(f, text(s.hook, 46, (255, 236, 150), 'Bold', stroke=4, scolor=(14, 22, 48)), CX, ty + n * tg / 2 + 70, a * ramp(t, .3, .5), 'mm')
        end = s.tend is not None and t >= s.tend
        if s.tag and not end: put(f, label(s.tag, 38, s.accent), LAY['tag'][0] + label(s.tag, 38, s.accent).shape[1] / 2, LAY['tag'][1], 1.0, alpha=ramp(t, T - .1, T + .2))
        if not end:
            Ld, tt = s.tl.cur(t)
            if s.pan >= 1.0:                                                 # S.pan = 1.0 の回: 会話枠やテロップが出入りする一瞬も、下を暗いままにする（顔を下げた立ち絵の体を見せない）
                cov = max([min(1, tt / .1) if Ld and not Ld.get('hide') else 0.0] + [pulse(t, t0, t1, .15, .2) * .9 for t0, t1, _, k in s.narrs if k == 'narr' and t0 <= t < t1])
                if cov < 1: paste(f, core._panel(s.Y0), 0, s.Y0 - 110, (1 - cov) * (1 - card))
            elif not Ld and not any(t0 <= t < t1 and k == 'narr' for t0, t1, _, k in s.narrs): paste(f, core._panel(s.Y0), 0, s.Y0 - 110, s.pan * (1 - card))      # セリフの合間も下を暗くしておく
            if Ld and not Ld.get('hide'):                                    # hide=True のセリフは、声だけ（会話の枠を出さない。チャット画面や無声映画ふうの回で使う）
                c = CH[Ld['who']]; inner = Ld.get('inner'); tx_ = balance(Ld['text'], LAY['dlg']['chars'] - (2 if inner else 0)) if WIDE else Ld['text']
                dialog(f, Ld.get('name', c['name']), '（心の声）' if inner else Ld.get('sub', '' if 'name' in Ld else c['sub']), ('『' + tx_.replace('\n', '\n　') + '』') if inner else tx_, tt, alpha=min(1, tt / .1), y0=s.Y0,
                                                              ncol=(150, 226, 255) if c.get('doodle') else (255, 255, 255), bcol=(196, 224, 255) if inner else (255, 255, 255), **LAY['dlg'])
            for t0, t1, tx, kind in s.narrs:
                if not (t0 <= t < t1): continue
                a = pulse(t, t0, t1, .15, .2)
                if kind == 'choice':
                    cy_, cw = LAY['choice']; b = wrap(tx, cw); nl = b.count('\n'); im = text(b, 46 if nl else 48, (30, 60, 120), 'Bold', align='c', lh=1.4); w_ = min(W - 40, max(620, im.shape[1] + 120))
                    paste(f, plate(w_, 124 + 66 * nl, 22, (246, 250, 255, 240), (90, 170, 255, 255), 5), CX, cy_, a, 'mm'); paste(f, im, CX, cy_ - 2, a, 'mm')
                else:
                    ny, nw, ns = LAY['narr']; b = wrap(balance(tx, nw) if WIDE else tx, nw); im = text(b, ns, (255, 255, 255), 'Bold', stroke=4, scolor=(14, 22, 48), shadow=5, align='c', lh=1.5); paste(f, core._panel(s.Y0), 0, s.Y0 - 110, a * .9); paste(f, im, CX, ny, a, 'mm')
        else:                                                                                               # おわりの札
            a = ramp(t, s.tend, s.tend + .45); f = fade(f, a, NAVY); b = ramp(t, s.tend + .35, s.tend + .75); n = len(s.tlines); ey, eg = LAY['endy'], LAY['endgap']
            for i, ln in enumerate(s.tlines): sz = int(min(LAY['endsz'][0], LAY['endsz'][1] / max(1, _wd(ln)))); put(f, art.brush(ln, sz, (255, 255, 255), accent=s.accent, rot=-3), CX, ey + (i - (n - 1) / 2) * eg, 1.0, alpha=b)
            paste(f, text('おしまい', 44, (200, 214, 240), 'Bold'), CX, ey + n * eg / 2 + 90, b, 'mm'); paste(f, text(s.credits(), 26, (236, 240, 250), 'Bold', stroke=3, scolor=(20, 24, 40), align='c', lh=1.5), CX, LAY['cred'][0], b, 'mm')
        for t0, kind, a in s.fxs:                                                                           # 幕の札・あとから出す題字（ロング用）
            if kind == 'title' and 0 <= t - t0 < a['dur'] and th is not None:                                # あとから出す題字も、サムネイルの絵にする
                d = t - t0; al = pulse(d, 0, a['dur'], .2, .45); f = cv2.addWeighted(th, al, f, 1 - al, 0); continue
            if kind == 'title' and 0 <= t - t0 < a['dur']:
                d = t - t0; al = pulse(d, 0, a['dur'], .2, .45); f = fade(f, .72 * al, (8, 14, 36)); n = len(s.tlines); ty, tg = LAY['ty'], LAY['tgap']
                for i, ln in enumerate(s.tlines):
                    sz = int(min(LAY['tsz'][0], LAY['tsz'][1] / max(1, _wd(ln)))); put(f, art.brush(ln, sz, (255, 255, 255), accent=s.accent, rot=-4), CX, ty + (i - (n - 1) / 2) * tg, 1 + .35 * (1 - eout((d - .08 * i) / .25)), alpha=al * ramp(d, .08 * i, .08 * i + .1))
            if kind == 'chapter' and 0 <= t - t0 < a['dur']:
                d = t - t0; al = pulse(d, 0, a['dur'], .3, .35); f = fade(f, al, NAVY); b = al * ramp(d, .25, .5)
                if a['sub']: paste(f, text(a['sub'], 40, (150, 205, 255), 'Bold', ls=6), CX, H / 2 - 120, b, 'mm')
                put(f, art.brush(a['text'], int(min(120, 1300 / max(1, _wd(a['text'])))), (255, 255, 255), accent=s.accent, rot=-3), CX, H / 2 + 10, 1.0, alpha=b)
        if th is None or getattr(s, 'cold', False): f = fade(f, 1 - ramp(t, 0, .3))                           # サムネイルの絵で始まる回は、最初のコマから絵を出す（黒から明るくしない）
        return fade(f, ramp(t, s.tl.end - .6, s.tl.end - .1))
    def credits(s):
        vs = []
        for L in s.tl.lines:
            n = s.tl.V[L['who']][0]
            if not L.get('mute') and n not in vs: vs.append(n)
        vl = ['VOICEVOX:' + v for v in vs]; per = LAY['cred'][1]; rows = [' / '.join(vl[i:i + per]) for i in range(0, len(vl), per)]; bs = []
        for b in s.bgms:
            n = re.sub(r'^Theme_\d+_', '', b)
            if n not in bs: bs.append(n)
        if bs: rows.append('♪ ' + ' / '.join(bs) + '（ブルーアーカイブ）')
        return '\n'.join(rows + ['ブルーアーカイブ 非公式ファン動画'])
    def script_md(s):
        o = [f'# {s.no} {s.title}', '', f'長さ {s.tl.end:.1f} 秒', '']
        for L in s.tl.lines: o.append(f"- **{L.get('name', CH[L['who']]['name'])}**{'（心の声）' if L.get('inner') else ''}：{L['text'].replace(chr(10), '')}")
        return '\n'.join(o) + '\n'

class Long(Short):
    """ロング（横型 1920x1080）。台本の書き方は Short と同じ。モジュール名を l01 のように l で始めると run.py が横型にする"""
    tdur = 2.6; dir = 'ロング'; pan = 1.0       # ロングは、セリフの合間も下を会話枠と同じ濃さで暗くする（会話枠が出ていない間に、立ち絵の下のほうが目立たないように）
    def __init__(s, *a, cold=False, **k):
        """cold=True で、最初の題字を出さずに始める（導入のあと S.titlecard() で出す）"""
        if cold: s.tdur = .4; s.cold = True
        super().__init__(*a, **k)
    def titlecard(s, dur=3.2, se='impact'):
        """題字をここで出す（cold=True のとき。場面は暗くなって題字が出る）"""
        s.fxs.append((s.t, 'title', dict(dur=dur)))
        if se: s.tl.se(se, .8, dt=.05)
        s.tl.wait(dur)
    def badge(s, text=None, col=(40, 40, 52), dur=150.0, size=36):
        """右上に出しっぱなしにする札（メーター・残り数など）。次の badge で差し替わる。text=None で消す"""
        if getattr(s, '_bd', None): t0, a = s._bd; a['dur'] = max(.3, min(a['dur'], s.t - t0))
        s._bd = None
        if text: s.label(text, W - 50 - label(text, size, col).shape[1] / 2, 76, col, dur=dur, size=size); s._bd = (s.fxs[-1][0], s.fxs[-1][2])
    def chapter(s, text, sub=None, dur=2.6):
        """幕の変わり目の札（紺の画面に筆文字）。このあとすぐ S.bg(...) で場面を変える"""
        s.on(); s.fxs.append((s.t, 'chapter', dict(text=text, sub=sub, dur=dur))); s.tl.se('pon', .6, dt=.3); s.tl.wait(dur - .45)

def check(mod):
    """できた mp4 からコマを抜いて一覧にし、音量も見る -> <CACHE>/<key>_check.jpg"""
    p = os.path.join(core.outdir(mod), mod.OUT); info = subprocess.run([FF, '-hide_banner', '-i', p], capture_output=True, text=True, encoding='utf-8', errors='replace').stderr
    dur = sum(float(x) * k for x, k in zip(re.search(r'Duration: (\d+):(\d+):([\d.]+)', info).groups(), (3600, 60, 1))); n, per, sw = (30, 6, 360) if WIDE else (16, 8, 270); ims = []
    for i in range(n):
        t = dur * (i + .5) / n; raw = subprocess.run([FF, '-v', 'error', '-ss', f'{t:.2f}', '-i', p, '-frames:v', '1', '-vf', f'scale={sw}:-1', '-f', 'image2pipe', '-vcodec', 'png', '-'], capture_output=True).stdout
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 1); cv2.putText(im, f'{t:.1f}', (6, 22), 0, .6, (0, 0, 0), 4); cv2.putText(im, f'{t:.1f}', (6, 22), 0, .6, (0, 255, 255), 1); ims.append(im)
    out = os.path.join(CACHE, mod.KEY + '_check.jpg'); cv2.imencode('.jpg', np.vstack([np.hstack(ims[i:i + per]) for i in range(0, n, per)]), [1, 86])[1].tofile(out)
    a = np.frombuffer(subprocess.run([FF, '-v', 'error', '-i', p, '-ac', '2', '-ar', '44100', '-f', 'f32le', '-'], capture_output=True).stdout, np.float32).reshape(-1, 2)
    rms = [20 * np.log10(max(1e-5, np.sqrt((a[i:i + 88200] ** 2).mean()))) for i in range(0, len(a), 88200)]
    print(f'{os.path.basename(p)} | {dur:.1f}s | {os.path.getsize(p) / 1048576:.1f} MiB | peak {np.abs(a).max():.2f} | rms dB/2s: ' + ' '.join(f'{r:.0f}' for r in rms)); print(out)
