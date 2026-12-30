import math
import numpy as np


def sweep(tb, start_hz, stop_hz, settle=0.4, avoid_dc=False):
    """Measure the whole range, return stitched (freqs, db)."""
    usable = (0.39 if avoid_dc else 0.8) * tb.samp_rate
    n_chunks = max(1, math.ceil((stop_hz - start_hz) / usable))
    all_f, all_db = [], []
    for i in range(n_chunks):
        lo = start_hz + i * usable
        if avoid_dc:
            center = lo - 100_000
        elif n_chunks == 1:
            center = (start_hz + stop_hz) / 2
            lo = center - usable / 2
        else:
            center = lo + usable / 2
        f, db = tb.measure(center, settle)
        sel = (f >= lo) & (f < lo + usable)
        all_f.append(f[sel])
        all_db.append(db[sel])
    f = np.concatenate(all_f)
    db = np.concatenate(all_db)
    # half a channel of margin so the edge channels are complete
    sel = (f >= start_hz - 6_250) & (f <= stop_hz + 6_250)
    return f[sel], db[sel]
