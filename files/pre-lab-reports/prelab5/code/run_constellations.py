"""Finite GNU Radio runs for pre-lab 05. No hardware is used.
Run with the Python from radioconda. The output files are read by MATLAB.
"""
from pathlib import Path
import json
import numpy as np
from gnuradio import gr, blocks, digital, filter
from gnuradio.filter import firdes

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data'
OUT.mkdir(exist_ok=True)
RNG = np.random.default_rng(6005)
SPS, ALPHA, FS, SPAN = 4, 0.35, 32000, 11

def direct(indices, points):
    tb = gr.top_block()
    src = blocks.vector_source_b(indices.tolist(), False)
    mapper = digital.chunks_to_symbols_bc(points, 1)
    sink = blocks.vector_sink_c()
    tb.connect(src, mapper, sink)
    tb.run()
    return np.asarray(sink.data(), dtype=np.complex64)

def modulated(payload, constellation):
    tb = gr.top_block()
    src = blocks.vector_source_b(payload.tolist(), False)
    mod = digital.generic_mod(constellation=constellation.base(),
        differential=False, samples_per_symbol=SPS, pre_diff_code=True,
        excess_bw=ALPHA, verbose=False, log=False, truncate=True)
    taps = firdes.root_raised_cosine(1, FS, FS/SPS, ALPHA, (SPAN+1)*SPS+1)
    rx = filter.fir_filter_ccf(1, taps)
    delay = blocks.delay(gr.sizeof_gr_complex, 1)
    keep = blocks.keep_one_in_n(gr.sizeof_gr_complex, SPS)
    raw, matched, sampled = [blocks.vector_sink_c() for _ in range(3)]
    tb.connect(src, mod)
    tb.connect(mod, raw)
    tb.connect(mod, rx)
    tb.connect(rx, matched)
    tb.connect(rx, delay, keep, sampled)
    tb.run()
    return tuple(np.asarray(s.data(), dtype=np.complex64)
                 for s in (raw, matched, sampled)), np.asarray(taps)

def write_complex(name, values):
    np.savetxt(OUT/(name+'.csv'), np.column_stack((values.real, values.imag)),
               delimiter=',', header='I,Q', comments='', fmt='%.10g')

payload = RNG.integers(0, 256, 16384, dtype=np.uint8)
summary = {'gnu_radio': gr.version(), 'samples_per_symbol': SPS,
           'rolloff': ALPHA, 'sample_rate_hz': FS, 'rx_taps': 49,
           'payload_bytes': len(payload), 'rx_delay_samples': 24,
           'extra_delay_samples': 1, 'differential': False}
for name, constellation, direct_points in (
        ('bpsk', digital.constellation_bpsk(), [-1+0j, 1+0j]),
        ('qpsk', digital.constellation_qpsk(), [1+0j, 1j, -1+0j, -1j])):
    M = len(direct_points)
    indices = RNG.integers(0, M, 4096, dtype=np.uint8)
    z = direct(indices, direct_points)
    write_complex(name+'_direct', z)
    (raw, matched, sampled), taps = modulated(payload, constellation)
    # Remove start/end transients for the displayed constellation.
    matched = matched[400:-400]
    sampled = sampled[100:-100]
    raw = raw[400:-400]
    centres = np.asarray(constellation.points())
    scale = np.sqrt(np.mean(np.abs(centres)**2))
    raw = raw/scale
    # A common scalar gain does not change the constellation geometry.
    # Fit the output amplitude to the nearest ideal BPSK/QPSK points.
    target = np.where(sampled.real >= 0, 1.0, -1.0).astype(complex)
    if name == 'qpsk':
        target = (target + 1j*np.where(sampled.imag >= 0, 1.0, -1.0))/np.sqrt(2)
    gain = np.vdot(target, sampled)/np.vdot(target, target)
    corrected = sampled/gain
    evm = np.sqrt(np.mean(np.abs(corrected-target)**2))
    phase_evm = []
    for phase in range(SPS):
        zphase = matched[phase::SPS]
        ref = np.where(zphase.real >= 0, 1.0, -1.0).astype(complex)
        if name == 'qpsk':
            ref = (ref+1j*np.where(zphase.imag>=0,1.0,-1.0))/np.sqrt(2)
        g = np.vdot(ref,zphase)/np.vdot(ref,ref)
        phase_evm.append(float(np.sqrt(np.mean(np.abs(zphase/g-ref)**2))))
    write_complex(name+'_mod_raw', raw[:12000])
    write_complex(name+'_mod_sampled', corrected[:5000])
    summary[name] = {'direct_points': [[p.real,p.imag] for p in direct_points],
        'modulator_points': [[float(p.real),float(p.imag)] for p in centres],
        'rx_fitted_gain_real': float(gain.real), 'rx_fitted_gain_imag': float(gain.imag),
        'sampled_points': len(sampled), 'raw_samples': len(raw),
        'evm_percent': float(100*evm), 'phase_evm_percent': (100*np.asarray(phase_evm)).tolist()}
    assert evm < 0.05, f'{name}: sampling phase or filter needs correction'
(OUT/'constellation_results.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
