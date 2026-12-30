from dataclasses import dataclass


@dataclass(frozen=True)
class Mode:
    name: str
    grid_hz: float  # channel spacing
    settle: float  # wait after retune, seconds
    interval: float  # pause between sweeps, seconds
    hold: float  # keep a silent channel listed, seconds


MODES = {
    "wfm": Mode("wfm", 100_000, 0.4, 2.0, 0),
    "nfm": Mode("nfm", 12_500, 0.1, 0.0, 60),
}
