"""build/zwei_en.iso -> dist/zwei-ps2-en-VERSION.zip (xdelta patch + README), after applying the patch to check it.
usage: release.py VERSION"""
import hashlib, os, subprocess, sys, zipfile

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROM, ISO, PATCH, X = 'rom/zwei.iso', 'build/zwei_en.iso', 'dist/zwei_en.xdelta', ['xdelta3', '-B', '536870912']


def sha1(f): return hashlib.file_digest(f, 'sha1').hexdigest()


version = sys.argv[1]
assert sha1(open(ROM, 'rb')) == open('rom.sha1').read().split()[0], 'wrong ROM'
want = sha1(open(ISO, 'rb')); readme = open('README.md', encoding='utf-8').read()
assert want in readme, f'put the new ISO SHA-1 in README.md: {want}'
os.makedirs('dist', exist_ok=True)
subprocess.run([*X, '-e', '-9', '-S', 'djw', '-f', '-s', ROM, ISO, PATCH], check=True)
p = subprocess.Popen([*X, '-d', '-c', '-s', ROM, PATCH], stdout=subprocess.PIPE)    # piped: no room for a second ISO
h = hashlib.sha1()
while b := p.stdout.read(1 << 20): h.update(b)
assert p.wait() == 0 and h.hexdigest() == want, 'the patch does not rebuild the ISO'
out = f'dist/zwei-ps2-en-{version}.zip'
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    z.write(PATCH, os.path.basename(PATCH))
    z.writestr('README.md', readme.split('## Build from source')[0].replace(
        '(docs/media/', '(https://raw.githubusercontent.com/second-save/zwei-ps2-en/main/docs/media/'))
print(out, os.path.getsize(out), 'bytes, ISO sha1', want)
