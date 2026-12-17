"""Find look-alike photos, read-only: resized, re-saved or chat-sent copies (default), or with
--same-folder --max-bits 8 also series shots taken one after another. Writes WORK/review-lookalikes.json
for review.py: in each group the best photo (most pixels, then biggest file) starts as Keep, the others as
Delete, and the person changes what they want on the page. Nothing is moved here.

  python3 lookalikes.py --work WORK --root SORTED [--include REGEX] [--exclude TEXT] [--max-bits 3] [--same-folder]

Needs a way to shrink pictures: Pillow (pip install pillow pillow-heif) or, on a Mac, the built-in 'sips'.
One photo at a time, low priority; fingerprints are cached, so it can be stopped and run again."""
import argparse, base64, collections, os, re, shutil, struct, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import *

try:
    from PIL import Image, ImageOps
    try:
        from pillow_heif import register_heif_opener; register_heif_opener()
    except ImportError: pass
except ImportError:
    Image = None
SIPS = shutil.which('sips')
EDGES = [round(i * 32 / 9) for i in range(10)]


def grid_pillow(path):
    with Image.open(path) as im:
        im.draft('RGB', (256, 256))
        im = ImageOps.exif_transpose(im).convert('RGB').resize((32, 32), Image.BILINEAR)
        return bytes(v for px in im.getdata() for v in px)


def grid_sips(path, tmp):
    if os.path.exists(tmp): os.remove(tmp)
    subprocess.run([SIPS, '-s', 'format', 'bmp', '-z', '32', '32', path, '--out', tmp], capture_output=True, timeout=180)
    b = open(tmp, 'rb').read()
    off = struct.unpack_from('<I', b, 10)[0]; w, h = struct.unpack_from('<ii', b, 18)
    bpp = struct.unpack_from('<H', b, 28)[0] // 8; row = (abs(w) * bpp + 3) // 4 * 4
    if (abs(w), abs(h)) != (32, 32) or bpp < 3: raise ValueError('unexpected preview')
    out = bytearray()
    for y in range(32):
        yy = 31 - y if h > 0 else y                     # BMP rows are stored bottom-up
        for x in range(32):
            p = off + yy * row + x * bpp
            out += bytes((b[p + 2], b[p + 1], b[p]))   # BGR -> RGB
    return bytes(out)


def dhash(rgb):
    """64-bit difference hash from the 32x32 grid (9x8 boxes), or None for flat pictures (all one colour)."""
    g = [sum(rgb[(y * 32 + x) * 3 + c] for c in range(3)) for y in range(32) for x in range(32)]
    box = [[sum(g[yy * 32 + xx] for yy in range(4 * y, 4 * y + 4) for xx in range(EDGES[x], EDGES[x + 1]))
            / (4 * (EDGES[x + 1] - EDGES[x])) for x in range(9)] for y in range(8)]
    flat = max(map(max, box)) - min(map(min, box)) < 90
    bits = 0
    for y in range(8):
        for x in range(8): bits = bits << 1 | (box[y][x] > box[y][x + 1])
    return None if flat else bits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--root', required=True, help='the sorted folder')
    ap.add_argument('--include', default=r'^(18|19|20)\d\d(/|$)', help='regex on the path inside root (default: year folders)')
    ap.add_argument('--exclude', action='append', default=[], metavar='TEXT', help='skip paths containing TEXT (e.g. a wedding folder the person keeps whole)')
    ap.add_argument('--max-bits', type=int, default=3, help='how different the fingerprints may be (3 = copies, 8 = series shots)')
    ap.add_argument('--same-folder', action='store_true', help='only compare photos in the same folder')
    a = ap.parse_args()
    if a.max_bits > 3 and not a.same_folder: sys.exit('Above 3 bits use --same-folder (comparing everything with everything would be too loose and slow).')
    if not Image and not SIPS: sys.exit('Needs Pillow (pip install pillow pillow-heif) or a Mac (sips).')
    gentle()
    root = os.path.abspath(os.path.expanduser(a.root))
    backend = 'pillow' if Image else 'sips'
    cache = os.path.join(a.work, f'lookalike-sig-{backend}.tsv')
    tmp = os.path.join(a.work, 'lookalike-tmp.bmp')
    photos = []
    for p in walk(root):
        rel = os.path.relpath(p, root)
        if not re.search(a.include, rel.replace('\\', '/')) or any(t in rel for t in a.exclude): continue
        if kind_by_ext(p) == 'photo' and sniff(p)[0] == 'photo': photos.append(p)
    sig = {}
    if os.path.exists(cache):
        for line in open(cache, encoding='utf-8'):
            f = line.rstrip('\n').split('\t')
            if len(f) == 7: sig[(f[0], f[1], f[2])] = f[3:]
    todo = [p for p in photos if (p, str(os.path.getsize(p)), str(int(os.path.getmtime(p)))) not in sig]
    say(f'{len(photos)} photos; {len(todo)} to read ({backend}).')
    t0 = time.time()
    with open(cache, 'a', encoding='utf-8') as out:
        for i, p in enumerate(todo, 1):
            k = (p, str(os.path.getsize(p)), str(int(os.path.getmtime(p))))
            try:
                fct = picture_facts(p, sniff(p)[1])
                w, h = fct['w'], fct['h']
                rgb = grid_pillow(p) if Image else grid_sips(p, tmp)
                hsh = dhash(rgb)
                val = [str(w * h), f'{w / h:.4f}' if w and h else '0', '-' if hsh is None else str(hsh), base64.b64encode(rgb).decode()]
            except Exception:
                val = ['0', '0', '-', '']
            sig[k] = val; out.write('\t'.join(list(k) + val) + '\n')
            if i % 250 == 0: out.flush(); say(f'  {i} of {len(todo)} ({time.time() - t0:.0f} s)')
    if os.path.exists(tmp): os.remove(tmp)

    lib = []
    for p in photos:
        v = sig.get((p, str(os.path.getsize(p)), str(int(os.path.getmtime(p)))))
        if v and v[2] != '-': lib.append((p, int(v[0]), float(v[1]), int(v[2]), base64.b64decode(v[3])))
    parent = list(range(len(lib)))
    def root_of(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def alike(x, y):
        if bin(x[3] ^ y[3]).count('1') > a.max_bits: return False
        if x[2] and y[2] and abs(x[2] - y[2]) > 0.03 * x[2]: return False
        if a.max_bits <= 3 and sum(abs(i - j) for i, j in zip(x[4], y[4])) / 3072 > 6: return False
        return True
    if a.same_folder:
        buckets = collections.defaultdict(list)
        for n, x in enumerate(lib): buckets[os.path.dirname(x[0])].append(n)
    else:
        buckets = collections.defaultdict(list)            # 4 bands of 16 bits: any pair within 3 bits shares a band
        for n, x in enumerate(lib):
            for k in range(4): buckets[(k, x[3] >> 16 * k & 0xFFFF)].append(n)
    for b in buckets.values():
        for i in range(len(b)):
            for j in range(i + 1, len(b)):
                m, n = b[i], b[j]
                if root_of(m) != root_of(n) and alike(lib[m], lib[n]): parent[root_of(n)] = root_of(m)
    g = collections.defaultdict(list)
    for n, x in enumerate(lib): g[root_of(n)].append(x)
    groups = []
    for v in g.values():
        if len(v) < 2: continue
        v.sort(key=lambda x: (x[1], os.path.getsize(x[0])), reverse=True)
        folders = sorted({os.path.dirname(os.path.relpath(x[0], root)) for x in v})
        groups.append(dict(title=' + '.join(folders), items=[dict(
            id=os.path.relpath(x[0], root), kind='photo', default='keep' if i == 0 else 'delete',
            note=f'{x[1] / 1e6:.1f} MP, {os.path.getsize(x[0]) / 1e6:.1f} MB' + (' + Live clip' if live_clips(x[0]) else ''))
            for i, x in enumerate(v)]))
    groups.sort(key=lambda gr: gr['title'])
    out = dict(title='Look-alike photos: the best one is kept, the others go to To delete. Click to change.',
               root=root, actions=[], groups=groups)
    path = os.path.join(a.work, 'review-lookalikes.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    say(f'{len(groups)} groups, {sum(len(x["items"]) - 1 for x in groups)} extra photos. List: {path}')


if __name__ == '__main__':
    main()
