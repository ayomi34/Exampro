"""Regression tests for the background sync worker shutdown behaviour.

Clicking Logout used to crash/quit the packaged Windows app: stopping the
sync controller called ``QThread.terminate()`` whenever a sync was
mid-upload, and killing a thread that may hold the Python GIL or a SQLite
lock takes the whole process down.  ``stop()`` must now return promptly and
let the worker finish gracefully instead.
"""
import threading
import time
import unittest

try:
    from PySide6.QtCore import QCoreApplication, QThread
    from app.services.sync_worker import SyncController
    HAS_QT = True
except Exception:  # pragma: no cover - environments without a Qt runtime
    HAS_QT = False

import app.services.sync_service as sync_service


@unittest.skipUnless(HAS_QT, "PySide6 runtime not available")
class SyncWorkerShutdownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_stop_returns_promptly_and_never_kills_a_busy_worker(self):
        sync_started = threading.Event()
        finished_ok = threading.Event()

        def slow_sync_once(manager_self):
            sync_started.set()
            time.sleep(1.5)
            finished_ok.set()
            return {"status": "synced", "uploaded": 0, "downloaded": 0,
                    "pending": 0}

        original_sync = sync_service.SyncManager.sync_once
        original_terminate = QThread.terminate
        terminate_calls = []

        def terminate_spy(*args, **kwargs):
            terminate_calls.append(True)
            return original_terminate(*args, **kwargs)

        sync_service.SyncManager.sync_once = slow_sync_once
        QThread.terminate = terminate_spy
        try:
            controller = SyncController()
            controller.start(99)
            self.assertTrue(sync_started.wait(5.0),
                            "worker never started its first sync")
            worker = controller.worker
            thread = controller.thread

            start = time.monotonic()
            controller.stop(wait_ms=200)
            elapsed = time.monotonic() - start

            # The UI must not block on the busy worker…
            self.assertLess(elapsed, 2.0)
            # …the old session rejects any late queued calls…
            self.assertTrue(worker.stopping)
            # …and the thread completes its work instead of being killed.
            self.assertTrue(thread.wait(10_000),
                            "worker thread did not finish gracefully")
            self.assertTrue(finished_ok.is_set(),
                            "in-flight sync was killed instead of finishing")
            self.assertEqual(terminate_calls, [],
                             "QThread.terminate must never be called")
        finally:
            sync_service.SyncManager.sync_once = original_sync
            QThread.terminate = original_terminate

    def test_force_stop_reaps_a_thread_retired_by_logout(self):
        # App exit after a logout must still wind down the retired thread —
        # a live QThread at interpreter shutdown aborts the whole app.
        sync_started = threading.Event()

        def slow_sync_once(manager_self):
            sync_started.set()
            time.sleep(2.0)
            return {"status": "synced", "uploaded": 0, "downloaded": 0,
                    "pending": 0}

        original_sync = sync_service.SyncManager.sync_once
        sync_service.SyncManager.sync_once = slow_sync_once
        try:
            controller = SyncController()
            controller.start(99)
            self.assertTrue(sync_started.wait(5.0))
            thread = controller.thread

            # Logout: graceful — returns while the worker is still busy.
            controller.stop(wait_ms=100)
            self.assertTrue(thread.isRunning())

            # App exit (aboutToQuit): must reap the retired thread.
            controller.stop(wait_ms=3_000, force=True)
            self.assertFalse(thread.isRunning())
            self.assertEqual(controller._retired, [])
        finally:
            sync_service.SyncManager.sync_once = original_sync

    def test_stale_worker_ignores_credentials_after_logout(self):
        sync_started = threading.Event()

        def slow_sync_once(manager_self):
            sync_started.set()
            time.sleep(1.0)
            return {"status": "synced", "uploaded": 0, "downloaded": 0,
                    "pending": 0}

        original_sync = sync_service.SyncManager.sync_once
        sync_service.SyncManager.sync_once = slow_sync_once
        try:
            controller = SyncController()
            controller.start(99)
            self.assertTrue(sync_started.wait(5.0))
            worker = controller.worker
            thread = controller.thread
            controller.stop(wait_ms=200)

            authenticated = []
            worker.manager.authenticate = lambda *a, **k: authenticated.append(a) or "linked"

            # A queued credential delivery aimed at the old session must be
            # ignored now that the user has logged out — otherwise the next
            # login's cloud identity could be linked to the previous user.
            worker.set_credentials("next@example.com", "pw", False)
            self.assertEqual(authenticated, [])
            self.assertTrue(thread.wait(10_000))
        finally:
            sync_service.SyncManager.sync_once = original_sync


if __name__ == "__main__":
    unittest.main()
