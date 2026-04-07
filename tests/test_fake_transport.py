from temperature_supervisor.services.transports.base import SerialConnectionSettings
from temperature_supervisor.services.transports.fake_transport import FakeTransport


def make_settings() -> SerialConnectionSettings:
    return SerialConnectionSettings(
        port="COM3",
        baud=9600,
        parity="None",
        data_bits=8,
        stop_bits=1,
        slave_id=1,
        timeout_ms=1000,
    )


def test_fake_transport_requires_connection_before_read() -> None:
    transport = FakeTransport(start_temp_c=70.0, start_setpoint_c=75.0)

    try:
        transport.read_snapshot()
        assert False, "Expected RuntimeError when reading while disconnected"
    except RuntimeError as exc:
        assert "not connected" in str(exc)


def test_fake_transport_moves_temperature_toward_setpoint() -> None:
    transport = FakeTransport(start_temp_c=70.0, start_setpoint_c=75.0)
    transport.connect(make_settings())

    first = transport.read_snapshot()
    second = transport.read_snapshot()

    assert first.current_temp_c > 70.0
    assert second.current_temp_c > first.current_temp_c
    assert 0 <= second.output_percent <= 100


def test_fake_transport_write_setpoint_changes_future_polls() -> None:
    transport = FakeTransport(start_temp_c=80.0, start_setpoint_c=75.0)
    transport.connect(make_settings())

    before = transport.read_snapshot()
    transport.write_setpoint(70.0)
    after = transport.read_snapshot()

    # After lowering setpoint, controller output demand should trend lower.
    assert after.setpoint_c == 70.0
    assert after.output_percent <= before.output_percent
