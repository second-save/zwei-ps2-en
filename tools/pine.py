"""PINE client for the project-local PCSX2 (unix socket $TMPDIR/pcsx2.sock).
Library: Pine().read(addr, n) / write(addr, bytes) / r32 / w32 / save(slot) / load(slot) / status()
CLI: pine.py r ADDR [N] | w32 ADDR VAL | save SLOT | load SLOT | status"""
import os, socket, struct, sys, tempfile


class Pine:
    def __init__(self, path=None):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(path or os.path.join(os.environ.get('TMPDIR', tempfile.gettempdir()), 'pcsx2.sock'))

    def _tx(self, payload, rlen):
        self.s.sendall(struct.pack('<I', len(payload) + 4) + payload)
        buf = b''
        while len(buf) < 4: buf += self.s.recv(4096)
        total = struct.unpack('<I', buf[:4])[0]
        while len(buf) < total: buf += self.s.recv(65536)
        if buf[4] != 0: raise IOError('PINE command failed')
        return buf[5:total]

    def read(self, addr, n):
        out = b''
        while n > 0:
            k = min(n, 8 * 4000); q = b''; a = addr
            for _ in range(k // 8): q += struct.pack('<BI', 3, a); a += 8
            rem = k % 8
            for _ in range(rem): q += struct.pack('<BI', 0, a); a += 1
            out += self._tx(q, k); addr += k; n -= k
        return out

    def write(self, addr, data):
        q = b''
        for i, b in enumerate(data): q += struct.pack('<BIB', 4, addr + i, b)
        for i in range(0, len(q), 6 * 5000): self._tx(q[i:i + 6 * 5000], 0)

    def r32(self, addr): return struct.unpack('<I', self.read(addr, 4))[0]
    def r16(self, addr): return struct.unpack('<H', self.read(addr, 2))[0]
    def r8(self, addr): return self.read(addr, 1)[0]
    def w32(self, addr, v): self.write(addr, struct.pack('<I', v & 0xFFFFFFFF))
    def w16(self, addr, v): self.write(addr, struct.pack('<H', v & 0xFFFF))
    def w8(self, addr, v): self.write(addr, bytes([v & 0xFF]))
    def save(self, slot): self._tx(struct.pack('<BB', 9, slot), 0)
    def load(self, slot): self._tx(struct.pack('<BB', 10, slot), 0)
    def status(self): return struct.unpack('<I', self._tx(b'\x0f', 4))[0]   # 0 running, 1 paused, 2 shutdown


if __name__ == '__main__':
    p = Pine(); c = sys.argv[1]
    if c == 'r':
        a = int(sys.argv[2], 16); d = p.read(a, int(sys.argv[3], 0) if len(sys.argv) > 3 else 64)
        for i in range(0, len(d), 16): print(f'{a + i:08X}  {d[i:i + 16].hex(" ")}')
    elif c == 'w32': p.w32(int(sys.argv[2], 16), int(sys.argv[3], 16))
    elif c == 'save': p.save(int(sys.argv[2]))
    elif c == 'load': p.load(int(sys.argv[2]))
    elif c == 'status': print(p.status())
