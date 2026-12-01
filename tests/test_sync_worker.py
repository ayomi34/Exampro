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
    from PySide6.QtCore import QCoreApplication, Qt, QThread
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


@unittest.skipUnless(HAS_QT, "PySide6 runtime not available")
class SyncWorkerOfflineAccountTests(unittest.TestCase):
    """Account creation while offline must reach the cloud automatically.

    Registering with the network down leaves the local account usable but
    unlinked.  The worker must keep the ephemeral credentials in memory
    (never persisted) and retry the sign-up on later ticks, so the moment
    connectivity returns the Supabase identity is created and the queued
    activity uploads without any user action.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_offline_signup_retries_automatically_when_network_returns(self):
        attempts = []
        first_attempt = threading.Event()
        release_first = threading.Event()

        def fake_authenticate(manager_self, email, password, create=False):
            attempts.append((email, password, create))
            if len(attempts) == 1:
                first_attempt.set()
                release_first.wait(5.0)
                raise sync_service.SupabaseError(
                    "Supabase is unreachable: timed out")
            return "linked"

        def fake_sync_once(manager_self):
            return {"status": "synced", "uploaded": 1, "downloaded": 0,
                    "pending": 0}

        original_auth = sync_service.SyncManager.authenticate
        original_sync = sync_service.SyncManager.sync_once
        sync_service.SyncManager.authenticate = fake_authenticate
        sync_service.SyncManager.sync_once = fake_sync_once
        try:
            controller = SyncController()
            controller.start(99, email="student@example.com",
                             password="Local@Pass1", create_account=True)
            self.assertTrue(first_attempt.wait(5.0),
                            "the first authentication attempt never ran")
            worker = controller.worker

            # Capture status directly on the worker (it is emitted from the
            # worker thread; a queued re-emission would need the blocked UI
            # thread to spin its event loop first).
            statuses = []
            synced_status = threading.Event()

            def on_status(status, _details):
                statuses.append(status)
                if status == "synced":
                    synced_status.set()

            worker.status_changed.connect(on_status, Qt.DirectConnection)

            # The network is still down: the password must survive the failed
            # attempt in worker memory so it can be retried automatically.
            self.assertEqual(worker.password, "Local@Pass1",
                             "transient failure must retain the credentials")
            release_first.set()

            # The network comes back: the next tick re-runs the sign-up with
            # the retained credentials and syncs in the same pass.
            controller.trigger()
            self.assertTrue(synced_status.wait(5.0),
                            "no sync happened after connectivity returned")
            self.assertEqual(
                list(attempts),
                [("student@example.com", "Local@Pass1", True)] * 2,
                "the retry must reuse the retained credentials")
            self.assertEqual(worker.password, "",
                             "the password must be dropped once Supabase answers")
            self.assertIn("offline", statuses)
            self.assertIn("linked", statuses)
            self.assertIn("synced", statuses)
            self.assertLess(statuses.index("offline"), statuses.index("synced"))
            controller.stop(wait_ms=3_000, force=True)
        finally:
            sync_service.SyncManager.authenticate = original_auth
            sync_service.SyncManager.sync_once = original_sync

    def test_auth_password_is_dropped_after_a_definitive_rejection(self):
        attempts = []
        attempted = threading.Event()
        release = threading.Event()

        def fake_authenticate(manager_self, email, password, create=False):
            attempts.append(password)
            attempted.set()
            release.wait(5.0)
            raise sync_service.SupabaseError("Invalid login credentials", 400)

        def fake_sync_once(manager_self):
            return {"status": "unauthenticated", "uploaded": 0,
                    "downloaded": 0, "pending": 0}

        original_auth = sync_service.SyncManager.authenticate
        original_sync = sync_service.SyncManager.sync_once
        sync_service.SyncManager.authenticate = fake_authenticate
        sync_service.SyncManager.sync_once = fake_sync_once
        try:
            controller = SyncController()
            controller.start(99, email="student@example.com",
                             password="Local@Pass1", create_account=True)
            self.assertTrue(attempted.wait(5.0))
            worker = controller.worker
            statuses = []
            worker.status_changed.connect(
                lambda status, _d: statuses.append(status), Qt.DirectConnection)
            release.set()

            # A definitive server answer must drop the password and stop
            # retrying — only transient failures keep it alive.
            deadline = time.monotonic() + 5.0
            while worker.password and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(worker.password, "",
                             "a rejected sign-in must not retain the password")

            controller.trigger()
            deadline = time.monotonic() + 5.0
            while statuses.count("unauthenticated") < 2 and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertGreaterEqual(statuses.count("unauthenticated"), 2,
                                    "sync keeps running without credentials")
            self.assertEqual(attempts, ["Local@Pass1"],
                             "a definitive rejection must never be retried")
            controller.stop(wait_ms=3_000, force=True)
        finally:
            sync_service.SyncManager.authenticate = original_auth
            sync_service.SyncManager.sync_once = original_sync


if __name__ == "__main__":
    unittest.main()
