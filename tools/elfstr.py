"""Japanese strings in SLPM_656.63 and what points at them.

References are found two ways:
  code: `lui rX, hi` ... `addiu rY, rX, lo` pairs in work/all.asm (linear register tracking)
  data: aligned 32-bit words in the data area whose value is a string start
A string is the NUL-terminated run at a referenced address that decodes as Shift-JIS with Japanese in it.

usage: elfstr.py scan     -> work/elf_refs.json  {addr: {"text":..., "code":[[lui_addr, addiu_addr]..], "data":[addr..]}}
       elfstr.py orphans  -> Japanese runs no reference reaches (dead text or inline struct arrays)
"""
import json, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ELF = os.path.join(ROOT, 'work/iso/SLPM_656.63')
DATA0, DATA1 = 0x560000, 0x5E1580          # where the strings live
JP = re.compile(rb'[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]')
LINE = re.compile(r'^([0-9A-F]{8})\s+(\S+)\s*(.*)$')


def off(a): return a - 0x100000 + 0x80


def cstr(elf, a):
    o = off(a); e = elf.index(b'\0', o)
    return elf[o:e]


def is_text(b):
    if not b or not JP.search(b): return False
    try: b.decode('cp932')
    except UnicodeDecodeError: return False
    return True


def code_refs():
    """-> {target: [(lui_addr, lo_addr)]} for every lui/addiu pair landing in the data area."""
    refs = {}; hi = {}
    for line in open(os.path.join(ROOT, 'work/all.asm')):
        m = LINE.match(line)
        if not m: continue
        addr, op, args = int(m.group(1), 16), m.group(2), m.group(3)
        a = [x.strip() for x in args.split(',')]
        if op == 'lui' and len(a) == 2:
            try: hi[a[0]] = (int(a[1], 16) << 16, addr)
            except ValueError: pass
        elif op == 'addiu' and len(a) == 3 and a[1] in hi:
            try: lo = int(a[2], 16)
            except ValueError: continue
            base, la = hi[a[1]]
            t = base + lo
            if DATA0 <= t < DATA1: refs.setdefault(t, []).append((la, addr))
            if a[0] != a[1] and a[0] in hi: del hi[a[0]]
        elif op in ('jr',) and a and a[0] == '$ra': hi.clear()
        elif a and a[0] in hi and op not in ('sw', 'sb', 'sh', 'sd', 'beq', 'bne', 'beqz', 'bnez', 'slt', 'sltu', 'jal', 'j',
                                               'lw', 'lb', 'lbu', 'lh', 'lhu', 'swc1', 'lwc1', 'mtc1') and op != 'lui':
            del hi[a[0]]                    # register overwritten by something else
    return refs


def scan():
    elf = open(ELF, 'rb').read()
    out = {}
    def add(t, kind, where):
        if t not in out:
            b = cstr(elf, t)
            if not is_text(b): return
            out[t] = {'text': b.decode('cp932'), 'code': [], 'data': []}
        out[t][kind].append(where)
    for t, pairs in code_refs().items():
        for p in pairs: add(t, 'code', list(p))
    # data pointers: only to addresses that start a string (previous byte is NUL)
    for a in range(DATA0, DATA1 - 3, 4):
        t = struct.unpack_from('<I', elf, off(a))[0]
        if DATA0 <= t < DATA1 and elf[off(t) - 1] == 0: add(t, 'data', a)
    return elf, out


def orphans(elf, refs):
    """Japanese NUL-terminated runs in the data area that no reference covers."""
    covered = set()
    for t, r in refs.items(): covered.update(range(t, t + len(r['text'].encode('cp932')) + 1))
    res = []
    for m in re.finditer(rb'[^\0]+', elf[off(DATA0):off(DATA1)]):
        a = DATA0 + m.start()
        if a in covered or not is_text(m.group()): continue
        res.append((a, m.group().decode('cp932')))
    return res


if __name__ == '__main__':
    elf, refs = scan()
    if sys.argv[1] == 'scan':
        json.dump({f'{a:06X}': r for a, r in sorted(refs.items())}, open(os.path.join(ROOT, 'work/elf_refs.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=0)
        n = len(refs); c = sum(1 for r in refs.values() if r['code']); d = sum(1 for r in refs.values() if r['data'])
        print(n, 'strings;', c, 'code-referenced,', d, 'data-referenced;', sum(len(r['text']) for r in refs.values()), 'chars')
        o = orphans(elf, refs); print(len(o), 'orphans,', sum(len(t) for _, t in o), 'chars')
    else:
        for a, t in orphans(elf, refs): print(f'{a:06X}\t{t!r}')
