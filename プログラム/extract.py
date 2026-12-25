# 抽出ツール（「ブルアカ素材抽出」。このアプリとは別のソフト: https://github.com/ymd3bro/blue-archive-asset-extractor ）とのつなぎ。
#   抽出ツールは、このアプリには入っていない。使う人が GitHub からダウンロードする（画面の「抽出」タブのボタンで、そのページを開く）。
#   ・ダウンロードした zip（か、展開したフォルダー）を見つけると、このアプリから抽出ツールを開けるようになる（＝ 抽出の機能が有効になる）。
#   ・抽出ツールが素材を入れたフォルダー（設定.json の「素材のフォルダ」）を、このアプリのゲーム素材の場所として使う（compat.py）。
#   さがす場所: 設定でえらんだ場所 → このアプリのフォルダーとそのとなり → ダウンロード・デスクトップ・ドキュメント。ファイルの名前を見るだけで、中身はどこにも送らない。
#   点検用の環境変数: BA_EXTRACT_DIR（抽出ツールの場所。none = ないことにする）、BA_EXTRACT_ZIPDIR（zip をさがす場所）、BA_EXTRACT_API（配布元の情報の向け先。127.0.0.1 だけ）。
import os, re, json, glob, time, zipfile, hashlib, ctypes, threading, urllib.request, urllib.parse
from ctypes import wintypes
import paths

EXE = 'ブルアカ素材抽出.exe'; REPO = 'ymd3bro/blue-archive-asset-extractor'
PAGE = f'https://github.com/{REPO}/releases/latest'                     # 「GitHub からダウンロード」で開くページ
API = f'https://api.github.com/repos/{REPO}/releases/latest'            # zip が配布元のものと同じかを確かめるための、公開されている情報
_api = os.environ.get('BA_EXTRACT_API') or ''
if urllib.parse.urlparse(_api).hostname in ('127.0.0.1', 'localhost'): API = _api
ZIPPAT = 'BlueArchiveAssetExtractor*.zip'; INSTALL = os.environ.get('BA_EXTRACT_INSTALL') or os.path.join(paths.TOP, '抽出ツール')       # zip を展開する場所（BA_EXTRACT_INSTALL は点検用）
ST = dict(wait=0.0, t0=0.0, proc=None, ran=0.0, msg='', found=None, ft=0.0, busy=False); LOCK = threading.Lock()

def ok_dir(d): return bool(d) and os.path.isfile(os.path.join(d, EXE)) and os.path.isfile(os.path.join(d, 'プログラム', 'main.py'))

def known(guid):
    """Windows の「ダウンロード」などのフォルダーの場所"""
    class GUID(ctypes.Structure): _fields_ = [('a', wintypes.DWORD), ('b', wintypes.WORD), ('c', wintypes.WORD), ('d', ctypes.c_ubyte * 8)]
    try:
        g = GUID(); ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(guid), ctypes.byref(g)); p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) != 0: return None
        s = p.value; ctypes.windll.ole32.CoTaskMemFree(p); return s if s and os.path.isdir(s) else None
    except Exception: return None
def user_dirs():
    e = os.environ.get('BA_EXTRACT_ZIPDIR')
    if e: return [e]
    ds = [known(g) for g in ('{374DE290-123F-4565-9164-39C4925E467B}', '{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}', '{FDD39AD0-238F-46AF-ADB4-6C85480369C7}')]      # ダウンロード・デスクトップ・ドキュメント
    return [d for i, d in enumerate(ds) if d and d not in ds[:i]]

def _scan():
    out = []
    def add(d):
        d = os.path.normpath(d)
        if ok_dir(d) and d not in out: out.append(d)
    e = os.environ.get('BA_EXTRACT_SCAN')                                 # 点検用: さがす場所を、ここだけにする
    for p in dict.fromkeys(e.split(';') if e else [paths.TOP, os.path.dirname(paths.TOP)] + user_dirs()):
        try: names = os.listdir(p)
        except OSError: continue
        for n in names:
            d = os.path.join(p, n)
            if os.path.isfile(os.path.join(d, EXE)): add(d)
            elif re.search(r'BlueArchiveAssetExtractor|blue-archive-asset-extractor|ブルアカ|抽出', n, re.I) and os.path.isdir(d):      # zip を「すべて展開」すると、フォルダーが 1 段ふえることがある
                try:
                    for m in os.listdir(d): add(os.path.join(d, m))
                except OSError: pass
    return sorted(out, key=lambda d: (not os.path.isfile(os.path.join(d, '設定.json')), -os.path.getmtime(os.path.join(d, EXE))))      # もう使っているもの（設定がある）を先に

def find(scan=True, fresh=False):
    """抽出ツールのフォルダー（なければ None）。scan=False なら、設定に覚えている場所だけを見る（速い）"""
    e = os.environ.get('BA_EXTRACT_DIR')
    if e: return e if ok_dir(e) else None
    c = (paths.conf().get('extract') or {}).get('dir') or ''
    if ok_dir(c): return c
    if not scan: return None
    if fresh or time.time() - ST['ft'] > 8: ST['found'] = (_scan() or [None])[0]; ST['ft'] = time.time()
    d = ST['found']
    if d: remember(d)
    return d
def remember(d):
    c = paths.conf(); x = c.setdefault('extract', {})
    if x.get('dir') != d: x['dir'] = d; paths.conf_save(c)
def set_dir(d):
    d = str(d or '').strip().strip('"')
    if not d:
        c = paths.conf(); c.setdefault('extract', {}).pop('dir', None); paths.conf_save(c); ST['ft'] = 0; return None
    d = os.path.normpath(d)
    if os.path.isfile(d): d = os.path.dirname(d)
    if not ok_dir(d):
        sub = [os.path.join(d, n) for n in (os.listdir(d) if os.path.isdir(d) else []) if ok_dir(os.path.join(d, n))]
        if not sub: raise RuntimeError(f'そこには抽出ツールが見つかりません（「{EXE}」と「プログラム」フォルダーが入っているフォルダーをえらんでください）')
        d = sub[0]
    remember(d); return d

def cfg(d):
    try:
        with open(os.path.join(d, '設定.json'), encoding='utf-8-sig') as f: c = json.load(f)
        return c if isinstance(c, dict) else {}
    except Exception: return {}
def root(scan=False):
    """抽出ツールが素材を入れるフォルダー（まだ決まっていなければ None）"""
    d = find(scan)
    if not d: return None
    r = cfg(d).get('素材のフォルダ') or os.path.join(d, 'BlueArchive_素材')
    return r if os.path.isdir(r) else None

# ---------- ダウンロードした zip ----------
def find_zip(since=0.0):
    """ダウンロードした抽出ツールの zip（いちばん新しいもの）。まだダウンロードの途中のものは、えらばない"""
    best = None
    for d in user_dirs():
        for p in glob.glob(os.path.join(glob.escape(d), ZIPPAT)):
            try: st = os.stat(p)
            except OSError: continue
            if st.st_mtime < since or time.time() - st.st_mtime < 1.5 or st.st_size < 2000 or st.st_size > 200 * 1048576: continue
            if best is None or st.st_mtime > best[0]: best = (st.st_mtime, p)
    return best[1] if best else None
def zip_names(z):
    """zip の中身を確かめる → (中のファイルの並び, 頭に付いている 1 段のフォルダー名)"""
    ns = [i for i in z.infolist() if not i.is_dir()]
    for i in ns:
        n = i.filename.replace('\\', '/')
        if n.startswith('/') or ':' in n or '..' in n.split('/'): raise RuntimeError('zip の中に、おかしな場所のファイルがあります')
    names = [i.filename.replace('\\', '/') for i in ns]; top = ''
    if EXE not in names:
        heads = {n.split('/')[0] for n in names}
        if len(heads) == 1 and f'{next(iter(heads))}/{EXE}' in names: top = next(iter(heads)) + '/'
    if top + EXE not in names or top + 'プログラム/main.py' not in names: raise RuntimeError('この zip は、抽出ツールの zip ではないようです')
    if sum(i.file_size for i in ns) > 400 * 1048576: raise RuntimeError('zip の中身が大きすぎます')
    return ns, top
def published_sha(name):
    """配布元（GitHub）が公開している、その zip の SHA-256。分からなければ None"""
    try:
        r = urllib.request.Request(API, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'houkago-theater-studio'})
        with urllib.request.urlopen(r, timeout=8, context=paths.tls()) as f: d = json.loads(f.read().decode('utf-8'))
        for a in d.get('assets') or []:
            if a.get('name') == name and str(a.get('digest') or '').startswith('sha256:'): return a['digest'][7:].lower()
    except Exception: pass
    return None
def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def unpack(zp):
    """zip を このアプリのフォルダーの「抽出ツール」に展開する。返すもの: (展開した場所, 配布元と同じ中身だと確かめられたか)"""
    with LOCK:
        if ok_dir(INSTALL): remember(INSTALL); return INSTALL, None           # もう展開してある（設定や記録が入っているので、上書きしない）
        if os.path.exists(INSTALL) and os.listdir(INSTALL): raise RuntimeError(f'展開する場所に、別のものが入っています: {INSTALL}')
        want = published_sha(os.path.basename(zp)); sure = None
        if want:
            sure = sha256(zp) == want
            if not sure: raise RuntimeError('この zip は、配布元（GitHub）にあるものと中身が違います。ダウンロードし直してください。')
        try: mark = open(zp + ':Zone.Identifier', 'rb').read()               # 「インターネットから来たファイル」の印（Windows が付ける）。展開したファイルにも、同じ印を付ける
        except OSError: mark = None
        tmp = INSTALL + '.展開中'
        if os.path.isdir(tmp):
            import shutil; shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(zp) as z:
            ns, top = zip_names(z)
            for i in ns:
                rel = i.filename.replace('\\', '/')[len(top):]
                if not rel: continue
                q = os.path.join(tmp, *rel.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True)
                with z.open(i) as a, open(q, 'wb') as b:
                    for buf in iter(lambda: a.read(1 << 20), b''): b.write(buf)
                if mark:
                    try: open(q + ':Zone.Identifier', 'wb').write(mark)
                    except OSError: pass
        if not ok_dir(tmp): raise RuntimeError('展開できませんでした')
        if os.path.isdir(INSTALL): os.rmdir(INSTALL)
        os.replace(tmp, INSTALL); remember(INSTALL); ST['ft'] = 0; return INSTALL, sure

# ---------- 抽出ツールを開く ----------
class _SEI(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.DWORD), ('fMask', ctypes.c_ulong), ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR), ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR), ('lpDirectory', wintypes.LPCWSTR),
                ('nShow', ctypes.c_int), ('hInstApp', wintypes.HINSTANCE), ('lpIDList', ctypes.c_void_p), ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY), ('dwHotKey', wintypes.DWORD), ('hIcon', wintypes.HANDLE), ('hProcess', wintypes.HANDLE)]
def running():
    h = ST['proc']
    if not h: return False
    if ctypes.windll.kernel32.WaitForSingleObject(wintypes.HANDLE(h), 0) == 0x102: return True      # まだ動いている
    ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(h)); ST['proc'] = None; ST['ran'] = time.time(); return False
def open_tool():
    """抽出ツールの画面を開く（エクスプローラーでダブルクリックするのと同じ開き方。Windows の確認が出ることがある）"""
    d = find()
    if not d: raise RuntimeError('抽出ツールが見つかりません')
    if running(): return d
    s = _SEI(); s.cbSize = ctypes.sizeof(s); s.fMask = 0x40; s.lpVerb = 'open'; s.lpFile = os.path.join(d, EXE); s.lpDirectory = d; s.nShow = 1      # 0x40 = 閉じたことが分かるように、プロセスの印をもらう
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(s)): raise RuntimeError('抽出ツールを開けませんでした（Windows の確認で「実行しない」をえらんだときも、こうなります）')
    ST['proc'] = s.hProcess or None; ST['ran'] = time.time(); return d

def last_result(d):
    fs = sorted(glob.glob(os.path.join(glob.escape(os.path.join(d, '記録')), '結果_*.txt')))
    m = re.search(r'結果_(\d{4})-(\d\d)-(\d\d)_(\d\d)(\d\d)', os.path.basename(fs[-1])) if fs else None
    return f'{m[1]}-{m[2]}-{m[3]} {m[4]}:{m[5]}' if m else ''
def info(scan=True):
    """画面の「抽出」タブに出す、いまの様子。ダウンロードを待っている間に zip が見つかったら、展開して有効にする"""
    d = find(scan, fresh=ST['wait'] > time.time()); msg = ST['msg']; z = None
    if not d and scan and not ST['busy']:
        waiting = ST['wait'] > time.time(); z = find_zip(ST['t0'] - 30 if waiting else 0.0)
        if z and waiting:                                                 # 「GitHub からダウンロード」を押したあとに来た zip は、そのまま展開する
            ST['busy'] = True
            try: d, sure = unpack(z); ST['wait'] = 0; msg = ST['msg'] = '抽出ツールを展開して、使えるようにしました。' + ('' if sure else '（配布元と同じ中身かどうかは、確かめられませんでした）'); z = None
            except Exception as e: msg = ST['msg'] = f'zip を展開できませんでした: {e}'; ST['wait'] = 0
            finally: ST['busy'] = False
    o = dict(found=bool(d), dir=d or '', page=PAGE, waiting=ST['wait'] > time.time(), zip=os.path.basename(z) if z else '', msg=msg, msg_ok=msg.startswith('抽出ツールを展開して'), running=False, install=INSTALL)
    if d:
        c = cfg(d); r = c.get('素材のフォルダ') or os.path.join(d, 'BlueArchive_素材')
        o.update(running=running(), ran=ST['ran'], game=c.get('ゲームのフォルダ') or '', root=r, root_ok=os.path.isdir(r), last=last_result(d),
                 ready=os.path.isfile(os.path.join(d, 'プログラム', 'python', 'python.exe')) or os.path.isdir(os.path.join(d, 'プログラム', 'venv')))
    return o
def start_wait(minutes=30): ST['wait'] = time.time() + minutes * 60; ST['t0'] = time.time(); ST['msg'] = ''
def stop_wait(): ST['wait'] = 0
