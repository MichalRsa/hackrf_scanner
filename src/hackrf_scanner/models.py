from dataclasses import dataclass

import numpy as np


@dataclass
class Station:
    frequency: float
    signal_db: float


@dataclass
class Spectrum:
    frequencies: np.ndarray
    power_db: np.ndarray
    noise_floor: float
    stations: list[Station]
    sweep_time: float
