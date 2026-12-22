#!/usr/bin/env python3
"""
Live FM band scanner for HackRF (GNU Radio 3.10 + gr-osmosdr).

Sweeps a frequency range, measures the spectrum, detects stations on the
100 kHz channel grid and reprints the list every few seconds.

Usage:
    python3 hackrf_scan.py 96 100
    python3 hackrf_scan.py 88 108 --threshold 12 --interval 3
"""
import argparse
import math
import sys
import time

import numpy as np
from gnuradio import gr, blocks, fft, filter
from gnuradio.fft import window
import osmosdr


class Analyzer(gr.top_block):
    """HackRF -> FFT -> power -> smoothing -> probe (latest averaged spectrum)."""

    def __init__(self, samp_rate, fft_size, rf_gain, if_gain, bb_gain, alpha=0.05):
        gr.top_block.__init__(self, "Spectrum analyzer")
        self.samp_rate = samp_rate
        self.fft_size = fft_size

        self.src = osmosdr.source(args="numchan=1 hackrf=0")
        self.src.set_sample_rate(samp_rate)
        self.src.set_center_freq(100e6, 0)
        self.src.set_gain_mode(False, 0)
        self.src.set_gain(rf_gain, "RF", 0)
        self.src.set_gain(if_gain, "IF", 0)
        self.src.set_gain(bb_gain, "BB", 0)
        self.src.set_bandwidth(0, 0)

        self.s2v = blocks.stream_to_vector(gr.sizeof_gr_complex, fft_size)
        self.fft = fft.fft_vcc(fft_size, True, window.blackmanharris(fft_size), True)
        self.mag = blocks.complex_to_mag_squared(fft_size)
        self.iir = filter.single_pole_iir_filter_ff(alpha, fft_size)
        self.probe = blocks.probe_signal_vf(fft_size)

        self.connect(self.src, self.s2v, self.fft, self.mag, self.iir, self.probe)

    def measure(self, center_hz, settle=0.4):
        """Tune, wait for the average to settle, return (freqs_hz, power_db)."""
        self.src.set_center_freq(center_hz, 0)
        time.sleep(settle)
        p = np.array(self.probe.level(), dtype=np.float64)
        print(p)
        n = self.fft_size
        print(n)

        # Remove the HackRF DC spike in the middle by interpolating over it.
        mid = n // 2
        idx = np.arange(mid - 4, mid + 5)
        keep = np.array([mid - 8, mid - 7, mid + 7, mid + 8])
        p[idx] = np.interp(idx, keep, p[keep])

        freqs = center_hz + (np.arange(n) - n / 2) * self.samp_rate / n
        db = 10 * np.log10(p + 1e-20)
        return freqs, db


def sweep(tb, start_hz, stop_hz):
    """Measure the whole range, return stitched (freqs, db)."""
    usable = 0.8 * tb.samp_rate  # skip the rolled-off edges of each capture
    n_chunks = max(1, math.ceil((stop_hz - start_hz) / usable))
    all_f, all_db = [], []
    for i in range(n_chunks):
        center = start_hz + usable / 2 + i * usable
        if n_chunks == 1:
            center = (start_hz + stop_hz) / 2
        f, db = tb.measure(center)
        sel = (f >= center - usable / 2) & (f < center + usable / 2)
        all_f.append(f[sel])
        all_db.append(db[sel])
    f = np.concatenate(all_f)
    db = np.concatenate(all_db)
    sel = (f >= start_hz) & (f <= stop_hz)
    return f[sel], db[sel]


def detect(freqs, db, start_hz, stop_hz, threshold_db, grid_hz=100_000):
    """Find stations on the channel grid. Returns (stations, noise_floor)."""
    floor = float(np.percentile(db, 20))
    first = math.ceil(start_hz / grid_hz) * grid_hz
    chans = np.arange(first, stop_hz + 1, grid_hz)

    chan_db = np.empty(len(chans))
    for i, ch in enumerate(chans):
        lo = np.searchsorted(freqs, ch - grid_hz / 2)
        hi = np.searchsorted(freqs, ch + grid_hz / 2)
        chan_db[i] = db[lo:hi].max() if hi > lo else -999

    stations = []
    for i, ch in enumerate(chans):
        level = chan_db[i] - floor
        if level < threshold_db:
            continue
        left = chan_db[i - 1] if i > 0 else -999
        right = chan_db[i + 1] if i < len(chans) - 1 else -999
        if chan_db[i] >= left and chan_db[i] >= right:  # local maximum only
            stations.append((ch, level))
    return stations, floor


def show(stations, floor, start_hz, stop_hz, sweep_time):
    out = ["\033[H\033[J"]
    out.append(f"FM scan {start_hz/1e6:.1f}-{stop_hz/1e6:.1f} MHz   "
               f"noise floor {floor:.1f} dB (relative)   sweep {sweep_time:.1f}s")
    out.append(f"{len(stations)} station(s) found      Ctrl+C to quit\n")
    out.append(f"{'MHz':>8}  {'dB above floor':>14}")
    for ch, level in stations:
        bar = "#" * int(min(level, 60))
        out.append(f"{ch/1e6:8.1f}  {level:14.1f}  {bar}")
    sys.stdout.write("\n".join(out) + "\n")
    sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("start_mhz", type=float)
    ap.add_argument("stop_mhz", type=float)
    ap.add_argument("--threshold", type=float, default=10.0,
                    help="dB above noise floor to count as a station (default 10)")
    ap.add_argument("--interval", type=float, default=2.0,
                    help="pause between sweeps in seconds (default 2)")
    ap.add_argument("--rf-gain", type=int, default=0, choices=[0, 14])
    ap.add_argument("--if-gain", type=int, default=24)
    ap.add_argument("--bb-gain", type=int, default=20)
    a = ap.parse_args()

    start_hz, stop_hz = a.start_mhz * 1e6, a.stop_mhz * 1e6
    tb = Analyzer(10_000_000, 8192, a.rf_gain, a.if_gain, a.bb_gain)
    tb.start()
    try:
        while True:
            t0 = time.time()
            f, db = sweep(tb, start_hz, stop_hz)
            stations, floor = detect(f, db, start_hz, stop_hz, a.threshold)
            show(stations, floor, start_hz, stop_hz, time.time() - t0)
            time.sleep(a.interval)
    except KeyboardInterrupt:
        pass
    finally:
        tb.stop()
        tb.wait()


if __name__ == "__main__":
    main()
