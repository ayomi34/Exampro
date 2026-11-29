"""Qt bridge for the Qt-free offline sync manager.

All HTTP and SQLite queue work runs in this worker object's QThread.  The
main window only starts/stops it and receives small status dictionaries, so
an unavailable network can never freeze a question screen or the dashboard.
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal, Slot

from app.services.supabase_client import SupabaseError
from app.services.sync_service import SyncManager

logger = logging.getLogger("exampro.sync.worker")


class SyncWorker(QObject):
    status_changed = Signal(str, object)
    finished = Signal()

    def __init__(self, user_id: int, email: str = "", password: str = "",
                 create_account: bool = False, interval_ms: int = 30_000,
                 parent=None):
        super().__init__(parent)
        self.user_id = int(user_id)
        self.email = email or ""
        self.password = password or ""
        self.create_account = bool(create_account)
        self.interval_ms = max(5_000, int(interval_ms))
        self.manager = SyncManager(self.user_id)
        self.timer: QTimer | None = None
        self.busy = False
        self.stopping = False
        self.awaiting_confirmation = False

    @Slot()
    def start(self):
        self.timer = QTimer(self)
        self.timer.setInterval(self.interval_ms)
        self.timer.timeout.connect(self.sync_now)
        if self.email and self.password:
            self._authenticate()
        if not self.awaiting_confirmation:
            self.sync_now()
        self.timer.start()

    @Slot(str, str, bool)
    def set_credentials(self, email: str, password: str, create_account: bool = False):
        """Receive ephemeral credentials through a queued Qt signal.

        The password is cleared as soon as the one network call finishes and
        is never handed to a serializer or written to persistent storage.
        """
        self.email = email or ""
        self.password = password or ""
        self.create_account = bool(create_account)
        self._authenticate()
        self.sync_now()

    def _authenticate(self):
        if not self.password:
            return
        self.awaiting_confirmation = False
        try:
            result = self.manager.authenticate(
                self.email, self.password, create=self.create_account)
            self.awaiting_confirmation = result == "confirmation_required"
            self.status_changed.emit(result, {"status": result})
        except SupabaseError as error:
            # A local account remains fully usable; the next timer tick will
            # retry from a stored refresh token or after the next login.
            self.status_changed.emit("auth_failed", {"status": "auth_failed",
                                                      "error": str(error)})
        finally:
            self.password = ""
            self.create_account = False

    @Slot()
    def sync_now(self):
        if self.busy or self.stopping:
            return
        if self.awaiting_confirmation:
            self.status_changed.emit(
                "confirmation_required",
                {"status": "confirmation_required",
                 "error": "Confirm your email, then sign in to enable cloud sync."},
            )
            return
        self.busy = True
        self.status_changed.emit("syncing", {"status": "syncing"})
        try:
            result = self.manager.sync_once()
            self.status_changed.emit(result.get("status", "error"), result)
        except Exception as error:  # defensive: keep the timer alive
            logger.exception("Unhandled background sync error")
            self.status_changed.emit("error", {"status": "error", "error": str(error)})
        finally:
            self.busy = False

    @Slot()
    def stop(self):
        self.stopping = True
        if self.timer:
            self.timer.stop()
        self.finished.emit()


class SyncController(QObject):
    """Owns one background sync thread for the currently logged-in user."""

    status_changed = Signal(str, object)
    credentials_requested = Signal(str, str, bool)
    trigger_requested = Signal()
    stop_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.thread: QThread | None = None
        self.worker: SyncWorker | None = None
        self.user_id: int | None = None

    def start(self, user_id: int, email: str = "", password: str = "",
              create_account: bool = False):
        user_id = int(user_id)
        if self.thread and self.thread.isRunning() and self.user_id == user_id:
            if email and password:
                self.credentials_requested.emit(email, password, create_account)
            else:
                self.trigger_requested.emit()
            return
        self.stop()
        self.user_id = user_id
        self.worker = SyncWorker(user_id, email, password, create_account)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.start)
        self.credentials_requested.connect(
            self.worker.set_credentials, Qt.QueuedConnection)
        self.trigger_requested.connect(self.worker.sync_now, Qt.QueuedConnection)
        self.stop_requested.connect(self.worker.stop, Qt.QueuedConnection)
        self.worker.status_changed.connect(self.status_changed.emit)
        self.worker.finished.connect(self.thread.quit)
        self.thread.finished.connect(self._thread_finished)
        self.thread.start()

    def _thread_finished(self):
        # The next start creates fresh objects.  Do not delete the worker from
        # inside its own thread while a status signal is being delivered.
        if self.worker:
            self.worker.deleteLater()
        if self.thread:
            self.thread.deleteLater()
        self.worker = None
        self.thread = None
        self.user_id = None

    def trigger(self):
        if self.thread and self.thread.isRunning():
            self.trigger_requested.emit()

    def stop(self):
        if not self.thread:
            self.worker = None
            self.user_id = None
            return
        if self.worker:
            # Stop through a queued signal so QTimer is touched in its own
            # thread rather than from the UI thread.
            self.stop_requested.emit()
        self.thread.wait(2_000)
        if self.thread.isRunning():
            # Closing the desktop should not leave an orphaned worker.  The
            # HTTP client has a short timeout, so this is only a final safety
            # net for an unusual Qt shutdown race.
            self.thread.terminate()
            self.thread.wait(1_000)
        self.worker = None
        self.thread = None
        self.user_id = None
