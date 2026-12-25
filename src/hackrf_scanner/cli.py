import argparse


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
    if a.stop_mhz <= a.start_mhz:
        ap.error("stop_mhz must be greater than start_mhz")

    # Imported here so --help works without GNU Radio.
    from hackrf_scanner.sdr.analyzer import Analyzer
    from hackrf_scanner.sdr.listener import Listener
    from hackrf_scanner.tui import ScannerApp

    analyzer = Analyzer(10_000_000, 8192, a.rf_gain, a.if_gain, a.bb_gain)
    analyzer.start()
    try:
        ScannerApp(
            analyzer,
            a.start_mhz * 1e6,
            a.stop_mhz * 1e6,
            a.threshold,
            a.interval,
            Listener(analyzer),
        ).run()
    finally:
        analyzer.stop()


if __name__ == "__main__":
    main()
