"""ZWEI.VCD archive: list / extract.
Header: u32 0x100, u32 0, u32 data_base, u32 data_base, ..., @0x38 u32 ndirs, u32 ?.
Dir entry (0x30 @0x40): name[32], u32 nfiles, u32 first_entry_offset/4.
File entry (0x30): name[32], u32 size, u32 padded_size, u32 offset (relative to data_base), u32 0.
usage: vcd.py list VCD | vcd.py x VCD OUTDIR [DIR]"""
import struct, sys, os


def entries(f):
    """-> [(dir, name, size, padded, abs_offset, entry_pos)]"""
    f.seek(0); hdr = f.read(0x40)
    base = struct.unpack_from('<I', hdr, 8)[0]
    ndirs = struct.unpack_from('<I', hdr, 0x38)[0]
    out = []
    for d in range(ndirs):
        f.seek(0x40 + d * 0x30); e = f.read(0x30)
        dname = e[:32].split(b'\0')[0].decode('ascii')
        n, off4 = struct.unpack_from('<II', e, 32)
        for i in range(n):
            pos = off4 * 4 + i * 0x30
            f.seek(pos); fe = f.read(0x30)
            name = fe[:32].split(b'\0')[0].decode('ascii')
            size, padded, off, _ = struct.unpack_from('<IIII', fe, 32)
            out.append((dname, name, size, padded, base + off, pos))
    return out


if __name__ == '__main__':
    cmd, vcd = sys.argv[1], sys.argv[2]
    with open(vcd, 'rb') as f:
        es = entries(f)
        if cmd == 'list':
            for d, n, size, padded, off, _ in es:
                print(f'{off:10x} {size:9d} {padded:9d} {d}/{n}')
        elif cmd == 'x':
            only = sys.argv[4] if len(sys.argv) > 4 else None
            for d, n, size, padded, off, _ in es:
                if only and d != only: continue
                os.makedirs(os.path.join(sys.argv[3], d), exist_ok=True)
                f.seek(off)
                with open(os.path.join(sys.argv[3], d, n), 'wb') as o: o.write(f.read(size))
