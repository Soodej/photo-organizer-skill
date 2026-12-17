"""Put back a batch of moves made by apply_review.py (default: the last batch). Dry run unless --go.

  python3 undo.py --work WORK --root SORTED [--batch N] [--go]

A file is moved back only if it is still where it was put and its old place is free. The undo is logged too."""
import argparse, csv, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from photolib import read_csv, say
from apply_review import remove_empty


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', required=True)
    ap.add_argument('--batch', type=int)
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--root', help='the sorted folder: folders left empty there are removed')
    a = ap.parse_args()
    lp = os.path.join(a.work, 'moves.csv')
    rows = read_csv(lp) if os.path.exists(lp) else []
    batches = sorted({int(r['batch']) for r in rows if not r['reason'].startswith('undo')})
    if not batches: sys.exit('No moves to undo.')
    b = a.batch or batches[-1]
    todo = [r for r in rows if int(r['batch']) == b and not r['reason'].startswith('undo')][::-1]
    ok = [r for r in todo if os.path.exists(r['dst']) and not os.path.exists(r['src'])]
    if a.root: a.root = os.path.abspath(os.path.expanduser(a.root))
    say(f'Batch {b}: {len(todo)} moves, {len(ok)} can be put back.')
    if not a.go: say('Dry run: add --go.'); return
    with open(lp, 'a', newline='', encoding='utf-8') as f:
        log = csv.DictWriter(f, ['batch', 'src', 'dst', 'reason', 'when'])
        for r in ok:
            os.makedirs(os.path.dirname(r['src']), exist_ok=True)
            os.rename(r['dst'], r['src'])
            log.writerow(dict(batch=b, src=r['dst'], dst=r['src'], reason=f'undo of batch {b}', when=time.strftime('%Y-%m-%d %H:%M:%S')))
    if a.root:
        for d in sorted({os.path.dirname(r['dst']) for r in ok}, key=len, reverse=True): remove_empty(d, a.root)
    say(f'Put back {len(ok)} files.')


if __name__ == '__main__':
    main()
