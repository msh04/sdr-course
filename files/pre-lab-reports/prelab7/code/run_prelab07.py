"""Finite GNU Radio runs for Prelab 07. Run with radioconda Python.

The DSP blocks and parameters follow lab07_sim_1.grc. No GUI or hardware
is opened. The finite source, vector sinks and plotting replace the live
source, throttle and display branches. Results are written beside code/.
"""
from pathlib import Path
import json
import math
import numpy as np
from gnuradio import gr, blocks, analog, digital, filter
from gnuradio.filter import firdes
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
for folder in ('data', 'figures'):
    (ROOT / folder).mkdir(exist_ok=True)
FS, SPS, RS = 1_000_000, 10, 100_000
POINTS = np.exp(1j*(np.pi/4+np.arange(4)*np.pi/2))
CONST = digital.constellation_dqpsk().base()


def cascade(x, chain, kind='c'):
    tb = gr.top_block()
    src = (blocks.vector_source_c(np.asarray(x, np.complex64).tolist(), False)
           if np.iscomplexobj(x) else blocks.vector_source_b(list(x), False))
    sink = blocks.vector_sink_c() if kind == 'c' else blocks.vector_sink_b()
    tb.connect(src, *chain, sink)
    tb.run()
    return np.asarray(sink.data(), dtype=np.complex64 if kind == 'c' else np.uint8)


def noise(n, amp, seed):
    tb = gr.top_block()
    src = analog.noise_source_c(analog.GR_GAUSSIAN, amp, seed)
    sink = blocks.vector_sink_c()
    tb.connect(src, blocks.head(gr.sizeof_gr_complex, n), sink)
    tb.run()
    return np.asarray(sink.data(), np.complex64)


def transmitter(n=100000):
    tx_taps = firdes.root_raised_cosine(SPS, FS, RS, .35, 111)
    chain = [digital.scrambler_bb(0x4001, 0x7f, 14),
             blocks.pack_k_bits_bb(2), digital.map_bb([0, 1, 3, 2]),
             digital.diff_encoder_bb(4),
             digital.chunks_to_symbols_bc(POINTS.tolist(), 1),
             filter.interp_fir_filter_ccf(SPS, tx_taps),
             blocks.multiply_const_cc(.1*np.exp(.7j)),
             blocks.delay(gr.sizeof_gr_complex, 4)]
    return cascade(np.zeros(2*n, np.uint8), chain)


def channel(tx, df=300, ppm=20, injected=False, step_at=None, step=0):
    x = tx + noise(len(tx), 1e-3, 70)
    frequency = np.full(len(x), float(df))
    if step_at is not None:
        frequency[int(step_at*FS):] += step
    phase = 2*np.pi*np.cumsum(frequency)/FS
    x = x*np.exp(1j*phase)
    x = cascade(x, [filter.mmse_resampler_cc(0, 1+ppm*1e-6)])
    if injected:
        # Same amplitude formula as the supplied file: Ps=-20 dBFS,
        # Eb/N0=10 dB, two bits per symbol, ten samples per symbol.
        amp = math.sqrt(.01*SPS/(2*10))
        x += noise(len(x), amp, 71)
    return x


def matched(x):
    taps = firdes.root_raised_cosine(1, FS, RS, .35, 111)
    return cascade(x, [filter.fir_filter_ccf(1, taps),
                       analog.agc_cc(1e-3, 1, 1, 65536)])


def receive(x, ted=digital.TED_GARDNER, damping=1., sps=10., bw_c=.0628):
    tb = gr.top_block()
    src = blocks.vector_source_c(x.tolist(), False)
    sync = digital.symbol_sync_cc(ted, sps, .045, damping, 1., 1.5, 1,
                                   CONST, digital.IR_MMSE_8TAP, 128, [])
    agc = analog.agc_cc(1e-3, 1., 1., 65536)
    costas = digital.costas_loop_cc(bw_c, 4, False)
    timing, out = blocks.vector_sink_c(), blocks.vector_sink_c()
    monitors = [blocks.vector_sink_f() for _ in range(6)]
    tb.connect(src, sync, agc)
    tb.connect(agc, timing)
    tb.connect(agc, costas, out)
    for port in range(1, 4):
        tb.connect((sync, port), monitors[port-1])
        tb.connect((costas, port), monitors[port+2])
    decoder = digital.constellation_decoder_cb(CONST)
    check = blocks.vector_sink_b()
    tb.connect(costas, decoder, digital.diff_decoder_bb(4),
               digital.map_bb([0, 1, 3, 2]), blocks.unpack_k_bits_bb(2),
               digital.descrambler_bb(0x4001, 0x7f, 14), check)
    tb.run()
    r = dict(timing=np.asarray(timing.data()), out=np.asarray(out.data()),
             q_bits=np.asarray(check.data(), np.uint8))
    for name, sink in zip(['ted_error', 'T_inst', 'T_avg', 'frequency',
                           'phase', 'carrier_error'], monitors):
        r[name] = np.asarray(sink.data())
    r['frequency'] *= RS/(2*np.pi)
    return r


def metrics(r):
    y = r['out'][5000:-5000]
    indices = np.argmin(abs(y[:, None]-POINTS[None, :]), axis=1)
    evm = 100*np.sqrt(np.mean(abs(y-POINTS[indices])**2))
    q = float(np.mean(r['q_bits'][10000:-10000]))
    return dict(evm_percent=float(evm), post_descrambler_q=q,
                frequency_hz=float(np.mean(r['frequency'][5000:-5000])),
                mean_period=float(np.mean(r['T_avg'][5000:-5000])),
                output_symbols=len(r['out']))


def save_trace(name, r):
    np.savez_compressed(ROOT/'data'/f'{name}.npz', **r)


def carrier_step(tx, bandwidth, start=.1, height=1000):
    # Apply the step at the channel NCO, before resampling, RX filtering,
    # AGC and timing recovery, as in the supplied flowgraph.
    n0 = int(start*RS)
    r = receive(matched(channel(tx, df=0, step_at=start, step=height)),
                bw_c=bandwidth)
    f = r['frequency']
    # Deterministic, floor-noise-only run. A 2% band of the 1 kHz step,
    # held for the next 200 symbols, defines settling.
    inside = np.abs(f-height) <= .02*height
    valid = np.convolve(inside.astype(int), np.ones(200, int), 'valid') == 200
    hits = np.flatnonzero(valid[n0:])
    lock_ms = float(hits[0]/RS*1000) if len(hits) else None
    return f, lock_ms


def coefficients(theta, zeta):
    den = 1+2*zeta*theta+theta**2
    return dict(theta=theta, damping=zeta, alpha=4*zeta*theta/den,
                beta=4*theta**2/den, BLTs=theta*(zeta+1/(4*zeta)),
                settling_ms=2000/(zeta*theta*RS))


def main():
    plt.rcParams.update({'font.size': 10, 'axes.grid': True, 'grid.alpha': .22,
                         'savefig.bbox': 'tight'})
    tx = transmitter()
    rx = matched(channel(tx))
    baseline = receive(rx)
    save_trace('baseline', baseline)
    summary = dict(gnuradio=gr.version(), sample_rate=FS, symbol_rate=RS,
                   symbols_transmitted=100000, discard_symbols_each_end=5000,
                   default=metrics(baseline), detectors={}, damping={},
                   wrong_sps={}, step={}, design={})
    print('Baseline', summary['default'], flush=True)
    fig, axes = plt.subplots(1, 3, figsize=(10.2, 3.4))
    stages = [rx[::SPS], baseline['timing'], baseline['out']]
    for ax, y, title in zip(axes, stages, ['No synchronization', 'Timing recovery',
                                          'Timing and carrier recovery']):
        y = y[5000:15000]
        ax.scatter(y.real, y.imag, s=.7, alpha=.23, rasterized=True)
        ax.set(xlim=(-1.5, 1.5), ylim=(-1.5, 1.5), xlabel='In-phase',
               ylabel='Quadrature', title=title)
        ax.set_aspect('equal')
    fig.tight_layout()
    fig.savefig(ROOT/'figures'/'constellations.pdf')
    plt.close(fig)
    noisy = matched(channel(tx, injected=True))
    for label, ted in [('Gardner', digital.TED_GARDNER),
                       ('Mueller-Muller', digital.TED_MUELLER_AND_MULLER),
                       ('Early-late', digital.TED_EARLY_LATE),
                       ('Maximum likelihood', digital.TED_SIGNAL_TIMES_SLOPE_ML)]:
        quiet = baseline if label == 'Gardner' else receive(rx, ted=ted)
        loud = receive(noisy, ted=ted)
        summary['detectors'][label] = {'floor_only': metrics(quiet),
                                        'EbN0_10dB': metrics(loud)}
        save_trace('ted_'+label.replace(' ', '_'), loud)
        print(label, summary['detectors'][label], flush=True)

    fig, axes = plt.subplots(2, 2, figsize=(9, 6), sharex=True)
    for ax, damp in zip(axes.flat, [.3, 1., 2.]):
        r = baseline if damp == 1. else receive(rx, damping=damp)
        summary['damping'][str(damp)] = metrics(r)
        save_trace('damping_'+str(damp), r)
        n = 5000
        ax.plot(np.arange(n), r['T_avg'][:n], lw=.8)
        ax.axhline(10/(1+20e-6), color='black', ls='--', lw=.8)
        ax.set(title=f'Damping factor = {damp:g}', ylabel='Period (input samples)')
        ax.set_ylim(9.990, 10.010)
        ax.ticklabel_format(axis='y', style='plain', useOffset=False)
    wrong = receive(rx, sps=9.)
    summary['wrong_sps'] = metrics(wrong)
    save_trace('wrong_sps_9', wrong)
    ax = axes.flat[3]
    ax.plot(np.arange(5000), wrong['T_avg'][:5000], lw=.8)
    ax.axhline(10/(1+20e-6), color='black', ls='--', lw=.8)
    ax.set(title='Nominal SPS = 9, actual SPS near 10', ylabel='Period (input samples)')
    for ax in axes[-1, :]: ax.set_xlabel('Output symbol index')
    fig.tight_layout()
    fig.savefig(ROOT/'figures'/'timing_damping.pdf')
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(8.5, 5.8), sharex=True)
    step_data = {}
    for ax, bw in zip(axes, [.0157, .0628]):
        f, settling = carrier_step(tx, bw)
        t = (np.arange(len(f))/RS-.1)*1000
        mask = (t >= -.5) & (t <= 6)
        ax.plot(t[mask], f[mask], lw=.9, label='Costas estimate')
        ax.plot([-.5, 0, 0, 6], [0, 0, 1000, 1000], 'k--', lw=1, label='Applied step')
        if settling is not None:
            ax.axvline(settling, color='tab:red', ls=':', label=f'2% settling: {settling:.2f} ms')
        ax.set(title=f'Carrier loop bandwidth = {bw}', ylabel='Frequency (Hz)',
               xlim=(-.5, 6))
        ax.legend(loc='lower right', fontsize=8)
        summary['step'][str(bw)] = {'settling_ms': settling,
                                  'final_hz': float(np.mean(f[-10000:]))}
        step_data['frequency_'+str(bw)] = f
        print('Step', bw, summary['step'][str(bw)], flush=True)
    axes[-1].set_xlabel('Time from the 1 kHz step (ms)')
    fig.tight_layout()
    fig.savefig(ROOT/'figures'/'carrier_step.pdf')
    plt.close(fig)
    np.savez_compressed(ROOT/'data'/'carrier_step.npz', **step_data)
    for theta in [.0157, .0628]:
        r = coefficients(theta, 1/np.sqrt(2))
        r['jitter_EbN0_10dB_deg'] = np.sqrt(r['BLTs']/20)*180/np.pi
        r['jitter_EsN0_13dB_deg'] = np.sqrt(r['BLTs']/10**1.3)*180/np.pi
        summary['design'][str(theta)] = r
    (ROOT/'data'/'results.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
