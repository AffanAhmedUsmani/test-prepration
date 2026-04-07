# Temperature Supervisor

Small supervisory Python application for temperature controller communication over Modbus RTU, with a PyQt GUI, real-time trend plotting, structured logging, and pytest coverage.

## Features

- GUI for connection, live values, controls, trend, and event logs
- Backend mode switch:
    - Fake mode for no-hardware development
    - Modbus RTU mode for real device integration
- Background polling with retry policy
- Structured logs to console and JSONL file
- Real-time temperature and setpoint plotting
- Automated tests for core transport and service behavior

## Project Structure

- main.py: main application entrypoint
- app.py: compatibility launcher that delegates to main.py
- requirements.txt: dependencies
- pytest.ini: pytest configuration
- temperature_supervisor/config.py: startup defaults and limits
- temperature_supervisor/models.py: runtime state models
- temperature_supervisor/logging_setup.py: console + JSONL logging
- temperature_supervisor/services/controller.py: service layer and retry policy
- temperature_supervisor/services/transports/base.py: transport interface
- temperature_supervisor/services/transports/fake_transport.py: fake backend
- temperature_supervisor/services/transports/modbus_rtu_transport.py: real RTU backend
- temperature_supervisor/ui/main_window.py: PyQt main window
- tests/: pytest suite

## Requirements

- Python 3.11+
- Windows recommended for COM port usage in RTU mode

## Setup

From project root:

```powershell
python -m venv .venv
.venv/Scripts/python -m pip install --upgrade pip
.venv/Scripts/python -m pip install -r requirements.txt
```

## Run The Application

Primary entrypoint:

```powershell
.venv/Scripts/python main.py
```

Compatibility entrypoint:

```powershell
.venv/Scripts/python app.py
```

## How To Use

### 1) Start In Fake Mode (No Hardware)

1. Launch app
2. In Connection panel set Backend to Fake
3. Click Connect RTU
4. Observe:
     - live values updating every poll interval
     - trend graph updating in real time
     - event log entries for polling and actions
5. Change setpoint and click Apply Setpoint
6. Use Pause Plot, Resume Plot, Clear Graph, and time window selector

### 2) Use Real Modbus RTU Hardware

1. Set Backend to Modbus RTU
2. Fill serial settings:
     - Port (example COM3)
     - Baud, parity, data bits, stop bits
     - Slave ID
     - Timeout and poll interval
3. Click Connect RTU
4. Verify status changes to Connected and values start updating
5. Write new setpoint and validate device behavior + trend response

## Testing

Run all tests:

```powershell
.venv/Scripts/python -m pytest -q
```

Current suite covers:

- Fake transport behavior and guard conditions
- Controller retry behavior and connected-state checks
- Modbus register read/write scaling logic via test seams

## Logging

- Console logs are human readable
- Structured JSON logs are written to:
    - logs/supervisor.jsonl

Typical events:

- APP_START
- CONNECT_OK / CONNECT_FAIL
- POLL_OK / POLL_FAIL
- SETPOINT_APPLIED / SETPOINT_WRITE_FAIL
- DISCONNECT

## Troubleshooting

### App starts but RTU does not connect

- Verify COM port is correct and not in use
- Confirm serial parameters match device settings
- Confirm Slave ID and wiring
- Increase timeout

### UI runs but no real data

- Check Backend is Modbus RTU for hardware mode
- Verify register map in modbus_rtu_transport.py matches your device

### Import or dependency errors

- Reinstall dependencies:

```powershell
.venv/Scripts/python -m pip install -r requirements.txt
```

## Notes

- Fake mode is intended for development and interview demonstrations when hardware is unavailable.
- This project is intentionally modular to support extension (threaded worker, reconnect strategy, richer plotting, export features).
