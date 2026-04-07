from temperature_supervisor.services.transports.base import SerialConnectionSettings
from temperature_supervisor.services.transports.modbus_rtu_transport import ModbusRTUTransport


class FakeReadResponse:
    def __init__(self, registers: list[int], is_error: bool = False) -> None:
        self.registers = registers
        self._is_error = is_error

    def isError(self) -> bool:
        return self._is_error


class FakeWriteResponse:
    def __init__(self, is_error: bool = False) -> None:
        self._is_error = is_error

    def isError(self) -> bool:
        return self._is_error


class FakeClient:
    def __init__(self) -> None:
        self.last_write_address = None
        self.last_write_value = None
        self.last_write_slave = None

    def read_holding_registers(self, address: int, count: int, slave: int) -> FakeReadResponse:
        _ = (address, count, slave)
        # temp=25.3C, setpoint=30.0C, output=42%
        return FakeReadResponse([253, 300, 42])

    def write_register(self, address: int, value: int, slave: int) -> FakeWriteResponse:
        self.last_write_address = address
        self.last_write_value = value
        self.last_write_slave = slave
        return FakeWriteResponse(is_error=False)

    def close(self) -> None:
        return None


SETTINGS = SerialConnectionSettings(
    port="COM3",
    baud=9600,
    parity="None",
    data_bits=8,
    stop_bits=1,
    slave_id=7,
    timeout_ms=1000,
)


def test_modbus_read_snapshot_scales_registers() -> None:
    transport = ModbusRTUTransport()
    transport._client = FakeClient()  # test seam
    transport._settings = SETTINGS

    snapshot = transport.read_snapshot()

    assert snapshot.current_temp_c == 25.3
    assert snapshot.setpoint_c == 30.0
    assert snapshot.output_percent == 42


def test_modbus_write_setpoint_scales_to_raw_register() -> None:
    client = FakeClient()
    transport = ModbusRTUTransport()
    transport._client = client  # test seam
    transport._settings = SETTINGS

    transport.write_setpoint(37.6)

    assert client.last_write_address == 1
    assert client.last_write_value == 376
    assert client.last_write_slave == 7
