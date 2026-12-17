"""Mac only, read-only: find photos of documents (papers, receipts, letters, screens) among the photos with Apple's
built-in picture classifier. Writes WORK/review-documents.json for review.py, where the person sends the real
documents to a 'Documents' folder, deletes them, or leaves them. Nothing is moved here.

  python3 mac/documents.py --work WORK --root SORTED [--include REGEX]
  python3 review.py --work WORK --root SORTED --list WORK/review-documents.json

Groups from a real run of 14,500 photos: very likely (score >= 0.7), probably (>= 0.4), maybe (>= 0.15; many of
these are ordinary photos). The first run builds a small helper with swiftc (Xcode command line tools).
One photo at a time, processor only, background priority: about 0.3-1 s per photo. Resumable."""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from photolib import *

LABELS = ('document', 'printed_page', 'receipt', 'handwriting', 'text', 'envelope')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--include', default=r'^(18|19|20)\d\d(/|$)', help='regex on the path inside root (default: year folders)')
    a = ap.parse_args()
    if sys.platform != 'darwin': sys.exit('This step needs a Mac.')
    root = os.path.abspath(os.path.expanduser(a.root))
    exe = os.path.join(a.work, 'bin', 'find_documents')
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'find_documents.swift')
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src):
        os.makedirs(os.path.dirname(exe), exist_ok=True)
        say('Building the helper (once)...')
        r = subprocess.run(['swiftc', '-O', src, '-o', exe], capture_output=True, text=True)
        if r.returncode: sys.exit('Could not build it. Install the command line tools: xcode-select --install\n' + r.stderr[-800:])
    photos = [p for p in walk(root) if re.search(a.include, os.path.relpath(p, root).replace('\\', '/')) and sniff(p)[0] == 'photo']
    cache = os.path.join(a.work, 'documents-cache.tsv')
    say(f'Checking {len(photos)} photos (already done ones are skipped)...')
    subprocess.run(['taskpolicy', '-b', exe, cache], input=''.join(p + '\n' for p in photos), text=True)
    score = {}
    for line in open(cache, encoding='utf-8') if os.path.exists(cache) else []:
        path, _, labels = line.rstrip('\n').partition('\t')
        conf = dict((l.rsplit(':', 1)[0], float(l.rsplit(':', 1)[1])) for l in labels.split() if ':' in l)
        s = max([conf.get(k, 0) for k in LABELS] + [0])
        if conf.get('book', 0) >= 0.5: s = max(s, 0.15)
        score[path] = s
    groups = {'Very likely documents': [], 'Probably documents': [], 'Maybe (often ordinary photos)': []}
    for p in photos:
        s = score.get(p, 0)
        g = 'Very likely documents' if s >= 0.7 else 'Probably documents' if s >= 0.4 else 'Maybe (often ordinary photos)' if s >= 0.15 else None
        if g: groups[g].append(dict(id=os.path.relpath(p, root), kind='photo', default='', note=f'score {s:.2f}'))
    out = dict(title='Photos of documents? Select the real ones and send them to Documents (or Delete). The rest stay.',
               root=root, actions=[dict(label='Documents', folder='Documents')],
               groups=[dict(title=k, items=sorted(v, key=lambda i: i['id'])) for k, v in groups.items() if v])
    path = os.path.join(a.work, 'review-documents.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    say('Found: ' + ', '.join(f'{k} {len(v)}' for k, v in groups.items()) + f'. List: {path}')


if __name__ == '__main__':
    main()
