"""Step 3: copy the files as planned into the sorted folder. The sources are never changed, moved or deleted.

  python3 apply_plan.py --work WORK --dest "~/Pictures/Photos sorted"          # dry run: says what would happen
  python3 apply_plan.py --work WORK --dest "~/Pictures/Photos sorted" --go     # copy

- On a Mac, when source and destination are on the same disk, copies are APFS clones (no extra space used).
- Each copy is checked (same size) and written to WORK/copied.csv (source, target, size, reason, suggest).
- A name already taken gets ' (2)'; a Live clip gets the same new name as its picture.
- Stops before the disk gets too full (--min-free, default 10 GB). Resumable: run again to continue."""
import argparse, collections, csv, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import *

LOG_FIELDS = ['source', 'target', 'size', 'reason', 'suggest', 'when']


def copy(src, dst, clone):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if clone:
        r = subprocess.run(['cp', '-c', '-p', src, dst], capture_output=True)
        if r.returncode == 0: return
    shutil.copy2(src, dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--dest', required=True)
    ap.add_argument('--go', action='store_true', help='really copy (without it: dry run)')
    ap.add_argument('--min-free', type=float, default=10, help='GB that must stay free on the destination disk')
    a = ap.parse_args()
    gentle()
    dest = os.path.abspath(os.path.expanduser(a.dest))
    plan = [r for r in read_csv(os.path.join(a.work, 'plan.csv')) if r['action'] == 'copy']
    logp = os.path.join(a.work, 'copied.csv')
    done = {r['source'] for r in read_csv(logp)} if os.path.exists(logp) else set()
    todo = [r for r in plan if r['path'] not in done]
    todo.sort(key=lambda r: (r['reason'] == 'Live Photo clip', r['target']))   # pictures first, then their clips
    os.makedirs(dest, exist_ok=True) if a.go else None
    dest_dev = os.stat(dest).st_dev if os.path.exists(dest) else None
    clone_ok = sys.platform == 'darwin'
    need = sum(int(r['size']) for r in todo if not (clone_ok and dest_dev and os.stat(r['path']).st_dev == dest_dev))
    free = free_bytes(dest)
    say(f'{len(todo)} files to copy ({len(done)} done earlier). Needs about {gb(need)}; free now {gb(free)}.')
    if need > free - a.min_free * 1e9:
        say(f'Not enough space: keep at least {a.min_free:.0f} GB free. Free some space or copy to another disk.')
        if a.go: sys.exit(1)
    if not a.go:
        tops = collections.Counter(r['target'].split('/')[0] for r in todo)
        say('Dry run, nothing copied. Top folders: ' + ', '.join(f'{t} {n}' for t, n in tops.most_common(15)))
        return
    newname = {}                     # source path of a picture -> its final target (for its Live clip)
    for r in read_csv(logp) if os.path.exists(logp) else []: newname[r['source']] = r['target']
    new_log = not os.path.exists(logp)
    f = open(logp, 'a', newline='', encoding='utf-8')
    w = csv.DictWriter(f, LOG_FIELDS)
    if new_log: w.writeheader()
    bad, n, t0 = [], 0, time.time()
    for r in todo:
        if r['reason'] == 'Live Photo clip' and r['live_of'] in newname:
            pic = newname[r['live_of']]
            target = os.path.splitext(pic)[0] + os.path.splitext(r['target'])[1]
        else: target = r['target']
        full = os.path.join(dest, target)
        if os.path.exists(full) and os.path.getsize(full) == int(r['size']) and content_key(full, r['fmt'], int(r['size'])) == r['key'] and r['key'][0] in 'JM':
            pass                                          # this exact picture is already there
        else:
            full = free_name(full)
            if free_bytes(dest) - int(r['size']) < a.min_free * 1e9:
                say('Stopped: the disk is getting full.'); break
            try:
                copy(r['path'], full, clone_ok and os.stat(r['path']).st_dev == os.stat(dest).st_dev)
                if os.path.getsize(full) != int(r['size']): raise OSError('size differs after copying')
            except OSError as e:
                bad.append(f"{r['path']}: {e}"); continue
        rel = os.path.relpath(full, dest)
        newname[r['path']] = rel
        w.writerow(dict(source=r['path'], target=rel, size=r['size'], reason=r['reason'], suggest=r['suggest'],
                        when=time.strftime('%Y-%m-%d %H:%M:%S')))
        n += 1
        if n % 200 == 0: f.flush(); say(f'  {n} of {len(todo)} copied ({time.time() - t0:.0f} s)')
    f.close()
    say(f'Copied and checked {n} files. Problems: {len(bad)}')
    for b in bad[:20]: say('  ' + b)


if __name__ == '__main__':
    main()
