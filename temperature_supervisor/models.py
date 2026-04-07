"""Data models for runtime state.

These dataclasses are simple containers so UI and service code can pass around
state cleanly without relying on many loose variables.
"""

from dataclasses import dataclass


@dataclass
class ConnectionState:
    """Represents current connection lifecycle status."""

    connected: bool = False
    status_text: str = "Disconnected"
    last_error: str = "-"


@dataclass
class MetricsState:
    """Runtime counters and process values shown in the UI."""

    current_temp_c: float = 72.0
    setpoint_c: float = 75.0
    output_percent: int = 0
    success_count: int = 0
    fail_count: int = 0
