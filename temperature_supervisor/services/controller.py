"""Controller service that hides transport selection from the UI."""

from dataclasses import dataclass
from typing import Callable, TypeVar

from temperature_supervisor.services.transports.base import (
    BaseTransport,
    PollSnapshot,
    SerialConnectionSettings,
)
from temperature_supervisor.services.transports.fake_transport import FakeTransport
from temperature_supervisor.services.transports.modbus_rtu_transport import ModbusRTUTransport

T = TypeVar("T")


@dataclass(frozen=True)
class BackendMode:
    """Supported backend modes exposed to UI."""

    FAKE: str = "Fake"
    MODBUS_RTU: str = "Modbus RTU"


@dataclass(frozen=True)
class RetryPolicy:
    """Retry settings for communication operations."""

    connect_retries: int = 1
    read_retries: int = 2
    write_retries: int = 1


class ControllerService:
    """Coordinates selected transport and provides a stable API to UI."""

    def __init__(
        self,
        start_temp_c: float,
        start_setpoint_c: float,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        self._start_temp_c = start_temp_c
        self._start_setpoint_c = start_setpoint_c

        self._mode = BackendMode.FAKE
        self._transport: BaseTransport = FakeTransport(
            start_temp_c=self._start_temp_c,
            start_setpoint_c=self._start_setpoint_c,
        )
        self._connected = False
        self._retry_policy = retry_policy or RetryPolicy()

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def connected(self) -> bool:
        return self._connected

    def set_mode(self, mode: str) -> None:
        if self._connected:
            raise RuntimeError("Cannot change backend mode while connected")

        if mode == BackendMode.FAKE:
            self._transport = FakeTransport(
                start_temp_c=self._start_temp_c,
                start_setpoint_c=self._start_setpoint_c,
            )
            self._mode = BackendMode.FAKE
            return

        if mode == BackendMode.MODBUS_RTU:
            self._transport = ModbusRTUTransport()
            self._mode = BackendMode.MODBUS_RTU
            return

        raise ValueError(f"Unsupported backend mode: {mode}")

    def connect(self, settings: SerialConnectionSettings) -> None:
        self._run_with_retry(
            operation_name="connect",
            retries=self._retry_policy.connect_retries,
            operation=lambda: self._transport.connect(settings),
        )
        self._connected = True

    def disconnect(self) -> None:
        self._transport.disconnect()
        self._connected = False

    def poll_once(self) -> PollSnapshot:
        self._require_connected()
        return self._run_with_retry(
            operation_name="read_snapshot",
            retries=self._retry_policy.read_retries,
            operation=self._transport.read_snapshot,
        )

    def apply_setpoint(self, value_c: float) -> None:
        self._require_connected()
        self._run_with_retry(
            operation_name="write_setpoint",
            retries=self._retry_policy.write_retries,
            operation=lambda: self._transport.write_setpoint(value_c),
        )

    def _require_connected(self) -> None:
        if not self._connected:
            raise RuntimeError("Controller service is not connected")

    def _run_with_retry(
        self,
        operation_name: str,
        retries: int,
        operation: Callable[[], T],
    ) -> T:
        """Run operation with bounded retries and stable error message."""
        last_error: Exception | None = None
        attempts = retries + 1

        for attempt in range(1, attempts + 1):
            try:
                return operation()
            except Exception as exc:  # pragma: no cover - behavior validated by caller tests later
                last_error = exc
                if attempt == attempts:
                    break

        assert last_error is not None
        raise RuntimeError(
            f"{operation_name} failed after {attempts} attempt(s): {last_error}"
        ) from last_error
