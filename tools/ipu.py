"""PS2 IPU movies (.mmv): decode with ffmpeg, encode here (ffmpeg has no encoder for them).

.mmv    0x40-byte header: 'MMVf', x, y, 0, display w, display h, ..., at 0x1C offset of the stream (0x40), at 0x20 its size
        in bytes from 'ipum' to the last end code (both 0 in a few files: the game fills them in); then the stream, zero-padded to 64.
stream  'ipum', u32 size - 8, u16 w, u16 h, u32 frames; each frame = flag byte, macroblocks, zero bits to the next byte,
        00 00 01 B0; after the last frame 00 00 01 B1.
flags   bits 0-1 DC precision, 0x40 non-linear quantiser scale, 0x20 VLC table B-15, 0x10 alternate scan, 0x80 MPEG-1 blocks
        Banners use 0x62: 10-bit DC, non-linear scale, B-15, zigzag. The encoder writes only that kind.
Macroblock = address bit '1' (not for the first), type ('1', or '01' + 5-bit quantiser), 4 Y + Cb + Cr intra blocks. No slices:
DC prediction runs through the whole frame. Quantiser matrix: the MPEG default (the ELF has no other).

usage: ipu.py test FILE.mmv ...      re-encode originals and compare
"""
import struct, subprocess, sys
import numpy as np

FLAGS = 0x62
QSCALE = [0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20, 22, 24, 28, 32, 36, 40, 44, 48, 52, 56, 64, 72, 80, 88, 96, 104, 112]
MATRIX = np.array([8, 16, 19, 22, 26, 27, 29, 34, 16, 16, 22, 24, 27, 29, 34, 37, 19, 22, 26, 27, 29, 34, 34, 38,
                   22, 22, 26, 27, 29, 34, 37, 40, 22, 26, 27, 29, 32, 35, 40, 48, 26, 27, 29, 32, 35, 40, 48, 58,
                   26, 27, 29, 34, 38, 46, 56, 69, 27, 29, 35, 38, 46, 56, 69, 83])
ZIGZAG = np.array(sorted(range(64), key=lambda i: (i // 8 + i % 8, (i // 8 if (i // 8 + i % 8) % 2 else i % 8))))
DCT = np.array([[(0.5 if k else 0.125 ** .5) * np.cos((2 * n + 1) * k * np.pi / 16) for n in range(8)] for k in range(8)])

# MPEG-2 tables B-12 / B-13: (code, bits) of the DC size
DC_Y = [(4, 3), (0, 2), (1, 2), (5, 3), (6, 3), (14, 4), (30, 5), (62, 6), (126, 7), (254, 8), (510, 9), (511, 9)]
DC_C = [(0, 2), (1, 2), (2, 2), (6, 3), (14, 4), (30, 5), (62, 6), (126, 7), (254, 8), (510, 9), (1022, 10), (1023, 10)]
# Table B-15: run -> codes of level 1, 2, ... (sign bit not included)
AC = {0: [(2, 2), (6, 3), (7, 4), (0x1C, 5), (0x1D, 5), (5, 6), (4, 6), (0x7B, 7), (0x7C, 7), (0x23, 8), (0x22, 8), (0xFA, 8),
          (0xFB, 8), (0xFE, 8), (0xFF, 8)] + [(c, 14) for c in range(0x1F, 0x0F, -1)] + [(c, 15) for c in range(0x18, 0x0F, -1)],
      1: [(2, 3), (6, 5), (0x79, 7), (0x27, 8), (0x20, 8), (0x16, 13), (0x15, 13)] + [(c, 15) for c in range(0x1F, 0x18, -1)]
         + [(c, 16) for c in range(0x13, 0x0F, -1)],
      2: [(5, 5), (7, 7), (0xFC, 8), (0x0C, 10), (0x14, 13)], 3: [(7, 5), (0x26, 8), (0x1C, 12), (0x13, 13)],
      4: [(6, 6), (0xFD, 8), (0x12, 12)], 5: [(7, 6), (4, 9), (0x12, 13)], 6: [(6, 7), (0x1E, 12), (0x14, 16)],
      7: [(4, 7), (0x15, 12)], 8: [(5, 7), (0x11, 12)], 9: [(0x78, 7), (0x11, 13)], 10: [(0x7A, 7), (0x10, 13)],
      11: [(0x21, 8), (0x1A, 16)], 12: [(0x25, 8), (0x19, 16)], 13: [(0x24, 8), (0x18, 16)], 14: [(5, 9), (0x17, 16)],
      15: [(7, 9), (0x16, 16)], 16: [(0x0D, 10), (0x15, 16)], 17: [(0x1F, 12)], 18: [(0x1A, 12)], 19: [(0x19, 12)],
      20: [(0x17, 12)], 21: [(0x16, 12)], 22: [(0x1F, 13)], 23: [(0x1E, 13)], 24: [(0x1D, 13)], 25: [(0x1C, 13)],
      26: [(0x1B, 13)], 27: [(0x1F, 16)], 28: [(0x1E, 16)], 29: [(0x1D, 16)], 30: [(0x1C, 16)], 31: [(0x1B, 16)]}
AC_CODE = np.zeros((64, 64), np.int64); AC_BITS = np.zeros((64, 64), np.int64)      # [run][level], 0 bits = escape
for _r, _codes in AC.items():
    for _l, (_c, _b) in enumerate(_codes, 1): AC_CODE[_r, _l], AC_BITS[_r, _l] = _c, _b


def stream(mmv):
    """-> (offset of the 'ipum' stream, w, h, number of frames)"""
    o = struct.unpack_from('<I', mmv, 0x1C)[0] or 0x40
    assert mmv[:4] == b'MMVf' and mmv[o:o + 4] == b'ipum', 'not an IPU movie'
    return (o, *struct.unpack_from('<HHI', mmv, o + 8))


def decode(mmv):
    """-> [(Y, Cb, Cr) uint8 arrays], 4:2:0"""
    o, w, h, n = stream(mmv)
    # ffmpeg complains about the final end code, which it takes for a frame
    raw = subprocess.run(['ffmpeg', '-v', 'fatal', '-f', 'ipu', '-i', '-', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'],
                         input=mmv[o:], capture_output=True).stdout
    s = w * h * 3 // 2
    assert len(raw) == s * n, f'{len(raw) / s} frames decoded, {n} expected'
    out = []
    for i in range(n):
        f = np.frombuffer(raw, np.uint8, s, i * s)
        out.append((f[:w * h].reshape(h, w), f[w * h:w * h * 5 // 4].reshape(h // 2, w // 2), f[w * h * 5 // 4:].reshape(h // 2, w // 2)))
    return out


def frame_sizes(mmv):
    """Bytes of each frame, end code included."""
    o = stream(mmv)[0] + 16; out = []
    while mmv[o:o + 4] != b'\0\0\1\xb1':
        e = mmv.index(b'\0\0\1\xb0', o) + 4; out.append(e - o); o = e
    return out


def encode_frame(planes, q):
    """One frame; q = quantiser code 1-31."""
    y, cb, cr = (p.astype(np.float64) for p in planes)
    h, w = y.shape
    blocks = lambda p: p.reshape(p.shape[0] // 8, 8, -1, 8).swapaxes(1, 2)      # [by][bx][8][8]
    Y = blocks(y)
    mb = np.stack([Y[::2, ::2], Y[::2, 1::2], Y[1::2, ::2], Y[1::2, 1::2], blocks(cb), blocks(cr)], 2).reshape(-1, 8, 8)
    co = (DCT @ mb @ DCT.T).reshape(-1, 64)
    ac = co * 16 / (QSCALE[q] * MATRIX)
    ac = (np.sign(ac) * np.floor(np.abs(ac) + 0.4)).clip(-2047, 2047).astype(np.int64)[:, ZIGZAG]
    ac[:, 0] = 0
    dc = np.rint(co[:, 0] / 2).astype(np.int64)
    n = len(dc); kind = np.arange(n) % 6

    # tokens: (block, position in the block, value, bits); position -2 macroblock header, -1 DC, 0.. AC, 64 end of block
    T = []
    first = np.arange(0, n, 6)
    T.append((first, np.full(len(first), -2), np.where(first, 3, 0x20 | q), np.where(first, 2, 7)))
    pred = np.empty(n, np.int64)
    for comp in (kind < 4, kind == 4, kind == 5): pred[comp] = np.r_[512, dc[comp][:-1]]
    diff = dc - pred; size = np.array([int(abs(int(d))).bit_length() for d in diff])
    tab = np.array([DC_Y, DC_C])[(kind > 3).astype(int), size]
    T.append((np.arange(n), np.full(n, -1), tab[:, 0] << size | np.where(diff < 0, diff + (1 << size) - 1, diff), tab[:, 1] + size))
    b, p = np.nonzero(ac); lv = ac[b, p]; mag = np.abs(lv)
    run = p - np.where(np.r_[-1, b[:-1]] == b, np.r_[0, p[:-1]], 0) - 1
    m = np.minimum(mag, 63); bits = AC_BITS[run, m]
    T.append((b, p, np.where(bits, AC_CODE[run, m] << 1 | (lv < 0), 1 << 18 | run << 12 | lv & 0xFFF), np.where(bits, bits + 1, 24)))
    T.append((np.arange(n), np.full(n, 64), np.full(n, 6), np.full(n, 4)))
    blk, pos, val, bits = (np.concatenate(c) for c in zip(*T))
    o = np.lexsort((pos, blk)); val, bits = val[o], bits[o]

    end = np.cumsum(bits); i = np.repeat(np.arange(len(bits)), bits)
    stream_bits = val[i] >> (end[i] - 1 - np.arange(end[-1])) & 1
    return bytes([FLAGS]) + np.packbits(stream_bits.astype(np.uint8)).tobytes() + b'\0\0\1\xb0'


def encode(mmv, frames, q0=None):
    """New .mmv with the header of `mmv`, never larger than it, no frame larger than its largest frame."""
    o, w, h, n = stream(mmv)
    assert mmv[o + 16] == FLAGS and len(frames) == n and frames[0][0].shape == (h, w)
    top = max(frame_sizes(mmv)); room = len(mmv) - o - 20
    q0 = q0 or (mmv[o + 17] & 0x3E) >> 1                  # the quantiser the original starts with
    for base in range(q0, 32):
        out = []
        for f in frames:
            q = base; b = encode_frame(f, q)
            while len(b) > top: q += 1; b = encode_frame(f, q)
            out.append(b)
        if sum(map(len, out)) <= room: break
    else: raise ValueError('does not fit')
    body = b''.join(out) + b'\0\0\1\xb1'
    head = bytearray(mmv[:o])
    if struct.unpack_from('<I', head, 0x20)[0]: struct.pack_into('<I', head, 0x20, len(body) + 16)
    new = bytes(head) + struct.pack('<4sIHHI', b'ipum', len(body) + 8, w, h, n) + body
    return new + bytes(-len(new) % 64), base


def psnr(a, b):
    """Over all planes and frames."""
    e = np.concatenate([(p.astype(float) - q).ravel() for f, g in zip(a, b) for p, q in zip(f, g)])
    return 10 * np.log10(255 ** 2 / max(np.mean(e ** 2), 1e-9))


if __name__ == '__main__':
    for path in sys.argv[2:]:
        old = open(path, 'rb').read(); fr = decode(old)
        new, q = encode(old, fr); p = psnr(fr, decode(new))
        print(f'{path}: {len(old)} -> {len(new)} bytes, quantiser {q}, {p:.1f} dB')
        assert p > 38 and len(new) <= len(old)
