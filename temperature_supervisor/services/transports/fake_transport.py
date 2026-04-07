"""Fake transport backend for development and no-hardware testing.

This simulates temperature movement toward the setpoint and provides deterministic
values for UI work and tests.
"""

from temperature_supervisor.services.transports.base import (
    BaseTransport,
    PollSnapshot,
    SerialConnectionSettings,
)


class FakeTransport(BaseTransport):
    """In-memory transport that behaves like a simple process controller."""

    def __init__(self, start_temp_c: float, start_setpoint_c: float) -> None:
        self._connected = False
        self._temp_c = start_temp_c
        self._setpoint_c = start_setpoint_c

    def connect(self, settings: SerialConnectionSettings) -> None:
        # Settings are accepted to match real transport signature.
        _ = settings
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    def read_snapshot(self) -> PollSnapshot:
        if not self._connected:
            raise RuntimeError("Fake transport is not connected")

        drift = -0.3 if self._temp_c > self._setpoint_c else 0.3
        self._temp_c += drift

        output = int(50 + (self._setpoint_c - self._temp_c) * 3)
        output = max(0, min(100, output))

        return PollSnapshot(
            current_temp_c=self._temp_c,
            setpoint_c=self._setpoint_c,
            output_percent=output,
        )

    def write_setpoint(self, value_c: float) -> None:
        if not self._connected:
            raise RuntimeError("Fake transport is not connected")
        self._setpoint_c = value_c
