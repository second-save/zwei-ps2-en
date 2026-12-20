"""Debug warp (RAM only, never in the build): the next script the running game starts is replaced by the one given here,
in its current English, so script fixes can be looked at without a rebuild. Talk to anyone to start it.
usage: warp.py FILE CHUNK        e.g. `warp.py myhome 8` = the developers' debug menu
       warp.py raw 'i005_i006'   raw script commands (_ = space); iNNN gives item NNN
       warp.py call 29FAD0       opens the storage; `call 29FAC0=60,61,250` a shop with those items
       warp.py map 120           goes to map 120 (numbers: docs/re/README.md), party left off the map
       warp.py go 200 4136 3547  goes to map 200 with the party at that spot
Every script passes 0x2A23D0, which copies its text to a work buffer: a small stub swaps the source once."""
import functools, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lzs, script
from pine import Pine

HOOK, STRCPY = 0x2A2420, 0x126B40
MAP_ID = 0x5E1690                                                   # -0x7760(gp)
SLOT, STUB, TEXT, END = 0x5AC2F0, 0x5AC300, 0x5AC400, 0x5AF200      # unused strings of the original: works on both discs
CODE = (0x3C08005B, 0x8D09C2F0, 0x11200003, 0, 0x01202825, 0xAD00C2F0, 0x08000000 | STRCPY >> 2, 0)


@functools.lru_cache(None)
def chunks(name):
    speakers = json.load(open('script/speakers.json', encoding='utf-8'))
    return lzs.chunks(script.build_file(name, json.load(open(f'script/{name}.json', encoding='utf-8')), speakers, []))


def call(p, *calls):
    """The next script first runs these game functions: (func, arg...) each (arg: a word, or bytes to pass a pointer to)."""
    body = []
    for func, *args in calls:
        for r, arg in enumerate(args, 4):                           # $a0..
            if isinstance(arg, bytes): p.write(TEXT, arg); arg = TEXT
            body += [0x3C000000 | r << 16 | arg >> 16 & 0xFFFF, 0x34000000 | r << 21 | r << 16 | arg & 0xFFFF]
        body += [0x0C000000 | func >> 2, 0]
    code = [0x3C08005B, 0x8D09C2F0, 0x11200000 | len(body) + 11, 0,  # slot empty -> plain strcpy
            0xAD00C2F0, 0x27BDFFE0, 0xFFBF0000, 0xFFA40008, 0xFFA50010, *body,
            0xDFBF0000, 0xDFA40008, 0xDFA50010, 0x27BD0020,
            0, 0x08000000 | STRCPY >> 2, 0]
    assert 4 * len(code) <= TEXT - STUB
    p.write(STUB, struct.pack(f'<{len(code)}I', *code))
    p.w32(SLOT, 1)
    p.w32(HOOK, 0x0C000000 | STUB >> 2)


def warp(p, name, chunk, *pos):
    if name == 'go':                                                # what the game's own dungeon entrances do
        return call(p, (0x1434C0, int(chunk), -1), (0x29C240, 0, *map(int, pos)), (0x29C5B0, 0), (0x2A1420, 0, 0, 0),
                    (0x29BFA0, 0, 0), (0x29BFA0, 0x1F, 0))
    if name == 'map':                                               # the developers' "next map" event 0xC3B4
        p.write(MAP_ID, struct.pack('<H', int(chunk) - 1))
        return call(p, (0x13FAE0, 0xC3B4))
    if name == 'call':                                             # 29FAD0 = storage; 29FAC0=id,id.. = shop selling those items
        func, _, ids = chunk.partition('=')
        return call(p, (int(func, 16), struct.pack('<512I', *[int(i) | 0xF0000 for i in ids.split(',')] + [0] * (512 - len(ids.split(',')))) if ids else 0))
    raw = chunk.replace('_', ' ').encode() if name == 'raw' else chunks(name)[int(chunk)][1].rstrip(b'\0')
    text = raw + b'\0'
    assert len(text) <= END - TEXT, len(text)
    p.write(TEXT, text)
    p.write(STUB, struct.pack('<8I', *CODE))
    p.w32(SLOT, TEXT)
    p.w32(HOOK, 0x0C000000 | STUB >> 2)


if __name__ == '__main__': warp(Pine(), *sys.argv[1:])
