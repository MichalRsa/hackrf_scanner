#!/usr/bin/env python3
"""
Simple broadcast FM (WFM) radio receiver for HackRF using GNU Radio 3.10+.

Usage:
    python3 hackrf_fm.py 100.5          # frequency in MHz
    python3 hackrf_fm.py 100.5 --rf-gain 14 --if-gain 24 --bb-gain 24 --volume 0.8
"""

import argparse
from configparser import Interpolation
import signal
import sys

from gnuradio import gr, blocks, analog, filter, audio
from gnuradio.filter import firdes
import osmosdr


class HackRFFM(gr.top_block):
    """docstring for HackRFFM."""

    def __init__(self, freq_hz, rf_gain, if_gain, bb_gain, volume):
        gr.top_block.__init__(self, "HackRF FM Receiver")

        samp_rate = 2_000_000
        offset = 250_000
        decim = 4
        quad_rate = samp_rate // decim
        audio_rate = 48_000

        self.src = osmosdr.source(args="numchan=1 hackrf=0")
        self.src.set_sample_rate(samp_rate)
        self.src.set_center_freq(freq_hz - offset, 0)
        self.src.set_freq_corr(0, 0)
        self.src.set_gain_mode(False, 0)
        self.src.set_gain(rf_gain, "RF", 0)
        self.src.set_gain(if_gain, "IF", 0)
        self.src.set_gain(bb_gain, "BB", 0)
        self.src.set_bandwidth(0, 0)

        taps = firdes.low_pass(1.0, samp_rate, 100_000, 50_000)
        self.xlate = filter.freq_xlating_fft_filter_ccc(decim, taps, offset, samp_rate)

        self.demod = analog.wfm_rcv(quad_rate=quad_rate, audio_decimation=10)

        self.resamp = filter.rational_resampler_fff(interpolation=24, decimation=25)

        self.vol = blocks.multiply_const_ff(volume)
        self.sink = audio.sink(audio_rate, "", True)

        self.connect(self.src, self.xlate, self.demod, self.resamp, self.vol, self.sink)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("freq_mhz", type=float, help="Station frequency in MHz, e.g. 100.5")
    p.add_argument("--rf-gain", type=int, default=0, choices=[0, 14])
    p.add_argument("--if-gain", type=int, default=24)
    p.add_argument("--bb-gain", type=int, default=24)
    p.add_argument("--volume", type=float, default=0.8)
    a = p.parse_args()

    tb = HackRFFM(a.freq_mhz * 1e6, a.rf_gain, a.if_gain, a.bb_gain, a.volume)

    def stop(*_):
        tb.stop()
        tb.wait()
        sys.exit(0)

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    tb.start()
    print(f"Playing {a.freq_mhz} MHz. Press Ctrl+C to quit.")
    tb.wait()


if __name__ == "__main__":
    main()
