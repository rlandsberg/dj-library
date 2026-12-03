"""Dump every tag of every library file to audit.json (resumable). usage: audit.py SECONDS"""
import json, os, sys, time
from mutagen.mp3 import MP3
HERE=os.path.dirname(os.path.abspath(__file__)); LIB=os.path.join(HERE,'..','..','My Collection (organised)')
outp=os.path.join(HERE,'audit.json'); out=json.load(open(outp)) if os.path.exists(outp) else {}
t0=time.time(); B=float(sys.argv[1]); n=0
for d,_,fs in os.walk(LIB):
    for f in fs:
        if not f.endswith('.mp3'): continue
        rel=os.path.relpath(os.path.join(d,f),LIB)
        if rel in out: continue
        if time.time()-t0>B: break
        try:
            a=MP3(os.path.join(d,f)); t=a.tags or {}
            e={'len':round(a.info.length,1),'br':a.info.bitrate//1000,'v':list(getattr(t,'version',()))}
            for k in t.keys():
                fr=t[k]
                if k.startswith('APIC'): e.setdefault('APIC',[]).append(len(fr.data))
                elif k.startswith('GEOB'): e.setdefault('GEOB',[]).append(getattr(fr,'desc',''))
                elif k.startswith('PRIV'): e.setdefault('PRIV',[]).append(getattr(fr,'owner',''))
                else: e[k]=str(fr)[:200]
            out[rel]=e
        except Exception as x: out[rel]={'error':str(x)[:100]}
        n+=1
json.dump(out,open(outp,'w')); print('read',n,'total',len(out),round(time.time()-t0),'s')
