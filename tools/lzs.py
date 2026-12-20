"""Zwei!! PS2 .lzs codec (decompressor at 0x451E00 in SLPM_656.63).
u32 header: bit31 set = stored raw (low 31 bits = size); else = uncompressed size, then LZSS:
flag bytes MSB first, 1 = literal, 0 = u16 BE: ring position (>>4, absolute, 0 = end) + length-2 (low 4 bits).
4096-byte ring, write position starts at 1.
Decompressed script = chunks: u32 id, u32 len, len bytes of Shift-JIS text."""
import struct, sys


def decompress(src):
    hdr = struct.unpack_from('<I', src, 0)[0]
    if hdr & 0x80000000:
        return bytes(src[4:4 + (hdr & 0x7FFFFFFF)])
    ring = bytearray(4096); w = 1; out = bytearray(); p = 4
    while True:
        flags = src[p]; p += 1
        for bit in range(8):
            if flags & (0x80 >> bit):
                c = src[p]; p += 1
                out.append(c); ring[w] = c; w = (w + 1) & 0xFFF
            else:
                v = (src[p] << 8) | src[p + 1]; p += 2
                pos = v >> 4
                if pos == 0: return bytes(out)
                for i in range((v & 0xF) + 2):
                    c = ring[(pos + i) & 0xFFF]
                    out.append(c); ring[w] = c; w = (w + 1) & 0xFFF


def compress(data):
    """Greedy LZSS. Ring position of data[i] is (i + 1) & 0xFFF; position 0 is never referenced."""
    n = len(data); out = bytearray(struct.pack('<I', n)); i = 0
    items = []   # (is_literal, bytes)
    index = {}   # 3-byte key -> recent positions
    while i < n:
        best_len, best_pos = 0, 0
        if i + 2 <= n:
            for j in reversed(index.get(data[i:i + 3], [])[-64:]) if i + 3 <= n else []:
                if i - j > 4094: break
                ln = 0
                # overlap copies read bytes this same copy writes; the ring handles it byte by byte
                while ln < 17 and i + ln < n and data[j + ln] == data[i + ln]: ln += 1
                # never let the copy's ring source wrap through position 0 ambiguity: positions are mod 4096, fine
                if ln > best_len and ((j + 1) & 0xFFF) != 0:
                    best_len, best_pos = ln, j
                    if ln == 17: break
        if best_len >= 3:
            items.append((False, struct.pack('>H', (((best_pos + 1) & 0xFFF) << 4) | (best_len - 2))))
            step = best_len
        else:
            items.append((True, data[i:i + 1])); step = 1
        for k in range(i, i + step):
            if k + 3 <= n: index.setdefault(data[k:k + 3], []).append(k)
        i += step
    items.append((False, b'\0\0'))
    for g in range(0, len(items), 8):
        grp = items[g:g + 8]; flags = 0
        for b, (lit, _) in enumerate(grp):
            if lit: flags |= 0x80 >> b
        out.append(flags)
        for _, bs in grp: out += bs
    return bytes(out)


def chunks(raw):
    """-> [(id, text bytes)]"""
    out = []; p = 0
    while p + 8 <= len(raw):
        cid, ln = struct.unpack_from('<II', raw, p)
        out.append((cid, raw[p + 8:p + 8 + ln])); p += 8 + ln
    return out


if __name__ == '__main__':
    raw = decompress(open(sys.argv[1], 'rb').read())
    assert decompress(compress(raw)) == raw
    for cid, t in chunks(raw):
        print(f'==== chunk {cid} ({len(t)} bytes)')
        print(t.decode('cp932', 'replace'))
