from temperature_supervisor.services.controller import ControllerService, RetryPolicy
from temperature_supervisor.services.transports.base import PollSnapshot, SerialConnectionSettings


class FlakyTransport:
    def __init__(self, fail_reads: int = 0, fail_writes: int = 0, fail_connects: int = 0) -> None:
        self.fail_reads = fail_reads
        self.fail_writes = fail_writes
        self.fail_connects = fail_connects
        self.connected = False

    def connect(self, settings: SerialConnectionSettings) -> None:
        _ = settings
        if self.fail_connects > 0:
            self.fail_connects -= 1
            raise RuntimeError("connect transient")
        self.connected = True

    def disconnect(self) -> None:
        self.connected = False

    def read_snapshot(self) -> PollSnapshot:
        if self.fail_reads > 0:
            self.fail_reads -= 1
            raise RuntimeError("read transient")
        return PollSnapshot(current_temp_c=72.0, setpoint_c=75.0, output_percent=50)

    def write_setpoint(self, value_c: float) -> None:
        _ = value_c
        if self.fail_writes > 0:
            self.fail_writes -= 1
            raise RuntimeError("write transient")


SETTINGS = SerialConnectionSettings(
    port="COM3",
    baud=9600,
    parity="None",
    data_bits=8,
    stop_bits=1,
    slave_id=1,
    timeout_ms=1000,
)


def test_controller_retries_connect_and_succeeds() -> None:
    service = ControllerService(
        start_temp_c=70.0,
        start_setpoint_c=75.0,
        retry_policy=RetryPolicy(connect_retries=2, read_retries=0, write_retries=0),
    )
    service._transport = FlakyTransport(fail_connects=1)  # test seam

    service.connect(SETTINGS)

    assert service.connected is True


def test_controller_retries_poll_and_succeeds() -> None:
    service = ControllerService(
        start_temp_c=70.0,
        start_setpoint_c=75.0,
        retry_policy=RetryPolicy(connect_retries=0, read_retries=2, write_retries=0),
    )
    service._transport = FlakyTransport(fail_reads=1)  # test seam
    service._connected = True

    snapshot = service.poll_once()

    assert snapshot.current_temp_c == 72.0
    assert snapshot.setpoint_c == 75.0


def test_controller_write_fails_after_retry_budget() -> None:
    service = ControllerService(
        start_temp_c=70.0,
        start_setpoint_c=75.0,
        retry_policy=RetryPolicy(connect_retries=0, read_retries=0, write_retries=1),
    )
    service._transport = FlakyTransport(fail_writes=2)  # test seam
    service._connected = True

    try:
        service.apply_setpoint(74.0)
        assert False, "Expected RuntimeError after retries are exhausted"
    except RuntimeError as exc:
        assert "write_setpoint failed" in str(exc)


def test_controller_requires_connected_for_poll() -> None:
    service = ControllerService(start_temp_c=70.0, start_setpoint_c=75.0)

    try:
        service.poll_once()
        assert False, "Expected RuntimeError when polling while disconnected"
    except RuntimeError as exc:
        assert "not connected" in str(exc)
