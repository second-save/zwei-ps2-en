"""English proportional font for font20.fi: glyph cells and the advance table.

Glyphs come from fonts/MPLUSRounded1c-Bold.ttf (SIL OFL) at 15 px, drawn into the 24x24 4bpp cells
0xA0-0xFE (byte = ASCII | 0x80). The game draws a single-byte glyph from x=0 of its cell with the width
our hook reads from the table (asm/main.asm, vwf_widths).

usage: vwf.py preview OUT.png ["text"]
"""
import functools, os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTF = os.path.join(ROOT, 'fonts/MPLUSRounded1c-Bold.ttf')
SIZE, BASELINE = 15, 15          # px; baseline row inside the 20-px line (kanji occupy rows 0-17)
CELL = 24
FULL = 20                        # advance of a double-byte character


@functools.lru_cache(None)
def glyphs():
    """-> {ascii char: (advance, 24x24 'L' image)}"""
    f = ImageFont.truetype(TTF, SIZE)
    asc = f.getmetrics()[0]
    out = {}
    for c in range(0x20, 0x7F):
        ch = chr(c)
        adv = max(1, round(f.getlength(ch)))
        im = Image.new('L', (CELL, CELL), 0)
        l = f.getbbox(ch)[0] if ch != ' ' else 0
        x = -l if l < 0 else 0                              # keep the ink inside the cell
        ImageDraw.Draw(im).text((x, BASELINE - asc), ch, font=f, fill=255)
        box = im.getbbox()
        if box: adv = max(adv, box[2])                      # never clip the ink
        out[ch] = (min(adv, CELL), im)
    return out


def width(ch):
    """Advance in pixels of one character of English text (double-byte symbols are full width)."""
    return glyphs()[ch][0] if ch in glyphs() else FULL


def text_width(s): return sum(width(c) for c in s)


def table():
    """256 bytes, index = text byte: advance for 0xA0-0xFE, 10 (half width) elsewhere."""
    t = bytearray([FULL // 2] * 256)
    for ch, (adv, _) in glyphs().items(): t[ord(ch) | 0x80] = adv
    return bytes(t)


def cell(im):
    """24x24 'L' image -> 288 bytes of 4bpp (low nibble = left pixel)."""
    px = [(v * 15 + 127) // 255 for v in im.getdata()]
    return bytes(px[i] | (px[i + 1] << 4) for i in range(0, CELL * CELL, 2))


def patch_font(fi):
    """font20.fi bytes -> the same with the English glyphs in cells 0xA0-0xFE."""
    fi = bytearray(fi)
    for ch, (_, im) in glyphs().items():
        o = 0x100 + (ord(ch) | 0x80) * 288
        fi[o:o + 288] = cell(im)
    return bytes(fi)


if __name__ == '__main__':
    text = sys.argv[3] if len(sys.argv) > 3 else "If you're late again, Sister said she'd double your homework! (LV 12) gjpqy?"
    im = Image.new('L', (text_width(text) + 8, 28), 0); x = 4
    for ch in text:
        adv, g = glyphs()[ch]
        im.paste(g, (x, 4), g); x += adv
    im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(sys.argv[2])
    print(text_width(text) / len(text), 'px/char')
