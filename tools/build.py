"""Build build/zwei_en.iso from rom/zwei.iso.

The ISO is copied (APFS clone) and patched in place:
- SLPM_656.63: lead-byte patches + asm/main.asm (armips) + a new segment (code, relocated strings); the grown
  ELF is written after the last file and its directory record repointed.
- ZWEI.VCD paks: a rebuilt pak that still fits its padded slot is written in place, a bigger one is appended
  to the VCD (the last file on the disc) and its table entry repointed.

usage: build.py [--no-iso]     (--no-iso stops after the ELF and paks, for tools/check.py)
"""
import hashlib, json, glob, os, struct, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, 'tools')
import lzs, pak, vcd, script, vwf, elfstr, gfx

ROM, OUT = 'rom/zwei.iso', 'build/zwei_en.iso'
ELF_NAME = b'SLPM_656.63;1'
VCD_NAME = b'ZWEI.VCD;1'
SECTOR = 2048

# New ELF segment: placed where the heap used to start (end of bss); crt0's SetupHeap is moved up in asm/main.asm.
SEG_ADDR, SEG_SIZE, SEG_FILE = 0x1B78480, 0x40000, 0x4E1800
SYMBOLS = '.\'-!0123456789?&,:;()/*+"#$%=<>@~ '
NAME_PAGES = ((0x57DC40, 'abcdefghijklmnopqrstuvwxyz' + SYMBOLS),     # (code table, cells): was hiragana, katakana
              (0x57DEC0, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' + SYMBOLS))
SEG_CODE = 0x4000                          # first part of the segment: code from asm/main.asm; strings follow

# `slti x, c, 0xE0` in every inline "is this a Shift-JIS lead byte" test: 0xE0 -> 0x100, so that 0xA0-0xFF
# are all single-byte characters. (0x44CD18, the SJIS->JIS converter, keeps its own test.)
LEAD_SITES = (0x14722C, 0x446FEC, 0x447504, 0x447964, 0x447CE0, 0x44E7F4, 0x44EE34, 0x4E0E14, 0x4E104C, 0x4E271C,
              0x4E35E4, 0x506B14, 0x13CD5C, 0x13E16C, 0x540004)


def check_rom():
    """SHA-1 of the dump against rom.sha1; the result is cached on (size, mtime)."""
    want = open('rom.sha1').read().split()[0]
    st = os.stat(ROM); key = f'{want} {st.st_size} {int(st.st_mtime)}'
    if os.path.exists('work/rom.ok') and open('work/rom.ok').read() == key: return
    h = hashlib.sha1()
    with open(ROM, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 24), b''): h.update(blk)
    if h.hexdigest() != want: raise SystemExit(f'{ROM}: sha1 {h.hexdigest()} is not the dump in rom.sha1')
    open('work/rom.ok', 'w').write(key)


def off(addr): return addr - 0x100000 + 0x80


def marker(entries):
    """ZWEI_MARKER=1: every dialogue segment shows its id (and keeps its codes) instead of its translation."""
    if os.environ.get('ZWEI_MARKER'):
        for e in entries:
            if 'w' not in e:
                e['en'] = f'[{e["id"]}] ' + ''.join(c for c in script.CODE.findall(e['jp']) if c[:2] != '{L') + ' The quick brown fox.'
    return entries


def build_elf():
    elf = bytearray(open('work/iso/SLPM_656.63', 'rb').read())
    for a in LEAD_SITES:
        o = off(a)
        assert elf[o:o + 2] == b'\xe0\x00' and elf[o + 3] & 0xFC == 0x28, hex(a)   # slti rt, rs, 0xe0
        elf[o:o + 2] = b'\x00\x01'
    elf += bytes(SEG_FILE - len(elf)) + bytes(SEG_SIZE)
    ph = 52 + 32                                                             # second program header (empty PT_LOAD)
    assert struct.unpack_from('<IIIIII', elf, ph)[:3] == (1, 0x4E1600, SEG_ADDR)
    struct.pack_into('<IIIIIIII', elf, ph, 1, SEG_FILE, SEG_ADDR, SEG_ADDR, SEG_SIZE, SEG_SIZE, 7, 0x10)
    # translated strings: in place when they fit, else into the segment after the code area
    problems = []
    entries = marker(json.load(open('script/elf.json', encoding='utf-8')))
    speakers = json.load(open('script/speakers.json', encoding='utf-8'))
    strings = elfstr.build_strings(entries, speakers, problems)
    # name entry: 6 rows of 10 cells per page. The code table gets letter | 0x80; on screen a row is two 5-cell
    # strings, stored per row as page 0 left, page 0 right, page 1 left, page 1 right, 0x12 bytes each
    for page, (table, cells) in enumerate(NAME_PAGES):
        assert len(cells) == 60
        elf[off(table):off(table) + 0x80] = b''.join(bytes([ord(c) | 0x80, 0]) for c in cells).ljust(0x80, b'\0')
        for half in range(12):
            s = b'L01'
            for c in cells[half * 5:half * 5 + 5]:
                c = '_' if c == ' ' else c
                lead = (18 - vwf.width(c, 18)) // 2        # centred in an 18-px cell, 27 px from cell to cell
                s += vwf.SPACER * lead + bytes([ord(c) | 0x80]) + vwf.SPACER * (27 - lead - vwf.width(c, 18))
            strings[0x5C0272 + (half // 2 * 4 + page * 2 + half % 2) * 0x12] = s
    used = elfstr.insert(elf, strings, SEG_ADDR, SEG_FILE, SEG_ADDR + SEG_CODE, SEG_SIZE, problems)
    for p in problems: print('elf:', p)
    if problems: raise SystemExit(f'{len(problems)} ELF string problems')
    print(f'ELF strings: {len(strings)} changed, {used} of {SEG_SIZE - SEG_CODE} segment bytes used')
    open('build/SLPM_656.63', 'wb').write(elf)
    open('build/vwf_widths.bin', 'wb').write(vwf.table())
    en = {e['id']: e['en'] for e in entries}                                 # element table 0x562CC0, 8 bytes per name
    sets = [([1, 2, 3, 4, 5, 6], 'Elements '), ([8, 9, 10, 11, 12, 13], 'Ailments ')]
    with open('build/elem_sets.bin', 'wb') as f:                              # read by elem_cat in asm/main.asm
        for ids, short in sets:
            full = elfstr.plain_encode(''.join(en[f'elf/{0x562CC0 + i * 8:06X}'] + ' ' for i in ids))
            assert len(full) < 44, full
            f.write(struct.pack('<I44s16s', len(full), full, elfstr.plain_encode(short)))
    r = subprocess.run(['tools/armips/build/armips', 'asm/main.asm', '-sym', 'build/main.sym',
                        '-equ', 'SEG_ADDR', str(SEG_ADDR), '-equ', 'SEG_SIZE', str(SEG_SIZE), '-equ', 'SEG_FILE', str(SEG_FILE),
                        '-equ', 'SEG_CODE', str(SEG_CODE)],
                       capture_output=True, text=True)
    if r.returncode: raise SystemExit('armips failed:\n' + r.stdout + r.stderr)
    return open('build/SLPM_656.63', 'rb').read()


def build_text():
    """-> ({name.lzs: bytes}, problems)"""
    speakers = json.load(open('script/speakers.json', encoding='utf-8'))
    out = {}; problems = []
    for f in sorted(glob.glob('script/*.json')):
        name = os.path.basename(f)[:-5]
        if name in ('speakers', 'elf'): continue
        entries = marker(json.load(open(f, encoding='utf-8')))
        if not any(e.get('en') for e in entries) and not any(speakers.values()): continue
        raw = script.build_file(name, entries, speakers, problems)
        out[name + '.lzs'] = lzs.compress(raw)
    return out, problems


def build_paks(orig):
    """orig(name) -> original pak bytes. -> {(VCD folder, file name): new bytes}"""
    out = {}
    text, problems = build_text()
    for p in problems: print('script:', p)
    if problems: raise SystemExit(f'{len(problems)} script problems')
    edits = gfx.edits()
    for path in sorted(glob.glob('work/vcd/PAK/*.pak')):     # the same picture often sits in several paks, once under another name
        name = os.path.basename(path); d = orig(name); new = {}
        if name == 'TEXT.pak': new = text
        for n, o, s, _ in pak.entries(d):
            blob = d[o:o + s]; b = edits.get(hashlib.md5(blob).hexdigest())
            if b: pass
            elif n.endswith('.ags'): b = elfstr.rename_ags(blob)
            elif name in ('FONT.pak', 'boot1.pak', '_boot1.pak') and n == 'font20.fi': b = vwf.patch_font(blob)
            elif name in ('boot1.pak', '_boot1.pak') and n == 'font18.fi': b = vwf.patch_font(blob, 18)   # FONT.pak's is an older layout
            if b and b != blob: new[n] = b
        if new: out['PAK', name] = pak.build(d, new)
    for f in glob.glob('build/pss/*.pss'): out['PSS', os.path.basename(f)] = open(f, 'rb').read()
    return out


def dir_record(f, name):
    """-> file offset of the root directory record for `name`."""
    f.seek(16 * SECTOR + 156); root = f.read(34)
    lba, size = struct.unpack_from('<I', root, 2)[0], struct.unpack_from('<I', root, 10)[0]
    f.seek(lba * SECTOR); d = f.read(size)
    p = d.find(name)
    assert p >= 33 and d[p - 1] == len(name), name
    return lba * SECTOR + p - 33


def set_record(f, rec, lba=None, size=None):
    if lba is not None: f.seek(rec + 2); f.write(struct.pack('<I', lba) + struct.pack('>I', lba))
    if size is not None: f.seek(rec + 10); f.write(struct.pack('<I', size) + struct.pack('>I', size))


def build_iso(elf, paks):
    if os.path.exists(OUT): os.remove(OUT)
    subprocess.run(['cp', '-c', os.path.realpath(ROM), OUT], check=True)     # APFS clone: no 1.3 GB copy
    os.chmod(OUT, 0o644)
    with open(OUT, 'r+b') as f:
        vrec = dir_record(f, VCD_NAME)
        f.seek(vrec + 2); vlba = struct.unpack('<I', f.read(4))[0]
        f.seek(vrec + 10); vsize = struct.unpack('<I', f.read(4))[0]
        base = vlba * SECTOR

        class Sub:                                                           # the VCD as a file object for vcd.entries
            def seek(self, p): f.seek(base + p)
            def read(self, n): return f.read(n)
        es = {(d, n): (size, padded, o, pos) for d, n, size, padded, o, pos in vcd.entries(Sub())}
        f.seek(base + 8); data_base = struct.unpack('<I', f.read(4))[0]
        for key, blob in paks.items():
            size, padded, o, pos = es[key]
            if len(blob) <= padded:
                f.seek(base + o); f.write(blob + bytes(padded - len(blob)))
                f.seek(base + pos + 32); f.write(struct.pack('<I', len(blob)))
            else:
                vsize += -vsize % SECTOR
                npad = len(blob) + -len(blob) % SECTOR
                f.seek(base + vsize); f.write(blob + bytes(npad - len(blob)))
                f.seek(base + pos + 32); f.write(struct.pack('<III', len(blob), npad, vsize - data_base))
                vsize += npad
        set_record(f, vrec, size=vsize)
        elba = vlba + (vsize + SECTOR - 1) // SECTOR
        f.seek(elba * SECTOR); f.write(elf + bytes(-len(elf) % SECTOR))
        set_record(f, dir_record(f, ELF_NAME), lba=elba, size=len(elf))
        total = elba + (len(elf) + SECTOR - 1) // SECTOR + 4
        f.truncate(total * SECTOR)
        f.seek(16 * SECTOR + 80); f.write(struct.pack('<I', total) + struct.pack('>I', total))


def main():
    os.makedirs('build', exist_ok=True)
    check_rom()
    elf = build_elf()
    paks = build_paks(lambda n: open(f'work/vcd/PAK/{n}', 'rb').read())
    if '--no-iso' in sys.argv: return
    build_iso(elf, paks)
    print(OUT, os.path.getsize(OUT), 'bytes;', len(paks), 'archive files replaced')


if __name__ == '__main__':
    main()
