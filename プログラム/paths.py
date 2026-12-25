# どこに何を置くか（ほかの .py は、場所をここから取る）。置き方は 2 つある。
#   配布版（GitHub で配る形）:  <フォルダー>\放課後シアタースタジオ.exe と <フォルダー>\プログラム\（この .py・engine\・python\）。
#                               台本・設定・できた動画・自分の素材は <フォルダー> のすぐ下に置く。ゲームの素材は入っていない（なくても動く）。
#   手元版（作者の PC）:        BlueArchive_動画\制作データ\作成支援ツール\（この .py）。動画エンジンは 制作データ\ショート、できた動画は BlueArchive_動画\自作。
#   見分け方: この .py のとなりに engine\kit.py があれば配布版。
#   点検用の環境変数: BA_OUT / BA_SCRIPTS / BA_CONF / BA_OWN / BA_CACHEDIR / BA_TACHIE / BA_SEDIR（場所を変える）。BA_ASSETS は compat.py が見る。
import os, json

HERE = os.path.dirname(os.path.abspath(__file__)); _E = os.environ.get
PORTABLE = os.path.isfile(os.path.join(HERE, 'engine', 'kit.py'))
if PORTABLE:
    TOP = os.path.dirname(HERE); ENGINE = os.path.join(HERE, 'engine'); DATA = HERE
    OUT = os.path.join(TOP, 'できた動画'); SCRIPTS = os.path.join(TOP, '台本'); CONF = os.path.join(TOP, '設定'); OWN = os.path.join(TOP, '自分の素材'); CACHE = os.path.join(TOP, 'キャッシュ')
    ASSETS0 = ''                                                           # ゲームの素材の場所は決まっていない（「抽出」タブか設定で決まる）
else:
    DATA = os.path.dirname(HERE); TOP = os.path.dirname(DATA); ENGINE = os.path.join(DATA, 'ショート')
    OUT = os.path.join(TOP, '自作'); SCRIPTS = os.path.join(HERE, '台本'); CONF = os.path.join(HERE, '設定'); OWN = os.path.join(TOP, '自作', '素材'); CACHE = os.path.join(HERE, 'cache')
    ASSETS0 = os.path.join(os.path.dirname(TOP), 'BlueArchive_素材')
OUT = _E('BA_OUT') or OUT; SCRIPTS = _E('BA_SCRIPTS') or SCRIPTS; CONF = _E('BA_CONF') or CONF; OWN = _E('BA_OWN') or OWN; CACHE = _E('BA_CACHEDIR') or CACHE
TACHIE = _E('BA_TACHIE') or (os.path.join(CACHE, '立ち絵') if PORTABLE else os.path.join(os.path.dirname(ENGINE), '立ち絵_元の名前'))      # エンジンが立ち絵を読む場所（<キャラのフォルダー>\<表情>.png）。配布版では、使うぶんだけをここに並べる
SEDIR = _E('BA_SEDIR') or os.path.join(os.path.dirname(ENGINE), '効果音_英語名')          # エンジンが効果音を読む場所（英語の名前の wav）
NOASSETS = os.path.join(CACHE, '_ゲームの素材なし')                          # 素材の場所が決まっていないときの、空の場所（作らない）

_tls = []
def tls():
    """https でつなぐときの証明書の束。Windows に入っている証明書に、certifi のものを足す（入れたばかりの Windows には、足りないことがある）"""
    if not _tls:
        import ssl
        c = ssl.create_default_context(); _tls.append(c)
        try:
            import certifi; c.load_verify_locations(certifi.where())
        except Exception: pass
    return _tls[0]

# ---------- 設定（設定\設定.json） ----------
def conf():
    try:
        with open(os.path.join(CONF, '設定.json'), encoding='utf-8') as f: c = json.load(f)
        return c if isinstance(c, dict) else {}
    except Exception: return {}
def conf_save(c):
    os.makedirs(CONF, exist_ok=True); p = os.path.join(CONF, '設定.json')
    with open(p + '.part', 'w', encoding='utf-8') as f: json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(p + '.part', p)
