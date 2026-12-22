import argparse
import math
import sys
import time
import numpy as np

from hackrf_scanner.sdr.analyzer import Analyzer
from hackrf_scanner.detection.detector import detect


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("start_mhz", type=float)
    ap.add_argument("stop_mhz", type=float)
    ap.add_argument(
        "--threshold",
        type=float,
        default=10.0,
        help="dB above noise floor to count as a station (default 10)",
    )
    ap.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="pause between sweeps in seconds (default 2)",
    )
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


def show(stations, floor, start_hz, stop_hz, sweep_time):
    out = ["\033[H\033[J"]
    out.append(
        f"FM scan {start_hz/1e6:.1f}-{stop_hz/1e6:.1f} MHz   "
        f"noise floor {floor:.1f} dB (relative)   sweep {sweep_time:.1f}s"
    )
    out.append(f"{len(stations)} station(s) found      Ctrl+C to quit\n")
    out.append(f"{'MHz':>8}  {'dB above floor':>14}")
    for ch, level in stations:
        bar = "#" * int(min(level, 60))
        out.append(f"{ch/1e6:8.1f}  {level:14.1f}  {bar}")
    sys.stdout.write("\n".join(out) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
