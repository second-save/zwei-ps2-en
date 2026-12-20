"""Decode and re-encode the game's 2D images (docs/re/README.md, Graphics).

  .tm2  TIM2, one picture, 4/8 bpp + CLUT, or 16/24/32 bpp
  .rhg  UI texture bank: N pictures with their own CLUT (4/8 bpp)
  .hik  full-screen picture cut in 64x64 tiles, 8 bpp + CLUT

An image is addressed as PAK/name[#index]. Palettes are kept: an edited PNG is mapped to the nearest entries.

usage: gfx.py dump OUTDIR [ext ...]      every unique image -> PNG, with OUTDIR/index.tsv (id, size, paks holding it)
       gfx.py png PAK/name[#n] OUT.png
"""
import collections, functools, glob, hashlib, os, re, struct, sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pak

PAKS = 'work/vcd/PAK'


def unswizzle_index(i):
    """CSM1 CLUT order: entries 8-15 and 16-23 of every 32 are swapped."""
    return i & ~0x18 | (i & 8) << 1 | (i & 16) >> 1


def clut(raw, n, csm1):
    """-> [(r, g, b, a)] with PS2 alpha 0x80 = opaque."""
    pal = [struct.unpack_from('<4B', raw, i * 4) for i in range(n)]
    return [pal[unswizzle_index(i)] for i in range(n)] if csm1 and n == 256 else pal


def swizzle8(x, y, w):
    """Byte position of pixel x, y in a PSMT8 tile of width w that was stored as 32-bit pixels."""
    block = (y & ~15) * w + (x & ~15) * 2
    swap = (y + 2 >> 2 & 1) * 4
    row = ((y & ~3) >> 1) + (y & 1) & 7
    return block + row * w * 2 + (x + swap & 7) * 4 + (y >> 1 & 1) + (x >> 2 & 2)


def morton(a, b): return a & 1 | (b & 1) << 1 | (a & 2) << 1 | (b & 2) << 2 | (a & 4) << 2


def unmorton(n): return n & 1 | n >> 1 & 2 | n >> 2 & 4, n >> 1 & 1 | n >> 2 & 2


@functools.lru_cache(None)
def swizzle4(x, y, w):
    """Nibble position of pixel x, y in a PSMT4 tile of width w that was stored as 32-bit pixels (width w / 2)."""
    page = y // 128 * (w // 128) + x // 128; x %= 128; y %= 128
    block = morton(y // 16, x // 32)                          # 32x16-pixel blocks
    col, row, cx = y % 16 // 4, y % 4, x % 32
    swap = (row >> 1) ^ (col & 1)
    nib = col * 128 + (row & 1) * 16 + (row >> 1) + (cx >> 3) * 2 \
        + ((cx & 1) * 8 + (cx >> 1 & 1) * 32 + ((cx >> 2 & 1) ^ swap) * 64)
    word, rest = divmod(nib, 8)
    bx, by = unmorton(block)                                  # 8x8-pixel blocks of the 32-bit layout
    px = word % 2 + word % 16 // 4 * 2; py = word // 16 * 2 + word // 2 % 2
    cols = max(1, w // 128)
    X = page % cols * 64 + bx * 8 + px; Y = page // cols * 32 + by * 8 + py
    return (Y * (w // 2) + X) * 8 + rest


class Picture:
    """w, h, bpp, pixel offset, row stride in bytes, CLUT offset and entry count inside a file."""
    def __init__(self, data, w, h, bpp, px, stride, pal, n, csm1=True, tiles=None, side=64):
        self.data, self.w, self.h, self.bpp, self.px, self.stride = data, w, h, bpp, px, stride
        self.pal = clut(data[pal:pal + n * 4], n, csm1) if n else None
        self.tiles, self.side = tiles, side      # .hik: tile numbers, row by row; tile width = height
        if tiles is not None and bpp == 4 and not n:      # one 16-colour CLUT per tile, 0x80 bytes apart
            self.tile_pals = [clut(data[pal + t * 0x80:], 16, False) for t in range((px - pal) // 0x80)]

    def tile(self, x, y): return self.tiles[y // self.side * self.stride + x // self.side]

    def at(self, x, y):
        """-> (byte offset, high nibble?) of a pixel, or None in a .hik tile that is not stored."""
        o = self.px + y * self.stride
        if self.tiles is not None:
            t = self.tile(x, y) if len(self.tiles) > 1 else 0; s = self.side
            if t == 0xFF: return None
            if len(self.tiles) > 1: x %= s; y %= s
            o = self.px + t * s * s * self.bpp // 8
            if self.bpp == 8: return o + swizzle8(x, y, s), False
            n = swizzle4(x, y, s)
            return o + n // 2, bool(n & 1)
        return (o + x // 2, bool(x & 1)) if self.bpp == 4 else (o + x * self.bpp // 8, False)

    def image(self):
        out = Image.new('RGBA', (self.w, self.h)); px = []
        d = self.data
        for y in range(self.h):
            for x in range(self.w):
                a = self.at(x, y)
                if a is None: px.append((0, 0, 0, 0)); continue
                o, hi = a
                if self.bpp == 4:
                    pal = self.pal if self.pal else self.tile_pals[self.tile(x, y)]
                    c = pal[d[o] >> 4 if hi else d[o] & 15]
                elif self.bpp == 8: c = self.pal[d[o]]
                elif self.bpp == 16:
                    v = d[o] | d[o + 1] << 8; c = ((v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3, 128)
                elif self.bpp == 24: c = (d[o], d[o + 1], d[o + 2], 128)
                else: c = tuple(d[o:o + 4])
                px.append((c[0], c[1], c[2], min(255, c[3] * 2)))
        out.putdata(px)
        return out

    def write(self, buf, im):
        """Put an edited RGBA image into `buf` (bytearray of the whole file); unchanged pixels keep their index."""
        assert im.size == (self.w, self.h) and (self.pal or self.bpp == 4), 'same size, paletted images only'
        new, old = list(im.convert('RGBA').getdata()), list(self.image().getdata())
        pals = [[(r, g, b, min(255, a * 2)) for r, g, b, a in p] for p in ([self.pal] if self.pal else self.tile_pals)]
        near = {}
        for i, (n, o) in enumerate(zip(new, old)):
            if n == o or n[3] == 0 and o[3] == 0: continue
            x, y = i % self.w, i // self.w; a = self.at(x, y)
            assert a, f'pixel {x},{y} is in a tile the file does not store'
            t = 0 if self.pal else self.tile(x, y)
            if (t, n) not in near:                 # distance on premultiplied colour, plus alpha
                pal = pals[t]
                near[t, n] = min(range(len(pal)), key=lambda k: sum((n[c] * n[3] - pal[k][c] * pal[k][3]) ** 2 for c in range(3))
                                 + 3 * (255 * (n[3] - pal[k][3])) ** 2)
            v = near[t, n]
            if self.bpp == 4: buf[a[0]] = buf[a[0]] & 0x0F | v << 4 if a[1] else buf[a[0]] & 0xF0 | v
            else: buf[a[0]] = v


def align(x, n): return (x + n - 1) // n * n


def pictures(name, d):
    """-> [Picture]; [] for a file this module does not know."""
    if d[:4] == b'TIM2':
        o = 0x80 if d[5] else 0x10
        total, clut_size, img_size, hdr, colors, _, mips, ctype, itype, w, h = struct.unpack_from('<IIIHHBBBBHH', d, o)
        bpp = {1: 16, 2: 24, 3: 32, 4: 4, 5: 8}[itype & 0x7F]
        px = o + hdr
        if itype & 0x80:                        # swizzled: treat it as one big tile
            return [Picture(d, w, h, bpp, px, 1, px + img_size, colors, not ctype & 0x80, bytes(1), w)]
        # 8-bit CSM1 CLUTs are stored swizzled unless bit 7 of the CLUT type says otherwise
        return [Picture(d, w, h, bpp, px, w * bpp // 8, px + img_size, colors, not ctype & 0x80)]
    if d[:4] == b'RHG\0':
        n, ntex, npal = (struct.unpack_from('<I', d, o)[0] for o in (0x14, 0x1C, 0x24))
        tex = align(0x30 + n * 0x28, 16); pal = align(tex + ntex * 0x24, 16); at = align(pal + npal * 0x20, 0x80)
        px = []; pals = []
        for i in range(ntex):
            psm, w, h, _, size, stride = struct.unpack_from('<6I', d, tex + i * 0x24 + 4)
            px.append((w, h, {0x10: 4, 0x11: 8}[psm], at, stride)); at = align(at + size, 0x80)
        for i in range(npal):
            size, count = struct.unpack_from('<II', d, pal + i * 0x20 + 8)
            pals.append((at, count)); at = align(at + size, 0x80)
        out = []
        for i in range(n):
            _, t, p = struct.unpack_from('<3I', d, 0x30 + i * 0x28)
            out.append(Picture(d, *px[t], *pals[p]))
        return out
    if d[:4] == b'HIKf':
        w, h, side, psm = struct.unpack_from('<4H', d, 4)
        cols = (w + side - 1) // side; rows = (h + side - 1) // side
        px = struct.unpack_from('<I', d, 0x10)[0]
        return [Picture(d, w, h, {19: 8, 20: 4}[psm], px, cols, 0x100, 256 if psm == 19 else 0, True, d[0x1C:0x1C + cols * rows], side)]
    return []


def files(exts):
    """-> {md5: (name, bytes, [paks])} over every pak."""
    out = collections.OrderedDict()
    for f in sorted(glob.glob(f'{PAKS}/*.pak')):
        d = open(f, 'rb').read(); p = os.path.basename(f)[:-4]
        for n, o, s, _ in pak.entries(d):
            if os.path.splitext(n)[1].lower() in exts:
                b = d[o:o + s]; out.setdefault(hashlib.md5(b).hexdigest(), (n, b, []))[2].append(p)
    return out


def edits():
    """The English graphics in gfx/ -> {(file name, md5 of the original file): new bytes}.
    gfx/png/PAK__name.ext[_n].png   picture n of a file, same size as `dump` writes it
    gfx/raw/PAK__name.ext           a whole replacement file (.mmv movies)"""
    out, files_ = {}, {}
    for f in sorted(glob.glob('gfx/png/*.png')):
        m = re.fullmatch(r'(\w+?)__(.+?\.\w{3})(?:_(\d+))?\.png', os.path.basename(f))
        files_.setdefault((m[1], m[2]), []).append((int(m[3] or 0), f))
    for (p, n), pics in files_.items():
        old = load(f'{p}/{n}')[0]; buf = bytearray(old)
        for i, f in pics: pictures(n, old)[i].write(buf, Image.open(f))
        out[n, hashlib.md5(old).hexdigest()] = bytes(buf)
    for f in sorted(glob.glob('gfx/raw/*__*')):
        p, n = os.path.basename(f).split('__')
        d = open(f'{PAKS}/{p}.pak', 'rb').read()
        old = next(d[o:o + s] for m, o, s, _ in pak.entries(d) if m == n)
        out[n, hashlib.md5(old).hexdigest()] = open(f, 'rb').read()
    return out


def load(ident):
    p, n = ident.split('/'); n, _, i = n.partition('#')
    d = open(f'{PAKS}/{p}.pak', 'rb').read()
    b = next(d[o:o + s] for m, o, s, _ in pak.entries(d) if m == n)
    return b, pictures(n, b)[int(i or 0)]


if __name__ == '__main__':
    if sys.argv[1] == 'png': load(sys.argv[2])[1].image().save(sys.argv[3])
    else:
        out = sys.argv[2]; os.makedirs(out, exist_ok=True)
        exts = ['.' + e for e in sys.argv[3:]] or ['.tm2', '.rhg', '.hik']
        with open(f'{out}/index.tsv', 'w') as ix:
            for n, b, paks in files(exts).values():
                try: ps = pictures(n, b)
                except Exception as x: print(paks[0], n, 'failed:', repr(x)); continue
                for i, p in enumerate(ps):
                    ident = f'{paks[0]}/{n}' + (f'#{i}' if len(ps) > 1 else '')
                    p.image().save(f'{out}/{ident.replace("/", "__").replace("#", "_")}.png')
                    ix.write(f'{ident}\t{p.w}x{p.h}x{p.bpp}\t{",".join(paks)}\n')
