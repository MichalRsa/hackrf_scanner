"""Play one WFM broadcast station using the Analyzer's HackRF source."""

import math

from gnuradio import analog, audio, blocks, filter
from gnuradio.filter import firdes

OFFSET = 250_000  # tune beside the station to avoid the DC spike
QUAD_RATE = 400_000
AUDIO_RATE = 48_000


class Listener:
    def __init__(self, analyzer, mode="wfm", squelch_db=-50.0, deviation=5e3):
        self.a = analyzer
        self.mode = mode
        self.squelch_db = squelch_db
        self.deviation = deviation
        self.volume = 0.5
        self._gain = None

    def start(self, freq_hz):
        """Switch the flowgraph from spectrum analysis to audio."""
        if self.mode == "nfm":
            return self._start_nfm(freq_hz)
        a = self.a
        rate = a.samp_rate
        channel = filter.freq_xlating_fir_filter_ccf(
            int(rate // QUAD_RATE),
            firdes.low_pass(1.0, rate, 62.5e3, 25e3),
            OFFSET,
            rate,
        )
        demod = analog.quadrature_demod_cf(QUAD_RATE / (2 * math.pi * 75e3))
        lowpass = filter.fir_filter_fff(
            8, firdes.low_pass(1.0, QUAD_RATE, 15e3, 3e3)
        )  # 400 kHz -> 50 kHz, mono
        deemph = analog.fm_deemph(QUAD_RATE // 8, 50e-6)  # 50 us: Europe
        resample = filter.rational_resampler_fff(24, 25)  # 50 kHz -> 48 kHz
        gain = blocks.multiply_const_ff(self.volume)
        sink = audio.sink(AUDIO_RATE, "", True)

        self._halt()
        a.src.set_center_freq(freq_hz - OFFSET, 0)
        a.tb.connect(a.src, channel, demod, lowpass, deemph, resample, gain, sink)
        self._gain = gain
        a.tb.start()

    def stop(self):
        """Switch back to spectrum analysis."""
        a = self.a
        self._halt()
        self._gain = None
        a.tb.connect(a.src, a.s2v, a.fft, a.mag, a.iir, a.probe)
        a.tb.start()

    def set_volume(self, volume):
        self.volume = min(max(volume, 0.0), 2.0)
        if self._gain is not None:
            self._gain.set_k(self.volume)

    def _halt(self):
        self.a.tb.stop()
        self.a.tb.wait()
        self.a.tb.disconnect_all()

    def _start_nfm(self, freq_hz):
        a = self.a
        rate = a.samp_rate
        if_rate = 50_000
        first = filter.freq_xlating_fir_filter_ccf(
            int(rate // QUAD_RATE),
            firdes.low_pass(1.0, rate, 50e3, 100e3),
            OFFSET,
            rate,
        )
        channel = filter.fir_filter_ccf(
            8, firdes.low_pass(1.0, QUAD_RATE, 7e3, 3e3)
        )  # 400 kHz -> 50 kHz
        squelch = analog.pwr_squelch_cc(self.squelch_db, 1e-3, 0, False)
        demod = analog.quadrature_demod_cf(if_rate / (2 * math.pi * self.deviation))
        voice = filter.fir_filter_fff(
            1, firdes.band_pass(1.0, if_rate, 300, 3000, 200)
        )  # also removes CTCSS tones
        deemph = analog.fm_deemph(if_rate, 75e-6)
        resample = filter.rational_resampler_fff(24, 25)
        gain = blocks.multiply_const_ff(self.volume)
        sink = audio.sink(AUDIO_RATE, "", True)

        self._halt()
        a.src.set_center_freq(freq_hz - OFFSET, 0)
        a.tb.connect(
            a.src, first, channel, squelch, demod, voice, deemph, resample, gain, sink
        )
        self._gain = gain
        a.tb.start()
