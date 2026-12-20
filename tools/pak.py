"""Zwei!! PS2 .pak: list / extract.
u32 count, 12 pad; entries 0x1C: name[16], u32 offset, u32 size, u32 extra.
usage: pak.py list PAK | pak.py x PAK OUTDIR"""
import struct, sys, os


def entries(data):
    n = struct.unpack_from('<I', data, 0)[0]
    out = []
    for i in range(n):
        p = 0x10 + i * 0x1C
        name = data[p:p + 16].split(b'\0')[0].decode('ascii')
        off, size, extra = struct.unpack_from('<III', data, p + 16)
        out.append((name, off, size, extra))
    return out


if __name__ == '__main__':
    data = open(sys.argv[2], 'rb').read()
    for name, off, size, extra in entries(data):
        if sys.argv[1] == 'list':
            print(f'{off:8x} {size:8d} {extra:8x} {name}')
        else:
            os.makedirs(sys.argv[3], exist_ok=True)
            open(os.path.join(sys.argv[3], name), 'wb').write(data[off:off + size])
