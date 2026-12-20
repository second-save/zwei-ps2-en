"""Release media from clips of the patched build: trailer.py [trailer | gif | shots]
  trailer -> dist/zwei-ps2-en-trailer.mp4 (captions under the picture, the game's ending song as music)
  gif     -> docs/media/zwei-en.gif        shots -> docs/media/NN_name.png
Clips: work/cap/NAME.mp4, recorded by tools/tour.py (`rec:NAME ... rec:`); re-record them before a new release:
  intro   --boot build/zwei_en.iso --save 4   rec:intro @home rec:
  fight   warp:go/301/2217/6639, then walk up and attack with circle
  field   warp:go/250/2208/3511, then leave upwards
  shop    warp:call/29FAC0=45,38,39,41,42      beasts   Bestiary opened from the bag (poke 6082C0 fills it)
Needs ffmpeg, gifsicle and build/pss/str.pss (tools/credits.py)."""
import os, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pss
from PIL import Image, ImageDraw, ImageFont

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VERSION, REPO = 'v1.0', 'github.com/second-save/zwei-ps2-en'
W, H, GW, GH, FPS, FADE, BG = 1280, 720, 880, 660, 60, 0.2, (16, 20, 42)
MOVIE = 'build/pss/str.pss'
FONT = 'fonts/MPLUSRounded1c-Bold.ttf'

SCENES = [                                                          # clip, start, length, caption
    ('intro', 10.2, 5.3, 'Zwei!!  Action RPG, Nihon Falcom / Taito, PlayStation 2, 2004'),
    ('intro', 19.4, 2.2, 'Now in English'),
    ('intro', 27.2, 3.0, 'Now in English'),
    ('intro', 98.4, 6.6, 'The whole story, newly translated from the Japanese'),
    ('intro', 110.6, 4.6, 'The whole story, newly translated from the Japanese'),
    ('intro', 139.8, 3.4, 'The whole story, newly translated from the Japanese'),
    ('intro', 164.0, 5.0, 'The whole story, newly translated from the Japanese'),
    ('field', 3.6, 4.2, 'Area names redrawn in English'),
    ('field', 14.6, 3.4, 'Area names redrawn in English'),
    ('fight', 3.5, 6.5, 'Battles, hints and shouts'),
    ('fight', 18.8, 6.0, 'Battles, hints and shouts'),
    ('shop', 11.0, 5.0, 'Menus, shops and items'),
    ('beasts', 5.2, 9.0, 'Bestiary, Item Catalog and Character Memo'),
    (MOVIE, 15.0, 5.0, 'Even the staff roll'),
    (MOVIE, 148.3, 5.5, 'Even the staff roll'),
]
GIF = [('intro', 110.8, 1.6), ('intro', 113.6, 1.4), ('field', 4.6, 1.6), ('fight', 21.2, 2.4)]
SHOTS = {'01_title': ('intro', 21.0), '02_story': ('intro', 114.3), '03_area': ('field', 5.2), '04_battle': ('fight', 23.1),
         '05_bestiary': ('beasts', 15.5), '06_staff_roll': (MOVIE, 18.0)}


def src(name): return name if '/' in name else f'work/cap/{name}.mp4'


def ff(*a): subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, a)], check=True)


def text_image(path, lines, box):
    """lines: (text, size, colour), centred as a block in a box (x, y, w, h) of a W x H card."""
    im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
    x, y, w, h = box
    fonts = [ImageFont.truetype(FONT, s) for _, s, _ in lines]
    y += (h - sum(s * 1.5 for _, s, _ in lines)) / 2
    for (t, s, c), f in zip(lines, fonts):
        assert d.textlength(t, f) < w - 20, t
        d.text((x + w / 2, y + s * 0.75), t, c, f, 'mm'); y += s * 1.5
    im.save(path)


def song(out):
    """The movie's audio is SPU ADPCM behind an SShd/SSbd header: rewrap it as .svag, which ffmpeg reads."""
    d = open(MOVIE, 'rb').read()
    a = b''.join(d[s + 4:e] for _, c, s, e in pss.packets(d) if c == 0xBD)
    assert a[:4] == b'SShd'
    _, kind, rate, ch, inter = struct.unpack_from('<5I', a, 4)
    assert kind == 0x10 and a[32:36] == b'SSbd', (kind, a[32:36])
    body = a[40:40 + struct.unpack_from('<I', a, 36)[0]]
    open(out, 'wb').write((b'Svag' + struct.pack('<4I', len(body), rate, ch, inter)).ljust(0x800, b'\0') + body)


def trailer():
    end = 6.0
    total = sum(s[2] for s in SCENES) + end
    ins, graph = [], []
    for i, (name, t0, dur, cap) in enumerate(SCENES):
        text_image(f'work/cap/cap{i}.png', [(cap, 28, (255, 240, 214))], (0, GH, W, H - GH))
        ins += ['-loop', 1, '-t', dur, '-framerate', FPS, '-i', f'work/cap/cap{i}.png', '-ss', t0, '-t', dur, '-i', src(name)]
        graph.append(f'[{2 * i + 1}:v]scale={GW}:{GH}:flags=lanczos,setsar=1,fps={FPS},fade=in:0:d={FADE},'
                     f'fade=out:st={dur - FADE}:d={FADE}[g{i}];[{2 * i}:v][g{i}]overlay={(W - GW) // 2}:0,'
                     f'trim=duration={dur},setpts=PTS-STARTPTS,format=yuv420p[v{i}];')
    n = len(SCENES)
    text_image('work/cap/end.png', [(f'Zwei!! English patch {VERSION}', 52, (255, 206, 92)), (REPO, 34, (255, 255, 255)),
                                    ('Fan translation by second-save', 28, (190, 198, 224)),
                                    ('Patch only: bring your own copy of the game', 24, (150, 158, 190))], (0, 0, W, H))
    ins += ['-loop', 1, '-t', end, '-framerate', FPS, '-i', 'work/cap/end.png', '-i', 'work/cap/song.svag']
    graph.append(f'[{2 * n}:v]fade=in:0:d=0.4,fade=out:st={end - 0.8}:d=0.8,setsar=1,format=yuv420p[v{n}];')
    graph.append(''.join(f'[v{i}]' for i in range(n + 1)) + f'concat=n={n + 1}:v=1[v];')
    graph.append(f'[{2 * n + 1}:a]atrim=duration={total},afade=out:st={total - 3}:d=3[a]')
    song('work/cap/song.svag')
    os.makedirs('dist', exist_ok=True)
    out = 'dist/zwei-ps2-en-trailer.mp4'
    ff(*ins, '-filter_complex', ''.join(graph), '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', 19, '-preset', 'slow',
       '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-t', total, out)
    print(out, os.path.getsize(out), 'bytes', total, 's')


def gif():
    ins, graph = [], []
    for i, (name, t0, dur) in enumerate(GIF):
        ins += ['-ss', t0, '-t', dur, '-i', src(name)]
        graph.append(f'[{i}:v]fps=8,scale=400:300:flags=lanczos,setsar=1[v{i}];')
    graph.append(''.join(f'[v{i}]' for i in range(len(GIF))) + f'concat=n={len(GIF)}:v=1')
    out = 'docs/media/zwei-en.gif'
    sheet, pal = 'work/cap/pal_src.png', 'work/cap/pal.png'
    ff(*ins, '-filter_complex', ''.join(graph) + ',fps=2,tile=4x4', '-frames:v', 1, sheet)
    q = Image.open(sheet).convert('RGB').quantize(128, Image.Quantize.MAXCOVERAGE)     # ffmpeg's palettegen loses Pokkle's hair
    c = q.getpalette()[:128 * 3]; p = Image.new('RGB', (16, 16)); p.putdata([tuple(c[i % 128 * 3:][:3]) for i in range(256)]); p.save(pal)
    ff(*ins, '-i', pal, '-filter_complex', ''.join(graph) + f'[v];[v][{len(GIF)}:v]paletteuse=dither=none:diff_mode=rectangle',
       'work/cap/raw.gif')
    for lossy in range(20, 300, 20):
        subprocess.run(['gifsicle', '-O3', f'--lossy={lossy}', 'work/cap/raw.gif', '-o', out], check=True)
        if os.path.getsize(out) < 1_000_000: break
    else: raise SystemExit('GIF is over 1 MB: shorten it')
    print(out, os.path.getsize(out), 'bytes, lossy', lossy)


def shots():
    for out, (name, t) in SHOTS.items():
        ff('-ss', t, '-i', src(name), '-frames:v', 1, '-vf', 'scale=640:480:flags=lanczos', f'docs/media/{out}.png')


if __name__ == '__main__':
    os.makedirs('docs/media', exist_ok=True)
    {'trailer': trailer, 'gif': gif, 'shots': shots}[sys.argv[1]]()
