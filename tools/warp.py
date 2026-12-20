"""Debug warp (RAM only, never in the build): the next script the running game starts is replaced by the one given here,
in its current English, so script fixes can be looked at without a rebuild. Talk to anyone to start it.
usage: warp.py FILE CHUNK        e.g. `warp.py myhome 8` = the developers' debug menu
       warp.py raw 'i005_i006'   raw script commands (_ = space); iNNN gives item NNN
Every script passes 0x2A23D0, which copies its text to a work buffer: a small stub swaps the source once."""
import functools, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lzs, script
from pine import Pine

HOOK, STRCPY = 0x2A2420, 0x126B40
SLOT, STUB, TEXT, END = 0x5AC2F0, 0x5AC300, 0x5AC400, 0x5AF200      # unused strings of the original: works on both discs
CODE = (0x3C08005B, 0x8D09C2F0, 0x11200003, 0, 0x01202825, 0xAD00C2F0, 0x08000000 | STRCPY >> 2, 0)


@functools.lru_cache(None)
def chunks(name):
    speakers = json.load(open('script/speakers.json', encoding='utf-8'))
    return lzs.chunks(script.build_file(name, json.load(open(f'script/{name}.json', encoding='utf-8')), speakers, []))


def warp(p, name, chunk):
    raw = chunk.replace('_', ' ').encode() if name == 'raw' else chunks(name)[int(chunk)][1].rstrip(b'\0')
    text = raw + b'\0'
    assert len(text) <= END - TEXT, len(text)
    p.write(TEXT, text)
    p.write(STUB, struct.pack('<8I', *CODE))
    p.w32(SLOT, TEXT)
    p.w32(HOOK, 0x0C000000 | STUB >> 2)


if __name__ == '__main__': warp(Pine(), *sys.argv[1:])
