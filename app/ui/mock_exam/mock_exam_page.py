"""Premium mock-examination interface: countdown, question palette, marking.

Layout follows modern exam-hall design patterns (sticky header with a
countdown chip and live progress, question stage with number/subject
chips and keyed option cards, and a question palette rail with status
tiles, completion stats and a pinned submit action).
"""
from PySide6.QtCore import Qt, Signal, QTimer, QSize
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QGridLayout, QFrame, QButtonGroup, QProgressBar,
)

from app.config import APP_NAME
from app.services import exam_service
from app.ui.components.buttons import PrimaryButton, SecondaryButton, GhostButton
from app.ui.components.calculator import CalculatorDialog
from app.ui.components.math_label import MathLabel, OptionCard
from app.ui.components.modal import ConfirmDialog
from app.ui.components.toast import show_toast
from app.ui.mock_exam.exam_state import palette_status, progress_percent, timer_state
from app.utils.helpers import format_timer
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c


class NavigatorButton(QPushButton):
    """Question-palette tile: numbered, multi-state, theme-aware."""
    SIZE = 40

    def __init__(self, number, parent=None):
        super().__init__(str(number), parent)
        self.number = number
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(False)
        self._apply_state("unanswered", False)

    def _apply_state(self, status, is_current):
        # Re-evaluated on every call so the tiles always track the active
        # theme. Current question gets a navy fill with an orange ring so it
        # stays findable regardless of its underlying status.
        radius = "11px"
        if is_current:
            self.setStyleSheet(f"""
                QPushButton {{ background-color: {c('navy')};
                               border: 2px solid {c('orange')};
                               border-radius: {radius}; color: white;
                               font-weight: 800; font-size: 12px; }}
            """)
            return
        colors = {
            "unanswered": (c("surface"), c("border"), c("text")),
            "answered": (c("success_bg"), c("success"), c("success")),
            "marked": ("rgba(249, 115, 22, 0.12)", c("orange"), c("orange")),
        }
        bg, border, text = colors.get(status, colors["unanswered"])
        self.setStyleSheet(f"""
            QPushButton {{ background-color: {bg}; border: 1.5px solid {border};
                           border-radius: {radius}; color: {text};
                           font-weight: 700; font-size: 12px; }}
            QPushButton:hover {{ border: 1.5px solid {c('orange')};
                                 color: {c('orange')}; }}
        """)


class ExamTimerChip(QFrame):
    """Glass countdown chip for the header: value + urgency state."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ExamTimerChip")
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 6, 16, 6)
        row.setSpacing(10)

        clock_lbl = QLabel()
        clock_lbl.setPixmap(get_icon("clock", c("orange_light")).pixmap(17, 17))
        row.addWidget(clock_lbl, alignment=Qt.AlignVCenter)

        col = QVBoxLayout()
        col.setSpacing(0)
        self.caption_lbl = QLabel("TIME REMAINING")
        self.caption_lbl.setObjectName("ExamTimerCaption")
        self.value_lbl = QLabel("00:00:00")
        self.value_lbl.setObjectName("ExamTimerValue")
        col.addWidget(self.caption_lbl)
        col.addWidget(self.value_lbl)
        row.addLayout(col)

    def set_time(self, seconds: int) -> None:
        self.value_lbl.setText(format_timer(seconds))
        self._set_state("" if timer_state(seconds) == "normal"
                        else timer_state(seconds))

    def set_expired(self) -> None:
        self.value_lbl.setText("00:00:00")
        self.caption_lbl.setText("TIME EXPIRED")
        self._set_state("danger")

    def _set_state(self, state: str) -> None:
        for widget in (self, self.value_lbl):
            if (widget.property("state") or "") != state:
                widget.setProperty("state", state)
                widget.style().unpolish(widget)
                widget.style().polish(widget)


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
        self.setFocusPolicy(Qt.StrongFocus)

        # ---- Header -----------------------------------------------------
        top_bar = QFrame()
        top_bar.setObjectName("ExamTopBar")
        top_bar.setFixedHeight(66)
        top = QHBoxLayout(top_bar)
        top.setContentsMargins(26, 0, 26, 0)
        top.setSpacing(18)

        brand_icon = QLabel()
        brand_icon.setPixmap(get_icon("logo", c("orange_light")).pixmap(21, 21))
        top.addWidget(brand_icon, alignment=Qt.AlignVCenter)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_lbl = QLabel(APP_NAME.upper())
        brand_lbl.setObjectName("ExamHeaderTitle")
        brand_sub = QLabel("Mock Examination")
        brand_sub.setObjectName("ExamHeaderCaption")
        brand_col.addWidget(brand_lbl)
        brand_col.addWidget(brand_sub)
        top.addLayout(brand_col)

        sep = QFrame()
        sep.setFixedWidth(1)
        sep.setStyleSheet("background-color: rgba(255,255,255,0.16);")
        top.addWidget(sep, alignment=Qt.AlignVCenter)

        progress_col = QVBoxLayout()
        progress_col.setSpacing(4)
        self.qcounter_lbl = QLabel("Question 1 of 1")
        self.qcounter_lbl.setObjectName("ExamHeaderCounter")
        self.progress = QProgressBar()
        self.progress.setObjectName("ExamProgress")
        self.progress.setFixedWidth(230)
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        progress_col.addWidget(self.qcounter_lbl)
        progress_col.addWidget(self.progress)
        top.addLayout(progress_col)

        top.addStretch()

        self.timer_chip = ExamTimerChip()
        top.addWidget(self.timer_chip)
        top.addSpacing(6)

        calculator_btn = QPushButton("Calculator")
        calculator_btn.setObjectName("ExamToolBtn")
        calculator_btn.setCursor(Qt.PointingHandCursor)
        calculator_btn.setToolTip("Open the exam calculator")
        calculator_btn.clicked.connect(self._open_calculator)
        top.addWidget(calculator_btn)

        self.focus_btn = QPushButton("Focus Mode")
        self.focus_btn.setObjectName("ExamToolBtn")
        self.focus_btn.setCursor(Qt.PointingHandCursor)
        self.focus_btn.setToolTip("Toggle a distraction-free full-screen examination window")
        self.focus_btn.clicked.connect(self._toggle_focus_mode)
        top.addWidget(self.focus_btn)

        quit_btn = QPushButton("Quit Exam")
        quit_btn.setObjectName("ExamQuitBtn")
        quit_btn.setCursor(Qt.PointingHandCursor)
        quit_btn.setToolTip("Save your answers and return later")
        quit_btn.clicked.connect(self._confirm_quit)
        top.addWidget(quit_btn)
        root.addWidget(top_bar)

        # ---- Body: question stage + palette rail ------------------------
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        root.addLayout(body, 1)

        q_scroll = QScrollArea()
        q_scroll.setWidgetResizable(True)
        q_scroll.setFrameShape(QScrollArea.NoFrame)

        q_body = QWidget()
        q_scroll.setWidget(q_body)
        stage = QVBoxLayout(q_body)
        stage.setContentsMargins(46, 30, 46, 24)
        stage.setSpacing(16)
        stage.setAlignment(Qt.AlignHCenter)

        card = QFrame()
        card.setObjectName("ExamQuestionCard")
        card.setMaximumWidth(820)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 26, 30, 24)
        card_layout.setSpacing(18)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.qnum_chip = QLabel("Q 01")
        self.qnum_chip.setObjectName("ExamQuestionChip")
        head.addWidget(self.qnum_chip)
        self.subject_badge = QLabel("Mathematics")
        self.subject_badge.setObjectName("Badge")
        self.subject_badge.setFixedHeight(22)
        self.subject_badge.setAlignment(Qt.AlignCenter)
        head.addWidget(self.subject_badge)
        self.topic_badge = QLabel("General")
        self.topic_badge.setObjectName("BadgeMuted")
        self.topic_badge.setFixedHeight(22)
        self.topic_badge.setAlignment(Qt.AlignCenter)
        head.addWidget(self.topic_badge)
        head.addStretch()
        select_hint = QLabel("Select one answer")
        select_hint.setObjectName("MutedLabel")
        head.addWidget(select_hint)
        card_layout.addLayout(head)

        self.question_lbl = MathLabel("Question text")
        self.question_lbl.setObjectName("ExamQuestionText")
        card_layout.addWidget(self.question_lbl)

        self.option_buttons = []
        for letter in "ABCD":
            btn = OptionCard(letter, "")
            btn.clicked.connect(lambda checked, l=letter: self._select_option(l))
            self.option_buttons.append(btn)
            card_layout.addWidget(btn)

        card_foot = QHBoxLayout()
        card_foot.setSpacing(10)
        self.key_hint = QLabel("Tip:  press 1–4 to answer  ·  ← → to navigate  ·  M to mark")
        self.key_hint.setObjectName("ExamKeyboardHint")
        card_foot.addWidget(self.key_hint)
        card_foot.addStretch()
        self.clear_btn = GhostButton("Clear Response", "x-circle")
        self.clear_btn.setToolTip("Remove the selected answer for this question")
        self.clear_btn.clicked.connect(self._clear_response)
        card_foot.addWidget(self.clear_btn)
        card_layout.addLayout(card_foot)

        stage.addWidget(card)
        stage.addStretch()

        action_bar = QFrame()
        action_bar.setObjectName("ExamActionBar")
        action_layout = QHBoxLayout(action_bar)
        action_layout.setContentsMargins(46, 12, 46, 12)
        action_layout.setSpacing(10)

        self.prev_btn = SecondaryButton("Previous", "arrow-left")
        self.prev_btn.clicked.connect(self._go_prev)
        action_layout.addWidget(self.prev_btn)

        self.mark_btn = SecondaryButton("Mark for Review", "flag")
        self.mark_btn.setToolTip("Flag this question to revisit later (M)")
        self.mark_btn.clicked.connect(self._toggle_mark)
        action_layout.addWidget(self.mark_btn)

        action_layout.addStretch()

        self.save_pill = QFrame()
        self.save_pill.setObjectName("ExamSavePill")
        save_row = QHBoxLayout(self.save_pill)
        save_row.setContentsMargins(12, 5, 12, 5)
        save_row.setSpacing(6)
        save_icon = QLabel()
        save_icon.setPixmap(get_icon("check-circle", c("success")).pixmap(12, 12))
        save_row.addWidget(save_icon, alignment=Qt.AlignVCenter)
        self.save_lbl = QLabel("All answers saved")
        self.save_lbl.setObjectName("ExamSaveLabel")
        save_row.addWidget(self.save_lbl)
        action_layout.addWidget(self.save_pill)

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
        body.addLayout(q_col, 1)

        # ---- Question palette rail -------------------------------------
        nav_panel = QFrame()
        nav_panel.setObjectName("ExamNavPanel")
        nav_panel.setFixedWidth(322)
        nav_layout = QVBoxLayout(nav_panel)
        nav_layout.setContentsMargins(20, 20, 20, 18)
        nav_layout.setSpacing(12)

        nav_title = QLabel("Question Palette")
        nav_title.setObjectName("ExamNavTitle")
        nav_layout.addWidget(nav_title)
        nav_sub = QLabel("Jump to any question instantly")
        nav_sub.setObjectName("MutedLabel")
        nav_layout.addWidget(nav_sub)

        self.pal_progress = QProgressBar()
        self.pal_progress.setObjectName("ExamPaletteProgress")
        self.pal_progress.setFixedHeight(6)
        self.pal_progress.setTextVisible(False)
        nav_layout.addWidget(self.pal_progress)
        self.pal_progress_lbl = QLabel("0% complete")
        self.pal_progress_lbl.setObjectName("MutedLabel")
        self.pal_progress_lbl.setAlignment(Qt.AlignRight)
        nav_layout.addWidget(self.pal_progress_lbl)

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
        nav_scroll.setFrameShape(QScrollArea.NoFrame)
        nav_layout.addWidget(nav_scroll, 1)

        self.nav_grid_widget = QWidget()
        self.nav_grid = QGridLayout(self.nav_grid_widget)
        self.nav_grid.setSpacing(8)
        self.nav_grid.setContentsMargins(2, 2, 2, 2)
        nav_scroll.setWidget(self.nav_grid_widget)

        legend = QHBoxLayout()
        legend.setSpacing(8)
        for text, color in [
            ("Answered", c("success")), ("Marked", c("orange")),
            ("Unanswered", c("border")), ("Current", c("navy")),
        ]:
            dot = QLabel()
            dot.setFixedSize(9, 9)
            dot.setStyleSheet(
                f"background-color: {color}; border-radius: 4px;")
            legend.addWidget(dot, alignment=Qt.AlignVCenter)
            lbl = QLabel(text)
            lbl.setObjectName("ExamLegendLabel")
            legend.addWidget(lbl)
        legend.addStretch()
        nav_layout.addLayout(legend)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(8)
        self.stat_answered = self._stat_chip("0", "ANSWERED", c("success"))
        self.stat_marked = self._stat_chip("0", "MARKED", c("orange"))
        self.stat_left = self._stat_chip("0", "LEFT", c("muted"))
        for chip in (self.stat_answered, self.stat_marked, self.stat_left):
            stats_row.addWidget(chip)
        nav_layout.addLayout(stats_row)

        self.summary_lbl = QLabel("0 answered • 0 marked • 0 unanswered")
        self.summary_lbl.setObjectName("MutedLabel")
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setVisible(False)   # kept for compatibility
        nav_layout.addWidget(self.summary_lbl)

        self.submit_panel_btn = PrimaryButton("Submit Exam", "check")
        self.submit_panel_btn.setMinimumHeight(46)
        self.submit_panel_btn.setToolTip("Finish the examination and see your result")
        self.submit_panel_btn.clicked.connect(self._confirm_submit)
        nav_layout.addWidget(self.submit_panel_btn)

        body.addWidget(nav_panel)

        self.nav_buttons = []
        self._key_filter_installed = False

    # -- small builders ----------------------------------------------------
    def _stat_chip(self, value, label, color):
        chip = QFrame()
        chip.setObjectName("ExamStatChip")
        lay = QVBoxLayout(chip)
        lay.setContentsMargins(8, 7, 8, 7)
        lay.setSpacing(0)
        val_lbl = QLabel(value)
        val_lbl.setObjectName("ExamStatValue")
        val_lbl.setStyleSheet(
            f"color: {color}; font-size: 18px; font-weight: 800;")
        cap = QLabel(label)
        cap.setObjectName("ExamStatLabel")
        lay.addWidget(val_lbl, alignment=Qt.AlignCenter)
        lay.addWidget(cap, alignment=Qt.AlignCenter)
        chip.value_lbl = val_lbl          # type: ignore[attr-defined]
        return chip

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
        self.timer_chip.caption_lbl.setText("TIME REMAINING")
        self.timer_chip.set_time(self.remaining_seconds)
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
        self.timer_chip.caption_lbl.setText("TIME REMAINING")
        self.timer_chip.set_time(self.remaining_seconds)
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
                self.timer_chip.set_expired()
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
        self.timer_chip.set_time(self.remaining_seconds)
        if self.autosave_ticks % 5 == 0:
            self._save_resume_state()
        if self.remaining_seconds <= 0:
            self.timer.stop()
            self.timed_out = True
            if self.timing_rules.get("auto_submit_on_timeout", True):
                self._do_submit()
            else:
                self.timer_chip.set_expired()
                self._save_resume_state()

    def _render_question(self):
        q = self.questions[self.index]
        total = len(self.questions)
        self.qcounter_lbl.setText(f"Question {self.index + 1} of {total}")
        self.progress.setMaximum(total)
        self.progress.setValue(self.index + 1)
        self.qnum_chip.setText(f"Q {self.index + 1:02d}")
        self.subject_badge.setText(q.subject)
        self.topic_badge.setText(getattr(q, "topic", None) or "General")
        self.question_lbl.setText(q.question_text)

        options = [("A", q.option_a), ("B", q.option_b), ("C", q.option_c), ("D", q.option_d)]
        for btn, (letter, text) in zip(self.option_buttons, options):
            btn.set_text(text)
            btn.setChecked(False)
            btn.set_selected(False)

        existing = self.answers.get(q.id)
        if existing:
            for btn in self.option_buttons:
                if btn.letter == existing:
                    btn.setChecked(True)
                    btn.set_selected(True)

        is_marked = q.id in self.marked
        self.mark_btn.setText("Marked for Review" if is_marked else "Mark for Review")
        self.mark_btn.setProperty("marked", "true" if is_marked else "false")
        for widget in (self.mark_btn,):
            widget.style().unpolish(widget)
            widget.style().polish(widget)

        self.prev_btn.setEnabled(self.index > 0)
        is_last = self.index == total - 1
        self.next_btn.setVisible(not is_last)
        self.submit_btn.setVisible(is_last)

        self._refresh_navigator()

    def _refresh_navigator(self):
        answered = sum(question.id in self.answers for question in self.questions)
        marked = sum(question.id in self.marked for question in self.questions)
        for question, button in zip(self.questions, self.nav_buttons):
            is_current = question.id == self.questions[self.index].id
            status = palette_status(
                question.id in self.answers, question.id in self.marked)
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
        self.stat_answered.value_lbl.setText(str(answered))
        self.stat_marked.value_lbl.setText(str(marked))
        self.stat_left.value_lbl.setText(str(unanswered))
        pct = progress_percent(answered, len(self.questions))
        self.pal_progress.setMaximum(max(1, len(self.questions)))
        self.pal_progress.setValue(answered)
        self.pal_progress_lbl.setText(f"{pct}% complete")

    def _set_nav_filter(self, filter_key):
        self.nav_filter = filter_key
        self._refresh_navigator()

    def _select_option(self, letter):
        q = self.questions[self.index]
        for btn in self.option_buttons:
            btn.set_selected(btn.letter == letter)
        self.answers[q.id] = letter
        self._refresh_navigator()
        self._save_resume_state(flash=True)

    def _clear_response(self):
        q = self.questions[self.index]
        if q.id in self.answers:
            del self.answers[q.id]
            for btn in self.option_buttons:
                btn.setChecked(False)
                btn.set_selected(False)
            self._refresh_navigator()
            self._save_resume_state(flash=True)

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
        self._save_resume_state(flash=True)

    def _flash_saved(self):
        self.save_lbl.setText("Saved just now")
        QTimer.singleShot(2200, lambda: self.save_lbl.setText("All answers saved"))

    def _save_resume_state(self, flash=False):
        if (self.attempt_id and self.questions and not self.submitted
                and self.remaining_seconds >= 0):
            exam_service.save_resume_state(
                self.attempt_id, self.index, self.answers, self.marked,
                self.remaining_seconds, [question.id for question in self.questions])
            if flash:
                self._flash_saved()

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

    # -- keyboard shortcuts ------------------------------------------------
    def showEvent(self, event):          # noqa: N802 (Qt API)
        super().showEvent(event)
        if not self._key_filter_installed:
            window = self.window()
            if window is not None and window is not self:
                window.installEventFilter(self)
                self._key_filter_installed = True

    def eventFilter(self, obj, event):   # noqa: N802 (Qt API)
        if (event.type() == event.Type.KeyPress and self.isVisible()
                and self.questions and not self.submitted):
            if self._handle_exam_key(event):
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event: QKeyEvent):   # noqa: N802 (Qt API)
        if self._handle_exam_key(event):
            return
        super().keyPressEvent(event)

    def _handle_exam_key(self, event) -> bool:
        key = event.key()
        if key == Qt.Key_Right:
            self._go_next()
            return True
        if key == Qt.Key_Left:
            self._go_prev()
            return True
        if key == Qt.Key_M:
            self._toggle_mark()
            return True
        letters = {
            Qt.Key_A: "A", Qt.Key_B: "B", Qt.Key_C: "C", Qt.Key_D: "D",
            Qt.Key_1: "A", Qt.Key_2: "B", Qt.Key_3: "C", Qt.Key_4: "D",
        }
        if key in letters:
            self._select_option(letters[key])
            return True
        return False

    # ---------------------------------------------------------------------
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
