"""Step 6: write the date of each photo's folder into the file itself, so the Photos app, iCloud, Google Photos
and other apps show the photos in the right order. Dry run unless --go.

  python3 write_dates.py --work WORK --root SORTED            # what would change
  python3 write_dates.py --work WORK --root SORTED --go       # change

- A date already inside that agrees with the folder (same year, and same month when the folder has one) is kept.
- Otherwise: the 15th of the folder's month (or 1 July for a year-only folder), 12:00, plus one second per file
  in name order so the photos keep their order. Photos: EXIF DateTimeOriginal, CreateDate, ModifyDate.
  Videos: QuickTime dates (stored in UTC, as the standard says) and Apple's CreationDate. Also the file's dates.
- Picture data is not re-compressed (exiftool only rewrites the date fields).
- Before a file is changed, a copy of it goes to WORK/before-dates/<time>/<same path> (on a Mac: an APFS clone).
- Needs exiftool (free): Mac 'brew install exiftool', Windows/Linux: https://exiftool.org
Log: WORK/dates-written.tsv (path, result, old date, new date)."""
import argparse, collections, os, re, shutil, subprocess, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import *

CAN_HOLD = {'jpeg', 'heic', 'png', 'tiff', 'webp', 'mov', 'mp4'}


def inside_date(p, kind, fmt):
    try:
        f = picture_facts(p, fmt) if kind == 'photo' else video_facts(p) if fmt in ('mov', 'mp4') else {}
    except Exception: return None
    return f.get('date')


class ExifTool:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe, '-stay_open', 'True', '-@', '-'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, encoding='utf-8')
        self.err = []; self.n = 0
        threading.Thread(target=lambda: [self.err.append(l.strip()) for l in self.p.stderr], daemon=True).start()

    def run(self, args):
        self.n += 1; mark = f'{{ready{self.n}}}'
        self.p.stdin.write('\n'.join(args) + f'\n-execute{self.n}\n'); self.p.stdin.flush()
        out = []
        while True:
            line = self.p.stdout.readline()
            if not line or line.strip() == mark: break
            out.append(line.strip())
        time.sleep(0.01)
        return '\n'.join(out)

    def close(self):
        try: self.p.stdin.write('-stay_open\nFalse\n'); self.p.stdin.flush(); self.p.wait(10)
        except Exception: self.p.kill()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--exiftool', default=shutil.which('exiftool') or 'exiftool')
    a = ap.parse_args()
    gentle()
    root = os.path.abspath(os.path.expanduser(a.root))
    byfolder = collections.defaultdict(list)
    for p in walk(root):
        rel = os.path.relpath(p, root)
        y, m = folder_date(rel)
        if not y: continue
        kind, fmt = sniff(p)
        if kind: byfolder[os.path.dirname(p)].append((p, rel, y, m, kind, fmt))
    todo, count = [], collections.Counter()
    for folder, files in byfolder.items():
        for order, (p, rel, y, m, kind, fmt) in enumerate(sorted(files, key=lambda x: x[0].lower())):
            old = inside_date(p, kind, fmt)
            if old and str(old.year) == y and (m is None or f'{old.month:02d}' == m): count['already right'] += 1; continue
            if wrong_ext(os.path.basename(p), kind, fmt): count['wrong file ending (skipped; rename first)'] += 1; continue
            s = order % 43200
            new = dt.datetime(int(y), int(m or 7), 15 if m else 1, 12 + s // 3600 % 12, s // 60 % 60, s % 60)
            how = 'date inside + file date' if fmt in CAN_HOLD else 'file date only (this format holds no date)'
            todo.append((p, rel, kind, fmt, old, new)); count[how] += 1
    say(f'{sum(count.values())} files in year folders: ' + '; '.join(f'{k} {v}' for k, v in count.items()))
    if not a.go: say('Dry run: nothing changed. Add --go to write.'); return
    if not todo: return
    if not shutil.which(a.exiftool) and not os.path.isfile(a.exiftool):
        sys.exit('exiftool is not installed. Mac: brew install exiftool. Windows/Linux: https://exiftool.org')
    safe = os.path.join(a.work, 'before-dates', time.strftime('%Y%m%d-%H%M%S'))
    et = ExifTool(a.exiftool); logp = os.path.join(a.work, 'dates-written.tsv'); res = collections.Counter()
    with open(logp, 'a', encoding='utf-8') as log:
        for i, (p, rel, kind, fmt, old, new) in enumerate(todo, 1):
            dst = os.path.join(safe, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
            if sys.platform == 'darwin' and subprocess.run(['cp', '-c', '-p', p, dst], capture_output=True).returncode == 0: pass
            else: shutil.copy2(p, dst)
            v = new.strftime('%Y:%m:%d %H:%M:%S')
            off = time.strftime('%z', time.localtime(time.mktime(new.timetuple())))   # this date's own offset (summer time!)
            vz = v + off[:3] + ':' + off[3:]
            args = ['-overwrite_original', '-m', f'-FileModifyDate={vz}']
            if sys.platform == 'darwin': args.append(f'-FileCreateDate={vz}')
            if fmt in ('mov', 'mp4'):
                args += ['-api', 'QuickTimeUTC=1'] + [f'-QuickTime:{t}={vz}' for t in
                         ('CreateDate', 'ModifyDate', 'TrackCreateDate', 'TrackModifyDate', 'MediaCreateDate', 'MediaModifyDate')]
                args.append(f'-Keys:CreationDate={vz}')
            elif fmt in CAN_HOLD:
                args += [f'-AllDates={v}']
            out = et.run(args + [p])
            got = inside_date(p, kind, fmt) if fmt in CAN_HOLD else None
            if fmt in CAN_HOLD and got and got.strftime('%Y-%m-%d %H:%M') == new.strftime('%Y-%m-%d %H:%M'): r = 'written'
            elif fmt not in CAN_HOLD and '1 image files updated' in out: r = 'file date only'
            else: r = 'failed'
            res[r] += 1
            log.write(f'{p}\t{r}\t{old or ""}\t{new}\n')
            if i % 200 == 0: log.flush(); say(f'  {i} of {len(todo)}')
    et.close()
    say(f'Done: ' + ', '.join(f'{k} {v}' for k, v in res.items()) + f'. Copies from before: {safe}')
    if et.err: say('exiftool said: ' + ' | '.join(et.err[:8]))


if __name__ == '__main__':
    main()
