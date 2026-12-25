# 台本（JSON）から動画を書き出す:  env\Scripts\python.exe job.py <台本.json>
#   声の合成（使う声のソフトが動いていること。VOICEVOX = 50021、AivisSpeech = 10101。動いていないソフトは環境変数 BA_DEAD に書くと、そのセリフは声なしになる）
#   → サムネイル → 映像 → 音 → mp4。進み具合は「@@ {...}」の行で知らせる（server.py が読む）。声の合成は compat.py が差しかえたもの（voices.py）を使う。
import os, sys, json, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import proj, outfmt

def tell(**k): print('@@ ' + json.dumps(k, ensure_ascii=False), flush=True)

def video(core, mod, name, o):
    """映像を、3 秒ずつに分けて、いくつものプロセス（多くて 10 個）で描く。大きさ・コマ数・形式は outfmt.py。1 かたまり終わるごとに進み具合を知らせる"""
    import glob
    from concurrent.futures import ProcessPoolExecutor, as_completed
    for p in glob.glob(os.path.join(core.CACHE, f'{mod.KEY}_seg*.mp4')): os.remove(p)
    jobs = outfmt.jobs(mod, name, o); big = o['w'] * o['h'] > 1920 * 1080
    tell(phase='video', done=0, total=len(jobs), sec=round(mod.tl.end, 1))
    with ProcessPoolExecutor(min(6 if big else 10, max(2, (os.cpu_count() or 4) - 2))) as ex:      # PC の頭脳（CPU）の数に合わせる。多すぎるとメモリが足りなくなる（4K などは、1 つが重いので数を減らす）
        fs = [ex.submit(outfmt.chunk, j) for j in jobs]
        for d, x in enumerate(as_completed(fs), 1): x.result(); tell(phase='video', done=d, total=len(jobs))
    with open(os.path.join(core.CACHE, mod.KEY + '_list.txt'), 'w') as g: g.writelines(f"file '{mod.KEY}_seg{j[1]:03d}.mp4'\n" for j in jobs)

def main():
    path = os.path.abspath(sys.argv[1]); P = proj.load(path); proj.setup(P.get('wide')); os.environ['BA_PROJ'] = path
    import core, kit
    o = outfmt.clean(P, core.W > core.H)
    tell(phase='load', fmt=outfmt.label(o)); mod = importlib.import_module('ba_user_proj')
    need = [L for L in mod.tl.lines if not L.get('mute') and not os.path.exists(mod.tl.vpath(L))]
    tell(phase='synth', total=len(need), lines=len(mod.tl.lines))
    if need: core.synth(mod); mod = importlib.reload(mod)                 # 声の長さが決まってから組み直す
    tell(phase='thumb'); proj.make_thumb(mod.S, mod.P, mod.MARKS); mod = importlib.reload(mod)      # 冒頭のコマにするので、映像より先に作る
    video(core, mod, 'ba_user_proj', o)
    tell(phase='audio'); core.audio(mod)
    tell(phase='mux'); os.makedirs(core.outdir(mod), exist_ok=True); out = outfmt.mux(core, mod, o)
    tell(phase='done', out=out, name=mod.OUT, sec=round(mod.tl.end, 1), mib=round(os.path.getsize(out) / 1048576, 1), thumb=proj.thumb_path(mod.P), warns=mod.WARNS, fmt=outfmt.label(o))

if __name__ == '__main__':
    try: main()
    except Exception as e:
        import traceback; traceback.print_exc(); tell(phase='error', error=f'{type(e).__name__}: {e}'); sys.exit(1)
