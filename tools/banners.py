"""English versions of the animated area-name banners (.mmv), made from the originals -> gfx/raw/PAK__name.mmv

usage: banners.py [NAME ...]     names as in SMALL and LARGE below, e.g. FIELD01__b_a00; default all
"""
import functools, os, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx, ipu

FONT = 'fonts/MPLUSRounded1c-Bold.ttf'

# 384x64, 14 frames: the name on a red oval, blurring in and out
SMALL = {
    'FIELD01__b_a00': 'Klopp Caverns', 'FIELD01__b_b00': 'Serp Ruins', 'FIELD01__b_c00': 'Spiri Labyrinth',
    'FIELD01__b_d00': 'Caiaphas Woods', 'FIELD01__b_f00': 'Pavel Gardens', 'FIELD01__b_g00': 'Espina Temple',
    'FIELD01__b_h00': 'Holy Site Klaproth', 'FIELD01__b_i00': 'Mt. St. Kenopi', 'FIELD01__b_k00': 'Daphne Desert',
    'FIELD01__b_l00': 'Hippolyta Hill', 'FIELD01__b_m00': 'Lake Tripoca', 'FIELD01__b_n00': 'Mysterious Passage',
    'FIELD01__b_tw00': 'Puck Village', 'MATI12__b_e00': "Psyche's Mansion", 'MATI12__b_j00': 'Aplieste Shrine',
    'MATI12__b_tw10': 'Home',
}


# --- pictures: float RGB [h][w][3], 0-255, not clipped ---

def rgb(planes):
    y, cb, cr = (p.astype(float) for p in planes)
    cb, cr = (p.repeat(2, 0).repeat(2, 1) - 128 for p in (cb, cr)); y = (y - 16) * 255 / 219
    return np.stack([y + 1.596 * cr, y - .392 * cb - .813 * cr, y + 2.017 * cb], 2)


TO_YUV = np.linalg.inv(np.array([[1, 0, 1.596], [1, -.392, -.813], [1, 2.017, 0]]))


def planes(im):
    y, cb, cr = np.moveaxis(im.clip(0, 255) @ TO_YUV.T, 2, 0)
    half = lambda p: (p[::2, ::2] + p[1::2, ::2] + p[::2, 1::2] + p[1::2, 1::2]) / 4
    return tuple(np.rint(p).clip(0, 255).astype(np.uint8) for p in (y * 219 / 255 + 16, half(cb) + 128, half(cr) + 128))


def blur(im, sx, sy=None):
    """Gaussian blur of [h][w] or [h][w][c]; borders are repeated."""
    sy = sx if sy is None else sy; out = im
    for axis, s in ((1, sx), (0, sy)):
        if s < .2: continue
        pad = int(3 * s) + 1; n = im.shape[axis]
        out = np.take(out, np.arange(-pad, n + pad).clip(0, n - 1), axis)
        f = np.fft.rfftfreq(n + 2 * pad); shape = [1] * im.ndim; shape[axis] = -1
        out = np.fft.irfft(np.fft.rfft(out, axis=axis) * np.exp(-2 * (np.pi * f * s) ** 2).reshape(shape), n + 2 * pad, axis)
        out = np.take(out, range(pad, n + pad), axis)
    return out


def fill(im, hole, reach=2.0):
    """Paint the pixels under `hole` (bool) from the pixels around them."""
    w = (~hole).astype(float); out = im * w[..., None]; done = ~hole; s = reach
    while not done.all() and s < 400:
        bw = blur(w, s); ok = ~done & (bw > .02)
        out[ok] = blur(im * w[..., None], s)[ok] / bw[ok][:, None]; done |= ok; s *= 1.6
    return out


# --- lettering ---

def letters(text, cy, size, maxw, w=384, h=64, narrow=.86):
    """-> [mask 0-1 per letter], centred in x, capitals centred on cy; slightly uneven like the hand-drawn original."""
    k = 4; rnd = random.Random(text)
    font = lambda s: ImageFont.truetype(FONT, round(s * k))
    wide = font(size).getlength(text) / k
    sx = max(narrow, min(1, maxw / wide)); size *= min(1, maxw / (wide * sx)); f = font(size)
    x = (w - f.getlength(text) / k * sx) / 2; out = []
    top, bottom = f.getbbox('H')[1::2]
    for i, c in enumerate(text):
        if c != ' ':
            im = Image.new('L', (int(w * k / sx), h * k))
            px = (x + (f.getlength(text[:i + 1]) - f.getlength(c)) / k * sx) / sx * k
            ImageDraw.Draw(im).text((px, (cy + rnd.uniform(-.5, .5)) * k - (top + bottom) / 2), c, font=f, fill=255)
            im = im.rotate(rnd.uniform(-2.5, 2.5), Image.BICUBIC, center=(px + f.getlength(c) / 2, cy * k))
            out.append(np.asarray(im.resize((w, h), Image.BOX), float) / 255)
    return out


def merge(masks): return functools.reduce(np.maximum, masks)


def shifted(m, dx, dy): return np.pad(m, ((dy, 0), (dx, 0)))[:m.shape[0], :m.shape[1]]


# --- small banners ---

def fit_text(y, m, base):
    """Blur and opacity with which white text of mask m gives the luminance y over `base`."""
    best = None
    for s in np.arange(0, 9, .5):
        g = blur(m, s); a = float((g * (255 - base) * (y - base)).sum() / ((g * (255 - base)) ** 2).sum())
        e = ((base + a * g * (255 - base) - y) ** 2).sum()
        if best is None or e < best[0]: best = e, s, a
    return best[1], min(1, max(0, best[2]))


def oval(im, free):
    """The red oval of a frame, fitted on the pixels not hidden by text: (cx, cy, half width, half height), colour by radius."""
    h, w = free.shape; yy, xx = np.mgrid[:h, :w]; v = im[free]; py, px = yy[free], xx[free]
    red = blur(im[..., 0] - im[..., 1], 1) > 12
    if (red & free).sum() < 150: return None
    ys, xs = np.nonzero(red)
    p = [(xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, (np.ptp(xs) + 1) / 2, (np.ptp(ys) + 1) / 2]

    def profile(p):
        r = (np.hypot((px - p[0]) / p[2], (py - p[1]) / p[3]) * 20).astype(int).clip(0, 25)
        n = np.bincount(r, minlength=26); c = np.stack([np.bincount(r, v[:, i], 26) for i in range(3)], 1) / np.maximum(n, 1)[:, None]
        return ((v - c[r]) ** 2).sum(), c, n
    best = profile(p)[0]; step = 4.0
    while step > .2:
        better = False
        for i in range(4):
            for d in (-step, step):
                q = list(p); q[i] += d
                if q[2] > 10 and q[3] > 5 and (e := profile(q)[0]) < best: p, best, better = q, e, True
        if not better: step /= 2
    _, c, n = profile(p); ok = n > 3
    return p, np.stack([np.interp(np.arange(26), np.nonzero(ok)[0], c[ok, i]) for i in range(3)], 1)


def small(frames, text):
    ims = [rgb(f) for f in frames]; void = ims[0][0, 0]
    clean = ims[7].min(2); jp = ((clean - 110) / 120).clip(0, 1)          # frames 6 and 7 are sharp
    en = merge(letters(text, 33, 29, 262)); out = []
    wide = lambda m: np.ptp(np.nonzero(m.max(0) > .5)[0]) + 1
    stretch = wide(en) / wide(jp)
    yy, xx = np.mgrid[:64, :384]
    for im in ims:
        lum = im.min(2) - min(0, void.min())
        s, a = fit_text(lum, jp, 0 * lum)
        hidden = np.maximum(blur(jp, s + .7), blur(shifted(jp, 3, 3), s + .7)) > .06
        o = oval(im, ~hidden)
        base = np.broadcast_to(void, im.shape).copy()
        if o:
            (cx, cy, rx, ry), colour = o; rx = max(rx * stretch, 34); cx = 192 + (cx - 192) * stretch
            r = np.hypot((xx - cx) / rx, (yy - cy) / ry) * 20 - .5
            base = np.stack([np.interp(r, np.arange(26), colour[:, i]) for i in range(3)], 2)
            base[r > 21.5] = void
            s, a = fit_text(lum, jp, fill(im, hidden).min(2).clip(0))
        base = base - (base - np.minimum(void, base)) * (blur(shifted(en, 3, 3), s + .5) * a * .9)[..., None]
        g = (blur(en, s) * a)[..., None]
        out.append(base + (255 - base) * g - void.clip(0) * np.minimum(1, 3 * g) * (1 - g))      # the glow is not tinted by the background
    return out


# --- large banners: 384x128, 59 frames ---

class Large:
    """What every effect needs: the original frames, the Japanese lettering of a clean frame, the English one."""
    def __init__(self, frames, text, clean, cut, cy=57, size=41, maxw=340, middle=192, split=38, white=False):
        """split: first row of the Japanese line, below the small one; white: a coloured figure stands among the letters"""
        self.ims = [rgb(f) for f in frames]; self.cut = cut; self.split = split; self.white = white
        self.still = self.ims[clean]; lum = self.still.min(2) if white else self.still.max(2); top = np.percentile(lum[40:80].max(0), 90)
        self.jp = ((lum / top - .35) / .5).clip(0, 1); self.jp[cut:] = 0                # both Japanese and small lines
        self.main = self.jp * (np.arange(128) >= split)[:, None]                        # the Japanese line alone
        self.icons = np.where(np.arange(128)[:, None, None] < cut, 0, self.still).clip(0)
        self.letters = [np.roll(m, middle - 192, 1) for m in letters(text, cy, size, maxw, h=128)]; self.en = merge(self.letters)


SIGMAS = (.3, 1.2, 2.5, 4.5, 8, 14)


def glow(m, shifts=(), wide=1, tall=1):
    """Blurred copies of a mask, round or drawn out; shifts: (dx, dy) of extra copies, for a light that comes from one side."""
    return np.stack([blur(m, s * (wide if s > 1 else 1) / tall, s * (tall if s > 1 else 1) / wide) for s in SIGMAS] +[np.roll(blur(m, 4), s, (1, 0)) for s in shifts])


def explain(im, back, jp, rows, others=True, cap=1.4, local=(14, 8)):
    """Describe the lettering of a frame as a sum of blurred copies of its mask: weights per colour, and a local gain that follows
    wipes and fades. jp: glow() stack; rows: slice to look at; others: the frame shows more than lettering."""
    f = (im.clip(0, 255) - back.clip(0, 255)).clip(0)[rows]
    A = jp[:, rows].reshape(len(jp), -1); B = f.reshape(-1, 3); wt = np.ones(len(B))
    for _ in range(4 if others else 1):                 # things in front or behind only add light: trust the dark pixels
        N = (A * wt) @ A.T + 1e-6 * np.eye(len(A)); R = (A * wt) @ B; c = R / N.sum(1)[:, None] + 1e-9
        for _ in range(200): c *= R / (N @ c + 1e-9)
        if others: over = (B - A.T @ c).max(1); wt = 1 / (1 + (np.maximum(over, 0) / 12) ** 2)
    lp = np.tensordot(jp, c, (0, 0)).max(2); w = np.zeros(lp.shape); w[rows] = wt.reshape(f.shape[:2])
    lum = np.zeros(lp.shape); lum[rows] = f.max(2)
    gain = (blur(w * lp * lum, *local) + 2) / (blur(w * lp * lp, *local) + 2)
    return c, gain.clip(0, cap)[..., None]


def void(im, cut):
    """The frame without anything above the icons."""
    return im * ((np.arange(len(im)) - cut + 2.5) / 3).clip(0, 1)[:, None, None]


def relight(L, plan, shifts=(), wide=1, tall=1, **kw):
    """Replace the lettering, keeping its light. plan: [(first frame, mode, value)], where mode says what is behind the lettering:
    keep   leave the frame as it is (nothing readable in it)
    void   black
    fill   a picture: paint it over the letters and `value` pixels around them, then add the letters' light
    over   the same for bright pictures: the letters cover them instead
    sparks black with lights less than `value` pixels wide"""
    jp, en = glow(L.main, shifts, wide, tall), glow(L.en, shifts, wide, tall); out = []
    for t, im in enumerate(L.ims):
        _, mode, v = [p for p in plan if p[0] <= t][-1]
        if mode == 'keep': out.append(im); continue
        back = black = void(im, L.cut)
        if mode in ('fill', 'over'):
            hole = blur(L.jp, v) > .05; hole[L.cut:] = False; back = fill(im, hole)
        if mode == 'sparks':
            lum = Image.fromarray(im.max(2).clip(0, 255).astype(np.uint8))
            wide_ = np.asarray(lum.filter(ImageFilter.MinFilter(v)).filter(ImageFilter.MaxFilter(v)), float)
            part = ((lum - wide_ - 12) / im.max(2).clip(1)).clip(0, 1)[..., None]; back = black + (im * part) * (black.max(2) == 0)[..., None]
        c, gain = explain(im, back if mode == 'fill' else black, jp, slice(L.split, L.cut), mode != 'void', **kw); show = np.tensordot(en, c, (0, 0)) * gain
        out.append(np.maximum(back, show) if mode == 'over' else back + show)
    return out


# Effects rebuilt by hand: positions and times below were measured on the original frames.

Y, X = np.mgrid[:128, :384].astype(float)


def uncover(L, t, seen):
    """Frame t with the part `seen` (0-1 per pixel) of the English name instead of the same part of the Japanese one."""
    hole = (blur(L.jp, 2) > .03) & (seen > 0); hole[L.cut:] = False
    return np.maximum(fill(L.ims[t], hole), light(L)(L.en) * seen[..., None])


def rings(L):
    """f01 Pavel Gardens: rings of light on water spread from the middle and uncover the name."""
    out = relight(L, [(0, 'keep', 0), (28, 'over', 1.5), (34, 'void', 0)])
    for t in range(13, 28):
        r = np.interp(t, [13, 14, 16, 18, 20, 22, 24, 26, 27], [12, 25, 62, 85, 108, 140, 165, 190, 215])
        out[t] = uncover(L, t, step((r - abs(X - 192)) / 25))
    return out


def bursts(L):
    """h01 Holy Site Klaproth: sparks burst from left to right, the letters light up behind them."""
    out = relight(L, [(0, 'keep', 0), (13, 'void', 0)], local=(9, 12))
    for t in range(3, 13): out[t] = uncover(L, t, step((75 + 41 * (t - 4) - X) / 60))
    return out


def step(x): return np.clip(x, 0, 1)


def noise(cw, ch, seed, w=384, h=128, shift=0.0):
    """Smooth random picture, 0-1, with cells of cw x ch pixels; shift scrolls it up."""
    r = np.random.default_rng(seed); rows = int(h / ch) + 64; s = int(shift / ch)
    g = r.random((rows, int(w / cw) + 3)).astype(np.float32)
    g = np.roll(g, -s, 0); off = shift - s * ch
    im = Image.fromarray(g).resize((w, h), Image.BICUBIC, (0.5, .5 + off / ch, .5 + w / cw, .5 + (off + h) / ch))
    return step(np.asarray(im, float))


def warp(im, sx=1.0, sy=1.0, angle=0.0, centre=(192, 62), to=None):
    """Scale, then turn (degrees, anticlockwise) around `centre`, which moves to `to`."""
    to = to or centre; a = np.radians(angle); c, s = np.cos(a), np.sin(a)
    m = (c / sx, -s / sx, 0, s / sy, c / sy, 0)
    m = (*m[:2], centre[0] - m[0] * to[0] - m[1] * to[1], *m[3:5], centre[1] - m[3] * to[0] - m[4] * to[1])
    ch = [im] if im.ndim == 2 else np.moveaxis(im, 2, 0)
    out = [np.asarray(Image.fromarray(p.astype(np.float32)).transform((384, 128), Image.AFFINE, m, Image.BILINEAR), float) for p in ch]
    return out[0] if im.ndim == 2 else np.stack(out, 2)


def centre(m):
    """Middle of a letter's mask."""
    xs = np.nonzero(m.max(0) > .3)[0]; return (xs[0] + xs[-1]) / 2


def sample(im, x, y):
    """im at real coordinates x, y (arrays), bilinear; outside is black."""
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - x0, y - y0; out = 0
    for dy, wy in ((0, 1 - fy), (1, fy)):
        for dx, wx in ((0, 1 - fx), (1, fx)):
            yy, xx = y0 + dy, x0 + dx; ok = (yy >= 0) & (yy < 128) & (xx >= 0) & (xx < 384); w = wx * wy * ok
            out = out + im[yy.clip(0, 127), xx.clip(0, 383)] * (w if im.ndim == 2 else w[..., None])
    return out


def light(L):
    """-> function: mask -> picture with the colours and glow of the clean frame."""
    c, _ = explain(L.still, void(L.still, L.cut), glow(L.main), slice(L.split, L.cut), L.white)
    return lambda m: np.tensordot(glow(m), c, (0, 0))


def grains(mask, part, spread, seed):
    """`part` of the pixels of a mask, as dots strewn `spread` pixels (number or array) away."""
    r = np.random.default_rng(seed); ys, xs = np.nonzero(r.random(mask.shape) < mask * part)
    sp = spread[ys, xs] if np.ndim(spread) else spread
    x = np.rint(xs + r.normal(size=len(xs)) * sp).astype(int); y = np.rint(ys + r.normal(size=len(xs)) * sp).astype(int)
    ok = (x >= 0) & (x < 384) & (y >= 0) & (y < 128); out = np.zeros(mask.shape)
    np.maximum.at(out, (y[ok], x[ok]), r.uniform(.5, 1, ok.sum()))
    return out


def column_gain(L, t, narrow=1.0):
    """How bright each column of the Japanese line is in frame t; gaps take the value of their neighbours."""
    f = L.ims[t].max(2)[38:80].clip(0); s = L.still.max(2)[38:80].clip(0)
    a, b = f.sum(0), s.sum(0); g = lambda v, w: blur(np.repeat(v[None], 2, 0), w, 0)[0]
    return (g(a, narrow) + .02 * g(a, 9) + 1e-3) / (g(b, narrow) + .02 * g(b, 9) + 1e-3)


def flicker(L):
    """b10 Serp Ruins: columns switched on at random, smeared vertically; the name of the fortress flashes near the end."""
    ink = light(L); done = relight(L, [(0, 'void', 0)]); out = []
    for t, im in enumerate(L.ims):
        if t < 24:
            g = column_gain(L, t).clip(0, 1.6); s = 12 * step((13 - t) / 11) ** 1.5
            m = blur(L.en, .3, s) * (1 + s / 8) if s > .3 else L.en
            out.append(void(im, L.cut) + ink(m * g))
        elif t == 55:
            out.append(void(im, L.cut) + blur(merge(letters('Serpentina', 57, 41, 340, h=128)), 1.2, 3)[..., None] * [225, 125, 45])
        else: out.append(done[t])
    return out


def letter_by_letter(L):
    """n01 Mysterious Passage: letters shrink into place one by one, then turn away one by one."""
    ink = light(L); done = relight(L, [(0, 'void', 0)]); n = len(L.letters) - 1; out = []
    for t, im in enumerate(L.ims):
        if 13 <= t < 44: out.append(done[t]); continue
        back = void(im, L.cut) * (t < 52); back[:, :138] = 0       # no icon there, only turning Japanese letters
        for i, m in enumerate(L.letters):
            c = (centre(m), 50)
            if t < 13:
                u = (t - 9.5 * i / n) / 3                          # 1/3, 2/3, 1
                if u <= 0: continue
                u = min(1, u); k = ink(warp(m, 1.45 - .45 * u, 1.45 - .45 * u, 0, c)) * u ** 1.1
            else:
                u = (t - 43 - 10.5 * i / n) / 5
                if u >= 1: continue
                u = max(0, u); k = ink(warp(m, 1 + .7 * u, 1 + .7 * u, 110 * u, c)) * (1 - u) ** .8
                k = k * [1, 1, 1 - .5 * u]
            back = np.maximum(back, k)
        out.append(back)
    return out


def spin(L):
    """c01 Spiri Labyrinth: seven unknown signs drop in, spin and come out as letters, which spin away at the end."""
    ink = light(L); done = relight(L, [(0, 'void', 0)]); gate = step((Y - 35) / 2)[..., None]
    signs = L.ims[17] * gate * (Y < L.cut)[..., None]; ends = [0, 98, 132, 174, 214, 254, 294, 384]
    signs = [signs * ((X >= a) & (X < b))[..., None] for a, b in zip(ends, ends[1:])]; n = len(L.letters)
    middle = [74, 115, 152, 194, 236, 272, 314]
    turned = lambda p, angle, width, c, to: np.mean([warp(p, angle=angle + width * k, centre=c, to=to) for k in (-.5, -.3, -.1, .1, .3, .5)], 0)
    r = random.Random(7); leave = [r.uniform(49, 52.5) for _ in range(n)]; leave[-1] = 47; out = []
    for t, im in enumerate(L.ims):
        if t <= 20: out.append(im * gate); continue
        if 43 <= t < 47: out.append(done[t]); continue
        back = void(im, L.cut)
        for j, m in enumerate(L.letters):
            i = j * 7 // n; here = (centre(m), 57); u = (t - 20.5 - 1.1 * i) / (6.5 + .5 * i)
            if t < 43:
                if u < .55 and i != (j - 1) * 7 // n or j == 0 and u < .55:
                    v = max(0, u); k = turned(signs[i], -60 * v - 250 * v * v, 170 * v, (middle[i], 62), (middle[i], 62))
                    back = np.maximum(back, k * (1 - .45 * min(1, 2.5 * v)) * step((.55 - u) / .25))
                if u > .3:
                    w = step(1 - (u - .3) / .7); tilt = 14 * np.sin(5 * (u - 1)) * np.exp(-2.2 * (u - 1)) if u > 1 else 0
                    k = turned(ink(m), 260 * w * w - tilt, 170 * w, here, here) if u < 2.6 else ink(m)
                    back = np.maximum(back, k * step((u - .3) / .25) * (1 - .45 * w))
            else:
                v = step((t - leave[j]) / (58.8 - leave[j]))
                back = np.maximum(back, turned(ink(m), -260 * v, 200 * min(1, 2 * v), here, here) * (1 - v) ** 1.2)
        hot = (Y < L.cut)[..., None]                        # what is not white is red
        out.append(np.where(hot, 255 * (back / 255).clip(0, 1) ** [.7, 1.4, 1.6], back))
    return out


def from_both_ends(L):
    """b01 Mythical Land Serpentina: tall streaks shrink into letters, from both ends to the middle; dissolves in streaks."""
    ink = light(L); done = relight(L, [(0, 'void', 0)], tall=3); n = len(L.letters); out = []
    for t, im in enumerate(L.ims):
        if t >= 16: out.append(done[t]); continue
        back = np.zeros(im.shape)
        for i, m in enumerate(L.letters):
            u = (3 + 11.5 * min(i, n - 1 - i) / (n / 2 - 1) - t) / 4.5             # 0: in place
            if u >= 1: continue
            u = max(0, u); k = ink(blur(warp(m, 1, 1 + 1.6 * u, 0, (centre(m), 57)), .3 + u, 16 * u * u)) * (1 - u) ** .9
            back = np.maximum(back, k)
        out.append(back)
    return out


def curtain(L):
    """c10 Requiem Tower: a window opens on the name; its first and last rows hang up and down to the edges like curtains."""
    page = light(L)(L.en); icons = L.icons; out = []
    flare = lambda d: 1 + .28 * np.exp(-d / 2.2) + .1 * np.exp(-d / 6)             # d: rows from the edge of the picture
    edge = lambda d: step((d + 1.5) / 5)

    def hang(pic, y0, y1, top, bottom, part):
        """pic between rows y0 and y1, curtains to `top` and `bottom` (None: no curtain)"""
        o = pic * (step(Y - y0 + 1) * step(y1 - Y + 1))[..., None]
        for row, end, side in ((y0, top, Y < y0), (y1, bottom, Y > y1)):
            if end is None: continue
            d = Y if end == 0 else 127 - Y
            s = sample(pic, 192 + (X - 192) / flare(d), np.full(X.shape, float(row)))
            o = np.maximum(o, np.minimum(s, 240) * (side * edge(d) * part)[..., None])
        return o
    for t, im in enumerate(L.ims):
        if t < 18: out.append(hang(page, 61 - 1.25 * t, 61.5 + 1.35 * t, 0, 127, .25 + .33 * min(1, t / 3))
                              * (.55 + .45 * min(1, t / 2)))
        elif t < 50: out.append(void(im, L.cut) + page)
        else:
            d = t - 50; a = [1, .98, .94, .87, .8, .69, .59, .48, .35][d]
            o = np.maximum(hang(page, 39 + 2.2 * d, 83 - 2.5 * d, 0, 127, .4 + .025 * d), hang(icons, 86, 113 - 2.4 * d, None, 127, .5))
            out.append(o * a)
    return out


def scan(L):
    """c11 Lake Tripoca Tunnels: two bright lines part and uncover the name, then wipe it out from the middle."""
    page = light(L)(L.en); ray = np.array([50, 78, 74.]); out = []
    for t, im in enumerate(L.ims):
        if t < 23: y0, y1, a = 63.5 - 2.35 * t, 64 + 2.5 * t, step((19 - t) / 8) if t else .3
        elif t < 36: out.append(void(im, L.cut) + page); continue
        else: d = t - 36; y0, y1, a = 63 - 2.65 * d, 63.5 + 3.15 * d, step((53 - t) / 5) * step(d / 2)
        near = np.exp(-np.minimum(abs(Y - y0), abs(Y - y1)) / 3.2)                    # rows tear next to the lines
        jitter = (noise(30, 1.6, 100 + t) - .5) * 60 * near * (near > .12)
        show = sample(page, X + jitter, Y)
        inside = step(Y - y0 + 1) * step(y1 - Y + 1)
        show = show * (inside if t < 36 else 1 - inside)[..., None]
        lines = np.exp(-((Y - y0) / 1.1) ** 2) + np.exp(-((Y - y1) / 1.1) ** 2) * (y1 < L.cut)
        lines = lines * a * step((X - 8) / 60) * step((376 - X) / 60)
        out.append(np.maximum(void(im, L.cut), np.maximum(show, lines[..., None] * ray)))
    return out


def sand(L):
    """c12 Oasis Tunnels: grains settle into the name from the bottom up, and blow away at the end."""
    page = light(L)(L.en); tint = np.array([205, 195, 125.]); out = []; late = noise(5, 4, 3) * 5
    arrive = 5 + (82 - Y) * .27 + late
    for t, im in enumerate(L.ims):
        back = void(im, L.cut)
        if t < 25:
            left = np.maximum(0, arrive - t)
            fly = grains(L.en * (left > 0) * step(1.15 - left / 7), .5, .6 + left * .9, t)
            back = back + page * step(t - arrive + 1)[..., None] + blur(fly, .35)[..., None] * tint * 1.2
        elif t < 41: back = back + page
        else:
            d = t - 41; keep = step(1 - d / 4) ** 1.5; part = [.75, .62, .55, .5, .5, .5, .48, .45, .4, .34, .26, .18, .12, .08, .05, .025, .01, 0][d]
            back = back + page * (keep * step(1.6 - 1.5 * d / 4 * noise(1.5, 1.5, 50 + d)))[..., None] \
                + blur(grains(L.en, min(1, 1.5 * part), .4 + .28 * d, 200 + t), .35)[..., None] * tint * .85
        out.append(back)
    return out


def mirage(L):
    """k01 Daphne Desert: the name forms out of wavering bands, top first, and wavers away again."""
    page = light(L)(L.en); out = []
    for t, im in enumerate(L.ims):
        if 22 <= t < 41: out.append(void(im, L.cut) + page); continue
        s = t / 22 if t < 22 else (59 - t) / 18                                          # 0 gone, 1 steady
        calm = step(s * 1.9 - .15 - (Y - 40) / 110); a = (1 - calm) ** 1.3
        dx = (noise(60, 5, 11, shift=t * 1.5) - .5) * 34 * a; dy = (noise(45, 7, 12, shift=t * 1.2) - .5) * 20 * a
        seen = step((noise(34, 5, 13, shift=t * .8) - (.78 - 1.1 * calm)) * 5) * step(s * 6)
        out.append(void(im, L.cut) + blur(sample(page, X + dx, Y + dy), .3 + 1.5 * (1 - s)) * seen[..., None])
    return out


def wave(L):
    """f10 Undine Land: a string of light swings over the name and uncovers it; the name breaks into drops at the end."""
    page = light(L)(L.en); out = []; seen = np.zeros(Y.shape, bool); last = np.full(384, 77.0)
    hole = blur(L.jp, 1.5) > .05; hole[L.cut:] = False; deep = np.array([40, 100, 250.]); xs = np.arange(384.)
    for t, im in enumerate(L.ims):
        back = fill(im, hole); r, g, b = np.moveaxis(im, 2, 0); row = None
        if t >= 43: back = im * ((Y >= L.cut) | (X < 142) & (Y < 54))[..., None]              # icons and mermaid
        if t < 32:                                                                       # find the string: blue, thin
            blue = (b - .72 * r - .28 * g).clip(0) * (b > 70) * (r < 150); thin = blue - blur(blue, .2, 5); pts = []
            for x in range(6, 378, 3):
                y = int(thin[:, x].argmax())
                if thin[y, x] > 30: pts.append((x, y, thin[y, x]))
            pts = np.array(pts)
            for _ in range(12):
                if len(pts) < 14: break
                fit = np.polynomial.Polynomial.fit(pts[:, 0], pts[:, 1], 5, w=pts[:, 2] ** .5); e = abs(fit(pts[:, 0]) - pts[:, 1])
                if e.max() < 2.5: row = fit(xs); ends = pts[:, 0].min(), pts[:, 0].max(); break
                pts = pts[e < max(2, np.percentile(e, 88))]
        if row is not None:
            back = im * ~hole[..., None]                                                 # the string is drawn again below
            row = np.where(xs < ends[0], row[int(ends[0])], np.where(xs > ends[1], row[int(ends[1])], row)).clip(0, 127)
            seen |= (Y >= np.minimum(row, last) - 1) & (Y <= np.maximum(row, last) + 1); last = row
        if t >= 20: seen[:] = True
        if t < 44: back = np.maximum(back, page * blur(seen.astype(float), .6)[..., None] * (1 if t < 43 else .97))
        else:
            d = t - 44; n = noise(2.4, 2.4, 70 + d // 2); part = [1, .95, .9, .8, .7, .62, .55, .47, .4, .33, .26, .2, .13, .06, 0][d]
            white = step(1 - d / 2.5); m = blur(L.en, .3 + .25 * min(d, 4)) * step((part - n) * 5 + .5 * (part == 1))
            back = np.maximum(back, page * (white * m)[..., None] + (m * 2 * step(d / 2) * step(1.15 - d / 16))[..., None] * deep * (.6 + .6 * n[..., None]))
        if row is not None:
            force = np.percentile(pts[:, 2], 60) / 60; s = step((xs - ends[0] + 12) / 40) * step((ends[1] + 12 - xs) / 40)
            back = np.maximum(back, (np.exp(-((Y - row) / 1.15) ** 2) * s * min(1, force) * (Y < L.cut))[..., None] * [90, 150, 255])
        out.append(back)
    return out


FIRE = np.array([[0, 0, 0], [96, 34, 8], [205, 84, 14], [250, 150, 40], [255, 215, 80], [255, 250, 170]], float)


def flames(heat):
    """heat 0-1 -> picture"""
    h = step(heat) * (len(FIRE) - 1); return np.stack([np.interp(h, range(len(FIRE)), FIRE[:, c]) for c in range(3)], 2)


def rising(m, t, reach):
    """A mask drawn upwards in ragged tongues up to `reach` pixels high."""
    up = noise(3.5, 11, 21, shift=t * 5) * noise(9, 16, 22, shift=t * 4) * 2.2 * reach
    return sample(m, X, Y + up)


def burn(L):
    """i01 Mt. St. Kenopi: the name is on fire, the flames rise and leave it white; at the end it glows and cools down."""
    page = light(L)(L.en); done = relight(L, [(0, 'void', 0)]); n = len(L.letters); out = []
    start = [0.6 + abs(i - 1) * .22 for i in range(n)]
    for t, im in enumerate(L.ims):
        if t >= 28: out.append(done[t]); continue
        on = merge([m * step((t - s) / 3.5) for m, s in zip(L.letters, start)])
        size = 2.6 + 1.2 * step(t / 8); m = step(blur(on, size * .8, size) * 1.9); far = step((t - 9) / 14)
        body = rising(m, t, 6 + 15 * far) * (.62 + .55 * noise(4, 9, 23, shift=t * 5))
        gaps = step((noise(6, 10, 24, shift=t * 4.5) - (far * 1.12 - .12)) * 4)                 # the flames thin out
        heat = body * gaps * (1.02 - .3 * far); clear = step((t - 5) / 8)
        out.append(np.maximum(void(im, L.cut), np.maximum(flames(heat), (page + flames(.8 * on)) * clear)))
    return out


def breath(L):
    """i10 Salamander Village: the salamander breathes fire, which spells the name from right to left; later it burns down."""
    page = light(L)(L.en); out = []; right = step((X - 314) / 8)[..., None]
    hole = blur(L.jp, 2) > .04; hole[L.cut:] = False; hole &= X < 358
    for t, im in enumerate(L.ims):
        if t < 25 or t >= 55: out.append(im); continue
        side = im
        if 28 <= t < 51: side = fill(im, hole)
        if 32 <= t < 48: side = np.where(hole[..., None], (side[..., :1] > 128) * np.array([255, 97, 32.]), side)   # it is of one colour
        back = void(im, L.cut) * (1 - right) + side * right
        if t < 49:
            lit = 25.3 + (314 - X) / 290 * 6.3; age = t + 1 - lit
            heat = step(age * 1.2) * step(1 - (age - 4.5) / 4.5)
            m = step(blur(L.en, 3.2) * 1.8); far = step((age - 3) / 5)
            f = flames(rising(m, t, 4 + 14 * far * (age > 3)) * heat * (.72 + .4 * noise(7, 7, 31, shift=t * 4))
                       * step((noise(5, 8, 32, shift=t * 4) - far * .9 + .25) * 4))
            show = np.maximum(f, page * step((age - 3) / 1.6)[..., None])
            if t >= 47: show = np.maximum(show, flames(.75 * step(blur(L.en, 1.5 + 1.2 * (t - 47)) * 1.5)))
        else:
            d = t - 49; m = step(blur(L.en, 2.4 + .6 * d) * 2)
            show = flames(rising(m, t, 2 + 1.5 * d) * (1.2 - .06 * d) * (1.1 - .06 * d + (.1 + .2 * d) * (noise(4, 5, 33, shift=t * 4) - .6)))
            show = show * [1, 1, .9, .9, .6, .6][d]
        out.append(np.maximum(back, show * (1 - right)))
    return out


def gnome(L):
    """a10 Gnome Village: the name slides in from the right, squashing and stretching, in a trail of smoke."""
    page = light(L)(L.en); out = []
    # frame: centre x, centre y, width and height compared with the resting line
    moves = {8: (455, 60, 1.17, .75), 9: (355, 59, 1.17, .75), 10: (268, 59, 1.17, .78), 11: (169, 59, .73, 1.55),
             12: (133, 59, .62, 1.6), 13: (164, 59, .78, 1.36), 14: (179, 59.5, .9, 1.09), 15: (202, 60, 1.09, .75),
             16: (196, 60, 1.01, 1.06), 17: (192, 59.5, .96, 1.27), 18: (193, 59.5, .98, 1.15), 19: (194, 59.5, 1, 1.03)}
    last = {54: (.84, 1.09), 55: (.68, 1.2), 56: (.745, 1.1), 57: (.875, .72), 58: (1.01, .34)}
    still = void(L.still, L.cut) + page
    for t, im in enumerate(L.ims):
        if t < 8: out.append(im); continue
        if t in last: out.append(warp(still, *last[t], centre=(194, 63)) * (1 if t < 58 else .75)); continue
        if t >= 46: out.append(still); continue
        back = im.copy(); white = blur((im.min(2) > 118) * 1., 1.2) > .12                  # letters; the smoke is redder, the gnome olive
        if t >= 20: white |= blur(L.jp, 1.5) * (t >= 33) > .05; white |= blur(L.jp, 1.5) * (Y > 38) > .05
        if 27 <= t < 34: white |= blur((im.min(2) > 28) * (Y < 38) * (X > 250), 1.5) > .05    # the small line slides in, still dim
        white[L.cut:] = False; back = fill(back, white, 3)
        if t in moves:
            x, y, sx, sy = moves[t]; show = warp(page, sx, sy, centre=(194, 60), to=(x, y))
        else: show = page
        out.append(np.maximum(back, show))
    return out


def woods(L):
    """d01 Caiaphas Woods: two trees grow (kept), the name pops up before them like a jelly, all fades."""
    plate = L.ims[17]; lum = L.still.min(2); marks = step((lum - 85) / 130) * (Y >= L.cut); text = L.en; out = []
    pops = {18: (1.07, .41, .42), 19: (.88, .89, .72), 20: (.715, 1.31, 1), 21: (.81, 1.17, 1), 22: (.935, 1.03, 1), 23: (1.045, .88, 1),
            24: (1.01, .97, 1), 25: (.97, 1.08, 1)}
    quiet = (blur(L.jp + marks, 6) < .02) & (plate[..., 1] > 60); hole = blur(L.jp, 5) > .02; hole[L.cut:] = False
    core = L.jp > .95
    for t, im in enumerate(L.ims):
        if t < 18: out.append(im); continue
        if t in pops:
            sx, sy, a = pops[t]; back = plate; at = (193.5, 62); m = warp(np.maximum(text, marks), sx, sy, centre=at)
            m, bright = m * a, 255
        else:
            k = np.array([np.median(im[quiet][:, c] / plate[quiet][:, c].clip(1)) for c in range(3)])
            rest = im - plate * k; back = im.copy(); back[hole] = (plate * k + fill(rest, hole))[hole]
            m = text; bright = min(255, 1.04 * np.median(im[core].min(1)))
        back = back.clip(0) * (1 - .8 * step(blur(m, 2.6) * 1.5))[..., None]
        halo = blur(m, 3)[..., None] * (14 if t not in pops else 40) * bright / 255
        out.append(back + halo * (1 - m[..., None]) + (bright - back) * m[..., None])
    return out


def stardust(L):
    """d10 Sylph Woods: sylphs strew stars that gather into the name, which dissolves into stars again."""
    page = light(L)(L.en); out = []; tint = np.array([.62, 1, .78])
    box = np.where(Y < 35, step((X - 108) / 4) * step((268 - X) / 4), step((X - 72) / 20) * step((310 - X) / 18)) * step((L.cut - Y) / 2)
    r = np.random.default_rng(5); ys, xs = np.nonzero(r.random(L.en.shape) < L.en * .16); order = r.random(len(xs))
    dust = [(r.uniform(90, 292), r.uniform(22, 74), r.uniform(15, 34), r.uniform(.4, .9)) for _ in range(120)]

    def stars(points, size):
        o = np.zeros(Y.shape)
        for x, y, a in points:
            if 0 <= int(y) < 128 and 0 <= int(x) < 384: o[int(y), int(x)] = max(a, o[int(y), int(x)])
        return blur(o, .8)[..., None] * 255 * 3.6 * size + blur(o, 2.4)[..., None] * 255 * 9 * size * tint
    for t, im in enumerate(L.ims):
        if t < 15: out.append(im); continue
        flat = (abs(im - [125, 168, 145]).max(2) < 34) & (t < 41)                        # the sylphs' colour
        body = blur(flat * 1., 1.2) > .62; body = blur(body * 1., 2) > .3; body &= blur(flat * 1., 3) > .3
        back = im * (1 - box)[..., None]
        if t < 41:
            back = back + stars([(x, y + (t - s) * 1.1, a * step((t - s + 1) / 2) * step(1 - (t - s) / 9)) for x, y, s, a in dust
                                 if 0 <= t - s + 1 < 10], .8) * box[..., None]
        share = step((t - 14) / 5) if t < 41 else step(1.15 - step((t - 52) / 7)); solid = step((t - 25) / 8) if t < 41 else step((48.5 - t) / 2.5)
        if solid < 1:
            tw = np.random.default_rng(t)
            pts = [(x, y, a) for x, y, o, a in zip(xs, ys, order, tw.uniform(.35, 1, len(xs))) if o < share]
            size = (step((t - 13) / 6) if t < 41 else step((59.5 - t) / 7)) * (1 - solid) ** .5
            back = back + stars(pts, 1.2 * size)
        back = np.minimum(back + page * solid, 255)
        if t < 41: s = blur(body * 1., .5)[..., None]; back = back * (1 - s) + im.clip(0, 200) * s
        out.append(back)
    return out


# name: (text, clean frame, first row of the icons, effect, its arguments, differences from the usual lettering)
LARGE = {
    'A_SINDEN01__b_j01': ('Aplieste Shrine', 50, 80, relight, dict(
        plan=[(0, 'keep', 0), (9, 'over', 4), (24, 'over', 2), (53, 'void', 0)], cap=1.1)),
    'E_SINDEN02__b_g01': ('Espina Temple', 50, 79, relight, dict(
        plan=[(0, 'keep', 0), (9, 'over', 3), (24, 'over', 2), (53, 'void', 0)], cap=1.1)),
    'DOUKUTU01__b_a01': ('Klopp Caverns', 38, 86, relight, dict(
        plan=[(0, 'keep', 0), (4, 'fill', 3), (24, 'over', 3), (29, 'void', 0)], shifts=[(x, y) for x in (-9, 0, 9) for y in (-6, 6)])),
    'GOUTEI01__b_e01': ("Psyche's Mansion", 45, 86, relight, dict(plan=[(0, 'void', 0), (12, 'fill', 3), (52, 'void', 0)])),
    'MIZUUMI01__b_m01': ('Lake Tripoca', 38, 80, relight, dict(plan=[(0, 'sparks', 9), (8, 'fill', 6), (14, 'fill', 3.5), (25, 'void', 0)])),
    'SUGI01__b_l01': ('Hippolyta Hill', 35, 82, relight, dict(plan=[(0, 'keep', 0), (8, 'fill', 5), (24, 'void', 0)])),
    'HAIKYO01__b_h01': ('Holy Site Klaproth', 46, 86, bursts),
    'P_SINDEN01__b_f01': ('Pavel Gardens', 34, 85, rings),
    'SUGI02__b_c13': ('Inside the Ancient Cedar', 26, 85, relight, dict(plan=[(0, 'void', 0)], local=(16, 2.5), wide=2)),
    'SIRO07__b_b10': ('Serp Ruins', 25, 85, flicker),
    'E_SINDEN01__b_n01': ('Mysterious Passage', 38, 79, letter_by_letter, {}, dict(cy=50, split=30)),
    'MEIKYU01__b_c01': ('Spiri Labyrinth', 46, 86, spin),
    'MEIKYU05__b_c01': ('Spiri Labyrinth', 46, 86, spin),
    'SIRO01__b_b01': ('Mythical Land Serpentina', 45, 85, from_both_ends),
    'HAIKYO02__b_c10': ('Requiem Tower', 38, 85, curtain),
    'MIZUUMI02__b_c11': ('Lake Tripoca Tunnels', 26, 86, scan),
    'SABAKU02__b_c12': ('Oasis Tunnels', 28, 87, sand),
    'SABAKU01__b_k01': ('Daphne Desert', 24, 84, mirage),
    'P_SINDEN09__b_f10': ('Undine Land', 38, 94, wave, {}, dict(cy=69, split=51, white=True)),
    'KAZAN01__b_i01': ('Mt. St. Kenopi', 28, 87, burn, {}, dict(split=42)),
    'KAZAN09__b_i10': ('Salamander Village', 41, 86, breath, {}, dict(maxw=288, middle=168, white=True)),
    'DOUKUTU07__b_a10': ('Gnome Village', 46, 84, gnome, {}, dict(middle=194)),
    'MORI01__b_d01': ('Caiaphas Woods', 34, 80, woods),
    'MORI11__b_d10': ('Sylph Woods', 41, 84, stardust, {}, dict(maxw=202)),
}


# --- files ---

def make(name):
    old = raw(name)
    frames = ipu.decode(old)
    if name in SMALL: text = SMALL[name]; new = small(frames, text)
    else:
        text, clean, cut, effect, args, look = (*LARGE[name], {}, {})[:6]
        new = effect(Large(frames, text, clean, cut, **look), **args)
    new = [planes(im) for im in new]
    data, q = ipu.encode(old, new)
    os.makedirs('gfx/raw', exist_ok=True)
    with open(f'gfx/raw/{name}.mmv', 'wb') as f: f.write(data)
    print(f'{name}: {text}: {len(old)} -> {len(data)} bytes, quantiser {q}, {ipu.psnr(new, ipu.decode(data)):.1f} dB')


def raw(name):
    """The original file, from its pak."""
    p, n = name.split('__'); d = open(f'{gfx.PAKS}/{p}.pak', 'rb').read()
    return next(d[o:o + s] for m, o, s, _ in gfx.pak.entries(d) if m == n + '.mmv')


if __name__ == '__main__':
    for name in sys.argv[1:] or [*SMALL, *LARGE]: make(name)
