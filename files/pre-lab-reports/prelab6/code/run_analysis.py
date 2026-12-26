from pathlib import Path
import json,shutil
import numpy as np
from scipy import signal,special,optimize
from gnuradio import gr,blocks,vocoder,analog,filter
from gnuradio.filter import firdes
from gnuradio.fft import window
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pcm_offline import quantize,encode,decode,sqnr,verify
ROOT=Path(__file__).resolve().parents[1]
for folder in ['data','figures']:
    (ROOT/folder).mkdir(exist_ok=True)
SRC=ROOT/'code'
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
def gnu_quantize(x,n):
    tb=gr.top_block();src=blocks.vector_source_f(x.astype(np.float32).tolist(),False)
    scale=blocks.multiply_const_ff(2**(n-1));rounder=blocks.float_to_short();back=blocks.short_to_float();unscale=blocks.multiply_const_ff(2.**(1-n));sink=blocks.vector_sink_f()
    tb.connect(src,scale,rounder,back,unscale,sink);tb.run()
    return np.array(sink.data())
def codec(x,law):
    tb=gr.top_block();src=blocks.vector_source_f(x.astype(np.float32).tolist(),False)
    to=blocks.float_to_short(1,32767);enc=getattr(vocoder,law+'_encode_sb')();dec=getattr(vocoder,law+'_decode_bs')();back=blocks.short_to_float(1,32767);sink=blocks.vector_sink_f()
    tb.connect(src,to,enc,dec,back,sink);tb.run();return np.array(sink.data())
ns=np.arange(2,17);fig,ax=plt.subplots(figsize=(6.8,3.5));ax.plot(ns,6.020599913*ns+1.760912591,'o-');ax.set(xlabel='Bits per sample',ylabel='Full-scale sine SQNR (dB)',xticks=ns);ax.grid(alpha=.25);fig.savefig(ROOT/'figures'/'theory_sqnr.pdf',bbox_inches='tight');plt.close(fig)
fs=8000;t=np.arange(fs*3)/fs
quant=[]
for n in [4,6,8,12]:
    x=.9*np.sin(2*np.pi*997*t);y=gnu_quantize(x,n)
    quant.append(dict(bits=n,theory_full=6.020599913*n+1.760912591,theory_09=6.020599913*n+1.760912591+20*np.log10(.9),gnuradio=sqnr(x,y),numpy=sqnr(x,quantize(x,n)[1])))
comp=[]
for level in [-30,-40]:
    x=.999*10**(level/20)*np.sin(2*np.pi*997*t)
    F=np.sign(x)*np.log1p(255*abs(x))/np.log(256);Fq=quantize(F,8)[1]
    inv=np.sign(Fq)*np.expm1(abs(Fq)*np.log(256))/255
    comp.append(dict(level=level,uniform= sqnr(x,gnu_quantize(x,8)),ulaw=sqnr(x,codec(x,'ulaw')),alaw=sqnr(x,codec(x,'alaw')),continuous_mu=sqnr(x,inv)))
# A sample threshold decision in independent Gaussian noise, without ISI.
rng=np.random.default_rng(6);bit=rng.integers(0,2,2000000,dtype=np.uint8);v=2*bit.astype(float)-1;rx=(v+rng.normal(0,.35,len(v))>=0).astype(np.uint8)
ber=dict(sigma=.35,theory=float(special.ndtr(-1/.35)),observed=float(np.mean(rx!=bit)),errors=int(np.sum(rx!=bit)),bits=len(bit))
# PWM with exactly the supplied sawtooth and threshold blocks, finite runs.
def pwm(fc,simrate=480000,M=.8,fm=500,cutoff=3000,filter_kind='hamming'):
    tb=gr.top_block();carrier=analog.sig_source_f(simrate,analog.GR_SAW_WAVE,fc,2,-1)
    message=analog.sig_source_f(simrate,analog.GR_SIN_WAVE,fm,M,0)
    sub=blocks.sub_ff();th=blocks.threshold_ff(0,0,0);hd=blocks.head(gr.sizeof_float,int(simrate*.3));sink=blocks.vector_sink_f()
    tb.connect(message,(sub,0));tb.connect(carrier,(sub,1));tb.connect(sub,th,hd,sink);tb.run()
    x=np.array(sink.data());t=np.arange(len(x))/simrate
    if filter_kind=='kaiser':
        nt,beta=signal.kaiserord(80,2000/(simrate/2))
        nt=nt if nt%2 else nt+1
        h=2*signal.firwin(nt,cutoff,fs=simrate,window=('kaiser',beta))
    else:
        h=firdes.low_pass(2,simrate,cutoff,2000,window.WIN_HAMMING)
    y=signal.fftconvolve(x,h,mode='same')-1
    cut=int(.03*simrate);y=y[cut:-cut];t=t[cut:-cut]
    A=np.column_stack([np.sin(2*np.pi*fm*t),np.cos(2*np.pi*fm*t),np.ones(len(t))]);fit=np.linalg.lstsq(A,y,rcond=None)[0];e=y-A@fit
    amplitude=float(np.hypot(*fit[:2]))
    reference=M*(A[:,:2]@fit[:2])/amplitude
    error_fixed=y-fit[2]-reference
    return dict(fc=fc,fs=simrate,fm=fm,filter_kind=filter_kind,cutoff_hz=cutoff,transition_hz=2000,input_amplitude=M,mean_duty=float(x.mean()),fundamental=amplitude,gain_db=float(20*np.log10(amplitude/M)),sinad=float(10*np.log10(np.mean((A[:,:2]@fit[:2])**2)/np.mean(e**2))),snr_fixed_amplitude=float(10*np.log10(np.mean(reference**2)/np.mean(error_fixed**2))),num_taps=len(h))
pwmrows=[pwm(fc) for fc in [8000,2000]]
pwmrows += [pwm(30000,simrate=s,M=.8,fm=997,cutoff=4000,filter_kind='kaiser') for s in [480000,4800000,9600000]]
pwmrows += [pwm(30000,simrate=4800000,M=.8,fm=2993,cutoff=4000,filter_kind='kaiser')]
cutoff_check=pwm(30000,simrate=4800000,M=.8,fm=2993,cutoff=4000)
# The fixed-amplitude metric removes phase and DC only, retaining gain error.
hold=[]
for f in [7000,9000]:
    continuous=20*np.log10(abs(np.sinc(f/8000)/np.sinc(1000/8000)))
    discrete=20*np.log10(abs((np.sin(np.pi*f/8000)/np.sin(np.pi*f/48000))/(np.sin(np.pi*1000/8000)/np.sin(np.pi*1000/48000))))
    hold.append(dict(image_hz=f,continuous_db=float(continuous),repeat6_db=float(discrete)))
def ideal_pwm_lines():
    # Exact edge integration over one message period includes all harmonic families.
    fc,fm,M=10000,1000,.5;T=1/fm
    starts=np.arange(10)/fc
    ends=np.array([optimize.brentq(lambda t: M*np.cos(2*np.pi*fm*t)-(2*fc*(t-a)-1),a,a+1/fc,xtol=1e-15) for a in starts])
    out=[dict(khz=0,amplitude=float(np.sum(ends-starts)/T))]
    for k in range(1,13):
        w=2*np.pi*k*fm;c=np.sum((np.exp(-1j*w*starts)-np.exp(-1j*w*ends))/(1j*w*T))
        out.append(dict(khz=k,amplitude=float(2*abs(c))))
    return out
lines=[dict(k=k,low_khz=10-k,high_khz=10+k,j=float(special.jv(k,np.pi*.5)),amplitude=float(abs(special.jv(k,np.pi*.5))/np.pi)) for k in range(1,10)]
z=np.pi*.8;car=(1+special.jv(0,z))/np.pi;sb=abs(special.jv(1,z))/np.pi
result=dict(quant=quant,comp=comp,ber=ber,pwm=pwmrows,hamming_cutoff4000_check=cutoff_check,hold_models=hold,ideal_pwm_lines=ideal_pwm_lines(),pwm_spectrum=dict(M=.5,dc=.5,message=.25,carrier=float((1+special.jv(0,np.pi*.5))/np.pi),sidebands=lines),example4=dict(j0=float(special.jv(0,z)),j1=float(special.jv(1,z)),carrier=float(car),sideband=float(sb),carrier_re_message_db=float(20*np.log10(car/.4)),sideband_re_message_db=float(20*np.log10(sb/.4))),roundtrip=verify())
(ROOT/'data'/'results.json').write_text(json.dumps(result,indent=2))
# Supplied GRC files are kept beside this script in code/.
print(json.dumps(result,indent=2))
