# 書き出しの形式（解像度・コマ数・圧縮の形式・画質）。job.py が使う。
#   ・絵は、エンジンがいつも 1920×1080（縦の動画は 1080×1920）で描く。4K や 1440p は、その絵を ffmpeg で拡大（Lanczos）して保存する。
#     つまり、絵そのものが細かくなるわけではない（画面の説明にも、そう書いてある）。720p は縮めて保存する。
#   ・60fps は、1 秒あたり 60 枚の絵をほんとうに描く（エンジンの絵は時刻から作るので、動きがなめらかになる）。描く時間は約 2 倍。
#   ・H.265 は libx265。同じ見た目でファイルが小さくなるが、古い機器では再生できないことがある。
import os, subprocess, importlib

RES = {'': ('1080p（フル HD・標準）', 1080), '720': ('720p（軽い）', 720), '1440': ('1440p（2K・拡大）', 1440), '2160': ('2160p（4K・拡大）', 2160)}
CODEC = {'': ('H.264（標準・どこでも再生できる）', 'H.264'), 'h265': ('H.265 / HEVC（ファイルが小さい）', 'H.265')}
FPS = {'': ('30fps（標準）', 30), '60': ('60fps（なめらか）', 60)}
CRF = {'16': '最高画質（ファイルはかなり大きめ）', '18': '高画質（ファイルは大きめ）', '20': '標準', '24': '軽め（ファイルは小さめ）'}

def menu():
    """画面の選択肢"""
    return dict(res=[[k, v[0]] for k, v in RES.items()], codec=[[k, v[0]] for k, v in CODEC.items()], fps=[[k, v[0]] for k, v in FPS.items()], crf=[[k, v] for k, v in CRF.items()])
def clean(P, wide=None):
    """台本の設定 → 書き出しの形式（知らない値は標準にする）"""
    res = str(P.get('res') or ''); res = res if res in RES else ''; codec = str(P.get('codec') or ''); codec = codec if codec in CODEC else ''; fps = str(P.get('fps') or ''); fps = fps if fps in FPS else ''
    try: crf = min(30, max(12, int(P.get('crf') or 20)))
    except Exception: crf = 20
    short = RES[res][1]; long = short * 16 // 9; wide = bool(P.get('wide')) if wide is None else wide
    return dict(res=res, codec=codec, w=long if wide else short, h=short if wide else long, fps=FPS[fps][1], crf=crf)
def label(o): return f"{o['w']}×{o['h']} ・ {o['fps']}fps ・ {CODEC[o['codec']][1]}"

def venc(o):
    """映像の圧縮の指定（1 かたまりぶん。いくつものプロセスで同時に動かすので、1 つあたりの頭脳の数はしぼる）"""
    if o['codec'] == 'h265': return ['-c:v', 'libx265', '-preset', 'medium', '-crf', str(o['crf'] + 4), '-tag:v', 'hvc1', '-x265-params', 'log-level=error:pools=3:frame-threads=1']      # x265 の数字は、x264 より 4 ほど大きい値が同じくらいの見た目
    return ['-c:v', 'libx264', '-preset', 'medium', '-crf', str(o['crf']), '-threads', '3' if o['h'] * o['w'] > 1920 * 1080 else '2']
def chunk(a):
    """1 かたまり（3 秒ぶん）の絵を描いて、圧縮する。core.chunk と同じ流れで、大きさ・コマ数・形式だけがえらべる"""
    name, k, f0, f1, o = a
    import numpy as np, cv2, core
    cv2.setNumThreads(1); mod = importlib.import_module(name); p = os.path.join(core.CACHE, f'{mod.KEY}_seg{k:03d}.mp4'); fps = o['fps']
    vf = 'scale=' + (f"{o['w']}:{o['h']}:flags=lanczos:" if (o['w'], o['h']) != (core.W, core.H) else '') + 'out_color_matrix=bt709:out_range=tv'
    pr = subprocess.Popen([core.FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{core.W}x{core.H}', '-r', str(fps), '-i', '-'] + venc(o) + ['-pix_fmt', 'yuv420p', '-vf', vf, '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', p], stdin=subprocess.PIPE)
    core.full_speed(pr)
    for i in range(f0, f1): pr.stdin.write(np.ascontiguousarray(mod.frame(i / fps)).tobytes())
    pr.stdin.close()
    if pr.wait(): raise RuntimeError(f'encode failed: {p}')
    return k
def jobs(mod, name, o):
    """動画ぜんたいを、3 秒ずつのかたまりに分ける"""
    n = int(round(mod.tl.end * o['fps'])); step = 3 * o['fps']
    return [(name, k, a, min(n, a + step), o) for k, a in enumerate(range(0, n, step))]
def mux(core, mod, o):
    """かたまりをつないで、音を合わせて、1 本の mp4 にする"""
    out = os.path.join(core.outdir(mod), mod.OUT)
    subprocess.run([core.FF, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', os.path.join(core.CACHE, mod.KEY + '_list.txt'), '-i', os.path.join(core.CACHE, mod.KEY + '_mix.wav'), '-c:v', 'copy'] + (['-tag:v', 'hvc1'] if o['codec'] == 'h265' else [])
                   + ['-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
    return out
