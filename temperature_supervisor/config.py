"""Application configuration for UI defaults and Modbus-related constants.

Step 1 focus:
- Keep all default values in one place.
- Avoid magic numbers inside UI/business logic.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AppDefaults:
    """UI defaults used at startup."""

    window_title: str = "Temperature Controller Supervisor"
    width: int = 1200
    height: int = 780


@dataclass(frozen=True)
class SerialDefaults:
    """Default serial settings matching common Modbus RTU setups."""

    port: str = "COM3"
    baud: int = 9600
    parity: str = "None"
    data_bits: int = 8
    stop_bits: int = 1
    slave_id: int = 1
    timeout_ms: int = 1000
    poll_interval_ms: int = 1000


@dataclass(frozen=True)
class ControlDefaults:
    """Control constraints and startup values for process variables."""

    start_temp_c: float = 72.0
    start_setpoint_c: float = 75.0
    min_setpoint_c: float = 20.0
    max_setpoint_c: float = 90.0
