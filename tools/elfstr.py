"""Japanese strings in SLPM_656.63: find them and their references, extract to script/elf.json, re-insert.

References are found two ways:
  code: `lui rX, hi` ... `addiu rY, rX, lo` pairs in work/all.asm (linear register tracking)
  data: aligned 32-bit words in the data area whose value is a string start
A string is the NUL-terminated run at a referenced address that decodes as Shift-JIS with Japanese in it.

Kinds: "script" strings are fed to the script interpreter (newline = `R`, see tools/script.py);
"plain" strings are drawn directly (newline = \\n, `L01` colour prefix, printf formats).

Insertion: a translation that fits its original slot is written in place. A longer one moves to the new
ELF segment and its references are repointed (lui + addiu, or the data word). When the `lui` is shared
with other code the string must stay in the same 64K page: it goes into a slot freed by a string that moved.

usage: elfstr.py scan      -> work/elf_refs.json
       elfstr.py extract   -> script/elf.json (keeps existing "en")
       elfstr.py orphans   -> Japanese runs no reference reaches (dead text or inline struct arrays)
"""
import json, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
ELF = os.path.join(ROOT, 'work/iso/SLPM_656.63')
REFS = os.path.join(ROOT, 'work/elf_refs.json')
OUT = os.path.join(ROOT, 'script/elf.json')
DATA0, DATA1 = 0x560000, 0x5E1580          # where the strings live
JP = re.compile(rb'[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]')
LINE = re.compile(r'^([0-9A-F]{8})\s+(\S+)\s*(.*)$')
# instructions whose first operand is not a destination register
NO_DEST = {'sw', 'sb', 'sh', 'sd', 'swc1', 'sdc1', 'swl', 'swr', 'sdl', 'sdr', 'sq', 'beq', 'bne', 'beqz', 'bnez', 'blez', 'bgtz',
           'bltz', 'bgez', 'beql', 'bnel', 'beqzl', 'bnezl', 'mtc1', 'jr', 'j', 'jal', 'mult', 'multu', 'div', 'divu', 'mthi', 'mtlo',
           'nop', 'syscall', 'break', 'b'}
CALLER_SAVED = {'$at', '$v0', '$v1', '$a0', '$a1', '$a2', '$a3', '$t0', '$t1', '$t2', '$t3', '$t4', '$t5', '$t6', '$t7', '$t8', '$t9'}
SCRIPTY = re.compile(r'N ?L\d\d|K ?X\d\d|V\d\d|PP|PO|EE|[^\x00-\x7f] ?R ?[^\x00-\x7f]| R |R$|B\d\d|T\d\d|S\d\d|n\d\d')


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
    """-> (refs {target: [(lui_addr, lo_addr)]}, users {lui_addr: set(instruction addrs using its value)})"""
    refs = {}; users = {}; hi = {}; clear_after = None
    for line in open(os.path.join(ROOT, 'work/all.asm')):
        m = LINE.match(line)
        if not m: continue
        addr, op, args = int(m.group(1), 16), m.group(2), m.group(3)
        a = [x.strip() for x in args.split(',')]
        # any use of a register that holds a lui value
        for x in a[(0 if op in NO_DEST else 1):]:
            r = re.search(r'\$\w+', x)
            if r and r.group() in hi and not (op == 'lui'): users.setdefault(hi[r.group()][1], set()).add(addr)
        if op == 'lui' and len(a) == 2:
            try: hi[a[0]] = (int(a[1], 16) << 16, addr)
            except ValueError: hi.pop(a[0], None)
        elif op == 'addiu' and len(a) == 3 and a[1] in hi:
            base, la = hi[a[1]]
            try: t = base + int(a[2], 16)
            except ValueError: t = None
            if t is not None and DATA0 <= t < DATA1: refs.setdefault(t, []).append((la, addr))
            hi.pop(a[0], None)              # the destination now holds a full address (or something else), not a lui value
        elif op not in NO_DEST and a and a[0] in hi:
            del hi[a[0]]                    # register overwritten
        if clear_after == addr - 4:         # the call's delay slot has run: caller-saved registers are gone
            for r in CALLER_SAVED: hi.pop(r, None)
        if op in ('jal', 'jalr'): clear_after = addr
        if op == 'jr': hi.clear()
    return refs, users


def classify(texts):
    """[(addr, text)] in address order -> {addr: 'script' | 'plain'} (undecided strings follow their neighbours)."""
    kind = {}
    for a, t in texts:
        if '\n' in t: kind[a] = 'plain'
        elif SCRIPTY.search(t): kind[a] = 'script'
        elif '%' in t: kind[a] = 'plain'
    addrs = [a for a, _ in texts]
    for i, a in enumerate(addrs):
        if a in kind: continue
        votes = [kind[b] for b in addrs[max(0, i - 6):i + 7] if b in kind and abs(b - a) < 0x400]
        kind[a] = 'script' if votes.count('script') > votes.count('plain') else 'plain'
    return kind


# not translated: name-entry character tables and on-screen rows (written by tools/build.py), the other kana tables
# around them, the font18 remap table, and three pieces of binary data
ASM = {0x57DC40, 0x57DCC0, 0x57DEC0, 0x57DF40, 0x57DD40, 0x57DDC0, 0x57DE40, 0x57E0C0,
       0x580CC0, 0x592F80, 0x593010, 0x5BDC00} | set(range(0x5C0272, 0x5C0422, 0x12))


# tables the code reads by position (base, cell size, cells): the English must fit its cell and never moves
TABLES = [(0x562C50, 0x14, 4), (0x562CC0, 8, 7), (0x562D00, 8, 8), (0x5635C0, 8, 7), (0x5832B0, 0x14, 4), (0x583EB0, 0x20, 7),
          (0x5840A0, 0x20, 5), (0x584140, 0x10, 2), (0x584160, 0x20, 8), (0x584260, 0x20, 8), (0x5843A0, 0x20, 5),
          (0x590130, 8, 4), (0x590250, 0x10, 4), (0x5C0265, 0xD, 1)]
CELLS = {base + i * size: size for base, size, n in TABLES for i in range(n)}


def scan():
    elf = open(ELF, 'rb').read()
    out = {a: {'text': cstr(elf, a).decode('cp932'), 'code': [], 'data': []} for a in CELLS}
    refs, users = code_refs()

    def add(t, kind, where):
        if t not in out:
            b = cstr(elf, t)
            if not is_text(b): return
            out[t] = {'text': b.decode('cp932'), 'code': [], 'data': []}
        out[t][kind].append(where)
    for t, pairs in refs.items():
        for lui, lo in pairs: add(t, 'code', [lui, lo, len(users.get(lui, ())) <= 1])   # last = lui used by this addiu only
    for a in range(DATA0, DATA1 - 3, 4):
        t = struct.unpack_from('<I', elf, off(a))[0]
        if DATA0 <= t < DATA1 and elf[off(t) - 1] == 0: add(t, 'data', a)
    kinds = classify([(a, out[a]['text']) for a in sorted(out)])
    names = ags_names()
    for a in out:
        out[a]['kind'] = 'plain' if a in CELLS else kinds[a]
        # a UI object name the code looks up in an .ags layout: translating it would break the lookup
        if out[a]['text'].encode('cp932') in names: out[a]['kind'] = 'key'
        elif a in ASM: out[a]['kind'] = 'asm'
        elif garbage(out[a]['text']): out[a]['kind'] = 'junk'
    return elf, out


def garbage(t):
    """Binary data that happens to decode: control or private-use characters, half-width kana, or a
    2-3 character mix of ASCII and kanji with no kana."""
    if re.search(r'[\x00-\x08\x0b-\x1f\ue000-\uf8ff\uff61-\uff9f]', t): return True
    return len(t) <= 3 and re.search(r'[\x21-\x7e]', t) and not re.search(r'[\u3040-\u30ff]', t)


def ags_names():
    """Every Japanese object name in the .ags UI layouts of the disc."""
    import glob, pak
    names = set()
    for f in glob.glob(os.path.join(ROOT, 'work/vcd/PAK/*.pak')):
        d = open(f, 'rb').read()
        for n, o, s, _ in pak.entries(d):
            if n.lower().endswith('.ags'):
                for i in range(struct.unpack_from('<I', d, o + 0x24)[0]):
                    m = d[o + 0x100 + i * 0xB0:o + 0x180 + i * 0xB0].split(b'\0')[0]
                    if JP.search(m): names.add(m)
    return names


def load_refs():
    return {int(k, 16): v for k, v in json.load(open(REFS, encoding='utf-8')).items()}


def orphans(elf, refs):
    covered = set()
    for t, r in refs.items(): covered.update(range(t, t + len(r['text'].encode('cp932')) + 1))
    res = []
    for m in re.finditer(rb'[^\0]+', elf[off(DATA0):off(DATA1)]):
        a = DATA0 + m.start()
        if a in covered or not is_text(m.group()): continue
        res.append((a, m.group().decode('cp932')))
    return res


# ---- plain-string markup: {L01} colour codes; everything else is literal text -------------------
PLAIN_CODE = re.compile(r'(L\d\d|%[-0-9.]*[sdcxu]|\n|-{2,})')


def plain_markup(t):
    """'L01次のレベルまで' -> '{L01}次のレベルまで' (formats, newlines and dash padding stay as they are)."""
    return re.sub(r'L(\d\d)', r'{L\1}', t)


def plain_encode(en):
    """English plain markup -> bytes: letters ASCII|0x80, {Lnn}, printf formats and a final iNNN (give item) in plain ASCII."""
    import script
    out = bytearray()
    for p in re.split(r'(\{L\d\d\}|%[-0-9.]*[sdcxu]|\n|i\d{3}$)', en):
        if re.fullmatch(r'\{L\d\d\}', p): out += p[1:-1].encode('ascii')
        elif re.fullmatch(r'i\d{3}', p): out += p.encode('ascii')
        elif p.startswith('%') and len(p) > 1 or p == '\n': out += p.encode('ascii')
        else:
            for ch in p:
                if ch in script.SJIS_OK: out += ch.encode('cp932')
                elif 0x20 <= ord(ch) < 0x7F: out.append(ord(ch) | 0x80)
                else: raise ValueError(f'character {ch!r} has no glyph')
    return bytes(out)


def extract():
    import script
    refs = load_refs()
    old = {e['id']: e for e in json.load(open(OUT, encoding='utf-8'))} if os.path.exists(OUT) else {}
    out = []
    plain = [a for a in sorted(refs) if refs[a]['kind'] == 'plain']

    def longest(t): return max(len(re.sub(r'L\d\d|-|%[-0-9.]*[sdcxu]', '', l)) for l in t.split('\n'))
    for a in sorted(refs):
        r = refs[a]; data = r['text'].encode('cp932')
        if r['kind'] == 'script':
            toks = script.tokens(data)
            for si, (s, h, b) in enumerate(script.segments(toks)):
                e = {'id': f'elf/{a:06X}/{si}'}
                if h > s: e['head'] = script.markup(toks[s:h]).rstrip('\n')
                e['jp'] = script.markup(toks[h:b])
                out.append(e)
        elif r['kind'] == 'plain':
            # w = width limit in pixels, a guess until measured in-game: the longest Japanese line (20 px per
            # character) among the strings of the same table (same shape, within 0x400 bytes), at least 7 characters
            near = [longest(refs[b]['text']) for b in plain if abs(b - a) < 0x400 and ('\n' in refs[b]['text']) == ('\n' in r['text'])]
            out.append({'id': f'elf/{a:06X}', 'jp': plain_markup(r['text']), 'w': min(max(near + [7]), 24) * 20})
    for e in out:
        o = old.get(e['id'], {})
        e['en'] = o.get('en', '') if o.get('jp') == e['jp'] else ''
        if cell := CELLS.get(int(e['id'][4:10], 16)): e['max'] = cell - 1       # bytes, colour code included
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(len(out), 'entries from', len(refs), 'strings;', sum(1 for r in refs.values() if r['kind'] == 'script'), 'script strings')


def labels():
    """labels.json: {Japanese name of a UI layout object: English}. The game finds the object by this name and
    prints the same string, so the executable (kind 'key') and the .ags files get the same new name."""
    return json.load(open(os.path.join(ROOT, 'labels.json'), encoding='utf-8'))


def rename_ags(data):
    """.ags bytes with the objects in labels.json renamed (object records: 0xB0 bytes from 0x100, name first; count at 0x24)."""
    out = bytearray(data); keys = labels()
    for i in range(struct.unpack_from('<I', data, 0x24)[0]):
        o = 0x100 + i * 0xB0; name = data[o:o + 0x80].split(b'\0')[0]
        try: en = keys.get(name.decode('cp932'))
        except UnicodeDecodeError: continue
        if en: out[o:o + 0x80] = plain_encode(en).ljust(0x80, b'\0')
    return bytes(out)


def build_strings(entries, speakers, problems):
    """-> {addr: new bytes} for every string that has a translation."""
    import script
    refs = load_refs(); by_id = {e['id']: e for e in entries}; out = {}; keys = labels()
    # strncpy limits of the book records (0x127070 callers, 0x3024D0), traced from the code; text past them is cut
    limits = {k: int(n) for k, n in (l.split('\t') for l in open(os.path.join(ROOT, 'script/elf_limits.tsv')))}
    for a, r in refs.items():
        data = r['text'].encode('cp932')
        if r['kind'] == 'key':
            if r['text'] in keys: out[a] = plain_encode(keys[r['text']])
            continue
        if r['kind'] == 'script':
            new = script.build_chunk(f'elf/{a:06X}', data, by_id, speakers, problems)
        else:
            e = by_id.get(f'elf/{a:06X}')
            if not e or not e.get('en'): continue
            try: new = plain_encode(e['en'])
            except ValueError as x: problems.append(f'{e["id"]}: {x}'); continue
            for code in set(re.findall(r'%[-0-9.]*[sdcxu]', e['jp'])):
                if e['jp'].count(code) != e['en'].count(code): problems.append(f'{e["id"]}: format {code} count differs')
            if len(new) > limits.get(e['id'], 1 << 30): problems.append(f'{e["id"]}: {len(new)} bytes, the book record keeps {limits[e["id"]]}')
        if new != data: out[a] = new
    return out


def insert(elf, strings, seg_addr, seg_off, seg_start, seg_size, problems):
    """Write the new strings into `elf` (bytearray). New-segment space [seg_start, seg_addr + seg_size) is used
    for the ones that do not fit in place. -> bytes used in the segment."""
    refs = load_refs()
    free = {}                               # hi page -> [(addr, size)] slots freed by moved strings
    cur = seg_start
    pinned = []

    def hi_of(a): return (a + 0x8000) >> 16

    def repoint(a, new):
        r = refs[a]
        for lui, lo, exclusive in r['code']:
            if hi_of(new) != hi_of(a):
                assert exclusive, hex(a)
                struct.pack_into('<H', elf, off(lui), hi_of(new))
            struct.pack_into('<H', elf, off(lo), new & 0xFFFF)
        for d in r['data']: struct.pack_into('<I', elf, off(d), new)

    for a in sorted(strings):
        new = strings[a]; r = refs[a]; size = CELLS.get(a) or len(r['text'].encode('cp932')) + 1
        if a in CELLS and len(new) >= size: problems.append(f'elf/{a:06X}: {len(new)} bytes in a table cell of {size}')
        elif len(new) < size:
            elf[off(a):off(a) + size] = new + bytes(size - len(new))
        elif all(x[2] for x in r['code']):
            n = len(new) + 1
            if cur + n > seg_addr + seg_size: problems.append(f'elf/{a:06X}: new segment is full'); continue
            o = seg_off + (cur - seg_addr)
            elf[o:o + n] = new + b'\0'
            repoint(a, cur); cur += n
            free.setdefault(hi_of(a), []).append((a, size))
        else: pinned.append(a)
    for a in pinned:                        # must stay in its 64K page: take a slot a moved string left
        new = strings[a]; n = len(new) + 1
        slots = free.get(hi_of(a), [])
        for i, (s, size) in enumerate(slots):
            if size >= n and hi_of(s) == hi_of(a):
                elf[off(s):off(s) + n] = new + b'\0'
                repoint(a, s); slots[i] = (s + n, size - n); break
        else: problems.append(f'elf/{a:06X}: {len(new)} bytes do not fit its slot and its lui is shared')
    return cur - seg_start


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'extract': extract(); sys.exit()
    elf, refs = scan()
    if cmd == 'scan':
        json.dump({f'{a:06X}': r for a, r in sorted(refs.items())}, open(REFS, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        n = len(refs); c = sum(1 for r in refs.values() if r['code']); d = sum(1 for r in refs.values() if r['data'])
        shared = sum(1 for r in refs.values() if any(not x[2] for x in r['code']))
        print(n, 'strings;', c, 'code-referenced,', d, 'data-referenced,', shared, 'with a shared lui')
        o = orphans(elf, refs); print(len(o), 'orphans,', sum(len(t) for _, t in o), 'chars')
    else:
        for a, t in orphans(elf, refs): print(f'{a:06X}\t{t!r}')
