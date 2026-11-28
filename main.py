#!/usr/bin/env python3
"""ExamPro — WAEC, NECO & UTME Practice Platform.

Entry point. Run with:
    python main.py
"""
import sys
import logging
import traceback

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtGui import QFontDatabase, QFont

from app.config import APP_NAME, LOG_PATH
from app.database.db import init_db
from app.database.seed import run_seed
from styles.theme import build_stylesheet


def _install_exception_hook(app):
    """Never show raw Python tracebacks to the user — log them and show a
    friendly dialog instead."""
    logger = logging.getLogger("exampro")

    def handle(exc_type, exc_value, exc_tb):
        logger.error("Unhandled exception:\n%s",
                      "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
        try:
            QMessageBox.critical(
                None, APP_NAME,
                "Something went wrong. The issue has been logged.\n\n"
                f"Details were written to:\n{LOG_PATH}"
            )
        except Exception:
            pass

    sys.excepthook = handle


def main():
    init_db()
    run_seed()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)

    # Force the Fusion style app-wide. On native platform styles (notably
    # Windows' default "windowsvista" style — the target platform for this
    # app), QPushButton text color from a stylesheet is only reliably
    # repainted once a pseudo-state like :hover or :checked forces a full
    # QSS-driven redraw; the base/unhovered state can silently fall back to
    # native chrome and ignore the stylesheet's `color:` rule entirely.
    # That produces exactly the "invisible until hover" symptom seen in the
    # sidebar. Fusion is a full Qt-drawn style that honors QSS consistently
    # in every state, on every platform, so this fixes the whole class of
    # bug rather than just the one reported spot.
    app.setStyle("Fusion")

    _install_exception_hook(app)

    default_font = QFont("Segoe UI", 10)
    app.setFont(default_font)
    app.setStyleSheet(build_stylesheet("light"))

    from app.ui.main_window import MainWindow
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
