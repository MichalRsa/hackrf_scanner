import time

from hackrf_scanner.models import Spectrum
from hackrf_scanner.sdr.analyzer import Analyzer
from hackrf_scanner.sdr.sweep import sweep
from hackrf_scanner.detection.detector import detect


class Scanner:
    """Coordinates spectrum acquisition and signal detection."""

    def __init__(
        self,
        start_hz,
        stop_hz,
        threshold_db=10.0,
        samp_rate=10_000_000,
        fft_size=8192,
        rf_gain=0,
        if_gain=24,
        bb_gain=20,
    ):
        self.start_hz = start_hz
        self.stop_hz = stop_hz
        self.threshold_db = threshold_db

        self.analyzer = Analyzer(
            samp_rate,
            fft_size,
            rf_gain,
            if_gain,
            bb_gain,
        )

        self.running = False

    def start(self):
        """Start the SDR hardware."""

        if self.running:
            return

        self.analyzer.start()
        self.running = True

    def stop(self):
        """Stop the SDR hardware."""

        if not self.running:
            return

        self.analyzer.stop()
        self.running = False

    def scan(self):
        """Perform one sweep and return a Spectrum result."""

        if not self.running:
            raise RuntimeError("Scanner is not running")

        t0 = time.time()

        freqs, db = sweep(
            self.analyzer,
            self.start_hz,
            self.stop_hz,
        )

        stations, floor = detect(
            freqs,
            db,
            self.start_hz,
            self.stop_hz,
            self.threshold_db,
        )

        return Spectrum(
            frequencies=freqs,
            power_db=db,
            noise_floor=floor,
            stations=stations,
            sweep_time=time.time() - t0,
        )
