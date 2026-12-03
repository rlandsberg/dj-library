"""Fill missing or tiny cover art: first from another track of the same release folder, then from Beatport."""
import json, os, sys, time, urllib.request, collections
from mutagen.id3 import ID3, APIC
HERE=os.path.dirname(os.path.abspath(__file__)); LIB=os.path.join(HERE,'..','..','My Collection (organised)')
a=json.load(open(os.path.join(HERE,'audit.json'))); urls=json.load(open(os.path.join(HERE,'art_urls.json')))
wl=json.load(open(os.path.join(HERE,'write_log.json'))); now={v.get('now',k):k for k,v in wl.items()}   # current path -> path at planning time
logp=os.path.join(HERE,'art_log.json'); log=json.load(open(logp)) if os.path.exists(logp) else {}
big=lambda e: max(e.get('APIC',[0]))
by=collections.defaultdict(list)
for r,e in a.items(): by[os.path.dirname(r)].append((big(e),r))
t0=time.time(); B=float(sys.argv[1]); st=collections.Counter()
def setart(rel,data,mime):
    t=ID3(os.path.join(LIB,rel)); g=len(t.getall('GEOB')); t.delall('APIC'); t.add(APIC(encoding=3,mime=mime,type=3,desc='Cover',data=data))
    assert len(t.getall('GEOB'))==g; t.save(os.path.join(LIB,rel),v1=0,v2_version=4)
for rel,e in a.items():
    if big(e)>=40000 or rel in log: continue
    if time.time()-t0>B: break
    try:
        s,src=max(by[os.path.dirname(rel)])
        u=urls.get(now.get(rel,rel))
        if u:
            data=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'djlib/0.1'}),timeout=30).read()
            if len(data)>max(big(e),20000): setart(rel,data,'image/jpeg'); log[rel]='beatport'; st['beatport']+=1; continue
        if s>=40000 and src!=rel:
            f=max(ID3(os.path.join(LIB,src)).getall('APIC'),key=lambda x:len(x.data)); setart(rel,f.data,f.mime); log[rel]='same release'; st['same release']+=1; continue
        log[rel]='none'; st['none']+=1
    except Exception as x: log[rel]='err '+str(x)[:80]; st['err']+=1
json.dump(log,open(logp,'w')); print(dict(st),'total',collections.Counter(v.split(' ')[0] for v in log.values()))
