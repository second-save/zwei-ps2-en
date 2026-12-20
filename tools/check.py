"""One-command check (the pre-commit hook runs it): codecs round-trip, and all English fits its rules.

Needs the extracted disc in work/ (a clone without it only lints the text).
"""
import glob, json, os, sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, 'tools')
import batches, elfstr, lzs, pak, script, vwf

fails = []


def expect(ok, what):
    if not ok: fails.append(what)


# text encoding
expect(script.encode('Hi {n29}!') == (bytes(c | 0x80 for c in b'Hi ') + b'n29' + bytes([0xA1]), 1), 'encode: codes stay ASCII')
expect(script.encode('word ' * 30)[1] > 1, 'encode: long text wraps')
expect(elfstr.plain_encode('a%5d\n{L01}b') == b'\xe1%5d\nL01\xe2', 'plain_encode: formats and codes')
expect(len(vwf.table()) == 512, 'two width tables')

if os.path.isdir('work/text'):
    for f in sorted(glob.glob('work/text/*.lzs')):
        raw = lzs.decompress(open(f, 'rb').read()); name = os.path.basename(f)[:-4]
        expect(lzs.decompress(lzs.compress(raw)) == raw, f'{name}: lzs round trip')
        expect(script.build_file(name, [], {}, []) == raw, f'{name}: rebuild without English is identical')
    d = open('work/vcd/PAK/TEXT.pak', 'rb').read()
    expect(pak.build(d, {}) == d, 'TEXT.pak: rebuild without changes is identical')
    speakers = json.load(open('script/speakers.json', encoding='utf-8'))
    problems = []
    for f in sorted(glob.glob('script/*.json')):
        name = os.path.basename(f)[:-5]
        if name == 'speakers': continue
        entries = json.load(open(f, encoding='utf-8'))
        if name == 'elf': elfstr.build_strings(entries, speakers, problems)
        else: script.build_file(name, entries, speakers, problems)
    fails += problems

if batches.main(['check']): fails.append('text lint')
print('\n'.join(fails) or 'check ok')
sys.exit(bool(fails))
