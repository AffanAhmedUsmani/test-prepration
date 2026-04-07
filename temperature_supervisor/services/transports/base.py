"""Abstract transport contract used by the controller service.

The UI talks to one service; the service talks to one transport implementation.
This keeps UI code identical regardless of real hardware or fake backend mode.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SerialConnectionSettings:
    """Serial settings required to connect over RTU transport."""

    port: str
    baud: int
    parity: str
    data_bits: int
    stop_bits: int
    slave_id: int
    timeout_ms: int


@dataclass(frozen=True)
class PollSnapshot:
    """Normalized process values returned by transports."""

    current_temp_c: float
    setpoint_c: float
    output_percent: int


class BaseTransport(ABC):
    """Common behavior all transport backends must implement."""

    @abstractmethod
    def connect(self, settings: SerialConnectionSettings) -> None:
        """Open communication channel with target controller."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close communication channel and release resources."""

    @abstractmethod
    def read_snapshot(self) -> PollSnapshot:
        """Read values required for one UI polling cycle."""

    @abstractmethod
    def write_setpoint(self, value_c: float) -> None:
        """Write desired setpoint to the controller."""
