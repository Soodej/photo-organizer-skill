"""Shared helpers for the photo-organizer scripts. Python 3.8+, standard library only.
Everything in this file only READS files; nothing here changes, moves or deletes anything."""
import csv, datetime as dt, hashlib, json, os, re, struct, sys, time

PHOTO_EXT = set('jpg jpeg jpe heic heif hif avif png gif tif tiff bmp webp dng cr2 cr3 crw nef nrw arw srf sr2 orf rw2 raf pef srw x3f'.split())
VIDEO_EXT = set('mov qt mp4 m4v avi mkv 3gp 3g2 mts m2ts wmv asf mpg mpeg mpe vob flv webm dv'.split())
SKIP_DIRS = {'To delete', '$RECYCLE.BIN', 'System Volume Information', '.Trashes', '.Spotlight-V100', '.fseventsd'}
LIBRARY_PACKAGES = ('.photoslibrary', '.photolibrary', '.aplibrary', '.lrdata', '.migratedphotolibrary')
LIVE_CLIP_MAX = 15_000_000      # a Live Photo clip is a short video (about 3 s) next to its picture
REAL_EXT = dict(jpeg='.jpg', png='.png', gif='.gif', bmp='.bmp', webp='.webp', heic='.heic', tiff='.tif',
                mov='.mov', mp4='.mp4', avi='.avi', mkv='.mkv')
TRUST_ORDER = {'strong': 3, 'medium': 2, 'weak': 1, '': 0}


def gentle():
    """Lower this process's priority. Fast parallel picture work once froze and restarted a laptop."""
    try: os.nice(10)
    except (AttributeError, OSError): pass


def walk(top):
    """File paths under top, in name order. Skips hidden and system files, 'To delete' and photo-app library packages."""
    for root, dirs, files in os.walk(top):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in SKIP_DIRS
                         and not d.lower().endswith(LIBRARY_PACKAGES))
        for f in sorted(files):
            if not f.startswith(('.', '~$')) and f not in ('Thumbs.db', 'desktop.ini'):
                yield os.path.join(root, f)


def kind_by_ext(name):
    e = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    return 'photo' if e in PHOTO_EXT else 'video' if e in VIDEO_EXT else ''


def sniff(path):
    """What the file really is, from its first bytes: (kind, format). Names lie: '.MOV' files that are photos
    and '.jpg' files that are WebP or HEIC are common in downloads."""
    try:
        with open(path, 'rb') as f: b = f.read(32)
    except OSError: return '', ''
    if b[:3] == b'\xff\xd8\xff': return 'photo', 'jpeg'
    if b[:8] == b'\x89PNG\r\n\x1a\n': return 'photo', 'png'
    if b[:4] == b'GIF8': return 'photo', 'gif'
    if b[:2] == b'BM': return 'photo', 'bmp'
    if b[:4] == b'RIFF' and b[8:12] == b'WEBP': return 'photo', 'webp'
    if b[:4] == b'RIFF' and b[8:12] == b'AVI ': return 'video', 'avi'
    if b[:4] in (b'II*\x00', b'MM\x00*', b'IIRO', b'IIU\x00') or b[:8] == b'FUJIFILM': return 'photo', 'tiff'
    if b[4:8] == b'ftyp':
        brand = b[8:12]
        if brand in (b'heic', b'heix', b'heim', b'heis', b'hevc', b'hevx', b'mif1', b'msf1', b'avif', b'avis', b'crx '):
            return 'photo', 'heic'
        return 'video', 'mov' if brand == b'qt  ' else 'mp4'
    if b[4:8] in (b'moov', b'mdat', b'wide', b'free', b'skip', b'pnot'): return 'video', 'mov'
    if b[:4] == b'\x1aE\xdf\xa3': return 'video', 'mkv'
    if b[:4] in (b'\x00\x00\x01\xba', b'\x00\x00\x01\xb3'): return 'video', 'mpeg'
    if b[:4] == b'0&\xb2u': return 'video', 'wmv'
    return '', ''


def wrong_ext(name, kind, fmt):
    """The right extension when the name does not fit the content (photo named as video, WebP named .jpg ...), else ''."""
    e = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
    if not fmt or fmt not in REAL_EXT: return ''
    if kind and kind_by_ext(name) and kind != kind_by_ext(name): return REAL_EXT[fmt]
    ok = dict(jpeg={'jpg', 'jpeg', 'jpe'}, png={'png'}, gif={'gif'}, webp={'webp'}, heic={'heic', 'heif', 'hif', 'avif'})
    if fmt in ok and kind_by_ext(name) == 'photo' and e not in ok[fmt] and e in {x for s in ok.values() for x in s}:
        return REAL_EXT[fmt]
    return ''


def make_dt(y, mo, d, h=12, mi=0, s=0, earliest=1990):
    """A datetime, or None when impossible, too early for a digital file, or in the future."""
    try: x = dt.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0))
    except (ValueError, TypeError): return None
    return x if earliest <= x.year and x <= dt.datetime.now() + dt.timedelta(days=1) else None


# ---------- dates and facts inside pictures ----------

def _tiff(b, o):
    """Tags from an EXIF/TIFF block at b[o]: camera dates (0x9003, 0x9004), make, model, comment."""
    e = '<' if b[o:o + 2] == b'II' else '>'
    out = {}
    def ifd(p, depth):
        if p < 0 or p + 2 > len(b): return
        for i in range(min(struct.unpack_from(e + 'H', b, p)[0], 400)):
            q = p + 2 + 12 * i
            if q + 12 > len(b): return
            tag, typ, n, v = struct.unpack_from(e + 'HHII', b, q)
            if tag == 0x8769 and depth == 0: ifd(o + v, 1)
            elif tag in (0x9003, 0x9004, 0x010F, 0x0110, 0x9286) and typ in (2, 7):
                out[tag] = b[q + 8:q + 8 + n] if n <= 4 else b[o + v:o + v + min(n, 300)]
    ifd(o + struct.unpack_from(e + 'I', b, o + 4)[0], 0)
    return out

XMP_DATE = re.compile(rb'(?:exif:DateTimeOriginal|photoshop:DateCreated|xmp:CreateDate)(?:>|=")(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d)(?::(\d\d))?)?')
SCREEN_SIZES = {(640, 960), (640, 1136), (750, 1334), (1242, 2208), (1080, 1920), (1125, 2436), (828, 1792), (1242, 2688),
    (1170, 2532), (1284, 2778), (1179, 2556), (1290, 2796), (1206, 2622), (1320, 2868), (720, 1280), (1440, 2560),
    (1080, 2340), (1080, 2400), (1440, 3200), (1080, 2220), (1440, 2960), (1536, 2048), (1668, 2388), (2048, 2732),
    (1440, 900), (2560, 1600), (2880, 1800), (1920, 1080), (1366, 768), (1280, 800), (1280, 1024), (1024, 768),
    (1600, 900), (1680, 1050), (480, 800), (480, 854), (540, 960), (320, 480), (768, 1024), (2560, 1440), (3024, 1964)}


def _pixels(b, fmt):
    try:
        if fmt == 'jpeg':
            p = 2
            while p + 9 < len(b):
                if b[p] != 0xFF: return 0, 0
                m = b[p + 1]
                if m == 0xFF: p += 1; continue
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack_from('>HH', b, p + 5); return w, h
                if m == 0xDA: return 0, 0
                p += 2 + struct.unpack_from('>H', b, p + 2)[0]
        if fmt == 'png': return struct.unpack_from('>II', b, 16)
        if fmt == 'gif': return struct.unpack_from('<HH', b, 6)
        if fmt == 'bmp': w, h = struct.unpack_from('<ii', b, 18); return w, abs(h)
        if fmt == 'webp':
            c = b[12:16]
            if c == b'VP8X': return 1 + int.from_bytes(b[24:27], 'little'), 1 + int.from_bytes(b[27:30], 'little')
            if c == b'VP8 ': w, h = struct.unpack_from('<HH', b, 26); return w & 0x3FFF, h & 0x3FFF
            if c == b'VP8L':
                v = int.from_bytes(b[21:25], 'little'); return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
        if fmt == 'heic':
            best = (0, 0)
            for m in re.finditer(rb'ispe', b[:1 << 20]):
                w, h = struct.unpack_from('>II', b, m.end() + 4)
                if w * h > best[0] * best[1]: best = (w, h)
            return best
    except struct.error: pass
    return 0, 0


def picture_facts(path, fmt):
    """Date taken (datetime or None) and how it was found, camera, pixels, screenshot sign. Read-only."""
    with open(path, 'rb') as f:
        b = f.read(262144 if fmt == 'jpeg' else 64 << 20)
    facts = dict(date=None, how='', camera='', w=0, h=0, screenshot='')
    starts = [0] if b[:4] in (b'II*\x00', b'MM\x00*') else []
    starts += [m.end() - 4 for m in re.finditer(rb'(?:Exif\x00\x00|eXIf)(?:II\*\x00|MM\x00\*)', b[:8 << 20])]
    for s in starts:
        try: t = _tiff(b, s)
        except struct.error: continue
        for tag in (0x9003, 0x9004):
            m = re.match(rb'(\d{4}):(\d\d):(\d\d)[ T](\d\d):(\d\d):(\d\d)', t.get(tag, b''))
            if m and make_dt(*m.groups()) and not facts['date']: facts['date'], facts['how'] = make_dt(*m.groups()), 'exif'
        cam = b' '.join(t.get(k, b'').split(b'\x00')[0].strip() for k in (0x010F, 0x0110)).decode('latin-1').strip()
        if cam and not facts['camera']: facts['camera'] = cam
        if b'Screenshot' in t.get(0x9286, b''): facts['screenshot'] = 'marked as screenshot'
        if facts['date']: break
    if not facts['date']:
        m = XMP_DATE.search(b)
        if m and make_dt(*m.groups()): facts['date'], facts['how'] = make_dt(*m.groups()), 'xmp-inside'
    if not facts['screenshot'] and b'>Screenshot<' in b: facts['screenshot'] = 'marked as screenshot'
    facts['w'], facts['h'] = _pixels(b, fmt)
    if not facts['screenshot'] and fmt == 'png' and ((facts['w'], facts['h']) in SCREEN_SIZES or (facts['h'], facts['w']) in SCREEN_SIZES):
        facts['screenshot'] = 'PNG at a screen size'
    return facts


# ---------- dates inside videos ----------

QT_EPOCH = 2082844800   # seconds between 1904 (QuickTime) and 1970


def _atoms(f, start, end):
    pos = start
    while pos + 8 <= end:
        f.seek(pos); h = f.read(16)
        if len(h) < 8: return
        n, kind, head = int.from_bytes(h[:4], 'big'), h[4:8], 8
        if n == 1: n, head = int.from_bytes(h[8:16], 'big'), 16
        elif n == 0: n = end - pos
        if n < head: return
        yield pos, n, head, kind
        pos += n


def video_facts(path):
    """Date filmed. Apple's creationdate holds the local time when filmed ('video-local'); otherwise the
    movie header time, stored in UTC and shown here in this computer's time zone ('video-utc')."""
    facts = dict(date=None, how='', mdat=None)
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        for pos, n, head, kind in _atoms(f, 0, size):
            if kind == b'mdat' and facts['mdat'] is None: facts['mdat'] = (pos + head, n - head)
            if kind == b'moov' and n < 64 << 20 and not facts['date']:
                f.seek(pos); m = f.read(n)
                x = re.search(rb'(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(Z|[+-]\d\d:?\d\d)', m)
                if x and make_dt(*x.groups()[:6]):
                    d = make_dt(*x.groups()[:6])
                    if x[7] == b'Z': d = dt.datetime.fromtimestamp(d.replace(tzinfo=dt.timezone.utc).timestamp())
                    facts['date'], facts['how'] = d, 'video-local'
                else:
                    i = m.find(b'mvhd')
                    if i > 0 and i + 16 <= len(m):
                        t = int.from_bytes(m[i + 8:i + 16], 'big') if m[i + 4] == 1 else int.from_bytes(m[i + 8:i + 12], 'big')
                        if t > QT_EPOCH:
                            try:
                                d = dt.datetime.fromtimestamp(t - QT_EPOCH)
                                if make_dt(d.year, d.month, d.day, d.hour, d.minute, d.second):
                                    facts['date'], facts['how'] = d, 'video-utc'
                            except (OverflowError, OSError, ValueError): pass
    return facts


# ---------- dates in file names, sidecars and Google Takeout notes ----------

NAME_RULES = [   # (how, trust, pattern); the first match wins, so the specific ones come first
    ('screenshot-name', 'medium', r'(?i)(?:screen ?shot|schermafbeelding|bildschirmfoto|capture)\D{0,4}(\d{4})-?(\d\d)-?(\d\d)(?:\D{1,5}(\d\d)[.:_-]?(\d\d)[.:_-]?(\d\d))?'),
    ('whatsapp-name', 'medium', r'(?i)\b(?:IMG|VID|AUD|PTT)-(\d{4})(\d\d)(\d\d)-WA\d+'),
    ('whatsapp-name', 'medium', r'(?i)WhatsApp (?:Image|Video) (\d{4})-(\d\d)-(\d\d) at (\d\d?)\.(\d\d)\.(\d\d)'),
    # IMG_20210909_081515_023: the day the picture was SAVED (Telegram, Instagram ...), not taken
    ('saved-name', 'weak', r'(?i)^(?:IMG|VID)_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)_\d{3}(?!\d)'),
    ('camera-name', 'strong', r'(?i)^(?:IMG|VID|PXL|MVIMG|PANO|BURST\d*|PHOTO)?_?(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)(?!_\d)'),
    ('camera-name', 'strong', r'^(\d{4})-(\d\d)-(\d\d) (\d\d)\.(\d\d)\.(\d\d)'),
    ('name', 'medium', r'(?<!\d)((?:19|20)\d\d)[-_.]?(0[1-9]|1[0-2])[-_.]?(0[1-9]|[12]\d|3[01])(?!\d)'),
]


def name_date(name):
    for how, trust, pat in NAME_RULES:
        m = re.search(pat, name)
        if m:
            g = [x for x in m.groups()]
            d = make_dt(*(g + [None] * (6 - len(g)))[:6]) if len(g) >= 3 else None
            if d: return d, how, trust
    return None, '', ''


def sidecar_date(path):
    """Date from an .xmp file beside the picture (Photos 'Export Unmodified Original' writes these). It is the
    date the Photos app shows: for pictures without a camera date that is usually the day they were SAVED."""
    stem = os.path.splitext(path)[0]
    for p in (stem + '.xmp', stem + '.XMP', path + '.xmp'):
        if os.path.isfile(p):
            m = XMP_DATE.search(open(p, 'rb').read())
            if m and make_dt(*m.groups()): return make_dt(*m.groups())
    return None

SUP = '.supplemental-metadata'
_ls_cache = {}
def _ls(d):
    if d not in _ls_cache:
        try: _ls_cache[d] = [n for n in os.listdir(d) if n.lower().endswith('.json')]
        except OSError: _ls_cache[d] = []
    return _ls_cache[d]


def takeout_date(path):
    """Google Takeout note (<name>.json or <name>.supplemental-metadata.json, names cut at about 50 characters).
    Trusted ('takeout') only when the taken time is clearly before the upload; otherwise it is often just the upload day."""
    d, name = os.path.split(path)
    jsons = _ls(d)
    if not jsons: return None, ''
    num = ''
    m = re.match(r'(.*)(\(\d+\))(\.[^.]+)$', name)                # IMG_1(1).jpg -> IMG_1.jpg(1).json
    base = m[1] + m[3] if m else name
    if m: num = m[2]
    stem, ext = os.path.splitext(base)
    bases = {base, re.sub(r'(?i)-(edited|bewerkt|bearbeitet|modifié)$', '', stem) + ext}
    for j in jsons:
        jb = j[:-5]
        jm = re.match(r'(.*)(\(\d+\))$', jb)
        jnum = jm[2] if jm else ''
        if jm: jb = jm[1]
        for k in range(len(SUP), 1, -1):                         # '.supplemental-metadata', possibly cut short
            if jb.endswith(SUP[:k]): jb = jb[:-k]; break
        if jnum != num: continue
        if any(b == jb or (len(jb) >= 40 and b.startswith(jb)) for b in bases):
            try:
                note = json.load(open(os.path.join(d, j), encoding='utf-8'))
                taken = int(note['photoTakenTime']['timestamp']); up = int(note.get('creationTime', {}).get('timestamp', 0))
            except (OSError, ValueError, KeyError, TypeError): continue
            x = dt.datetime.fromtimestamp(taken)
            if not make_dt(x.year, x.month, x.day): continue
            return x, ('takeout' if up and taken < up - 86400 else 'takeout-upload')
    return None, ''


# ---------- the best date for a file ----------

def best_date(path, kind, fmt, facts):
    """(datetime or None, how, trust). Strong: camera date inside, Apple video date, camera-style name.
    Medium: video header time, Google note before upload, WhatsApp/screenshot/other dates in the name.
    Weak: names of saved pictures, Photos-app sidecar date, Google upload day, the file's saved date."""
    if facts.get('date'):
        return facts['date'], facts['how'], ('medium' if facts['how'] == 'video-utc' else 'strong')
    name = os.path.basename(path)
    d, how, trust = name_date(name)
    if d and trust == 'strong': return d, how, trust
    t, thow = takeout_date(path)
    if t and thow == 'takeout': return t, thow, 'medium'
    if d: return d, how, trust
    s = sidecar_date(path)
    if s: return s, 'photos-app', 'weak'
    if t: return t, thow, 'weak'
    try:
        m = dt.datetime.fromtimestamp(os.path.getmtime(path))
        if make_dt(m.year, m.month, m.day): return m, 'file-date', 'weak'
    except (OSError, ValueError, OverflowError): pass
    return None, '', ''


# ---------- keys that recognise the same photo ----------

def content_key(path, fmt, size):
    """Stays the same when only dates or other details inside the file change, so the same photo is still
    recognised after dates were written into it. JPEG: the first 256 KB of picture data. MOV/MP4/HEIC: the
    length of the media data and its first 1 MB. Other files: '' (compare whole files instead)."""
    try:
        with open(path, 'rb') as f:
            if fmt == 'jpeg':
                f.seek(2); pos = 2
                for _ in range(1000):
                    f.seek(pos); h = f.read(4)
                    if len(h) < 4 or h[0] != 0xFF: return ''
                    m = h[1]
                    if m == 0xFF: pos += 1; continue
                    if m == 0xDA:
                        f.seek(pos); return 'J' + hashlib.sha1(f.read(262144)).hexdigest()
                    if m == 0x01 or 0xD0 <= m <= 0xD8: pos += 2; continue
                    pos += 2 + int.from_bytes(h[2:4], 'big')
            elif fmt in ('mov', 'mp4', 'heic'):
                for pos, n, head, kind in _atoms(f, 0, size):
                    if kind == b'mdat' and n - head > 0:
                        f.seek(pos + head); return 'M%d-' % (n - head) + hashlib.sha1(f.read(1 << 20)).hexdigest()
    except OSError: pass
    return ''


def full_hash(path):
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''): h.update(c)
    return h.hexdigest()


# ---------- small shared tools ----------

def read_csv(path):
    with open(path, newline='', encoding='utf-8') as f: return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    tmp = path + '.tmp'
    with open(tmp, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    os.replace(tmp, path)


def free_bytes(path):
    p = path
    while not os.path.exists(p): p = os.path.dirname(p)
    st = os.statvfs(p) if hasattr(os, 'statvfs') else None
    if st: return st.f_bavail * st.f_frsize
    import shutil; return shutil.disk_usage(p).free


def gb(n): return f'{n / 1e9:.1f} GB'


def free_name(target):
    """target, or 'name (2).ext', 'name (3).ext' ... when the name is taken."""
    if not os.path.exists(target): return target
    stem, ext = os.path.splitext(target); n = 2
    while os.path.exists(f'{stem} ({n}){ext}'): n += 1
    return f'{stem} ({n}){ext}'


def live_clips(photo_path):
    """Live Photo clips beside a picture: a short video with the same name. (macOS ignores upper and lower case,
    so IMG_1.MOV and IMG_1.mov can be the same file: compare by inode.)"""
    stem, found = os.path.splitext(photo_path)[0], {}
    d, base = os.path.split(stem)
    try: names = os.listdir(d or '.')
    except OSError: return []
    for n in names:
        s, e = os.path.splitext(n)
        if s == base and e.lower().lstrip('.') in VIDEO_EXT:
            p = os.path.join(d, n)
            if os.path.isfile(p) and os.path.getsize(p) <= LIVE_CLIP_MAX: found[os.stat(p).st_ino] = p
    return list(found.values())


def folder_date(rel):
    """'2019/05/x.jpg' -> ('2019', '05'); '2019/x.jpg' -> ('2019', None); otherwise (None, None)."""
    parts = rel.replace('\\', '/').split('/')
    if parts and re.fullmatch(r'(18|19|20)\d\d', parts[0]):
        if len(parts) > 2 and re.fullmatch(r'0[1-9]|1[0-2]', parts[1]): return parts[0], parts[1]
        return parts[0], None
    return None, None


def say(*a):
    """print, but keep working when the reader stopped listening (e.g. output piped into 'head')."""
    try: print(*a, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, 'w')
