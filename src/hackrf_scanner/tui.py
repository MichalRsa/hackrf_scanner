import threading
import time

from textual import work
from textual.app import App, ComposeResult
from textual.widgets import DataTable, Footer, Header, Static
from textual.worker import get_current_worker

from hackrf_scanner.detection.detector import detect
from hackrf_scanner.sdr.sweep import sweep
from hackrf_scanner.modes import MODES


class ScannerApp(App):
    TITLE = "HackRF FM scanner"
    CSS = "#status { padding: 0 1; } DataTable { height: 1fr; }"
    BINDINGS = [
        ("q", "quit", "Quit"),
        ("space", "pause", "Pause/resume"),
        ("plus", "threshold(1)", "Threshold +1"),
        ("minus", "threshold(-1)", "Threshold -1"),
        ("s", "stop_listening", "Stop audio"),
        ("right_square_bracket", "volume(0.1)", "Volume +"),
        ("left_square_bracket", "volume(-0.1)", "Volume -"),
    ]

    def __init__(
        self,
        analyzer,
        start_hz,
        stop_hz,
        threshold=10.0,
        interval=2.0,
        listener=None,
        mode=MODES["wfm"],
    ):
        super().__init__()
        self.analyzer = analyzer
        self.start_hz = start_hz
        self.stop_hz = stop_hz
        self.threshold = threshold
        self.interval = interval
        self.paused = False
        self.last = None  # (freqs, db, sweep_time)
        self._stopping = threading.Event()
        self._wake = threading.Event()
        self.listener = listener
        self.target = None  # station the user wants to hear, in Hz
        self.mode = mode
        self.heard = {}  # frequency -> (signal_db, last_seen)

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
        self._wake.set()

    @work(thread=True)
    def scan(self):
        # Only this thread touches the radio.
        worker = get_current_worker()
        playing = None
        while not worker.is_cancelled and not self._stopping.is_set():
            self._wake.clear()
            target = self.target
            try:
                if target != playing:
                    if target is None:
                        self.listener.stop()
                    else:
                        self.listener.start(target)
                    playing = target
                if playing is not None or self.paused:
                    self._wake.wait()
                    continue
                t0 = time.time()
                freqs, db = sweep(
                    self.analyzer,
                    self.start_hz,
                    self.stop_hz,
                    self.mode.settle,
                    avoid_dc=self.mode.name == "nfm",
                )
            except Exception as e:
                if not self._stopping.is_set():
                    self.call_from_thread(self.show_error, str(e))
                return
            if self._stopping.is_set():
                return
            self.call_from_thread(self.update_results, freqs, db, time.time() - t0)
            self._wake.wait(self.interval)

    def update_results(self, freqs, db, sweep_time):
        self.last = (freqs, db, sweep_time)
        stations, _ = detect(
            freqs, db, self.start_hz, self.stop_hz, self.threshold, self.mode.grid_hz
        )
        now = time.time()
        for s in stations:
            self.heard[s.frequency] = (s.signal_db, now)
        self.redraw()

    def show_error(self, message):
        self.query_one("#status", Static).update(
            f"Radio error: {message}. Check the HackRF and audio, then restart."
        )

    def redraw(self):
        if self.last is None or self.target is not None:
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
                key=str(station.frequency),
            )
        table.move_cursor(row=row)
        state = "  (paused)" if self.paused else ""
        self.query_one("#status", Static).update(
            f"{len(stations)} station(s)   threshold {self.threshold:.0f} dB   "
            f"noise floor {floor:.1f} dB   sweep {sweep_time:.1f}s{state}"
        )

    def action_pause(self):
        self.paused = not self.paused
        self._wake.set()
        self.notify("Paused" if self.paused else "Resumed")
        self.redraw()

    def action_threshold(self, step: int):
        self.threshold += step
        self.redraw()

    def on_data_table_row_selected(self, event: DataTable.RowSelected):
        if self.listener is None:
            return
        self.target = float(event.row_key.value)
        self._wake.set()
        self.query_one("#status", Static).update(
            f"Listening to {self.target / 1e6:.1f} MHz. Press s to resume scanning."
        )

    def action_stop_listening(self):
        if self.target is not None:
            self.target = None
            self._wake.set()
            self.query_one("#status", Static).update("Scanning…")

    def action_volume(self, step: float):
        if self.listener is not None:
            self.listener.set_volume(self.listener.volume + step)
            self.notify(f"Volume {self.listener.volume:.0%}")
