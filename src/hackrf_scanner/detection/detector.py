import math
import numpy as np

from hackrf_scanner.models import Station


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
            stations.append(
                Station(
                    frequency=float(ch),
                    signal_db=float(level),
                )
            )
    return stations, floor
