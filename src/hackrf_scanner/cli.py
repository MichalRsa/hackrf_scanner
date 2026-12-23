import argparse
import math
import sys
import time
import numpy as np

from hackrf_scanner.sdr.analyzer import Analyzer
from hackrf_scanner.detection.detector import detect
from hackrf_scanner.sdr.sweep import sweep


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
    analyzer = Analyzer(
        10_000_000,
        8192,
        a.rf_gain,
        a.if_gain,
        a.bb_gain,
    )

    analyzer.start()

    try:
        while True:
            t0 = time.time()

            freqs, db = sweep(analyzer, start_hz, stop_hz)

            stations, floor = detect(
                freqs,
                db,
                start_hz,
                stop_hz,
                a.threshold,
            )

            show(
                stations,
                floor,
                start_hz,
                stop_hz,
                time.time() - t0,
            )

            time.sleep(a.interval)

    except KeyboardInterrupt:
        pass

    finally:
        analyzer.stop()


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
