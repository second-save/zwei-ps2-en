"""Zwei!! PS2 script text: tokenizer, extraction to script/*.json, English insertion.

A chunk is a stream of ASCII commands (one non-digit character + digits) and Shift-JIS text.
A *segment* is a maximal run of inline tokens (text, R newline, Lnn colour, nNN name, sNNN icon, printf
formats, blanks) that contains text. A segment that directly follows `N` (new window) and starts
`[Lnn] speaker R Lnn` has that part split off as its head: the head stays as it is (a literal speaker
name goes through script/speakers.json), the rest is the body the translator works on.

Body markup in JSON: `\n` = R, `{L33}` `{n29}` `{s114}` = the inline commands, `%s` `%d` = printf formats.
English is written to the script as ASCII | 0x80, one byte per character (see docs/re/README.md).

usage: script.py extract   (work/text/*.lzs -> script/*.json, keeps existing "en")
       script.py stats
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
import lzs, vwf

FMT = r'%[-0-9.]*[sdcxu]'
TOK = re.compile(rb'((?:[\x81-\x9f\xe0-\xfc][\x40-\xfc])+)|([ \t\r\n]+)|(' + FMT.encode() + rb')|([^\d\x80-\xff]\d*)|(\d+)|([\x80-\xff])', re.S)
KINDS = ('text', 'ws', 'fmt', 'cmd', 'num', 'raw')   # raw = a stray high byte (half-width kana, binary): never text
INLINE = {'R': 0, 'L': 2, 'n': 2, 's': 3}
CODE = re.compile(r'(\{[A-Za-z]\d+\}|' + FMT + ')')
WIDTH = 340         # pixels per line (the Japanese script goes up to 18 full-width characters = 360)
MAX_LINES = 6       # body lines (the window allows 7 with the speaker line)
MAX_BYTES = 250     # message buffer is 256 bytes, head included
# symbols kept as Shift-JIS double-byte characters (full width). The game's font draws ㈱ as a heart, ㍾ and ￥ as the
# penne sign; ＃＃＃＃ and ○○○○ are replaced by the heroes' names, ＠＠＠＠ by the pet's
SJIS_OK = '　♪★☆→←↑↓○●×△□…㈱㍾￥■＃＠'
HEAD = re.compile(r'L?w?[nT]w?Rw?Lw?')


def tokens(data):
    """-> [(kind, bytes)]; concatenation == data."""
    out = []; p = 0
    while p < len(data):
        m = TOK.match(data, p)
        if not m: raise ValueError(f'bad byte {data[p]:02x} at {p}')
        out.append((KINDS[m.lastindex - 1], m.group())); p = m.end()
    return out


def is_inline(t):
    k, b = t
    if k in ('text', 'ws', 'num', 'fmt'): return True
    return k == 'cmd' and chr(b[0]) in INLINE and len(b) - 1 == INLINE[chr(b[0])]


def has_text(t): return t[0] in ('text', 'num')


def shape(ts):
    """One letter per token: T text, w blank, f format, R, L, n, s."""
    return ''.join('T' if has_text(t) else 'w' if t[0] == 'ws' else 'f' if t[0] == 'fmt' else chr(t[1][0]) for t in ts)


def segments(toks):
    """-> [(start, head_end, end)] token index ranges; toks[start:head_end] = head, [head_end:end] = body."""
    out = []; i = 0; n = len(toks)
    while i < n:
        if not is_inline(toks[i]): i += 1; continue
        j = i
        while j < n and is_inline(toks[j]): j += 1
        a, b = i, j
        while a < b and (toks[a][0] == 'ws' or toks[a][1] == b'R'): a += 1
        while b > a and (toks[b - 1][0] == 'ws' or toks[b - 1][1][:1] in (b'R', b'L')): b -= 1
        if any(t[0] == 'text' for t in toks[a:b]):
            h = a
            if i > 0 and toks[i - 1][1] == b'N':
                m = HEAD.match(shape(toks[a:b]))
                if m: h = a + len(m.group())
            if any(has_text(t) for t in toks[h:b]): out.append((a, h, b))
        i = j
    return out


def markup(ts):
    s = ''
    for k, b in ts:
        if k == 'text': s += b.decode('cp932')
        elif k in ('num', 'fmt'): s += b.decode('ascii')
        elif k == 'ws': pass
        elif b == b'R': s += '\n'
        else: s += '{' + b.decode('ascii') + '}'
    return s


def vis_len(text):
    """On-screen width in pixels: names count as 7 letters, icons and double-byte symbols as full width."""
    n = 0
    for p in CODE.split(text):
        if CODE.fullmatch(p): n += {'n': 56, 's': 20, '%': 56}.get(p[1] if p[0] == '{' else '%', 0)
        else: n += vwf.text_width(p)
    return n


def wrap(en, width=WIDTH):
    """Word wrap into as few lines as possible, of even length; a newline in `en` is a forced break."""
    lines = []
    for para in en.split('\n'):
        words = para.split(' '); widths = [vis_len(w) for w in words]; space = vis_len(' ')

        def greedy(limit):
            out = [[words[0]]]; n = widths[0]           # a leading space stays: some lines continue a number the game prints
            for word, w in zip(words[1:], widths[1:]):
                if n and n + space + w > limit: out.append([word]); n = w
                else: out[-1].append(word); n += space + w
            return out
        best = greedy(width)
        for limit in range(width - 10, width // 3, -10):
            if len(best) == 1 or max(widths) > limit: break
            new = greedy(limit)
            if len(new) > len(best): break
            best = new
        lines += [' '.join(l) for l in best]
    return lines


def encode_text(s):
    """English text -> bytes: ASCII | 0x80, a few symbols as Shift-JIS."""
    out = bytearray()
    for ch in s:
        if ch in SJIS_OK: out += ch.encode('cp932')
        elif 0x20 <= ord(ch) < 0x7F: out.append(ord(ch) | 0x80)
        else: raise ValueError(f'character {ch!r} has no glyph')
    return bytes(out)


def encode(en, width=WIDTH):
    """English body markup -> (script bytes, line count), wrapped at `width` pixels per line."""
    lines = wrap(en, width)
    out = bytearray()
    for li, line in enumerate(lines):
        if li: out += b'R'
        for p in CODE.split(line):
            if CODE.fullmatch(p): out += (p[1:-1] if p[0] == '{' else p).encode('ascii')
            else: out += encode_text(p)
    return bytes(out), len(lines)


def build_chunk(prefix, data, by_id, speakers, problems):
    """One script (chunk or ELF string) with its translated segments inserted. Ids are `prefix/segment`."""
    toks = tokens(data)
    new = [t[1] for t in toks]
    for si, (a, h, b) in enumerate(segments(toks)):
        e = by_id.get(f'{prefix}/{si}')
        head_len = 0
        for k in range(a, h):
            if toks[k][0] == 'text':
                sp = speakers.get(toks[k][1].decode('cp932'))
                if sp: new[k] = encode_text(sp)
            head_len += len(new[k])
        if not e or not e.get('en'): continue
        if markup(toks[h:b]) != e['jp']: problems.append(f'{e["id"]}: jp differs from the disc, re-extract'); continue
        for code in set(CODE.findall(e['jp'])):
            if code[:2] != '{L' and e['jp'].count(code) != e['en'].count(code):
                problems.append(f'{e["id"]}: code {code} count differs')
        try: enc, nlines = encode(e['en'])
        except ValueError as x: problems.append(f'{e["id"]}: {x}'); continue
        if nlines > MAX_LINES + (0 if h > a else 1): problems.append(f'{e["id"]}: {nlines} lines')
        if len(enc) + head_len > MAX_BYTES: problems.append(f'{e["id"]}: {len(enc) + head_len} bytes in one window')
        new[h] = enc
        for k in range(h + 1, b): new[k] = b''
    body = b''.join(new)
    for pair in (b'XX', b'YY', b'ZZ', b'PP', b'PO', b'EE'):
        if body.count(pair) != data.count(pair): problems.append(f'{prefix}: {pair.decode()} count changed')
    return body


def load_chunks(name):
    return lzs.chunks(lzs.decompress(open(f'work/text/{name}.lzs', 'rb').read()))


def build_file(name, entries, speakers, problems):
    """-> decompressed bytes of the .lzs with English inserted (entries without "en" stay Japanese)."""
    by_id = {e['id']: e for e in entries}
    out = bytearray()
    for ci, (cid, data) in enumerate(load_chunks(name)):
        body = build_chunk(f'{name}/{ci}', data, by_id, speakers, problems)
        out += cid.to_bytes(4, 'little') + len(body).to_bytes(4, 'little') + body
    return bytes(out)


def extract():
    os.makedirs('script', exist_ok=True)
    speakers = json.load(open('script/speakers.json', encoding='utf-8')) if os.path.exists('script/speakers.json') else {}
    total = 0
    for f in sorted(glob.glob('work/text/*.lzs')):
        name = os.path.basename(f)[:-4]
        path = f'script/{name}.json'
        old = {e['id']: e for e in json.load(open(path, encoding='utf-8'))} if os.path.exists(path) else {}
        out = []
        for ci, (cid, data) in enumerate(load_chunks(name)):
            toks = tokens(data)
            for si, (a, h, b) in enumerate(segments(toks)):
                e = {'id': f'{name}/{ci}/{si}'}
                if h > a:
                    e['head'] = markup(toks[a:h]).rstrip('\n')
                    for t in toks[a:h]:
                        if t[0] == 'text': speakers.setdefault(t[1].decode('cp932'), '')
                e['jp'] = markup(toks[h:b])
                o = old.get(e['id'], {})
                e['en'] = o.get('en', '') if o.get('jp') == e['jp'] else ''
                out.append(e); total += 1
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(speakers, open('script/speakers.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(total, 'segments,', len(speakers), 'literal speakers')


def stats():
    import collections
    lines = collections.Counter(); width = collections.Counter(); n = 0; chars = 0; uniq = set()
    for f in sorted(glob.glob('script/*.json')):
        if f.endswith('speakers.json'): continue
        for e in json.load(open(f, encoding='utf-8')):
            body = re.sub(r'\{.*?\}', '', e['jp']); n += 1; chars += len(body.replace('\n', '')); uniq.add(e['jp'])
            ls = body.split('\n'); lines[len(ls)] += 1; width[max(len(l) for l in ls)] += 1
    print(n, 'segments', chars, 'chars;', len(uniq), 'unique,', sum(len(re.sub(r'\{.*?\}|\n', '', u)) for u in uniq), 'chars')
    print('lines', sorted(lines.items())); print('max line width (fullwidth chars)', sorted(width.items()))


if __name__ == '__main__':
    {'extract': extract, 'stats': stats}[sys.argv[1]]()
