"""Step 2, read-only: decide where each file goes. Nothing is copied or moved.

  python3 plan.py --work WORK --dest "~/Pictures/Photos sorted"
      [--trust medium|strong] [--folder-date "Wedding Ali=2024-07"] [--keep-together "Wedding Ali"]
      [--library library] [--bulk 30]

Rules (learned on a real 20,000-photo project):
- Exact copies: only one is copied (best date, then most pixels, then biggest file).
- Trusted date -> YYYY/MM. Only a weak date (when it was saved) or none -> 'To check/<why>/<old folder>',
  with a suggested date for the review page.
- Many weak or medium dates on one day = a save, download or import day, not when the photos were taken.
- Camera clock never set (1 January, 00:00) -> To check.
- A year in the folder name that differs from the camera's year -> To check (camera clocks are often wrong).
- --folder-date TEXT=YYYY[-MM]: every file in folders whose path contains TEXT gets that date
  (a camera with a wrong clock, scans that carry the scan date, an event folder the user dates).
- --keep-together TEXT: such a folder stays as it is inside its month: YYYY/MM/<folder>/... (e.g. a wedding).
- Live Photo clips go with their picture. Screenshots go to Screenshots/<year>.
- --library NAME: the scan source that is the existing sorted folder; its photos are never copied again.
Writes WORK/plan.csv, WORK/plan-summary.txt and, with a library, WORK/better-dates.csv."""
import argparse, collections, datetime as dt, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import *
from scan import FIELDS as SCAN_FIELDS

FIELDS = SCAN_FIELDS + ['action', 'target', 'reason', 'suggest', 'live_of', 'same_as']
GENERIC = re.compile(r'(?i)^(\d{3}APPLE|\d{3}[A-Z_]{5}|DCIM|Camera|Pictures|Photos?|Downloads?|Images?|New folder|Untitled.*|\d{4}(-\d\d)?(-\d\d)?)$')
WEAK_WHY = {'photos-app': 'Only the day it was saved', 'saved-name': 'Only the day it was saved',
            'file-date': 'Only the file date', 'takeout-upload': 'Only the upload day'}


def folder_label(row):
    parts = os.path.dirname(row['rel']).replace('\\', '/').split('/')
    parts = [p for p in parts if p]
    if not parts: return row['source']
    if GENERIC.match(parts[-1]) and len(parts) > 1: return f'{parts[-2]} - {parts[-1]}'
    return parts[-1]


def name_year(folder_rel):
    """A year written in a folder name. Persian (solar hijri) years 1330-1420 are turned into Gregorian (+621)."""
    for part in reversed(folder_rel.replace('\\', '/').split('/')):
        ys = {int(y) for y in re.findall(r'(?<!\d)(19[5-9]\d|20[0-4]\d)(?!\d)', part)}
        ys |= {int(y) + 621 for y in re.findall(r'(?<!\d)(13[3-9]\d|14[01]\d)(?!\d)', part)}
        if len(ys) == 1: return ys.pop()
        if ys: return None            # 'Trip 2019-2021': no single year
    return None


def photo_number(name):
    m = re.match(r'(?i)^(?:IMG|DSC|DSCN|DSCF|P|MVI|MOV|VID|_MG|_DSC|DSC_|SAM|CIMG|PICT|KIF)_?E?(\d{3,5})\b', name)
    return int(m[1]) if m else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--dest', required=True, help='the new sorted folder (not created here)')
    ap.add_argument('--trust', choices=['medium', 'strong'], default='medium',
                    help='lowest date trust that goes straight into year/month (default medium)')
    ap.add_argument('--folder-date', action='append', default=[], metavar='TEXT=YYYY[-MM]')
    ap.add_argument('--keep-together', action='append', default=[], metavar='TEXT')
    ap.add_argument('--library', default='library', help='scan source name of the existing sorted folder')
    ap.add_argument('--bulk', type=int, default=30, help='this many weak/medium dates on one day = a save day')
    a = ap.parse_args()
    rows = read_csv(os.path.join(a.work, 'scan.csv'))
    for r in rows:
        r.update(action='', target='', reason='', suggest='', live_of='', same_as='')
        r['size'] = int(r['size']); r['pixels'] = int(r['pixels'] or 0)
    overrides = []
    for x in a.folder_date:
        text, _, ym = x.rpartition('=')
        if not re.fullmatch(r'\d{4}(-\d\d)?', ym): sys.exit(f'--folder-date needs TEXT=YYYY or TEXT=YYYY-MM, got {x}')
        overrides.append((text, ym))
    rank = lambda r: (TRUST_ORDER.get(r['trust'], 0), r['pixels'], r['size'], -len(r['path']))

    # 1. exact copies
    better = []
    groups = collections.defaultdict(list)
    for r in rows: groups[r['key']].append(r)
    for g in groups.values():
        libs = [r for r in g if r['source'] == a.library]
        for r in libs: r['action'] = 'library'
        if libs:
            lib = libs[0]; ly, lm = folder_date(lib['rel'])
            for r in g:
                if r in libs: continue
                r['action'], r['same_as'] = 'in-library', lib['rel']
                if r['trust'] == 'strong' and ly and r['date'][:4] != ly:
                    better.append(dict(library_file=lib['rel'], its_folder=f'{ly}/{lm or ""}', new_date=r['date'], how=r['how'], note='year differs: ask'))
                elif r['trust'] == 'strong' and ly and r['date'][5:7] != lm:
                    better.append(dict(library_file=lib['rel'], its_folder=f'{ly}/{lm or ""}', new_date=r['date'], how=r['how'], note='same year, more exact month'))
            continue
        g.sort(key=rank, reverse=True)
        for r in g[1:]: r['action'], r['same_as'] = 'copy-of', g[0]['path']

    # 2. Live Photo clips: a short video with the same name as a picture in the same folder
    pics = {(os.path.dirname(r['path']), os.path.splitext(r['name'])[0].lower()): r for r in rows if r['kind'] == 'photo'}
    for r in rows:
        if r['kind'] == 'video' and r['size'] <= LIVE_CLIP_MAX:
            p = pics.get((os.path.dirname(r['path']), os.path.splitext(r['name'])[0].lower()))
            if p: r['live_of'] = p['path']

    # 3. clues per folder
    trusted = lambda r: r['trust'] in ('strong', 'medium')
    byfolder = collections.defaultdict(list)
    for r in rows: byfolder[(r['source'], os.path.dirname(r['rel']))].append(r)
    hint = {}
    for f, rs in byfolder.items():
        ys = collections.Counter(r['date'][:4] for r in rs if trusted(r))
        if sum(ys.values()) >= 5 and ys.most_common(1)[0][1] / sum(ys.values()) >= 0.8: hint[f] = ys.most_common(1)[0][0]
    bulk = collections.Counter(r['date'][:10] for r in rows if r['date'] and r['trust'] != 'strong' and r['action'] not in ('library', 'in-library'))
    bulk_days = {d for d, n in bulk.items() if n >= a.bulk}

    def number_clue(r):
        n = photo_number(r['name'])
        if n is None: return ''
        near = sorted(r2['date'][:10] for r2 in byfolder[(r['source'], os.path.dirname(r['rel']))]
                      if r2 is not r and r2['kind'] == r['kind'] and r2['trust'] == 'strong'
                      and photo_number(r2['name']) is not None and abs(photo_number(r2['name']) - n) <= 25)
        if len(near) < 2: return ''
        first, last = dt.date.fromisoformat(near[0]), dt.date.fromisoformat(near[-1])
        return near[len(near) // 2][:7] if (last - first).days <= 45 else ''

    def kept_folder(r):
        for text in a.keep_together:
            parts = r['rel'].replace('\\', '/').split('/')
            for i, part in enumerate(parts[:-1]):
                if text in part: return (r['source'], '/'.join(parts[:i + 1])), '/'.join(parts[i:])
        return None, None
    kept_month = {}
    for r in rows:
        k, _ = kept_folder(r)
        if k: kept_month.setdefault(k, []).append(r)
    for k, rs in kept_month.items():
        ov = next((ym for text, ym in overrides if any(text in x for x in k[1].split('/'))), None)
        ms = collections.Counter(r['date'][:7] for r in rs if r['trust'] == 'strong')
        kept_month[k] = ov or (ms.most_common(1)[0][0] if ms else '')

    # 4. a target for every file that will be copied
    for r in rows:
        if r['action'] or r['live_of']: continue
        r['action'] = 'copy'
        name = os.path.splitext(r['name'])[0] + r['fix_ext'] if r['fix_ext'] else r['name']
        fkey = (r['source'], os.path.dirname(r['rel']))
        label = folder_label(r)
        date, trust, how = r['date'], r['trust'], r['how']
        ov = next((ym for text, ym in overrides if text in os.path.dirname(r['rel'])), None)
        if ov: date, trust, how = ov + ('-15' if len(ov) == 7 else '-07-01'), 'given', 'folder-date'
        k, sub = kept_folder(r)
        if k and kept_month.get(k):
            ym = kept_month[k]
            r['target'] = f'{ym[:4]}/{ym[5:7]}/{sub}' if len(ym) == 7 else f'{ym[:4]}/{sub}'
            if r['fix_ext']: r['target'] = os.path.splitext(r['target'])[0] + r['fix_ext']
            r['reason'] = 'kept together'; continue
        if r['screenshot']:
            r['target'] = f'Screenshots/{date[:4]}/{name}' if date and trust != 'weak' else f'Screenshots/No date/{name}'
            r['reason'] = 'screenshot'; continue
        sure = trust == 'given' or trust == 'strong' or (trust == 'medium' and a.trust == 'medium')
        ny = name_year(os.path.dirname(r['rel']))
        if date and sure:
            d = date[:10]
            if trust == 'strong' and date[5:16] == '01-01 00:00':
                why, sug = 'Camera clock not set', str(ny or hint.get(fkey, ''))
            elif trust != 'given' and trust != 'strong' and d in bulk_days:
                why, sug = f'Many on one day ({d})', number_clue(r) or (str(ny) if ny else '') or date[:7]
            elif trust != 'given' and ny and abs(int(date[:4]) - ny) >= 1 and not (int(date[:4]) - ny == 1 and date[5:7] in ('01', '02', '03')):
                why, sug = 'Date clash with folder name', str(ny)
            else:
                ym = date[:7] if how != 'folder-date' or len(ov) == 7 else date[:4]
                r['target'] = f'{ym[:4]}/{ym[5:7]}/{name}' if len(ym) == 7 else f'{ym[:4]}/{name}'
                r['reason'] = how; continue
            r['target'], r['reason'], r['suggest'] = f'To check/{why}/{label}/{name}', why, sug; continue
        why = WEAK_WHY.get(how, 'Date from name only' if date else 'No date')
        r['suggest'] = number_clue(r) or (str(ny) if ny else '') or hint.get(fkey, '') or (date[:7] if date else '')
        r['target'], r['reason'] = f'To check/{why}/{label}/{name}', why

    # Live clips follow their picture
    bypath = {r['path']: r for r in rows}
    for r in rows:
        if not r['live_of']: continue
        p = bypath[r['live_of']]
        if p['action'] == 'copy':
            r['action'], r['reason'] = 'copy', 'Live Photo clip'
            r['target'] = os.path.splitext(p['target'])[0] + os.path.splitext(r['name'])[1]
        else: r['action'], r['reason'] = ('library' if p['action'] == 'library' else 'skip'), 'Live clip of a picture that is not copied'

    # 5. check that two copies do not get the same target name
    seen = collections.Counter(r['target'].lower() for r in rows if r['action'] == 'copy')
    clashes = sum(n - 1 for n in seen.values() if n > 1)

    write_csv(os.path.join(a.work, 'plan.csv'), rows, FIELDS)
    if better: write_csv(os.path.join(a.work, 'better-dates.csv'), better, ['library_file', 'its_folder', 'new_date', 'how', 'note'])
    c = [r for r in rows if r['action'] == 'copy']
    tops = collections.Counter('year/month folders' if re.match(r'\d{4}/', r['target']) else r['target'].split('/')[0] for r in c)
    lines = ['Plan (nothing has been copied yet):',
             f'- Will be copied: {len(c)} files, {gb(sum(r["size"] for r in c))} '
             f'(free on the destination disk now: {gb(free_bytes(os.path.expanduser(a.dest)))})']
    for t, n in tops.most_common(): lines.append(f'    {n:6}  {t}')
    lines.append(f'- Exact copies not copied again: {sum(r["action"] == "copy-of" for r in rows)}')
    if any(r['action'] == 'in-library' for r in rows):
        lines.append(f'- Already in the sorted folder: {sum(r["action"] == "in-library" for r in rows)}'
                     + (f' ({len(better)} of them carry a different date: see better-dates.csv)' if better else ''))
    lines.append(f'- Live Photo clips kept with their picture: {sum(r["reason"] == "Live Photo clip" for r in rows)}')
    why = collections.Counter(r['reason'] for r in c if r['target'].startswith('To check'))
    if why:
        lines.append('- "To check" (you decide on a review page), why:')
        for w, n in why.most_common(): lines.append(f'    {n:6}  {w}')
    if bulk_days: lines.append('- Days with many saved (not taken) dates: ' + ', '.join(sorted(bulk_days)[:12]))
    years = collections.Counter(r['target'][:4] for r in c if re.match(r'\d{4}/', r['target']))
    lines.append('- Per year: ' + ', '.join(f'{y} {n}' for y, n in sorted(years.items())))
    if clashes: lines.append(f'- {clashes} files share a name in the same folder; they get "(2)" when copied')
    open(os.path.join(a.work, 'plan-summary.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    say('\n'.join(lines))


if __name__ == '__main__':
    main()
