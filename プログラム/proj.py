# 台本（JSON）を、動画エンジン（制作データ\ショート の kit.py）の命令に直す。
#   worker.py（見本の絵・声の試聴）と job.py（動画の書き出し）が、この build() を使う。
#   台本の形は README.md の「台本ファイルの中身」を見ること。
import os, sys, json, re

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import paths, compat, voices, subs                                    # 場所（paths.py）と、素材や声のソフトが足りないときの代わり（compat.py）、字幕の見た目（subs.py）

ENGINE = paths.ENGINE                                                 # kit.py / core.py / cast.py のある場所
CACHE = paths.CACHE                                                   # 声・コマ・見本の絵の置き場（消しても作り直せる）
SCRIPTS = paths.SCRIPTS                                               # 保存した台本（JSON）
OUT = paths.OUT                                                       # できた動画とサムネイルの置き場
def vdir(pid): return os.path.join(SCRIPTS, f'{pid}_声')              # 行に割り当てた音声ファイルの置き場（台本ごと）
LOWV = dict(kaede=110, mimori=90, shinon=130, mai=110, eimi=230, tomoe=90, marina=90, eri=100, haruna=90, kanna=90)      # 縦型で、顔を下げて体を会話枠にかける人（cast.py の low= のほかに。relay.py と同じ表）

def setup(wide):
    """エンジンを読み込む前に呼ぶ。画面の向きは、読み込んだあとでは変えられない（1 プロセスにつき 1 つ）"""
    if wide: os.environ['BA_WIDE'] = '1'
    else: os.environ.pop('BA_WIDE', None)
    os.environ['BA_CACHE'] = CACHE
    os.makedirs(os.path.join(CACHE, 'voice'), exist_ok=True)
    for p in (HERE, ENGINE):
        if p not in sys.path: sys.path.insert(0, p)

def load(path):
    with open(path, encoding='utf-8') as f: return compat.alias_rows(json.load(f))

def looks():
    """場面の色あい（名前 -> core.G の値）"""
    from core import G
    return {'': None, 'sunset': G(1.0, (1.08, .94, .82)), 'warm': G(1.06, (1.04, 1.0, .93), (.012, .006, 0), 1.03), 'night': G(.5, (.52, .58, .86), (0, 0, .03), 1.12),
            'cold': G(.38, (.78, .84, 1.0), (0, 0, .02), 1.12), 'dark': G(.0, (.34, .36, .42), (0, 0, 0), 1.1), 'past': G(.3, (1.05, .98, .86), (.02, .012, 0), 1.0), 'mono': G(0.0, (.97, .97, .97), (0, 0, 0), 1.14)}

def width(s): return sum(.55 if ord(c) < 0x2000 else 1.0 for c in s.replace('\n', ''))

# ---------- サムネイル（動画の最初のコマにもなる） ----------
#   字は、太い明朝（白い字＋紺のふち＋その回の色の外ぶち）。制作データ\ショート\道具\thumbs.py と同じ作り（2026-12-25 にユーザーが選んだ書体）。
def thumb_path(P): return os.path.join(OUT, f"{P.get('id') or 'U000'}_サムネイル.jpg")

def attach_thumb(S, P):
    """冒頭に出すサムネイルの絵を S に持たせる。絵のファイルがまだなければ、前の筆文字の題字になる"""
    import numpy as np, cv2, core
    S._th = None; p = thumb_path(P)
    if P.get('thumb_open', True) and os.path.exists(p):
        im = cv2.imdecode(np.fromfile(p, np.uint8), 1)
        if im is not None and (im.shape[1] > im.shape[0]) == (core.W > core.H): S._th = np.ascontiguousarray(im if im.shape[:2] == (core.H, core.W) else cv2.resize(im, (core.W, core.H), interpolation=cv2.INTER_CUBIC))

def _letter(f, rows, accent):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    mincho = compat.mincho
    im = Image.fromarray(f[:, :, ::-1].copy()); sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh); cx = im.width // 2
    for s, y, sz in rows: sd.text((cx + sz // 28, y + sz // 12), s, font=mincho(sz), fill=(4, 8, 24, 200), anchor='mm', stroke_width=sz // 7, stroke_fill=(4, 8, 24, 200))
    sh = sh.filter(ImageFilter.GaussianBlur(10)); im.paste(sh, (0, 0), sh); d = ImageDraw.Draw(im); ac = tuple(min(255, int(c * .75 + 255 * .25)) for c in accent)
    for s, y, sz in rows: d.text((cx, y), s, font=mincho(sz), fill=ac, anchor='mm', stroke_width=sz // 7, stroke_fill=ac)
    for s, y, sz in rows: d.text((cx, y), s, font=mincho(sz), fill=(12, 18, 44), anchor='mm', stroke_width=sz // 11, stroke_fill=(12, 18, 44))
    for s, y, sz in rows: d.text((cx, y), s, font=mincho(sz), fill=(255, 255, 255), anchor='mm')
    return np.ascontiguousarray(np.array(im)[:, :, ::-1])

def _pick(S, end):
    """サムネイルにするコマ: 登場人物がいちばん多く並んでいて、前のほうにある所"""
    def at(lst, t):
        v = None
        for a in lst:
            if a[0] <= t: v = a
        return v
    def busy(t):
        c = at(S.cams, t)
        return bool(c and c[1]) or any(k in ('chapter', 'title', 'black') and t0 - .3 <= t < t0 + a.get('dur', 0) + .6 for t0, k, a in S.fxs)
    best = None
    for t in [L['t0'] + min(.7, (L['t1'] - L['t0']) * .4) for L in S.tl.lines if not L.get('mute') or L.get('quiet')]:      # quiet = 声なしで作るセリフ（絵には出る）
        if t < S.tdur + .5 or (S.tend is not None and t > S.tend - .5) or busy(t): continue
        n = sum(1 for w, l in S.pos.items() if (at(l, t) or (0, None))[1] is not None); sc = min(n, 4) + (.4 if 2 <= n <= 3 else 0) - abs(t / end - .35) * .6
        if best is None or sc > best[0]: best = (sc, t)
    return best[1] if best else min(end * .3, max(S.tdur + .5, end - 3))

def make_thumb(S, P, marks, save=True):
    """サムネイルを作る。返すもの: (絵 BGR, 使ったコマの秒)。thumb_row（行の番号）があれば、その行のコマを使う"""
    import numpy as np, cv2, core, kit
    W, H = core.W, core.H; wide = W > H; row = P.get('thumb_row'); t = None
    if isinstance(row, int) and 0 <= row < len(marks) and marks[row]:
        m = marks[row]; t = m['t0'] + min(.7, (m['t1'] - m['t0']) * .4) if 't0' in m else m['t']
    if t is None: t = _pick(S, S.tl.end)
    t = max(t, .4); keep = (S.tl.cur, S.narrs, S.tag, S.pan, getattr(S, '_th', None)); had = 'cold' in S.__dict__; old = S.__dict__.get('cold'); places = [c['place'] for c in S.scenes]
    S.tl.cur = lambda t, hold=.7: (None, 0); S.narrs = []; S.tag = None; S.pan = 0; S._th = None; S.cold = True          # 会話枠・札・題字を出さずに描く
    fxs = S.fxs; S.fxs = [a for a in fxs if a[1] not in ('emote', 'slam', 'label', 'news', 'shake', 'flash')]              # 感情マークや大きな文字も、サムネイルには入れない
    for c in S.scenes: c['place'] = None
    try: f = S.frame(t).copy()
    finally:
        S.tl.cur, S.narrs, S.tag, S.pan, S._th = keep; S.fxs = fxs
        if had: S.cold = old
        else: del S.cold
        for c, pl in zip(S.scenes, places): c['place'] = pl
    lines = list(S.tlines); n = len(lines)
    if wide: y0, y1 = 520, 1080; ys = [905] if n == 1 else [800, 960]; mw, ms = 1760, 168
    else: y0, y1 = 800, 1480; ys = [1330] if n == 1 else [1240, 1420] if n == 2 else [1170, 1330, 1490]; mw, ms = 1000, 150
    g = np.clip((np.arange(H, dtype=np.float32) - y0) / (y1 - y0), 0, 1)[:, None, None] ** .8 * .86
    f = (f * (1 - g) + np.array((44, 18, 10), np.float32) * g).astype(np.uint8)                      # 下を紺色に落として、題名を読みやすくする
    yy = ys[:n] if len(ys) >= n else [ys[0] + i * 150 for i in range(n)]
    f = _letter(f, [(ln, y, int(min(ms * .86, mw * .93 / max(1.0, kit._wd(ln))))) for ln, y in zip(lines, yy)], S.accent)
    if save:
        p = thumb_path(P); os.makedirs(os.path.dirname(p), exist_ok=True); cv2.imencode('.jpg', f, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(p)
    return f, t

def build(P):
    """台本 P から、エンジンの台本オブジェクト S を組み立てる。
       返すもの: (S, marks, warns)。marks[i] = i 行めの見本にちょうどよい秒などの情報、warns = 気づいたこと（文字列の並び）"""
    import kit, core
    from kit import Short, Long, CAST
    compat.install()                                                   # 素材や声のソフトが足りなくても動くように、エンジンの一部を差しかえる
    wide = bool(P.get('wide')); warns = []; LK = looks(); DEFAULT_BG = compat.default_bg()
    warns += subs.apply(P.get('sub'))                                  # 字幕（会話の枠）の見た目: 字体・形・色（決めていなければ、エンジンのまま）
    dead = set(x for x in os.environ.get('BA_DEAD', '').split(',') if x)      # この PC で使えない声のソフト（server.py が調べて知らせる）
    novoice = bool(P.get('novoice')); vmap = compat.voice_map(); vd = vdir(P.get('id') or 'U000'); deadhit = []
    title = (P.get('title') or '無題').strip() or '無題'; tl = [x.strip() for x in (P.get('lines') or []) if x and x.strip()]
    bgm0 = P.get('bgm') or None
    if bgm0 and not compat.bgm_path(bgm0): warns.append(f'BGM「{bgm0}」が見つかりません。BGM なしにしました'); bgm0 = None
    kw = dict(bgm=bgm0, bgmvol=float(P.get('bgmvol') or .8), tag=(P.get('tag') or ''), accent=tuple(int(x) for x in (P.get('accent') or (36, 112, 214))), hook=(P.get('hook') or None))
    if tl: kw['lines'] = tl[:3]
    S = (Long if wide else Short)(P.get('id') or 'U000', title, **kw); S.dir = OUT       # エンジンは「ROOT と S.dir をつないだ場所」に書き出す。フルパスを渡すと、そのままその場所になる
    S.credits = lambda: compat.credits(S, P)                           # クレジットは、声のソフトと自分の素材に合わせて作る
    rows = P.get('rows') or []; marks = [None] * len(rows); limit = 4 if wide else 3; auto = P.get('auto_stage', True)
    compat.alias_rows(P)                                               # 自動で足したキャラが、あとで台帳に載っていたら、ID を読み替える
    for r in rows:                                                     # 台本に出るキャラの立ち絵を、エンジンが読める場所に用意する（抽出ツールの素材フォルダーから）
        w = r.get('who')
        for x in ([w] if isinstance(w, str) else w if isinstance(w, list) else []):
            if isinstance(x, str) and x in CAST: compat.ready_char(x)
    has_bg = compat.bg_ok
    ses = set(core.SYN) | set(core.se_index())
    def who_ok(w): return bool(w) and w in CAST
    def on_stage(w): return who_ok(w) and not CAST[w].get('off')
    def scene_speakers(i):
        """i 行めから次の場面までに話す人（出てくる順）。その場面に「登場」の行があれば None（手で決めてある）"""
        seen = []
        for r in rows[i:]:
            k = r.get('k')
            if k == 'bg': break
            if k == 'on': return None
            if k == 'say' and on_stage(r.get('who')) and r['who'] not in seen: seen.append(r['who'])
        return seen
    stage = []; last = {}; manual = False
    if not wide: S.pan = 1.0                                           # 縦型: セリフの合間も、下を会話枠と同じ濃さにしておく（顔を下げた立ち絵の体を見せない）
    def put_on(ws):
        """舞台に出す。縦型では、胸もとが目立つ立ち絵（cast.py の low= と LOWV）の顔を下げて、体を会話枠にかける（横型は kit.py が自動でやる）"""
        over = {}
        if not wide:
            for w, (x, y, F) in zip(ws, kit.SLOTS[max(1, len(ws))]):
                low = CAST[w].get('low', 0) or LOWV.get(w, 0)
                if low: over[w] = (x, 1000 + max(0, low - 150) * 2, F)
        S.on(*ws, **over)
    used = {}; dp = {}                                                 # 同じ声の人が 2 人出るときは、あとの人の声の高さを少しずらす
    for r in rows:
        w = r.get('who') if r.get('k') == 'say' else None
        if who_ok(w) and w not in dp: v = compat.apply_voice(CAST, w, vmap)[:2]; dp[w] = -.05 * used.get(v, 0) if voices.split(v[0])[0] == 'voicevox' else 0; used[v] = used.get(v, 0) + 1
    def restage(i):
        nonlocal stage, manual
        sp = scene_speakers(i) if auto else None
        manual = sp is None; stage = [] if manual else sp[:limit]
        if stage: put_on(stage)
    first = next((r for r in rows if r.get('k') == 'bg' and has_bg(r.get('bg'))), None)
    if not rows or rows[0].get('k') != 'bg':                         # 場面が 1 つもないと絵が描けないので、仮の場面を入れる
        S.bg(first['bg'] if first else DEFAULT_BG); restage(0)
    for i, r in enumerate(rows):
        k = r.get('k'); t = S.t; m = dict(t=t + .3, k=k, s=t)                # t = 見本にちょうどよい秒、s = この行が始まる秒
        try:
            if k == 'bg':
                name = r.get('bg')
                if not has_bg(name): warns.append(f'{i + 1} 行め: 背景「{name or "（未選択）"}」が見つかりません。仮の背景にしました'); name = DEFAULT_BG
                S.bg(name, zoom=float(r.get('zoom') or 1.12), g=LK.get(r.get('look') or ''), place=(r.get('place') or None), cut=(r.get('cut') or 'flash'), rain=float(r.get('rain') or 0), snow=float(r.get('snow') or 0))
                restage(i + 1); m['s'] = S.scenes[-1]['t']; m['t'] = m['s'] + .8
            elif k == 'on':
                ws = [w for w in (r.get('who') or []) if who_ok(w) and not CAST[w].get('off')][:len(kit.SLOTS)]
                put_on(ws); stage = list(ws); manual = True; m['t'] = t + .5
            elif k == 'say':
                w = r.get('who'); tx = (r.get('text') or '').strip()
                if not tx: marks[i] = m; continue
                if not who_ok(w): warns.append(f'{i + 1} 行め: 話す人が決まっていません。ナレーションにしました'); S.narr(tx); m['t'] = t + .6; marks[i] = m; continue
                if not manual and on_stage(w) and w not in stage:                 # まだ舞台にいない人が話す: 空きがあれば足し、なければ、いちばん長く話していない人と入れかえる
                    if len(stage) < limit: stage.append(w)
                    else: stage[min(range(len(stage)), key=lambda j: last.get(stage[j], -1))] = w
                    put_on(stage)
                kw = {}
                if dp.get(w): kw['dp'] = dp[w]
                for key in ('inner', 'shout', 'close'):
                    if r.get(key): kw[key] = True
                for key in ('emote', 'slam', 'read', 'name'):
                    if r.get(key): kw[key] = r[key]
                if r.get('se'):
                    if r['se'] in ses: kw['se'] = r['se']
                    else: warns.append(f'{i + 1} 行め: 効果音「{r["se"]}」が見つかりません')
                if r.get('rate'): kw['rate'] = float(r['rate'])
                eng = voices.split(CAST[w]['voice'][0])[0]; vf = r.get('vfile'); vp = os.path.join(vd, os.path.basename(vf)) if vf else None
                if vp and os.path.isfile(vp): kw['vfile'] = vp                       # この行に割り当てた音声ファイル（VOICEROID などで作ったもの）
                else:
                    if vf: warns.append(f'{i + 1} 行め: 割り当てた声のファイル「{r.get("vname") or vf}」が見つかりません')
                    if novoice or eng in dead:                                       # 声なし: 字だけを、読むのにちょうどよい秒数だけ出す
                        kw.update(mute=True, quiet=True, dur=compat.est(r.get('read') or tx, CAST[w]['voice'][2] * float(r.get('rate') or 1)))
                        if eng in dead and not novoice and eng not in deadhit: deadhit.append(eng)
                n = width(tx); cap = subs.cap(wide) - (2 if r.get('inner') else 0)
                if n > cap: warns.append(f'{i + 1} 行め: セリフが長すぎます（{n:.0f} 文字ぶん。{cap} 文字ぶんまでが読みやすい長さです）')
                L = S.say(w, tx, ex=(r.get('ex') or None), **kw); last[w] = L['t0']
                m.update(t=max(L['t0'] + .15, L['t1'] - .05), s=L['t0'], t0=L['t0'], t1=L['t1'], line=len(S.tl.lines) - 1)
            elif k == 'narr':
                if (r.get('text') or '').strip(): S.narr(r['text'].strip()); m['t'] = t + .6
            elif k == 'choice':
                if (r.get('text') or '').strip(): S.choice(r['text'].strip()); m['t'] = t + .5
            elif k == 'se':
                if r.get('name') in ses: S.se(r['name'], float(r.get('vol') or 1.0))
                elif r.get('name'): warns.append(f'{i + 1} 行め: 効果音「{r["name"]}」が見つかりません')
                S.pause(float(r.get('d') if r.get('d') is not None else .4))
            elif k == 'pause': S.pause(max(0.0, float(r.get('d') or .6)))
            elif k == 'black': d = max(.3, float(r.get('d') or .8)); S.black(d); m['t'] = t + d / 2
            elif k == 'slam':
                if (r.get('text') or '').strip(): S.slam(r['text'].strip(), r.get('col') or 'white', r.get('pos') or 'top'); S.pause(.9); m['t'] = t + .4
            elif k == 'fx':
                if r.get('kind') == 'flash': S.flash()
                else: S.shake()
                S.pause(.3); m['t'] = t + .1
            elif k == 'bgm':
                if r.get('name') and not compat.bgm_path(r['name']): warns.append(f'{i + 1} 行め: 曲「{r["name"]}」が見つかりません')
                elif r.get('name'): S.bgm(r['name'], float(r.get('vol') or .8))
            elif k == 'bgmstop': S.bgm_stop(fo=1.0)
            elif k == 'chapter':
                if wide and (r.get('text') or '').strip(): S.chapter(r['text'].strip(), (r.get('sub') or None)); stage = []; m['t'] = t + 1.2
                else: S.black(.8); m['t'] = t + .4
            elif k == 'card':
                d = max(1.0, float(r.get('d') or 3.0)); ls = tuple(x for x in (r.get('lines') or []) if x.strip())
                S.prop(kit.card, args=(r.get('title') or '', ls), dur=d); S.se('pop', .6)
                if r.get('wait', True): S.pause(d - .2)
                m['t'] = t + .7
        except Exception as e:
            warns.append(f'{i + 1} 行め: {type(e).__name__}: {e}')
        marks[i] = m
    for e in deadhit: warns.append(f'声のソフト「{voices.ENG[e]["label"]}」がこの PC に見つからないので、その声のセリフは声なしになります（「声の設定」でほかのソフトをえらぶか、音声ファイルを割り当てられます）')
    S.pause(.3); S.on()                                                # おしまいの札の前に、舞台を空にする（会話枠がない間に、立ち絵だけが残らないように）
    S.end(); return S, marks, warns
