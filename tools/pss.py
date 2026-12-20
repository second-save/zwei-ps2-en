"""PS2 .pss movies (MPEG-2 program stream): take the video stream out, put a same-size one back.

The new stream must be exactly as long as the old one (pictures are zero-stuffed to their old size), so every
pack, timestamp, padding and audio byte of the original stays where it is.

  pss.py demux IN.pss OUT.m2v
  pss.py compare A.pss B.pss      structure + audio must be identical; prints what differs in the video
"""
import re, sys

START = re.compile(b'\x00\x00\x01')

def packets(d):
    """(offset, stream id, payload start, end) of every pack header and packet."""
    p = 0
    while p < len(d):
        if d[p:p + 3] != b'\x00\x00\x01': raise ValueError(f'no start code at {p:#x}')
        c = d[p + 3]
        if c == 0xba: body, end = p + 14, p + 14 + (d[p + 13] & 7)
        elif c == 0xb9: body = end = p + 4
        else:
            end = p + 6 + (d[p + 4] << 8 | d[p + 5])
            body = p + 9 + d[p + 8] if c in (0xe0, 0xbd) else p + 6
        yield p, c, body, end
        p = end

def demux(d):
    return b''.join(d[a:b] for _, c, a, b in packets(d) if c == 0xe0)

def remux(d, es):
    out, i = bytearray(d), 0
    for _, c, a, b in packets(d):
        if c == 0xe0: out[a:b] = es[i:i + b - a]; i += b - a
    if i != len(es): raise ValueError(f'video is {len(es)} bytes, the container holds {i}')
    return bytes(out)

def pictures(es):
    """Split a stream into [(headers, [slice, ...], end code or b'')], one per picture; joined, they give `es` again."""
    at = [m.start() for m in START.finditer(es)] + [len(es)]
    pics, head = [], 0
    for a, b in zip(at, at[1:]):
        c = es[a + 3]
        if 1 <= c <= 0xaf:
            if head is not None: pics.append((es[head:a], [], b'')); head = None
            pics[-1][1].append(es[a:b])
        elif c == 0xb7: pics[-1] = (*pics[-1][:2], es[a:b])
        elif head is None: head = a
    return pics

def compare(a, b):
    pa, pb = list(packets(a)), list(packets(b))
    assert pa == pb, 'packet layout differs'
    for p, c, body, end in pa:
        stop = body if c == 0xe0 else end
        assert a[p:stop] == b[p:stop], f'stream {c:#x} differs at {p:#x}'
    va, vb = pictures(demux(a)), pictures(demux(b))
    assert len(va) == len(vb), 'picture count differs'
    for i, (x, y) in enumerate(zip(va, vb)):
        assert x[0] == y[0] and x[2] == y[2], f'headers of picture {i} differ'
        assert [s[3] for s in x[1]] == [s[3] for s in y[1]], f'slices of picture {i} differ'
        assert sum(map(len, x[1])) == sum(map(len, y[1])), f'size of picture {i} differs'
    changed = sum(x != y for x, y in zip(va, vb))
    stuffing = [len(y[1][-1]) - len(y[1][-1].rstrip(b'\0')) for x, y in zip(va, vb) if x != y]
    return (f'{len(pa)} packets, headers, timestamps and audio identical; {len(va)} pictures, {changed} changed, '
            f'zero stuffing {sum(stuffing)} bytes (largest {max(stuffing, default=0)})')

if __name__ == '__main__':
    d = open(sys.argv[2], 'rb').read()
    if sys.argv[1] == 'demux': open(sys.argv[3], 'wb').write(demux(d))
    elif sys.argv[1] == 'compare': print(compare(d, open(sys.argv[3], 'rb').read()))
    else: sys.exit(__doc__)
