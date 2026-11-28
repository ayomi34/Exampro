"""Full mock-examination interface: timer, question navigator, marking."""
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QGridLayout, QFrame, QButtonGroup,
)

from app.config import APP_NAME
from app.services import exam_service
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.ui.components.calculator import CalculatorDialog
from app.ui.components.modal import ConfirmDialog
from app.ui.components.toast import show_toast
from app.ui.practice.practice_session_page import OptionButton
from app.utils.helpers import format_timer
from app.utils.live_theme import c


class NavigatorButton(QPushButton):
    def __init__(self, number, parent=None):
        super().__init__(str(number), parent)
        self.number = number
        self.setFixedSize(34, 34)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(False)
        self._apply_state("unanswered", False)

    def _apply_state(self, status, is_current):
        # Re-evaluated on every call (not baked once), so this always
        # reflects whichever theme is active — "unanswered" blends with the
        # panel's own surface/border/text tokens instead of always popping
        # bright white regardless of Dark Mode. "answered"/"marked" keep
        # their deliberately bright, theme-invariant status tints (the same
        # convention used for badges elsewhere in the app).
        colors = {
            "unanswered": (c("surface"), c("border"), c("text")),
            "answered": ("#ECFDF3", "#16A34A", "#16A34A"),
            "marked": ("#FFF7ED", "#F97316", "#F97316"),
        }
        bg, border, text = colors.get(status, colors["unanswered"])
        if is_current:
            self.setStyleSheet("""
                QPushButton { background-color: #0B1F3A; border: 2px solid #0B1F3A;
                               border-radius: 8px; color: white; font-weight: 800; font-size: 11.5px; }
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{ background-color: {bg}; border: 1.5px solid {border};
                               border-radius: 8px; color: {text}; font-weight: 700; font-size: 11.5px; }}
                QPushButton:hover {{ border: 1.5px solid #F97316; }}
            """)


class MockExamPage(QWidget):
    exam_submitted = Signal(int)   # attempt id
    exam_exited = Signal()
    exam_start_failed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        self.questions = []
        self.answers = {}
        self.marked = set()
        self.index = 0
        self.attempt_id = None
        self.duration_seconds = 0
        self.remaining_seconds = 0
        self.examination = "UTME"
        self.autosave_ticks = 0
        self.nav_filter = "all"
        self.calculator = None
        self.timed_out = False
        self.submitted = False
        self.focus_mode = False
        self.timing_rules = {"auto_submit_on_timeout": True, "resume_on_exit": True}

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setObjectName("ExamBody")
        # A plain QWidget doesn't paint stylesheet background-color on its
        # own without this attribute — see Sidebar.__init__ for details.
        self.setAttribute(Qt.WA_StyledBackground, True)

        # ---- Top bar ----
        top_bar = QFrame()
        top_bar.setObjectName("ExamTopBar")
        top_bar.setFixedHeight(58)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(24, 0, 24, 0)

        brand_lbl = QLabel(APP_NAME.upper())
        brand_lbl.setStyleSheet("color: white; font-weight: 800; font-size: 14px; letter-spacing: 1px;")
        top_layout.addWidget(brand_lbl)
        top_layout.addStretch()

        self.time_lbl = QLabel("Time Remaining: 00:00:00")
        self.time_lbl.setStyleSheet("color: #FF8A3D; font-weight: 800; font-size: 14px;")
        top_layout.addWidget(self.time_lbl)
        top_layout.addSpacing(24)

        self.qcounter_lbl = QLabel("Question 1 / 180")
        self.qcounter_lbl.setStyleSheet("color: #C9D3E0; font-weight: 600; font-size: 12.5px;")
        top_layout.addWidget(self.qcounter_lbl)
        top_layout.addSpacing(20)

        calculator_btn = QPushButton("Calculator")
        calculator_btn.setObjectName("ExamToolBtn")
        calculator_btn.setCursor(Qt.PointingHandCursor)
        calculator_btn.setToolTip("Open the exam calculator")
        calculator_btn.clicked.connect(self._open_calculator)
        top_layout.addWidget(calculator_btn)
        top_layout.addSpacing(8)

        self.focus_btn = QPushButton("Focus Mode")
        self.focus_btn.setObjectName("ExamToolBtn")
        self.focus_btn.setCursor(Qt.PointingHandCursor)
        self.focus_btn.setToolTip("Toggle a distraction-free full-screen examination window")
        self.focus_btn.clicked.connect(self._toggle_focus_mode)
        top_layout.addWidget(self.focus_btn)
        top_layout.addSpacing(10)

        quit_btn = QPushButton("Quit Exam")
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.setStyleSheet("""
            QPushButton { background-color: transparent; color: #FCA5A5;
                          border: 1px solid rgba(255,255,255,0.25); border-radius: 8px;
                          padding: 6px 14px; font-weight: 700; font-size: 12px; }
            QPushButton:hover { background-color: rgba(220,38,38,0.18); }
        """)
        quit_btn.clicked.connect(self._confirm_quit)
        top_layout.addWidget(quit_btn)
        root.addWidget(top_bar)

        # ---- Body: question + navigator ----
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        root.addLayout(body, 1)

        q_scroll = QScrollArea()
        q_scroll.setWidgetResizable(True)
        q_scroll.setStyleSheet("border: none;")

        q_body = QWidget()
        q_scroll.setWidget(q_body)
        q_layout = QVBoxLayout(q_body)
        q_layout.setContentsMargins(30, 26, 30, 26)
        q_layout.setAlignment(Qt.AlignTop)

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(720)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(26, 24, 26, 24)
        card_layout.setSpacing(16)

        self.subject_badge = QLabel("Mathematics")
        self.subject_badge.setObjectName("Badge")
        self.subject_badge.setFixedHeight(22)
        self.subject_badge.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.subject_badge, alignment=Qt.AlignLeft)

        self.question_lbl = QLabel("Question text")
        self.question_lbl.setWordWrap(True)
        self.question_lbl.setObjectName("ExamQuestionText")
        card_layout.addWidget(self.question_lbl)

        self.options_group = QButtonGroup(card)
        self.option_buttons = []
        for letter in "ABCD":
            btn = OptionButton(letter, "")
            btn.clicked.connect(lambda checked, l=letter: self._select_option(l))
            self.options_group.addButton(btn)
            self.option_buttons.append(btn)
            card_layout.addWidget(btn)

        q_layout.addWidget(card)
        q_layout.addStretch()

        action_bar = QFrame()
        action_bar.setObjectName("ExamActionBar")
        action_layout = QHBoxLayout(action_bar)
        action_layout.setContentsMargins(30, 14, 30, 14)
        self.prev_btn = SecondaryButton("Previous", "arrow-left")
        self.prev_btn.clicked.connect(self._go_prev)
        action_layout.addWidget(self.prev_btn)

        self.mark_btn = SecondaryButton("Mark for Review", "flag")
        self.mark_btn.clicked.connect(self._toggle_mark)
        action_layout.addWidget(self.mark_btn)
        action_layout.addStretch()

        self.next_btn = PrimaryButton("Next", "arrow-right")
        self.next_btn.clicked.connect(self._go_next)
        action_layout.addWidget(self.next_btn)

        self.submit_btn = PrimaryButton("Submit Exam", "check")
        self.submit_btn.clicked.connect(self._confirm_submit)
        action_layout.addWidget(self.submit_btn)

        q_col = QVBoxLayout()
        q_col.setSpacing(0)
        q_col.addWidget(q_scroll, 1)
        q_col.addWidget(action_bar)
        body.addLayout(q_col, 3)

        # ---- Navigator panel ----
        nav_panel = QFrame()
        nav_panel.setObjectName("ExamNavPanel")
        nav_panel.setFixedWidth(300)
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(20, 22, 20, 20)
        nav_layout.setSpacing(12)

        nav_title = QLabel("Question Navigator")
        nav_title.setObjectName("ExamNavTitle")
        nav_layout.addWidget(nav_title)

        legend = QHBoxLayout()
        for text, color in [("Answered", "#16A34A"), ("Marked", "#F97316"), ("Unanswered", "#E4E7EC")]:
            dot = QLabel()
            dot.setFixedSize(9, 9)
            dot.setStyleSheet(f"background-color: {color}; border-radius: 4px;")
            legend.addWidget(dot)
            lbl = QLabel(text)
            lbl.setObjectName("ExamLegendLabel")
            legend.addWidget(lbl)
        legend.addStretch()
        nav_layout.addLayout(legend)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(6)
        filter_group = QButtonGroup(self)
        filter_group.setExclusive(True)
        self.filter_buttons = {}
        for label, key in [
            ("All", "all"), ("Unanswered", "unanswered"),
            ("Answered", "answered"), ("Marked", "marked"),
        ]:
            button = QPushButton(label)
            button.setObjectName("ExamFilterBtn")
            button.setCheckable(True)
            button.setProperty("filterKey", key)
            button.clicked.connect(lambda checked=False, value=key: self._set_nav_filter(value))
            filter_group.addButton(button)
            filter_row.addWidget(button, 1)
            self.filter_buttons[key] = button
        self.filter_buttons["all"].setChecked(True)
        nav_layout.addLayout(filter_row)

        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setStyleSheet("border: none;")
        nav_layout.addWidget(nav_scroll, 1)

        self.nav_grid_widget = QWidget()
        self.nav_grid = QGridLayout(self.nav_grid_widget)
        self.nav_grid.setSpacing(8)
        nav_scroll.setWidget(self.nav_grid_widget)

        self.summary_lbl = QLabel("0 answered • 0 marked • 0 unanswered")
        self.summary_lbl.setObjectName("MutedLabel")
        self.summary_lbl.setWordWrap(True)
        nav_layout.addWidget(self.summary_lbl)

        body.addWidget(nav_panel)

        self.nav_buttons = []

    # ---------------------------------------------------------------------
    def start(self, user_id):
        self.user_id = user_id

    def start_exam(self, examination):
        self.timer.stop()
        self.attempt_id = None
        self.questions = []
        self.examination = examination
        bp, questions = exam_service.build_mock_exam(examination, self.user_id)
        if not questions:
            show_toast(self.window(), "No questions are available for this examination yet.", "error")
            self.exam_start_failed.emit()
            return
        self.questions = questions
        self.answers = {}
        self.marked = set()
        self.index = 0
        self.nav_filter = "all"
        self.autosave_ticks = 0
        self.timed_out = False
        self.submitted = False
        self.timing_rules = exam_service.get_timing_rules(examination)
        self.duration_seconds = bp["duration_minutes"] * 60
        self.remaining_seconds = self.duration_seconds
        self.time_lbl.setStyleSheet(
            "color: #FF8A3D; font-weight: 800; font-size: 14px;")
        self.time_lbl.setText(f"Time Remaining: {format_timer(self.remaining_seconds)}")
        self.filter_buttons["all"].setChecked(True)

        attempt = exam_service.start_attempt(
            self.user_id, examination, bp["subjects"], bp["duration_minutes"], len(questions))
        self.attempt_id = attempt.id

        self._build_navigator()
        self._render_question()
        self._save_resume_state()
        self.timer.start()

    def resume(self, user_id, attempt_id):
        self.timer.stop()
        data = exam_service.resume_attempt_data(user_id, attempt_id)
        if not data:
            show_toast(self.window(), "That examination session is no longer available.", "error")
            self.exam_start_failed.emit()
            return

        attempt = data["attempt"]
        self.user_id = user_id
        self.attempt_id = attempt.id
        self.examination = attempt.examination
        saved_timing = attempt.timing_rules if isinstance(attempt.timing_rules, dict) else {}
        self.timing_rules = saved_timing or exam_service.get_timing_rules(self.examination)
        self.questions = data["questions"]
        self.answers = data["answers"]
        self.marked = data["marked"]
        self.index = data["index"]
        self.duration_seconds = attempt.duration_minutes * 60
        self.remaining_seconds = data["remaining_seconds"]
        self.timed_out = False
        self.submitted = False
        self.time_lbl.setStyleSheet(
            "color: #FF8A3D; font-weight: 800; font-size: 14px;")
        self.time_lbl.setText(f"Time Remaining: {format_timer(self.remaining_seconds)}")
        self.autosave_ticks = 0
        self.nav_filter = "all"
        self.filter_buttons["all"].setChecked(True)
        self._build_navigator()
        self._render_question()
        if self.remaining_seconds <= 0:
            self.timed_out = True
            if self.timing_rules.get("auto_submit_on_timeout", True):
                QTimer.singleShot(0, self._do_submit)
            else:
                self.time_lbl.setText("Time expired — submit to finish")
        else:
            self.timer.start()

    def _build_navigator(self):
        while self.nav_grid.count():
            item = self.nav_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.nav_buttons = []
        cols = 6
        for i in range(len(self.questions)):
            btn = NavigatorButton(i + 1)
            btn.clicked.connect(lambda checked=False, idx=i: self._jump_to(idx))
            self.nav_grid.addWidget(btn, i // cols, i % cols)
            self.nav_buttons.append(btn)

    def _tick(self):
        if self.submitted:
            return
        self.remaining_seconds = max(0, self.remaining_seconds - 1)
        self.autosave_ticks += 1
        self.time_lbl.setText(f"Time Remaining: {format_timer(self.remaining_seconds)}")
        if self.remaining_seconds <= 60:
            self.time_lbl.setStyleSheet(
                "color: #FCA5A5; font-weight: 800; font-size: 14px;")
        if self.autosave_ticks % 5 == 0:
            self._save_resume_state()
        if self.remaining_seconds <= 0:
            self.timer.stop()
            self.timed_out = True
            if self.timing_rules.get("auto_submit_on_timeout", True):
                self._do_submit()
            else:
                self.time_lbl.setText("Time expired — submit to finish")
                self._save_resume_state()

    def _render_question(self):
        q = self.questions[self.index]
        self.qcounter_lbl.setText(f"Question {self.index + 1} / {len(self.questions)}")
        self.subject_badge.setText(q.subject)
        self.question_lbl.setText(q.question_text)

        options = [("A", q.option_a), ("B", q.option_b), ("C", q.option_c), ("D", q.option_d)]
        for btn, (letter, text) in zip(self.option_buttons, options):
            btn.setText(f"{letter}.   {text}")
            btn.setChecked(False)
            btn.set_selected(False)

        existing = self.answers.get(q.id)
        if existing:
            for btn in self.option_buttons:
                if btn.letter == existing:
                    btn.setChecked(True)
                    btn.set_selected(True)

        self.mark_btn.setText("Unmark Review" if q.id in self.marked else "Mark for Review")
        self.prev_btn.setEnabled(self.index > 0)
        is_last = self.index == len(self.questions) - 1
        self.next_btn.setVisible(not is_last)
        self.submit_btn.setVisible(is_last)

        self._refresh_navigator()

    def _refresh_navigator(self):
        answered = sum(question.id in self.answers for question in self.questions)
        marked = sum(question.id in self.marked for question in self.questions)
        for question, button in zip(self.questions, self.nav_buttons):
            is_current = question.id == self.questions[self.index].id
            if question.id in self.marked:
                status = "marked"
            elif question.id in self.answers:
                status = "answered"
            else:
                status = "unanswered"
            button._apply_state(status, is_current)
            if self.nav_filter == "marked":
                visible = question.id in self.marked
            elif self.nav_filter == "unanswered":
                visible = question.id not in self.answers
            elif self.nav_filter == "answered":
                visible = question.id in self.answers
            else:
                visible = True
            button.setVisible(visible)
        unanswered = len(self.questions) - answered
        self.summary_lbl.setText(
            f"{answered} answered • {marked} marked • {unanswered} unanswered")

    def _set_nav_filter(self, filter_key):
        self.nav_filter = filter_key
        self._refresh_navigator()

    def _select_option(self, letter):
        q = self.questions[self.index]
        for btn in self.option_buttons:
            btn.set_selected(btn.letter == letter)
        self.answers[q.id] = letter
        self._refresh_navigator()
        self._save_resume_state()

    def _go_next(self):
        if self.index < len(self.questions) - 1:
            self.index += 1
            self._render_question()
            self._save_resume_state()

    def _go_prev(self):
        if self.index > 0:
            self.index -= 1
            self._render_question()
            self._save_resume_state()

    def _jump_to(self, idx):
        self.index = idx
        self._render_question()
        self._save_resume_state()

    def _toggle_mark(self):
        q = self.questions[self.index]
        if q.id in self.marked:
            self.marked.discard(q.id)
        else:
            self.marked.add(q.id)
        self._render_question()
        self._save_resume_state()

    def _save_resume_state(self):
        if (self.attempt_id and self.questions and not self.submitted
                and self.remaining_seconds >= 0):
            exam_service.save_resume_state(
                self.attempt_id, self.index, self.answers, self.marked,
                self.remaining_seconds, [question.id for question in self.questions])

    def _open_calculator(self):
        if self.calculator is None:
            self.calculator = CalculatorDialog(self)
        self.calculator.show()
        self.calculator.raise_()
        self.calculator.activateWindow()

    def _toggle_focus_mode(self):
        window = self.window()
        if window.isFullScreen():
            window.showNormal()
            self.focus_mode = False
            self.focus_btn.setText("Focus Mode")
        else:
            window.showFullScreen()
            self.focus_mode = True
            self.focus_btn.setText("Exit Focus")

    def leave_focus_mode(self):
        """Restore the normal app window after submit or exit."""
        window = self.window()
        if window.isFullScreen():
            window.showNormal()
        self.focus_mode = False
        self.focus_btn.setText("Focus Mode")
        if self.calculator is not None:
            self.calculator.close()

    def _confirm_submit(self):
        if self.submitted:
            return
        unanswered = len(self.questions) - len(self.answers)
        if unanswered > 0:
            ok = ConfirmDialog.ask(
                self, "Submit Examination",
                f"You still have {unanswered} unanswered question(s). "
                f"Are you sure you want to submit?",
                confirm_text="Submit Exam", cancel_text="Continue Exam")
            if not ok:
                return
        self._do_submit()

    def _confirm_quit(self):
        if self.submitted:
            return
        ok = ConfirmDialog.ask(
            self, "Save and Exit?",
            "Your position and answers will be saved so you can resume this examination "
            "later from Mock Exam. Leave now?",
            confirm_text="Save and Exit", cancel_text="Continue Exam", danger=True)
        if not ok:
            return
        self.timer.stop()
        if self.timing_rules.get("resume_on_exit", True):
            self._save_resume_state()
        else:
            time_used = min(
                self.duration_seconds,
                max(0, self.duration_seconds - self.remaining_seconds),
            )
            exam_service.quit_attempt(
                self.attempt_id, self.user_id, self.questions, self.answers,
                time_used, marked_questions=self.marked)
        self.leave_focus_mode()
        self.exam_exited.emit()

    def _do_submit(self):
        if self.submitted or not self.attempt_id:
            return
        self.submitted = True
        self.timer.stop()
        time_used = min(
            self.duration_seconds,
            max(0, self.duration_seconds - self.remaining_seconds),
        )
        attempt = exam_service.submit_attempt(
            self.attempt_id, self.user_id, self.questions, self.answers, time_used,
            marked_questions=self.marked, timed_out=self.timed_out)
        if attempt:
            self.leave_focus_mode()
            self.exam_submitted.emit(attempt.id)
