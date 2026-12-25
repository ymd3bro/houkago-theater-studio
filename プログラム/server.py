# 動画作成支援ツールの本体。PC の中だけで動く小さな Web サーバー（127.0.0.1 だけで待ち受けるので、外や家の中のほかの機械からは見えない）。
#   起動: ふだんは BlueArchive_動画\放課後シアタースタジオ.exe（app.py がこのサーバーを裏で動かして、専用ウィンドウに画面を出す）。
#         ブラウザーで使うときは BlueArchive_動画\動画作成ツールを開く.bat（中身は  env\Scripts\python.exe -X utf8 server.py ）
#   しくみ: 画面（ui\index.html）←→ このサーバー ←→ worker.py（見本の絵・声）/ job.py（動画の書き出し）←→ 制作データ\ショート のエンジン
#   素材（BlueArchive_素材・立ち絵・効果音）や声のソフトが足りなくても動く（compat.py）。声のソフトは voices.py、AI（Gemini / Claude）との連携は gemini.py / claude.py。
import os, sys, json, re, time, threading, subprocess, secrets, urllib.request, urllib.parse, webbrowser, glob, csv, socket, mimetypes, hashlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import paths, proj, compat, voices, gemini, claude, extract, subs, outfmt, ownchar
sys.path.insert(0, proj.ENGINE)
from cast import CAST                                   # 登場人物の台帳（辞書だけ。エンジン本体はここでは読み込まない）
VOICE0 = {}                                             # 台帳に書いてある、もとの声
def recast():
    """キャラの一覧を作り直す: 台帳にない立ち絵（新しい生徒など）をキャラに足して、立ち絵がないキャラは「声だけの人」にする"""
    compat.fix_cast(CAST)
    for k in [k for k in VOICE0 if k not in CAST]: del VOICE0[k]
    for k, c in CAST.items(): VOICE0.setdefault(k, tuple(c['voice']))
recast()

PORT = int(os.environ.get('BA_PORT') or 8791); TOKEN = secrets.token_urlsafe(18)      # BA_PORT は点検用（ふだんのアプリとは別の番号で動かす）
PY = os.path.join(os.path.dirname(sys.executable), 'python.exe')        # 係のプロセスは、いつも python.exe で動かす（アプリ本体は、窓を出さない pythonw.exe で動いていることがある）
if not os.path.exists(PY): PY = sys.executable
HOOK = dict(quit=None, title=None, pick=None)                           # app.py（専用ウィンドウ版）が入れる: 終了のとき・題名が変わったとき・フォルダーをえらぶ窓
OUT = proj.OUT; TRASH = os.path.join(proj.SCRIPTS, 'ごみ箱'); FIRST = not os.path.isdir(proj.SCRIPTS)
for d in (proj.SCRIPTS, OUT, os.path.join(proj.CACHE, 'face'), os.path.join(proj.CACHE, 'bgthumb'), os.path.join(proj.CACHE, 'voice'), os.path.join(proj.CACHE, 'prev')): os.makedirs(d, exist_ok=True)
compat.own_dirs()                                                       # 自分の素材の置き場（背景・曲・効果音）
if FIRST:                                                               # はじめて開いたとき: 見本の台本を 1 つ置く（素材がなくても動くもの）
    try:
        for f in sorted(glob.glob(os.path.join(HERE, '見本', '*.json'))):
            if not os.path.exists(os.path.join(proj.SCRIPTS, os.path.basename(f))): open(os.path.join(proj.SCRIPTS, os.path.basename(f)), 'wb').write(open(f, 'rb').read())
    except OSError: pass
SYN = dict(pop='ポン（軽い音）', pon='ポーン（題字の音）', impact='ドン！（衝撃）', don='ドドン（太鼓）', whoosh='シュッ（風切り）', sparkle='キラキラ', shine='きらめき', sting='ジャーン（不穏）', click='カチッ', heel='コツコツ（足音）', chiin='チーン', off='プツン（電源が切れる）')
EXJP = dict(n='ふつう', smile='ほほえみ', laugh='笑い', talk='話す', surp='おどろき', worry='不安', frown='しかめ顔', shy='照れ', sigh='ため息', shout='叫び', shock='ショック', happy='うれしい', cry='泣き', panic='あわてる', pout='むくれる', angry='怒り',
            serious='真剣', dark='暗い顔', grin='にやり', grit='歯をくいしばる', wry='苦笑い', smug='得意げ', soft='やわらかい', xd='大笑い', sweat='冷や汗', wink='ウインク', glare='にらむ', flat='無表情', smirk='ふふん', calm='おだやか', star='目がきらきら',
            dizzy='目が回る', sad='悲しい', blank='ぽかん', fluster='どぎまぎ', crazy='狂気', sly='たくらむ', gloom='どんより', close='目を閉じる', rage='激怒', say='言う', tired='つかれた', mask='マスク', scream='絶叫', cold='冷たい', lazy='だるい', wail='大泣き',
            jito='じと目', sleepy='ねむい', giggle='くすくす', dread='おびえる', tease='からかう', annoyed='うんざり')

def jdump(o): return json.dumps(o, ensure_ascii=False).encode('utf-8')
def imread(p, flag=cv2.IMREAD_UNCHANGED):
    try: return cv2.imdecode(np.fromfile(p, np.uint8), flag)
    except Exception: return None
def imwrite(p, im, q=84): cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, q])[1].tofile(p)

# ---------- 素材の一覧 ----------
def exfile(who, ex):
    c = CAST[who]; m = c.get('ex', {}); f = m.get(ex or 'n', ex or m.get('n', '00'))
    return f if compat.sprite_file(c['dir'], f) else m.get('n', '00')

def face_icon(who, ex):
    """顔のまわりだけを切り出した小さな絵（キャラ・表情をえらぶ画面用）"""
    c = CAST.get(who)
    if not c: return None
    if 'dir' not in c:
        p = os.path.join(proj.CACHE, 'face', f'{who}.jpg')
        if not os.path.exists(p):
            im = np.full((144, 144, 3), (247, 238, 233), np.uint8)
            if c.get('doodle'):
                s = imread(os.path.join(proj.ENGINE, 'sensei.png')); k = 144 / max(s.shape[:2]); s = cv2.resize(s, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); a = s[..., 3:4] / 255.0
                y0 = (144 - s.shape[0]) // 2; x0 = (144 - s.shape[1]) // 2; im[y0:y0 + s.shape[0], x0:x0 + s.shape[1]] = (s[..., :3] * a + im[y0:y0 + s.shape[0], x0:x0 + s.shape[1]] * (1 - a)).astype(np.uint8)
            else: cv2.circle(im, (72, 58), 26, (190, 170, 160), -1); cv2.ellipse(im, (72, 132), (44, 44), 0, 180, 360, (190, 170, 160), -1)      # 立ち絵のない人（声だけ）
            imwrite(p, im)
        return p
    f = exfile(who, ex); src = compat.sprite_file(c['dir'], f)
    if not src: return None
    p = os.path.join(proj.CACHE, 'face', f'{who}__{f}_{int(os.path.getmtime(src)) % 100000000:x}.jpg')      # 絵が新しくなったら、作り直す
    if not os.path.exists(p):
        r = compat.rig_icon(c['dir']); face = c.get('face') or r.get('face'); fs = c.get('fs') or r.get('fs'); s = imread(src)
        if s is None: return None
        if not face: face, fs = (s.shape[1] / 2, s.shape[0] * .22), s.shape[0] * .07
        x0, y0, n = int(face[0] - 1.5 * fs), int(face[1] - 1.9 * fs), int(3 * fs); can = np.zeros((n, n, 4), np.uint8)
        sx0, sy0, sx1, sy1 = max(0, x0), max(0, y0), min(s.shape[1], x0 + n), min(s.shape[0], y0 + n)
        if sx1 > sx0 and sy1 > sy0: can[sy0 - y0:sy1 - y0, sx0 - x0:sx1 - x0] = s[sy0:sy1, sx0:sx1] if s.shape[2] == 4 else np.dstack([s[sy0:sy1, sx0:sx1], np.full((sy1 - sy0, sx1 - sx0), 255, np.uint8)])
        a = can[..., 3:4] / 255.0; im = (can[..., :3] * a + np.array((247, 238, 233)) * (1 - a)).astype(np.uint8); imwrite(p, cv2.resize(im, (144, 144), interpolation=cv2.INTER_AREA))
    return p

def bg_thumb(name):
    """背景の小さな絵。ゲームの背景・自分の画像（自作:〜）・アプリが描く背景（色:〜）のどれでも"""
    if not compat.bg_ok(name): return None
    src = compat.bg_path(name); p = os.path.join(proj.CACHE, 'bgthumb', hashlib.sha1(f'{name}|{os.path.getmtime(src) if src else 0}'.encode()).hexdigest()[:16] + '.jpg')
    if not os.path.exists(p):
        s = compat.read_img(src) if src else compat.color_bg(name[len(compat.COL):], 360)
        if s is None: return None
        imwrite(p, cv2.resize(s, (320, max(1, round(s.shape[0] * 320 / s.shape[1]))), interpolation=cv2.INTER_AREA), 80)
    return p

se_index = compat.se_index                                              # 効果音の名前 -> ファイル（ゲームの効果音 ＋ 自分の効果音）

def voice_label(who):
    """そのキャラの、いまの声（「声の設定」で変えていれば、その声）"""
    o = compat.voice_map().get(who) or {}
    if o.get('eng') in voices.ENG and o.get('name'): return f"{voices.ENG[o['eng']]['label']}: {o['name']}" + (f"（{o['style']}）" if o.get('style') else '')
    v = VOICE0.get(who); return f'VOICEVOX: {v[0]}（{v[1]}）' if v else ''
def meta():
    cast = []
    for k, c in CAST.items():
        d = dict(id=k, name=c['name'], sub=c.get('sub', ''), voice=voice_label(k), off=bool(c.get('off')), nopic=bool(c.get('nopic')), doodle=bool(c.get('doodle')), full=c.get('full', ''), ex=[], all=[], auto=bool(c.get('auto')), tag=c.get('tag', ''), own=bool(c.get('own')), ver=c.get('ver') or 0, link=c.get('link') or '')
        if 'dir' in c:
            m = c.get('ex', {}); d['full'] = c.get('full') or (c['dir'].split('_', 1)[1] if '_' in c['dir'] and not c['dir'].startswith('np') else '')
            d['ex'] = [[e, EXJP.get(e, e)] for e in (['n'] if 'n' in m else []) + [e for e in m if e != 'n']]
            named = set(m.values()); d['all'] = [e for e in compat.sprite_exs(c['dir']) if e not in named and re.fullmatch(r'[A-Za-z0-9_]{1,24}' if c.get('auto') or c.get('autoex') else r'\d\d', e)]      # 自動で足したキャラは、どの表情も絵でえらぶ
        cast.append(d)
    compat.se_index.cache_clear(); game = compat.game_bgs(); own = {k: sorted(compat.own(k)) for k in compat.OWNSUB}; colors = [compat.COL + n for n in compat.COLORS]
    bgm = []; mdir = os.path.join(compat.ASSETS, '音楽'); have = set(f[:-4] for f in os.listdir(mdir) if f.endswith('.ogg')) if os.path.isdir(mdir) else set()
    try:
        for r in csv.DictReader(open(os.path.join(compat.ASSETS, '音楽一覧.csv'), encoding='utf-8-sig')):
            if r['ファイル'].endswith('.ogg') and r['ファイル'][:-4] in have: bgm.append(dict(file=r['ファイル'][:-4], title=r.get('曲名') or '', len=r.get('長さ') or ''))
    except Exception:
        bgm = [dict(file=f, title='', len='') for f in sorted(have)]
    bgm += [dict(file=n, title=n[len(compat.MY):], len='自分の曲', own=True) for n in own['bgm']]
    try: common = json.load(open(os.path.join(HERE, 'よく使う素材.json'), encoding='utf-8'))
    except Exception: common = dict(bg=[], bgm=[], se=[])
    gs = set(game); ses = compat.se_index(); common = dict(bg=[n for n in common.get('bg', []) if n in gs], bgm=[n for n in common.get('bgm', []) if n in have], se=[n for n in common.get('se', []) if n in SYN or n in ses])
    return dict(cast=cast, bgs=own['bg'] + game + colors, bgm=bgm, common=common, syn=SYN, out=OUT, own=own, colors=colors, owndir=compat.OWN, portable=paths.PORTABLE, picker=bool(HOOK.get('pick')),
                assets=compat.ASSETS if os.path.isdir(compat.ASSETS) else '', av=compat.assets_ver(), fmt=outfmt.menu(), exjp=[[k, v] for k, v in EXJP.items()],      # fmt: 書き出しの形式の選択肢（解像度・コマ数・圧縮の形式・画質）
                sub=dict(shapes=subs.SHAPES, pre=subs.PRESET, **{'def': subs.DEF}), subdef=subs.clean(compat.conf().get('sub_default')) or None,      # 字幕（会話の枠）の見た目: えらべる形・はじめの値・新しい動画の標準
                have=dict(bg=len(game), bgm=len(have), se=sum(1 for n in ses if not n.startswith(compat.MY)), pic=sum(1 for c in CAST.values() if 'dir' in c), auto=sum(1 for c in CAST.values() if c.get('auto') and 'dir' in c)),
                looks=[['', 'そのまま'], ['sunset', '夕方'], ['warm', 'あたたかい'], ['night', '夜'], ['cold', '冷たい'], ['dark', '暗い'], ['past', '回想（セピア）'], ['mono', '白黒']],
                emotes=['', '！', '？', '！？', '…', '♪', '♡', '汗', '怒', '☆', 'ガーン', 'Zzz'], slam=[['white', '白'], ['yellow', '黄'], ['red', '赤'], ['blue', '青'], ['black', '黒'], ['pink', 'ピンク']])

# ---------- 台本の保存 ----------
def ppath(pid): return os.path.join(proj.SCRIPTS, pid + '.json')
def valid_id(pid): return isinstance(pid, str) and re.fullmatch(r'[A-Za-z0-9_-]{1,24}', pid) is not None
def videos(pid): return sorted(glob.glob(os.path.join(OUT, glob.escape(pid) + '_*.mp4')), key=os.path.getmtime, reverse=True)
def projects():
    out = []
    for p in glob.glob(os.path.join(proj.SCRIPTS, '*.json')):
        try: P = proj.load(p)
        except Exception: continue
        v = videos(P.get('id', ''))
        out.append(dict(id=P.get('id'), title=P.get('title') or '無題', wide=bool(P.get('wide')), rows=len(P.get('rows') or []), mtime=os.path.getmtime(p), video=os.path.basename(v[0]) if v else None))
    return sorted(out, key=lambda d: -d['mtime'])
def new_id():
    used = {os.path.splitext(f)[0] for f in os.listdir(proj.SCRIPTS)} | {os.path.basename(p).split('_')[0] for p in glob.glob(os.path.join(OUT, '*'))}; n = 1
    while f'U{n:03d}' in used: n += 1
    return f'U{n:03d}'
def save_project(P):
    for k in [k for k in P if k.startswith('_')]: P.pop(k)
    if not valid_id(P.get('id')): P['id'] = new_id()
    P['title'] = (P.get('title') or '無題').strip()[:80] or '無題'; p = ppath(P['id']); tmp = p + '.part'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(P, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p); return P['id']

# ---------- 貼り付けた台本を行に直す ----------
NAMES = {}
def renames():
    """名前 → キャラの ID（貼り付けた台本・AI の台本の名前を、キャラに直すための表）。キャラが増えたり減ったりしたら、作り直す"""
    NAMES.clear()
    for k, c in CAST.items():                                            # オリジナルキャラが先（ゲームの生徒と同じ名前を付けたときは、自分で作ったほうをえらぶ）
        if c.get('own'): NAMES.setdefault(c['name'], k)
    for k, c in CAST.items():
        NAMES.setdefault(c['name'], k)
        if 'dir' in c and '_' in c['dir'] and not c['dir'].startswith(('np', 'oc_')):
            NAMES.setdefault(re.sub(r'（.*?）', '', c['dir'].split('_', 1)[1]), k)
renames()
GUESS = [(r'あはは|ふふ|えへへ|うふふ|わーい|やった|♪|嬉し|うれし|楽し|最高|大好き', ('laugh', 'happy', 'smile', 'giggle', 'grin')), (r'！？|!\?|えっ|えぇ|ええっ|なっ|まさか|うそ|嘘でしょ|びっくり', ('surp', 'shock', 'panic')),
         (r'許さ|ふざけ|こらっ|だめ|ダメ|やめなさい|もう！|怒', ('angry', 'pout', 'glare', 'frown')), (r'べ、別に|恥ずかし|照れ|そ、そんな|あ、ありがと', ('shy', 'fluster')),
         (r'ごめん|すみません|申し訳|不安|心配|どうしよう|困っ|はぁ|……$|…。$', ('worry', 'sigh', 'wry', 'frown', 'sad')), (r'！！$|っ！$', ('shout', 'surp'))]
def guess_ex(who, text):
    m = CAST.get(who, {}).get('ex', {})
    for pat, keys in GUESS:
        if re.search(pat, text):
            for k in keys:
                if k in m: return k
    return ''
def split_text(tx, cap):
    """長いセリフを、文の切れ目で分ける"""
    if proj.width(tx) <= cap: return [tx]
    parts = [x for x in re.split(r'(?<=[。！？!?])(?![。！？!?」』）])', tx) if x]; out = []; cur = ''
    for p in parts:
        if cur and proj.width(cur + p) > cap: out.append(cur); cur = p
        else: cur += p
    if cur: out.append(cur)
    return out
EXREV = {v: k for k, v in EXJP.items()}
def parse_script(text, wide):
    """貼り付けた台本（AI が書いたものも）を行に直す。「題名：〜」は題名に、「【場所｜背景の名前】」は背景つきの場面に、「名前（表情）「…」」は表情つきのセリフになる"""
    rows = []; unknown = []; prev = None; cap = 54 if wide else 51; title = ''
    def say(name, tx, inner=False, hint=''):
        nonlocal prev
        who = NAMES.get(name); extra = {}
        if who is None:
            who = 'mob'; extra['name'] = name
            if name not in unknown: unknown.append(name)
        prev = (name, who); ex = EXREV.get(hint.strip()); has = CAST.get(who, {}).get('ex', {})
        for part in split_text(tx, cap - (2 if inner else 0)):
            r = dict(k='say', who=who, text=part, ex=('' if ex == 'n' else ex) if ex in has or ex == 'n' else guess_ex(who, part), **extra)
            if inner: r['inner'] = True
            rows.append(r)
    for raw in text.replace('\r', '').split('\n'):
        s = re.sub(r'\*\*|__|^\s*[-・*]\s+', '', raw).strip()
        if not s or re.fullmatch(r'[-=―─ー_＿*\s`]{3,}', s): continue
        m = re.match(r'^(?:#+\s*)?(?:題名|タイトル)\s*[：:]\s*(.+)$', s)
        if m and not title and not rows: title = m.group(1).strip('「」『』 　')[:40]; continue
        m = re.match(r'^(?:#+\s*|[【■◆▼●◇□〇]\s*)(.+?)\s*】?$', s)
        if m and '「' not in s:
            place, _, bg = re.sub(r'^(場面|シーン|場所|舞台)\s*[0-9０-９]*\s*[：:．.]?\s*', '', m.group(1)).strip().replace('|', '｜').partition('｜'); bg = re.sub(r'\.jpg$', '', bg.strip())
            rows.append(dict(k='bg', bg=bg if compat.bg_ok(bg) else '', place=place.strip()[:16], look='')); prev = None; continue
        m = re.match(r'^([^「『：:（(\s]{1,14})\s*(?:[（(]([^）)]{1,16})[）)])?\s*[：:]?\s*[「『](.+?)[」』]?\s*$', s)
        if m: say(m.group(1), m.group(3), inner='心' in (m.group(2) or '') or 'モノローグ' in (m.group(2) or ''), hint=m.group(2) or ''); continue
        m = re.match(r'^([^「『：:（(\s]{1,14})\s*[：:]\s*(.+)$', s)
        if m and (m.group(1) in NAMES or len(m.group(1)) <= 6): say(m.group(1), m.group(2).strip('「」『』')); continue
        m = re.match(r'^[「『](.+?)[」』]?$', s)
        if m and prev: say(prev[0], m.group(1)); continue
        tx = s.strip('（）()')
        for part in split_text(tx, 34 if wide else 30): rows.append(dict(k='narr', text=part))
    return dict(rows=rows, unknown=unknown, title=title)

# ---------- 絵を描く係（worker.py） ----------
NOWIN = 0x08000000
class Worker:
    def __init__(s, wide): s.wide = wide; s.p = None; s.lock = threading.Lock()
    def start(s):
        log = open(os.path.join(proj.CACHE, 'worker.log'), 'ab')
        s.p = subprocess.Popen([PY, '-X', 'utf8', os.path.join(HERE, 'worker.py'), '--wide' if s.wide else '--tall'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, cwd=HERE, encoding='utf-8', creationflags=NOWIN)
        if not s.p.stdout.readline(): raise RuntimeError('絵を描く係を起動できませんでした（cache\\worker.log を見てください）')
    def call(s, req):
        with s.lock:
            for attempt in (0, 1):
                if s.p is None or s.p.poll() is not None: s.start()
                try:
                    s.p.stdin.write(json.dumps(req, ensure_ascii=False) + '\n'); s.p.stdin.flush(); line = s.p.stdout.readline()
                except OSError: line = ''
                if line: return json.loads(line)
                s.stop()
            raise RuntimeError('絵を描く係が止まりました（cache\\worker.log を見てください）')
    def stop(s):
        if s.p is not None:
            try: s.p.kill()
            except Exception: pass
            s.p = None
WORKERS = {False: Worker(False), True: Worker(True)}
def ask(op, P, **kw):
    wide = bool(P.get('wide')); other = WORKERS[not wide]
    if other.p is not None and not other.lock.locked(): other.stop()          # 向きを切りかえたら、使わないほうの係は止める（メモリを空ける）
    return WORKERS[wide].call(dict(op=op, proj=P, dead=dead_engines(), **kw))

# ---------- 声のソフト（VOICEVOX・AivisSpeech・A.I.VOICE。くわしくは voices.py） ----------
VV = dict(procs={}, lock=threading.Lock(), st={}, t=0.0)
def engine_states(fresh=False):
    """声のソフトごとの様子（'up' 動いている / 'can' 起動できる / 'none' この PC に見つからない）。何度も聞かれるので 10 秒は使い回す"""
    if fresh or time.time() - VV['t'] > 10: c = compat.conf(); VV['st'] = {e: voices.state(e, c) for e in voices.ENG}; VV['t'] = time.time()
    return VV['st']
def dead_engines(): return [e for e, s in engine_states().items() if s == 'none']
def ensure_engine(eng, wait=180):
    """声のソフトが動いていなければ起動して、返事が来るまで待つ。このアプリが起動したものだけ、終了のときに止める"""
    e = voices.ENG[eng]
    if e['kind'] != 'vv': return True                                   # A.I.VOICE は、声を作るときに API が自分で起動する
    with VV['lock']:
        if voices.up(eng): return True
        x = voices.exe(eng, compat.conf())
        if not x: raise RuntimeError(f"{e['label']} がこの PC に見つかりません")
        p = VV['procs'].get(eng)
        if p is None or p.poll() is not None:
            log = open(os.path.join(proj.CACHE, eng + '.log'), 'ab'); p = VV['procs'][eng] = subprocess.Popen([x, '--host', '127.0.0.1', '--port', str(e['port'])], cwd=os.path.dirname(x), stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=NOWIN)
        t = time.time()
        while time.time() - t < wait:
            if voices.up(eng): VV['t'] = 0; return True
            if p.poll() is not None: raise RuntimeError(f"{e['label']} が起動できませんでした（cache\\{eng}.log を見てください）")
            time.sleep(1)
        raise RuntimeError(f"{e['label']} の起動に時間がかかりすぎています")
def kill_tree(p):
    if p is not None and p.poll() is None: subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True, creationflags=NOWIN)
def kill_engines():
    for p in VV['procs'].values(): kill_tree(p)                         # このアプリが起動したものだけを止める（もとから動いていたものには、さわらない）
def speakers(eng):
    if eng not in voices.ENG: raise RuntimeError('知らない声のソフトです')
    if engine_states().get(eng) == 'none': raise RuntimeError(f"{voices.ENG[eng]['label']} がこの PC に見つかりません")
    ensure_engine(eng); return voices.speakers(eng, compat.conf())

# ---------- 行に割り当てる音声ファイル（VOICEROID など、API のない声のソフトで作ったもの） ----------
def put_vfile(pid, name, data):
    """受け取った音声ファイルを、動画エンジンが読める形に直して 台本\\<番号>_声 に置く。返すもの: 置いたファイルの名前と長さ（秒）"""
    import wave
    if not valid_id(pid): raise RuntimeError('先に台本を保存してください')
    if not data or len(data) > 60 * 1048576: raise RuntimeError('音声ファイルが空か、大きすぎます（60 MB まで）')
    d = proj.vdir(pid); os.makedirs(d, exist_ok=True); h = hashlib.sha1(data).hexdigest()[:14]; dst = os.path.join(d, h + '.wav'); tmp = os.path.join(d, h + '.src' + (os.path.splitext(name)[1][:6] or '.bin'))
    if not os.path.exists(dst):
        with open(tmp, 'wb') as f: f.write(data)
        try: voices.to_wav(tmp, dst)
        finally: os.remove(tmp)
    with wave.open(dst) as w: sec = w.getnframes() / w.getframerate()
    return dict(file=h + '.wav', sec=round(sec, 2))
def lines_text(P, who=None):
    """セリフだけを、1 行に 1 つずつ書いた文（声のソフトに貼り付けて、音声ファイルを作るため）"""
    return '\n'.join(re.sub(r'\s+', ' ', r.get('read') or r.get('text') or '').strip() for r in P.get('rows') or [] if r.get('k') == 'say' and (r.get('text') or '').strip() and r.get('who') in CAST and (who is None or r.get('who') == who))

def engines_info(fresh=False):
    st = engine_states(fresh); c = compat.conf().get('voice') or {}
    return dict(engines=[dict(id=e, label=voices.ENG[e]['label'], state=st.get(e, 'none')) for e in voices.ENG], aivoice_dll=c.get('aivoice_dll') or '', aivoice_found=voices.aivoice_dll(compat.conf()) or '', map=c.get('map') or {},
                base={k: dict(name=v[0], style=v[1]) for k, v in VOICE0.items()})
def set_voice(B):
    """キャラの声を変える（eng がなければ、台帳の声に戻す）。返すもの: 画面に出す、いまの声の名前"""
    who = B.get('who')
    if who not in CAST: raise RuntimeError('知らないキャラです')
    c = compat.conf(); m = c.setdefault('voice', {}).setdefault('map', {})
    if B.get('eng') in voices.ENG and str(B.get('name') or '').strip():
        m[who] = dict(eng=B['eng'], name=str(B['name'])[:80], style=str(B.get('style') or '')[:80])
        try:
            if B.get('speed'): m[who]['speed'] = round(min(2.0, max(.5, float(B['speed']))), 2)
        except Exception: pass
    else: m.pop(who, None)
    compat.conf_save(c); return voice_label(who)

# ---------- AI（Gemini / Claude）に台本を書いてもらう（gemini.py / claude.py） ----------
def ai_prompt(B):
    own = lambda c: '・'.join(x for x in (c.get('sub', ''), 'この台本だけのオリジナルの生徒' + ('。' + c['memo'] if c.get('memo') else '')) if x)      # オリジナルキャラは、AI が知らないので、所属とメモを伝える
    cast = [(CAST[w]['name'], own(CAST[w]) if CAST[w].get('own') else CAST[w].get('sub', '')) for w in (B.get('cast') or []) if w in CAST and w != 'sensei' and w != 'mob'][:8]
    try: com = [n for n in json.load(open(os.path.join(HERE, 'よく使う素材.json'), encoding='utf-8')).get('bg', []) if compat.bg_path(n)]
    except Exception: com = []
    bgs = sorted(compat.own('bg'))[:20] + com; bgs = bgs + [compat.COL + n for n in compat.COLORS] if len(bgs) < 8 else bgs
    return gemini.prompt(B, cast, bgs)
PROV = dict(gemini=gemini, claude=claude)                                # えらべる AI。注文の文は共通で、送り先だけが違う
def ai_name(B=None):
    """いま使う AI。画面でえらんでいなければ、キーのあるほう（どちらもなければ Gemini）"""
    n = (B or {}).get('ai') or compat.conf().get('ai')
    return n if n in PROV else ('claude' if claude.ready() and not gemini.ready() else 'gemini')
def ai_state(n=None):
    n = n if n in PROV else ai_name(); m = PROV[n]
    return dict(ai=n, label=m.LABEL, has_key=m.ready(), model=m.model(), provs=[dict(id=k, label=p.LABEL, has_key=p.ready(), stored=p.has_key(), signin=p.signin(), model=p.model(), ok=p.available()) for k, p in PROV.items()])
def ai_use(n):
    c = compat.conf(); c['ai'] = n; compat.conf_save(c)
def ai(op, B):
    n = ai_name(B); m = PROV[n]
    if op == 'use':                                                      # いま使う AI を切りかえる
        if B.get('ai') not in PROV: raise RuntimeError('not found')
        ai_use(B['ai']); return ai_state()
    if op == 'key':
        if not str(B.get('key') or '').strip(): m.clear_key(); return dict(ai_state(n), models=[])
        m.set_key(B['key'])
        try: ms = m.models()                                             # 入れたキーで、モデルの一覧を取ってみる（キーが使えるかの確かめも兼ねる）
        except RuntimeError as e:
            if m.is_auth(e): m.clear_key(); raise
            ai_use(n); return dict(ai_state(n), models=[], warn=str(e))
        if ms and m.model() not in ms: m.set_model(ms[0])
        ai_use(n); return dict(ai_state(n), models=ms)                   # キーを登録した AI を、いま使う AI にする
    if op == 'signin':                                                   # Claude だけ: キーを入れずに、この PC のサインイン（ant auth login など）を使う
        ms = claude.use_signin(bool(B.get('on')))
        if B.get('on'):
            if ms and claude.model() not in ms: claude.set_model(ms[0])
            ai_use('claude')
        return dict(ai_state('claude'), models=ms)
    if op == 'models': return dict(models=m.models(), model=m.model(), ai=n)
    if op == 'model': m.set_model(B.get('model')); return dict(model=m.model(), ai=n)
    if op == 'prompt': return dict(prompt=ai_prompt(B))
    if op == 'write': return dict(m.generate(ai_prompt(B)), ai=n, label=m.LABEL)
    if op == 'subprompt': return dict(prompt=subs.ai_prompt(B))          # 字幕の見た目の提案（subs.py）: 注文の文 / 貼り付けた返事を読む / AI に聞く
    if op == 'subparse': return sub_ideas(B.get('text') or '')
    if op == 'sub': r = m.generate(subs.ai_prompt(B)); return dict(sub_ideas(r['text']), model=r['model'], ai=n, label=m.LABEL)
    if op == 'auto':                                                     # 全部 AI におまかせ（おすすめしない機能）: 題名と大まかな内容だけから、台本と字幕の見た目を作る。書き出しは、画面の側が続けて始める
        title = ' '.join(str(B.get('title') or '').split())[:40]; about = str(B.get('about') or '').strip()[:400]; wide = bool(B.get('wide'))
        if not title or not about: raise RuntimeError('題名と、大まかな内容を入れてください')
        if not m.ready(): raise RuntimeError(f'{m.LABEL} の API キーが、まだ登録されていません（「AI の設定」で登録してください）')
        r = m.generate(ai_prompt(dict(theme=about, cast=[], len=B.get('len') or '20', mood=B.get('mood') or 'comedy', sensei=B.get('sensei', True), wide=wide,
                                      extra=f'この動画の題名は「{title}」。題名の行には、この題名をそのまま書く。登場人物は、お題に名前が出ていればその人を、なければお題に合う生徒をえらぶ。')))
        S = parse_script(r['text'], wide)
        if sum(1 for x in S['rows'] if x['k'] == 'say') < 2: raise RuntimeError('AI の返事を、台本として読み取れませんでした。もう一度ためしてください')
        sub = None; sublabel = ''; note = ''
        try:                                                             # 字幕の見た目は、AI の案の 1 つめを使う（受け取れなければ、標準のまま）
            x = sub_ideas(m.generate(subs.ai_prompt(dict(title=title, wide=wide, wish=about[:200], lines=[x['text'] for x in S['rows'] if x['k'] == 'say'][:6])))['text'])['list'][0]; sub = x['sub']; sublabel = x['label']
        except RuntimeError: note = '字幕の見た目は、AI の案を受け取れなかったので、標準のままにしました。'
        return dict(title=title, rows=S['rows'], unknown=S['unknown'], sub=sub, sublabel=sublabel, note=note, model=r['model'], cut=r['cut'], ai=n, label=m.LABEL)
    raise RuntimeError('not found')
def sub_ideas(text):
    l = subs.ai_parse(text)
    if not l: raise RuntimeError('返事から、見た目の案を読み取れませんでした。もう一度ためしてください（返事は、[ で始まる JSON の形になっている必要があります）')
    for x in l: x['font'] = subs.font_label(x['sub']['font'])
    return dict(list=l)
def sub_preview(B):
    """字幕の見た目の見本（台本のいまの場面とセリフで、案ごとに 1 枚）"""
    P = B.get('proj') or {}; ss = [s if isinstance(s, dict) else {} for s in (B.get('subs') or [])][:4]
    r = ask('subprev', P, subs=ss, row=B.get('row'), w=B.get('w'), crop=B.get('crop'))
    if not r.get('ok'): raise RuntimeError(r.get('error') or '見本を作れませんでした')
    return dict(urls=[f'/media/prev/{os.path.basename(p)}?v={time.time():.3f}' for p in r['paths']])

# ---------- 動画の書き出し（job.py） ----------
JOB = dict(state='idle'); JLOCK = threading.Lock()
def job_status():
    j = dict(JOB); j.pop('proc', None); ph = j.get('phase')
    j['elapsed'] = round(time.time() - j['t0']) if j.get('t0') else 0; return j
def run_job(pid):
    try:
        P = proj.load(ppath(pid)); JOB.update(phase='check'); r = ask('info', P)
        if not r.get('ok'): raise RuntimeError(r.get('error') or '台本を読めませんでした')
        for e in r.get('engs') or []: JOB.update(phase='voicevox', eng=voices.ENG[e]['label']); ensure_engine(e)      # まだ作っていない声があるソフトだけ、起動しておく
        p = subprocess.Popen([PY, '-X', 'utf8', os.path.join(HERE, 'job.py'), ppath(pid)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=HERE, encoding='utf-8', errors='replace', creationflags=NOWIN, env=dict(os.environ, BA_DEAD=','.join(dead_engines())))
        JOB.update(proc=p, phase='load'); log = []
        for line in p.stdout:
            line = line.rstrip()
            if line.startswith('@@ '):
                d = json.loads(line[3:]); JOB.update(d)
                if d.get('phase') == 'synth': JOB['done'] = 0
            else:
                log.append(line); del log[:-60]
                if JOB.get('phase') == 'synth' and '|' in line: JOB['done'] = JOB.get('done', 0) + 1
        code = p.wait()
        if JOB.get('state') == 'cancel': JOB.update(state='idle', phase=None)
        elif code == 0 and JOB.get('phase') == 'done': JOB.update(state='done')
        else: JOB.update(state='error', error=JOB.get('error') or '書き出しの途中で止まりました', log='\n'.join(log[-12:]))
    except Exception as e:
        JOB.update(state='error', error=str(e))
    finally: JOB.pop('proc', None)
def start_job(pid):
    with JLOCK:
        if JOB.get('state') == 'running': raise RuntimeError('いま、ほかの動画を書き出しています')
        JOB.clear(); JOB.update(state='running', id=pid, phase='check', t0=time.time(), done=0, total=0)
        threading.Thread(target=run_job, args=(pid,), daemon=True).start()

# ---------- HTTP ----------
ROUTES = dict(bgm=(None, '.ogg'), voice=(os.path.join(proj.CACHE, 'voice'), '.wav'), out=(OUT, None), prev=(os.path.join(proj.CACHE, 'prev'), '.jpg'))      # bgm は、そのときの素材の場所から
URLS = dict(gemini.URLS, **claude.URLS, extract=extract.PAGE)                           # 画面のボタンから、いつものブラウザーで開けるページ（ここにあるものだけ）
def oc_source(src):
    """名前を変えて登録するときの、もとのキャラ（モブなど）。もとのキャラが「名前を変えて作ったキャラ」なら、その、もとの絵をたどる"""
    c = CAST.get(src); d = (c.get('_d') or c).get('dir') if c else None
    if not c or not d or not compat.has_sprite(d): raise RuntimeError('このキャラには立ち絵がないので、名前を変えて登録できません')
    if c.get('own'):
        e = compat.own_chars().get(src) or {}
        if not e.get('srcdir'): raise RuntimeError('このキャラは、自分の絵で作ったオリジナルキャラです（「直す」で名前を変えられます）')
        return dict(src=e.get('src') or '', srcdir=e['srcdir'], srcname=e.get('srcname') or '', voice=src)
    return dict(src=src, srcdir=d, srcname=c.get('full') or c['name'], voice=src)
def oc_voice(src, k):
    """もとのキャラに「声の設定」で声をえらんであれば、新しいキャラも同じ声にしておく（あとで変えられる）"""
    c = compat.conf(); m = (c.get('voice') or {}).get('map') or {}
    if src in m and k not in m: m[k] = dict(m[src]); compat.conf_save(c)
def reload_assets():
    """素材を読み直す（自分の素材を足したあと・抽出ツールで素材が増えたあと・素材の場所を変えたあと）"""
    for w in WORKERS.values(): w.stop()                                  # 絵を描く係は、次に使うときに新しい素材で起動し直す
    compat.refresh(); recast(); renames(); VV['t'] = 0; return meta()
def extract_info(scan=True):
    """「抽出」タブに出す様子。抽出ツールが見つかって素材の場所が変わったときと、抽出ツールを閉じたときは、素材を読み直す"""
    a = compat.ASSETS; o = extract.info(scan); was = EXT.get('running'); EXT['running'] = o.get('running'); sig = compat.assets_sig()
    if compat.find_assets() != a or (was and not o.get('running')) or (EXT.get('sig') not in (None, sig) and not o.get('running')): o['meta'] = reload_assets(); sig = compat.assets_sig()      # 一覧の書きかわり（アプリの外で抽出ツールを使ったとき）も見る
    EXT['sig'] = sig
    o.update(assets=compat.ASSETS if os.path.isdir(compat.ASSETS) else '', picked=bool(compat.conf().get('assets')), have=meta_have())
    return o
EXT = {}
def meta_have():
    game = compat.game_bgs(); mdir = os.path.join(compat.ASSETS, '音楽'); ses = compat.se_index()
    return dict(bg=len(game), bgm=sum(1 for f in os.listdir(mdir) if f.endswith('.ogg')) if os.path.isdir(mdir) else 0, se=sum(1 for n in ses if not n.startswith(compat.MY)),
                pic=sum(1 for c in CAST.values() if 'dir' in c), auto=sum(1 for c in CAST.values() if c.get('auto') and 'dir' in c))
def pick_folder(title):
    """フォルダーをえらぶ窓を出す（専用ウィンドウ版だけ）。えらばなければ空"""
    f = HOOK.get('pick'); return (f(title) or '') if f else ''
def set_assets(B):
    """ゲームの素材の場所を、自分でえらぶ（空なら、自動に戻す）"""
    d = str(B.get('dir') or '').strip().strip('"'); c = compat.conf()
    if B.get('pick'):
        d = pick_folder('ゲームの素材が入っているフォルダー（BlueArchive_素材）をえらんでください')
        if not d: return dict(cancel=True)
    if d:
        d = os.path.normpath(d)
        if not os.path.isdir(d): raise RuntimeError('そのフォルダーが見つかりません')
        if not any(os.path.exists(os.path.join(d, n)) for n in ('立ち絵一覧.csv', '背景', '音楽', '効果音')): raise RuntimeError('そこには素材が見つかりません（抽出ツールの「素材のフォルダ」＝「背景」「音楽」「立ち絵」などが入っているフォルダーをえらんでください）')
        c['assets'] = d
    else: c.pop('assets', None)
    compat.conf_save(c); return dict(meta=reload_assets())
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(s, *a): pass
    def host_ok(s): return s.headers.get('Host', '') in (f'127.0.0.1:{PORT}', f'localhost:{PORT}')
    def send(s, code, body, ctype='application/json; charset=utf-8', extra=None):
        s.send_response(code); s.send_header('Content-Type', ctype); s.send_header('Content-Length', str(len(body))); s.send_header('Cache-Control', 'no-store'); s.send_header('X-Content-Type-Options', 'nosniff')
        for k, v in (extra or {}).items(): s.send_header(k, v)
        s.end_headers()
        if s.command != 'HEAD': s.wfile.write(body)
    def ok(s, o): s.send(200, jdump(o))
    def err(s, msg, code=400): s.send(code, jdump(dict(ok=False, error=msg)))
    def file(s, path, cache=False):
        """ファイルを返す（動画や音を途中から再生できるよう、Range に対応）"""
        if not path or not os.path.isfile(path): return s.err('ファイルがありません', 404)
        n = os.path.getsize(path); a, b = 0, n - 1; code = 200; m = re.match(r'bytes=(\d*)-(\d*)', s.headers.get('Range', ''))
        if m and (m.group(1) or m.group(2)):
            if m.group(1): a = int(m.group(1)); b = min(n - 1, int(m.group(2))) if m.group(2) else n - 1
            else: a = max(0, n - int(m.group(2)))
            if a > b or a >= n: s.send_response(416); s.send_header('Content-Range', f'bytes */{n}'); s.send_header('Content-Length', '0'); s.end_headers(); return
            code = 206
        s.send_response(code); s.send_header('Content-Type', mimetypes.guess_type(path)[0] or 'application/octet-stream'); s.send_header('Content-Length', str(b - a + 1)); s.send_header('Accept-Ranges', 'bytes')
        s.send_header('Cache-Control', 'max-age=86400' if cache else 'no-store'); s.send_header('X-Content-Type-Options', 'nosniff')
        if code == 206: s.send_header('Content-Range', f'bytes {a}-{b}/{n}')
        s.end_headers()
        try:
            with open(path, 'rb') as f:
                f.seek(a); left = b - a + 1
                while left > 0:
                    buf = f.read(min(1 << 18, left))
                    if not buf: break
                    s.wfile.write(buf); left -= len(buf)
        except (ConnectionError, OSError): pass
    def do_GET(s):
        if not s.host_ok(): return s.err('forbidden', 403)
        u = urllib.parse.urlparse(s.path); q = dict(urllib.parse.parse_qsl(u.query)); path = urllib.parse.unquote(u.path)
        try:
            if path == '/': return s.send(200, open(os.path.join(HERE, 'ui', 'index.html'), encoding='utf-8').read().replace('__TOKEN__', TOKEN).encode('utf-8'), 'text/html; charset=utf-8')
            if path == '/api/ping': return s.ok(dict(ok=True, app='ba-studio', ui=MODE['ui']))
            m = re.fullmatch(r'/ui/([A-Za-z0-9_\-]+\.(?:png|ico|svg|css|js))', path)
            if m: return s.file(os.path.join(HERE, 'ui', m.group(1)))
            m = re.fullmatch(r'/img/face/([A-Za-z0-9_]+)/([A-Za-z0-9_]*)\.jpg', path)
            if m: return s.file(face_icon(m.group(1), m.group(2)), cache=True)
            m = re.fullmatch(r'/img/oc/(oc_[a-z0-9]{4,16})/([A-Za-z0-9_]{1,24})\.png', path)      # オリジナルキャラの絵（窓の中で見せる用）
            if m: return s.file(ownchar.picture(m.group(1), m.group(2)))
            m = re.fullmatch(r'/img/bg/([^/\\]+)\.jpg', path)
            if m: return s.file(bg_thumb(m.group(1)), cache=True)
            m = re.fullmatch(r'/media/se/([^/\\]+)\.wav', path)                  # 名前から台帳で場所を引く（名前をそのまま場所にはしない）
            if m: return s.file(se_index().get(m.group(1)), cache=not m.group(1).startswith(compat.MY))
            m = re.fullmatch(r'/media/pv/([A-Za-z0-9_\-]{1,24})/([0-9a-f]{14}\.wav)', path)      # 行に割り当てた音声ファイル
            if m: return s.file(os.path.join(proj.vdir(m.group(1)), m.group(2)))
            m = re.fullmatch(r'/media/(bgm|voice|out|prev)/([^/\\]+)', path)
            if m:
                d, ext = ROUTES[m.group(1)]; name = m.group(2); d = d or os.path.join(compat.ASSETS, '音楽')
                if name in ('.', '..') or (ext and not name.endswith(ext)): return s.err('forbidden', 403)
                if m.group(1) == 'bgm' and name.startswith(compat.MY): return s.file(compat.own('bgm').get(name[:-len(ext)]))      # 自分の曲
                return s.file(os.path.join(d, name), cache=m.group(1) == 'bgm')
            if path.startswith('/api/'):
                if s.headers.get('X-Token') != TOKEN: return s.err('forbidden', 403)
                if path == '/api/meta': return s.ok(meta())
                if path == '/api/projects': return s.ok(dict(list=projects()))
                if path == '/api/project':
                    if not valid_id(q.get('id')) or not os.path.exists(ppath(q['id'])): return s.err('台本がありません', 404)
                    P = proj.load(ppath(q['id'])); v = videos(q['id'])                # _ で始まる項目は画面用（保存のときに外す）: 書き出しずみの動画
                    if v: P['_video'] = os.path.basename(v[0]); P['_vt'] = round(os.path.getmtime(v[0]))
                    return s.ok(P)
                if path == '/api/job': return s.ok(job_status())
                if path == '/api/engines': return s.ok(engines_info('fresh' in q))
                if path == '/api/ai': return s.ok(ai_state())
                if path == '/api/extract': return s.ok(extract_info('quick' not in q))
                if path == '/api/fonts': return s.ok(dict(list=subs.fonts('fresh' in q), dir=subs.own_fonts()))      # 字幕に使える字体（この PC に入っているもの）
                if path == '/api/se':
                    w = [x for x in q.get('q', '').lower().split() if x]; ns = [n for n in sorted(se_index()) if all(x in n.lower() for x in w)]
                    return s.ok(dict(total=len(ns), list=ns[:300]))
            return s.err('not found', 404)
        except Exception as e:
            return s.err(f'{type(e).__name__}: {e}', 500)
    do_HEAD = do_GET
    def do_POST(s):
        if not s.host_ok() or s.headers.get('X-Token') != TOKEN: return s.err('forbidden', 403)
        try:
            n = int(s.headers.get('Content-Length') or 0); raw = s.rfile.read(n) if n else b''; u = urllib.parse.urlparse(s.path); path = u.path
            if path == '/api/vfile':                                             # 音声ファイルそのものを受け取る（中身は JSON ではない）
                q = dict(urllib.parse.parse_qsl(u.query)); return s.ok(dict(ok=True, **put_vfile(q.get('id'), q.get('name') or '', raw)))
            B = json.loads(raw.decode('utf-8')) if raw else {}
            if path in ('/api/still', '/api/info', '/api/thumb', '/api/voice'):
                op = path.rsplit('/', 1)[1]; P = B.get('proj') or {}
                if op == 'voice':                                                # その行の声のソフトを起動しておく（まだ声を作っていないときだけ）
                    ms = ask('info', P).get('marks') or []; i = B.get('row'); m = ms[i] if isinstance(i, int) and 0 <= i < len(ms) else None
                    if m and m.get('eng') and not m.get('v'): ensure_engine(m['eng'])
                if op == 'thumb' and not valid_id(P.get('id')): return s.err('先に台本を保存してください')
                r = ask(op, P, **{k: B[k] for k in ('row', 't', 'w') if k in B})
                if r.get('path'):
                    d = os.path.basename(os.path.dirname(r['path'])); f = os.path.basename(r.pop('path'))
                    r['url'] = (f"/media/pv/{d[:-2]}/{f}" if d.endswith('_声') else f"/media/{'voice' if d == 'voice' else 'prev'}/{f}") + f'?v={time.time():.3f}'
                return s.ok(r)
            if path == '/api/voices': return s.ok(dict(ok=True, list=speakers(B.get('eng'))))
            if path == '/api/vmap': return s.ok(dict(ok=True, voice=set_voice(B)))
            if path == '/api/conf':
                c = compat.conf(); c.setdefault('voice', {})['aivoice_dll'] = str(B.get('aivoice_dll') or '').strip().strip('"')[:400]; compat.conf_save(c); return s.ok(engines_info(True))
            if path == '/api/lines': t = lines_text(B.get('proj') or {}, B.get('who') or None); return s.ok(dict(ok=True, text=t, n=len(t.split('\n')) if t else 0))
            if path == '/api/reload': return s.ok(reload_assets())               # 自分の素材を足したあとなどに、素材を読み直す
            if path == '/api/openurl':
                if B.get('what') not in URLS: return s.err('開けないページです')
                if B['what'] == 'extract' and not extract.find(False): extract.start_wait()      # 抽出ツールの配布ページを開いた: ダウンロードした zip が来るのを待つ
                if not os.environ.get('BA_NOBROWSER'): webbrowser.open(URLS[B['what']])            # BA_NOBROWSER は点検用（ブラウザーを開かない）
                return s.ok(dict(ok=True))
            if path.startswith('/api/extract/'):
                op = path[13:]
                if op == 'open': extract.open_tool(); EXT['running'] = True
                elif op == 'unpack':                                             # 見つけた zip を展開して、使えるようにする
                    z = extract.find_zip()
                    if not z: return s.err('抽出ツールの zip が見つかりません。ダウンロードが終わっているか、確かめてください。')
                    extract.unpack(z); extract.ST['msg'] = '抽出ツールを展開して、使えるようにしました。'
                elif op == 'dir':
                    d = pick_folder('抽出ツールのフォルダー（ブルアカ素材抽出.exe が入っているフォルダー）をえらんでください') if B.get('pick') else B.get('dir')
                    if B.get('pick') and not d: return s.ok(dict(ok=True, cancel=True, **extract_info()))
                    extract.set_dir(d)
                elif op == 'assets':
                    r = set_assets(B)
                    if r.get('cancel'): return s.ok(dict(ok=True, cancel=True, **extract_info()))
                elif op == 'stopwait': extract.stop_wait()
                elif op == 'folder':                                             # 抽出ツールのフォルダー・素材のフォルダーを、エクスプローラーで開く
                    d = extract.find() if B.get('what') == 'tool' else compat.ASSETS
                    if d and os.path.isdir(d): os.startfile(d)
                else: return s.err('not found', 404)
                return s.ok(dict(ok=True, **extract_info()))
            if path.startswith('/api/ai/'): return s.ok(dict(ok=True, **ai(path[8:], B)))
            if path.startswith('/api/oc/'):                                      # オリジナルキャラ（ownchar.py）: 中身を見る / 作る・直す / 消す
                op = path[8:]
                if op == 'info': return s.ok(dict(ok=True, **ownchar.info(B.get('id'))))
                if op == 'save':
                    src = oc_source(B.get('src')) if B.get('src') and not B.get('id') else None      # src があれば、いまあるキャラ（モブなど）の名前を変えて、新しいキャラとして登録する
                    k = ownchar.save(B, set(EXJP), src)
                    if src: oc_voice(src['voice'], k)
                    for f in glob.glob(os.path.join(proj.CACHE, 'face', glob.escape(k) + '__*.jpg')): os.remove(f)      # 顔の小さな絵は、作り直す
                    return s.ok(dict(ok=True, id=k, meta=reload_assets()))
                if op == 'delete':
                    ownchar.remove(B.get('id')); c = compat.conf(); m = (c.get('voice') or {}).get('map') or {}
                    if B.get('id') in m: del m[B['id']]; compat.conf_save(c)      # そのキャラにえらんであった声の設定も片づける
                    return s.ok(dict(ok=True, meta=reload_assets()))
                return s.err('not found', 404)
            if path == '/api/save': return s.ok(dict(ok=True, id=save_project(B.get('proj') or {})))
            if path == '/api/delete':
                pid = B.get('id')
                if not valid_id(pid) or not os.path.exists(ppath(pid)): return s.err('台本がありません', 404)
                os.makedirs(TRASH, exist_ok=True); os.replace(ppath(pid), os.path.join(TRASH, f"{pid}_{time.strftime('%Y%m%d_%H%M%S')}.json")); return s.ok(dict(ok=True))
            if path == '/api/import': return s.ok(dict(ok=True, **parse_script(B.get('text') or '', bool(B.get('wide')))))
            if path == '/api/build':
                P = B.get('proj') or {}; pid = save_project(P); start_job(pid); return s.ok(dict(ok=True, id=pid))
            if path == '/api/cancel':
                p = JOB.get('proc')
                if JOB.get('state') == 'running' and p is not None: JOB['state'] = 'cancel'; kill_tree(p)
                return s.ok(dict(ok=True))
            if path == '/api/subprev': return s.ok(dict(ok=True, **sub_preview(B)))
            if path == '/api/subdef':                                            # この見た目を、新しい動画の標準にする（空なら、標準に戻す）
                c = compat.conf(); v = subs.clean(B.get('sub'))
                if v: c['sub_default'] = v
                else: c.pop('sub_default', None)
                compat.conf_save(c); return s.ok(dict(ok=True, subdef=v or None))
            if path == '/api/open':
                t = B.get('what'); d = proj.SCRIPTS if t == 'scripts' else compat.own_dirs() if t == 'own' else os.path.join(compat.own_dirs(), '字体') if t == 'fonts' else OUT
                if not os.environ.get('BA_NOBROWSER'): os.startfile(d)           # BA_NOBROWSER は点検用（フォルダーの窓を開かない）
                return s.ok(dict(ok=True))
            if path == '/api/title':
                if HOOK['title']: HOOK['title'](str(B.get('title') or '')[:120])
                return s.ok(dict(ok=True))
            if path == '/api/clip': return s.ok(dict(text=clip_text()))          # 文字の欄の右クリック「貼り付け」用
            if path == '/api/quit':
                s.ok(dict(ok=True)); threading.Thread(target=HOOK['quit'] or shutdown, daemon=True).start(); return
            return s.err('not found', 404)
        except Exception as e:
            return s.err(str(e) if isinstance(e, RuntimeError) else f'{type(e).__name__}: {e}', 500)

def clip_text():
    """クリップボードに入っている文字（文字でなければ空）。画面の「貼り付け」を押したときだけ読む"""
    import ctypes
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.OpenClipboard.argtypes = [ctypes.c_void_p]; u.GetClipboardData.restype = ctypes.c_void_p; k.GlobalLock.restype = ctypes.c_void_p; k.GlobalLock.argtypes = [ctypes.c_void_p]; k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    for i in range(6):
        if u.OpenClipboard(None): break
        time.sleep(.05)
    else: return ''
    try:
        h = u.GetClipboardData(13)                                         # 13 = 文字（Unicode）
        p = k.GlobalLock(h) if h else None
        if not p: return ''
        try: return ctypes.wstring_at(p)[:20000]
        finally: k.GlobalUnlock(h)
    finally: u.CloseClipboard()

class Srv(ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(s, request, client_address):
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)): return       # 画面のほうが通信を切っただけ（記録に残さない）
        super().handle_error(request, client_address)

SRV = None
def shutdown():
    time.sleep(.3)
    kill_tree(JOB.get('proc'))
    for w in WORKERS.values(): w.stop()
    kill_engines()                                # このツールが起動した VOICEVOX だけを止める（もとから動いていたものには、さわらない）
    if SRV is not None: SRV.shutdown()

MODE = dict(ui='window')                                 # 画面の出し方（window = アプリ用の窓、browser = いつものブラウザー）
def _ping():
    try: return json.loads(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/api/ping', timeout=1.5).read())
    except Exception: return {}
def running():
    """もう起動しているか（同じ PC で 2 つは動かせない）"""
    return _ping().get('app') == 'ba-studio'
def running_ui(): return _ping().get('ui') or 'window'
def start_thread():
    """app.py 用: サーバーを裏のスレッドで動かして、画面の URL を返す"""
    global SRV
    SRV = Srv(('127.0.0.1', PORT), H)
    threading.Thread(target=SRV.serve_forever, daemon=True).start(); return f'http://127.0.0.1:{PORT}/'
def cleanup():
    kill_tree(JOB.get('proc'))
    for w in WORKERS.values(): w.stop()
    kill_engines()                                # このツールが起動した VOICEVOX だけを止める

def main():
    global SRV
    url = f'http://127.0.0.1:{PORT}/'
    try:                                                 # もう開いているなら、ブラウザーでその画面を出すだけ
        if json.loads(urllib.request.urlopen(url + 'api/ping', timeout=1.5).read()).get('app') == 'ba-studio':
            print('もう起動しています。ブラウザーで開きます。'); webbrowser.open(url); return
    except Exception: pass
    SRV = Srv(('127.0.0.1', PORT), H); MODE['ui'] = 'browser'
    print('動画作成支援ツールを起動しました。'); print('  画面: ' + url); print('  このウィンドウを閉じる（または画面の「終了」を押す）と、ツールが終わります。')
    if '--no-browser' not in sys.argv: threading.Timer(.6, lambda: webbrowser.open(url)).start()
    try: SRV.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        kill_tree(JOB.get('proc'))
        for w in WORKERS.values(): w.stop()
        kill_engines()

if __name__ == '__main__': main()
