import argparse
import sys
import time

from hackrf_scanner.scanner import Scanner


def main():
    ap = argparse.ArgumentParser()

    ap.add_argument("start_mhz", type=float)
    ap.add_argument("stop_mhz", type=float)

    ap.add_argument(
        "--threshold",
        type=float,
        default=10.0,
    )

    ap.add_argument(
        "--interval",
        type=float,
        default=2.0,
    )

    ap.add_argument("--rf-gain", type=int, default=0, choices=[0, 14])
    ap.add_argument("--if-gain", type=int, default=24)
    ap.add_argument("--bb-gain", type=int, default=20)

    a = ap.parse_args()

    scanner = Scanner(
        start_hz=a.start_mhz * 1e6,
        stop_hz=a.stop_mhz * 1e6,
        threshold_db=a.threshold,
        rf_gain=a.rf_gain,
        if_gain=a.if_gain,
        bb_gain=a.bb_gain,
    )

    scanner.start()

    try:
        while True:
            spectrum = scanner.scan()

            show(
                spectrum.stations,
                spectrum.noise_floor,
                a.start_mhz * 1e6,
                a.stop_mhz * 1e6,
                spectrum.sweep_time,
            )

            time.sleep(a.interval)

    except KeyboardInterrupt:
        pass

    finally:
        scanner.stop()


def show(stations, floor, start_hz, stop_hz, sweep_time):
    out = ["\033[H\033[J"]
    out.append(
        f"FM scan {start_hz/1e6:.1f}-{stop_hz/1e6:.1f} MHz   "
        f"noise floor {floor:.1f} dB (relative)   sweep {sweep_time:.1f}s"
    )
    out.append(f"{len(stations)} station(s) found      Ctrl+C to quit\n")
    out.append(f"{'MHz':>8}  {'dB above floor':>14}")
    for station in stations:
        ch = station.frequency
        level = station.signal_db
        bar = "#" * int(min(level, 60))
        out.append(f"{ch/1e6:8.1f}  {level:14.1f}  {bar}")
    sys.stdout.write("\n".join(out) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
