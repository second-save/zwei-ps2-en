"""Render a .fi font (0x100 header, 24x24 4bpp cells, low nibble = left pixel) to a PNG sheet. usage: fontsheet.py FI OUT.png [first] [count]"""
import sys
from PIL import Image
d = open(sys.argv[1], 'rb').read()
first = int(sys.argv[3]) if len(sys.argv) > 3 else 0
n = (len(d) - 0x100) // 288
cnt = min(int(sys.argv[4]) if len(sys.argv) > 4 else n, n - first)
cols = 32
im = Image.new('L', (cols * 25, ((cnt + cols - 1) // cols) * 25), 64)
for g in range(cnt):
    base = 0x100 + (first + g) * 288
    for y in range(24):
        for x in range(24):
            b = d[base + y * 12 + x // 2]
            v = (b >> 4) if x & 1 else (b & 15)
            im.putpixel(((g % cols) * 25 + x, (g // cols) * 25 + y), v * 17)
im.save(sys.argv[2])
print(n, 'glyphs')
