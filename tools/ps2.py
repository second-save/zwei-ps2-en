"""Drive the game in the project-local PCSX2 over PINE: launch, press buttons, screenshots, RAM dumps.
Buttons are injected by overwriting libpad's two receive buffers (0x83A740 / 0x83A7C0) while a press lasts.
usage:
  ps2.py start [ISO]            launch hidden PCSX2 (prints pid), waits for the socket
  ps2.py stop                   quit the PCSX2 this tool started
  ps2.py press BTN[+BTN].. [--hold S] [--wait S]   each arg is one press; "wait:2" sleeps
  ps2.py shot OUT.png           screenshot (through a savestate in slot 9)
  ps2.py ram OUT.bin            dump the 32 MB EE RAM (through the same savestate)
  ps2.py save N / load N        savestate slots
"""
import os, sys, time, zipfile, glob, subprocess, struct, signal, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pine import Pine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMU = os.path.join(ROOT, 'tools/pcsx2/PCSX2.app/Contents/MacOS/PCSX2')
SST = os.path.join(ROOT, 'tools/pcsx2/sstates')
PIDF = os.path.join(ROOT, 'work/pcsx2.pid')
SOCK = os.path.join(os.environ.get('TMPDIR', tempfile.gettempdir()), 'pcsx2.sock')
PADBUF = (0x83A740, 0x83A7C0)
BITS = {'select': 0x0001, 'l3': 0x0002, 'r3': 0x0004, 'start': 0x0008, 'up': 0x0010, 'right': 0x0020, 'down': 0x0040,
        'left': 0x0080, 'l2': 0x0100, 'r2': 0x0200, 'l1': 0x0400, 'r1': 0x0800, 'triangle': 0x1000, 'circle': 0x2000,
        'cross': 0x4000, 'square': 0x8000}


def start(iso=None, wait=25):
    iso = iso or os.path.join(ROOT, 'rom/zwei.iso')
    if os.path.exists(SOCK): os.remove(SOCK)
    log = open(os.path.join(ROOT, 'work/pcsx2.out'), 'w')
    p = subprocess.Popen([EMU, '-portable', '-nogui', '-fastboot', '-logfile', os.path.join(ROOT, 'work/pcsx2.log'),
                          '--', os.path.realpath(iso)], stdout=log, stderr=log, start_new_session=True)
    open(PIDF, 'w').write(str(p.pid))
    t0 = time.time()
    while not os.path.exists(SOCK):
        if time.time() - t0 > 60: raise SystemExit('no PINE socket')
        time.sleep(0.5)
    time.sleep(wait)
    return p.pid


def stop():
    if os.path.exists(PIDF):
        pid = int(open(PIDF).read())
        try: os.kill(pid, signal.SIGTERM)
        except ProcessLookupError: pass
        for _ in range(40):
            try: os.kill(pid, 0); time.sleep(0.25)
            except ProcessLookupError: break
        else: os.kill(pid, signal.SIGKILL)
        os.remove(PIDF)


def press(p, names, hold=0.12, wait=0.4):
    mask = 0
    for n in names.split('+'): mask |= BITS[n]
    v = (~mask) & 0xFFFF
    data = bytes([v & 0xFF, v >> 8])
    t0 = time.time()
    while time.time() - t0 < hold:
        for b in PADBUF: p.write(b + 2, data)
    time.sleep(wait)


def record():
    """Start or stop PCSX2's own video capture (F12, bound by pcsx2_setup.py; files in tools/pcsx2/videos).
    The key goes to our process only: no focus change, the window can stay covered."""
    import ctypes
    cg = ctypes.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
    cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
    cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
    cg.CGEventPostToPid.argtypes = [ctypes.c_int, ctypes.c_void_p]
    for down in (True, False):
        cg.CGEventPostToPid(int(open(PIDF).read()), cg.CGEventCreateKeyboardEvent(None, 111, down)); time.sleep(0.08)


def _state(p, slot=9):
    for f in glob.glob(os.path.join(SST, f'*.{slot:02d}.p2s')): os.remove(f)
    p.save(slot)
    for _ in range(100):
        fs = glob.glob(os.path.join(SST, f'*.{slot:02d}.p2s'))
        if fs:
            try:
                z = zipfile.ZipFile(fs[0]); z.testzip(); return z
            except Exception: pass
        time.sleep(0.1)
    raise SystemExit('savestate did not appear')


def shot(p, out):
    z = _state(p)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, 'wb').write(z.read('Screenshot.png'))


def ram(p, out):
    z = _state(p)
    open(out, 'wb').write(z.read('eeMemory.bin'))


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'start': print(start(sys.argv[2] if len(sys.argv) > 2 else None)); sys.exit()
    if c == 'stop': stop(); sys.exit()
    p = Pine()
    if c == 'press':
        args = sys.argv[2:]; hold, wait = 0.12, 0.4
        if '--hold' in args: i = args.index('--hold'); hold = float(args[i + 1]); del args[i:i + 2]
        if '--wait' in args: i = args.index('--wait'); wait = float(args[i + 1]); del args[i:i + 2]
        for a in args:
            if a.startswith('wait:'): time.sleep(float(a[5:]))
            else: press(p, a, hold, wait)
    elif c == 'shot': shot(p, sys.argv[2])
    elif c == 'ram': ram(p, sys.argv[2])
    elif c == 'save': p.save(int(sys.argv[2]))
    elif c == 'load': p.load(int(sys.argv[2]))
