#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: SDR Lab 07 - synchronisation simulation (no hardware)
# Author: SDR Lab
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5 import QtCore
from PyQt5.QtCore import QObject, pyqtSlot
from gnuradio import analog
from gnuradio import blocks
from gnuradio import digital
from gnuradio import filter
from gnuradio import eng_notation
from gnuradio.filter import firdes
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
import cmath
import math
import sip
import threading



class lab07_sim(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "SDR Lab 07 - synchronisation simulation (no hardware)", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("SDR Lab 07 - synchronisation simulation (no hardware)")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except BaseException as exc:
            print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "lab07_sim")

        try:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)
        except BaseException as exc:
            print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.sps = sps = 10
        self.sig_db = sig_db = (-20)
        self.samp_rate = samp_rate = 1e6
        self.k_bits = k_bits = 2
        self.ebn0_db = ebn0_db = 10
        self.sym_table = sym_table = [cmath.exp(1j*(math.pi/4 + i*math.pi/2)) for i in range(4)]
        self.span = span = 11
        self.rs = rs = samp_rate/sps
        self.rec_loop = rec_loop = False
        self.noise_on = noise_on = 0
        self.noise_amp = noise_amp = math.sqrt(10**(sig_db/10)*sps/(k_bits*10**(ebn0_db/10)))
        self.n_ber = n_ber = 100000
        self.f_sq = f_sq = 2
        self.f_corr = f_corr = 0
        self.df_step = df_step = 0
        self.df = df = 0
        self.damp_t = damp_t = 1.0
        self.clk_ppm = clk_ppm = 0
        self.ch_phase = ch_phase = 0.7
        self.bw_t = bw_t = 0.045
        self.bw_c = bw_c = 0.0628
        self.alpha = alpha = 0.35

        ##################################################
        # Blocks
        ##################################################

        _rec_loop_check_box = Qt.QCheckBox("Log loop signals to file")
        self._rec_loop_choices = {True: True, False: False}
        self._rec_loop_choices_inv = dict((v,k) for k,v in self._rec_loop_choices.items())
        self._rec_loop_callback = lambda i: Qt.QMetaObject.invokeMethod(_rec_loop_check_box, "setChecked", Qt.Q_ARG("bool", self._rec_loop_choices_inv[i]))
        self._rec_loop_callback(self.rec_loop)
        _rec_loop_check_box.stateChanged.connect(lambda i: self.set_rec_loop(self._rec_loop_choices[bool(i)]))
        self.top_layout.addWidget(_rec_loop_check_box)
        self._f_corr_range = qtgui.Range(-30e3, 30e3, 10, 0, 200)
        self._f_corr_win = qtgui.RangeWidget(self._f_corr_range, self.set_f_corr, "Coarse frequency correction (Hz)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._f_corr_win)
        self._df_step_range = qtgui.Range(0, 5e3, 50, 0, 200)
        self._df_step_win = qtgui.RangeWidget(self._df_step_range, self.set_df_step, "Periodic frequency step (Hz)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._df_step_win)
        self._df_range = qtgui.Range(-20e3, 20e3, 50, 0, 200)
        self._df_win = qtgui.RangeWidget(self._df_range, self.set_df, "Deliberate frequency offset (Hz)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._df_win)
        self._damp_t_range = qtgui.Range(0.3, 2.0, 0.1, 1.0, 200)
        self._damp_t_win = qtgui.RangeWidget(self._damp_t_range, self.set_damp_t, "Timing loop damping factor", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._damp_t_win)
        self._clk_ppm_range = qtgui.Range(-2000, 2000, 10, 0, 200)
        self._clk_ppm_win = qtgui.RangeWidget(self._clk_ppm_range, self.set_clk_ppm, "Deliberate clock offset (ppm)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._clk_ppm_win)
        self._ch_phase_range = qtgui.Range(0, 6.28, 0.01, 0.7, 200)
        self._ch_phase_win = qtgui.RangeWidget(self._ch_phase_range, self.set_ch_phase, "Channel phase (rad)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._ch_phase_win)
        self._bw_t_range = qtgui.Range(0.005, 0.2, 0.005, 0.045, 200)
        self._bw_t_win = qtgui.RangeWidget(self._bw_t_range, self.set_bw_t, "Timing loop bandwidth", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._bw_t_win)
        self._bw_c_range = qtgui.Range(0.002, 0.2, 0.002, 0.0628, 200)
        self._bw_c_win = qtgui.RangeWidget(self._bw_c_range, self.set_bw_c, "Carrier loop bandwidth", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._bw_c_win)
        self.zeros = blocks.vector_source_b([0], True, 1, [])
        self.to_symbols = digital.chunks_to_symbols_bc(sym_table, 1)
        self.to_rate = blocks.multiply_const_ff((1.0/n_ber))
        self.timing_scope = qtgui.time_sink_f(
            2000, #size
            rs, #samp_rate
            "Timing loop: error (blue) and instantaneous symbol period (red, samples)", #name
            2, #number of inputs
            None # parent
        )
        self.timing_scope.set_update_time(0.10)
        self.timing_scope.set_y_axis(-2, 12)

        self.timing_scope.set_y_label('Amplitude', "")

        self.timing_scope.enable_tags(True)
        self.timing_scope.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.timing_scope.enable_autoscale(True)
        self.timing_scope.enable_grid(True)
        self.timing_scope.enable_axis_labels(True)
        self.timing_scope.enable_control_panel(False)
        self.timing_scope.enable_stem_plot(False)


        labels = ['timing error', 'T_inst', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(2):
            if len(labels[i]) == 0:
                self.timing_scope.set_line_label(i, "Data {0}".format(i))
            else:
                self.timing_scope.set_line_label(i, labels[i])
            self.timing_scope.set_line_width(i, widths[i])
            self.timing_scope.set_line_color(i, colors[i])
            self.timing_scope.set_line_style(i, styles[i])
            self.timing_scope.set_line_marker(i, markers[i])
            self.timing_scope.set_line_alpha(i, alphas[i])

        self._timing_scope_win = sip.wrapinstance(self.timing_scope.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._timing_scope_win)
        self.throttle = blocks.throttle( gr.sizeof_gr_complex*1, samp_rate, True, 0 if "auto" == "auto" else max( int(float(0.1) * samp_rate) if "auto" == "time" else int(0.1), 1) )
        self.symbol_sync = digital.symbol_sync_cc(
            digital.TED_GARDNER,
            sps,
            bw_t,
            damp_t,
            1.0,
            1.5,
            1,
            digital.constellation_dqpsk().base(),
            digital.IR_MMSE_8TAP,
            128,
            [])
        self.step_at_symbol_rate = blocks.keep_one_in_n(gr.sizeof_float*1, sps)
        self._sig_db_tool_bar = Qt.QToolBar(self)
        self._sig_db_tool_bar.addWidget(Qt.QLabel("Measured RX level without noise (dBFS)" + ": "))
        self._sig_db_line_edit = Qt.QLineEdit(str(self.sig_db))
        self._sig_db_tool_bar.addWidget(self._sig_db_line_edit)
        self._sig_db_line_edit.editingFinished.connect(
            lambda: self.set_sig_db(eng_notation.str_to_num(str(self._sig_db_line_edit.text()))))
        self.top_layout.addWidget(self._sig_db_tool_bar)
        self.rxlvl_rms = blocks.rms_cf((1e-4))
        self.rxlvl_num = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.rxlvl_num.set_update_time(0.10)
        self.rxlvl_num.set_title("RX level (dBFS)")

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['dB', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.rxlvl_num.set_min(i, -100)
            self.rxlvl_num.set_max(i, 0)
            self.rxlvl_num.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.rxlvl_num.set_label(i, "Data {0}".format(i))
            else:
                self.rxlvl_num.set_label(i, labels[i])
            self.rxlvl_num.set_unit(i, units[i])
            self.rxlvl_num.set_factor(i, factor[i])

        self.rxlvl_num.enable_autoscale(False)
        self._rxlvl_num_win = sip.wrapinstance(self.rxlvl_num.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._rxlvl_num_win)
        self.rxlvl_log = blocks.nlog10_ff(20, 1, 0)
        self.rx_spec = qtgui.freq_sink_c(
            4096, #size
            window.WIN_BLACKMAN_hARRIS, #wintype
            0, #fc
            samp_rate, #bw
            "Received spectrum", #name
            1,
            None # parent
        )
        self.rx_spec.set_update_time(0.10)
        self.rx_spec.set_y_axis((-140), 0)
        self.rx_spec.set_y_label('Relative Gain', 'dB')
        self.rx_spec.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
        self.rx_spec.enable_autoscale(False)
        self.rx_spec.enable_grid(True)
        self.rx_spec.set_fft_average(0.1)
        self.rx_spec.enable_axis_labels(True)
        self.rx_spec.enable_control_panel(True)
        self.rx_spec.set_fft_window_normalized(False)



        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.rx_spec.set_line_label(i, "Data {0}".format(i))
            else:
                self.rx_spec.set_line_label(i, labels[i])
            self.rx_spec.set_line_width(i, widths[i])
            self.rx_spec.set_line_color(i, colors[i])
            self.rx_spec.set_line_alpha(i, alphas[i])

        self._rx_spec_win = sip.wrapinstance(self.rx_spec.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._rx_spec_win)
        self.rrc_tx = filter.interp_fir_filter_ccf(
            sps,
            firdes.root_raised_cosine(
                sps,
                samp_rate,
                (samp_rate/sps),
                alpha,
                (span*sps + 1)))
        self.rrc_rx = filter.fir_filter_ccf(
            1,
            firdes.root_raised_cosine(
                1,
                samp_rate,
                (samp_rate/sps),
                alpha,
                (span*sps + 1)))
        self.prbs_check = digital.descrambler_bb(0x4001, 0x7F, 14)
        self.prbs = digital.scrambler_bb(0x4001, 0x7F, 14)
        self.ppm_shift = blocks.add_const_ff((-sps))
        self.ppm_scale = blocks.multiply_const_ff((-1e6/sps))
        self.ppm_num = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.ppm_num.set_update_time(0.10)
        self.ppm_num.set_title("Clock offset seen by the timing loop (ppm)")

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['ppm', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.ppm_num.set_min(i, -3000)
            self.ppm_num.set_max(i, 3000)
            self.ppm_num.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.ppm_num.set_label(i, "Data {0}".format(i))
            else:
                self.ppm_num.set_label(i, labels[i])
            self.ppm_num.set_unit(i, units[i])
            self.ppm_num.set_factor(i, factor[i])

        self.ppm_num.enable_autoscale(False)
        self._ppm_num_win = sip.wrapinstance(self.ppm_num.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._ppm_num_win)
        self.ppm_avg = filter.single_pole_iir_filter_ff((1e-3), 1)
        self.phase_unused = blocks.null_sink(gr.sizeof_float*1)
        self.phase_scope = qtgui.time_sink_f(
            1000, #size
            rs, #samp_rate
            "Carrier loop: phase-detector output", #name
            1, #number of inputs
            None # parent
        )
        self.phase_scope.set_update_time(0.10)
        self.phase_scope.set_y_axis(-1.5, 1.5)

        self.phase_scope.set_y_label('Amplitude', "")

        self.phase_scope.enable_tags(True)
        self.phase_scope.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.phase_scope.enable_autoscale(False)
        self.phase_scope.enable_grid(True)
        self.phase_scope.enable_axis_labels(True)
        self.phase_scope.enable_control_panel(False)
        self.phase_scope.enable_stem_plot(False)


        labels = ['Signal 1', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.phase_scope.set_line_label(i, "Data {0}".format(i))
            else:
                self.phase_scope.set_line_label(i, labels[i])
            self.phase_scope.set_line_width(i, widths[i])
            self.phase_scope.set_line_color(i, colors[i])
            self.phase_scope.set_line_style(i, styles[i])
            self.phase_scope.set_line_marker(i, markers[i])
            self.phase_scope.set_line_alpha(i, alphas[i])

        self._phase_scope_win = sip.wrapinstance(self.phase_scope.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._phase_scope_win)
        self.offset_wave = analog.sig_source_f(samp_rate, analog.GR_SQR_WAVE, f_sq, df_step, (df - f_corr), 0)
        self.offset_nco = analog.frequency_modulator_fc((2*math.pi/samp_rate))
        # Create the options list
        self._noise_on_options = [0, 1]
        # Create the labels list
        self._noise_on_labels = ['Off', 'On']
        # Create the combo box
        self._noise_on_tool_bar = Qt.QToolBar(self)
        self._noise_on_tool_bar.addWidget(Qt.QLabel("Injected noise" + ": "))
        self._noise_on_combo_box = Qt.QComboBox()
        self._noise_on_tool_bar.addWidget(self._noise_on_combo_box)
        for _label in self._noise_on_labels: self._noise_on_combo_box.addItem(_label)
        self._noise_on_callback = lambda i: Qt.QMetaObject.invokeMethod(self._noise_on_combo_box, "setCurrentIndex", Qt.Q_ARG("int", self._noise_on_options.index(i)))
        self._noise_on_callback(self.noise_on)
        self._noise_on_combo_box.currentIndexChanged.connect(
            lambda i: self.set_noise_on(self._noise_on_options[i]))
        # Create the radio buttons
        self.top_layout.addWidget(self._noise_on_tool_bar)
        self.noise = analog.noise_source_c(analog.GR_GAUSSIAN, (noise_on*noise_amp), 0)
        self.no_sync_sampler = blocks.keep_one_in_n(gr.sizeof_gr_complex*1, sps)
        self.log_interleave = blocks.interleave(gr.sizeof_float*1, 1)
        self.log_gate = blocks.copy(gr.sizeof_float*1)
        self.log_gate.set_enabled(rec_loop)
        self.log_file = blocks.file_sink(gr.sizeof_float*1, 'lab07_loop_log.f32', False)
        self.log_file.set_unbuffered(False)
        self.ideal_points = digital.chunks_to_symbols_bc(sym_table, 1)
        self.gray_map = digital.map_bb([0, 1, 3, 2])
        self.gray_demap = digital.map_bb([0, 1, 3, 2])
        self.freq_num = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.freq_num.set_update_time(0.10)
        self.freq_num.set_title("Carrier loop frequency estimate (Hz)")

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['Hz', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.freq_num.set_min(i, -20000)
            self.freq_num.set_max(i, 20000)
            self.freq_num.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.freq_num.set_label(i, "Data {0}".format(i))
            else:
                self.freq_num.set_label(i, labels[i])
            self.freq_num.set_unit(i, units[i])
            self.freq_num.set_factor(i, factor[i])

        self.freq_num.enable_autoscale(False)
        self._freq_num_win = sip.wrapinstance(self.freq_num.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._freq_num_win)
        self.freq_hz = blocks.multiply_const_ff((rs/(2*math.pi)))
        self.freq_avg = filter.single_pole_iir_filter_ff((1e-3), 1)
        self.floor_noise = analog.noise_source_c(analog.GR_GAUSSIAN, (1e-3), 0)
        self.evm_rms = blocks.rms_cf((1e-3))
        self.evm_percent = blocks.multiply_const_ff(100)
        self.evm_num = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.evm_num.set_update_time(0.10)
        self.evm_num.set_title("EVM (%)")

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['%', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.evm_num.set_min(i, 0)
            self.evm_num.set_max(i, 100)
            self.evm_num.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.evm_num.set_label(i, "Data {0}".format(i))
            else:
                self.evm_num.set_label(i, labels[i])
            self.evm_num.set_unit(i, units[i])
            self.evm_num.set_factor(i, factor[i])

        self.evm_num.enable_autoscale(False)
        self._evm_num_win = sip.wrapinstance(self.evm_num.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._evm_num_win)
        self.errors_float = blocks.char_to_float(1, 1)
        self.error_vector = blocks.sub_cc(1)
        self.error_count = blocks.integrate_ff(n_ber, 1)
        self._ebn0_db_range = qtgui.Range(0, 20, 0.5, 10, 200)
        self._ebn0_db_win = qtgui.RangeWidget(self._ebn0_db_range, self.set_ebn0_db, "Eb/N0 of the injected noise (dB)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_layout.addWidget(self._ebn0_db_win)
        self.diff_enc = digital.diff_encoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.diff_dec = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.dibits_to_bits = blocks.unpack_k_bits_bb(2)
        self.decision = digital.constellation_decoder_cb(digital.constellation_dqpsk().base())
        self.costas = digital.costas_loop_cc(bw_c, 4, False)
        self.const_timing = qtgui.const_sink_c(
            1024, #size
            "2) After timing recovery", #name
            1, #number of inputs
            None # parent
        )
        self.const_timing.set_update_time(0.10)
        self.const_timing.set_y_axis((-2), 2)
        self.const_timing.set_x_axis((-2), 2)
        self.const_timing.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.const_timing.enable_autoscale(False)
        self.const_timing.enable_grid(True)
        self.const_timing.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.const_timing.set_line_label(i, "Data {0}".format(i))
            else:
                self.const_timing.set_line_label(i, labels[i])
            self.const_timing.set_line_width(i, widths[i])
            self.const_timing.set_line_color(i, colors[i])
            self.const_timing.set_line_style(i, styles[i])
            self.const_timing.set_line_marker(i, markers[i])
            self.const_timing.set_line_alpha(i, alphas[i])

        self._const_timing_win = sip.wrapinstance(self.const_timing.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._const_timing_win)
        self.const_raw = qtgui.const_sink_c(
            1024, #size
            "1) No synchronisation", #name
            1, #number of inputs
            None # parent
        )
        self.const_raw.set_update_time(0.10)
        self.const_raw.set_y_axis((-2), 2)
        self.const_raw.set_x_axis((-2), 2)
        self.const_raw.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.const_raw.enable_autoscale(False)
        self.const_raw.enable_grid(True)
        self.const_raw.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.const_raw.set_line_label(i, "Data {0}".format(i))
            else:
                self.const_raw.set_line_label(i, labels[i])
            self.const_raw.set_line_width(i, widths[i])
            self.const_raw.set_line_color(i, colors[i])
            self.const_raw.set_line_style(i, styles[i])
            self.const_raw.set_line_marker(i, markers[i])
            self.const_raw.set_line_alpha(i, alphas[i])

        self._const_raw_win = sip.wrapinstance(self.const_raw.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._const_raw_win)
        self.const_carrier = qtgui.const_sink_c(
            1024, #size
            "3) After carrier recovery", #name
            1, #number of inputs
            None # parent
        )
        self.const_carrier.set_update_time(0.10)
        self.const_carrier.set_y_axis((-2), 2)
        self.const_carrier.set_x_axis((-2), 2)
        self.const_carrier.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.const_carrier.enable_autoscale(False)
        self.const_carrier.enable_grid(True)
        self.const_carrier.enable_axis_labels(True)


        labels = ['', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.const_carrier.set_line_label(i, "Data {0}".format(i))
            else:
                self.const_carrier.set_line_label(i, labels[i])
            self.const_carrier.set_line_width(i, widths[i])
            self.const_carrier.set_line_color(i, colors[i])
            self.const_carrier.set_line_style(i, styles[i])
            self.const_carrier.set_line_marker(i, markers[i])
            self.const_carrier.set_line_alpha(i, alphas[i])

        self._const_carrier_win = sip.wrapinstance(self.const_carrier.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._const_carrier_win)
        self.clock_offset = filter.mmse_resampler_cc(0, (1 + clk_ppm*1e-6))
        self.channel_delay = blocks.delay(gr.sizeof_gr_complex*1, 4)
        self.channel = blocks.multiply_const_cc(0.1*cmath.exp(1j*ch_phase))
        self.carrier_scope = qtgui.time_sink_f(
            1000, #size
            rs, #samp_rate
            "Carrier loop: frequency estimate (Hz) and applied offset (Hz)", #name
            2, #number of inputs
            None # parent
        )
        self.carrier_scope.set_update_time(0.10)
        self.carrier_scope.set_y_axis(-1000, 1000)

        self.carrier_scope.set_y_label('Amplitude', "")

        self.carrier_scope.enable_tags(True)
        self.carrier_scope.set_trigger_mode(qtgui.TRIG_MODE_AUTO, qtgui.TRIG_SLOPE_POS, df - f_corr + df_step/2, 0.001, 1, "")
        self.carrier_scope.enable_autoscale(True)
        self.carrier_scope.enable_grid(True)
        self.carrier_scope.enable_axis_labels(True)
        self.carrier_scope.enable_control_panel(False)
        self.carrier_scope.enable_stem_plot(False)


        labels = ['frequency estimate', 'applied offset', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(2):
            if len(labels[i]) == 0:
                self.carrier_scope.set_line_label(i, "Data {0}".format(i))
            else:
                self.carrier_scope.set_line_label(i, labels[i])
            self.carrier_scope.set_line_width(i, widths[i])
            self.carrier_scope.set_line_color(i, colors[i])
            self.carrier_scope.set_line_style(i, styles[i])
            self.carrier_scope.set_line_marker(i, markers[i])
            self.carrier_scope.set_line_alpha(i, alphas[i])

        self._carrier_scope_win = sip.wrapinstance(self.carrier_scope.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._carrier_scope_win)
        self.bits_to_dibits = blocks.pack_k_bits_bb(2)
        self.ber_num = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.ber_num.set_update_time(0.10)
        self.ber_num.set_title("BER reading (0 = locked)")

        labels = ['', '', '', '', '',
            '', '', '', '', '']
        units = ['', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.ber_num.set_min(i, 0)
            self.ber_num.set_max(i, 1)
            self.ber_num.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.ber_num.set_label(i, "Data {0}".format(i))
            else:
                self.ber_num.set_label(i, labels[i])
            self.ber_num.set_unit(i, units[i])
            self.ber_num.set_factor(i, factor[i])

        self.ber_num.enable_autoscale(False)
        self._ber_num_win = sip.wrapinstance(self.ber_num.qwidget(), Qt.QWidget)
        self.top_layout.addWidget(self._ber_num_win)
        self.apply_offset = blocks.multiply_vcc(1)
        self.agc_symbols = analog.agc_cc((1e-3), 1.0, 1.0, 65536)
        self.agc_samples = analog.agc_cc((1e-3), 1.0, 1.0, 65536)
        self.add_noise = blocks.add_vcc(1)
        self.add_floor = blocks.add_vcc(1)


        ##################################################
        # Connections
        ##################################################
        self.connect((self.add_floor, 0), (self.apply_offset, 0))
        self.connect((self.add_floor, 0), (self.rxlvl_rms, 0))
        self.connect((self.add_noise, 0), (self.rrc_rx, 0))
        self.connect((self.add_noise, 0), (self.rx_spec, 0))
        self.connect((self.agc_samples, 0), (self.no_sync_sampler, 0))
        self.connect((self.agc_samples, 0), (self.symbol_sync, 0))
        self.connect((self.agc_symbols, 0), (self.const_timing, 0))
        self.connect((self.agc_symbols, 0), (self.costas, 0))
        self.connect((self.apply_offset, 0), (self.clock_offset, 0))
        self.connect((self.bits_to_dibits, 0), (self.gray_map, 0))
        self.connect((self.channel, 0), (self.channel_delay, 0))
        self.connect((self.channel_delay, 0), (self.add_floor, 0))
        self.connect((self.clock_offset, 0), (self.add_noise, 0))
        self.connect((self.costas, 0), (self.const_carrier, 0))
        self.connect((self.costas, 0), (self.decision, 0))
        self.connect((self.costas, 0), (self.error_vector, 0))
        self.connect((self.costas, 1), (self.freq_hz, 0))
        self.connect((self.costas, 3), (self.log_interleave, 1))
        self.connect((self.costas, 3), (self.phase_scope, 0))
        self.connect((self.costas, 2), (self.phase_unused, 0))
        self.connect((self.decision, 0), (self.diff_dec, 0))
        self.connect((self.decision, 0), (self.ideal_points, 0))
        self.connect((self.dibits_to_bits, 0), (self.prbs_check, 0))
        self.connect((self.diff_dec, 0), (self.gray_demap, 0))
        self.connect((self.diff_enc, 0), (self.to_symbols, 0))
        self.connect((self.error_count, 0), (self.to_rate, 0))
        self.connect((self.error_vector, 0), (self.evm_rms, 0))
        self.connect((self.errors_float, 0), (self.error_count, 0))
        self.connect((self.evm_percent, 0), (self.evm_num, 0))
        self.connect((self.evm_rms, 0), (self.evm_percent, 0))
        self.connect((self.floor_noise, 0), (self.add_floor, 1))
        self.connect((self.freq_avg, 0), (self.freq_num, 0))
        self.connect((self.freq_hz, 0), (self.carrier_scope, 0))
        self.connect((self.freq_hz, 0), (self.freq_avg, 0))
        self.connect((self.freq_hz, 0), (self.log_interleave, 0))
        self.connect((self.gray_demap, 0), (self.dibits_to_bits, 0))
        self.connect((self.gray_map, 0), (self.diff_enc, 0))
        self.connect((self.ideal_points, 0), (self.error_vector, 1))
        self.connect((self.log_gate, 0), (self.log_file, 0))
        self.connect((self.log_interleave, 0), (self.log_gate, 0))
        self.connect((self.no_sync_sampler, 0), (self.const_raw, 0))
        self.connect((self.noise, 0), (self.add_noise, 1))
        self.connect((self.offset_nco, 0), (self.apply_offset, 1))
        self.connect((self.offset_wave, 0), (self.offset_nco, 0))
        self.connect((self.offset_wave, 0), (self.step_at_symbol_rate, 0))
        self.connect((self.ppm_avg, 0), (self.ppm_num, 0))
        self.connect((self.ppm_scale, 0), (self.ppm_avg, 0))
        self.connect((self.ppm_shift, 0), (self.ppm_scale, 0))
        self.connect((self.prbs, 0), (self.bits_to_dibits, 0))
        self.connect((self.prbs_check, 0), (self.errors_float, 0))
        self.connect((self.rrc_rx, 0), (self.agc_samples, 0))
        self.connect((self.rrc_tx, 0), (self.throttle, 0))
        self.connect((self.rxlvl_log, 0), (self.rxlvl_num, 0))
        self.connect((self.rxlvl_rms, 0), (self.rxlvl_log, 0))
        self.connect((self.step_at_symbol_rate, 0), (self.carrier_scope, 1))
        self.connect((self.symbol_sync, 0), (self.agc_symbols, 0))
        self.connect((self.symbol_sync, 1), (self.log_interleave, 2))
        self.connect((self.symbol_sync, 2), (self.log_interleave, 3))
        self.connect((self.symbol_sync, 3), (self.ppm_shift, 0))
        self.connect((self.symbol_sync, 2), (self.timing_scope, 1))
        self.connect((self.symbol_sync, 1), (self.timing_scope, 0))
        self.connect((self.throttle, 0), (self.channel, 0))
        self.connect((self.to_rate, 0), (self.ber_num, 0))
        self.connect((self.to_symbols, 0), (self.rrc_tx, 0))
        self.connect((self.zeros, 0), (self.prbs, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "lab07_sim")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.set_noise_amp(math.sqrt(10**(self.sig_db/10)*self.sps/(self.k_bits*10**(self.ebn0_db/10))))
        self.set_rs(self.samp_rate/self.sps)
        self.no_sync_sampler.set_n(self.sps)
        self.ppm_scale.set_k((-1e6/self.sps))
        self.ppm_shift.set_k((-self.sps))
        self.rrc_rx.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))
        self.rrc_tx.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))
        self.step_at_symbol_rate.set_n(self.sps)
        self.symbol_sync.set_sps(self.sps)

    def get_sig_db(self):
        return self.sig_db

    def set_sig_db(self, sig_db):
        self.sig_db = sig_db
        self.set_noise_amp(math.sqrt(10**(self.sig_db/10)*self.sps/(self.k_bits*10**(self.ebn0_db/10))))
        Qt.QMetaObject.invokeMethod(self._sig_db_line_edit, "setText", Qt.Q_ARG("QString", eng_notation.num_to_str(self.sig_db)))

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.set_rs(self.samp_rate/self.sps)
        self.offset_nco.set_sensitivity((2*math.pi/self.samp_rate))
        self.offset_wave.set_sampling_freq(self.samp_rate)
        self.rrc_rx.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))
        self.rrc_tx.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))
        self.rx_spec.set_frequency_range(0, self.samp_rate)
        self.throttle.set_sample_rate(self.samp_rate)

    def get_k_bits(self):
        return self.k_bits

    def set_k_bits(self, k_bits):
        self.k_bits = k_bits
        self.set_noise_amp(math.sqrt(10**(self.sig_db/10)*self.sps/(self.k_bits*10**(self.ebn0_db/10))))

    def get_ebn0_db(self):
        return self.ebn0_db

    def set_ebn0_db(self, ebn0_db):
        self.ebn0_db = ebn0_db
        self.set_noise_amp(math.sqrt(10**(self.sig_db/10)*self.sps/(self.k_bits*10**(self.ebn0_db/10))))

    def get_sym_table(self):
        return self.sym_table

    def set_sym_table(self, sym_table):
        self.sym_table = sym_table
        self.ideal_points.set_symbol_table(self.sym_table)
        self.to_symbols.set_symbol_table(self.sym_table)

    def get_span(self):
        return self.span

    def set_span(self, span):
        self.span = span
        self.rrc_rx.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))
        self.rrc_tx.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))

    def get_rs(self):
        return self.rs

    def set_rs(self, rs):
        self.rs = rs
        self.carrier_scope.set_samp_rate(self.rs)
        self.freq_hz.set_k((self.rs/(2*math.pi)))
        self.phase_scope.set_samp_rate(self.rs)
        self.timing_scope.set_samp_rate(self.rs)

    def get_rec_loop(self):
        return self.rec_loop

    def set_rec_loop(self, rec_loop):
        self.rec_loop = rec_loop
        self._rec_loop_callback(self.rec_loop)
        self.log_gate.set_enabled(self.rec_loop)

    def get_noise_on(self):
        return self.noise_on

    def set_noise_on(self, noise_on):
        self.noise_on = noise_on
        self._noise_on_callback(self.noise_on)
        self.noise.set_amplitude((self.noise_on*self.noise_amp))

    def get_noise_amp(self):
        return self.noise_amp

    def set_noise_amp(self, noise_amp):
        self.noise_amp = noise_amp
        self.noise.set_amplitude((self.noise_on*self.noise_amp))

    def get_n_ber(self):
        return self.n_ber

    def set_n_ber(self, n_ber):
        self.n_ber = n_ber
        self.to_rate.set_k((1.0/self.n_ber))

    def get_f_sq(self):
        return self.f_sq

    def set_f_sq(self, f_sq):
        self.f_sq = f_sq
        self.offset_wave.set_frequency(self.f_sq)

    def get_f_corr(self):
        return self.f_corr

    def set_f_corr(self, f_corr):
        self.f_corr = f_corr
        self.carrier_scope.set_trigger_mode(qtgui.TRIG_MODE_AUTO, qtgui.TRIG_SLOPE_POS, self.df - self.f_corr + self.df_step/2, 0.001, 1, "")
        self.offset_wave.set_offset((self.df - self.f_corr))

    def get_df_step(self):
        return self.df_step

    def set_df_step(self, df_step):
        self.df_step = df_step
        self.carrier_scope.set_trigger_mode(qtgui.TRIG_MODE_AUTO, qtgui.TRIG_SLOPE_POS, self.df - self.f_corr + self.df_step/2, 0.001, 1, "")
        self.offset_wave.set_amplitude(self.df_step)

    def get_df(self):
        return self.df

    def set_df(self, df):
        self.df = df
        self.carrier_scope.set_trigger_mode(qtgui.TRIG_MODE_AUTO, qtgui.TRIG_SLOPE_POS, self.df - self.f_corr + self.df_step/2, 0.001, 1, "")
        self.offset_wave.set_offset((self.df - self.f_corr))

    def get_damp_t(self):
        return self.damp_t

    def set_damp_t(self, damp_t):
        self.damp_t = damp_t
        self.symbol_sync.set_damping_factor(self.damp_t)

    def get_clk_ppm(self):
        return self.clk_ppm

    def set_clk_ppm(self, clk_ppm):
        self.clk_ppm = clk_ppm
        self.clock_offset.set_resamp_ratio((1 + self.clk_ppm*1e-6))

    def get_ch_phase(self):
        return self.ch_phase

    def set_ch_phase(self, ch_phase):
        self.ch_phase = ch_phase
        self.channel.set_k(0.1*cmath.exp(1j*self.ch_phase))

    def get_bw_t(self):
        return self.bw_t

    def set_bw_t(self, bw_t):
        self.bw_t = bw_t
        self.symbol_sync.set_loop_bandwidth(self.bw_t)

    def get_bw_c(self):
        return self.bw_c

    def set_bw_c(self, bw_c):
        self.bw_c = bw_c
        self.costas.set_loop_bandwidth(self.bw_c)

    def get_alpha(self):
        return self.alpha

    def set_alpha(self, alpha):
        self.alpha = alpha
        self.rrc_rx.set_taps(firdes.root_raised_cosine(1, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))
        self.rrc_tx.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, (self.samp_rate/self.sps), self.alpha, (self.span*self.sps + 1)))




def main(top_block_cls=lab07_sim, options=None):

    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()

    tb.start()
    tb.flowgraph_started.set()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
