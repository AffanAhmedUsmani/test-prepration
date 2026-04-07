"""Simulation-only process backend used before real Modbus integration.

Why this exists:
- Step 1 creates a dedicated backend boundary.
- Step 2 can replace this with real RTU transport while UI remains mostly unchanged.
"""

from dataclasses import dataclass


@dataclass
class PollResult:
    """One polling snapshot consumed by the UI."""

    current_temp_c: float
    setpoint_c: float
    output_percent: int


class SimulatedController:
    """Small deterministic simulator for temperature behavior.

    This class mimics what a controller polling loop might provide and keeps
    state transitions explicit so they are easy to test.
    """

    def __init__(self, start_temp_c: float, start_setpoint_c: float) -> None:
        self._current_temp_c = start_temp_c
        self._setpoint_c = start_setpoint_c

    @property
    def setpoint_c(self) -> float:
        return self._setpoint_c

    def apply_setpoint(self, value_c: float) -> None:
        self._setpoint_c = value_c

    def poll_once(self) -> PollResult:
        drift = -0.3 if self._current_temp_c > self._setpoint_c else 0.3
        self._current_temp_c += drift

        output = int(50 + (self._setpoint_c - self._current_temp_c) * 3)
        output = max(0, min(100, output))

        return PollResult(
            current_temp_c=self._current_temp_c,
            setpoint_c=self._setpoint_c,
            output_percent=output,
        )
