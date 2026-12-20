"""English proportional fonts for font20.fi and font18.fi: glyph cells and the advance tables.

Glyphs come from fonts/MPLUSRounded1c-Bold.ttf (SIL OFL), drawn into 24x24 4bpp cells. font20 (dialogue, most
menus) indexes single-byte cells by byte value; font18 (name entry, option and help text) has only 96 of them,
which asm/main.asm indexes by (byte & 0x7F) - 0x20. English letters are ASCII | 0x80; plain ASCII (numbers the game
prints itself) gets the same glyphs and widths. The advance is read from vwf_widths (font20 table, then font18).

usage: vwf.py preview OUT.png ["text"]
"""
import functools, os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TTF = os.path.join(ROOT, 'fonts/MPLUSRounded1c-Bold.ttf')
FONTS = {20: (15, 15), 18: (14, 14)}    # font width: (size in px, baseline row)
CELL = 24
SPACER = b'\xff'                        # blank character, 1 px wide


@functools.lru_cache(None)
def glyphs(font=20):
    """-> {ascii char: (advance, 24x24 'L' image)}"""
    size, baseline = FONTS[font]
    f = ImageFont.truetype(TTF, size)
    asc = f.getmetrics()[0]
    out = {}
    for c in range(0x20, 0x7F):
        ch = chr(c)
        adv = max(1, round(f.getlength(ch)))
        im = Image.new('L', (CELL, CELL), 0)
        l = f.getbbox(ch)[0] if ch != ' ' else 0
        x = -l if l < 0 else 0                              # keep the ink inside the cell
        ImageDraw.Draw(im).text((x, baseline - asc), ch, font=f, fill=255)
        box = im.getbbox()
        if box: adv = max(adv, box[2])                      # never clip the ink
        out[ch] = (min(adv, CELL), im)
    return out


def width(ch, font=20):
    """Advance in pixels of one character of English text (double-byte symbols are full width)."""
    return glyphs(font)[ch][0] if ch in glyphs(font) else font


def text_width(s, font=20): return sum(width(c, font) for c in s)


def table():
    """2 x 256 bytes (font20, font18), index = text byte: advance of ASCII and ASCII | 0x80, half width elsewhere."""
    out = b''
    for font in (20, 18):
        t = bytearray([font // 2] * 256)
        for ch, (adv, _) in glyphs(font).items(): t[ord(ch)] = t[ord(ch) | 0x80] = adv
        t[SPACER[0]] = 1
        t[0x20] = t[0x2D] = t[0x30]     # plain space = number padding ("%8d"), plain - = blank spacer; text uses 0xA0, 0xAD
        out += bytes(t)
    return out


def cell(im):
    """24x24 'L' image -> 288 bytes of 4bpp (low nibble = left pixel)."""
    px = [(v * 15 + 127) // 255 for v in im.getdata()]
    return bytes(px[i] | (px[i + 1] << 4) for i in range(0, CELL * CELL, 2))


def patch_font(fi, font=20):
    """font20.fi / font18.fi bytes -> the same with the English glyphs in the single-byte cells."""
    fi = bytearray(fi)
    for ch, (_, im) in glyphs(font).items():
        for i in ((ord(ch), ord(ch) | 0x80) if font == 20 else (ord(ch) - 0x20,)):
            fi[0x100 + i * 288:0x100 + (i + 1) * 288] = cell(im)
    i = SPACER[0] if font == 20 else 0x5F
    fi[0x100 + i * 288:0x100 + (i + 1) * 288] = bytes(288)
    return bytes(fi)


if __name__ == '__main__':
    text = sys.argv[3] if len(sys.argv) > 3 else "If you're late again, Sister said she'd double your homework! (LV 12) gjpqy?"
    im = Image.new('L', (text_width(text) + 8, 52), 0)
    for font, y in ((20, 2), (18, 27)):
        x = 4
        for ch in text:
            adv, g = glyphs(font)[ch]
            im.paste(g, (x, y), g); x += adv
        print(font, text_width(text, font) / len(text), 'px/char')
    im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(sys.argv[2])
