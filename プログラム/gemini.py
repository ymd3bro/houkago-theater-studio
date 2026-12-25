# Gemini（Google の AI）に台本を書いてもらう。
#   ・API キーは、使う人が Google AI Studio（https://aistudio.google.com/apikey）で作って、アプリの画面から入れる。
#     キーは Windows の保護機能（DPAPI。この PC のこのユーザーでしか開けない）で暗号化して 設定\gemini.key に置く。画面にも記録にも出さない。
#   ・Google へ送るのは「AI に書いてもらう」を押したときだけで、送る中身は 注文の文（お題・登場人物・きまり）だけ。
#   ・キーがなくても、注文の文をコピーして Gemini のサイトに貼り、返事を貼り付けて読み込める（prompt() の文は同じ）。
#   API: POST https://generativelanguage.googleapis.com/v1beta/models/<モデル>:generateContent （ヘッダー x-goog-api-key）
import os, re, json, ctypes, urllib.request, urllib.error
from ctypes import wintypes
import paths, compat

BASE = 'https://generativelanguage.googleapis.com'
_t = os.environ.get('BA_GEMINI_BASE', '')                                # 点検用: 自分の PC の中の見本サーバーにだけ、向け先を変えられる
if re.fullmatch(r'http://(127\.0\.0\.1|localhost):\d+', _t): BASE = _t
KEYFILE = os.path.join(compat.CONF, 'gemini.key')
PREFER = ['gemini-helium', 'gemini-3.8-flash', 'gemini-3.6-flash', 'gemini-3.5-flash-lite']      # 2026-12 時点で無料枠のあるモデル（上から順に、あるものを使う）
URLS = dict(key='https://aistudio.google.com/apikey', gemini='https://gemini.google.com/app')      # 画面のボタンから、いつものブラウザーで開くページ

# ---------- キーの保管（DPAPI） ----------
class _BLOB(ctypes.Structure): _fields_ = [('n', wintypes.DWORD), ('p', ctypes.POINTER(ctypes.c_char))]
def _dp(data, enc):
    c32, k32 = ctypes.windll.crypt32, ctypes.windll.kernel32; buf = ctypes.create_string_buffer(data, len(data)); src = _BLOB(len(data), buf); out = _BLOB()
    f = c32.CryptProtectData if enc else c32.CryptUnprotectData
    if not f(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(out)): raise RuntimeError('キーを保管できませんでした')
    try: return ctypes.string_at(out.p, out.n)
    finally: k32.LocalFree.argtypes = [ctypes.c_void_p]; k32.LocalFree(ctypes.cast(out.p, ctypes.c_void_p))
LABEL = 'Gemini'
def available(): return True
def is_auth(e): return str(e).startswith((MSG[401], MSG[403]))            # キーがまちがっている・使えない、というエラーか
def has_key(): return os.path.isfile(KEYFILE) and os.path.getsize(KEYFILE) > 0
def ready(): return has_key()
def signin(): return False
def set_key(k):
    k = (k or '').strip()
    if not re.fullmatch(r'[\x21-\x7e]{20,200}', k): raise RuntimeError('API キーの形ではないようです（空白や改行が入っていないか、確かめてください）')
    os.makedirs(compat.CONF, exist_ok=True)
    with open(KEYFILE + '.part', 'wb') as f: f.write(_dp(k.encode('ascii'), True))
    os.replace(KEYFILE + '.part', KEYFILE)
def clear_key():
    if os.path.exists(KEYFILE): os.remove(KEYFILE)
def _key():
    if not has_key(): raise RuntimeError('Gemini の API キーが、まだ登録されていません')
    try:
        with open(KEYFILE, 'rb') as f: return _dp(f.read(), False).decode('ascii')
    except Exception: raise RuntimeError('保管してあるキーを開けませんでした。もう一度、キーを登録してください')

# ---------- API ----------
MSG = {400: 'Gemini に注文を受け取ってもらえませんでした', 401: 'API キーが正しくないか、期限が切れています（作ったばかりのキーは、1 分ほど待つと使えるようになります）', 403: 'この API キーでは使えません（キーの制限や、Google 側の設定を確かめてください）',
       404: 'えらんだモデルが見つかりません（「Gemini の設定」でモデルをえらび直してください）', 429: '無料枠の回数をこえました。少し待ってから、もう一度ためしてください', 500: 'Gemini の側でエラーが起きました。少し待ってから、もう一度ためしてください',
       503: 'Gemini がいま混んでいます。少し待ってから、もう一度ためしてください', 504: 'Gemini の返事が時間切れになりました。もう一度ためしてください'}
def _call(path, body=None, timeout=180):
    key = _key(); r = urllib.request.Request(BASE + path, method='POST' if body is not None else 'GET', data=None if body is None else json.dumps(body).encode('utf-8'), headers={'x-goog-api-key': key, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=paths.tls()) as f: return json.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read().decode('utf-8', 'replace')).get('error') or {}
        except Exception: d = {}
        detail = str(d.get('message') or '').replace(key, '***')[:240]; why = MSG.get(e.code, f'Gemini からエラーが返りました（{e.code}）')
        if e.code == 400 and re.search(r'API key|API_KEY', detail, re.I): why = MSG[401]
        raise RuntimeError(why + (f'\n［Gemini の返事］{detail}' if detail else ''))
    except urllib.error.URLError as e:
        raise RuntimeError(f'Gemini につながりませんでした（インターネットにつながっているか、確かめてください）: {str(e.reason)[:120]}')
    except TimeoutError: raise RuntimeError(MSG[504])
def models():
    """台本を書けるモデルの名前（おすすめ順）"""
    try: d = _call('/v1beta/models?pageSize=200', timeout=30)
    except RuntimeError as e:
        if '注文を受け取って' not in str(e): raise
        d = _call('/v1beta/models', timeout=30)
    ns = [m.get('name', '').split('/')[-1] for m in d.get('models', []) if 'generateContent' in (m.get('supportedGenerationMethods') or [])]
    ns = [n for n in ns if n.startswith('gemini') and not re.search(r'embed|image|tts|audio|live|robot|computer|vision', n)]
    return [n for n in PREFER if n in ns] + sorted(n for n in ns if n not in PREFER)
def model():
    return (compat.conf().get('gemini') or {}).get('model') or PREFER[0]
def set_model(m):
    if not re.fullmatch(r'[A-Za-z0-9.\-_]{3,80}', m or ''): raise RuntimeError('モデルの名前が正しくありません')
    c = compat.conf(); c.setdefault('gemini', {})['model'] = m; compat.conf_save(c)
def generate(text, mdl=None):
    """注文の文を送って、返事の文を受け取る"""
    mdl = mdl or model(); d = _call(f'/v1beta/models/{mdl}:generateContent', dict(contents=[dict(role='user', parts=[dict(text=text)])]))
    cs = d.get('candidates') or []
    if not cs:
        why = (d.get('promptFeedback') or {}).get('blockReason')
        raise RuntimeError('Gemini から台本が返ってきませんでした' + (f'（理由: {why}）。お題の書き方を変えてみてください' if why else ''))
    out = ''.join(p.get('text', '') for p in (cs[0].get('content') or {}).get('parts', []) if not p.get('thought')).strip()
    if not out: raise RuntimeError(f"Gemini の返事が空でした（終わり方: {cs[0].get('finishReason', '?')}）。もう一度ためすか、お題を変えてみてください")
    return dict(text=out, model=d.get('modelVersion') or mdl, cut=cs[0].get('finishReason') not in (None, 'STOP'))

# ---------- 注文の文 ----------
LENS = {'10': ('約30秒', 10), '20': ('約1分', 20), '40': ('約2分半', 40), '80': ('約5分', 80)}
MOODS = {'comedy': 'コメディ（テンポよく、最後にオチをつける）', 'cozy': 'ほのぼの日常（やさしい空気で、小さな出来事を楽しく）', 'serious': 'シリアス（緊張感のある場面。ただし人が死ぬ話にはしない）', 'moving': '少しいい話（最後に温かい気持ちになる）',
         'mystery': 'ミステリー風（小さな謎と、その種明かし）', 'spooky': '怖い話ふう（こわがらせるが、最後は安心できる種明かしにする。人が死ぬ話にはしない）'}
EXWORDS = ['ふつう', 'ほほえみ', '笑い', 'おどろき', '不安', 'しかめ顔', '照れ', 'ため息', '怒り', 'あわてる', 'むくれる', '得意げ', '悲しい', '真剣']
def prompt(B, cast, bgs):
    """B = 画面で入れた注文、cast = [(名前, 所属)…]（出したい人）、bgs = えらべる背景の名前"""
    n = LENS.get(str(B.get('len')), LENS['20']); mood = MOODS.get(B.get('mood'), MOODS['comedy']); wide = bool(B.get('wide')); cap = 44 if wide else 40
    who = '\n'.join(f'・{nm}（{sub}）' if sub else f'・{nm}' for nm, sub in cast) or '・（指定なし。お題に合う生徒を 2〜3 人えらぶ）'
    sensei = '「先生」（シャーレの先生。生徒を見守る大人。一人称は「私」、おだやかな口調）も登場させる。' if B.get('sensei', True) else '先生は登場させない（生徒だけの会話にする）。'
    extra = (B.get('extra') or '').strip()[:600]; theme = (B.get('theme') or '').strip()[:400] or '（おまかせ。登場人物らしい、日常の小さな出来事）'
    bgl = '、'.join(bgs[:70])
    return f"""あなたは、スマホゲーム「ブルーアーカイブ」の二次創作（ファンが作る非公式の会話劇）の台本作家です。
下の注文に合わせて、オリジナルの会話劇の台本を 1 本書いてください。

# 注文
お題: {theme}
雰囲気: {mood}
長さ: セリフ {n[1]} 個くらい（動画にして{n[0]}）。{'横長の動画（じっくり見せる）' if wide else '縦長のショート動画（最初の 2 行で引きつける）'}
登場人物:
{who}
{sensei}
{('そのほかの注文: ' + extra) if extra else ''}

# 書き方（この形だけで出力する。前置き・説明・あとがき・Markdown の記号は書かない）
1 行め: 題名：<12 文字以内の題名>
場面の変わり目: 【場所の名前｜背景】　… 背景は、下の「えらべる背景」から、名前をそのまま 1 つ書く
セリフ: 名前（表情）「セリフ」　… 表情は、次のどれか: {'、'.join(EXWORDS)}
心の中の声: 名前（心の声）「セリフ」
ナレーション: 名前もかっこも付けずに、1 行でそのまま書く（少なめに）

例:
題名：消えたプリン
【シャーレのオフィス｜{bgs[0] if bgs else '色:紺'}】
ユウカ（怒り）「先生、冷蔵庫のプリンを知りませんか？」
先生（あわてる）「えっ、私は食べてないよ」
ユウカ（心の声）「……目が泳いでいるわね」

# きまり（かならず守る）
・最初の行は「題名：」、次の行は場面（【 】）で始める。場面は 1〜{3 if n[1] <= 20 else 5} 個。
・1 つのセリフは全角 {cap} 文字以内。長くなるときは、同じ人のセリフを 2 つに分ける。
・登場人物の名前は、上に書いたとおりの表記（カタカナの名前、または「先生」）で書く。上にいない人は出さない。
・口調や一人称は、原作のその生徒らしくする。ただし、原作のセリフや物語をそのまま写さず、新しい会話として書く。
・全年齢向けにする。恋愛や性的な表現、体つきをからかう冗談は書かない。先生への好意は、信頼・気づかい・照れとして書く。
・人が死ぬ・大けがをする描写、いじめや差別を面白がる表現は書かない。
・実在の人物や団体、ほかの作品の名前は出さない。

# えらべる背景
{bgl}
"""
