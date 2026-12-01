"""Top-level application window: auth flow, onboarding, and the main app shell."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QApplication,
    QMessageBox,
)
from app.config import APP_NAME, WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT
from app.state import state
from app.services.onboarding_service import get_profile
from app.services import notification_service
from app.services.settings_service import get_settings
from app.services.sync_worker import SyncController

from styles.theme import build_stylesheet

from app.ui.splash import SplashPage
from app.ui.auth.authentication_page import AuthenticationPage
from app.ui.auth.forgot_password_page import ForgotPasswordPage
from app.ui.onboarding.onboarding_wizard import OnboardingWizard

from app.ui.components.sidebar import Sidebar
from app.ui.components.header import TopHeader
from app.ui.components.toast import show_toast
from app.ui.components.modal import ConfirmDialog

from app.ui.dashboard.dashboard_page import DashboardPage
from app.ui.practice.practice_setup_page import PracticeSetupPage
from app.ui.practice.practice_session_page import PracticeSessionPage
from app.ui.practice.practice_instruction_page import PracticeInstructionPage
from app.ui.mock_exam.mock_exam_intro_page import MockExamIntroPage
from app.ui.mock_exam.mock_exam_instruction_page import MockExamInstructionPage
from app.ui.mock_exam.mock_exam_page import MockExamPage
from app.ui.mock_exam.mock_exam_result_page import MockExamResultPage
from app.ui.history.review_page import ReviewAnswersPage
from app.ui.subjects.subjects_page import SubjectsPage
from app.ui.performance.performance_page import PerformancePage
from app.ui.bookmarks.bookmarks_page import BookmarksPage
from app.ui.history.history_page import HistoryPage
from app.ui.leaderboard.leaderboard_page import LeaderboardPage
from app.ui.study_plan.study_plan_page import StudyPlanPage
from app.ui.profile.profile_page import ProfilePage
from app.ui.settings.settings_page import SettingsPage
from app.ui.settings.change_password_dialog import ChangePasswordDialog
from app.ui.notifications.notifications_page import NotificationsPage


APP_PAGE_INDEX = {}   # populated at build time: key -> stack index


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        # The controller owns a worker thread; all network and sync SQL stay
        # outside this window's UI thread.
        self.sync_controller = SyncController(self)
        self.sync_controller.status_changed.connect(self._on_sync_status)
        # Any exit route — window close, app.quit(), or OS session end —
        # must wind the sync thread down before Qt tears the process apart;
        # a QThread still running at interpreter shutdown aborts the app.
        app_instance = QApplication.instance()
        if app_instance is not None:
            app_instance.aboutToQuit.connect(self._sync_shutdown)
        self._set_initial_window_geometry()

        self.root = QWidget()
        self.root.setObjectName("AppRoot")
        # A plain QWidget doesn't paint stylesheet background-color on its
        # own without this attribute (see Sidebar.__init__ for the full
        # explanation) — without it, AppRoot only "looks" correct because
        # QMainWindow's own background happens to be set to the same
        # color and shows through underneath it.
        self.root.setAttribute(Qt.WA_StyledBackground, True)
        self.setCentralWidget(self.root)
        root_layout = QVBoxLayout(self.root)
        root_layout.setContentsMargins(0, 0, 0, 0)

        self.outer_stack = QStackedWidget()
        root_layout.addWidget(self.outer_stack)

        # ---- Auth-flow pages ----
        self.splash_page = SplashPage(on_done=self._show_sign_in)
        self.auth_page = AuthenticationPage()
        self.forgot_page = ForgotPasswordPage()
        self.onboarding_wizard = OnboardingWizard()

        for w in [self.splash_page, self.auth_page, self.forgot_page,
                  self.onboarding_wizard]:
            self.outer_stack.addWidget(w)

        self._build_app_shell()

        self._wire_auth_events()
        self._wire_shell_events()

        self.outer_stack.setCurrentWidget(self.splash_page)

    def _set_initial_window_geometry(self):
        """Fit the first normal window to the usable screen area.

        The old fixed 1440x900 startup size can extend below the Windows
        taskbar on a laptop or a smaller monitor. In that state the onboarding
        Back/Continue footer (and other bottom actions) appears missing until
        the user maximizes the window. Keep the normal window usable from the
        first launch while retaining the generous desktop size on larger
        screens.
        """
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            self.resize(1440, 900)
            return

        available = screen.availableGeometry()
        edge_padding = 24
        fit_width = max(1, available.width() - (edge_padding * 2))
        fit_height = max(1, available.height() - (edge_padding * 2))

        # On small screens the available area can be smaller than the
        # desktop-oriented minimum. Lower the effective minimum only as much
        # as necessary so the window, including its frame, remains on-screen.
        self.setMinimumSize(
            min(WINDOW_MIN_WIDTH, fit_width),
            min(WINDOW_MIN_HEIGHT, fit_height),
        )
        self.resize(min(1440, fit_width), min(900, fit_height))

        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

    # =====================================================================
    # App shell (sidebar + header + page stack) construction
    # =====================================================================
    def _build_app_shell(self):
        self.shell = QWidget()
        shell_layout = QHBoxLayout(self.shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        self.sidebar = Sidebar()
        shell_layout.addWidget(self.sidebar)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        self.header = TopHeader()
        right_col.addWidget(self.header)

        self.page_stack = QStackedWidget()
        right_col.addWidget(self.page_stack, 1)

        right_wrap = QWidget()
        right_wrap.setLayout(right_col)
        shell_layout.addWidget(right_wrap, 1)

        self.outer_stack.addWidget(self.shell)

        # ---- Instantiate all inner pages ----
        self.dashboard_page = DashboardPage()
        self.practice_setup_page = PracticeSetupPage()
        self.practice_session_page = PracticeSessionPage()
        self.practice_instruction_page = PracticeInstructionPage()
        self.mock_exam_intro_page = MockExamIntroPage()
        self.mock_exam_instruction_page = MockExamInstructionPage()
        self.mock_exam_page = MockExamPage()
        self.mock_exam_result_page = MockExamResultPage()
        self.review_page = ReviewAnswersPage()
        self.subjects_page = SubjectsPage()
        self.performance_page = PerformancePage()
        self.bookmarks_page = BookmarksPage()
        self.history_page = HistoryPage()
        self.leaderboard_page = LeaderboardPage()
        self.study_plan_page = StudyPlanPage()
        self.notifications_page = NotificationsPage()
        self.settings_page = SettingsPage()
        self.profile_page = ProfilePage()

        pages = [
            ("overview", self.dashboard_page),
            ("practice", self.practice_setup_page),
            ("practice_session", self.practice_session_page),
            ("practice_instructions", self.practice_instruction_page),
            ("mock_exam", self.mock_exam_intro_page),
            ("mock_exam_instructions", self.mock_exam_instruction_page),
            ("mock_exam_run", self.mock_exam_page),
            ("mock_exam_result", self.mock_exam_result_page),
            ("review", self.review_page),
            ("subjects", self.subjects_page),
            ("performance", self.performance_page),
            ("bookmarks", self.bookmarks_page),
            ("history", self.history_page),
            ("leaderboard", self.leaderboard_page),
            ("study_plan", self.study_plan_page),
            ("notifications", self.notifications_page),
            ("settings", self.settings_page),
            ("profile", self.profile_page),
        ]
        for key, widget in pages:
            APP_PAGE_INDEX[key] = self.page_stack.addWidget(widget)

    # =====================================================================
    # Auth-flow wiring
    # =====================================================================
    def _wire_auth_events(self):
        self.auth_page.forgot_password_requested.connect(
            lambda: self._goto_auth(self.forgot_page))
        self.auth_page.login_success.connect(self._on_login_success)
        self.auth_page.register_success.connect(self._on_register_success)
        self.auth_page.cloud_credentials_available.connect(
            self._on_cloud_credentials)

        self.forgot_page.back_requested.connect(self._show_sign_in)
        self.forgot_page.login_requested.connect(self._show_sign_in)
        self.forgot_page.reset_success.connect(self._on_password_reset)

        self.onboarding_wizard.finished.connect(self._on_onboarding_finished)

    def _show_sign_in(self):
        self.auth_page.clear_fields()
        self.auth_page.show_sign_in()
        self.outer_stack.setCurrentWidget(self.auth_page)

    def _show_sign_up(self):
        self.auth_page.clear_fields()
        self.auth_page.show_sign_up()
        self.outer_stack.setCurrentWidget(self.auth_page)

    def _goto_auth(self, page):
        self.auth_page.clear_fields()
        self.forgot_page.clear_fields()
        self.outer_stack.setCurrentWidget(page)

    def _on_login_success(self, user):
        state.set_user(user)
        profile = get_profile(user.id)
        if profile and profile.onboarding_complete:
            self._enter_app()
        else:
            self.onboarding_wizard.start_for_user(user.id)
            self.outer_stack.setCurrentWidget(self.onboarding_wizard)

    def _on_register_success(self, user):
        state.set_user(user)
        self.onboarding_wizard.start_for_user(user.id)
        self.outer_stack.setCurrentWidget(self.onboarding_wizard)

    def _on_cloud_credentials(self, user, email, password, create_account):
        """Pass credentials directly to the background Auth linker.

        ``password`` exists only for this signal delivery and the worker's
        authentication attempt(s): it stays in the worker's memory until
        Supabase answers (so an account created offline can be registered
        and synced automatically when the network returns) and is then
        dropped.  It is never placed in ``AppState``, SQLite, logs, or an
        outbox payload.
        """
        if state.current_user and state.current_user.id == user.id:
            self.sync_controller.start(
                user.id, email=email, password=password,
                create_account=create_account)

    def _on_password_reset(self, user):
        show_toast(self, "Password reset successfully. Please log in.", "success")
        self._show_sign_in()

    def _on_onboarding_finished(self):
        self._enter_app()

    # =====================================================================
    # Shell wiring
    # =====================================================================
    def _wire_shell_events(self):
        self.sidebar.navigate.connect(self._on_sidebar_navigate)
        self.sidebar.logout_requested.connect(self._handle_logout)

        self.header.notifications_clicked.connect(lambda: self._navigate("notifications"))
        self.header.profile_clicked.connect(lambda: self._navigate("profile"))
        self.header.settings_clicked.connect(lambda: self._navigate("settings"))
        self.header.logout_clicked.connect(self._handle_logout)
        self.header.search_activated.connect(self._on_search)
        self.header.search_result_chosen.connect(self._on_search_result_chosen)

        self.dashboard_page.navigate_practice.connect(self._start_practice_for_exam)
        self.dashboard_page.navigate_practice_generic.connect(lambda: self._navigate("practice"))
        self.dashboard_page.start_practice_requested.connect(self._start_practice_for_study_plan)
        self.dashboard_page.view_study_plan_requested.connect(lambda: self._navigate("study_plan"))
        self.dashboard_page.view_notifications_requested.connect(lambda: self._navigate("notifications"))

        self.practice_setup_page.start_practice.connect(self._show_practice_instructions)
        self.practice_setup_page.resume_requested.connect(self._resume_practice_session)
        self.practice_session_page.session_finished.connect(self._on_practice_finished)
        self.practice_session_page.exit_requested.connect(lambda: self._navigate("practice"))
        self.practice_instruction_page.start_requested.connect(self._begin_practice_session_actual)
        self.practice_instruction_page.quit_requested.connect(lambda: self._navigate("practice"))

        self.mock_exam_intro_page.continue_to_instructions.connect(self._show_mock_exam_instructions)
        self.mock_exam_intro_page.resume_requested.connect(self._resume_mock_exam)
        self.mock_exam_intro_page.cancel.connect(lambda: self._navigate("overview"))
        self.mock_exam_instruction_page.start_requested.connect(self._begin_mock_exam)
        self.mock_exam_instruction_page.cancel_requested.connect(lambda: self._navigate("mock_exam"))
        self.mock_exam_page.exam_submitted.connect(self._on_exam_submitted)
        self.mock_exam_page.exam_exited.connect(self._on_exam_quit)
        self.mock_exam_page.exam_start_failed.connect(lambda: self._navigate("mock_exam"))

        self.mock_exam_result_page.review_requested.connect(lambda aid: self._open_review("exam", aid))
        self.mock_exam_result_page.try_again_requested.connect(self._retry_mock_exam)
        self.mock_exam_result_page.back_to_dashboard.connect(lambda: self._navigate("overview"))

        self.review_page.back_requested.connect(lambda: self._navigate("history"))

        self.subjects_page.practice_subject.connect(self._start_practice_for_subject)
        self.bookmarks_page.practice_question.connect(self._practice_single_question)

        self.history_page.row_activated.connect(self._open_review)

        self.study_plan_page.start_practice_requested.connect(self._start_practice_for_study_plan)

        self.profile_page.change_password_requested.connect(self._open_change_password)
        self.settings_page.change_password_requested.connect(self._open_change_password)
        self.settings_page.logout_requested.connect(self._handle_logout)
        self.settings_page.theme_changed.connect(self._apply_theme)

    # ---- Navigation helpers -------------------------------------------------
    def _navigate(self, key):
        if key not in APP_PAGE_INDEX:
            return
        # Every normal page goes through here; the two truly "active
        # session" screens (practice_session, mock_exam_run) are only ever
        # entered via their own dedicated methods below, which hide the
        # sidebar explicitly — so unconditionally showing it here is safe
        # and keeps this the single place that restores it.
        self.sidebar.setVisible(True)
        self.header.setVisible(True)
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX[key])
        if key == "notifications":
            # A user opening the inbox should not have to wait for the next
            # background timer tick to see an admin message.
            self.sync_controller.trigger()
        if key in self.sidebar.nav_buttons:
            self.sidebar.set_active(key)
        self._refresh_page(key)

    def _on_sidebar_navigate(self, key):
        self._navigate(key)

    def _refresh_page(self, key):
        user = state.current_user
        if not user:
            return
        if key == "overview":
            self.dashboard_page.refresh(user.id)
        elif key == "practice":
            self.practice_setup_page.refresh(user.id)
        elif key == "subjects":
            self.subjects_page.refresh(user.id)
        elif key == "performance":
            self.performance_page.refresh(user.id)
        elif key == "bookmarks":
            self.bookmarks_page.refresh(user.id)
        elif key == "history":
            self.history_page.refresh(user.id)
        elif key == "leaderboard":
            self.leaderboard_page.refresh(user.id, user.full_name)
        elif key == "study_plan":
            self.study_plan_page.refresh(user.id)
        elif key == "notifications":
            self.notifications_page.refresh(user.id)
            notification_service.mark_all_read(user.id)
            self._update_notif_badge()
        elif key == "settings":
            self.settings_page.refresh(user.id)
        elif key == "profile":
            self.profile_page.refresh(user)
        elif key == "mock_exam":
            self.mock_exam_intro_page.refresh(user.id)

    # ---- Entering the app after auth/onboarding -------------------------
    def _enter_app(self):
        user = state.current_user
        profile = get_profile(user.id)
        settings = get_settings(user.id)
        self._apply_theme(settings.theme_mode if settings else "light")

        self.header.set_user(user.full_name, profile.examination if profile else "Student")
        self._update_notif_badge()
        # Resume background pulls/uploads from the persisted outbox.  If the
        # machine is offline this returns immediately and the local app keeps
        # working; the worker retries on its timer.
        self.sync_controller.start(user.id)

        self.outer_stack.setCurrentWidget(self.shell)
        self._navigate("overview")

    def _update_notif_badge(self):
        user = state.current_user
        if not user:
            return
        count = notification_service.unread_count(user.id)
        self.header.set_unread_count(count)

    # ---- Practice flow ----------------------------------------------------
    def _start_practice_for_exam(self, exam_code):
        self.practice_setup_page.preset(examination=exam_code)
        self._navigate("practice")

    def _start_practice_for_subject(self, subject):
        self.practice_setup_page.preset(subject=subject)
        self._navigate("practice")

    def _start_practice_for_study_plan(self, entry_id):
        """Launches practice using exactly the subject and question count
        scheduled for this study-plan day — never a random or unrelated
        subject."""
        from app.services import study_plan_service
        try:
            config = study_plan_service.practice_config_for_entry(state.current_user.id, entry_id)
        except study_plan_service.StudyPlanError as e:
            show_toast(self, str(e), "error")
            return
        self._show_practice_instructions(config)

    def _practice_single_question(self, question_id):
        from app.database.db import get_session as _gs
        from app.repositories.repo import QuestionRepository
        q = QuestionRepository(_gs()).by_id(question_id)
        if not q:
            return
        # Build a one-question set directly rather than going through filters,
        # so the exact bookmarked question is shown.
        self.practice_session_page.questions = [q]
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["practice_session"])
        from app.services import practice_service
        session = practice_service.start_session(
            state.current_user.id, q.examination, q.subject, q.topic, q.difficulty, "instant")
        self.practice_session_page.session_id = session.id
        self.practice_session_page.user_id = state.current_user.id
        self.practice_session_page.answers = {}
        self.practice_session_page.marked = set()
        self.practice_session_page.index = 0
        self.practice_session_page.seconds_elapsed = 0
        self.practice_session_page.feedback_mode = "instant"
        self.practice_session_page.header_lbl.setText(f"{q.examination} • {q.subject}")
        self.practice_session_page.timer.start()
        self.practice_session_page._render_question()

    def _show_practice_instructions(self, config):
        """Practice never jumps straight to the first question — the
        instruction screen (dynamically populated from the resolved
        subject/count/difficulty) is always shown first."""
        self.practice_instruction_page.load_config(config)
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["practice_instructions"])

    def _begin_practice_session_actual(self, config=None):
        config = config or self.practice_instruction_page.config
        self.sidebar.setVisible(False)   # focused, exam-like environment — no sidebar navigation while active
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["practice_session"])
        self.practice_session_page.start(state.current_user.id, config)

    def _resume_practice_session(self, session_id):
        from app.services import practice_service
        data = practice_service.resume_session_data(state.current_user.id, session_id)
        if not data:
            show_toast(self, "That practice session is no longer available.", "error")
            return
        self.sidebar.setVisible(False)
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["practice_session"])
        self.practice_session_page.resume(state.current_user.id, data)

    def _on_practice_finished(self, session_id):
        from app.database.db import get_session as _gs
        from app.repositories.repo import SessionRepository
        session = SessionRepository(_gs()).session_by_id(session_id)
        pct = round((session.correct_answers / session.total_questions) * 100) if session.total_questions else 0
        show_toast(self, f"Practice complete — you scored {pct}% "
                          f"({session.correct_answers}/{session.total_questions}).", "success")

        from app.services import study_plan_service
        study_plan_service.record_practice_progress(
            state.current_user.id, session.subject, session.total_questions)

        self._navigate("history")

    # ---- Mock exam flow ----------------------------------------------------
    def _show_mock_exam_instructions(self, examination):
        """The real, separate instruction page — the exam is never started
        directly from the selection step."""
        self.mock_exam_instruction_page.load(examination, state.current_user.id)
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["mock_exam_instructions"])

    def _begin_mock_exam(self, examination):
        self.sidebar.setVisible(False)   # focused, exam-like environment — no sidebar navigation while active
        self.header.setVisible(False)
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["mock_exam_run"])
        self.mock_exam_page.start(state.current_user.id)
        self.mock_exam_page.start_exam(examination)

    def _resume_mock_exam(self, attempt_id):
        self.sidebar.setVisible(False)
        self.header.setVisible(False)
        self.page_stack.setCurrentIndex(APP_PAGE_INDEX["mock_exam_run"])
        self.mock_exam_page.resume(state.current_user.id, attempt_id)

    def _on_exam_submitted(self, attempt_id):
        self.mock_exam_result_page.load_attempt(attempt_id)
        self._navigate("mock_exam_result")

    def _on_exam_quit(self):
        show_toast(self, "Your examination was saved. You can resume it from Mock Exam.", "info")
        self._navigate("mock_exam")

    def _retry_mock_exam(self, examination):
        self._show_mock_exam_instructions(examination)

    def _open_review(self, kind, obj_id):
        self.review_page.load(kind, obj_id)
        self._navigate("review")

    # ---- Search ----------------------------------------------------------
    def _on_search(self, query):
        if not query or len(query.strip()) < 2:
            show_toast(self, "Type at least 2 characters to search.", "info")
            return
        from app.services.catalog_service import global_search
        results = global_search(state.current_user.id, query)
        self.header.show_search_suggestions(results)

    def _on_search_result_chosen(self, kind, value):
        if kind == "subject":
            self._start_practice_for_subject(value)
        elif kind == "topic":
            self.practice_setup_page.preset()
            idx = self.practice_setup_page.topic_combo.findText(value)
            if idx >= 0:
                self.practice_setup_page.topic_combo.setCurrentIndex(idx)
            self._navigate("practice")

    # ---- Account actions ---------------------------------------------------
    def _open_change_password(self):
        dlg = ChangePasswordDialog(state.current_user.id, self)
        if dlg.exec():
            show_toast(self, "Password updated successfully.", "success")

    def _handle_logout(self):
        ok = ConfirmDialog.ask(self, "Logout", "Are you sure you want to log out of ExamPro?",
                                confirm_text="Logout", cancel_text="Cancel")
        if not ok:
            return
        self.sync_controller.stop()
        # Logging out revokes the local cloud session reference; the next
        # login can relink using its own credentials.  This avoids ever
        # associating another local user with a previous user's token.
        from app.services.supabase_client import SupabaseClient
        SupabaseClient().clear_session()
        state.clear()
        self._show_sign_in()

    def _on_sync_status(self, status, details):
        details = details or {}
        if hasattr(self, "header"):
            self.header.set_sync_status(status, details)
        if hasattr(self, "auth_page"):
            self.auth_page.set_cloud_status(status, details)
        if status in {"account_suspended", "account_pending"}:
            self._lock_cloud_account(status)
            return
        if status in {"synced", "offline"} and state.current_user:
            # A mock exam created in the admin console is first written to
            # SQLite by the background sync. Refresh the selection catalogue
            # immediately so a student already viewing that page sees it
            # without navigating away or restarting the app.
            self.mock_exam_intro_page.refresh_catalog()
            self._update_notif_badge()
            if self.page_stack.currentIndex() == APP_PAGE_INDEX.get("overview"):
                self.dashboard_page.refresh_notifications(state.current_user.id)
            elif self.page_stack.currentIndex() == APP_PAGE_INDEX.get("notifications"):
                self.notifications_page.refresh(state.current_user.id)

    def _lock_cloud_account(self, status):
        """Stop a locally running session when Supabase revokes access."""
        message = (
            "An administrator suspended this account. Desktop access has been locked."
            if status == "account_suspended" else
            "This account is still pending administrator approval. Desktop access is locked."
        )
        self.sync_controller.stop()
        state.clear()
        self.outer_stack.setCurrentWidget(self.auth_page)
        self.auth_page.show_sign_in()
        QMessageBox.warning(self, "ExamPro account access", message)

    # ---- Theming -----------------------------------------------------------
    def _apply_theme(self, mode):
        if mode == "system":
            mode = "light"
        state.theme_mode = mode
        app = QApplication.instance()
        app.setStyleSheet(build_stylesheet(mode))
        # Re-tint icons baked as static pixmaps at construction time (the
        # header's notification bell and the top-right dropdown arrow are
        # both long-lived widgets, so a plain stylesheet swap alone can't
        # reach them).
        self.header.apply_theme(mode)
        self.sidebar.apply_theme(mode)

    # ---- Prevent accidental exit during an active session -----------------
    def _sync_shutdown(self):
        """Last-chance graceful sync shutdown for exits that skip closeEvent
        (app.quit(), OS session end).  Pauses briefly so an almost-finished
        write lands, then falls back to terminating the thread — at process
        exit there must be no stray worker left."""
        self.sync_controller.stop(wait_ms=2_500, force=True)

    def closeEvent(self, event):
        """Guards against losing progress if the student closes the
        window (or presses Alt+F4) while a practice session or mock exam
        is actually on screen. Confirming saves state exactly like the
        in-session Quit button would; nothing is silently discarded."""
        if self.outer_stack.currentWidget() is not self.shell:
            self.sync_controller.stop(wait_ms=3_000, force=True)
            event.accept()
            return

        current_key = None
        if self.page_stack.currentIndex() == APP_PAGE_INDEX.get("practice_session"):
            current_key = "practice"
        elif self.page_stack.currentIndex() == APP_PAGE_INDEX.get("mock_exam_run"):
            current_key = "mock_exam"

        if current_key == "practice":
            ok = ConfirmDialog.ask(
                self, "Leave ExamPro?",
                "You have an active practice session. Your progress will be saved. "
                "Are you sure you want to leave?",
                confirm_text="Save and Leave", cancel_text="Stay")
            if not ok:
                event.ignore()
                return
            psp = self.practice_session_page
            if psp.session_id:
                from app.services import practice_service
                practice_service.save_quit_state(
                    psp.session_id, psp.index, psp.answers, psp.seconds_elapsed,
                    question_ids=[q.id for q in psp.questions])
            self.sync_controller.stop(wait_ms=3_000, force=True)
            event.accept()
        elif current_key == "mock_exam":
            ok = ConfirmDialog.ask(
                self, "Leave ExamPro?",
                "You have an examination in progress. Your position and answers will be "
                "saved so you can resume later. Are you sure you want to leave?",
                confirm_text="Save and Leave", cancel_text="Stay")
            if not ok:
                event.ignore()
                return
            mep = self.mock_exam_page
            if mep.attempt_id:
                from app.services import exam_service
                if mep.timing_rules.get("resume_on_exit", True):
                    exam_service.save_resume_state(
                        mep.attempt_id, mep.index, mep.answers, mep.marked,
                        mep.remaining_seconds,
                        [question.id for question in mep.questions])
                else:
                    time_used = min(
                        mep.duration_seconds,
                        max(0, mep.duration_seconds - mep.remaining_seconds),
                    )
                    exam_service.quit_attempt(
                        mep.attempt_id, mep.user_id, mep.questions, mep.answers,
                        time_used, marked_questions=mep.marked)
            self.sync_controller.stop(wait_ms=3_000, force=True)
            event.accept()
        else:
            self.sync_controller.stop(wait_ms=3_000, force=True)
            event.accept()
