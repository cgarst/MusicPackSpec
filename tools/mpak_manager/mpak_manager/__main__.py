"""Entry point for MPAK Manager."""

from __future__ import annotations

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from . import APP_NAME
from .main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    initial = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    win = MainWindow(initial_path=initial)
    win.show()
    # Let Ctrl+C in the terminal quit: Python only runs signal handlers when
    # the interpreter gets control, so wake it up regularly while Qt runs.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    wake = QTimer()
    wake.start(200)
    wake.timeout.connect(lambda: None)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
