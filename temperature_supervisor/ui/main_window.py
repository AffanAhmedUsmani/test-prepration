"""Main application window.

Design goal for Step 1:
- Keep UI construction in one module.
- Keep runtime state in dataclasses.
- Keep process behavior in a backend service (simulator for now).
"""

from collections import deque
from datetime import datetime
import importlib
import logging
import time

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSpinBox,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from temperature_supervisor.config import AppDefaults, ControlDefaults, SerialDefaults
from temperature_supervisor.models import ConnectionState, MetricsState
from temperature_supervisor.services.controller import BackendMode, ControllerService
from temperature_supervisor.services.transports.base import SerialConnectionSettings


class MainWindow(QMainWindow):
    """Supervisor UI for RTU control and telemetry."""

    def __init__(self, logger: logging.Logger) -> None:
        super().__init__()

        self.logger = logger
        self.app_defaults = AppDefaults()
        self.serial_defaults = SerialDefaults()
        self.control_defaults = ControlDefaults()

        self.connection_state = ConnectionState()
        self.metrics_state = MetricsState(
            current_temp_c=self.control_defaults.start_temp_c,
            setpoint_c=self.control_defaults.start_setpoint_c,
        )

        self.controller_service = ControllerService(
            start_temp_c=self.control_defaults.start_temp_c,
            start_setpoint_c=self.control_defaults.start_setpoint_c,
        )

        self.setWindowTitle(self.app_defaults.window_title)
        self.resize(self.app_defaults.width, self.app_defaults.height)

        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(self.serial_defaults.poll_interval_ms)
        self.poll_timer.timeout.connect(self._poll_backend)

        self._plot_start_time = time.monotonic()
        self._plot_paused = False
        self._plot_time_s: deque[float] = deque(maxlen=5000)
        self._plot_temp_c: deque[float] = deque(maxlen=5000)
        self._plot_setpoint_c: deque[float] = deque(maxlen=5000)

        self._build_ui()
        self._set_status("Disconnected", "#6B7280")
        self._log_event("INFO", "APP_START", "UI initialized")

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        root.addWidget(self._build_connection_panel())

        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        top_row.addWidget(self._build_live_values_panel(), 3)
        top_row.addWidget(self._build_control_panel(), 2)
        root.addLayout(top_row)

        root.addWidget(self._build_trend_panel(), 3)
        root.addWidget(self._build_event_log_panel(), 2)

        self.setStatusBar(QStatusBar(self))
        self.statusBar().showMessage("Ready")

    def _build_connection_panel(self) -> QGroupBox:
        box = QGroupBox("Connection")
        layout = QGridLayout(box)

        self.cmb_port = QComboBox()
        self.cmb_port.addItems(["COM1", "COM2", "COM3", "COM4"])
        self.cmb_port.setCurrentText(self.serial_defaults.port)

        self.cmb_baud = QComboBox()
        self.cmb_baud.addItems(["9600", "19200", "38400", "57600", "115200"])
        self.cmb_baud.setCurrentText(str(self.serial_defaults.baud))

        self.cmb_parity = QComboBox()
        self.cmb_parity.addItems(["None", "Even", "Odd"])
        self.cmb_parity.setCurrentText(self.serial_defaults.parity)

        self.cmb_data_bits = QComboBox()
        self.cmb_data_bits.addItems(["7", "8"])
        self.cmb_data_bits.setCurrentText(str(self.serial_defaults.data_bits))

        self.cmb_stop_bits = QComboBox()
        self.cmb_stop_bits.addItems(["1", "2"])
        self.cmb_stop_bits.setCurrentText(str(self.serial_defaults.stop_bits))

        self.spin_slave_id = QSpinBox()
        self.spin_slave_id.setRange(1, 247)
        self.spin_slave_id.setValue(self.serial_defaults.slave_id)

        self.spin_timeout = QSpinBox()
        self.spin_timeout.setRange(100, 5000)
        self.spin_timeout.setSingleStep(100)
        self.spin_timeout.setValue(self.serial_defaults.timeout_ms)
        self.spin_timeout.setSuffix(" ms")

        self.spin_poll_interval = QSpinBox()
        self.spin_poll_interval.setRange(200, 5000)
        self.spin_poll_interval.setSingleStep(100)
        self.spin_poll_interval.setValue(self.serial_defaults.poll_interval_ms)
        self.spin_poll_interval.setSuffix(" ms")

        self.cmb_backend_mode = QComboBox()
        self.cmb_backend_mode.addItems([BackendMode.FAKE, BackendMode.MODBUS_RTU])
        self.cmb_backend_mode.setCurrentText(BackendMode.FAKE)

        self.btn_connect = QPushButton("Connect RTU")
        self.btn_disconnect = QPushButton("Disconnect")
        self.btn_disconnect.setEnabled(False)

        self.btn_connect.clicked.connect(self._connect_rtu)
        self.btn_disconnect.clicked.connect(self._disconnect_rtu)

        self.lbl_status = QLabel("Disconnected")
        self.lbl_status.setStyleSheet("font-weight: 600; padding: 4px 8px; border-radius: 4px;")

        self.lbl_last_error = QLabel("Last error: -")

        layout.addWidget(QLabel("Port"), 0, 0)
        layout.addWidget(self.cmb_port, 0, 1)
        layout.addWidget(QLabel("Baud"), 0, 2)
        layout.addWidget(self.cmb_baud, 0, 3)
        layout.addWidget(QLabel("Parity"), 0, 4)
        layout.addWidget(self.cmb_parity, 0, 5)
        layout.addWidget(QLabel("Data Bits"), 0, 6)
        layout.addWidget(self.cmb_data_bits, 0, 7)

        layout.addWidget(QLabel("Stop Bits"), 1, 0)
        layout.addWidget(self.cmb_stop_bits, 1, 1)
        layout.addWidget(QLabel("Slave ID"), 1, 2)
        layout.addWidget(self.spin_slave_id, 1, 3)
        layout.addWidget(QLabel("Timeout"), 1, 4)
        layout.addWidget(self.spin_timeout, 1, 5)
        layout.addWidget(QLabel("Poll"), 1, 6)
        layout.addWidget(self.spin_poll_interval, 1, 7)

        layout.addWidget(QLabel("Backend"), 2, 0)
        layout.addWidget(self.cmb_backend_mode, 2, 1)

        layout.addWidget(self.btn_connect, 3, 0, 1, 2)
        layout.addWidget(self.btn_disconnect, 3, 2, 1, 2)
        layout.addWidget(QLabel("Status"), 3, 4)
        layout.addWidget(self.lbl_status, 3, 5)
        layout.addWidget(self.lbl_last_error, 3, 6, 1, 2)

        return box

    def _build_live_values_panel(self) -> QGroupBox:
        box = QGroupBox("Live Process Values")
        form = QFormLayout(box)

        self.val_current_temp = QLabel("--.- C")
        self.val_current_temp.setStyleSheet("font-size: 24px; font-weight: 700;")
        self.val_device_setpoint = QLabel("--.- C")
        self.val_output = QLabel("-- %")
        self.val_mode = QLabel("Auto")
        self.val_poll = QLabel(f"{self.serial_defaults.poll_interval_ms} ms")
        self.val_last_update = QLabel("-")
        self.val_comm_health = QLabel("0 / 0")

        form.addRow("Current Temp", self.val_current_temp)
        form.addRow("Device Setpoint", self.val_device_setpoint)
        form.addRow("Output", self.val_output)
        form.addRow("Mode", self.val_mode)
        form.addRow("Poll Interval", self.val_poll)
        form.addRow("Last Update", self.val_last_update)
        form.addRow("Comm OK / Fail", self.val_comm_health)

        return box

    def _build_control_panel(self) -> QGroupBox:
        box = QGroupBox("Control")
        form = QFormLayout(box)

        self.spn_setpoint = QDoubleSpinBox()
        self.spn_setpoint.setRange(-100.0, 300.0)
        self.spn_setpoint.setDecimals(1)
        self.spn_setpoint.setValue(self.control_defaults.start_setpoint_c)
        self.spn_setpoint.setSuffix(" C")

        self.btn_apply_setpoint = QPushButton("Apply Setpoint")
        self.btn_apply_setpoint.setEnabled(False)
        self.btn_apply_setpoint.clicked.connect(self._apply_setpoint)

        self.cmb_mode = QComboBox()
        self.cmb_mode.addItems(["Auto", "Manual"])
        self.cmb_mode.currentTextChanged.connect(self._mode_changed)

        self.spn_manual_output = QSpinBox()
        self.spn_manual_output.setRange(0, 100)
        self.spn_manual_output.setSuffix(" %")
        self.spn_manual_output.setEnabled(False)

        self.spn_min_limit = QDoubleSpinBox()
        self.spn_min_limit.setRange(-100.0, 300.0)
        self.spn_min_limit.setValue(self.control_defaults.min_setpoint_c)
        self.spn_min_limit.setSuffix(" C")

        self.spn_max_limit = QDoubleSpinBox()
        self.spn_max_limit.setRange(-100.0, 300.0)
        self.spn_max_limit.setValue(self.control_defaults.max_setpoint_c)
        self.spn_max_limit.setSuffix(" C")

        form.addRow("Setpoint", self.spn_setpoint)
        form.addRow("", self.btn_apply_setpoint)
        form.addRow("Mode", self.cmb_mode)
        form.addRow("Manual Output", self.spn_manual_output)
        form.addRow("Min Limit", self.spn_min_limit)
        form.addRow("Max Limit", self.spn_max_limit)

        return box

    def _build_trend_panel(self) -> QGroupBox:
        box = QGroupBox("Trend Graph")
        layout = QVBoxLayout(box)

        pyqtgraph = importlib.import_module("pyqtgraph")

        self.plot_widget = pyqtgraph.PlotWidget()
        self.plot_widget.setMinimumHeight(220)
        self.plot_widget.setBackground("#FAFAFA")
        self.plot_widget.showGrid(x=True, y=True, alpha=0.25)
        self.plot_widget.setLabel("left", "Temperature", units="C")
        self.plot_widget.setLabel("bottom", "Time", units="s")
        self.plot_widget.addLegend()

        self.curve_temp = self.plot_widget.plot(
            [],
            [],
            pen=pyqtgraph.mkPen(color="#1D4ED8", width=2),
            name="Temperature",
        )
        self.curve_setpoint = self.plot_widget.plot(
            [],
            [],
            pen=pyqtgraph.mkPen(color="#DC2626", width=2, style=Qt.DashLine),
            name="Setpoint",
        )

        controls = QHBoxLayout()
        self.cmb_window = QComboBox()
        self.cmb_window.addItems(["1 min", "5 min", "15 min"])
        self.cmb_window.currentTextChanged.connect(self._refresh_plot)
        self.btn_clear_graph = QPushButton("Clear Graph")
        self.btn_clear_graph.clicked.connect(self._clear_plot)
        self.btn_pause_plot = QPushButton("Pause Plot")
        self.btn_pause_plot.clicked.connect(self._toggle_plot_pause)

        controls.addWidget(QLabel("Window"))
        controls.addWidget(self.cmb_window)
        controls.addStretch()
        controls.addWidget(self.btn_clear_graph)
        controls.addWidget(self.btn_pause_plot)

        layout.addWidget(self.plot_widget)
        layout.addLayout(controls)

        return box

    def _build_event_log_panel(self) -> QGroupBox:
        box = QGroupBox("Event Log")
        layout = QVBoxLayout(box)

        self.tbl_logs = QTableWidget(0, 4)
        self.tbl_logs.setHorizontalHeaderLabels(["Time", "Level", "Event", "Details"])
        self.tbl_logs.horizontalHeader().setStretchLastSection(True)
        self.tbl_logs.verticalHeader().setVisible(False)
        self.tbl_logs.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tbl_logs.setSelectionBehavior(QTableWidget.SelectRows)

        footer = QHBoxLayout()
        self.cmb_filter = QComboBox()
        self.cmb_filter.addItems(["All", "INFO", "WARN", "ERROR"])
        self.btn_export_log = QPushButton("Export Log")

        footer.addWidget(QLabel("Filter"))
        footer.addWidget(self.cmb_filter)
        footer.addStretch()
        footer.addWidget(self.btn_export_log)

        layout.addWidget(self.tbl_logs)
        layout.addLayout(footer)

        return box

    def _mode_changed(self, mode: str) -> None:
        manual = mode == "Manual"
        self.spn_manual_output.setEnabled(manual and self.connection_state.connected)
        self.val_mode.setText(mode)
        self._log_event("INFO", "MODE_CHANGE", f"mode={mode}")

    def _connect_rtu(self) -> None:
        self._set_status("Connecting", "#F59E0B")
        self.statusBar().showMessage("Connecting to Modbus RTU...")

        self.btn_connect.setEnabled(False)
        QApplication.processEvents()

        try:
            settings = self._build_connection_settings()
            self.controller_service.set_mode(self.cmb_backend_mode.currentText())
            self.controller_service.connect(settings)
        except Exception as exc:
            self.connection_state.connected = False
            self.connection_state.status_text = "Error"
            self.connection_state.last_error = str(exc)
            self.lbl_last_error.setText(f"Last error: {self.connection_state.last_error}")
            self.btn_connect.setEnabled(True)
            self._set_status("Error", "#B91C1C")
            self.statusBar().showMessage("Connection failed")
            self._log_event(
                "ERROR",
                "CONNECT_FAIL",
                str(exc),
                backend=self.cmb_backend_mode.currentText(),
                port=self.cmb_port.currentText(),
                slave_id=self.spin_slave_id.value(),
            )
            return

        self.connection_state.connected = True
        self.connection_state.status_text = "Connected"

        self.btn_disconnect.setEnabled(True)
        self.btn_apply_setpoint.setEnabled(True)
        self.spn_manual_output.setEnabled(self.cmb_mode.currentText() == "Manual")
        self._toggle_serial_fields(False)

        self.val_poll.setText(f"{self.spin_poll_interval.value()} ms")
        self.poll_timer.setInterval(self.spin_poll_interval.value())
        self.poll_timer.start()

        self._set_status("Connected", "#16A34A")
        details = (
            f"backend={self.cmb_backend_mode.currentText()}, "
            f"port={self.cmb_port.currentText()}, baud={self.cmb_baud.currentText()}, "
            f"slave={self.spin_slave_id.value()}"
        )
        self._log_event(
            "INFO",
            "CONNECT_OK",
            details,
            backend=self.cmb_backend_mode.currentText(),
            port=self.cmb_port.currentText(),
            baud=self.cmb_baud.currentText(),
            slave_id=self.spin_slave_id.value(),
        )
        self.statusBar().showMessage("Connected")

    def _disconnect_rtu(self) -> None:
        self.poll_timer.stop()

        try:
            self.controller_service.disconnect()
        except Exception as exc:
            self._log_event("WARN", "DISCONNECT_WARN", str(exc), backend=self.cmb_backend_mode.currentText())

        self.connection_state.connected = False
        self.connection_state.status_text = "Disconnected"

        self.btn_disconnect.setEnabled(False)
        self.btn_connect.setEnabled(True)
        self.btn_apply_setpoint.setEnabled(False)
        self.spn_manual_output.setEnabled(False)
        self._toggle_serial_fields(True)

        self._set_status("Disconnected", "#6B7280")
        self._log_event("INFO", "DISCONNECT", "RTU disconnected by user", backend=self.cmb_backend_mode.currentText())
        self.statusBar().showMessage("Disconnected")

    def _apply_setpoint(self) -> None:
        if not self.connection_state.connected:
            self._log_event("WARN", "SETPOINT_REJECTED", "Not connected")
            return

        candidate = self.spn_setpoint.value()
        min_limit = self.spn_min_limit.value()
        max_limit = self.spn_max_limit.value()

        if candidate < min_limit or candidate > max_limit:
            self.connection_state.last_error = "Setpoint outside limits"
            self.lbl_last_error.setText(f"Last error: {self.connection_state.last_error}")
            self._log_event(
                "ERROR",
                "SETPOINT_INVALID",
                f"value={candidate:.1f} outside [{min_limit:.1f}, {max_limit:.1f}]",
                min_limit=min_limit,
                max_limit=max_limit,
            )
            return

        try:
            self.controller_service.apply_setpoint(candidate)
        except Exception as exc:
            self.connection_state.last_error = str(exc)
            self.lbl_last_error.setText(f"Last error: {self.connection_state.last_error}")
            self._log_event("ERROR", "SETPOINT_WRITE_FAIL", str(exc), setpoint=candidate)
            return

        self.metrics_state.setpoint_c = candidate
        self.val_device_setpoint.setText(f"{candidate:.1f} C")
        self._log_event("INFO", "SETPOINT_APPLIED", f"value={candidate:.1f}", setpoint=candidate)

    def _poll_backend(self) -> None:
        if not self.connection_state.connected:
            return

        try:
            result = self.controller_service.poll_once()
        except Exception as exc:
            self.metrics_state.fail_count += 1
            self.val_comm_health.setText(
                f"{self.metrics_state.success_count} / {self.metrics_state.fail_count}"
            )
            self.connection_state.last_error = str(exc)
            self.lbl_last_error.setText(f"Last error: {self.connection_state.last_error}")
            self._log_event("ERROR", "POLL_FAIL", str(exc), backend=self.cmb_backend_mode.currentText())
            return

        self.metrics_state.current_temp_c = result.current_temp_c
        self.metrics_state.setpoint_c = result.setpoint_c
        self.metrics_state.output_percent = result.output_percent
        self.metrics_state.success_count += 1

        self.val_current_temp.setText(f"{self.metrics_state.current_temp_c:.1f} C")
        self.val_device_setpoint.setText(f"{self.metrics_state.setpoint_c:.1f} C")
        self.val_output.setText(f"{self.metrics_state.output_percent} %")
        self.val_last_update.setText(datetime.now().strftime("%H:%M:%S"))
        self.val_comm_health.setText(
            f"{self.metrics_state.success_count} / {self.metrics_state.fail_count}"
        )

        self._log_event(
            "INFO",
            "POLL_OK",
            f"temp={self.metrics_state.current_temp_c:.1f}, out={self.metrics_state.output_percent}",
            temp=self.metrics_state.current_temp_c,
            output=self.metrics_state.output_percent,
        )

        if not self._plot_paused:
            self._append_plot_point(
                temp_c=self.metrics_state.current_temp_c,
                setpoint_c=self.metrics_state.setpoint_c,
            )

    def _toggle_serial_fields(self, enabled: bool) -> None:
        widgets = [
            self.cmb_port,
            self.cmb_baud,
            self.cmb_parity,
            self.cmb_data_bits,
            self.cmb_stop_bits,
            self.spin_slave_id,
            self.spin_timeout,
            self.spin_poll_interval,
            self.cmb_backend_mode,
        ]
        for widget in widgets:
            widget.setEnabled(enabled)

    def _build_connection_settings(self) -> SerialConnectionSettings:
        return SerialConnectionSettings(
            port=self.cmb_port.currentText(),
            baud=int(self.cmb_baud.currentText()),
            parity=self.cmb_parity.currentText(),
            data_bits=int(self.cmb_data_bits.currentText()),
            stop_bits=int(self.cmb_stop_bits.currentText()),
            slave_id=int(self.spin_slave_id.value()),
            timeout_ms=int(self.spin_timeout.value()),
        )

    def _window_seconds(self) -> int:
        mapping = {
            "1 min": 60,
            "5 min": 300,
            "15 min": 900,
        }
        return mapping.get(self.cmb_window.currentText(), 60)

    def _append_plot_point(self, temp_c: float, setpoint_c: float) -> None:
        elapsed = time.monotonic() - self._plot_start_time
        self._plot_time_s.append(elapsed)
        self._plot_temp_c.append(temp_c)
        self._plot_setpoint_c.append(setpoint_c)
        self._refresh_plot()

    def _refresh_plot(self) -> None:
        if not self._plot_time_s:
            self.curve_temp.setData([], [])
            self.curve_setpoint.setData([], [])
            return

        now_s = self._plot_time_s[-1]
        window_s = self._window_seconds()
        min_x = max(0.0, now_s - window_s)

        x_values = list(self._plot_time_s)
        temp_values = list(self._plot_temp_c)
        sp_values = list(self._plot_setpoint_c)

        start_index = 0
        for idx, x in enumerate(x_values):
            if x >= min_x:
                start_index = idx
                break

        x_segment = [x - min_x for x in x_values[start_index:]]
        temp_segment = temp_values[start_index:]
        sp_segment = sp_values[start_index:]

        self.curve_temp.setData(x_segment, temp_segment)
        self.curve_setpoint.setData(x_segment, sp_segment)
        self.plot_widget.setXRange(0, window_s, padding=0.02)

    def _clear_plot(self) -> None:
        self._plot_time_s.clear()
        self._plot_temp_c.clear()
        self._plot_setpoint_c.clear()
        self._plot_start_time = time.monotonic()
        self._refresh_plot()
        self._log_event("INFO", "PLOT_CLEARED", "Trend plot data cleared")

    def _toggle_plot_pause(self) -> None:
        self._plot_paused = not self._plot_paused
        self.btn_pause_plot.setText("Resume Plot" if self._plot_paused else "Pause Plot")
        state_text = "paused" if self._plot_paused else "resumed"
        self._log_event("INFO", "PLOT_STATE", f"Plot {state_text}")

    def _set_status(self, text: str, color: str) -> None:
        self.lbl_status.setText(text)
        self.lbl_status.setStyleSheet(
            f"font-weight: 600; color: white; background-color: {color}; "
            "padding: 4px 8px; border-radius: 4px;"
        )

    def _log_event(self, level: str, event: str, details: str, **context: object) -> None:
        level_map = {
            "INFO": logging.INFO,
            "WARN": logging.WARNING,
            "ERROR": logging.ERROR,
        }
        self.logger.log(
            level_map.get(level, logging.INFO),
            details,
            extra={"event": event, **context},
        )

        row = self.tbl_logs.rowCount()
        self.tbl_logs.insertRow(row)

        values = [datetime.now().strftime("%H:%M:%S"), level, event, details]
        for col, value in enumerate(values):
            item = QTableWidgetItem(value)
            if level == "ERROR":
                item.setForeground(QColor("#B91C1C"))
            elif level == "WARN":
                item.setForeground(QColor("#B45309"))
            self.tbl_logs.setItem(row, col, item)

        self.tbl_logs.scrollToBottom()
