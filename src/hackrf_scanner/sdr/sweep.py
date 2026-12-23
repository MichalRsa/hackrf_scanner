import math
import numpy as np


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
