"""Обложка в стиле «90-е»: ретро-фон (закат, пальмы, неоновая сетка, море или город) и свечение главного.

  python retro90.py fon ВЫХОД.png [--nomer 87] [--palitra закат|ночь|вайс] [--scena сетка|море|город]
  python retro90.py rentgen ВХОД.png ВЫХОД.png     предмет светится неоновым рентгеном (танк, машина, техника)
  python retro90.py neon ВХОД.png ВЫХОД.png        человек или предмет как есть + неоновый контур и тёплый цвет

Обычно вызывается сам из oblozhka.py sdelat, когда в обложка-бренд.json стоит "vaib": "90e" (обложка.md §8).
Только numpy и Pillow, без платных генераций. Запуск — python из .venv навыка.
Эталон — обложка ролика 87 «танк и кымыз», одобрена Бобом 30.11.2026: «вообще круто смотрится, сочно».
"""
import argparse, math, random, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

F = np.float32
S = 2  # фон рисуется в 2160×3840 — движок сжимает до 1080×1920, края пальм и сетки получаются гладкими
W, H = 1080 * S, 1920 * S
HOR = 1300.0  # горизонт: за главным, чуть выше его середины

# палитры: небо, земля/море, солнце, сетка, ореол солнца
PALITRY = {
    "закат": dict(sky=[(0, '#0b0420'), (420, '#24093f'), (720, '#5a1470'), (930, '#b3226f'), (1080, '#ff4f62'), (1210, '#ff9a4d'), (1300, '#ffd47a')],
                  ground=[(1300, '#3a0d55'), (1500, '#22083a'), (1920, '#0c0318')],
                  sun=['#fff38a', '#ffb347', '#ff4f7a', '#ff2d8a'], grid='#ff4fc8', glow='#ff2fa0', halo='#ff6a55', palm='#14041f'),
    "ночь": dict(sky=[(0, '#05031a'), (450, '#120a3d'), (760, '#2b1468'), (950, '#6a1fa0'), (1100, '#c0309a'), (1230, '#ff4fa0'), (1300, '#ff9ad0')],
                 ground=[(1300, '#1a0a4a'), (1500, '#100634'), (1920, '#05021a')],
                 sun=['#fff0ff', '#ffa0e8', '#ff4fd8', '#8a2cff'], grid='#2ee8ff', glow='#1fb8ff', halo='#c040ff', palm='#0a0320'),
    "вайс": dict(sky=[(0, '#071634'), (380, '#0f3466'), (700, '#2c64a0'), (900, '#d85a9a'), (1080, '#ff6f7a'), (1220, '#ffa860'), (1300, '#ffe08a')],
                 ground=[(1300, '#2a3a78'), (1500, '#16245a'), (1920, '#070e2e')],
                 sun=['#fff6b0', '#ffc070', '#ff7a6a', '#ff3f86'], grid='#3ff0ff', glow='#20c8ff', halo='#ff8a60', palm='#0d0a24'),
}
SCENY = ["сетка", "море", "город"]


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], F) / 255


def grad(stops, y):
    ys = [s[0] for s in stops]
    cs = np.array([hexc(s[1]) for s in stops])
    out = np.zeros((len(y), 3), F)
    for c in range(3):
        out[:, c] = np.interp(y, ys, cs[:, c])
    return out


def _box(a, r, ax):
    if r < 1:
        return a
    p = [(0, 0)] * a.ndim
    p[ax] = (r + 1, r)
    c = np.cumsum(np.pad(a, p, mode="edge"), axis=ax, dtype=np.float64)
    n = a.shape[ax]
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax)
    lo = np.take(c, np.arange(0, n), axis=ax)
    return ((hi - lo) / (2 * r + 1)).astype(F)


def blur(a, sigma):
    """Гаусс ≈ три прохода box-фильтра (быстро, только numpy)."""
    r = max(1, int(round(sigma)))
    for _ in range(3):
        a = _box(_box(a, r, 0), r, 1)
    return a


def erode(a, size):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.MinFilter(size)), F) / 255


def save_rgba(rgb, a, path):
    out = np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)])
    Image.fromarray((out * 255).astype(np.uint8)).save(path)


# ── фон ───────────────────────────────────────────────────────────────────────
def bez(p0, p1, p2, t):
    return (1 - t) ** 2 * np.array(p0) + 2 * (1 - t) * t * np.array(p1) + t ** 2 * np.array(p2)


def palm(dr, base, ctrl, top, w0, w1, L, seed):
    """Силуэт пальмы: изогнутый ствол с кольцами, 10 листьев с поникшими перьями, кокосы."""
    rr = random.Random(seed)
    ts = np.linspace(0, 1, 90)
    pts = np.array([bez(base, ctrl, top, t) for t in ts])
    tang = np.gradient(pts, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None]
    nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)
    w = (w0 * (1 - ts) + w1 * ts) / 2
    dr.polygon([tuple(p * S) for p in pts + nrm * w[:, None]] + [tuple(p * S) for p in (pts - nrm * w[:, None])[::-1]], fill=255)
    for t in np.linspace(0.05, 0.97, 34):
        i = int(t * 89)
        p = pts[i]
        ww = w[i] + 3
        dr.polygon([tuple((p + nrm[i] * ww) * S), tuple((p - nrm[i] * ww) * S), tuple((p + tang[i] * 5) * S)], fill=255)
    tp = np.array(top)
    for a0 in [-172, -146, -120, -97, -78, -55, -30, -8, 28, 152]:
        a = math.radians(a0 + rr.uniform(-7, 7))
        Lk = L * rr.uniform(0.78, 1.05)
        dv = np.array([math.cos(a), math.sin(a)])
        droop = 0.65 if abs(a0 + 90) > 40 else 0.9
        tt = np.linspace(0, 1, 60)
        P = tp + Lk * (tt[:, None] * dv + droop * (tt ** 2)[:, None] * np.array([0, 1.0]))
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        N = np.stack([-T[:, 1], T[:, 0]], 1)
        for j in range(3, 60):
            t = tt[j]
            ll = Lk * 0.30 * math.sin(math.pi * min(1.0, t * 1.08)) ** 0.7 * (1 - 0.3 * t) + 4
            bw = 3.2 * (1 - 0.6 * t) + 0.8
            for side in (-1, 1):
                v = side * N[j] + 0.55 * T[j] + np.array([0, 0.95])
                e = P[j] + v / np.linalg.norm(v) * ll
                dr.polygon([tuple((P[j] + T[j] * bw) * S), tuple((P[j] - T[j] * bw) * S), tuple(e * S)], fill=255)
        for j in range(59):
            dr.line([tuple(P[j] * S), tuple(P[j + 1] * S)], fill=255, width=max(2, int((6 * (1 - tt[j]) + 2) * S)))
    for dx, dy in [(-9, 8), (8, 10), (0, 16), (-3, 4)]:
        q = tp + np.array([dx, dy])
        dr.ellipse([(q[0] - 10) * S, (q[1] - 10) * S, (q[0] + 10) * S, (q[1] + 10) * S], fill=255)


def fon(out, nomer=0, palitra=None, scena=None):
    palitra = palitra or list(PALITRY)[nomer % 3]
    scena = scena or SCENY[(nomer // 3) % 3]  # соседние ролики всегда разной палитры, сцена меняется раз в три
    p = PALITRY[palitra]
    rnd = random.Random(nomer * 31 + 7)
    yv = np.arange(H, dtype=F) / S
    Y = yv[:, None]
    X = (np.arange(W, dtype=F) / S)[None, :]
    col = np.where((yv < HOR)[:, None], grad(p["sky"], yv), grad(p["ground"], yv))
    img = np.repeat(col[:, None, :], W, axis=1)

    # солнце с ретро-полосами и ореолом
    cx, cy, r = 540.0 + rnd.uniform(-40, 40), 1030.0, 380.0
    d = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
    halo = np.exp(-np.clip(d - r, 0, None) / 170.0) * (Y < HOR)
    img += halo[..., None] * hexc(p["halo"]) * 0.55
    m = np.clip((r - d) * S + 0.5, 0, 1)
    rel = (Y - cy) / r
    for k in range(9):
        c, t = 0.02 + k * 0.12, 0.018 + 0.012 * k
        m = m * (1 - np.clip((t / 2 - np.abs(rel - c)) * r * S + 0.5, 0, 1))
    m = m * (Y < HOR)
    s = p["sun"]
    suncol = grad([(cy - r, s[0]), (cy - r * 0.2, s[1]), (cy + r * 0.5, s[2]), (cy + r, s[3])], yv)
    img = img * (1 - m[..., None]) + suncol[:, None, :] * m[..., None]

    # звёзды
    st = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(st)
    for _ in range(170):
        x, y, rr = rnd.uniform(0, 1080), rnd.uniform(0, 680), rnd.uniform(0.8, 2.2) * S
        sd.ellipse([x * S - rr, y * S - rr, x * S + rr, y * S + rr], fill=int(rnd.uniform(90, 255)))
    img += (np.asarray(st, F) / 255)[..., None] * hexc('#ffe6ff')

    # земля: неоновая сетка или море с дорожкой солнца
    if scena in ("сетка", "город"):
        gl = Image.new("L", (W, H), 0)
        gd = ImageDraw.Draw(gl)
        k = 1
        while (y := HOR + 4.0 * k ** 1.85) <= 1920:
            gd.line([(0, y * S), (W, y * S)], fill=255, width=int(2 * S * (0.6 + (y - HOR) / 620)))
            k += 1
        for i in range(-26, 27):
            gd.line([((540 + i * 18) * S, HOR * S), ((540 + i * 240) * S, 1920 * S)], fill=255, width=2 * S)
        g = np.asarray(gl, F) / 255 * (Y >= HOR) * np.clip((Y - HOR) / 260, 0.25, 1)
        img += g[..., None] * hexc(p["grid"]) + (blur(g, 7 * S) * 2.2)[..., None] * hexc(p["glow"])
    else:
        wl = Image.new("L", (W, H), 0)
        wd = ImageDraw.Draw(wl)
        y = HOR + 3
        while y < 1920:
            k = (y - HOR) / 620
            half = (r * 0.95) * (1 - 0.35 * min(k, 1)) + rnd.uniform(-30, 30)
            hgt = 2 + 7 * k
            wd.rectangle([(cx - half) * S, y * S, (cx + half) * S, (y + hgt) * S], fill=int(255 * max(0.25, 1 - 0.6 * k)))
            for _ in range(3):  # блики волн по всей ширине
                x0 = rnd.uniform(0, 1080)
                wd.rectangle([x0 * S, y * S, (x0 + rnd.uniform(20, 90)) * S, (y + 1.5) * S], fill=70)
            y += hgt + 6 + 10 * k
        wv = np.asarray(wl, F) / 255 * (Y >= HOR)
        img = img * (1 - wv[..., None] * 0.85) + wv[..., None] * 0.85 * hexc(s[2]) + (blur(wv, 5 * S) * 0.5)[..., None] * hexc(p["glow"])
    img += (np.exp(-np.abs(Y - HOR) / 6.0) * np.ones_like(X))[..., None] * hexc('#ffc0e8') * 0.8

    # силуэты: город у горизонта, пальмы по краям
    sil = Image.new("L", (W, H), 0)
    dr = ImageDraw.Draw(sil)
    win = Image.new("L", (W, H), 0)
    wdr = ImageDraw.Draw(win)
    if scena == "город":
        x = -10
        while x < 1090:
            bw, bh = rnd.uniform(34, 95), rnd.uniform(70, 300) * (1.25 if 380 < x < 700 else 1)
            dr.rectangle([x * S, (HOR - bh) * S, (x + bw) * S, HOR * S], fill=255)
            if rnd.random() < 0.3:
                dr.rectangle([(x + bw / 2 - 2) * S, (HOR - bh - 40) * S, (x + bw / 2 + 2) * S, (HOR - bh) * S], fill=255)
            for wy in np.arange(HOR - bh + 12, HOR - 8, 14):
                for wx in np.arange(x + 6, x + bw - 6, 11):
                    if rnd.random() < 0.22:
                        wdr.rectangle([wx * S, wy * S, (wx + 4) * S, (wy + 6) * S], fill=255)
            x += bw + rnd.uniform(-4, 8)
    else:
        for i, (x, h) in enumerate([(170, 120), (250, 170), (330, 95), (760, 140), (840, 190), (930, 110)]):
            palm(dr, (x, HOR + 4), (x + 8, HOR - h * 0.5), (x + 14, HOR - h), 9, 5, h * 0.42, nomer * 10 + i)
    j = lambda: rnd.uniform(-45, 45)
    palm(dr, (-60, 1980), (60, 1250), (120 + j() / 3, 770 + j()), 70, 30, 340, nomer + 1)
    palm(dr, (-30, 1980), (10, 1500), (40, 1010 + j()), 54, 24, 230, nomer + 2)
    palm(dr, (1150, 1980), (1000, 1250), (935 + j() / 3, 720 + j()), 72, 30, 360, nomer + 3)
    palm(dr, (1120, 1980), (1080, 1450), (1055, 930 + j()), 54, 24, 250, nomer + 4)
    pm = blur(np.asarray(sil, F) / 255, 0.6)
    img = img * (1 - pm[..., None]) + hexc(p["palm"]) * pm[..., None]
    wn = np.asarray(win, F) / 255
    img += (wn[..., None] * hexc(p["sun"][1]) * 0.9 + blur(wn, 3 * S)[..., None] * hexc(p["glow"]) * 0.6)
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(out)
    print(f"фон 90-е: {palitra}, {scena} → {out}")


# ── главный ───────────────────────────────────────────────────────────────────
def load(path, pad, pad_bottom=True):
    src = np.asarray(Image.open(path).convert("RGBA"), F) / 255
    return np.pad(src, ((pad, pad if pad_bottom else 0), (pad, pad), (0, 0)))


def glow_under(rgb, ta, a, col, s1=10, s2=34, k1=0.9, k2=0.55):
    ga = np.clip(blur(a, s1) * k1 + blur(a, s2) * k2, 0, 1)
    oa = ta + ga * (1 - ta)
    col = np.broadcast_to(col, rgb.shape)
    orgb = (rgb * ta[..., None] + col * (ga * (1 - ta))[..., None]) / np.maximum(oa, 1e-6)[..., None]
    return orgb, oa


def rentgen(vhod, vyhod, pad=60):
    """Предмет становится светящимся рентгеном: тёмно-синее тело, голубые контуры деталей, белые блики, свечение вокруг."""
    src = load(vhod, pad)
    a = src[..., 3]
    gray = src[..., 0] * 0.299 + src[..., 1] * 0.587 + src[..., 2] * 0.114
    msk = a > 0.5
    lo, hi = np.percentile(gray[msk], 2), np.percentile(gray[msk], 98)
    gn = np.clip((gray - lo) / (hi - lo + 1e-6), 0, 1)
    gb = blur(gn, 1)
    gx = np.zeros_like(gb); gy = np.zeros_like(gb)
    gx[:, 1:-1] = gb[:, 2:] - gb[:, :-2]
    gy[1:-1, :] = gb[2:, :] - gb[:-2, :]
    ed = np.hypot(gx, gy) * (a > 0.2)
    ed = np.clip(ed / (np.percentile(ed[msk], 97) + 1e-6), 0, 1) ** 0.8
    rim = np.clip(a - erode(a, 7), 0, 1)
    I = np.maximum(np.clip(0.30 * (1 - gn) + 0.95 * ed, 0, 1), rim)
    cyan = hexc('#2fe6ff')
    rgb = hexc('#06173a') + I[..., None] * cyan * 1.25 + (np.clip(I - 0.55, 0, 1) / 0.45)[..., None] * 0.85 + blur(I * a, 6)[..., None] * cyan * 0.6
    scan = 1 - 0.13 * ((np.arange(rgb.shape[0])[:, None] % 4) < 2)  # строки как на ЭЛТ-экране
    rgb = np.clip(rgb * scan[..., None], 0, 1)
    orgb, oa = glow_under(rgb, a * (0.86 + 0.14 * I), a, hexc('#38d8ff'))
    save_rgba(orgb, oa, vyhod)
    print("рентген:", vyhod)


def neon(vhod, vyhod, pad=60, chelovek=True):
    """Человек (или предмет) остаётся живым: сочнее цвет, тёплые тени, контур голубой слева и розовый справа, свечение вокруг.
    Человеку снизу поле не добавляется: движок ставит его ногами в нижний край кадра."""
    src = load(vhod, pad, pad_bottom=not chelovek)
    a = src[..., 3]
    rgb = src[..., :3]
    lum = (rgb * np.array([0.299, 0.587, 0.114], F)).sum(-1, keepdims=True)
    rgb = lum + (rgb - lum) * 1.15
    rgb = (rgb - 0.5) * 1.07 + 0.5
    rgb = rgb + ((1 - lum) ** 2) * np.array([0.07, 0.0, 0.09], F)
    xs = np.linspace(0, 1, rgb.shape[1], dtype=F)[None, :, None]
    side = hexc('#2fe6ff') * (1 - xs) + hexc('#ff3fb8') * xs
    rim = np.clip(blur(np.clip(a - erode(a, 13), 0, 1), 2) * 1.6, 0, 1)
    rgb = np.clip(rgb * (1 - 0.6 * rim[..., None]) + side * rim[..., None] * 1.3, 0, 1)
    orgb, oa = glow_under(rgb, a, a, side, s1=9, s2=30, k1=1.0, k2=0.65)
    save_rgba(orgb, oa, vyhod)
    print("неон:", vyhod)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("fon"); s.add_argument("vyhod"); s.add_argument("--nomer", type=int, default=0)
    s.add_argument("--palitra", choices=list(PALITRY)); s.add_argument("--scena", choices=SCENY)
    s = sp.add_parser("rentgen"); s.add_argument("vhod"); s.add_argument("vyhod")
    s = sp.add_parser("neon"); s.add_argument("vhod"); s.add_argument("vyhod"); s.add_argument("--predmet", action="store_true")
    a = ap.parse_args()
    if a.cmd == "fon":
        fon(a.vyhod, a.nomer, a.palitra, a.scena)
    elif a.cmd == "rentgen":
        rentgen(a.vhod, a.vyhod)
    else:
        neon(a.vhod, a.vyhod, chelovek=not a.predmet)


if __name__ == "__main__":
    main()
