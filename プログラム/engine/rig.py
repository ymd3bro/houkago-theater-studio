# 立ち絵の顔の位置を自動で測る（目を開けた絵と閉じた絵の差から両目を見つける）。結果は rigs.json にためる。
#   python rig.py <立ち絵フォルダ名...>       … 測って表情一覧を _rig.jpg に出す（BA_CACHE か、このフォルダ）
#   python rig.py --calib                     … core.CH の手測りの値と比べる
import sys, os, json, math
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), 'BlueArchive_素材')
RIGF = os.path.join(HERE, 'rigs.json'); KF, KX, KY = 1.0, .02, .22          # 目の間隔 -> fs / 顔の中心のずれ（--calib で合わせた値）
def imread(p): return cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
def exlist(d): return sorted(f[:-4] for f in os.listdir(os.path.join(os.path.dirname(HERE), '立ち絵_元の名前', d)) if f.lower().endswith('.png'))
def load(d, ex):
    im = imread(os.path.join(os.path.dirname(HERE), '立ち絵_元の名前', d, ex + '.png')).astype(np.float32); im[..., :3] *= im[..., 3:4] / 255; return im

def measure(d):
    ex = exlist(d); shut = next((c for c in ('99', 'Eye_Close_01', 'S2_99', 'Eye_Close_S2_01') if c in ex), None)
    if shut is None: raise RuntimeError(f'{d}: 目を閉じた表情がない {ex}')
    pre = 'S2_' if 'S2_' in shut else ''; base = pre + '00' if pre + '00' in ex else next(e for e in ex if e.startswith(pre) and e != shut)
    A, B = load(d, base), load(d, shut)
    if A.shape != B.shape: raise RuntimeError(f'{d}: 大きさが違う')
    df = np.abs(A[..., :3] - B[..., :3]).max(axis=2); m = (df > 36).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    n, lab, st, cen = cv2.connectedComponentsWithStats(m); cs = sorted(range(1, n), key=lambda i: -st[i, 4])[:8]; best = None
    for a in cs:
        for b in cs:
            if a >= b: continue
            dx, dy = abs(cen[a][0] - cen[b][0]), abs(cen[a][1] - cen[b][1]); ra = min(st[a, 4], st[b, 4]) / max(st[a, 4], st[b, 4])
            if dx < 20 or dy > .55 * dx or ra < .3 or dx > 9 * math.sqrt(max(st[a, 4], st[b, 4])): continue
            sc = st[a, 4] + st[b, 4]
            if best is None or sc > best[0]: best = (sc, a, b)
    wide = None                                                   # 両目がつながって 1 つの横長のかたまりになった場合は、真ん中のすき間で 2 つに分ける
    for c in cs[:3]:
        x0, y0, w, h, ar = st[c]
        if w >= 1.25 * h and w > 60 and (best is None or ar > 2.5 * best[0]) and (wide is None or ar > st[wide[0], 4]):
            col = (lab[y0:y0 + h, x0:x0 + w] == c).sum(axis=0); lo, hi = int(w * .32), int(w * .68); cut = lo + int(np.argmin(col[lo:hi])); wide = (c, x0 + cut)
    if best is None and wide is None: raise RuntimeError(f'{d}: 両目が見つからない')
    if wide:
        c, cut = wide; ys, xs = np.where(lab == c); L_ = xs < cut; pts = [(xs[L_], ys[L_]), (xs[~L_], ys[~L_])]
        (x1, y1), (x2, y2) = [(float(px.mean()), float(py.mean())) for px, py in pts]; bot = int(ys.max()) + 1; boxes = [[int(px.min()) - 6, int(py.min()) - 6, int(px.max()) + 7, int(py.max()) + 7] for px, py in pts]
    else:
        a, b = sorted(best[1:], key=lambda i: cen[i][0]); (x1, y1), (x2, y2) = cen[a], cen[b]; bot = max(st[a, 1] + st[a, 3], st[b, 1] + st[b, 3])
        boxes = [[int(st[i, 0]) - 6, int(st[i, 1]) - 6, int(st[i, 0] + st[i, 2]) + 6, int(st[i, 1] + st[i, 3]) + 6] for i in (a, b)]
    dd = math.hypot(x2 - x1, y2 - y1); sl = (y2 - y1) / (x2 - x1); mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    def eyes(im): return np.concatenate([im[y0:y1_, x0:x1_, :3].ravel() for x0, y0, x1_, y1_ in boxes])
    ea, eb = eyes(A), eyes(B); ref = np.abs(ea - eb).mean(); closed = []
    for e in ex:
        try: v = eyes(load(d, e))
        except Exception: continue
        if v.shape == eb.shape and np.abs(v - eb).mean() < .8 * np.abs(v - ea).mean(): closed.append(e)          # 開いた目より閉じた目に近い
    return dict(dir=d, face=[round(mx + KX * dd), round(my + KY * dd)], fs=round(KF * dd), split=[round(mx), round(bot + .08 * dd), round(float(sl), 3)], shut=shut, base=base, closed=' '.join(closed),
                eyes=[[round(x1), round(y1)], [round(x2), round(y2)]], size=[A.shape[1], A.shape[0]], ex=ex)

def rig(d, force=False):
    R = json.load(open(RIGF, encoding='utf-8')) if os.path.exists(RIGF) else {}
    if d not in R or force:
        R[d] = measure(d); json.dump(R, open(RIGF, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return R[d]

def sheet(ds, out, only=None, n=9, px=190):
    rows = []
    for d in ds:
        r = rig(d); fx, fy = r['face']; q = int(r['fs'] * 1.75); ims = []
        for e in [x for x in r['ex'] if not only or x.startswith(only)]:
            im = imread(os.path.join(os.path.dirname(HERE), '立ち絵_元の名前', d, e + '.png')); c = im[max(0, fy - q):fy + q, max(0, fx - q):fx + q]
            if c.shape[0] < 10 or c.shape[1] < 10: continue
            bg = np.full(c.shape[:2] + (3,), 236, np.uint8); a = c[..., 3:4] / 255.0; c = (c[..., :3] * a + bg * (1 - a)).astype(np.uint8); c = cv2.resize(c, (px, px), interpolation=cv2.INTER_AREA)
            if e == r['ex'][0]:
                k = px / (2 * q)
                for ex_, ey_ in r['eyes']: cv2.circle(c, (int((ex_ - fx + q) * k), int((ey_ - fy + q) * k)), 3, (0, 255, 0), -1)
                cv2.circle(c, (px // 2, px // 2), 4, (0, 0, 255), 1); cv2.line(c, (0, int((r['split'][1] - fy + q) * k)), (px, int((r['split'][1] - fy + q) * k)), (255, 0, 0), 1)
            lab = e + ('*' if e in r['closed'].split() else ''); cv2.putText(c, lab, (3, 16), 0, .5, (255, 255, 255), 4); cv2.putText(c, lab, (3, 16), 0, .5, (0, 0, 200), 1); ims.append(c)
        head = np.full((26, px * n, 3), 40, np.uint8); cv2.putText(head, f"{d.split('_')[0]}  face={r['face']} fs={r['fs']} size={r['size']}", (6, 19), 0, .55, (255, 255, 255), 1); rows.append(head)
        while len(ims) % n: ims.append(np.full((px, px, 3), 40, np.uint8))
        rows += [np.hstack(ims[i:i + n]) for i in range(0, len(ims), n)]
    cv2.imencode('.jpg', np.vstack(rows), [1, 84])[1].tofile(out); print(out)

def grid(d, out):
    """顔を手で測るための絵: 立ち絵の上 45% に 100px ごとの目盛りを入れる"""
    ex = exlist(d); im = imread(os.path.join(os.path.dirname(HERE), '立ち絵_元の名前', d, ('00' if '00' in ex else ex[0]) + '.png')); h = int(im.shape[0] * .45); c = im[:h]; bg = np.full(c.shape[:2] + (3,), 232, np.uint8); a = c[..., 3:4] / 255.0
    c = (c[..., :3] * a + bg * (1 - a)).astype(np.uint8); k = 1100 / c.shape[1]; c = cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    for v in range(0, im.shape[1], 100): x = int(v * k); cv2.line(c, (x, 0), (x, c.shape[0]), (0, 170, 0), 1); cv2.putText(c, str(v), (x + 2, 12), 0, .4, (0, 0, 255), 1)
    for v in range(0, h, 100): y = int(v * k); cv2.line(c, (0, y), (c.shape[1], y), (0, 170, 0), 1); cv2.putText(c, str(v), (2, y + 12), 0, .4, (0, 0, 255), 1)
    cv2.imencode('.jpg', c, [1, 86])[1].tofile(out); print(out)

if __name__ == '__main__':
    if sys.argv[1] == '--calib':
        sys.path.insert(0, HERE); import core
        for k, c in core.CH.items():
            if 'dir' not in c or k.endswith('2'): continue
            try: r = measure(c['dir'])
            except Exception as e: print(k, 'ERR', e); continue
            (x1, y1), (x2, y2) = r['eyes']; dd = math.hypot(x2 - x1, y2 - y1); mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            print(f"{k:8s} d={dd:6.1f} fs/d={c['fs'] / dd:.3f} dx/d={(c['face'][0] - mx) / dd:+.3f} dy/d={(c['face'][1] - my) / dd:+.3f} | split hand={c['split']} auto={r['split']} | closed hand={c['closed']} | auto={r['closed']}")
    elif sys.argv[1] == '--set':                                   # 自動で測れないとき:  python rig.py --set <フォルダ名> <顔の中心x> <y> <目から顎の長さ> [傾き]
        d = sys.argv[2]; x, y, fs = map(int, sys.argv[3:6]); sl = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0
        try: r = rig(d)
        except Exception:                                          # 目を閉じた絵がないモブなどは、まばたきなし（全部の表情を closed に入れる）
            ex = exlist(d); sh = next((c for c in ('99', 'Eye_Close_01', 'S2_99') if c in ex), None)
            r = dict(dir=d, shut=sh or ex[0], closed='99' if sh else ' '.join(ex), eyes=[[x - fs // 2, y - fs // 5], [x + fs // 2, y - fs // 5]], size=[0, 0], ex=ex)
        r.update(face=[x, y], fs=fs, split=[x, y + int(fs * .08), sl], manual=True); R = json.load(open(RIGF, encoding='utf-8')) if os.path.exists(RIGF) else {}; R[d] = r
        json.dump(R, open(RIGF, 'w', encoding='utf-8'), ensure_ascii=False, indent=0); sheet([d], os.path.join(os.environ.get('BA_CACHE', HERE), '_rig.jpg'))
    else:
        dirs = os.listdir(os.path.join(os.path.dirname(HERE), '立ち絵_元の名前')); ds = []; force = '--force' in sys.argv
        for a in [x for x in sys.argv[1:] if not x.startswith('--')]:
            hit = sorted([d for d in dirs if d == a or d.startswith(a + '_')] or [d for d in dirs if d.endswith(a)], key=lambda d: (d != a, not any(ord(c) > 0x3000 for c in d), '（' in d, len(d)))   # 内部名でも日本語名（末尾一致）でも。ふだんの服を優先
            print(a, '->', hit[:3]); ds += hit[:1]
        ok = []; out = os.environ.get('BA_CACHE', HERE)
        for d in ds:
            try: r = rig(d, force); sus = not r.get('manual') and r['fs'] < .033 * r['size'][1]
            except Exception as e: r = None; sus = True; print(d, 'ERR', e)
            if r: print(d, 'face', r['face'], 'fs', r['fs'], 'closed', r['closed'], '← 小さすぎる。目盛りの絵を見て --set で直す' if sus else ''); ok.append(d)
            if sus: grid(d, os.path.join(out, f'_grid_{d.split("_")[0]}.jpg'))
        only = next((a.split('=')[1] for a in sys.argv if a.startswith('--only=')), None); sheet(ok, os.path.join(out, '_rig.jpg'), only)
