"""Check a backup byte by byte: every file in SOURCE must be in COPY with exactly the same content. Read-only.

  python3 verify_copy.py SOURCE COPY [--report FILE]

Use it after copying the sorted folder to a backup disk, and before deleting anything anywhere.
Slow on purpose (it reads everything twice); on a Mac run it as: caffeinate -ims python3 verify_copy.py ...
so the disk is not put to sleep halfway (a sleeping external disk can disappear)."""
import argparse, hashlib, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import gentle, say


def same(a, b):
    with open(a, 'rb') as f, open(b, 'rb') as g:
        while True:
            x, y = f.read(1 << 22), g.read(1 << 22)
            if x != y: return False
            if not x: return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source'); ap.add_argument('copy'); ap.add_argument('--report')
    a = ap.parse_args()
    gentle()
    src, cp = (os.path.abspath(os.path.expanduser(x)) for x in (a.source, a.copy))
    files = [os.path.join(r, f) for r, _, fs in os.walk(src) for f in fs if f != '.DS_Store' and not f.startswith('._')]
    missing, different, t0, total = [], [], time.time(), 0
    for i, p in enumerate(files, 1):
        q = os.path.join(cp, os.path.relpath(p, src))
        try:
            if not os.path.isfile(q): missing.append(p)
            elif os.path.getsize(p) != os.path.getsize(q) or not same(p, q): different.append(p)
            total += os.path.getsize(p)
        except OSError as e: different.append(f'{p} ({e})')
        if i % 500 == 0: say(f'  {i} of {len(files)} checked, {total / 1e9:.0f} GB, problems {len(missing) + len(different)} ({time.time() - t0:.0f} s)')
    say(f'Checked {len(files)} files ({total / 1e9:.1f} GB): missing in the copy {len(missing)}, different {len(different)}.')
    if a.report:
        open(a.report, 'w', encoding='utf-8').write(''.join(f'missing\t{p}\n' for p in missing) + ''.join(f'different\t{p}\n' for p in different))
    for p in (missing + different)[:20]: say('  ' + p)
    if not missing and not different: say('The copy is complete and identical.')


if __name__ == '__main__':
    main()
