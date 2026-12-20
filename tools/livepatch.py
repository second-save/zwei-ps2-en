"""Push the built ELF's code changes into the running game (PINE), for quick experiments without an ISO rebuild.
usage: livepatch.py            write every byte that differs between the original and build/ ELF"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pine import Pine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def push(p=None):
    p = p or Pine()
    a = open(os.path.join(ROOT, 'work/iso/SLPM_656.63'), 'rb').read()
    b = open(os.path.join(ROOT, 'build/SLPM_656.63'), 'rb').read()
    n = 0; i = 0x80
    while i < len(a):
        if a[i] != b[i]:
            j = i
            while j < len(a) and (a[j] != b[j] or a[j:j + 8] != b[j:j + 8]): j += 1
            p.write(i - 0x80 + 0x100000, b[i:j]); n += j - i; i = j
        else: i += 1
    return n


if __name__ == '__main__':
    print(push(), 'bytes written')
