"""Application entrypoint.

Run this file to start the supervisor UI.
"""

import sys

from PyQt5.QtWidgets import QApplication

from temperature_supervisor.logging_setup import configure_logging
from temperature_supervisor.ui.main_window import MainWindow


def main() -> int:
    logger = configure_logging()
    app = QApplication(sys.argv)
    window = MainWindow(logger=logger)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
