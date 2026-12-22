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
