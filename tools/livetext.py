"""Live experiment: overwrite Japanese text in the running script object with English (PINE).
usage: livetext.py "JP text" "English|second line" ...   ('|' = line break 'R'; padded with spaces to the JP byte length)
Also applies the lead-byte patches and copies the ASCII glyphs to the 0xA0+ font slots (idempotent)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pine import Pine

LEAD_SITES = (0x14722C, 0x446FEC, 0x447504, 0x447964, 0x447CE0, 0x44E7F4, 0x44EE34,
              0x4E0E14, 0x4E104C, 0x4E271C, 0x4E35E4, 0x506B14, 0x13CD5C, 0x13E16C, 0x540004)
FONT20 = 0x993580 + 0x100


def hi(s): return bytes(c | 0x80 for c in s.encode('ascii'))


def setup(p):
    for a in LEAD_SITES:
        w = p.r32(a)
        if w & 0xFFFF == 0xE0: p.w32(a, (w & 0xFFFF0000) | 0x100)
    p.write(FONT20 + 0xA0 * 288, p.read(FONT20 + 0x20 * 288, 0x60 * 288))   # cell index = byte value


def put(p, jp, en):
    for k in range(16):
        o = 0x612A00 + k * 0x2A9C
        if not p.r32(o + 0x28): continue
        ln = p.r32(o + 0xC); txt = p.read(o + 0x2C, ln)
        old = jp.encode('cp932'); i = txt.find(old)
        if i < 0: continue
        new = b'R'.join(hi(part) for part in en.split('|'))
        assert len(new) <= len(old), (len(new), len(old))
        p.write(o + 0x2C + i, new + hi(' ') * (len(old) - len(new)))
        return True
    return False


if __name__ == '__main__':
    p = Pine(); setup(p)
    a = sys.argv[1:]
    for jp, en in zip(a[0::2], a[1::2]): print(jp, put(p, jp, en))
