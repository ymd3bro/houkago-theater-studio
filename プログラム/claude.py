# Claude（Anthropic の AI）に台本などを書いてもらう。Gemini（gemini.py）と同じ使い方で、どちらを使うかは画面でえらぶ。
#   ・呼び出しは Anthropic 公式の Python 用ライブラリ（anthropic）で行う。
#   ・API キーは、使う人が Claude Console（https://platform.claude.com/keys/api-keys）で作って、アプリの画面から入れる。
#     キーは Windows の保護機能（DPAPI）で暗号化して 設定\claude.key に置く。画面にも記録にも出さない。
#     キーを入れずに、この PC にあるサインイン（ant auth login・環境変数 ANTHROPIC_API_KEY など。ライブラリが自分でさがす）を使うこともできる。
#   ・Anthropic へ送るのは「AI に書いてもらう」などを押したときだけで、送る中身は注文の文だけ。
#   ・キーがなくても、注文の文をコピーして claude.ai に貼り、返事を貼り付けて読み込める（注文の文は Gemini と同じ）。
import os, re
import compat
from gemini import _dp                                                   # キーの暗号化（DPAPI）は Gemini と同じ道具を使う
try: import anthropic
except Exception: anthropic = None                                       # 部品が入っていない（古い配布版など）: Claude の API は使えない。貼り付け方式は使える

LABEL = 'Claude'
BASE = None
_t = os.environ.get('BA_CLAUDE_BASE', '')                                # 点検用: 自分の PC の中の見本サーバーにだけ、向け先を変えられる
if re.fullmatch(r'http://(127\.0\.0\.1|localhost):\d+', _t): BASE = _t
KEYFILE = os.path.join(compat.CONF, 'claude.key')
PREFER = ['claude-opus-5-6', 'claude-sonnet-5-6', 'claude-haiku-5-5', 'claude-opus-5-5', 'claude-fable-5-2']      # 一覧の上に出す順（上から順に、あるものを使う）
URLS = dict(claude_key='https://platform.claude.com/keys/api-keys', claude='https://claude.ai/new')      # 画面のボタンから、いつものブラウザーで開くページ
FALLBACK = re.compile(r'claude-(fable-5-[12]|mythos-5-[12]|opus-5(-[56])?|sonnet-5-[56])')      # 断られたときに、別のモデルで書き直してもらう仕組み（fallbacks）が使えるモデル
FB_BETA = 'server-side-fallback-2026-07-01'

class AuthError(RuntimeError): pass
def available(): return anthropic is not None
def is_auth(e): return isinstance(e, AuthError)

# ---------- キーの保管（DPAPI） ----------
def has_key(): return os.path.isfile(KEYFILE) and os.path.getsize(KEYFILE) > 0
def set_key(k):
    k = (k or '').strip()
    if not re.fullmatch(r'[\x21-\x7e]{20,300}', k): raise RuntimeError('API キーの形ではないようです（空白や改行が入っていないか、確かめてください）')
    os.makedirs(compat.CONF, exist_ok=True)
    with open(KEYFILE + '.part', 'wb') as f: f.write(_dp(k.encode('ascii'), True))
    os.replace(KEYFILE + '.part', KEYFILE)
def clear_key():
    if os.path.exists(KEYFILE): os.remove(KEYFILE)
def _key():
    try:
        with open(KEYFILE, 'rb') as f: return _dp(f.read(), False).decode('ascii')
    except Exception: raise RuntimeError('保管してあるキーを開けませんでした。もう一度、キーを登録してください')
def _conf(): return compat.conf().get('claude') or {}
def _save(**kw):
    c = compat.conf(); c.setdefault('claude', {}).update(kw); compat.conf_save(c)
def signin(): return bool(_conf().get('signin'))                         # キーを入れずに、この PC のサインインを使う設定か
def ready(): return available() and (has_key() or signin())

# ---------- API ----------
def _client():
    if not available(): raise RuntimeError('Claude を使うための部品（anthropic）が、このアプリに入っていません。最新の配布版を入れ直すか、「キーを使わない方法」を使ってください')
    kw = dict(max_retries=2, timeout=600.0)
    if BASE: kw['base_url'] = BASE
    if has_key(): return anthropic.Anthropic(api_key=_key(), **kw), _key()
    if signin():
        try: return anthropic.Anthropic(**kw), ''                         # キーなし: 環境変数や ant auth login のサインインを、ライブラリがさがす
        except Exception: raise AuthError('この PC に、Claude のサインインが見つかりませんでした（ant auth login をやり直すか、API キーを登録してください）')
    raise RuntimeError('Claude の API キーが、まだ登録されていません')
def _why(e, key=''):
    """ライブラリのエラー → 画面に出す文"""
    A = anthropic; detail = str(getattr(e, 'message', '') or '')[:240]
    if key: detail = detail.replace(key, '***')
    tail = f'\n［Claude の返事］{detail}' if detail else ''
    if isinstance(e, A.AuthenticationError): return AuthError('API キー（またはサインイン）が正しくないか、期限が切れています' + tail)
    if isinstance(e, A.PermissionDeniedError): return AuthError('このキーでは使えません（Claude Console で、組織やワークスペースの設定を確かめてください）' + tail)
    if isinstance(e, A.NotFoundError): return RuntimeError('えらんだモデルが見つからないか、このキーでは使えません（「AI の設定」でモデルをえらび直してください）' + tail)
    if isinstance(e, A.RateLimitError): return RuntimeError('利用の上限に達しました。少し待ってから、もう一度ためしてください' + tail)
    if isinstance(e, A.BadRequestError): return RuntimeError('Claude に注文を受け取ってもらえませんでした' + tail)
    if isinstance(e, A.APITimeoutError): return RuntimeError('Claude の返事が時間切れになりました。もう一度ためしてください')
    if isinstance(e, A.APIConnectionError): return RuntimeError('Claude につながりませんでした（インターネットにつながっているか、確かめてください）')
    if isinstance(e, A.APIStatusError):
        if e.status_code == 402 or getattr(e, 'type', None) == 'billing_error': return RuntimeError('Claude の利用料の残高（クレジット）が足りません。Claude Console の Billing で確かめてください' + tail)
        if e.status_code >= 500 or getattr(e, 'type', None) == 'overloaded_error': return RuntimeError('Claude がいま混んでいるか、Claude の側でエラーが起きました。少し待ってから、もう一度ためしてください' + tail)
        return RuntimeError(f'Claude からエラーが返りました（{e.status_code}）' + tail)
    return RuntimeError(f'Claude を呼び出せませんでした: {str(e)[:160]}')
def _sup(x):
    try: return bool(x.supported)
    except Exception: return None
def models():
    """台本を書けるモデルの名前（おすすめ順）。ついでに、モデルごとの「できること」を控えておく"""
    cl, key = _client(); ns = []; caps = {}
    try:
        for m in cl.models.list():                                        # 続きのページも、ライブラリが自分で読む
            if not str(m.id).startswith('claude'): continue
            ns.append(m.id); c = getattr(m, 'capabilities', None)
            caps[m.id] = dict(effort=_sup(getattr(c, 'effort', None)) if c else None, max=getattr(m, 'max_tokens', None))
    except anthropic.APIError as e: raise _why(e, key) from None
    except AuthError: raise
    except Exception as e: raise (AuthError('この PC に、Claude のサインインが見つかりませんでした（ant auth login をやり直すか、API キーを登録してください）') if not key else _why(e, key)) from None
    _save(caps=caps)
    return [n for n in PREFER if n in ns] + sorted((n for n in ns if n not in PREFER), reverse=True)
def model(): return _conf().get('model') or PREFER[0]
def set_model(m):
    if not re.fullmatch(r'[A-Za-z0-9.\-_]{3,80}', m or ''): raise RuntimeError('モデルの名前が正しくありません')
    _save(model=m)
def use_signin(on):
    """キーを入れずに、この PC のサインインを使う（on=True のときは、つながるかを確かめる）"""
    if not on: _save(signin=False); return []
    if has_key(): raise RuntimeError('API キーが登録されているあいだは、キーのほうを使います（サインインを使うときは、先にキーを消してください）')
    _save(signin=True)
    try: return models()
    except Exception: _save(signin=False); raise
def _text(msg):
    return ''.join(b.text for b in msg.content if b.type == 'text').strip()
def generate(text, mdl=None):
    """注文の文を送って、返事の文を受け取る"""
    mdl = mdl or model(); cl, key = _client(); cap = (_conf().get('caps') or {}).get(mdl) or {}
    base = dict(model=mdl, messages=[{'role': 'user', 'content': text}])
    full = dict(base, max_tokens=min(64000, cap.get('max') or 64000))
    if cap.get('effort') is not False: full['output_config'] = {'effort': 'medium'}      # 考える深さ。台本の下書きには「中」で足りる
    def run(beta, kw):
        api = cl.beta.messages if beta else cl.messages
        with api.stream(**kw) as st: return st.get_final_message()       # 長い返事でも時間切れにならないよう、流しながら受け取る（組み立てはライブラリがする）
    try:
        try:
            # 安全のための仕組みがお題を断ったときは、Anthropic のおすすめの別モデルで、同じ注文を書き直してもらう（fallbacks）
            msg = run(True, dict(full, betas=[FB_BETA], fallbacks='default')) if FALLBACK.fullmatch(mdl) else run(False, full)
        except anthropic.BadRequestError:
            msg = run(False, dict(base, max_tokens=16000))                # 追加の指定（fallbacks・考える深さ）を受け付けない組織やモデル: 指定なしで、もう一度だけ送る
    except anthropic.APIError as e: raise _why(e, key) from None
    if msg.stop_reason == 'refusal': raise RuntimeError('Claude が、この注文では書けないと判断しました。お題や追加の注文を変えて、もう一度ためしてください')
    out = _text(msg)
    if not out: raise RuntimeError(f'Claude の返事が空でした（終わり方: {msg.stop_reason}）。もう一度ためすか、お題を変えてみてください')
    return dict(text=out, model=msg.model or mdl, cut=msg.stop_reason == 'max_tokens')
