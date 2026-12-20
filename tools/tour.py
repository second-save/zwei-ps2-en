"""Press buttons in the running game, take shots on the way and tile them into one sheet.
usage: tour.py OUT.png [--boot ISO] [--load N] [--save N] [--cols C] TOKEN...
TOKEN: a ps2.py press token (circle, wait:2, ...), `shot`, `warp:myhome/8` (the next script loaded is that one), `poke:608280=ffff` (RAM bytes), `@route` (tools/routes/route.txt), or `N*(a b c)` as one quoted word."""
import glob, os, re, shlex, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ps2, warp
from pine import Pine
from PIL import Image


def expand(tokens):
    for t in tokens:
        m = re.fullmatch(r'(\d+)\*\((.*)\)', t)
        if m:
            for _ in range(int(m[1])): yield from expand(m[2].split())
        elif t.startswith('@'):
            yield from expand(shlex.split(open(os.path.join(ps2.ROOT, 'tools/routes', t[1:] + '.txt')).read()))
        else:
            yield t


def sheet(files, out, cols):
    ims = [Image.open(f).convert('RGB') for f in files]
    if cols > 1: ims = [i.resize((480, 336)) for i in ims]
    w, h = ims[0].size
    s = Image.new('RGB', (w * min(cols, len(ims)), h * -(-len(ims) // cols)))
    for i, im in enumerate(ims): s.paste(im, (i % cols * w, i // cols * h))
    s.save(out)


def main(a):
    out, opt = a.pop(0), {'--cols': '4'}
    while a and a[0].startswith('--'):
        k = a.pop(0); opt[k] = a.pop(0)
    if '--boot' in opt:
        ps2.stop(); ps2.start(opt['--boot'])
    p, files = Pine(), []
    if '--load' in opt: p.load(int(opt['--load'])); time.sleep(1.5)
    for t in expand(a):
        if t.startswith('warp:'): warp.warp(p, *t[5:].split('/'))
        elif t.startswith('poke:'): adr, val = t[5:].split('='); p.write(int(adr, 16), bytes.fromhex(val))
        elif t.startswith('rec:'):                                  # rec:NAME starts a clip, rec: ends it -> work/cap/NAME.mp4
            ps2.record(); time.sleep(0.5)
            if t[4:]: clip = t[4:]
            else:
                time.sleep(1); new = max(glob.glob(os.path.join(ps2.ROOT, 'tools/pcsx2/videos/*.mp4')), key=os.path.getmtime)
                os.replace(new, os.path.join(ps2.ROOT, f'work/cap/{clip}.mp4'))
        elif t == 'shot': files.append(f'{out[:-4]}_{len(files):02d}.png'); ps2.shot(p, files[-1])
        elif t.startswith('wait:'): time.sleep(float(t[5:]))
        elif ':' in t: ps2.press(p, t.split(':')[0], hold=float(t.split(':')[1]))      # up:1.5 = hold
        else: ps2.press(p, t)
    if files: sheet(files, out, int(opt['--cols']))
    if '--save' in opt: p.save(int(opt['--save']))


if __name__ == '__main__':
    main(sys.argv[1:])
