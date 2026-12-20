"""English staff roll: work/pss/str.pss + docs/staff-roll.tsv -> build/pss/str.pss

  credits.py            build (a few minutes, needs ffmpeg), then check the result against the original
  credits.py test N..   only draw these frames: build/pss/test.png, original left, English right

The movie is intra-only with 28 independent slices per picture. Slices whose pixels do not change are copied bit for
bit, the others are re-encoded with the original's parameters, each picture within its original size (see pss.py).
The other nine movies have no Japanese text.
"""
import csv, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import pss

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = f'{ROOT}/work/pss/str.pss', f'{ROOT}/build/pss/str.pss'
FONT = f'{ROOT}/fonts/MPLUSRounded1c-Bold.ttf'
W, H, FRAME = 640, 448, 640 * 448 * 3 // 2

# Measured on the original. Strip row = screen row + SPEED * (frame - ORIGIN).
SPEED, ORIGIN, ROLL = 1.8792, 300, range(307, 4198)
CENTRE, LEFT = 454, 312                 # text centre; the vignette ends left of LEFT
FADE = np.interp(np.arange(H), [23, 47, 396, 417], [0, 1, 1, 0])
LOGO, KANA = range(52, 262), (slice(197, 210), slice(427, 473))     # small kana over the ZWEI logo
DROP = [-172, -79, 13, 8, 4, 0, -4, -3, -1, 0]      # height of a falling letter, frame by frame
OWARI, OWARI_END = (4458, 4473, 4488), 4751         # first frame of each kana; black from OWARI_END
BOXES = ((88, 232), (256, 396), (422, 530))         # columns of the three kana
SS = 4                                  # oversampling of the drawn text

QUANT = ('2', '3', '4', '5', '6', '7', '8', '10', '13', '18', '28')
ENCODE = ('-c:v mpeg2video -g 1 -bf 0 -dc 10 -intra_vlc 1 -non_linear_quant 1 -qmin 1 -qmax 28 -trellis 1 -mbd rd '
          '-threads 1 -intra_matrix ' + ','.join(['8'] + ['32'] * 63)).split()

def decode(m2v, first=0, count=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', m2v, *(['-frames:v', str(first + count)] if count else []),
           '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-']
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        n = 0
        while len(b := p.stdout.read(FRAME)) == FRAME:
            if n >= first: yield n, np.frombuffer(b, np.uint8)
            n += 1

def planes(f):
    return f[:W * H].reshape(H, W), f[W * H:W * H * 5 // 4].reshape(H // 2, W // 2), f[W * H * 5 // 4:].reshape(H // 2, W // 2)

def rgb(f):
    y, u, v = (p.astype(np.float32) for p in planes(f))
    u, v = (p.repeat(2, 0).repeat(2, 1) - 128 for p in (u, v))
    y = 1.164 * (y - 16)
    return np.clip(np.stack([y + 1.596 * v, y - .392 * u - .813 * v, y + 2.017 * u], 2), 0, 255)

def yuv(c, offset=True):
    """BT.601, video range. Premultiplied colours get their offsets scaled by alpha later (offset=False)."""
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    o = (16, 128, 128) if offset else (0, 0, 0)
    return (.257 * r + .504 * g + .098 * b + o[0], -.148 * r - .291 * g + .439 * b + o[1], .439 * r - .368 * g - .071 * b + o[2])

def blend(pl, col, a, dim=1.0):
    """Draw premultiplied RGB `col` with alpha `a` (H x W) on three float planes; dim = fade to black."""
    y, u, v = yuv(col * dim, False)
    half = lambda p: (p[::2, ::2] + p[1::2, ::2] + p[::2, 1::2] + p[1::2, 1::2]) / 4
    ha = half(a)
    pl[0][:] = pl[0] * (1 - a) + y + 16 * a
    pl[1][:] = pl[1] * (1 - ha) + half(u) + 128 * ha
    pl[2][:] = pl[2] * (1 - ha) + half(v) + 128 * ha

def items():
    with open(f'{ROOT}/docs/staff-roll.tsv', encoding='utf-8') as f:
        rows = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
    for r in rows: r['y'] = int(r['y'])
    return rows

def original_strip(m2v, height):
    """The Japanese roll as one picture (from x = 270), averaged from the frames where it passes above the vignette."""
    s, n = np.zeros((height, W - 270, 3), np.float32), np.zeros((height, 1, 1), np.float32)
    for t, f in decode(m2v, ROLL[0], len(ROLL)):
        o = SPEED * (t - ORIGIN); r = round(o)
        if abs(o - r) < .15: s[r + 50:r + 142] += rgb(f)[50:142, 270:]; n[r + 50:r + 142] += 1
    return np.where(n > 0, s / np.maximum(n, 1), 247)      # rows no frame covers are blank paper

def gradient(strip):
    """Text colour per strip row: median of the saturated pixels, between the rows that have enough of them."""
    ys, cs = [], []
    for y, row in enumerate(strip):
        row = row[CENTRE - 270 - 25:]       # right of the icons
        sat = row.max(1) - row.min(1)
        if (sat > 110).sum() >= 8: ys.append(y); cs.append(np.median(row[sat > max(110, sat.max() - 25)], 0))
    return np.stack([np.interp(np.arange(len(strip)), ys, np.array(cs)[:, k]) for k in range(3)], 1)

def icon(strip, y):
    """The animal head at the left end of a heading: (pixels, alpha)."""
    part = strip[y - 3:y + 25]
    ink = ((247 - part.min(2)) > 45).any(0); x0 = int(np.argmax(ink)); x1 = x0 + 12
    while ink[x1:x1 + 2].any(): x1 += 1
    assert x1 - x0 < 30, f'no gap after the icon at {y}'
    part = part[:, x0 - 2:x1 + 1]
    return part, np.clip((247 - part.min(2) - 8) / 16, 0, 1)

def english_strip(strip):
    """Premultiplied RGB and alpha of the English roll, SS times higher than the screen."""
    h = len(strip)
    fill, edge = Image.new('L', (W * SS, h * SS)), Image.new('L', (W * SS, h * SS))
    df, de = ImageDraw.Draw(fill), ImageDraw.Draw(edge)
    icons = []
    for it in items():
        text, y, name = it['english'], it['y'], it['kind'] == 'name'
        head = icon(strip, y) if it['kind'] == 'heading' else None
        pad = head[0].shape[1] + 3 if head else 0
        boxes = text.startswith('■'); text = text.strip('■ '); side = 28 if boxes else 0
        size = 22 if name else 23
        while True:
            font = ImageFont.truetype(FONT, size * SS); w = font.getlength(text) / SS + pad + 2 * side
            if w <= (306 if boxes else 264): break      # the titles may reach over the vignette, as in the original
            size -= .5
        x, base = CENTRE - w / 2, y + 20
        for d, s in ((de, 2 * SS), (df, 0)):
            grow = s / SS
            d.text(((x + pad + side) * SS, base * SS), text, 255, font, 'ls', stroke_width=s + 1)
            if not name:    # underline, 3 px with its outline
                d.rounded_rectangle([(x - 7 - grow) * SS, (y + 29 - grow) * SS, (x + w + 7 + grow) * SS, (y + 32 + grow) * SS], 2 * SS, 255)
            for bx in (x, x + w - 20) if boxes else ():
                d.rounded_rectangle([(bx - grow) * SS, (y + 3 - grow) * SS, (bx + 20 + grow) * SS, (y + 22 + grow) * SS], 2 * SS, 255)
        if head: icons.append((round(x), y - 3, head))
    shrink = lambda im: np.asarray(im.resize((W, h * SS), Image.BOX), np.float32)[..., None] / 255
    f, e = shrink(fill), shrink(edge)
    a = np.maximum(e, f)
    col = gradient(strip).repeat(SS, 0)[:, None] * f + 88 * (a - f)
    for x, y, (px, al) in icons:
        ys, xs = slice(y * SS, (y + px.shape[0]) * SS), slice(x, x + px.shape[1])
        al = al.repeat(SS, 0)[..., None]
        col[ys, xs] = px.repeat(SS, 0) * al; a[ys, xs] = al
    return col, a[..., 0]

def letters():
    """'The End' in the style of the kana: [(x, y, premultiplied RGB, alpha)] for each letter at rest."""
    out, x = [], 48.0
    font = ImageFont.truetype(FONT, 150 * SS)
    for ch, tilt, dy in zip('The End', (6, -3, 4, 0, 3, -4, 3), (0, 4, -2, 0, 2, -3, 2)):
        adv = font.getlength(ch) / SS * (.62 if ch == ' ' else .9)
        if ch != ' ':
            im = Image.new('L', (150 * SS, 190 * SS))
            ImageDraw.Draw(im).text((75 * SS, 150 * SS), ch, 255, font, 'ms', stroke_width=2 * SS)
            im = im.rotate(tilt, Image.BICUBIC, center=(75 * SS, 100 * SS))
            edge = im.filter(ImageFilter.MaxFilter(4 * SS + 1))
            light = ImageChops.subtract(im, ImageChops.offset(im, 5 * SS, 6 * SS))   # lit from the top left
            m, e, l = (np.asarray(i.resize((150, 190), Image.BOX), np.float32)[..., None] / 255 for i in (im, edge, light))
            col = m * np.array([240, 120, 118.]) + l * np.array([15, 65, 55.])
            out.append((round(x + adv / 2 - 75), 82 + dy, col, np.maximum(e, m)[..., 0]))
        x += adv
    return out

def drop(t, start):
    return None if t < start else DROP[min(t - start, len(DROP) - 1)]

class Painter:
    def __init__(self, m2v):
        last = round(SPEED * (ROLL[-1] - ORIGIN)) + H + 1
        strip = original_strip(m2v, last)
        self.col, self.a = english_strip(strip)
        # rows of the strip that hold Japanese text, with a margin for the compression noise around it
        ink = ((247 - strip.min(2)) > 12)
        self.rows = np.convolve(ink.any(1), np.ones(13), 'same') > 0
        self.over = np.asarray(Image.fromarray(ink[:, :LEFT - 270]).filter(ImageFilter.MaxFilter(9)))
        sky = np.array([f for _, f in decode(m2v, 4436, 18)])
        self.plate = [p.astype(np.float32) for p in planes(np.median(sky, 0))]
        rest = next(decode(m2v, 4530, 1))[1]
        diff = np.abs(rgb(rest) - rgb(np.median(sky, 0))).max(2) > 40
        diff[246:] &= np.abs(rgb(rest)[246:] - [240, 120, 118]).max(2) < 45     # the crowd moves, the letters are salmon
        diff[262:] = False
        self.kana = []
        for a, b in BOXES:
            m = np.zeros((H, W), bool); m[90:, a:b] = diff[90:, a:b]
            self.kana.append(np.asarray(Image.fromarray(m).filter(ImageFilter.MaxFilter(13))))
        self.letters = letters()

    def __call__(self, t, f):
        """English version of frame t, or None where nothing changes."""
        if t in LOGO:
            f = f.copy(); (ys, xs), pl = KANA, planes(f)
            half = slice(ys.start // 2, (ys.stop + 1) // 2), slice(xs.start // 2 + 1, xs.stop // 2)
            for p, box in zip(pl, (KANA, half, half)): p[box] = np.median(p[p.shape[0] // 4:, p.shape[1] * 19 // 20:])
            return f
        if t in ROLL: return self.roll(t, f)
        if OWARI[0] <= t < OWARI_END: return self.end(t, f)

    def roll(self, t, f):
        pl = [p.astype(np.float32) for p in planes(f)]
        at = SPEED * (t - ORIGIN)
        rows = np.round(np.arange(H) + at).astype(int)
        clear = self.rows[rows] & (FADE > 0) ; clear[16:24] |= self.rows[rows][16:24]; clear[417:424] |= self.rows[rows][417:424]
        text = self.over[rows] & clear[:, None]
        over = np.flatnonzero(text.any(1))
        for p, s in zip(pl, (1, 2, 2)):     # long lines reach over the soft edge of the vignette: bridge them
            for run in np.split(over, np.flatnonzero(np.diff(over) > 1) + 1) if len(over) else ():
                a, b = max(run[0] // s - 1, 0), min(run[-1] // s + 1, H // s - 1); k = np.linspace(0, 1, b - a + 1)[:, None]
                part = p[a:b + 1, 270 // s:LEFT // s]
                m = text[a * s:(b + 1) * s].reshape(b - a + 1, s, -1, s).any((1, 3))
                part[m] = (part[0] * (1 - k) + part[-1] * k)[m]
            c = clear if s == 1 else clear[::2] | clear[1::2]
            p[np.flatnonzero(c), LEFT // s:] = np.median(p[:, 330 // s:])
        fine = round(at * SS)
        a = self.a[fine:fine + H * SS].reshape(H, SS, W).mean(1) * FADE[:, None]
        c = self.col[fine:fine + H * SS].reshape(H, SS, W, 3).mean(1) * FADE[:, None, None]
        blend(pl, c, a)
        return self.pack(pl)

    def end(self, t, f):
        pl = [p.astype(np.float32) for p in planes(f)]
        dim = float(np.clip((pl[0][20:80, 100:500].mean() - 16) / (self.plate[0][20:80, 100:500].mean() - 16), 0, 1))
        mask = np.zeros((H, W), bool)
        for m, start in zip(self.kana, OWARI):
            if (dy := drop(t, start)) is not None: mask |= np.roll(m, dy, 0) if dy >= 0 else np.pad(m[-dy:], ((0, -dy), (0, 0)))
        half = mask.reshape(H // 2, 2, W // 2, 2).any((1, 3))
        for p, q, m, o in zip(pl, self.plate, (mask, half, half), (16, 128, 128)): p[m] = o + (q[m] - o) * dim
        for i, (x, y, c, al) in enumerate(self.letters):
            dy = drop(t, OWARI[0] + 6 * i)
            if dy is None: continue
            col, a = np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32)
            y += dy; cut = max(0, -y)
            if cut >= len(c): continue
            col[y + cut:y + len(c), x:x + 150] = c[cut:]; a[y + cut:y + len(c), x:x + 150] = al[cut:]
            blend(pl, col, a, dim)
        return self.pack(pl)

    @staticmethod
    def pack(pl):
        return np.concatenate([np.clip(np.round(p), 0, 255).astype(np.uint8).ravel() for p in pl])

def encode(frames):
    """The frames at every quantiser of QUANT: [[slices of picture 0, ...], ...]"""
    with tempfile.TemporaryDirectory() as d:
        cmd = f'ffmpeg -v error -f rawvideo -pix_fmt yuv420p -s {W}x{H} -r 30 -i -'.split()
        for q in QUANT: cmd += [*ENCODE, '-q:v', q, '-f', 'mpeg2video', f'{d}/{q}']
        subprocess.run(cmd, input=b''.join(f.tobytes() for f in frames), check=True)
        return [pss.pictures(open(f'{d}/{q}', 'rb').read()) for q in QUANT]

def choose(old, new, changed):
    """Slices for one picture: the old one where nothing changed, else the finest quantiser that still fits."""
    room = sum(map(len, old))
    for q in range(len(QUANT)):
        pick = [n if c else o for o, n, c in zip(old, new[q], changed)]
        if sum(map(len, pick)) <= room: break
    else: raise ValueError('picture does not fit at the coarsest quantiser')
    left = room - sum(map(len, pick))
    for i in np.flatnonzero(changed) if q else ():      # spend what is left on single slices
        gain = len(new[q - 1][i]) - len(pick[i])
        if gain <= left: pick[i] = new[q - 1][i]; left -= gain
    pick[-1] += bytes(left)
    return pick, int(QUANT[q])

def build(m2v, data):
    paint, pics = Painter(m2v), pss.pictures(pss.demux(data))
    todo, quants = [], []
    def flush():
        enc = encode([g for _, _, g in todo])
        for k, (t, f, g) in enumerate(todo):
            changed = np.zeros(H // 16, bool)
            for a, b in zip(planes(f), planes(g)): changed |= (a != b).reshape(H // 16, -1).any(1)
            head, old, end = pics[t]
            assert enc[0][k][0][-9:] == head[-9:], 'the encoder wrote other picture parameters than the original has'
            pick, q = choose(old, [e[k][1] for e in enc], changed)
            pics[t] = head, pick, end; quants.append(q)
        print(f'frame {todo[-1][0]}: quantiser {min(quants)}-{max(quants)}, mean {np.mean(quants):.1f}', flush=True)
        todo.clear()
    for t, f in decode(m2v):
        g = paint(t, f)
        if g is not None and (g != f).any(): todo.append((t, f, g))
        if len(todo) == 200: flush()
    if todo: flush()
    return pss.remux(data, b''.join(h + b''.join(s) + e for h, s, e in pics))

def main():
    data = open(SRC, 'rb').read()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        m2v = f'{d}/str.m2v'; open(m2v, 'wb').write(pss.demux(data))
        if sys.argv[1:2] == ['test']:
            want, paint = [int(n) for n in sys.argv[2:]], Painter(m2v)
            sheet = Image.new('RGB', (W * 2, H * len(want)))
            for t, f in decode(m2v, min(want), max(want) - min(want) + 1):
                if t in want:
                    g = paint(t, f); g = f if g is None else g
                    for x, p in enumerate((f, g)): sheet.paste(Image.fromarray(rgb(p).astype(np.uint8)), (x * W, want.index(t) * H))
            sheet.save(f'{ROOT}/build/pss/test.png'); return
        new = build(m2v, data)
    print(pss.compare(data, new))
    open(OUT, 'wb').write(new)
    p = subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', OUT, '-map', '0:v', '-f', 'framehash', '-'], capture_output=True, text=True)
    frames = sum(not l.startswith('#') for l in p.stdout.splitlines())
    if p.returncode or p.stderr or frames != len(pss.pictures(pss.demux(data))): sys.exit(f'bad decode: {frames} frames\n{p.stderr}')
    print(f'{OUT}: {len(new)} bytes, {frames} frames decode without errors')

if __name__ == '__main__': main()
