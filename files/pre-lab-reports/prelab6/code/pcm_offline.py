"""PCM encoder/decoder and voice experiment. Run: python pcm_offline.py voice.wav"""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.io import wavfile
from scipy import signal
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def quantize(x,n):
    q=1 << (n-1)
    codes=np.clip(np.rint(np.asarray(x,dtype=np.float64)*q),-q,q-1).astype(np.int32)
    return codes,codes/q

def encode(codes,n):
    u=np.asarray(codes,dtype=np.int64)+(1 << (n-1))
    if np.any((u<0)|(u>=1 << n)):raise ValueError('Code outside n-bit range')
    return ((u[:,None]>>np.arange(n-1,-1,-1))&1).astype(np.uint8).ravel()

def decode(bits,n):
    b=np.asarray(bits,dtype=np.uint8)
    if b.size%n or np.any(b>1):raise ValueError('Invalid bit sequence')
    words=b.reshape(-1,n).astype(np.int64)
    return (words@(1<<np.arange(n-1,-1,-1))-(1<<(n-1))).astype(np.int32)

def sqnr(x,y):
    e=np.mean((np.asarray(x)-y)**2)
    return float(10*np.log10(np.mean(np.asarray(x)**2)/e)) if e else float('inf')

def verify():
    rows=[]
    for n in range(2,17):
        codes=np.arange(-(1<<(n-1)),1<<(n-1),dtype=np.int32)
        back=decode(encode(codes,n),n)
        assert np.array_equal(codes,back)
        rows.append(dict(bits=n,tested_words=len(codes),mismatches=int(np.count_nonzero(codes!=back))))
    return rows

def voice_experiment(path,root):
    fs,raw=wavfile.read(path)
    x=raw.astype(np.float64)
    if x.ndim==2:x=x.mean(axis=1)
    if fs!=48000:
        from math import gcd
        g=gcd(fs,48000);x=signal.resample_poly(x,48000//g,fs//g);fs=48000
    peak=np.max(abs(x))
    if peak==0:raise ValueError('Silent recording')
    x/=peak
    root=Path(root);(root/'audio').mkdir(parents=True,exist_ok=True)
    (root/'data').mkdir(exist_ok=True);(root/'figures').mkdir(exist_ok=True)
    # Quantize the exact float32 samples saved in the distributable reference WAV.
    # This avoids rounding-boundary differences against an unsaved float64 signal.
    x=x.astype(np.float32).astype(np.float64)
    wavfile.write(root/'audio'/'voice.wav',fs,x.astype(np.float32))
    results=[]
    for n in range(2,17):
        c,y=quantize(x,n);assert np.array_equal(decode(encode(c,n),n),c)
        results.append(dict(bits=n,sqnr_db=sqnr(x,y)))
        if n in [12,8,6,4,2]:wavfile.write(root/'audio'/f'voice_{n}bit.wav',fs,y.astype(np.float32))
    rng=np.random.default_rng(6);c,y=quantize(x,8);bits=encode(c,8);errors=[]
    for p in [1e-4,1e-3,1e-2]:
        mask=rng.random(bits.size)<p;received=bits^mask.astype(np.uint8)
        z=decode(received,8)/128
        wavfile.write(root/'audio'/f'voice_ber_{p:g}.wav',fs,z.astype(np.float32))
        errors.append(dict(p=p,flipped=int(mask.sum()),total_bits=int(bits.size),empirical_ber=float(mask.mean()),sqnr_db=sqnr(x,z)))
    fig,ax=plt.subplots(figsize=(7,3.8));ns=np.arange(2,17)
    ax.plot(ns,[r['sqnr_db'] for r in results],'o-',label='Recorded voice')
    ax.plot(ns,6.020599913*ns+1.760912591,'--',label='Full-scale sine approximation')
    ax.set(xlabel='Bits per sample',ylabel='SQNR (dB)',xticks=ns);ax.grid(alpha=.25);ax.legend()
    fig.savefig(root/'figures'/'voice_sqnr.pdf',bbox_inches='tight');plt.close(fig)
    data=dict(input=str(path),sample_rate=fs,seconds=len(x)/fs,rms=float(np.sqrt(np.mean(x*x))),crest_db=float(-10*np.log10(np.mean(x*x))),results=results,bit_errors=errors,roundtrip=verify())
    (root/'data'/'voice_results.json').write_text(json.dumps(data,indent=2))
    print(json.dumps(data,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('voice',nargs='?');p.add_argument('--out',default=str(Path(__file__).resolve().parents[1]));a=p.parse_args()
    if a.voice:voice_experiment(a.voice,a.out)
    else:print(json.dumps(verify(),indent=2))
