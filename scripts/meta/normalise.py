"""Plan one consistent set of tags for every library file. Writes changes.json; changes nothing itself.
Inputs (same folder): audit.json, analysis.json, analysis2.json, bp.json (optional: path -> [bpm,key,genre,sub,isrc])."""
import json, os, re, collections, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__))
L = lambda n: json.load(open(os.path.join(HERE, n)))
a = L('audit.json'); r1 = L('analysis.json'); r2 = L('analysis2.json')
bp = L('bp.json') if os.path.exists(os.path.join(HERE, 'bp.json')) else {}
USE_BP_KEY = os.path.exists(os.path.join(HERE, 'use_bp_key'))

# ---------- names ----------
def nk(s): return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).lower())
SPLIT = re.compile(r'(\s*,\s*|\s+&\s+|\s+(?:vs\.?|feat\.?|ft\.?|featuring|presents|pres\.?|meets)\s+)', re.I)
def parts(s): return SPLIT.split(s)
names = collections.Counter()
for e in a.values():
    for f in ('TPE1', 'TPE2'):
        for i, p in enumerate(parts(e.get(f, ''))):
            if i % 2 == 0 and p.strip(): names[p.strip().replace('_', "'")] += 1
groups = collections.defaultdict(dict)
for n, c in names.items(): groups[nk(n)][n] = c
PIN = {"heavenscry": "Heaven's Cry", 'lisapinup': 'Lisa Pin-Up', 'stimulantdjs': 'Stimulant DJs', 'missbehavin': "Miss Behavin'",
       'uberjakd': "Uberjak'd", 'garyoconnor': "Gary O'Connor", 'krisorourke': "Kris O'Rourke", 'andyfarley': 'Andy Farley',
       'digitaldjs': 'Digital DJs', 'unitdvsn': 'Unit DVSN', 'boristhenoss': 'Boris The Noss', 'etrax': 'E-Trax', 'djayd': 'DJay D',
       'djgrh': 'DJ GRH', 'kiki': 'KI/KI', 'cheekybeats': 'Cheeky Beats', 'standerwick': 'STANDERWICK', 'haliene': 'HALIENE', 'ukgold': 'UK Gold', 'ewok': 'E-Wok', 'systemshock': 'SystemShock', 'handbaggers': 'Handbaggers', 'thehandbaggers': 'Handbaggers'}
LEAVE = {'deano', 'tomcat', 'omega3', 'dart'}          # may be different acts
canon = {}
for k, v in groups.items():
    if k in LEAVE: continue
    best = PIN.get(k) or max(v.items(), key=lambda x: (x[1], x[0] != x[0].upper(), x[0]))[0]
    for n in v: canon[n] = best
SEP = {'vs': ' vs ', 'vs.': ' vs ', 'feat': ' feat. ', 'feat.': ' feat. ', 'ft': ' feat. ', 'ft.': ' feat. ', 'featuring': ' feat. ',
       'presents': ' presents ', 'pres': ' presents ', 'pres.': ' presents ', 'meets': ' meets ', 'x': ' x '}
def fix_artist(s):
    if not s: return s
    out = []
    for i, p in enumerate(parts(s)):
        if i % 2 == 0:
            p = p.strip().replace('_', "'"); p = re.sub(r'^\.\.\.\s*', '', p); out.append(canon.get(p, p))
        else:
            w = p.strip().lower(); out.append(SEP.get(w, ', ' if w == ',' else ' & ' if w == '&' else p))
    return re.sub(r'\s+', ' ', ''.join(out)).strip()

MISSING_ARTIST = [(r"What Ya Lookin", 'The Crow'), (r"/\[UNTIDY\w+\] The Colours EP", 'The Untidy DJs'), (r"Another Man's Language Parts", 'Shaun M & Abandon'),
                  (r"Til Tears Do Us Part' Collection", "Heaven's Cry"), (r"\[TIDY104T\] U Found Out", 'Handbaggers'), (r"DreaMA", 'MA'),
                  (r"\[RG0411\] Crimson", 'Edge Of Sanity'), (r"Captain Tinrib Vs Pierce Rooney", 'Captain Tinrib vs Pierce Rooney & Wayne Reid')]

# ---------- titles ----------
def fix_title(t):
    t = re.sub(r'\s+', ' ', t or '').strip()
    t = re.sub(r'\(([^()]+)\)\s*\(\1\)', r'(\1)', t, flags=re.I)
    t2 = re.sub(r'\s*\((?:t-)?master\)\s*$', '', t, flags=re.I)
    if t2 != t and not t2.endswith(')'): t2 += ' (Original Mix)'
    t = t2
    t = re.sub(r'\(original( mix)?\)\s*\(Original Mix\)', '(Original Mix)', t, flags=re.I)
    t = re.sub(r'\((Acapella|A Cappella|Accapella)\)\s*\(Original Mix\)', '(Acapella)', t, flags=re.I)
    t = re.sub(r'\((original mix|original)\)\s*$', '(Original Mix)', t, flags=re.I)
    t = re.sub(r'\(extended( mix)?\)\s*$', '(Extended Mix)', t, flags=re.I)
    t = re.sub(r'\brmx\)', 'Remix)', t, flags=re.I)
    t = re.sub(r'\bremix\)\s*$', 'Remix)', t, flags=re.I)
    return t

# ---------- keys ----------
PC = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}
CAM_MIN = {8: '1A', 3: '2A', 10: '3A', 5: '4A', 0: '5A', 7: '6A', 2: '7A', 9: '8A', 4: '9A', 11: '10A', 6: '11A', 1: '12A'}
CAM_MAJ = {11: '1B', 6: '2B', 1: '3B', 8: '4B', 3: '5B', 10: '6B', 5: '7B', 0: '8B', 7: '9B', 2: '10B', 9: '11B', 4: '12B'}
def camelot(k):
    if not k: return None
    k = k.strip()
    if re.match(r'^(1[0-2]|[1-9])[AB]$', k, re.I): return k.upper()
    m = re.match(r'^([A-G][#b♯♭]?)\s*(m|min|minor|maj|major)?$', k, re.I)
    if not m: return None
    note = m.group(1)[0].upper() + m.group(1)[1:].replace('♯', '#').replace('♭', 'b'); mode = (m.group(2) or 'maj').lower()
    if note not in PC: return None
    return (CAM_MIN if mode in ('m', 'min', 'minor') else CAM_MAJ)[PC[note]]

# ---------- genre ----------
STYLE = {'hard house': 'Hard House', 'hi nrg': 'Hard House', 'hi-nrg': 'Hard House', 'hard trance': 'Hard Trance', 'trance': 'Trance', 'progressive trance': 'Trance',
         'tech trance': 'Trance', 'psy-trance': 'Trance', 'psytrance': 'Trance', 'eurotrance': 'Trance', 'euro trance': 'Trance', 'donk': 'Bounce', 'scouse house': 'Bounce',
         'bounce': 'Bounce', 'bouncy techno': 'Bounce', 'hands up': 'Bounce', 'hardstyle': 'Hardstyle', 'jumpstyle': 'Hardstyle', 'hardcore': 'Hardcore',
         'happy hardcore': 'Hardcore', 'gabber': 'Hardcore', 'hardcore techno': 'Hardcore', 'frenchcore': 'Hardcore', 'hard techno': 'Hard Techno', 'techno': 'Techno',
         'acid': 'Techno', 'acid techno': 'Techno', 'tekno': 'Techno', 'minimal techno': 'Techno', 'tech house': 'Tech House', 'house': 'House', 'disco': 'House',
         'electro house': 'House', 'progressive house': 'House', 'euro house': 'House', 'deep house': 'House', 'garage house': 'House', 'speed garage': 'House',
         'uk garage': 'House', 'funky house': 'House', 'piano house': 'House', 'future house': 'House', 'tribal house': 'House', 'acid house': 'House',
         'chicago house': 'House', 'big room': 'House', 'breakbeat': 'Breaks', 'breaks': 'Breaks', 'drum n bass': 'Drum & Bass', 'drum and bass': 'Drum & Bass',
         'jungle': 'Drum & Bass', 'downtempo': 'Downtempo', 'trip hop': 'Downtempo'}
BPG = {'trance (main floor)': 'Trance', 'trance (raw / deep / hypnotic)': 'Trance', 'hard techno': 'Hard Techno', 'techno (peak time / driving)': 'Techno',
       'techno (raw / deep / hypnotic)': 'Techno', 'tech house': 'Tech House', 'house': 'House', 'progressive house': 'House', 'bass house': 'House',
       'jackin house': 'House', 'funky house': 'House', 'deep house': 'House', 'nu disco / disco': 'House', 'uk garage / bassline': 'House',
       'melodic house & techno': 'House', 'drum & bass': 'Drum & Bass', 'breaks / breakbeat / uk bass': 'Breaks', 'psy-trance': 'Trance'}
HARD = {'Hard House', 'Hard Trance', 'Bounce', 'Hardcore', 'Hardstyle', 'Hard Techno'}
LABEL = {'Cheeky Tracks': 'Bounce', 'Tidy Two': 'Hard Trance', 'Armada Music': 'Trance', 'Garuda': 'Trance'}
_lm = collections.defaultdict(collections.Counter)
for _r, _e in a.items():
    _s = [STYLE.get(x.strip().lower()) for x in (_e.get('TXXX:STYLE') or '').split(',')]; _s = [x for x in _s if x]
    if _s: _lm[_r.split('/')[0]][_s[0]] += 1
MAJ = {l: c.most_common(1)[0][0] for l, c in _lm.items() if sum(c.values()) >= 5 and c.most_common(1)[0][0] in HARD | {'Trance'}}
MAJ.update(LABEL)
def genre(rel, e, bpm):
    lab = rel.split('/')[0]; alb = e.get('TALB', ''); t = e.get('TIT2', '')
    if e['len'] > 1200 or 'Continuous DJ Mix' in t: return 'DJ Mix', 'long mix'
    if re.search(r'Tidy Boys Bits', alb) or re.search(r'\(Acapella\)|\bParts\b', t, re.I) or e['len'] < 100:
        return 'DJ Tool', 'tool / jingle / parts'
    year = int((e.get('TDRC') or '0')[:4] or 0)
    styles = [STYLE.get(s.strip().lower()) for s in (e.get('TXXX:STYLE') or '').split(',')]; styles = [s for s in styles if s]
    b = bp.get(rel); bg = BPG.get((b[2] or '').lower()) if b else None
    old = e.get('TCON') or ''
    if old.lower().startswith('hard dance') or old in ('Electronic', 'Dance', 'Mainstage', 'Dance / Pop', 'Electronica'): oldg = None
    else: oldg = BPG.get(old.lower()) or next((STYLE[x.strip().lower()] for x in re.split(r'[,/]', old) if x.strip().lower() in STYLE), None)
    if lab == 'Cheeky Tracks':
        for s in styles + [bg, oldg]:
            if s in ('Hard Trance', 'Trance'): return ('Hard Trance' if (bpm or 0) >= 145 else s), 'style on a Cheeky release'
        return 'Bounce', 'label'
    g = why = None
    if styles: g, why = styles[0], 'discogs style'
    elif bg: g, why = bg, 'beatport genre'
    elif oldg: g, why = oldg, 'previous tag'
    elif lab in LABEL: g, why = LABEL[lab], 'label'
    elif lab == 'Untidy Trax' and year >= 2015: g, why = 'House', 'label + year'
    # sanity against tempo: a "house" or "techno" tag on a 140+ record in this collection is the release's style, not the track's
    SOFT = ('House', 'Tech House', 'Breaks', 'Drum & Bass', 'Downtempo', 'Techno')
    if g in SOFT and bpm and 138 <= bpm <= 162 and not (g == 'Techno' and why == 'beatport genre'):
        if not (lab == 'Untidy Trax' and year >= 2015): g, why = MAJ.get(lab, 'Hard House'), 'tempo overrides ' + (why or '')
    if g == 'Drum & Bass' and bpm and bpm < 160: g, why = MAJ.get(lab, 'House' if bpm < 136 else 'Hard House'), 'tempo overrides ' + (why or '')
    if g == 'Trance' and bpm and bpm >= 145: g, why = 'Hard Trance', 'trance at 145+'
    if g is None and lab in MAJ: g, why = MAJ[lab], 'label majority'
    if g is None:
        if bpm and bpm >= 136: g, why = 'Hard House', 'tempo default'
        elif bpm and bpm >= 118: g, why = 'House', 'tempo default'
        else: g, why = 'Downtempo', 'tempo default'
    return g, why

# ---------- bpm ----------
def bpm_of(rel, e):
    t = e.get('TBPM'); t = float(t) if t and t not in ('0', '00') else None
    b1, b2 = r1.get(rel, {}).get('bpm'), r2.get(rel, {}).get('bpm')
    if e['len'] > 1200: return (int(round(t)) if t else None), 'kept (mix)'
    if b1 and b2 and abs(b1 - b2) <= 0.3:
        v = int(round((b1 + b2) / 2 - 0.03)); return v, ('analysis' if t is None else 'confirmed' if abs(v - t) < 1 else 'corrected')
    bb = bp.get(rel)
    if bb and bb[0]:
        for x in (b1, b2):
            if x and abs(x - bb[0]) <= 1: return int(bb[0]), 'beatport + one segment'
    if t: return int(round(t)), 'kept (analysis unsure)'
    if bb and bb[0]: return int(bb[0]), 'beatport'
    return None, 'none'

KEEP_TXXX = {'TXXX:CATALOGNUMBER', 'TXXX:DJLIB_SOURCE', 'TXXX:EnergyLevel', 'TXXX:STYLE'}
DROP = {'TSSE', 'TENC', 'TFLT', 'TMED', 'TLEN', 'TCMP', 'TIPL', 'TIT3', 'TPE4', 'TDRL', 'TCOP', 'TOPE', 'TEXT', 'TCOM', 'TOWN', 'TRSN', 'TSO2', 'TSOP', 'TSOA', 'TSOT', 'TLAN'}
def safe(s): return re.sub(r'\s+', ' ', re.sub(r'[\\:*?"<>|]', '', s.replace('/', '_'))).strip().rstrip('.')
out = {}; stats = collections.Counter(); gstat = collections.Counter(); taken = {r.lower() for r in a}
for rel, e in sorted(a.items()):
    s = {}; d = []
    art = e.get('TPE1', '')
    if not art.strip():
        art = next((v for p, v in MISSING_ARTIST if re.search(p, rel)), '') or (e.get('TPE2') if e.get('TPE2') not in (None, 'Various Artists', 'Various') else '')
        if art: stats['artist filled'] += 1
    art2 = fix_artist(art); title = fix_title(e.get('TIT2', ''))
    if rel.split('/')[-1].startswith(' - Captain Tinrib'): title = 'Untitled (Original Mix)'
    if art2 != e.get('TPE1', ''): s['TPE1'] = art2; stats['artist changed'] += 1
    if title != e.get('TIT2', ''): s['TIT2'] = title; stats['title changed'] += 1
    aa = e.get('TPE2')
    if aa in ('Various',): aa2 = 'Various Artists'
    elif "Til Tears Do Us Part' Collection" in rel: aa2 = "Heaven's Cry"
    else: aa2 = fix_artist(aa) if aa else (art2 or None)
    if aa2 and aa2 != aa: s['TPE2'] = aa2; stats['album artist changed'] += 1
    bpm, bwhy = bpm_of(rel, e); stats['bpm ' + bwhy] += 1
    if bpm and str(bpm) != e.get('TBPM'): s['TBPM'] = str(bpm)
    if not bpm and e.get('TBPM') in ('0', '00'): d.append('TBPM')
    key = camelot(e.get('TKEY')); ksrc = 'existing' if key else None
    if not key and USE_BP_KEY and bp.get(rel) and e['len'] <= 1200:
        key = camelot(bp[rel][1]); ksrc = 'beatport' if key else None
    stats['key ' + (ksrc or 'none')] += 1
    if key and key != e.get('TKEY'): s['TKEY'] = key
    g, gwhy = genre(rel, e, bpm); gstat[(g, gwhy)] += 1
    if g != e.get('TCON'): s['TCON'] = g
    label = e.get('TPUB', ''); cat = e.get('TXXX:CATALOGNUMBER', ''); en = e.get('TXXX:EnergyLevel')
    bits = []
    if key: bits.append(f'{key} - Energy {en}' if en else key)
    if label and label not in ('[no label]', 'Not On Label', 'Unknown Label'): bits.append(label)
    if cat and cat not in ('[NONE]', 'none'): bits.append(cat)
    comm = ' | '.join(bits)
    s['COMM'] = comm                      # always rewritten as a single comment
    tr = e.get('TRCK')
    if tr and '/' in tr: s['TRCK'] = tr.split('/')[0].lstrip('0') or '0'
    isrc = e.get('TSRC') or e.get('TXXX:ISRC') or (bp.get(rel) or [None] * 5)[4]
    if isrc and isrc != e.get('TSRC'): s['TSRC'] = isrc
    for k in e:
        if k.startswith('TXXX:') and k not in KEEP_TXXX: d.append(k)
        elif k in DROP or k.startswith('WXXX') or k.startswith('COMM') or k.startswith('PRIV') or k.startswith('USLT'): d.append(k)
    ren = None
    if ('TPE1' in s or 'TIT2' in s) and (art2 or '').strip():
        new = os.path.join(os.path.dirname(rel), safe(f'{art2} - {title}') + '.mp3')
        if new != rel and (new.lower() not in taken or new.lower() == rel.lower()): ren = new; taken.add(new.lower()); stats['rename'] += 1
    out[rel] = {'set': s, 'del': sorted(set(d)), 'rename': ren, 'why': {'genre': gwhy, 'bpm': bwhy, 'key': ksrc}}
json.dump(out, open(os.path.join(HERE, 'changes.json'), 'w'))
print(dict(stats))
tot = collections.Counter()
for (g, w), n in gstat.items(): tot[g] += n
print('GENRES', tot.most_common())
for (g, w), n in sorted(gstat.items(), key=lambda x: -x[1])[:40]: print(f'  {n:5} {g:12} <- {w}')
