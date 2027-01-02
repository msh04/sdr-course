Prelab 07 - Group 6

Run the offline calculations and GNU Radio simulations from an activated
radioconda terminal:

    python run_prelab07.py

Requirements: GNU Radio 3.10, NumPy and Matplotlib.
The run used GNU Radio 3.10.12.0. No SDR hardware or GUI is required.
The script writes results.json and finite traces into ../data/ and the
three report figures into ../figures/. A complete run uses 100,000
transmitted QPSK symbols for each comparison.

lab07_sim_1.grc is the unmodified supplied flowgraph.
lab07_sim.py was generated from it by GNU Radio Companion 3.10.12.0.
Run python lab07_sim.py to open its original interactive interface.
run_prelab07.py uses the same DSP blocks in finite headless runs.

Steady-state EVM: nearest unit QPSK point, after receiver AGCs and Costas,
with 5,000 output symbols discarded at each end. No offline fitted gain
or phase correction is applied. q denotes the output fraction of ones
after differential decoding and descrambling, not raw channel BER.

Injected-noise comparisons use the supplied sample-domain noise formula
with Ps=-20 dBFS and Eb/N0=10 dB. The background-noise source remains on.
The 1 kHz step is applied before RX processing at t=100 ms. Settling is
the first entry within +/-20 Hz sustained for 200 output symbols.
