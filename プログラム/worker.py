# 見本の絵・声の試聴・サムネイルの見本を作る係。
#   server.py が、画面の向き（--wide = ロング横 / --tall = ショート縦）ごとに 1 つ起動して、標準入力から 1 行ずつ JSON で頼む。返事も 1 行の JSON。
#   頼みごと: {"op": "still" | "info" | "voice" | "thumb", "proj": 台本, "row": 行の番号, ...}
import os, sys, json, traceback, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import proj
WIDE = '--wide' in sys.argv; proj.setup(WIDE)
OUT = os.fdopen(os.dup(1), 'w', encoding='utf-8'); os.dup2(2, 1); sys.stdout = sys.stderr      # エンジンの print が返事にまざらないよう、標準出力はログへ回す
import numpy as np, cv2, core, kit, compat, voices
PREV =os.path.join(proj.CACHE, 'prev'); os.makedirs(PREV, exist_ok=True); N = [0]

def reply(d): OUT.write(json.dumps(d, ensure_ascii=False) + '\n'); OUT.flush()

def summary(S, marks, warns):
    ms = []; miss = 0; engs = []; quiet = 0
    for m in marks:
        if not m: ms.append(None); continue
        d = dict(t=round(m['t'], 2), s=round(m.get('s', m['t']), 2))
        if 'line' in m:
            L = S.tl.lines[m['line']]; d.update(t0=round(m['t0'], 2), t1=round(m['t1'], 2))
            if L.get('mute'): d.update(v=False, q=True); quiet += 1                      # q = 声なしのセリフ（字だけ出る）
            else:
                p = S.tl.vpath(L); d.update(v=os.path.exists(p), vf=os.path.basename(p))
                if L.get('vfile'): d['f'] = True                                            # f = 行に割り当てた音声ファイル
                else:
                    d['eng'] = voices.split(S.tl.vparam(L)[0])[0]
                    if not d['v'] and d['eng'] not in engs: engs.append(d['eng'])
                miss += not d['v']
        ms.append(d)
    return dict(sec=round(S.tl.end, 1), tend=round(S.tend or S.tl.end, 2), tdur=S.tdur, marks=ms, warns=warns, lines=len(S.tl.lines), missing=miss, quiet=quiet, engs=engs, credits=S.credits(), cap=proj.subs.cap(WIDE))

def save(f, width):
    k = width / f.shape[1]; im = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else f
    N[0] = (N[0] + 1) % 40; p = os.path.join(PREV, f"{'w' if WIDE else 't'}{N[0]:02d}.jpg"); cv2.imencode('.jpg', im, [cv2.IMWRITE_JPEG_QUALITY, 86])[1].tofile(p); return p

def synth_one(S, L):
    """1 行ぶんの声を作る（動画の書き出しと同じ作り方なので、書き出しのときにそのまま使われる）"""
    p = S.tl.vpath(L)
    if not os.path.exists(p):
        keep = S.tl.lines; S.tl.lines = [L]
        try: core.synth(types.SimpleNamespace(tl=S.tl))
        finally: S.tl.lines = keep
    return p

LAST = dict(key=None)
def built(P):
    """台本から動画の組み立てを作る。同じ台本を続けて頼まれたら（再生・タイムラインをなぞる）、前に作ったものをそのまま使う"""
    th = proj.thumb_path(P); key = (json.dumps(P, sort_keys=True, ensure_ascii=False), os.path.getmtime(th) if os.path.exists(th) else 0, os.environ.get('BA_DEAD', ''), json.dumps(compat.voice_map(), sort_keys=True))
    if LAST['key'] == key and LAST['miss'] == sum(not os.path.exists(LAST['v'][0].tl.vpath(L)) for L in LAST['v'][0].tl.lines): return LAST['v']
    S, marks, warns = proj.build(P); proj.attach_thumb(S, P)
    LAST.update(key=key, v=(S, marks, warns), miss=sum(not os.path.exists(S.tl.vpath(L)) for L in S.tl.lines)); return LAST['v']

SAMPLE = 'これは字幕の見本です。こんなふうに出ます。'
def subprev(q):
    """字幕の見た目の見本: 台本のいまの場面とセリフ（なければ見本の文）で、見た目ごとに 1 枚ずつ描く。画面の下のほうだけを切り出す"""
    P = q['proj']; rows = P.get('rows') or []; i = q.get('row'); CAST = kit.CAST
    ok = lambda r: isinstance(r, dict) and r.get('k') == 'say' and (r.get('text') or '').strip() and r.get('who') in CAST
    j = i if isinstance(i, int) and 0 <= i < len(rows) and ok(rows[i]) else next((n for n, r in enumerate(rows) if ok(r)), None)
    say = dict(rows[j]) if j is not None else dict(k='say', who='sensei' if 'sensei' in CAST else next(iter(CAST)), text=SAMPLE)
    bg = next((r for r in reversed(rows[:(j if j is not None else len(rows)) + 1]) if isinstance(r, dict) and r.get('k') == 'bg'), None) or next((r for r in rows if isinstance(r, dict) and r.get('k') == 'bg'), None) or dict(k='bg', bg='')
    say = {k: v for k, v in say.items() if k in ('k', 'who', 'text', 'ex', 'inner', 'name')}; bg = dict(k='bg', bg=bg.get('bg') or '', look=bg.get('look') or '', cut='none')
    left = q.get('crop') == 'left'; w = int(q.get('w') or 560); paths_ = []; LAST['key'] = None               # 見た目を変えて描くので、次の見本の絵は組み立て直す
    for sub in q.get('subs') or []:
        S, marks, _ = proj.build(dict(id='', title='見本', wide=WIDE, novoice=True, auto_stage=True, rows=[bg, say], sub=sub)); m = marks[1]
        f = S.frame(max(m['t'], m.get('t1', m['t']) - .05))
        if WIDE: f = f[736:1080, 300:1300] if left else f[700:1080, 200:1720]
        else: f = f[1160:1770]
        paths_.append(save(f, w))
    return dict(ok=True, paths=paths_)

def handle(q):
    op = q.get('op'); P = q['proj']; os.environ['BA_DEAD'] = ','.join(q.get('dead') or [])       # この PC で使えない声のソフト（その声の行は、声なしで組み立てる）
    if op == 'subprev': return subprev(q)
    if op in ('voice', 'thumb'): LAST['key'] = None; S, marks, warns = proj.build(P); proj.attach_thumb(S, P)        # 声・サムネイルを作ると中身が変わるので、作り直す
    else: S, marks, warns = built(P)
    r = dict(ok=True, **summary(S, marks, warns))
    if core.bgsrc.cache_info().currsize > 5: core.bgsrc.cache_clear()                  # 背景をたくさん見て回っても、メモリが増えつづけないようにする
    row = q.get('row'); m = marks[row] if isinstance(row, int) and 0 <= row < len(marks) else None
    if op == 'still':
        t = float(q['t']) if q.get('t') is not None else (m['t'] if m else S.tdur + .5); t = min(max(0.0, t), max(0.0, S.tl.end - .05))
        r.update(path=save(S.frame(t), int(q.get('w') or (960 if WIDE else 540))), t=round(t, 2))
    elif op == 'voice':
        if not m or 'line' not in m: return dict(ok=False, error='この行には声がありません')
        L = S.tl.lines[m['line']]
        if L.get('mute'): return dict(ok=False, error='この行は、声なしです（「声なしで作る」になっているか、声のソフトがこの PC に見つかりません。「声の設定」を見てください）')
        p = synth_one(S, L); rd = S.tl.reading(L)
        S, marks, warns = proj.build(P); r.update(summary(S, marks, warns), path=p, read=rd, who=L['who'])          # 声の長さが決まったので、長さなどを数え直す
    elif op == 'thumb':
        f, t = proj.make_thumb(S, P, marks, save=True); r.update(path=save(f, 960 if WIDE else 540), t=round(t, 2), saved=proj.thumb_path(P))
    return r

reply(dict(ok=True, ready=True, wide=WIDE))
for line in sys.stdin:
    line = line.strip()
    if not line: continue
    try: q = json.loads(line); r = handle(q)
    except Exception as e:
        traceback.print_exc(); r = dict(ok=False, error=f'{type(e).__name__}: {e}')
    r['id'] = q.get('id') if isinstance(locals().get('q'), dict) else None; reply(r)
