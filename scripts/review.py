"""Step 4: a review page in the browser, on this computer only (http://127.0.0.1:PORT). The person decides and
Claude does not see the pictures. Choices are saved as they are made; NOTHING is moved until apply_review.py runs.

  python3 review.py --work WORK --root SORTED --folder "To check"            # undated photos, grouped by old folder
  python3 review.py --work WORK --root SORTED --folder "2023/08"             # keep-or-delete a busy month
  python3 review.py --work WORK --root SORTED --list WORK/review-lookalikes.json
  python3 review.py ... --action "Recipes=Screenshots/Recipes" --action "Documents=Documents"

On the page: click photos to select them (Shift-click: a range; 'Select all' per group), then Set date (year,
month if known), Delete (to 'To delete', never erased here), Keep, or send to one of the --action folders.
A suggested date takes one click. Undo. About --per-page photos per page, so the computer stays responsive.
Stop with Ctrl-C. The choices stay in WORK/decisions-<name>.json."""
import argparse, collections, hashlib, http.server, json, mimetypes, os, re, shutil, subprocess, sys, threading, time, urllib.parse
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
WEB_OK = {'jpeg', 'png', 'gif', 'webp'}
LOCK, THUMB_LOCK = threading.Lock(), threading.Lock()


def slug(s): return re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-').lower() or 'review'


def build_from_folder(root, folder, work, actions):
    """Groups = sub-folders of root/folder. Live clips are left out (they follow their picture)."""
    sugg = {}
    cp = os.path.join(work, 'copied.csv')
    if os.path.exists(cp):
        for r in read_csv(cp): sugg[r['target']] = r['suggest']
    groups = {}
    base = os.path.join(root, folder)
    for p in walk(base):
        kind = sniff(p)[0] or kind_by_ext(p)
        if not kind: continue
        if kind == 'video' and os.path.getsize(p) <= LIVE_CLIP_MAX:
            stem = os.path.splitext(p)[0]
            if any(os.path.exists(stem + e) for e in ('.jpg', '.JPG', '.jpeg', '.heic', '.HEIC', '.png', '.PNG')): continue
        rel = os.path.relpath(p, root)
        g = os.path.relpath(os.path.dirname(p), base)
        groups.setdefault(g, []).append(dict(id=rel, kind=kind, suggest=sugg.get(rel, ''), default='', note=''))
    out = []
    for g in sorted(groups):
        items = groups[g]
        common = collections.Counter(i['suggest'] for i in items if i['suggest']).most_common(1)
        gs = common[0][0] if common and common[0][1] * 2 >= len(items) else ''
        out.append(dict(title=folder if g == '.' else g, suggest=gs, items=items))
    return dict(title=f'Review: {folder}', root=root, actions=actions, groups=out)


class Review:
    def __init__(self, a):
        self.root = os.path.abspath(os.path.expanduser(a.root)); self.work = a.work
        actions = []
        for x in a.action:
            label, _, folder = x.partition('=')
            actions.append(dict(label=label, folder=folder or label))
        if a.list:
            self.data = json.load(open(a.list, encoding='utf-8'))
            self.data['actions'] = self.data.get('actions') or actions
            self.name = re.sub(r'^review-', '', os.path.splitext(os.path.basename(a.list))[0])
        else:
            self.data = build_from_folder(self.root, a.folder, a.work, actions)
            self.name = slug(a.folder)
        self.data['root'] = self.root
        self.items = [it for g in self.data['groups'] for it in g['items']]
        for n, it in enumerate(self.items): it['n'] = n
        self.ids = {it['id'] for it in self.items}
        self.allowed_moves = {'move:' + x['folder'] for x in self.data['actions']}
        json.dump(self.data, open(os.path.join(a.work, f'review-{self.name}.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        self.dpath = os.path.join(a.work, f'decisions-{self.name}.json')
        d = json.load(open(self.dpath, encoding='utf-8')) if os.path.exists(self.dpath) else {}
        self.decisions, self.undo = d.get('decisions', {}), d.get('undo', [])
        self.thumbs = os.path.join(a.work, 'thumbs'); os.makedirs(self.thumbs, exist_ok=True)

    def save(self):
        tmp = self.dpath + '.tmp'
        json.dump(dict(decisions=self.decisions, undo=self.undo[-200:]), open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
        os.replace(tmp, self.dpath)

    def state(self):
        groups = []
        for g in self.data['groups']:
            items = [dict(it, name=os.path.basename(it['id'])) for it in g['items'] if os.path.exists(os.path.join(self.root, it['id']))]
            if items: groups.append(dict(title=g['title'], suggest=g.get('suggest', ''), items=items))
        return dict(title=self.data['title'], actions=self.data['actions'], groups=groups, decisions=self.decisions, name=self.name)

    def decide(self, ids, st):
        ok = st in ('keep', 'delete', 'clear') or st in self.allowed_moves or re.fullmatch(r'date:(18|19|20)\d\d(-(0[1-9]|1[0-2]))?', st or '')
        if not ok: return 0
        before = {}
        for i in ids:
            if i not in self.ids: continue
            before[i] = self.decisions.get(i)
            if st == 'clear': self.decisions.pop(i, None)
            else: self.decisions[i] = st
        if before: self.undo.append(before); self.save()
        return len(before)

    def undo_last(self):
        if not self.undo: return 'Nothing to undo.'
        b = self.undo.pop()
        for i, v in b.items():
            if v is None: self.decisions.pop(i, None)
            else: self.decisions[i] = v
        self.save(); return f'Undone ({len(b)} photos).'

    def thumb(self, n, size):
        """A small JPEG preview, made one at a time. None when the browser should get the original."""
        it = self.items[n]; p = os.path.join(self.root, it['id'])
        st = os.stat(p)
        key = hashlib.sha1(f'{p}|{st.st_size}|{st.st_mtime_ns}|{size}'.encode()).hexdigest()
        out = os.path.join(self.thumbs, key + '.jpg')
        if os.path.exists(out): return out
        with THUMB_LOCK:
            if os.path.exists(out): return out
            try:
                if Image:
                    with Image.open(p) as im:
                        im.draft('RGB', (size, size)); im = ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((size, size))
                        im.save(out + '.tmp.jpg', 'JPEG', quality=75)
                elif SIPS:
                    subprocess.run([SIPS, '-s', 'format', 'jpeg', '-s', 'formatOptions', '70', '-Z', str(size), p, '--out', out + '.tmp.jpg'],
                                   capture_output=True, timeout=120)
                if os.path.exists(out + '.tmp.jpg'): os.replace(out + '.tmp.jpg', out); return out
            except Exception: pass
        return None

    def warm(self):
        """Make the previews in the background, one at a time, in page order."""
        for it in self.items:
            if it['kind'] == 'photo':
                try: self.thumb(it['n'], 360)
                except OSError: pass
                time.sleep(0.02)


PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>Photo review</title><style>
body{font:15px -apple-system,Segoe UI,sans-serif;margin:0;background:#f3f3f1;color:#222}
#bar{position:sticky;top:0;z-index:5;background:#fff;border-bottom:1px solid #ccc;padding:8px 14px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
button,select{font:inherit;padding:5px 11px;border-radius:7px;border:1px solid #999;background:#fff;cursor:pointer}
button:disabled{opacity:.4;cursor:default} .red{background:#b3261e;color:#fff;border-color:#b3261e}
.blue{background:#1d4f91;color:#fff;border-color:#1d4f91} .green{background:#1f6f43;color:#fff;border-color:#1f6f43}
.act{background:#5b3a8c;color:#fff;border-color:#5b3a8c} #msg{color:#1f6f43;font-weight:600}
#note{padding:6px 14px;color:#555;font-size:13px} h3{margin:18px 14px 6px;font-size:16px}
h3 .sm{font-weight:400;font-size:13px;margin-left:8px;color:#1d4f91;cursor:pointer;text-decoration:underline}
h3 .use{font-weight:400;font-size:13px;margin-left:8px;background:#5b3a8c;color:#fff;border-radius:6px;padding:2px 8px;cursor:pointer}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;padding:0 14px}
.t{position:relative;background:#fff;border:4px solid transparent;border-radius:7px;overflow:hidden;cursor:pointer;user-select:none}
.t img,.t video{width:100%;height:150px;object-fit:cover;display:block;background:#ddd}
.t .nm{font-size:11px;color:#555;padding:2px 5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.t .nt{font-size:11px;color:#777;padding:0 5px 3px}
.t.sel{border-color:#1d4f91} .t.sel::after{content:"✓";position:absolute;top:5px;left:6px;background:#1d4f91;color:#fff;border-radius:50%;width:22px;height:22px;text-align:center;line-height:22px;font-weight:700}
.t.del img,.t.del video{opacity:.35} .b{position:absolute;left:5px;bottom:38px;border-radius:5px;padding:1px 6px;font-size:12px;color:#fff}
.b.delete{background:#b3261e} .b.keep{background:#1f6f43} .b.date{background:#1d4f91} .b.move{background:#5b3a8c}
.z{position:absolute;top:5px;right:5px;background:#fffd;border-radius:5px;padding:0 6px;font-size:15px}
.chip{position:absolute;right:5px;bottom:38px;background:#fff;color:#5b3a8c;border:1px solid #5b3a8c;border-radius:5px;padding:0 5px;font-size:12px}
.chip:hover{background:#5b3a8c;color:#fff} .vid{position:absolute;top:58px;left:0;right:0;text-align:center;font-size:30px;color:#fff;text-shadow:0 0 6px #000;pointer-events:none}
#big{position:fixed;inset:0;background:#000e;display:none;z-index:9;align-items:center;justify-content:center}
#big img,#big video{max-width:96vw;max-height:94vh}
</style></head><body>
<div id="bar"><b id="ttl"></b>
<button id="prev">◀</button><span id="pg"></span><button id="next">▶</button>
<span id="cnt"></span> · <b id="nsel">0 selected</b> <button id="none">Select none</button>
<span>Date: <select id="yy"></select> <select id="mm"></select> <button class="blue" id="setd">Set date</button></span>
<button class="red" id="del">Delete</button><button class="green" id="keep">Keep</button>
<span id="acts"></span><button id="clr">Clear</button><button id="undo">Undo</button><span id="msg"></span></div>
<div id="note">Nothing is moved or deleted until you tell Claude “apply”. “Delete” only marks photos; they go to a “To delete” folder first.</div>
<div id="main">Loading…</div><div id="big"></div>
<script>
const $=i=>document.getElementById(i), MON=['','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const PER=__PER__; let S={}, pages=[], page=0, order=[], sel=new Set(), last=null;
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fmt=d=>{const [y,m]=d.split('-'); return m?MON[+m]+' '+y:y};
const yNow=new Date().getFullYear();
$('yy').innerHTML='<option value="">year</option>'+Array.from({length:yNow-1899},(_,i)=>`<option>${yNow-i}</option>`).join('');
$('mm').innerHTML='<option value="">month (if known)</option>'+MON.slice(1).map((m,i)=>`<option value="${String(i+1).padStart(2,'0')}">${m}</option>`).join('');
const post=(u,b)=>fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(r=>r.json());
function eff(it){return S.decisions[it.id]||it.default||''}
function badge(st){if(!st)return''; if(st==='delete')return'<span class="b delete">Delete</span>'; if(st==='keep')return'<span class="b keep">Keep</span>';
  if(st.startsWith('date:'))return`<span class="b date">📅 ${fmt(st.slice(5))}</span>`; return`<span class="b move">→ ${esc(st.slice(5))}</span>`}
function paginate(){pages=[]; let cur=[], n=0;
  for(const g of S.groups){for(let i=0;i<g.items.length;i+=PER){const part={...g,items:g.items.slice(i,i+PER),part:i?(' (continued)'):''};
      if(n&&n+part.items.length>PER){pages.push(cur);cur=[];n=0} cur.push(part); n+=part.items.length}}
  if(cur.length)pages.push(cur); if(page>=pages.length)page=Math.max(0,pages.length-1)}
function render(){const gs=pages[page]||[]; order=[]; let h='';
  gs.forEach((g,gi)=>{h+=`<h3>${esc(g.title)}${g.part} <span style="font-weight:400;color:#777">${g.items.length} items</span>
    <span class="sm" data-g="${gi}" data-do="all">Select all</span><span class="sm" data-g="${gi}" data-do="keepall">Keep all here</span>`;
    if(g.suggest)h+=`<span class="use" data-g="${gi}" data-do="useall">Use ${fmt(g.suggest)} for all here</span><span class="use" data-g="${gi}" data-do="usesel">Use ${fmt(g.suggest)} for the selected</span>`;
    h+='</h3><div class="grid">';
    for(const it of g.items){const k=order.length; order.push(it); const st=eff(it);
      const pic=it.kind==='video'?`<video muted preload="none" data-src="/file?n=${it.n}#t=0.5"></video><span class="vid">▶</span>`:`<img loading="lazy" src="/thumb?n=${it.n}">`;
      const chip=(!st&&it.suggest)?`<span class="chip" data-k="${k}">${fmt(it.suggest)}?</span>`:'';
      h+=`<div class="t${sel.has(it.id)?' sel':''}${st==='delete'?' del':''}" data-k="${k}">${pic}<span class="z" data-k="${k}">🔍</span>${badge(st)}${chip}<div class="nm">${esc(it.name)}</div>${it.note?`<div class="nt">${esc(it.note)}</div>`:''}</div>`}
    h+='</div>'});
  $('main').innerHTML=h||'<p style="padding:20px">Nothing left to review here.</p>';
  $('pg').textContent=` page ${pages.length?page+1:0} of ${pages.length} `; $('prev').disabled=page<=0; $('next').disabled=page>=pages.length-1;
  let tot=0,dec=0; for(const g of S.groups)for(const it of g.items){tot++; if(eff(it))dec++}
  $('cnt').textContent=`${dec} of ${tot} decided`; $('nsel').textContent=sel.size+' selected';
  const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){const v=e.target; v.src=v.dataset.src; v.preload='metadata'; io.unobserve(v)}}));
  document.querySelectorAll('video[data-src]').forEach(v=>io.observe(v))}
async function load(keep){S=await (await fetch('/api/state')).json(); $('ttl').textContent=S.title;
  $('acts').innerHTML=S.actions.map((a,i)=>`<button class="act" data-a="${i}">→ ${esc(a.label)}</button>`).join('');
  const ids=new Set(); S.groups.forEach(g=>g.items.forEach(it=>ids.add(it.id))); sel=new Set([...sel].filter(i=>ids.has(i)));
  const y=scrollY; paginate(); render(); if(keep)scrollTo(0,y)}
async function decide(ids,state,msg){if(!ids.length){$('msg').textContent='Select photos first.';return}
  const r=await post('/api/decide',{ids,state}); ids.forEach(i=>sel.delete(i)); await load(true); $('msg').textContent=msg||(r.n+' photos updated.')}
$('main').addEventListener('click',e=>{const t=e.target;
  if(t.classList.contains('z')){const it=order[+t.dataset.k], b=$('big');
    b.innerHTML=it.kind==='video'?`<video controls autoplay src="/file?n=${it.n}"></video>`:`<img src="/big?n=${it.n}">`; b.style.display='flex'; return}
  if(t.classList.contains('chip')){const it=order[+t.dataset.k]; decide([it.id],'date:'+it.suggest,'Date '+fmt(it.suggest)+' set.'); return}
  if(t.dataset.do){const g=(pages[page]||[])[+t.dataset.g]; const ids=g.items.map(i=>i.id);
    if(t.dataset.do==='all'){ids.forEach(i=>sel.add(i)); render()}
    else if(t.dataset.do==='keepall')decide(ids,'keep');
    else if(t.dataset.do==='useall')decide(ids,'date:'+g.suggest);
    else if(t.dataset.do==='usesel')decide([...sel],'date:'+g.suggest); return}
  const tile=t.closest('.t'); if(!tile)return; const k=+tile.dataset.k, id=order[k].id;
  if(e.shiftKey&&last!==null){const [a,b]=[Math.min(last,k),Math.max(last,k)]; for(let j=a;j<=b;j++)sel.add(order[j].id)}
  else sel.has(id)?sel.delete(id):sel.add(id);
  last=k; render()});
$('acts').addEventListener('click',e=>{const i=e.target.dataset.a; if(i===undefined)return; const a=S.actions[+i]; decide([...sel],'move:'+a.folder)});
$('big').onclick=()=>{$('big').style.display='none'; $('big').innerHTML=''};
$('none').onclick=()=>{sel.clear(); render()};
$('prev').onclick=()=>{page--; last=null; render(); scrollTo(0,0)}; $('next').onclick=()=>{page++; last=null; render(); scrollTo(0,0)};
$('setd').onclick=()=>{const y=$('yy').value, m=$('mm').value; if(!y){$('msg').textContent='Choose a year first.';return} decide([...sel],'date:'+y+(m?'-'+m:''))};
$('del').onclick=()=>decide([...sel],'delete'); $('keep').onclick=()=>decide([...sel],'keep'); $('clr').onclick=()=>decide([...sel],'clear');
$('undo').onclick=async()=>{const r=await post('/api/undo'); await load(true); $('msg').textContent=r.msg};
load();
</script></body></html>"""


def make_handler(rv, port, per_page):
    page = PAGE.replace('__PER__', str(per_page)).encode()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def send(self, body, kind, code=200, extra=()):
            self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Cache-Control', 'no-store')
            for k, v in extra: self.send_header(k, v)
            self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

        def local(self): return self.headers.get('Host') in (f'127.0.0.1:{port}', f'localhost:{port}')

        def item(self, q):
            try: n = int(q.get('n', ['-1'])[0])
            except ValueError: return None, None
            if not 0 <= n < len(rv.items): return None, None
            return n, os.path.join(rv.root, rv.items[n]['id'])

        def send_file(self, p):
            size = os.path.getsize(p); kind, fmt = sniff(p)
            ctype = {'jpeg': 'image/jpeg', 'png': 'image/png', 'gif': 'image/gif', 'webp': 'image/webp', 'mov': 'video/quicktime',
                     'mp4': 'video/mp4'}.get(fmt) or mimetypes.guess_type(p)[0] or 'application/octet-stream'
            if fmt == 'mov': ctype = 'video/mp4'          # lets Chrome play most phone videos
            start, end, code = 0, size - 1, 200
            m = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range', ''))
            if m and (m[1] or m[2]):
                if m[1]: start = int(m[1]); end = int(m[2]) if m[2] else size - 1
                else: start = max(0, size - int(m[2]))
                end = min(end, size - 1); code = 206
            self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(end - start + 1))
            if code == 206: self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.end_headers()
            with open(p, 'rb') as f:
                f.seek(start); left = end - start + 1
                while left > 0:
                    c = f.read(min(1 << 20, left))
                    if not c: break
                    try: self.wfile.write(c)
                    except (BrokenPipeError, ConnectionResetError): return
                    left -= len(c)

        def do_GET(self):
            if not self.local(): return self.send(b'', 'text/plain', 403)
            u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
            if u.path == '/': return self.send(page, 'text/html; charset=utf-8')
            if u.path == '/api/state': return self.send(json.dumps(rv.state(), ensure_ascii=False).encode(), 'application/json')
            if u.path in ('/thumb', '/big', '/file'):
                n, p = self.item(q)
                if p is None or not os.path.isfile(p): return self.send(b'', 'text/plain', 404)
                if u.path != '/file' and rv.items[n]['kind'] == 'photo':
                    t = rv.thumb(n, 360 if u.path == '/thumb' else 1600)
                    if t: return self.send(open(t, 'rb').read(), 'image/jpeg')
                    if sniff(p)[1] not in WEB_OK: return self.send(b'', 'text/plain', 404)
                return self.send_file(p)
            self.send(b'', 'text/plain', 404)

        def do_POST(self):
            if not self.local() or self.headers.get('Content-Type') != 'application/json': return self.send(b'', 'text/plain', 403)
            data = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
            with LOCK:
                if self.path == '/api/decide': r = dict(n=rv.decide(data.get('ids', []), data.get('state', '')))
                elif self.path == '/api/undo': r = dict(msg=rv.undo_last())
                else: return self.send(b'', 'text/plain', 404)
            self.send(json.dumps(r).encode(), 'application/json')
    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--work', required=True)
    ap.add_argument('--root', required=True, help='the sorted folder')
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--folder', help='a folder inside root to review (each sub-folder becomes a group)')
    src.add_argument('--list', help='a review list made by another step, e.g. WORK/review-lookalikes.json')
    ap.add_argument('--action', action='append', default=[], metavar='LABEL=FOLDER', help='extra button: send the selected to root/FOLDER')
    ap.add_argument('--port', type=int, default=8790)
    ap.add_argument('--per-page', type=int, default=120, help='photos per page (the browser slows down above a few hundred)')
    ap.add_argument('--open', action='store_true', help='open the page in the default browser')
    a = ap.parse_args()
    gentle()
    rv = Review(a)
    try: srv = http.server.ThreadingHTTPServer(('127.0.0.1', a.port), make_handler(rv, a.port, a.per_page))
    except OSError: sys.exit(f'Port {a.port} is busy: is another review page still running? Use --port.')
    threading.Thread(target=rv.warm, daemon=True).start()
    url = f'http://127.0.0.1:{a.port}/'
    say(f'Review "{rv.name}": {len(rv.items)} items. Open {url}  (choices: {rv.dpath}). Stop with Ctrl-C.')
    if a.open:
        import webbrowser; webbrowser.open(url)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == '__main__':
    main()
