"""Entry point for MPAK Manager."""

from __future__ import annotations

import signal
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QTimer
from PySide6.QtWidgets import QApplication

from . import APP_NAME, APP_VERSION
from .main_window import MainWindow
from .schema_utils import SchemaRegistry


class Application(QApplication):
    """Opens files the system sends as events: macOS does not pass a double-clicked file in argv."""

    window: MainWindow | None = None
    pending: Path | None = None

    def event(self, e: QEvent) -> bool:
        if e.type() == QEvent.Type.FileOpen and e.file():
            if self.window is None:
                self.pending = Path(e.file())
            else:
                self.window.request_open(Path(e.file()))
            return True
        return super().event(e)


def smoke_test() -> int:
    """Check that a packaged build has its schemas and Qt modules. Used by the release workflow."""
    from PySide6 import QtPdf, QtPdfWidgets  # noqa: F401
    from PySide6.QtMultimedia import QMediaPlayer

    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    app.processEvents()
    SchemaRegistry()
    # False when the package lacks the media backend or a library it loads.
    if not QMediaPlayer().isAvailable():
        print("smoke test failed: audio playback is not available", file=sys.stderr)
        return 1
    print(f"{APP_NAME} {APP_VERSION}: smoke test passed")
    return 0


def main() -> int:
    if sys.argv[1:] == ["--smoke-test"]:
        return smoke_test()
    app = Application(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName("net.zathu.mpakmanager")
    initial = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    win = MainWindow(initial_path=initial)
    app.window = win
    win.show()
    if app.pending is not None:
        win.request_open(app.pending)
    # Let Ctrl+C in the terminal quit: Python only runs signal handlers when
    # the interpreter gets control, so wake it up regularly while Qt runs.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    wake = QTimer()
    wake.start(200)
    wake.timeout.connect(lambda: None)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
