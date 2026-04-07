# Step 5 Test Flow (With and Without RTU)

This file is your quick rehearsal sheet for the onsite session.

## 1) Fast Local Validation (No Hardware)

```bash
c:/Users/DELL/Documents/test prepration/.venv/Scripts/python.exe -m pytest -q
```

Expected: all tests pass using Fake transport and test seams.

## 2) Manual UI Validation (No Hardware)

```bash
c:/Users/DELL/Documents/test prepration/.venv/Scripts/python.exe main.py
```

Then in UI:
- Select Backend = Fake
- Click Connect RTU
- Confirm live values update
- Confirm trend plot updates
- Change setpoint and apply
- Pause/Resume/Clear plot

## 3) Manual UI Validation (With Hardware)

Then in UI:
- Select Backend = Modbus RTU
- Set real serial settings (port/baud/parity/slave)
- Click Connect RTU
- Confirm values update from real device
- Write setpoint and verify readback trend response

## Flow Diagram

```mermaid
flowchart TD
    A[Start App] --> B{Backend Mode?}
    B -->|Fake| C[Connect Fake Transport]
    B -->|Modbus RTU| D[Connect RTU Transport]

    C --> E[Polling Loop]
    D --> F{RTU Connected?}
    F -->|Yes| E
    F -->|No| G[Log CONNECT_FAIL]\n[Show Error State]

    E --> H[Read Snapshot]
    H --> I{Read Success?}
    I -->|Yes| J[Update Labels + Plot]\n[Log POLL_OK]
    I -->|No| K[Retry per policy]
    K --> L{Retries Left?}
    L -->|Yes| H
    L -->|No| M[Log POLL_FAIL]\n[Increment fail counter]

    J --> N{Apply Setpoint?}
    N -->|No| E
    N -->|Yes| O[Validate Limits]
    O --> P{Valid?}
    P -->|No| Q[Log SETPOINT_INVALID]\n[Show Last Error]
    P -->|Yes| R[Write Setpoint]
    R --> S{Write Success?}
    S -->|Yes| T[Log SETPOINT_APPLIED]
    S -->|No| U[Retry per policy then fail]\n[Log SETPOINT_WRITE_FAIL]

    T --> E
    Q --> E
    U --> E
    M --> E
```

## Rebuild Tomorrow In 5 Commands

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
.venv/Scripts/python main.py
```

(Adjust path separators in PowerShell if needed.)
