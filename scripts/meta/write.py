"""Apply changes.json to the library files. Resumable (write_log.json). usage: write.py SECONDS"""
import json, os, sys, time
from mutagen.id3 import ID3, TPE1, TPE2, TIT2, TCON, TBPM, TKEY, COMM, TRCK, TSRC
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(HERE, '..', '..', 'My Collection (organised)')
ch = json.load(open(os.path.join(HERE, 'changes.json')))
logp = os.path.join(HERE, 'write_log.json'); log = json.load(open(logp)) if os.path.exists(logp) else {}
F = {'TPE1': TPE1, 'TPE2': TPE2, 'TIT2': TIT2, 'TCON': TCON, 'TBPM': TBPM, 'TKEY': TKEY, 'TRCK': TRCK, 'TSRC': TSRC}
t0 = time.time(); B = float(sys.argv[1]); n = 0; bad = 0
for rel, c in ch.items():
    if rel in log: continue
    if time.time() - t0 > B: break
    p = os.path.join(LIB, rel)
    try:
        t = ID3(p); geob = len(t.getall('GEOB')); apic = len(t.getall('APIC'))
        for k in c['del']: t.delall(k)
        t.delall('COMM')
        for k, v in c['set'].items():
            if k == 'COMM':
                if v: t.add(COMM(encoding=3, lang='eng', desc='', text=[v]))
            else:
                t.delall(k); t.add(F[k](encoding=3, text=[v]))
        if len(t.getall('GEOB')) != geob or len(t.getall('APIC')) != apic: raise RuntimeError('cue/art frames changed')
        t.save(p, v1=0, v2_version=4)
        new = rel
        if c.get('rename'):
            q = os.path.join(LIB, c['rename'])
            if not os.path.exists(q) or os.path.samefile(p, q):
                os.rename(p, q); new = c['rename']
        log[rel] = {'ok': True, 'now': new}
    except Exception as e:
        log[rel] = {'ok': False, 'err': str(e)[:150]}; bad += 1
    n += 1
    if n % 200 == 0: json.dump(log, open(logp, 'w'))
json.dump(log, open(logp, 'w'))
print('written', n, 'failed', bad, 'total', len(log), 'of', len(ch), round(time.time() - t0), 's')
