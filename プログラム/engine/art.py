# 手描き（コードで描いた）小物: カード枠、クレープ、メニュー板、吹き出し、オムライス、起爆スイッチ、花 など
import math
from functools import lru_cache
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFilter
from core import from_pil, font

OL = (92, 54, 40, 255)          # 輪郭の色

def _grad(n, m, c1, c2):
    y = np.linspace(0, 1, m, dtype=np.float32)[:, None, None]; a = np.array(c1, np.float32) * (1 - y) + np.array(c2, np.float32) * y
    return Image.fromarray(np.dstack([np.broadcast_to(a, (m, n, 3)).astype(np.uint8), np.full((m, n), 255, np.uint8)]), 'RGBA')

def make_card(draw_fn, size=760, c1=(255, 200, 214), c2=(255, 240, 204), q=2, rays=18, ray_a=70, border=(255, 255, 255)):
    """ゲームの小さな挿絵カードに寄せた枠。draw_fn(im, q) が中身を描く"""
    n = size * q; im = _grad(n, n, c1, c2); ov = Image.new('RGBA', (n, n)); d = ImageDraw.Draw(ov); c = n / 2
    for i in range(rays):
        a0 = i * 2 * math.pi / rays; a1 = a0 + math.pi / rays; R = n
        d.polygon([(c, c * 1.05), (c + math.cos(a0) * R, c * 1.05 + math.sin(a0) * R), (c + math.cos(a1) * R, c * 1.05 + math.sin(a1) * R)], fill=(255, 255, 255, ray_a))
    d.ellipse([c - n * .36, c * 1.05 - n * .36, c + n * .36, c * 1.05 + n * .36], fill=(255, 255, 255, 70))
    im = Image.alpha_composite(im, ov.filter(ImageFilter.GaussianBlur(2 * q))); draw_fn(im, q)
    m = Image.new('L', (n, n), 0); ImageDraw.Draw(m).rounded_rectangle([4 * q, 4 * q, n - 4 * q, n - 4 * q], 70 * q, fill=255)
    d = ImageDraw.Draw(im); d.rounded_rectangle([10 * q, 10 * q, n - 10 * q, n - 10 * q], 64 * q, outline=border + (255,), width=14 * q)
    d.rounded_rectangle([4 * q, 4 * q, n - 4 * q, n - 4 * q], 70 * q, outline=(70, 60, 80, 255), width=5 * q)
    out = Image.new('RGBA', (n, n)); out.paste(im, (0, 0), m); return from_pil(out.resize((size, size), Image.LANCZOS))

def _ol(d, q, w=6): return dict(outline=OL, width=int(w * q))
def _poly(d, pts, fill, q, w=6):
    d.polygon(pts, fill=fill); d.line(pts + [pts[0], pts[1]], fill=OL, width=int(w * q), joint='curve')

def crepe_pil(q=3):
    """苺と生クリームのクレープ（600x720）"""
    Wd, Hd = 600, 720; im = Image.new('RGBA', (Wd * q, Hd * q)); d = ImageDraw.Draw(im); S = lambda pts: [(x * q, y * q) for x, y in pts]
    # 生地
    _poly(d, S([(120, 330), (480, 330), (528, 190), (455, 95), (330, 52), (200, 70), (110, 150), (86, 250)]), (247, 219, 158, 255), q, 7)
    for x, y in ((150, 150), (240, 80), (370, 70), (470, 140), (500, 250)): d.line(S([(305, 330), (x, y)]), fill=(222, 178, 112, 255), width=3 * q)
    for cx, cy, r in ((170, 215, 9), (440, 255, 8), (255, 120, 6), (410, 120, 7), (120, 270, 6)): d.ellipse([(cx - r) * q, (cy - r) * q, (cx + r) * q, (cy + r) * q], fill=(214, 158, 92, 255))
    # チョコ棒
    d.line(S([(408, 260), (486, 40)]), fill=OL, width=30 * q); d.line(S([(408, 260), (486, 40)]), fill=(232, 190, 130, 255), width=20 * q)
    for i in range(7): u = .12 + i * .13; x, y = 408 + (486 - 408) * u, 260 + (40 - 260) * u; d.line(S([(x - 11, y - 4), (x + 11, y + 4)]), fill=(120, 72, 44, 255), width=5 * q)
    # クリーム
    for cx, cy, r in ((205, 235, 62), (395, 235, 62), (300, 190, 78), (250, 285, 56), (350, 285, 56), (300, 262, 60)):
        d.ellipse([(cx - r) * q, (cy - r) * q, (cx + r) * q, (cy + r) * q], fill=(255, 253, 246, 255), **_ol(d, q, 6))
    for cx, cy, r in ((205, 235, 56), (395, 235, 56), (300, 190, 72), (250, 285, 50), (350, 285, 50), (300, 262, 56)):
        d.ellipse([(cx - r) * q, (cy - r) * q, (cx + r) * q, (cy + r) * q], fill=(255, 253, 246, 255))
    for cx, cy, r, a0 in ((300, 190, 46, 200), (205, 235, 36, 180), (395, 235, 36, 220), (300, 262, 34, 30)):
        d.arc([(cx - r) * q, (cy - r) * q, (cx + r) * q, (cy + r) * q], a0, a0 + 130, fill=(226, 214, 222, 255), width=5 * q)
    # チョコソース
    z = [(196, 248), (232, 214), (262, 262), (298, 224), (334, 268), (368, 226), (404, 258)]
    d.line(S(z), fill=(112, 64, 38, 255), width=11 * q, joint='curve')
    for x, y in (z[0], z[-1]): d.ellipse([(x - 6) * q, (y - 6) * q, (x + 6) * q, (y + 6) * q], fill=(112, 64, 38, 255))
    # 苺
    def berry(cx, cy, s, rot):
        L = Image.new('RGBA', (160 * q, 180 * q)); e = ImageDraw.Draw(L); P = lambda pts: [(x * q, y * q) for x, y in pts]
        body = [(80, 168), (40, 130), (22, 86), (30, 50), (58, 30), (80, 26), (102, 30), (130, 50), (138, 86), (120, 130)]
        e.polygon(P(body), fill=(232, 52, 64, 255)); e.line(P(body + body[:2]), fill=(128, 22, 36, 255), width=6 * q, joint='curve')
        e.ellipse([44 * q, 46 * q, 74 * q, 84 * q], fill=(255, 150, 150, 200))
        for sx_, sy_ in ((60, 104), (92, 72), (104, 112), (78, 138), (50, 70), (112, 84), (84, 100)): e.ellipse([(sx_ - 3) * q, (sy_ - 4) * q, (sx_ + 3) * q, (sy_ + 4) * q], fill=(255, 226, 130, 255))
        leaf = [(80, 34), (52, 12), (66, 36), (40, 40), (70, 44), (80, 60), (90, 44), (120, 40), (94, 36), (108, 12)]
        e.polygon(P(leaf), fill=(96, 176, 84, 255)); e.line(P(leaf + leaf[:2]), fill=(40, 96, 48, 255), width=4 * q, joint='curve')
        L = L.rotate(rot, Image.BICUBIC, expand=True); k = s; L = L.resize((int(L.width * k), int(L.height * k)), Image.LANCZOS); im.alpha_composite(L, (int(cx * q - L.width / 2), int(cy * q - L.height / 2)))
    berry(196, 150, .92, 22); berry(402, 156, .92, -20); berry(300, 112, 1.08, 4)
    d = ImageDraw.Draw(im)
    for cx, cy, a in ((255, 200, -30), (345, 204, 30)):           # ミント
        L = Image.new('RGBA', (70 * q, 40 * q)); e = ImageDraw.Draw(L); e.ellipse([4 * q, 6 * q, 66 * q, 34 * q], fill=(120, 200, 110, 255), outline=(40, 110, 60, 255), width=4 * q); e.line([(8 * q, 20 * q), (62 * q, 20 * q)], fill=(40, 110, 60, 255), width=2 * q)
        L = L.rotate(a, Image.BICUBIC, expand=True); im.alpha_composite(L, (int(cx * q - L.width / 2), int(cy * q - L.height / 2)))
    # 包み紙
    cone = S([(150, 318), (450, 318), (300, 706)]); m = Image.new('L', im.size, 0); ImageDraw.Draw(m).polygon(cone, fill=255)
    st = Image.new('RGBA', im.size, (255, 250, 246, 255)); e = ImageDraw.Draw(st)
    for i in range(-10, 30): e.line([(i * 44 * q, 300 * q), (i * 44 * q + 420 * q, 720 * q)], fill=(255, 150, 172, 255), width=17 * q)
    im.paste(st, (0, 0), m); d = ImageDraw.Draw(im); d.line(cone + [cone[0], cone[1]], fill=OL, width=7 * q, joint='curve')
    d.line(S([(150, 318), (450, 318)]), fill=OL, width=9 * q); d.polygon(S([(150, 318), (450, 318), (430, 352), (170, 352)]), fill=(255, 255, 255, 120))
    return im

@lru_cache(None)
def crepe(scale=1.0, bitten=False):
    im = crepe_pil()
    if bitten:                                  # ひと口かじったあと
        q = 3; a = np.array(im); m = Image.new('L', im.size, 255); d = ImageDraw.Draw(m)
        for cx, cy, r in ((150, 96, 70), (214, 62, 52), (118, 168, 50)): d.ellipse([(cx - r) * q, (cy - r) * q, (cx + r) * q, (cy + r) * q], fill=0)
        a[..., 3] = (a[..., 3].astype(np.uint16) * np.array(m) // 255).astype(np.uint8); im = Image.fromarray(a, 'RGBA')
    return from_pil(im.resize((int(600 * scale), int(720 * scale)), Image.LANCZOS))
@lru_cache(None)
def crepe_card():
    def dr(im, q):
        c = crepe_pil(3).resize((int(600 * .93 * q), int(720 * .93 * q)), Image.LANCZOS)
        sh = Image.new('RGBA', im.size); sh.paste((120, 60, 70, 110), (int(im.width / 2 - c.width / 2 + 10 * q), int(im.height / 2 - c.height / 2 + 26 * q)), c.split()[3]); im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9 * q)))
        im.alpha_composite(c, (int(im.width / 2 - c.width / 2), int(im.height / 2 - c.height / 2 + 12 * q)))
    return make_card(dr)

@lru_cache(None)
def menu_board():
    q = 2; Wd, Hd = 400, 520; im = Image.new('RGBA', (Wd * q, Hd * q)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, Wd * q - 1, Hd * q - 1], 22 * q, fill=(150, 104, 66, 255), outline=(84, 54, 34, 255), width=5 * q)
    d.rounded_rectangle([20 * q, 20 * q, (Wd - 20) * q, (Hd - 20) * q], 10 * q, fill=(34, 64, 56, 255), outline=(20, 40, 36, 255), width=4 * q)
    f1, f2, f3 = font(58 * q, 'Black'), font(31 * q, 'Bold'), font(27 * q, 'Bold')
    d.text((Wd * q / 2, 74 * q), 'MENU', font=f1, fill=(255, 226, 130, 255), anchor='mm'); d.line([(60 * q, 116 * q), ((Wd - 60) * q, 116 * q)], fill=(240, 240, 230, 200), width=3 * q)
    for i, (a, b, col) in enumerate((('ツナサラダ', '480', (236, 240, 232)), ('たまごハム', '450', (236, 240, 232)), ('いちごクリーム', '520', (255, 176, 196)), ('チョコバナナ', '500', (236, 240, 232)), ('カスタード', '430', (236, 240, 232)))):
        y = (168 + i * 66) * q; d.text((46 * q, y), a, font=f2, fill=col + (255,), anchor='lm'); d.text(((Wd - 44) * q, y), '¥' + b, font=f3, fill=col + (255,), anchor='rm')
    return from_pil(im.resize((Wd, Hd), Image.LANCZOS))

@lru_cache(None)
def bubble(s, size=110, col=(60, 70, 100), fill=(255, 255, 255)):
    """感情の吹き出し（…、！、？ など）"""
    q = 3; n = size * q; im = Image.new('RGBA', (int(n * 1.3), int(n * 1.25))); d = ImageDraw.Draw(im)
    d.ellipse([6 * q, 6 * q, int(n * 1.3) - 6 * q, n - 6 * q], fill=fill + (255,), outline=col + (255,), width=4 * q)
    d.polygon([(n * .30, n * .86), (n * .18, n * 1.2), (n * .52, n * .93)], fill=fill + (255,)); d.line([(n * .30, n * .9), (n * .18, n * 1.2), (n * .52, n * .95)], fill=col + (255,), width=4 * q)
    d.text((n * .65, n * .47), s, font=font(int(size * .5 * q), 'Black'), fill=col + (255,), anchor='mm')
    return from_pil(im.resize((int(size * 1.3), int(size * 1.25)), Image.LANCZOS))

@lru_cache(None)
def sweat(size=70):
    q = 4; n = size * q; im = Image.new('RGBA', (n, int(n * 1.4))); d = ImageDraw.Draw(im)
    pts = [(n * .5, n * .08), (n * .84, n * .8), (n * .78, n * 1.08), (n * .5, n * 1.26), (n * .22, n * 1.08), (n * .16, n * .8)]
    d.polygon(pts, fill=(150, 214, 255, 255)); d.line(pts + pts[:2], fill=(60, 110, 190, 255), width=int(3.5 * q), joint='curve'); d.ellipse([n * .3, n * .72, n * .46, n * .98], fill=(255, 255, 255, 230))
    return from_pil(im.resize((size, int(size * 1.4)), Image.LANCZOS))

@lru_cache(None)
def blob(size=40, color=(255, 255, 250), edge=(214, 200, 196)):
    """ほっぺのクリーム"""
    q = 4; n = size * q; im = Image.new('RGBA', (int(n * 1.5), n)); d = ImageDraw.Draw(im)
    for cx, cy, r in ((.42, .56, .34), (.78, .5, .36), (1.08, .6, .28), (.66, .36, .26)):
        d.ellipse([(cx - r) * n, (cy - r) * n, (cx + r) * n, (cy + r) * n], fill=edge + (255,))
    for cx, cy, r in ((.42, .56, .27), (.78, .5, .29), (1.08, .6, .21), (.66, .36, .19)):
        d.ellipse([(cx - r) * n, (cy - r) * n, (cx + r) * n, (cy + r) * n], fill=color + (255,))
    return from_pil(im.resize((int(size * 1.5), size), Image.LANCZOS))

@lru_cache(None)
def sunglow(cx=.82, cy=.12, rad=1.25, color=(255, 190, 110)):
    """夕日のにじみ（加算用 BGR）"""
    h, w = 240, 135; X, Y = np.meshgrid(np.linspace(0, 1, w, dtype=np.float32), np.linspace(0, 1, h, dtype=np.float32))
    g = np.clip(1 - np.hypot((X - cx) * .5625, Y - cy) / rad, 0, 1) ** 2.4
    L = np.dstack([g * c for c in color[::-1]]).astype(np.uint8); return cv2.resize(L, (1080, 1920), interpolation=cv2.INTER_CUBIC)

# ---------- ショート3: 青い花・縦書き・光 ----------
def flower_pil(q=4, n=420):
    """一輪の青い花（n x 1.5n）"""
    Wd, Hd = n * q, int(n * 1.5) * q; im = Image.new('RGBA', (Wd, Hd)); d = ImageDraw.Draw(im); cx, cy = Wd * .5, Hd * .30
    # 茎と葉
    pts = [(cx + math.sin(u * 2.2) * n * q * .035 - u * n * q * .05, cy + u * (Hd * .68)) for u in np.linspace(0, 1, 30)]
    d.line(pts, fill=(52, 108, 78, 255), width=int(n * q * .034), joint='curve'); d.line(pts, fill=(92, 158, 110, 255), width=int(n * q * .018), joint='curve')
    for (u, sgn, ln, ang) in ((.42, -1, .26, 40), (.62, 1, .22, -46)):
        bx, by = pts[int(u * 29)]; L = Image.new('RGBA', (int(n * q * ln), int(n * q * ln * .46))); e = ImageDraw.Draw(L)
        e.ellipse([2, 2, L.width - 3, L.height - 3], fill=(84, 150, 104, 255), outline=(44, 96, 68, 255), width=int(q * 2.4)); e.line([(4, L.height / 2), (L.width - 4, L.height / 2)], fill=(44, 96, 68, 255), width=int(q * 1.6))
        L = L.rotate(ang, Image.BICUBIC, expand=True); ox = bx - (L.width if sgn < 0 else 0) + sgn * n * q * .01; im.alpha_composite(L, (int(ox), int(by - L.height * .62)))
    # 花びら
    R = n * q * .22
    for i in range(5):
        a = -90 + i * 72 + 8; P = Image.new('RGBA', (int(R * 1.9), int(R * 2.3))); e = ImageDraw.Draw(P)
        e.ellipse([R * .08, R * .06, R * 1.82, R * 2.2], fill=(86, 130, 242, 255), outline=(44, 74, 190, 255), width=int(q * 2.6))
        e.ellipse([R * .36, R * .9, R * 1.54, R * 2.5], fill=(150, 186, 255, 255))
        for k in (-1, 0, 1): e.line([(R * .95 + k * R * .22, R * 2.1), (R * .95 + k * R * .44, R * .5)], fill=(190, 212, 255, 200), width=int(q * 1.5))
        g = Image.new('L', P.size, 0); ImageDraw.Draw(g).ellipse([R * .08, R * .06, R * 1.82, R * 2.2], fill=255); P.putalpha(g)
        e = ImageDraw.Draw(P); e.ellipse([R * .08, R * .06, R * 1.82, R * 2.2], outline=(44, 74, 190, 255), width=int(q * 2.6))
        P = P.rotate(-(a + 90), Image.BICUBIC, expand=True); r = R * .86; px, py = cx + math.cos(math.radians(a)) * r, cy + math.sin(math.radians(a)) * r
        im.alpha_composite(P, (int(px - P.width / 2), int(py - P.height / 2)))
    d = ImageDraw.Draw(im); r = R * .44; d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255)); r = R * .27; d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(252, 214, 96, 255), outline=(206, 150, 50, 255), width=int(q * 2))
    for i in range(7): a = i * 0.9; rr = R * .12; d.ellipse([cx + math.cos(a) * rr - q * 1.6, cy + math.sin(a) * rr - q * 1.6, cx + math.cos(a) * rr + q * 1.6, cy + math.sin(a) * rr + q * 1.6], fill=(214, 150, 50, 255))
    for (dx, dy, rr) in ((-.25, -.2, 5), (.2, -.33, 4), (.3, .12, 5), (-.12, .3, 4)):                # 雨のしずく
        x, y = cx + dx * n * q, cy + dy * n * q; d.ellipse([x - rr * q, y - rr * q, x + rr * q, y + rr * q], fill=(255, 255, 255, 210))
    return im.resize((n, int(n * 1.5)), Image.LANCZOS)
@lru_cache(None)
def flower(n=420): return from_pil(flower_pil(4, n))
@lru_cache(None)
def flower_glow(n=420, color=(110, 160, 255)):
    a = np.array(flower_pil(2, n).split()[3]).astype(np.float32) / 255; g = cv2.GaussianBlur(a, (0, 0), n * .09) * 1.25 + cv2.GaussianBlur(a, (0, 0), n * .28) * .9
    g = np.pad(g, n // 2); g = cv2.GaussianBlur(g, (0, 0), n * .1); return np.dstack([np.clip(g * c, 0, 255) for c in color[::-1]]).astype(np.uint8)

@lru_cache(None)
def vtext(s, size=58, color=(255, 255, 255), face='serif', wt='Medium', gap=.16, shadow=5):
    """縦書き（和文は1字ずつ、英字は横に寝かせる）"""
    f = font(size * 2, wt, face); pad = 40; parts = []; h = 0
    if all(ord(c) < 0x2000 for c in s):
        w = int(f.getlength(s)) + 8; t = Image.new('RGBA', (w, int(size * 2 * 1.5))); ImageDraw.Draw(t).text((4, size * .2), s, font=f, fill=color + (255,)); body = t.rotate(-90, expand=True)
    else:
        hh = int(sum((.55 if c in '、。' else (.8 if c == '―' else 1 + gap)) * size * 2 for c in s)) + 8; body = Image.new('RGBA', (int(size * 2 * 1.8), hh)); d = ImageDraw.Draw(body); y = 0
        for c in s:
            if c in '、。': d.text((size * 2 * 1.35, y - size * 2 * .58), c, font=f, fill=color + (255,), anchor='mm'); y += .55 * size * 2
            elif c == '―': d.line([(size * 2 * .9, y + 4), (size * 2 * .9, y + size * 2 * .8 - 4)], fill=color + (255,), width=3); y += .8 * size * 2
            else: d.text((size * 2 * .9, y + size), c, font=f, fill=color + (255,), anchor='mm'); y += (1 + gap) * size * 2
    im = Image.new('RGBA', (body.width + pad * 2, body.height + pad * 2)); sh = Image.new('RGBA', im.size); sh.paste((0, 0, 0, 230), (pad, pad), body.split()[3])
    im = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(shadow * 2)), sh.filter(ImageFilter.GaussianBlur(shadow))); im.alpha_composite(body, (pad, pad))
    return from_pil(im.resize((im.width // 2, im.height // 2), Image.LANCZOS))

@lru_cache(None)
def beam(x0=.18, w0=.16, x1=.78, w1=.5, color=(255, 236, 200)):
    """雲間から差す光（加算用 BGR）"""
    h, w = 480, 270; m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [np.array([(int((x0 - w0 / 2) * w), -10), (int((x0 + w0 / 2) * w), -10), (int((x1 + w1 / 2) * w), h + 10), (int((x1 - w1 / 2) * w), h + 10)], np.int32)], 255)
    g = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 16) * np.linspace(1, .35, h, dtype=np.float32)[:, None]
    L = np.dstack([g * c / 255 for c in color[::-1]]).astype(np.uint8); return cv2.resize(L, (1080, 1920), interpolation=cv2.INTER_CUBIC)

# ---------- ショート4: オムライス・起爆スイッチ・紅茶・筆文字 ----------
def omurice_pil(q=3):
    Wd, Hd = 700, 560; im = Image.new('RGBA', (Wd * q, Hd * q)); d = ImageDraw.Draw(im); S = lambda *p: [v * q for v in p]
    d.ellipse(S(30, 300, 670, 540), fill=(120, 70, 60, 70))                                              # 影
    d.ellipse(S(20, 250, 680, 520), fill=(255, 255, 255, 255), outline=OL, width=7 * q); d.ellipse(S(70, 282, 630, 492), outline=(214, 220, 232, 255), width=5 * q)
    d.ellipse(S(96, 396, 610, 500), fill=(150, 78, 40, 255)); d.ellipse(S(110, 392, 596, 482), fill=(176, 96, 48, 255))   # ソース
    body = [(120, 360), (150, 268), (240, 205), (360, 186), (480, 206), (566, 268), (590, 356), (540, 420), (420, 452), (290, 452), (170, 420)]
    d.polygon(S(*[v for p_ in body for v in p_]), fill=(255, 204, 64, 255)); d.line(S(*[v for p_ in body + body[:2] for v in p_]), fill=(160, 100, 30, 255), width=8 * q, joint='curve')
    d.chord(S(132, 250, 578, 470), 20, 160, fill=(240, 170, 44, 255)); d.ellipse(S(180, 214, 520, 330), fill=(255, 230, 130, 255)); d.ellipse(S(210, 222, 420, 280), fill=(255, 246, 190, 255))
    z = [(200, 330), (240, 290), (280, 344), (320, 296), (360, 350), (400, 300), (440, 348), (480, 302), (512, 336)]
    d.line(S(*[v for p_ in z for v in p_]), fill=(140, 20, 24, 255), width=30 * q, joint='curve'); d.line(S(*[v for p_ in z for v in p_]), fill=(226, 44, 40, 255), width=20 * q, joint='curve')
    for x, y in (z[0], z[-1]): d.ellipse(S(x - 15, y - 15, x + 15, y + 15), fill=(140, 20, 24, 255)); d.ellipse(S(x - 10, y - 10, x + 10, y + 10), fill=(226, 44, 40, 255))
    d.line(S(236, 296, 268, 326), fill=(255, 150, 140, 255), width=5 * q)
    for cx, cy, r in ((104, 392, 26), (130, 372, 22), (92, 368, 20), (124, 404, 18)): d.ellipse(S(cx - r, cy - r, cx + r, cy + r), fill=(84, 160, 70, 255), outline=(36, 92, 44, 255), width=4 * q)
    st = Image.new('RGBA', im.size); e = ImageDraw.Draw(st)                                              # 湯気
    for x0 in (250, 350, 450):
        pts = [((x0 + 22 * math.sin(k * .9 + x0)) * q, (190 - k * 16) * q) for k in range(11)]; e.line(pts, fill=(255, 255, 255, 190), width=14 * q, joint='curve')
    im.alpha_composite(st.filter(ImageFilter.GaussianBlur(5 * q))); return im
@lru_cache(None)
def omurice_card():
    def dr(im, q):
        c = omurice_pil(3).resize((int(700 * .96 * q), int(560 * .96 * q)), Image.LANCZOS); im.alpha_composite(c, (int(im.width / 2 - c.width / 2), int(im.height / 2 - c.height / 2 + 30 * q)))
    return make_card(dr, c1=(255, 226, 140), c2=(255, 246, 214), ray_a=90)

def detonator_pil(q=3):
    Wd, Hd = 560, 660; im = Image.new('RGBA', (Wd * q, Hd * q)); d = ImageDraw.Draw(im); S = lambda *p: [v * q for v in p]; K = (30, 30, 40, 255)
    d.line(S(190, 250, 130, 60), fill=K, width=16 * q); d.line(S(190, 250, 130, 60), fill=(170, 176, 190, 255), width=8 * q); d.ellipse(S(108, 34, 152, 78), fill=(230, 50, 50, 255), outline=K, width=5 * q)
    d.rounded_rectangle(S(130, 230, 430, 630), 46 * q, fill=(70, 76, 92, 255), outline=K, width=8 * q); d.rounded_rectangle(S(152, 252, 408, 430), 30 * q, fill=(96, 104, 124, 255))
    st = Image.new('RGBA', im.size); e = ImageDraw.Draw(st)
    for i in range(-4, 14): e.polygon(S(120 + i * 44, 600, 142 + i * 44, 600, 202 + i * 44, 500, 180 + i * 44, 500), fill=(250, 204, 40, 255))
    mk = Image.new('L', im.size, 0); ImageDraw.Draw(mk).rounded_rectangle(S(150, 520, 410, 596), 12 * q, fill=255); base = Image.new('RGBA', im.size, (30, 30, 40, 255)); im.paste(base, (0, 0), mk); im.paste(st, (0, 0), Image.composite(st.split()[3], Image.new('L', im.size, 0), mk))
    d = ImageDraw.Draw(im); d.rounded_rectangle(S(150, 520, 410, 596), 12 * q, outline=K, width=5 * q)
    d.ellipse(S(180, 250, 380, 350), fill=(44, 46, 58, 255), outline=K, width=6 * q); d.rectangle(S(196, 250, 364, 300), fill=(44, 46, 58, 255))
    d.ellipse(S(196, 176, 364, 300), fill=(150, 16, 24, 255), outline=K, width=7 * q); d.ellipse(S(196, 160, 364, 280), fill=(236, 40, 44, 255), outline=K, width=7 * q)
    d.ellipse(S(224, 176, 300, 220), fill=(255, 150, 150, 230))
    for i, col in enumerate(((90, 240, 120), (250, 204, 40), (236, 60, 60))): d.ellipse(S(184 + i * 44, 448, 212 + i * 44, 476), fill=col + (255,), outline=K, width=4 * q)
    d.text((330 * q, 462 * q), 'BOOM', font=font(30 * q, 'Black'), fill=(236, 240, 250, 255), anchor='lm')
    return im
@lru_cache(None)
def detonator_card():
    def dr(im, q):
        c = detonator_pil(3).resize((int(560 * 1.02 * q), int(660 * 1.02 * q)), Image.LANCZOS); im.alpha_composite(c, (int(im.width / 2 - c.width / 2), int(im.height / 2 - c.height / 2 + 6 * q)))
    return make_card(dr, c1=(120, 20, 40), c2=(30, 14, 40), ray_a=40, border=(255, 226, 90))

@lru_cache(None)
def teacup(size=190):
    q = 3; n = size * q; im = Image.new('RGBA', (int(n * 1.3), int(n * 1.25))); d = ImageDraw.Draw(im); col = (60, 70, 100, 255)
    d.ellipse([6 * q, 6 * q, int(n * 1.3) - 6 * q, n - 6 * q], fill=(255, 255, 255, 255), outline=col, width=4 * q)
    d.polygon([(n * .78, n * .86), (n * .98, n * 1.2), (n * .62, n * .93)], fill=(255, 255, 255, 255)); d.line([(n * .78, n * .9), (n * .98, n * 1.2), (n * .62, n * .95)], fill=col, width=4 * q)
    cx, cy = n * .62, n * .56
    d.ellipse([cx - n * .34, cy + n * .1, cx + n * .34, cy + n * .24], fill=(236, 240, 250, 255), outline=OL, width=3 * q)
    d.arc([cx + n * .12, cy - n * .1, cx + n * .34, cy + n * .1], -90, 90, fill=OL, width=5 * q)
    d.chord([cx - n * .22, cy - n * .22, cx + n * .22, cy + n * .2], 0, 180, fill=(255, 255, 255, 255), outline=OL, width=3 * q); d.rectangle([cx - n * .22, cy - n * .1, cx + n * .22, cy], fill=(255, 255, 255, 255))
    d.line([(cx - n * .22, cy - n * .1), (cx - n * .22, cy)], fill=OL, width=3 * q); d.line([(cx + n * .22, cy - n * .1), (cx + n * .22, cy)], fill=OL, width=3 * q)
    d.ellipse([cx - n * .22, cy - n * .15, cx + n * .22, cy - n * .05], fill=(196, 110, 60, 255), outline=OL, width=3 * q)
    for k in (-1, 1): d.line([(cx + k * n * .07 + math.sin(i * 1.1) * n * .03, cy - n * .2 - i * n * .035) for i in range(6)], fill=(170, 180, 200, 255), width=3 * q, joint='curve')
    return from_pil(im.resize((int(size * 1.3), int(size * 1.25)), Image.LANCZOS))

@lru_cache(None)
def brush(s, size=150, color=(255, 255, 255), edge=(20, 10, 14), accent=(214, 30, 40), rot=-6):
    """筆で叩きつけたような太い文字"""
    f = font(size * 2, face='koz'); st = int(size * .16); pad = st + 30; w = int(f.getlength(s)) + pad * 2; h = int(size * 2 * 1.35) + pad * 2
    def lay(fill, stw, sf):
        L = Image.new('RGBA', (w, h)); ImageDraw.Draw(L).text((pad, pad), s, font=f, fill=fill + (255,), stroke_width=stw, stroke_fill=sf + (255,)); return L
    im = lay(accent, st + 10, accent); im.alpha_composite(lay(edge, st, edge)); top = np.array(lay(color, 0, color)); R = np.random.default_rng(len(s) * 7 + size)
    k = np.ones((h, w), np.float32)
    for _ in range(46):                                               # かすれ
        x, y = R.integers(0, w), R.integers(0, h); ln = int(R.integers(60, 240)); cv2.line(k, (int(x), int(y)), (int(x + ln), int(y - ln * .22)), 0.0, int(R.integers(2, 6)), cv2.LINE_AA)
    top[..., 3] = (top[..., 3] * k).astype(np.uint8); im.alpha_composite(Image.fromarray(top, 'RGBA'))
    a = np.array(im); n = cv2.resize(R.random((h // 14 + 2, w // 14 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) - .5
    n2 = cv2.resize(R.random((h // 14 + 2, w // 14 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) - .5
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); a = cv2.remap(a, X + n * 12, Y + n2 * 12, cv2.INTER_LINEAR)
    im = Image.fromarray(a, 'RGBA').rotate(rot, Image.BICUBIC, expand=True); return from_pil(im.resize((im.width // 2, im.height // 2), Image.LANCZOS))
