"""Step 5: carry out the choices made on a review page. Dry run unless --go.

  python3 apply_review.py --work WORK --root SORTED --name to-check          # what would happen
  python3 apply_review.py --work WORK --root SORTED --name to-check --go     # do it

  (NAME is the part after 'review-' in WORK/review-NAME.json; review.py prints it.)

- Delete -> root/To delete/<same path>. Nothing is erased here: emptying 'To delete' is a separate step, only on a clear yes.
- Date YYYY or YYYY-MM -> root/YYYY/<name> or root/YYYY/MM/<name>.
- An extra action folder (review.py --action) -> root/<folder>/<name>.
- Keep -> stays where it is.
Live Photo clips move with their picture. A name already taken gets ' (2)'. Every move is written to
WORK/moves.csv with a batch number, so undo.py can put a whole batch back. Empty folders left behind are removed."""
import argparse, collections, csv, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import *


def next_batch(work):
    p = os.path.join(work, 'moves.csv')
    if not os.path.exists(p): return 1
    return max([int(r['batch']) for r in read_csv(p)] or [0]) + 1


def move_logged(src, dst, reason, batch, log):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst): raise OSError(f'target exists: {dst}')
    os.rename(src, dst)
    log.writerow(dict(batch=batch, src=src, dst=dst, reason=reason, when=time.strftime('%Y-%m-%d %H:%M:%S')))


def remove_empty(folder, root):
    while folder.startswith(root + os.sep) and os.path.isdir(folder):
        left = [n for n in os.listdir(folder) if n != '.DS_Store']
        if left: return
        try:
            if os.path.exists(os.path.join(folder, '.DS_Store')): os.remove(os.path.join(folder, '.DS_Store'))
            os.rmdir(folder)
        except OSError: return
        folder = os.path.dirname(folder)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--name', required=True)
    ap.add_argument('--go', action='store_true')
    a = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(a.root))
    data = json.load(open(os.path.join(a.work, f'review-{a.name}.json'), encoding='utf-8'))
    dp = os.path.join(a.work, f'decisions-{a.name}.json')
    dec = json.load(open(dp, encoding='utf-8')).get('decisions', {}) if os.path.exists(dp) else {}
    plan, count, missing = [], collections.Counter(), 0
    for g in data['groups']:
        for it in g['items']:
            st = dec.get(it['id']) or it.get('default') or ''
            if not st or st == 'keep': count['keep' if st else 'no answer'] += 1; continue
            src = os.path.join(root, it['id'])
            if not os.path.isfile(src): missing += 1; continue
            name = os.path.basename(src)
            if st == 'delete': dst, why = os.path.join(root, 'To delete', it['id']), 'deleted on the page'
            elif st.startswith('date:'):
                d = st[5:]; dst = os.path.join(root, d[:4], d[5:7], name) if len(d) == 7 else os.path.join(root, d[:4], name)
                why = 'date chosen on the page: ' + d
            elif st.startswith('move:'): dst, why = os.path.join(root, st[5:], name), 'sent on the page to ' + st[5:]
            else: continue
            if os.path.dirname(dst) == os.path.dirname(src): count['already there'] += 1; continue
            plan.append((src, dst, why, st.split(':')[0])); count[st.split(':')[0]] += 1
    say(f'{len(plan)} to move: ' + ', '.join(f'{k} {v}' for k, v in count.items()) + (f'; {missing} no longer there (skipped)' if missing else ''))
    if not a.go: say('Dry run: nothing moved. Add --go to do it.'); return
    batch = next_batch(a.work); lp = os.path.join(a.work, 'moves.csv'); new = not os.path.exists(lp)
    n, bad, folders = 0, [], set()
    with open(lp, 'a', newline='', encoding='utf-8') as f:
        log = csv.DictWriter(f, ['batch', 'src', 'dst', 'reason', 'when'])
        if new: log.writeheader()
        for src, dst, why, kind in plan:
            try:
                clips = live_clips(src) if sniff(src)[0] == 'photo' else []
                dst = free_name(dst)
                move_logged(src, dst, why, batch, log)
                for c in clips:
                    move_logged(c, free_name(os.path.splitext(dst)[0] + os.path.splitext(c)[1]), why + ' (Live clip)', batch, log)
                folders.add(os.path.dirname(src)); n += 1
            except OSError as e: bad.append(f'{src}: {e}')
            f.flush()
    for d in sorted(folders, key=len, reverse=True): remove_empty(d, root)
    say(f'Batch {batch}: moved {n} photos/videos (with their Live clips). Problems: {len(bad)}. Undo: python3 undo.py --work WORK --root ROOT --batch {batch} --go')
    for b in bad[:20]: say('  ' + b)


if __name__ == '__main__':
    main()
