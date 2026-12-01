"""Qt bridge for the Qt-free offline sync manager.

All HTTP and SQLite queue work runs in this worker object's QThread.  The
main window only starts/stops it and receives small status dictionaries, so
an unavailable network can never freeze a question screen or the dashboard.
"""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal, Slot

from app.services.supabase_client import SupabaseError, is_transient_error
from app.services.sync_service import SyncManager

logger = logging.getLogger("exampro.sync.worker")


class SyncWorker(QObject):
    status_changed = Signal(str, object)
    finished = Signal()

    # While the last attempt failed with "network unreachable", poll faster
    # so the app notices a returning connection within seconds instead of
    # waiting out the healthy-state sync interval.
    RETRY_INTERVAL_MS = 10_000

    def __init__(self, user_id: int, email: str = "", password: str = "",
                 create_account: bool = False, interval_ms: int = 30_000,
                 parent=None):
        super().__init__(parent)
        self.user_id = int(user_id)
        self.email = email or ""
        self.password = password or ""
        self.create_account = bool(create_account)
        self.interval_ms = max(5_000, int(interval_ms))
        self.retry_interval_ms = min(self.interval_ms, self.RETRY_INTERVAL_MS)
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
        # sync_now performs the initial authentication attempt as well, so
        # an account created offline keeps its credentials in memory and is
        # linked automatically on a later tick once the network returns.
        self.sync_now()
        self.timer.start()

    @Slot(str, str, bool)
    def set_credentials(self, email: str, password: str, create_account: bool = False):
        """Receive ephemeral credentials through a queued Qt signal.

        The password lives only in this worker's memory and is never handed
        to a serializer or written to persistent storage.  It is dropped as
        soon as Supabase answers the authentication attempt — on success or
        on a definitive rejection.  While the attempt keeps failing with a
        transient network error the password is retained in memory only, so
        the next timer tick can finish creating/linking the cloud account
        automatically when the connection comes back.
        """
        if self.stopping:
            # This worker belongs to a logged-out session.  A queued call
            # must never authenticate (and link cloud identities) after the
            # user it was started for has signed out.
            return
        self.email = email or ""
        self.password = password or ""
        self.create_account = bool(create_account)
        self.awaiting_confirmation = False
        self.sync_now()

    def _drop_credentials(self):
        self.password = ""
        self.create_account = False

    def _emit_status(self, status: str, details: dict):
        self.status_changed.emit(status, details)
        if self.timer is None:
            return
        if status == "offline":
            # Network is down: poll faster so a returning connection is
            # noticed (and the account/outbox uploaded) within seconds.
            self.timer.setInterval(self.retry_interval_ms)
        else:
            self.timer.setInterval(self.interval_ms)

    def _authenticate(self):
        if not self.password:
            return
        self.awaiting_confirmation = False
        try:
            result = self.manager.authenticate(
                self.email, self.password, create=self.create_account)
        except SupabaseError as error:
            if is_transient_error(error):
                # The network is down or Supabase is temporarily unreachable.
                # Keep the credentials in memory (never persisted) so the
                # next timer tick retries automatically — this is what lets
                # an account created offline reach the cloud once the
                # connection returns, without asking the student to do
                # anything.
                self._emit_status("offline", {"status": "offline",
                                              "error": str(error)})
                return
            # A definitive answer from the server: stop retrying.  A local
            # account remains fully usable; the next login re-supplies the
            # credentials for another attempt.
            self._drop_credentials()
            self._emit_status("auth_failed", {"status": "auth_failed",
                                              "error": str(error)})
            return
        except Exception as error:  # defensive: keep the timer alive
            logger.exception("Unexpected background authentication error")
            self._drop_credentials()
            self._emit_status("auth_failed", {"status": "auth_failed",
                                              "error": str(error)})
            return
        self._drop_credentials()
        self.awaiting_confirmation = result == "confirmation_required"
        self._emit_status(result, {"status": result})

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
            if self.password:
                # Credentials are still held: the cloud identity is not
                # linked yet (account created offline, or the previous
                # attempt could not reach Supabase).  Retry the link first so
                # the registration and the queued outbox upload happen in the
                # same tick once the network is available.
                self._authenticate()
                if self.awaiting_confirmation or self.password:
                    # Either Supabase asked for email confirmation, or the
                    # network is still down (_authenticate already reported
                    # it).  sync_once could do nothing; try again next tick.
                    return
            result = self.manager.sync_once()
            self._emit_status(result.get("status", "error"), result)
        except Exception as error:  # defensive: keep the timer alive
            logger.exception("Unhandled background sync error")
            self.status_changed.emit("error", {"status": "error", "error": str(error)})
        finally:
            self.busy = False

    @Slot()
    def stop(self):
        self.stopping = True
        # Whatever happens to the timer below, no password may outlive the
        # session that was handed the credentials.
        self._drop_credentials()
        if self.timer:
            self.timer.stop()
            # Tear the timer (and this worker) down in the thread that owns
            # them: the deferred deletions flush when this thread's event
            # loop exits, so nothing is destroyed from the UI thread.
            self.timer.deleteLater()
            self.timer = None
        self.deleteLater()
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
        # (worker, thread) pairs that are winding down after logout.  Keep
        # hard references here so Python's garbage collector can never
        # destroy a still-running QThread behind our back.
        self._retired: list = []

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
        # Deliberately unparented: a winding-down thread must be able to
        # outlive this controller (e.g. after logout) without being destroyed
        # mid-run.  _thread_finished disposes of it when it exits.
        self.thread = QThread()
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.start)
        self.credentials_requested.connect(
            self.worker.set_credentials, Qt.QueuedConnection)
        self.trigger_requested.connect(self.worker.sync_now, Qt.QueuedConnection)
        self.stop_requested.connect(self.worker.stop, Qt.QueuedConnection)
        self.worker.status_changed.connect(self.status_changed.emit)
        # DirectConnection is essential: when the worker emits finished from
        # its own thread it must synchronously quit its own event loop.  A
        # queued (auto) connection would schedule thread.quit() on the UI
        # thread — which may be blocked in stop()'s wait() — and the thread
        # would never exit.
        self.worker.finished.connect(self.thread.quit, Qt.DirectConnection)
        self.thread.finished.connect(
            lambda w=self.worker, t=self.thread: self._thread_finished(w, t))
        self.thread.start()

    def _thread_finished(self, worker, thread):
        # The worker deletes itself inside its own thread (SyncWorker.stop);
        # only the QThread object — which lives in this thread — is deleted
        # here.  Dropping the captured pair matters because the controller
        # may already have started a fresh pair for the next login while
        # this thread was winding down.
        self._retired = [pair for pair in self._retired if pair[1] is not thread]
        try:
            worker.deleteLater()
        except RuntimeError:
            pass  # the worker already deleted itself in its own thread
        thread.deleteLater()

    def trigger(self):
        if self.thread and self.thread.isRunning():
            self.trigger_requested.emit()

    def stop(self, wait_ms: int = 1_500, force: bool = False):
        """Gracefully wind the worker down — never kill the thread by default.

        ``QThread.terminate()`` used to be the routine shutdown path when a
        sync was mid-upload, but killing a thread that may hold the Python
        GIL or a SQLite lock can freeze or crash the whole process — in the
        packaged Windows app this presented as "clicking Logout quits the
        app".  Instead the worker gets a stop request and a moment to leave
        its current network call; if it needs longer, it finishes on its own
        and the finished handler cleans both objects up.

        ``force=True`` (app-close only) may fall back to terminating the
        thread after the grace period, so process exit cannot leave a stray
        thread behind.  Logout never takes this path.
        """
        worker, thread = self.worker, self.thread
        self.worker = None
        self.thread = None
        self.user_id = None
        if thread:
            # Hold on to the pair until its thread exits (see _retired).
            self._retired.append((worker, thread))
            if worker:
                # Reject any queued calls aimed at the old session
                # immediately; credentials from the next login must never
                # reach it.
                worker.stopping = True
                self.stop_requested.emit()
                # Deliberately NO thread.quit() here: while the worker is
                # mid-sync its event loop has not started yet, and an early
                # quit() makes that loop exit without ever delivering this
                # stop request.  SyncWorker.stop() ends the thread via
                # finished -> thread.quit once the request actually runs.
            else:
                thread.quit()
            thread.wait(max(0, int(wait_ms)))
            if not force:
                # If the thread is still finishing a request, leave it
                # alone: it is already marked stopping (no further ticks)
                # and _thread_finished disposes of it when it exits.
                return
        if not force:
            return
        # Force is app exit only: reap everything still winding down —
        # including threads retired by an earlier logout — so no worker can
        # outlive the process (a live QThread at interpreter shutdown
        # aborts the app).
        for retired_worker, retired_thread in list(self._retired):
            if retired_thread is not thread:
                retired_thread.wait(max(0, int(wait_ms)))
            if retired_thread.isRunning():
                # Give up waiting: make sure no thread outlives the process.
                retired_thread.terminate()
                retired_thread.wait(2_000)
            self._retired = [pair for pair in self._retired
                             if pair[1] is not retired_thread]
            for obj in (retired_worker, retired_thread):
                if obj is not None:
                    try:
                        obj.deleteLater()
                    except RuntimeError:
                        pass  # already deleted in its own thread
