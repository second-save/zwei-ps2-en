"""Redraw the Japanese lettering of the still pictures in English: originals (work/vcd/PAK) -> gfx/png/*.png, which
tools/build.py packs (gfx.edits).

usage: draw.py [name part ...]     all pictures, or those whose PAK__name holds one of the words
Font: fonts/MPLUSRounded1c-Bold.ttf (OFL, licence beside it); a few tiny labels use the pixel letters in BITS.
"""
import os, sys
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx

FONT = 'fonts/MPLUSRounded1c-Bold.ttf'
SS = 8                                                    # supersampling
WHITE, BLACK = (255, 255, 255, 255), (0, 0, 0, 255)
JOBS = {}


def job(*idents):
    def add(f):
        for i in idents: JOBS[i] = f
        return f
    return add


def original(ident): return gfx.load(ident)[1].image()


# ---- lettering ----

def letters(text, size, maxw=999, shear=0, bold=0, angle=0):
    """-> (coverage mask, y of the baseline in it); condensed when wider than maxw. bold = extra pixels all round."""
    f = ImageFont.truetype(FONT, round(size * SS)); pad = int(size * SS); b = round(bold * SS)
    im = Image.new('L', (int(f.getlength(text)) + 2 * pad, 3 * pad))
    ImageDraw.Draw(im).text((pad, 2 * pad), text, 255, f, 'ls', stroke_width=b)
    if shear: im = im.transform(im.size, Image.Transform.AFFINE, (1, shear, -shear * 2 * pad, 0, 1, 0), Image.Resampling.BICUBIC)
    if angle: im = im.rotate(angle, Image.Resampling.BICUBIC, center=(im.width / 2, 1.6 * pad))
    x0, _, x1, _ = im.getbbox()
    w = min(maxw, -(-(x1 - x0) // SS))
    return im.crop((x0, 0, x1, im.height)).resize((w, im.height // SS), Image.Resampling.BOX), 2 * pad / SS


BITS = {                                                  # pixel letters, rows top to bottom
    '0': '.###. ##.## ##.## ##.## ##.## ##.## ##.## .###.', '1': '.## ### .## .## .## .## .## .##',
    '2': '.###. ##.## ...## ..##. .##.. ##... ##... #####', '5': '##### ##... ##... ####. ...## ...## ##.## .###.',
    ',': '.. .. .. .. .. .. ## ## #.',
    'N': '##..# ###.# ##### ##.## ##..# ##..# ##..#', 'O': '.###. ##.## ##.## ##.## ##.## ##.## .###.',
    'M': '#...# ##.## ##### #.#.# #...# #...# #...#', 'B': '###. ##.# ##.# ###. ##.# ##.# ###.',
    'o': '.##. #..# #..# #..# #..# #..# .##.', 'P': '###. ##.# ##.# ###. ##.. ##.. ##..',
    'E': '#### ##.. ##.. ###. ##.. ##.. ####', 'K': '##.# ##.# ###. ##.. ###. ##.# ##.#', '!': '## ## ## ## ## .. ##',
    's': '#### #... #### ...# ####', 't': '### .#. .#. .#. .#.', 'q': '#### #..# #..# #..# ####', 'p': '#### #..# #### #... #...',
}


def pixels(text, gap=1):
    """The same mask from BITS; a comma sits close to its neighbours."""
    rows = [BITS[c].split() for c in text]; h = max(map(len, rows))
    xs, x = [], 0
    for i, r in enumerate(rows): xs.append(x); x += len(r[0]) + (0 if text[i] == ',' else gap)
    im = Image.new('L', (xs[-1] + len(rows[-1][0]), h))
    for x, r in zip(xs, rows):
        for j, row in enumerate(r):
            for i, c in enumerate(row):
                if c == '#': im.putpixel((x + i, j), 255)
    return im


def grow(mask, n):
    """Round-ish dilation by n pixels."""
    p = Image.new('L', (mask.width + 2 * n, mask.height + 2 * n)); p.paste(mask, (n, n))
    for i in range(n): p = p.filter(ImageFilter.MaxFilter(3)) if i % 2 == 0 else \
        ImageChops.lighter(ImageChops.lighter(ImageChops.offset(p, 1, 0), ImageChops.offset(p, -1, 0)),
                           ImageChops.lighter(ImageChops.offset(p, 0, 1), ImageChops.offset(p, 0, -1)))
    return p


def stamp(im, mask, x, y, fill, soft=0, alpha=1.0):
    """Lay a colour, or a (top, bottom, y0, y1) gradient over picture rows y0..y1, through mask at x, y."""
    if soft: mask = mask.filter(ImageFilter.GaussianBlur(soft))
    x, y = round(x), round(y); ink = Image.new('RGBA', mask.size)
    for j in range(mask.height):
        if len(fill) == 4 and isinstance(fill[0], tuple):
            t = min(1, max(0, (y + j - fill[2]) / (fill[3] - fill[2])))
            c = tuple(round(a + (b - a) * t) for a, b in zip(fill[0], fill[1])) + (255,)
        else: c = fill
        ink.paste(c, (0, j, mask.width, j + 1))
    ink.putalpha(mask.point(lambda v: round(v * alpha * c[3] / 255)))
    layer = Image.new('RGBA', im.size); layer.paste(ink, (x, y)); im.alpha_composite(layer)


def write(im, text, size, x, base, maxw, fill, align='l', edge=None, width=1, shadow=None, shear=0, bold=0, angle=0):
    """Text on baseline `base`, inside x .. x + maxw. edge = outline colour, shadow = (dx, dy, alpha, blur)."""
    mask, b = letters(text, size, maxw, shear, bold, angle)
    x += {'l': 0, 'c': (maxw - mask.width) / 2, 'r': maxw - mask.width}[align]; y = base - b
    if shadow: stamp(im, grow(mask, width) if edge else mask, x + shadow[0] - width * bool(edge), y + shadow[1] - width * bool(edge), BLACK, shadow[3], shadow[2])
    if edge: stamp(im, grow(mask, width), x - width, y - width, edge)
    stamp(im, mask, x, y, fill)


def clear(im, x0, y0, x1, y1, colour=(0, 0, 0, 0)): im.paste(colour, (x0, y0, x1, y1))


# ---- background repair ----

def dilate(m, n): return np.array(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * n + 1))) > 0


def rect(im, *boxes):
    m = np.zeros((im.height, im.width), bool)
    for x0, y0, x1, y1 in boxes: m[y0:y1, x0:x1] = True
    return m


def repair(im, hole, avoid=None, r=4, reach=45):
    """Fill the mask `hole` with patches copied from the surroundings (exemplar inpainting). avoid = pixels never copied."""
    a = np.array(im).astype(np.float32); hole = hole.copy(); bad = hole | (avoid if avoid is not None else False)
    H, W = hole.shape; n = 2 * r + 1; trust = (~hole).astype(np.float32)
    while hole.any():
        near = np.zeros_like(hole); near[1:] |= ~hole[:-1]; near[:-1] |= ~hole[1:]; near[:, 1:] |= ~hole[:, :-1]; near[:, :-1] |= ~hole[:, 1:]
        ys, xs = np.where(near & hole); P = np.pad(trust, r); win = sliding_window_view(P, (n, n))[ys, xs]
        grey = np.pad(a[..., :3].mean(2), r, 'edge'); g = sliding_window_view(grey, (n, n))[ys, xs]; known = win > 0
        mean = (g * known).sum((1, 2)) / np.maximum(1, known.sum((1, 2)))
        edge = np.sqrt((((g - mean[:, None, None]) * known) ** 2).sum((1, 2)) / np.maximum(1, known.sum((1, 2))))
        k = int(np.argmax(win.sum((1, 2)) * (8 + edge)))           # well surrounded and on a structure first
        y = min(max(ys[k], r), H - r - 1); x = min(max(xs[k], r), W - r - 1)
        for far in (reach, 2 * reach, 4 * reach):
            Y0, Y1 = max(0, y - r - far), min(H, y + r + far + 1); X0, X1 = max(0, x - r - far), min(W, x + r + far + 1)
            ok = ~sliding_window_view(bad[Y0:Y1, X0:X1], (n, n)).any((2, 3))
            if ok.any(): break
        else: raise ValueError(f'nothing to copy around {x},{y}')
        target = a[y - r:y + r + 1, x - r:x + r + 1]; seen = ~hole[y - r:y + r + 1, x - r:x + r + 1]
        src = sliding_window_view(a[Y0:Y1, X0:X1], (n, n), (0, 1))[ok]        # candidates, rgba, n, n
        cost = (((src - target.transpose(2, 0, 1)) ** 2).sum(1) * seen).sum((1, 2))
        best = src[int(np.argmin(cost))].transpose(1, 2, 0)
        target[~seen] = best[~seen]; trust[y - r:y + r + 1, x - r:x + r + 1][~seen] = win[k].mean() * .95 + .001
        hole[y - r:y + r + 1, x - r:x + r + 1] = False
    return Image.fromarray(a.round().astype(np.uint8), 'RGBA')


# ---- button help bars ----

HELP = (238, 238, 238, 255)


def label(im, x0, x1, text, centre, align='l'):
    write(im, text, 17, x0, centre + 6, x1 - x0, HELP, align, shadow=(1, 1, .55, 0))


BARS = {    # picture: (icon centre row, [(first column of the Japanese, column of the next icon or the edge, English)])
    'option1/bh.rhg#0': (20, [(69, 113, 'Move'), (138, 180, 'Select'), (202, 244, 'Delete'), (265, 305, 'Back'), (327, 368, 'OK'), (388, 440, 'Done')]),
    'option1/bh.rhg#1': (13, [(34, 88, 'Sort')]),
    'option1/bh.rhg#2': (16, [(280, 400, 'Floor')]),
    'option1/bh.rhg#4': (16, [(145, 194, 'Move'), (215, 259, 'Back')]),
    'option1/bh.rhg#5': (16, [(280, 400, 'Level')]),
    'option1/bh.rhg#6': (16, [(24, 64, 'OK')]),
    'option1/bh.rhg#7': (16, [(23, 64, 'Switch')]),
    'option1/bh.rhg#8': (12, [(24, 64, 'Use')]),
    'option1/bh.rhg#9': (13, [(26, 64, 'Change')]),
    'option1/bh.rhg#10': (16, [(26, 72, 'Select')]),
    'option1/bh.rhg#11': (16, [(20, 56, 'Swap')]),
    'option1/bh.rhg#12': (18, [(54, 112, 'Page')]),
    'option1/bh.rhg#13': (16, [(24, 64, 'Back')]),
    'trade/botan_h.rhg#0': (11, [(23, 64, 'Back')]),
    'trade/botan_h.rhg#1': (11, [(23, 64, 'OK')]),
    'trade/botan_h.rhg#2': (11, [(24, 64, 'Select')]),
    'trade/botan_h.rhg#3': (12, [(35, 88, 'Sort')]),
    'trade/botan_h.rhg#4': (12, [(22, 80, 'Move All')]),
    'trade/botan_h.rhg#5': (18, [(54, 112, 'Page')]),
    'MATI01_01/botan_h.rhg#0': (16, [(179, 240, 'OK')]),
    'MATI01_01/botan_h.rhg#1': (16, [(70, 136, 'Sort')]),
    'MATI01_01/botan_h.rhg#2': (16, [(50, 95, 'Select'), (116, 240, 'Back')]),
    'MATI01_01/botan_h.rhg#3': (21, [(41, 85, 'Select'), (106, 170, 'Move All'), (191, 320, 'Back')]),
    'BOOK_CHARA/n_bh.rhg#0': (16, [(36, 88, 'Details')]),
    'BOOK_CHARA/n_bh.rhg#1': (16, [(38, 88, 'Select')]),
    'BOOK_CHARA/n_bh.rhg#2': (16, [(30, 88, 'Close')]),
    'BOOK_CHARA/n_bh.rhg#3': (18, [(54, 112, 'Page')]),
    'BOOK_CHARA/n_bh.rhg#4': (16, [(38, 88, 'Contents')]),
}


@job(*BARS)
def bar(ident):
    im = original(ident); centre, texts = BARS[ident]
    for x0, x1, text in texts:
        clear(im, x0, 0, x1, im.height); label(im, x0 + 2, x1 - (2 if x1 == im.width else 4), text, centre)
    return im


# the same bars painted on their plate: row where the plate starts (bh.rhg#3 = the empty plate), icon centre row, texts
NAMES = (392, 410, [(175, 219, 'Move'), (243, 285, 'Select'), (307, 350, 'Delete'), (371, 411, 'Back'), (432, 474, 'OK'), (495, 535, 'Done')])
PLATES = {
    'title/o_title.rhg#0': (0, 18, [(55, 100, 'Select'), (120, 163, 'Back'), (183, 224, 'OK')]),
    'newgame/bg_boy.hik': NAMES, 'newgame/bg_girl.hik': NAMES, 'newgame/bg_pet.hik': NAMES,
    'newgame/bg_sentaku.hik': (392, 410, [(218, 261, 'Select'), (282, 326, 'Change'), (346, 387, 'Back'), (407, 450, 'OK')]),
}


@job(*PLATES)
def plate(ident):
    im = original(ident); empty = original('option1/bh.rhg#3'); dy, centre, texts = PLATES[ident]
    for x0, x1, text in texts:
        im.paste(empty.crop((90, 6, 90 + x1 - x0, 32)), (x0, dy + 6)); label(im, x0 + 2, x1 - 4, text, centre)
    return im


TAGS = {'option1/i_so-to.rhg#0': 'Heal', 'option1/i_so-to.rhg#1': 'Manual', 'option1/i_so-to.rhg#2': 'Key',
        'option1/i_so-to.rhg#3': 'Gear', 'option1/i_so-to.rhg#5': 'Name'}


@job(*TAGS)
def tag(ident):
    im = original(ident)
    if ident.endswith('#1'):                              # painted on its blue plate: spread the columns beside the text
        im = repair(im, rect(im, (3, 3, 41, 20)), r=2)
    else: clear(im, 0, 0, 48, 24)
    write(im, TAGS[ident], 16, 2, 17, 41, (246, 246, 246, 255), 'c', edge=(0, 0, 0, 110))
    return im


MENU = {'title/menyu-.rhg#0': 'Options', 'title/menyu-.rhg#1': 'Continue', 'title/menyu-.rhg#2': 'Time Attack', 'title/menyu-.rhg#3': 'New Game'}


@job(*MENU)
def menu(ident):
    im = original(ident); clear(im, 0, 0, 136, 32)
    write(im, MENU[ident], 22, 5, 23, 126, ((240, 248, 252), (145, 203, 239), 7, 22), 'c',
          edge=(23, 26, 29, 215), shadow=(1, 1, .45, 1), shear=.18, bold=.3)
    return im


# ---- logos ----

@job('title/rogo.rhg#18')
def logo(ident):
    im = original(ident); ImageDraw.Draw(im).polygon([(137, 43), (230, 43), (230, 72), (143, 72), (137, 65)], (0, 0, 0, 0))
    return im


@job('title/rogo.rhg#19')
def logo_glow(ident):
    """The blurred glow: where the kana left a blue smudge, the colours around it meet smoothly (Laplace fill)."""
    im = original(ident); a = np.array(im).astype(float); a[..., :3] *= a[..., 3:] / 255
    smooth = np.stack([np.array(Image.fromarray(a[..., c].astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), float) for c in range(4)], 2)
    x0, y0, x1, y1 = 158, 48, 244, 98; v = smooth[y0:y1, x0:x1].copy()
    for _ in range(4000): v[1:-1, 1:-1] = (v[:-2, 1:-1] + v[2:, 1:-1] + v[1:-1, :-2] + v[1:-1, 2:]) / 4
    v[..., :3] *= 255 / np.maximum(v[..., 3:], 1); out = np.array(im); out[y0:y1, x0:x1] = v.clip(0, 255).round()
    return Image.fromarray(out, 'RGBA')


def kana(im, *box):
    """The blue strokes of ツヴァイ!! in a box, with their outline."""
    a = np.array(im).astype(int)
    return dilate(rect(im, box) & (a[..., 2] > a[..., 0] + 25) & (a[..., 0] < 140), 3) & rect(im, box)


@job('title/opgamen.hik')
def opgamen(ident):
    im = original(ident); hole = kana(im, 255, 87, 339, 119) & ~rect(im, (255, 106, 259, 119))
    return repair(im, hole, avoid=rect(im, (0, 60, 260, 200), (336, 50, 640, 200), (270, 118, 400, 200)), r=3, reach=30)


def shrine(im):
    """Map prologue, "... arrived at Aplyes temple,": all after "Apl" again, in the tones each row had there."""
    mask, b = letters('ieste Shrine,', 8); add = 130 + mask.width + 2 - 165; end = im.crop((165, 72, 171, 82))
    for y in range(72, 82):
        row = sorted((im.getpixel((x, y)) for x in range(129, 163)), key=sum); ink = row[-1]
        if y in (72, 81): continue
        for x in range(129 if 73 < y < 80 else 163, 165 + add): im.putpixel((x, y), row[3 + (x * 7 + y * 5) % 7])      # mottled glow
        line = Image.new('RGBA', im.size); stamp(line, mask, 130, 79 - b, ink)
        im.alpha_composite(line.crop((0, y, im.width, y + 1)), (0, y))
    im.paste(end.crop((0, 1, 6, 9)), (165 + add, 73))
    return im


@job('mona/bg.tm2')
def mona_bg(ident): return shrine(original(ident))


@job('option1/fmap.hik')
def fmap(ident):
    im = shrine(original(ident)); hole = rect(im, (444, 317, 502, 333)) & ~rect(im, (444, 326, 447, 333))
    return repair(im, hole, avoid=rect(im, (0, 290, 446, 400), (503, 290, 640, 400), (463, 337, 560, 400)), reach=40)


# The star burst behind the shooting title, in its own pixel coordinates: red rim, peach band, orange, pale diamonds.
BURST = (
    ((209, 92, 95, 255), [(180, 60), (228, 60), (250, 30), (276.5, 56), (297, 77), (309.5, 56), (330, 20), (360, 40), (520, 190), (520, 222), (446.5, 217),
                          (446.5, 274), (388.5, 231), (363, 290), (322.5, 235), (294.5, 288), (255, 229.5), (190, 292)]),
    ((254, 177, 120, 255), [(246.5, 56), (256, 46), (265, 56), (298, 83.5), (318, 56), (335, 40), (520, 190), (520, 213.5), (440, 208.6),
                            (439.5, 263), (387, 223), (363, 272), (320.5, 226), (293, 277), (256.5, 222.5), (190, 280)]),
    ((255, 200, 133, 255), [(242, 100), (251.5, 56), (254.5, 56), (298, 90.8), (325.5, 56), (337, 56), (372, 115), (520, 190), (520, 205), (434.5, 205),
                            (434.5, 250), (385.5, 212), (361, 264), (319, 218), (293, 266), (256.7, 212.4), (190, 285)]),
    ((254, 226, 168, 255), [(328.3, 79.5), (345, 103), (330, 125), (307, 125)]),
    ((254, 226, 168, 255), [(272, 205), (314, 205), (293.5, 231)]), ((254, 226, 168, 255), [(337, 205), (373, 205), (355.7, 227)]),
)


def shooting():
    """sttitle0 and sttitle1 are the two halves of one picture."""
    im = Image.new('RGBA', (640, 448))
    for i in (0, 1): im.paste(original(f'zweishot/sttitle{i}.hik'), (320 * i, 0))
    burst = Image.new('RGBA', im.size)
    for colour, points in BURST:
        m = Image.new('L', (640 * 4, 448 * 4)); ImageDraw.Draw(m).polygon([((x + .5) * 4, (y + .5) * 4) for x, y in points], 255)
        stamp(burst, m.resize(im.size, Image.Resampling.BOX), 0, 0, colour)
    a = np.array(im).astype(int); flat = np.array([c for c, _ in BURST])[:, None, None, :3]
    lettering = (a[..., 3] > 0) & (np.abs(a[None, ..., :3] - flat).sum(3).min(0) > 28)
    hole = dilate(lettering & rect(im, (243, 70, 347, 97), (252, 213, 499, 260)), 2) & rect(im, (243, 69, 347, 97), (250, 212, 503, 262))
    im.paste(burst, (0, 0), Image.fromarray(hole.astype(np.uint8) * 255))
    write(im, 'Shooting', 52, 256, 254, 242, ((150, 232, 236), (58, 182, 204), 216, 256), 'c', edge=(28, 112, 148, 255), width=2, shear=.12, bold=1.4)
    return im


@job('zweishot/sttitle0.hik', 'zweishot/sttitle1.hik')
def sttitle(ident):
    x = 320 * (ident[-5] == '1'); return shooting().crop((x, 0, x + 320, 448))


# ---- full screens ----

@job('ending/str_end.hik')
def the_end(ident):
    im = original(ident); a = np.array(im).astype(int)[..., :3]
    pink = (np.abs(a - (243, 124, 120)).sum(2) < 24) | (np.abs(a - (254, 196, 191)).sum(2) < 24)
    hole = dilate(pink & rect(im, (98, 116, 520, 279)), 5) & rect(im, (94, 110, 524, 284))
    a = np.array(im)
    for y in range(110, 168):                                                    # above the clouds: the sky colour of that row
        a[y, hole[y]] = np.median(a[y][~hole[y] & (np.abs(a[y, :, :3].astype(int) - (75, 184, 242)).sum(1) < 70)], 0)
    hole[:168] = False; crowd = rect(im, (0, 246, 640, 480)); im = Image.fromarray(a, 'RGBA')
    im = repair(im, hole & ~crowd, avoid=crowd | hole | rect(im, (0, 0, 98, 480), (520, 0, 640, 480)), reach=60)       # sky from sky,
    im = repair(im, hole & crowd, avoid=rect(im, (0, 290, 640, 480), (540, 0, 640, 480)), reach=60)                    # heads from heads
    for text, x, w in ('The', 100, 205), ('End', 322, 192):
        mask, b = letters(text, 155, w, bold=5); y = 273 - b
        stamp(im, grow(mask, 3), x - 3, y - 3, (2, 2, 2, 255))
        stamp(im, mask, x, y, (254, 196, 191, 255))                              # light edge at the top left ...
        stamp(im, ImageChops.multiply(mask, ImageChops.offset(mask, 4, 5)), x, y, (243, 124, 120, 255))   # ... as in the original
    return im


TRACKS = ('Opening', 'Main Theme', 'Puck Village', 'Klopp Caverns', 'Water Temple', 'Mt. St. Kenopi', 'Caiaphas Woods', 'Aplieste',
          'Dark Temple', 'Boss', 'Oasis', 'Lakeside', 'The Lone Cedar', 'Ruins', 'Ancient Ruins', 'Time Attack', 'Psyche', 'Perorin',
          'Dark Passage', 'Hologram', 'Spirit Village', 'Serpentina', 'Demon Battle', 'Hand', 'Last Battle', 'Ending 1', 'Ending 2',
          'Staff Roll', 'Title', 'Game Over')


@job('title/bgmmenu.hik')
def bgm(ident):
    im = original(ident); a = np.array(im).astype(int)[..., :3]; white = a.min(2) > 205
    m = Image.fromarray(white.astype(np.uint8) * 255)
    solid = np.array(m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(7))) > 0         # cap, gloves, clouds
    area = rect(im, (34, 68, 203, 388), (228, 68, 384, 388), (418, 68, 600, 388), (294, 420, 372, 454))
    ink = white & ~solid & area & ~rect(im, (525, 134, 600, 195))              # the glove's fingers are no text
    wide, girl = dilate(ink, 2), rect(im, (400, 0, 640, 400))                    # tighter on the girl, where little can be copied
    hole = np.where(girl, dilate(ink, 1) | np.roll(dilate(ink, 1), (2, 2), (0, 1)), wide | np.roll(wide, (3, 3), (0, 1)))
    im = repair(im, hole, r=2, reach=9)
    def line(text, x, base, w): write(im, text, 20, x, base, w, WHITE, shadow=(2, 2, .6, .8))
    for i, t in enumerate(TRACKS): line(f'{i + 1}. {t}', (38, 231, 421)[i // 10], round(90 + i % 10 * 31.8), (180, 180, 190)[i // 10])
    line('Back', 310, 442, 60)
    return im


# ---- Mona Mona ----

def mona_board():
    im = original('mona/mainbmp.tm2')
    clear(im, 367, 354, 408, 380, im.getpixel((440, 365))); write(im, 'Goal', 18, 369, 373, 38, (250, 250, 250, 255))
    im = repair(im, rect(im, (382, 436, 429, 462)), avoid=rect(im, (0, 0, 379, 480), (430, 0, 640, 480), (0, 0, 640, 414), (0, 464, 640, 480)), r=3)
    write(im, 'Height', 18, 383, 456, 45, (8, 46, 36, 255), 'c', edge=(90, 48, 20, 110), bold=.3)
    for text, x, y in ('NOM', 432, 72), ('BooP', 408, 96), ('EEK!', 432, 96):
        ImageDraw.Draw(im).ellipse((x + 2, y + 1, x + 20, y + 19), WHITE); clear(im, x + 7, y, x + 15, y + 2, WHITE); clear(im, x + 5, y + 2, x + 17, y + 4, WHITE)
        m = pixels(text); stamp(im, m, x + 10 - m.width // 2, y + 7, BLACK)
    return im


MONA = {'mona/mainbmp.tm2': 0, 'mona/mainbmp1.tm2': 0, 'mona/mainbmp2.tm2': 400}      # 1 and 2 = the same sheet cut at rows 448 / 400


@job(*MONA)
def mona(ident):
    im = original(ident); top = MONA[ident]; new = mona_board()
    for b in (367, 354, 408, 380), (380, 434, 431, 464), (432, 72, 456, 96), (408, 96, 432, 120), (432, 96, 456, 120):
        y0, y1 = max(b[1], top), min(b[3], top + im.height)
        if y0 < y1: im.paste(new.crop((b[0], y0, b[2], y1)), (b[0], y0 - top))
    return im


# x0, first and last row of the Japanese, x1, English
SPEECH = [(398, 203, 227, 486, 'Climbed'), (398, 231, 254, 512, 'pretty high!'), (410, 255, 280, 495, 'Way, way'), (410, 283, 307, 512, 'up high!'),
          (375, 308, 330, 512, 'Not there yet!'), (359, 367, 391, 512, 'Almost there!'), (332, 392, 416, 512, "I'll try harder!"),
          (370, 417, 441, 481, 'I wanna see'), (370, 444, 468, 512, 'Monary...')]


@job('mona/score.tm2')
def mona_score(ident):
    im = original(ident)
    for y, w, text in (39, 340, '(Return to the Mona Mona menu)'), (97, 353, '(Continue from the current stage)'):
        clear(im, 0, y, w + 1, y + 23); write(im, text, 21, 1, y + 18, w - 2, (65, 130, 232, 255))
    clear(im, 200, 152, 238, 170); m, b = letters('HEIGHT', 20, 35)
    stamp(im, m.point(lambda v: 255 * (v > 75)), 202, 167 - b, ((72, 132, 182), (36, 70, 92), 153, 167))        # hard edges: the palette has few dim blues
    for x, y, y1, x1, text in SPEECH:
        clear(im, x, y, x1, y1 + 1)
        write(im, text, 20, x + 1, y + 18, x1 - x - 3, ((13, 146, 240), (145, 208, 245), y + 3, y + 19), shadow=(1, 1, .75, 0))
    clear(im, 189, 0, 330, 31); m, b = letters('Endless!', 32, 133); g = grow(m, 1)
    for dx, dy, c in (2, 2, (92, 66, 46, 255)), (0, 0, (190, 165, 135, 255)): stamp(im, g, 190 + dx, 24 - b + dy, c)
    stamp(im, m, 191, 25 - b, ((79, 120, 216), (205, 236, 248), 5, 21))
    return im


def stretch(im, box, rows=(), cols=()):
    """A piece of the sheet, taking only these rows and columns of it (repeated or left out)."""
    a = np.array(im.crop(box)); return Image.fromarray(a[list(rows) or slice(None)][:, list(cols) or slice(None)], 'RGBA')


@job('mona/title_00.tm2', 'mona/title_01.tm2')
def mona_title(ident):
    """TOKOTON! -> ENDLESS!, from the letters of END, EASY, NORMAL, HARD and HI-SCORE. Each piece ends with its 3 shadow rows."""
    im = original(ident); ell = (95, 198, 108, 218)
    big = [im.crop((0, 64, 22, 95)), im.crop((119, 137, 138, 162)), im.crop((41, 70, 60, 95)),
           stretch(im, ell, [*range(8), *[8] * 5, *range(8, 20)], [*range(4), 4, 4, 4, *range(5, 13)]), im.crop((122, 104, 138, 127)), im.crop((50, 103, 65, 127))]
    small = [im.crop((0, 163, 17, 187)), im.crop((164, 237, 179, 256)), im.crop((56, 225, 72, 242)), im.crop(ell).crop((0, 0, 13, 19)),
             stretch(im, (122, 104, 138, 127), [0, 1, 2, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 16, 17, 19, 20, 21, 22], [0, 1, 2, 3, 4, 6, 7, *range(9, 16)]),
             im.crop((36, 169, 49, 187))]
    for x0, y0, x1, y1, parts in (0, 129, 139, 162, big), (73, 230, 179, 256, small):
        clear(im, x0, y0, x1, y1); parts.append(parts[-1]); room = x1 - x0 - sum(p.width for p in parts); x = x0
        for i, p in enumerate(parts): im.paste(p, (x + room * i // len(parts), y1 - p.height)); x += p.width
    return im


@job('mona/title_bg.tm2')
def mona_title_bg(ident):
    """LOVERY MONAKUN -> LOVELY MONA, with the original letters, flush right like the line below."""
    im = original(ident); a = np.array(im).astype(int); full = np.array((102, 170, 222))
    ink = (np.clip((a[..., 2] - a[..., 0] - 10) / 100, 0, 1) * 255 * rect(im, (424, 33, 602, 49))).astype(np.uint8)
    wide = dilate(ink > 40, 1); hole = wide | np.roll(wide, (2, 2), (0, 1)) | np.roll(wide, (3, 3), (0, 1)); ink = Image.fromarray(ink)
    g = Image.new('L', im.size); ImageDraw.Draw(g).polygon([(330, 0), (564, 0), (564, 44), (551, 47), (534, 52), (410, 67), (330, 77)], 255)
    green = np.array(g) > 0; off = rect(im, (0, 0, 640, 33), (606, 0, 640, 480), (464, 52, 640, 75)) | hole
    for zone in (green, ~green): im = repair(im, hole & zone, avoid=off | ~zone, r=2)
    line = Image.new('L', im.size); line.paste(ink.crop((424, 32, 563, 52)), (462, 32))
    line.paste(0, (513, 32, 526, 52)); line.paste(ink.crop((425, 32, 437, 52)), (514, 32))
    stamp(im, line, 2, 2, (24, 17, 12, 255), .6, .9); stamp(im, line, 0, 0, (*full.tolist(), 255))
    return im


# ---- balloons, loading, money, sign ----

BALLOONS = {
    'boot2/fukida_p.tm2': (['Perfect', 'sync.'], ['Owww!'], ['Eeeek!'], ['My bag', 'is full.']),
    'boot2/fukida2p.tm2': (['Toss!!'], ['Munch', 'munch...'], ['Meow!'], ['My item', 'was', 'stolen!?']),
    'boot2/fukida3p.tm2': (['Hiyaaah!!'], ['Take', 'that!!'], ['Arf!'], ['Chaaarge!!']),
}
INK = (61, 36, 17, 255)


def blank(cells):
    """The picture that cells with different texts have in common."""
    return Image.fromarray(np.median(np.stack([np.array(c) for c in cells]), 0).round().astype(np.uint8), 'RGBA')


@job(*BALLOONS)
def balloon(ident):
    im = original(ident); spots = [(0, 0), (64, 0), (0, 64), (64, 64)]
    empty = blank([original(i).crop((x, y, x + 64, y + 64)) for i in BALLOONS for x, y in spots])
    clear(empty, 8, 9, 56, 46, (255, 255, 255, 224)); clear(empty, 6, 13, 57, 42, (255, 255, 255, 224))
    for (x, y), lines in zip(spots, BALLOONS[ident]):
        im.paste(empty, (x, y)); size, gap = {1: (17, 0), 2: (15, 17), 3: (13, 14)}[len(lines)]
        for i, t in enumerate(lines): write(im, t, size, x + 8, y + 33 + gap * (i - (len(lines) - 1) / 2), 47, INK, 'c')
    return im


STATES = (['Poison'], ['Curse'], ['Con-', 'fused'], ['Numb'], ['Frozen'], ['Stone'])


@job('boot2/fukida5p.tm2')
def states(ident):
    im = original(ident); cells = [(x * 32, y * 32) for y in range(3) for x in range(4)]
    empty = blank([im.crop((x, y, x + 32, y + 32)) for x, y in cells]); clear(empty, 3, 3, 28, 21, (255, 255, 255, 224))
    for n, (x, y) in enumerate(cells):                    # two frames of each word, the second tilted
        im.paste(empty, (x, y)); lines = STATES[n // 2]
        for i, t in enumerate(lines):
            write(im, t, 13 if len(lines) == 1 else 11, x + 3, y + (17 if len(lines) == 1 else 12 + 9 * i), 25, INK, 'c', angle=-5 * (n % 2))
    return im


@job('boot2/fukida7p.tm2')
def guard(ident):
    im = original(ident)
    star = [(16, 0), (20, 7), (28, 3), (26, 10), (32, 15), (26, 20), (28, 27), (20, 23), (16, 30), (12, 23), (4, 27), (6, 20), (0, 15), (6, 10), (4, 3), (12, 7)]
    for x, rim in (0, (154, 10, 0, 225)), (32, (177, 77, 9, 225)):                # the burst hides behind the kana: redrawn
        clear(im, x, 64, x + 32, 96); m = Image.new('L', (256, 256)); ImageDraw.Draw(m).polygon([(a * 8, b * 8) for a, b in star], 255)
        for shrink, c in (1, rim), (13, (246, 146, 18, 225)), (25, (247, 213, 139, 220)):
            stamp(im, m.filter(ImageFilter.MinFilter(shrink)).resize((32, 32), Image.Resampling.BOX), x, 65, c)
        write(im, 'Guard!!', 16, x + 1, 86, 30, WHITE, 'c', edge=(69, 38, 17, 255))
    return im


@job('boot2/load01.tm2')
def loading(ident):
    im = original(ident); clear(im, 0, 0, 128, 64)
    mask, b = letters('Loading', 34, 118, bold=.4); stamp(im, grow(mask, 1), 4, 45 - b - 1, WHITE, 1.2, .5); stamp(im, mask, 5, 45 - b, WHITE)
    return im


@job('boot2/item062.tm2')
def notes(ident):
    im = original(ident)
    for row, (text, ink) in enumerate((('1,000', (63, 86, 110, 255)), ('2,000', (63, 86, 110, 255)), ('5,000', (180, 119, 2, 255)), ('10,000', (199, 0, 0, 255)))):
        y = row * 32; plain = im.crop((0, y, 32, y + 32))                        # first column: the note without its value
        for x in (32, 64, 96):
            old = im.crop((x, y, x + 32, y + 32)); im.paste(plain.crop((0, 0, 32, 20)), (x, y))
            im.paste(old.crop((0, 20, 32, 32)), (x, y + 20))
            m = pixels(text); g = grow(m, 1); px = x + (31 - g.width) // 2
            stamp(im, g, px + 1, y + 4, BLACK); stamp(im, g, px, y + 3, (254, 254, 254, 255)); stamp(im, m, px + 1, y + 4, ink)
    return im


@job('A_SINDEN04/mark03.tm2')
def stop(ident):
    im = original(ident); im = repair(im, rect(im, (79, 17, 103, 25)), avoid=rect(im, (0, 0, 78, 128), (103, 0, 128, 128), (0, 0, 128, 8), (0, 33, 128, 128)), r=2, reach=16)
    stamp(im, pixels('stqp'), 82, 18, (254, 250, 232, 255))
    return im


# score book: card number: (columns of the old name, name as in script/elf.json). 48, "Path to the Dragon", stays.
CARDS = {39: (33, 97, 'Klopp Caverns'), 40: (28, 99, 'Pavel Gardens'), 41: (24, 104, 'Mt. St. Kenopi'), 42: (26, 102, 'Caiaphas Woods'),
         43: (27, 102, 'Aplieste Shrine'), 44: (6, 121, 'Espina Temple'), 45: (13, 115, "Psyche's Mansion"), 46: (3, 125, 'Spiri Labyrinth'),
         47: (3, 126, 'Mythical Land Serpentina')}


@job(*(f'BOOK_SCORE/nikki{n}.tm2' for n in CARDS))
def card(ident):
    im = original(ident); x0, x1, text = CARDS[int(ident[-6:-4])]
    a = np.array(im).astype(int); box = rect(im, (x0, 39, x1, 60))
    old = dilate((a[..., 0] - a[..., 2] > 50) & (a[..., :3].sum(2) < 400) & box, 3) & box
    im = repair(im, old, avoid=box | rect(im, (0, 0, 128, 3), (0, 92, 128, 128), (0, 0, 3, 128), (125, 0, 128, 128)), r=2)
    w = min(117, round(.74 * letters(text, 17)[0].width)); mask, b = letters(text, 17, w); x, y = (128 - w) // 2, 54 - b
    stamp(im, grow(mask, 2), x - 2, y - 2, (255, 243, 205, 255), .9); stamp(im, mask, x, y, (146, 68, 34, 255))
    return im


def main(words):
    os.makedirs('gfx/png', exist_ok=True)
    for ident, f in JOBS.items():
        name = ident.replace('/', '__').replace('#', '_')
        if words and not any(w in name for w in words): continue
        f(ident).save(f'gfx/png/{name}.png'); print(name, flush=True)


if __name__ == '__main__': main(sys.argv[1:])
