"""R5900 disassembly of the Zwei!! ELF (capstone MIPS64 mode so daddu/sd/ld decode).
usage: re.py dis ADDR [COUNT] | re.py calls TARGET | re.py str ADDR
ELF: file offset = vaddr - 0x100000 + 0x80."""
import sys, struct, os
import capstone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ELF = os.environ.get('ZWEI_ELF', os.path.join(ROOT, 'work/iso/SLPM_656.63'))
BASE, HDR = 0x100000, 0x80
data = open(ELF, 'rb').read()
md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS64 + capstone.CS_MODE_LITTLE_ENDIAN)
md.skipdata = True


def off(addr): return addr - BASE + HDR


def dis(addr, count=40):
    code = data[off(addr):off(addr) + count * 4]
    for i in md.disasm(code, addr):
        note = ''
        if i.mnemonic == 'jal': note = ''
        print(f'{i.address:08X}  {i.mnemonic:8s} {i.op_str}{note}')


def calls(target):
    w = struct.pack('<I', 0x0C000000 | (target >> 2))
    j = struct.pack('<I', 0x08000000 | (target >> 2))
    for p in range(HDR, len(data) - 3, 4):
        if data[p:p + 4] in (w, j): print(f'{p - HDR + BASE:08X}')


def cstr(addr):
    p = off(addr); e = data.index(b'\0', p)
    return data[p:e].decode('cp932', 'replace')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'dis': dis(int(sys.argv[2], 16), int(sys.argv[3]) if len(sys.argv) > 3 else 40)
    elif cmd == 'calls': calls(int(sys.argv[2], 16))
    elif cmd == 'str': print(cstr(int(sys.argv[2], 16)))
