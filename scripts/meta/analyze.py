"""BPM and key from the audio itself (numpy only). Resumable -> analysis.json
usage: analyze.py SECONDS [list.json]   (list = library-relative paths; default all)"""
import json, os, sys, time, subprocess
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed
HERE=os.path.dirname(os.path.abspath(__file__)); LIB=os.path.join(HERE,'..','..','My Collection (organised)')
SR=11025
KS_MAJ=np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88])
KS_MIN=np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
ED_MAJ=np.array([1.00,0.29,0.50,0.40,0.60,0.56,0.32,0.80,0.31,0.45,0.42,0.39])
ED_MIN=np.array([1.00,0.31,0.44,0.58,0.33,0.49,0.29,0.78,0.43,0.29,0.53,0.32])
CAM_MIN={8:'1A',3:'2A',10:'3A',5:'4A',0:'5A',7:'6A',2:'7A',9:'8A',4:'9A',11:'10A',6:'11A',1:'12A'}
CAM_MAJ={11:'1B',6:'2B',1:'3B',8:'4B',3:'5B',10:'6B',5:'7B',0:'8B',7:'9B',2:'10B',9:'11B',4:'12B'}
def decode(path,start,dur):
    r=subprocess.run(['ffmpeg','-v','error','-ss',str(start),'-t',str(dur),'-i',path,'-ac','1','-ar',str(SR),'-f','s16le','-'],capture_output=True,timeout=120)
    return np.frombuffer(r.stdout,dtype=np.int16).astype(np.float32)/32768
def stft(x,n,hop):
    if len(x)<n: return np.zeros((1,n//2+1))
    idx=np.arange(0,len(x)-n,hop)[:,None]+np.arange(n)[None,:]
    return np.abs(np.fft.rfft(x[idx]*np.hanning(n),axis=1))
def bpm_of(x):
    hop=64; S=stft(x,512,hop); fps=SR/hop
    L=np.log1p(50*S); flux=np.maximum(L[1:]-L[:-1],0)
    env=flux[:, :24].sum(1)*2+flux.sum(1)          # weight the kick band
    env=env-np.convolve(env,np.ones(int(fps))/int(fps),'same'); env=np.maximum(env,0)
    if env.sum()==0: return None,0
    F=np.abs(np.fft.rfft(env,1<<20))**2; ac=np.fft.irfft(F)[:int(fps*12)]
    best=(0,None)
    for b in np.arange(70,190.01,0.05):
        lag=60*fps/b; s=0
        for m in (1,2,4,8):
            i=lag*m
            if i<len(ac)-1:
                j=int(i); s+=(ac[j]*(1-(i-j))+ac[j+1]*(i-j))
        s*=np.exp(-0.5*((np.log2(b/142))/0.45)**2)   # gentle prior towards dance tempos
        if s>best[0]: best=(s,b)
    b=best[1]; conf=best[0]/(ac[0]+1e-9)
    return b,float(conf)
def key_of(x):
    n=8192; S=stft(x,n,4096)**2; f=np.fft.rfftfreq(n,1/SR)
    ok=(f>=55)&(f<=1760); pitch=12*np.log2(f[ok]/261.6256)
    spec=S[:,ok].sum(0)
    # tuning: try offsets of a few cents, keep the sharpest chroma
    bestc=None
    for off in np.arange(-0.5,0.5,0.1):
        p=pitch-off; pc=np.round(p).astype(int)%12; w=np.cos(np.pi*(p-np.round(p)))**2
        c=np.bincount(pc,weights=spec*w,minlength=12)
        sharp=c.max()/c.sum()
        if bestc is None or (spec*w).sum()>bestc[0]: bestc=((spec*w).sum(),c)
    c=bestc[1]; c=c/c.max()
    out={}
    for name,(MA,MI) in {'ks':(KS_MAJ,KS_MIN),'ed':(ED_MAJ,ED_MIN)}.items():
        sc=[]
        for t in range(12):
            sc.append((np.corrcoef(c,np.roll(MA,t))[0,1],CAM_MAJ[t]))
            sc.append((np.corrcoef(c,np.roll(MI,t))[0,1],CAM_MIN[t]))
        sc.sort(reverse=True); out[name]=(sc[0][1],round(float(sc[0][0]-sc[1][0]),3))
    return out
def one(rel,length):
    try:
        p=os.path.join(LIB,rel)
        start=max(0,min(length*0.3,length-150)); x=decode(p,start,min(140,max(5,length)))
        if len(x)<SR*4: return rel,{'err':'short'}
        b,conf=bpm_of(x); k=key_of(x)
        return rel,{'bpm':None if b is None else round(float(b),2),'conf':round(conf,3),'key_ks':k['ks'][0],'key_ed':k['ed'][0],'kmargin':k['ed'][1]}
    except Exception as e: return rel,{'err':str(e)[:120]}
if __name__=='__main__':
    B=float(sys.argv[1]); audit=json.load(open(os.path.join(HERE,'audit.json')))
    todo=json.load(open(sys.argv[2])) if len(sys.argv)>2 else sorted(audit)
    outp=os.path.join(HERE,'analysis.json'); out=json.load(open(outp)) if os.path.exists(outp) else {}
    todo=[r for r in todo if r not in out]; t0=time.time(); n=0
    with ProcessPoolExecutor(4) as ex:
        it=iter(todo); futs=set()
        while True:
            while len(futs)<8 and time.time()-t0<B-25:
                r=next(it,None)
                if r is None: break
                futs.add(ex.submit(one,r,audit[r]['len']))
            if not futs: break
            for f in as_completed(list(futs)):
                futs.discard(f); k,v=f.result(); out[k]=v; n+=1; break
    json.dump(out,open(outp,'w')); print('analysed',n,'total',len(out),'left',len(todo)-n,round(time.time()-t0),'s')
