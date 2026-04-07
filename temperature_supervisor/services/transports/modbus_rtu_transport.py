"""Real Modbus RTU transport backend.

This backend uses pymodbus when available. Import is intentionally deferred to
runtime so the project can still run in fake mode without pymodbus installed.
"""

import importlib
from typing import Any

from temperature_supervisor.services.transports.base import (
    BaseTransport,
    PollSnapshot,
    SerialConnectionSettings,
)


class ModbusRTUTransport(BaseTransport):
    """Transport implementation for Modbus RTU devices."""

    def __init__(
        self,
        temperature_register: int = 0,
        setpoint_register: int = 1,
        output_register: int = 2,
        temp_scale: float = 10.0,
    ) -> None:
        self._temperature_register = temperature_register
        self._setpoint_register = setpoint_register
        self._output_register = output_register
        self._temp_scale = temp_scale

        self._client: Any = None
        self._settings: SerialConnectionSettings | None = None

    def connect(self, settings: SerialConnectionSettings) -> None:
        try:
            pymodbus_client = importlib.import_module("pymodbus.client")
            ModbusSerialClient = getattr(pymodbus_client, "ModbusSerialClient")
        except ImportError as exc:
            raise RuntimeError(
                "pymodbus is not installed. Install it or use Fake backend mode."
            ) from exc

        parity_map = {
            "None": "N",
            "Even": "E",
            "Odd": "O",
        }
        parity = parity_map.get(settings.parity, "N")

        self._client = ModbusSerialClient(
            method="rtu",
            port=settings.port,
            baudrate=settings.baud,
            parity=parity,
            bytesize=settings.data_bits,
            stopbits=settings.stop_bits,
            timeout=settings.timeout_ms / 1000.0,
        )

        if not self._client.connect():
            self._client = None
            raise RuntimeError(
                f"Unable to open RTU connection on port={settings.port}, baud={settings.baud}"
            )

        self._settings = settings

    def disconnect(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = None
        self._settings = None

    def read_snapshot(self) -> PollSnapshot:
        self._ensure_connected()
        assert self._client is not None
        assert self._settings is not None

        # Read three consecutive holding registers:
        # [temperature*10, setpoint*10, output_percent]
        response = self._client.read_holding_registers(
            address=self._temperature_register,
            count=3,
            slave=self._settings.slave_id,
        )

        if response.isError():
            raise RuntimeError(f"Modbus read failed: {response}")

        registers = response.registers
        current_temp_c = registers[0] / self._temp_scale
        setpoint_c = registers[1] / self._temp_scale
        output_percent = int(registers[2])

        return PollSnapshot(
            current_temp_c=current_temp_c,
            setpoint_c=setpoint_c,
            output_percent=output_percent,
        )

    def write_setpoint(self, value_c: float) -> None:
        self._ensure_connected()
        assert self._client is not None
        assert self._settings is not None

        raw_value = int(round(value_c * self._temp_scale))
        response = self._client.write_register(
            address=self._setpoint_register,
            value=raw_value,
            slave=self._settings.slave_id,
        )

        if response.isError():
            raise RuntimeError(f"Modbus write failed: {response}")

    def _ensure_connected(self) -> None:
        if self._client is None or self._settings is None:
            raise RuntimeError("RTU transport is not connected")
