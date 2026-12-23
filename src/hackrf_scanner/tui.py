import threading
import time

from textual import work
from textual.app import App, ComposeResult
from textual.widgets import DataTable, Footer, Header, Static
from textual.worker import get_current_worker

from hackrf_scanner.detection.detector import detect
from hackrf_scanner.sdr.sweep import sweep


class ScannerApp(App):
    TITLE = "HackRF FM scanner"
    CSS = "#status { padding: 0 1; } DataTable { height: 1fr; }"
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("space", "pause", "Pause/resume"),
        ("plus", "threshold(1)", "Threshold +1"),
        ("minus", "threshold(-1)", "Threshold -1"),
    ]

    def __init__(self, analyzer, start_hz, stop_hz, threshold=10.0, interval=2.0):
        super().__init__()
        self.analyzer = analyzer
        self.start_hz = start_hz
        self.stop_hz = stop_hz
        self.threshold = threshold
        self.interval = interval
        self.paused = False
        self.last = None  # (freqs, db, sweep_time)
        self._stopping = threading.Event()

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("Waiting for the first sweep…", id="status")
        yield DataTable(cursor_type="row", zebra_stripes=True)
        yield Footer()

    def on_mount(self):
        self.sub_title = f"{self.start_hz/1e6:.1f}–{self.stop_hz/1e6:.1f} MHz"
        self.query_one(DataTable).add_columns("MHz", "dB above floor", "Signal")
        self.scan()

    def on_unmount(self):
        self._stopping.set()

    @work(thread=True)
    def scan(self):
        worker = get_current_worker()
        while not worker.is_cancelled and not self._stopping.is_set():
            if self.paused:
                self._stopping.wait(0.2)
                continue
            t0 = time.time()
            try:
                freqs, db = sweep(self.analyzer, self.start_hz, self.stop_hz)
            except Exception as e:
                if not self._stopping.is_set():
                    self.call_from_thread(self.show_error, str(e))
                return
            if self._stopping.is_set():
                return
            self.call_from_thread(self.update_results, freqs, db, time.time() - t0)
            self._stopping.wait(self.interval)

    def update_results(self, freqs, db, sweep_time):
        self.last = (freqs, db, sweep_time)
        self.redraw()

    def show_error(self, message):
        self.query_one("#status", Static).update(
            f"Sweep failed: {message}. Check the HackRF, then restart."
        )

    def redraw(self):
        if self.last is None:
            return
        freqs, db, sweep_time = self.last
        stations, floor = detect(freqs, db, self.start_hz, self.stop_hz, self.threshold)
        table = self.query_one(DataTable)
        row = table.cursor_row
        table.clear()
        for station in stations:
            table.add_row(
                f"{station.frequency / 1e6:.1f}",
                f"{station.signal_db:.1f}",
                "█" * int(min(station.signal_db, 60)),
            )
        table.move_cursor(row=row)
        state = "  (paused)" if self.paused else ""
        self.query_one("#status", Static).update(
            f"{len(stations)} station(s)   threshold {self.threshold:.0f} dB   "
            f"noise floor {floor:.1f} dB   sweep {sweep_time:.1f}s{state}"
        )

    def action_pause(self):
        self.paused = not self.paused
        self.notify("Paused" if self.paused else "Resumed")
        self.redraw()

    def action_threshold(self, step: int):
        self.threshold += step
        self.redraw()
