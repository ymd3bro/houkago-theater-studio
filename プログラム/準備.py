"""はじめの準備: 起動用の exe がダウンロードして中身（SHA-256）を確かめた部品を、この python に入れる。  準備.py <部品のフォルダー>
   部品は 部品.tsv のとおり（Python の部品のまとめ = .whl、ソースのまとめ = .tar.gz）。Windows の設定は変えない。入れる先は、この python のフォルダーの中だけ。"""
import os, sys, zipfile, tarfile, importlib, compileall
SRC = sys.argv[1]; PY = os.path.dirname(sys.executable); SP = os.path.join(PY, 'Lib', 'site-packages'); os.makedirs(SP, exist_ok=True)

def put(rel, data, top=SP):
    rel = rel.replace('\\', '/'); assert not rel.startswith('/') and '..' not in rel.split('/') and ':' not in rel, rel
    q = os.path.join(top, *rel.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True)
    with open(q, 'wb') as f: f.write(data)

n = 0
for f in sorted(os.listdir(SRC)):
    p = os.path.join(SRC, f)
    if f.startswith('msvc_runtime'):                            # Visual C++ の部品（絵を読む部品などが使う）。入っていない PC のために、python.exe のとなりに置く。もうあるものは上書きしない
        with zipfile.ZipFile(p) as z:
            for m in z.namelist():
                b = m.rsplit('/', 1)[-1]
                if '/data/' in m and b.lower().endswith('.dll') and not os.path.exists(os.path.join(PY, b)): put(b, z.read(m), PY)
                elif m.endswith('/licenses/LICENSE'): put('msvc_runtime_LICENSE.txt', z.read(m))
        assert os.path.exists(os.path.join(PY, 'msvcp140.dll')), 'msvcp140.dll'
    elif f.endswith('.whl'):
        with zipfile.ZipFile(p) as z:
            for m in z.namelist():
                if m.endswith('/'): continue
                a = m.split('/')
                if a[0].endswith('.data'):
                    if len(a) < 3 or a[1] not in ('purelib', 'platlib'): continue
                    put('/'.join(a[2:]), z.read(m))
                else: put(m, z.read(m))
    elif f.endswith('.tar.gz'):                                 # ソースのまとめ: <名前>-<版>/<名前>/… の中身（Python のファイルだけの部品）を入れる
        name = f[:-7].rsplit('-', 1)[0]
        with tarfile.open(p) as t:
            got = 0
            for m in t.getmembers():
                a = m.name.split('/')
                if m.isfile() and len(a) > 2 and a[1] == name: put('/'.join(a[1:]), t.extractfile(m).read()); got += 1
                elif m.isfile() and len(a) == 2 and a[1] == name + '.py': put(a[1], t.extractfile(m).read()); got += 1
                elif m.isfile() and len(a) == 2 and a[1].upper().startswith('LICENSE'): put(name + '_LICENSE.txt', t.extractfile(m).read())
            assert got, f
    else: continue
    n += 1
print(f'部品を {n} 個入れました。動くか確かめています…', flush=True)
compileall.compile_dir(SP, quiet=2, workers=1, maxlevels=4)    # よく使うところだけ、先に読みやすい形にしておく（毎回の始まりが速くなる）
importlib.invalidate_caches()
for m in ('numpy', 'cv2', 'PIL.Image', 'PIL.ImageFont', 'imageio_ffmpeg', 'bottle', 'proxy_tools', 'cffi', 'clr_loader', 'webview', 'certifi', 'anthropic'): importlib.import_module(m)
import imageio_ffmpeg
assert os.path.isfile(imageio_ffmpeg.get_ffmpeg_exe()), 'ffmpeg'
print('準備ができました。')
