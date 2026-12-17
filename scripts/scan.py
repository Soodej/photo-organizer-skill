"""Step 1, read-only: list every photo and video in one or more source folders.

  python3 scan.py --work WORK --source iphone="~/Desktop/iPhone export" --source disk="/Volumes/Old disk/Photos"
  (add --source library="~/Pictures/Photos sorted" when adding new photos to an already sorted folder)

For each file: what it really is, size, the best date and where it came from (with a trust level), camera,
pixels, screenshot signs and a key that recognises copies. Writes WORK/scan.csv and WORK/scan-summary.txt.
Opens files for reading only. Resumable: run it again and it continues. One file at a time, low priority."""
import argparse, collections, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import *

FIELDS = ['source', 'path', 'rel', 'name', 'kind', 'fmt', 'fix_ext', 'size', 'mtime', 'date', 'how', 'trust',
          'camera', 'pixels', 'screenshot', 'key', 'note']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True, help='folder for the lists this tool writes')
    ap.add_argument('--source', action='append', required=True, metavar='NAME=FOLDER')
    a = ap.parse_args()
    gentle()
    os.makedirs(a.work, exist_ok=True)
    out = os.path.join(a.work, 'scan.csv')
    sources = []
    for s in a.source:
        name, _, folder = s.partition('=') if '=' in s else (os.path.basename(s.rstrip('/')), '', s)
        folder = os.path.abspath(os.path.expanduser(folder))
        if not os.path.isdir(folder): sys.exit(f'Not a folder: {folder}')
        sources.append((name, folder))

    rows = read_csv(out) if os.path.exists(out) else []
    rows = [r for r in rows if os.path.exists(r['path'])]     # files moved or deleted since the last run
    seen = {(r['path'], r['size'], r['mtime']) for r in rows}
    other = collections.Counter(); errors = []; t0 = time.time(); new = 0
    for src, folder in sources:
        say(f'Reading {src}: {folder}')
        for p in walk(folder):
            name = os.path.basename(p)
            try:
                st = os.stat(p)
                if (p, str(st.st_size), str(int(st.st_mtime))) in seen: continue
                kind, fmt = sniff(p)
                if not kind:
                    kind = kind_by_ext(name)
                    if not kind:
                        other[name.rsplit('.', 1)[-1].lower() if '.' in name else '(none)'] += 1; continue
                r = dict(source=src, path=p, rel=os.path.relpath(p, folder), name=name, kind=kind, fmt=fmt,
                         size=st.st_size, mtime=int(st.st_mtime), fix_ext=wrong_ext(name, kind, fmt), note='')
                facts = {}
                try: facts = picture_facts(p, fmt) if kind == 'photo' else video_facts(p) if fmt in ('mov', 'mp4') else {}
                except Exception as e: r['note'] = f'could not read inside: {type(e).__name__}'
                d, how, trust = best_date(p, kind, fmt, facts)
                r.update(date=d.strftime('%Y-%m-%d %H:%M:%S') if d else '', how=how, trust=trust,
                         camera=facts.get('camera', ''), screenshot=facts.get('screenshot', ''),
                         pixels=facts.get('w', 0) * facts.get('h', 0) if facts.get('w') else '')
                if not r['screenshot'] and re.search(r'(?i)screen ?shot|schermafbeelding|bildschirmfoto|screen ?capture', name):
                    r['screenshot'] = 'name'
                r['key'] = content_key(p, fmt, st.st_size)
                rows.append(r); new += 1
                if new % 500 == 0:
                    write_csv(out, rows, FIELDS)
                    say(f'  {new} files read ({time.time() - t0:.0f} s)')
            except OSError as e: errors.append(f'{p}: {e}')

    # files without a picture key: same size -> compare the whole file
    bysize = collections.defaultdict(list)
    for r in rows:
        if (not r['key'] or r['key'][0] in 'UF') and int(r['size']): bysize[str(r['size'])].append(r)
    for same in bysize.values():
        if len(same) > 1:
            for r in same:
                if r['key'].startswith('F'): continue
                try: r['key'] = 'F' + full_hash(r['path'])
                except OSError as e: errors.append(f"{r['path']}: {e}")
    for r in rows:
        if not r['key']: r['key'] = 'U' + r['path']          # unique: no other file of its size
    write_csv(out, rows, FIELDS)

    # summary in plain words
    lines = [f'Scan of {len(rows)} photos and videos ({gb(sum(int(r["size"]) for r in rows))}). Nothing was changed.']
    for src, _ in sources:
        s = [r for r in rows if r['source'] == src]
        ph = sum(r['kind'] == 'photo' for r in s)
        lines.append(f'- {src}: {ph} photos, {len(s) - ph} videos, {gb(sum(int(r["size"]) for r in s))}')
    groups = collections.Counter(r['key'] for r in rows)
    extra = sum(n - 1 for n in groups.values() if n > 1)
    lines.append(f'- Exact copies (same picture or file twice or more): {extra} extra files')
    hows = collections.Counter((r['trust'], r['how']) for r in rows)
    lines.append('- Where the dates come from:')
    for (trust, how), n in sorted(hows.items(), key=lambda x: (-TRUST_ORDER.get(x[0][0], 0), -x[1])):
        lines.append(f'    {n:6}  {how or "no date at all"}  ({trust or "-"})')
    lines.append(f'- Screenshots: {sum(bool(r["screenshot"]) for r in rows)}')
    lines.append(f'- Wrong file endings (e.g. a photo named .MOV): {sum(bool(r["fix_ext"]) for r in rows)}')
    years = collections.Counter(r['date'][:4] for r in rows if r['trust'] in ('strong', 'medium'))
    lines.append('- Files per year (trusted dates): ' + ', '.join(f'{y} {n}' for y, n in sorted(years.items())))
    if other: lines.append('- Other files, not photos or videos (left alone): ' + ', '.join(f'{e} {n}' for e, n in other.most_common(12)))
    if errors: lines.append(f'- Could not read {len(errors)} files, e.g. ' + '; '.join(errors[:5]))
    open(os.path.join(a.work, 'scan-summary.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    say('\n'.join(lines)); say(f'List: {out}')


if __name__ == '__main__':
    main()
