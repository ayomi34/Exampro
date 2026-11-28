"""Question practice interface: progress, timer, options, instant/end feedback."""
from PySide6.QtCore import Qt, Signal, QTimer, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QProgressBar,
    QScrollArea, QFrame, QButtonGroup, QSizePolicy,
)

from app.services import practice_service
from app.services.settings_service import get_settings
from app.ui.components.buttons import PrimaryButton, SecondaryButton, GhostButton, IconButton
from app.ui.components.modal import ConfirmDialog
from app.ui.components.toast import show_toast
from app.utils.helpers import format_timer
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c


class OptionButton(QPushButton):
    def __init__(self, letter, text, parent=None):
        super().__init__(parent)
        self.setObjectName("OptionCard")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(52)
        self.letter = letter
        self.setText(f"{letter}.   {text}")
        self.setProperty("selected", "false")
        self.setProperty("correct", "false")
        self.setProperty("incorrect", "false")

    def refresh_style(self):
        self.style().unpolish(self)
        self.style().polish(self)

    def set_selected(self, val: bool):
        self.setProperty("selected", "true" if val else "false")
        self.refresh_style()

    def set_correct(self, val: bool):
        self.setProperty("correct", "true" if val else "false")
        self.refresh_style()

    def set_incorrect(self, val: bool):
        self.setProperty("incorrect", "true" if val else "false")
        self.refresh_style()


class PracticeSessionPage(QWidget):
    session_finished = Signal(int)   # practice_session id
    exit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        self.questions = []
        self.index = 0
        self.answers = {}          # question_id -> selected letter or None
        self.marked = set()
        self.session_id = None
        self.feedback_mode = "instant"
        self.answer_locked = False
        self.seconds_elapsed = 0

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self._tick)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.setObjectName("SessionBody")
        # A plain QWidget doesn't paint stylesheet background-color on its
        # own without this attribute — see Sidebar.__init__ for details.
        self.setAttribute(Qt.WA_StyledBackground, True)

        # ---- top bar ----
        top_bar = QFrame()
        top_bar.setObjectName("SessionTopBar")
        top_layout = QVBoxLayout(top_bar)
        top_layout.setContentsMargins(28, 16, 28, 14)
        top_layout.setSpacing(8)

        row1 = QHBoxLayout()
        self.header_lbl = QLabel("UTME • Mathematics")
        self.header_lbl.setObjectName("SessionHeaderLabel")
        row1.addWidget(self.header_lbl)
        row1.addStretch()
        self.timer_lbl = QLabel("00:00:00")
        self.timer_lbl.setStyleSheet("font-weight: 700; font-size: 13px; color: #F97316;")
        row1.addWidget(get_icon_label("clock"))
        row1.addWidget(self.timer_lbl)
        top_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.progress_lbl = QLabel("Question 1 of 10")
        self.progress_lbl.setObjectName("MutedLabel")
        row2.addWidget(self.progress_lbl)
        row2.addStretch()
        exit_btn = SecondaryButton("Quit Practice")
        exit_btn.clicked.connect(self._confirm_exit)
        row2.addWidget(exit_btn)
        top_layout.addLayout(row2)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(7)
        top_layout.addWidget(self.progress_bar)

        outer.addWidget(top_bar)

        # ---- scrollable question body ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll, 1)

        body = QWidget()
        scroll.setWidget(body)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(28, 24, 28, 24)
        body_layout.setSpacing(16)
        body_layout.setAlignment(Qt.AlignTop)

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(760)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(28, 26, 28, 26)
        card_layout.setSpacing(18)

        badges_row = QHBoxLayout()
        self.difficulty_badge = QLabel("Medium")
        self.difficulty_badge.setObjectName("Badge")
        self.difficulty_badge.setFixedHeight(22)
        self.difficulty_badge.setAlignment(Qt.AlignCenter)
        self.difficulty_badge.setContentsMargins(8, 0, 8, 0)
        badges_row.addWidget(self.difficulty_badge)
        badges_row.addStretch()
        self.bookmark_btn = IconButton("bookmarks", c("muted"), "Bookmark this question", size=34)
        self.bookmark_btn.clicked.connect(self._toggle_bookmark)
        badges_row.addWidget(self.bookmark_btn)
        card_layout.addLayout(badges_row)

        self.question_lbl = QLabel("Question text goes here")
        self.question_lbl.setWordWrap(True)
        self.question_lbl.setObjectName("SessionQuestionText")
        card_layout.addWidget(self.question_lbl)

        self.options_group = QButtonGroup(card)
        self.options_group.setExclusive(True)
        self.option_buttons = []
        for letter in "ABCD":
            btn = OptionButton(letter, "")
            btn.clicked.connect(lambda checked, l=letter: self._select_option(l))
            self.options_group.addButton(btn)
            self.option_buttons.append(btn)
            card_layout.addWidget(btn)

        self.feedback_frame = QFrame()
        self.feedback_frame.setVisible(False)
        fb_layout = QVBoxLayout(self.feedback_frame)
        fb_layout.setContentsMargins(0, 6, 0, 0)
        fb_layout.setSpacing(6)
        self.feedback_title = QLabel("")
        self.feedback_title.setStyleSheet("font-weight: 800; font-size: 14px;")
        fb_layout.addWidget(self.feedback_title)
        self.feedback_detail = QLabel("")
        self.feedback_detail.setWordWrap(True)
        self.feedback_detail.setObjectName("MutedLabel")
        fb_layout.addWidget(self.feedback_detail)
        self.explanation_lbl = QLabel("")
        self.explanation_lbl.setWordWrap(True)
        self.explanation_lbl.setObjectName("ExplanationBox")
        fb_layout.addWidget(self.explanation_lbl)
        card_layout.addWidget(self.feedback_frame)

        body_layout.addWidget(card)
        body_layout.addStretch()

        # ---- bottom action bar ----
        bottom_bar = QFrame()
        bottom_bar.setObjectName("SessionActionBar")
        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(28, 14, 28, 14)

        self.prev_btn = SecondaryButton("Previous", "arrow-left")
        self.prev_btn.clicked.connect(self._go_prev)
        bottom_layout.addWidget(self.prev_btn)

        self.report_btn = GhostButton("Report Question", "warning")
        self.report_btn.clicked.connect(self._report_question)
        bottom_layout.addWidget(self.report_btn)

        bottom_layout.addStretch()

        self.next_btn = PrimaryButton("Next", "arrow-right")
        self.next_btn.clicked.connect(self._go_next)
        bottom_layout.addWidget(self.next_btn)

        self.submit_btn = PrimaryButton("Submit", "check")
        self.submit_btn.clicked.connect(self._submit_session)
        self.submit_btn.setVisible(False)
        bottom_layout.addWidget(self.submit_btn)

        outer.addWidget(bottom_bar)

    # ---------------------------------------------------------------------
    def start(self, user_id, config):
        self.user_id = user_id
        settings = get_settings(user_id)
        self.feedback_mode = config.get("feedback_mode", "instant")
        self.questions = practice_service.build_practice_set(
            config["examination"], config["subject"], config["topic"],
            config["difficulty"], config["count"], config.get("randomize", False))

        if not self.questions:
            show_toast(self.window(), "No questions found for the selected filters.", "error")
            self.exit_requested.emit()
            return

        session = practice_service.start_session(
            user_id, config["examination"], config.get("subject") or "Mixed",
            config.get("topic"), config.get("difficulty"), self.feedback_mode)
        self.session_id = session.id

        self.answers = {}
        self.marked = set()
        self.index = 0
        self.seconds_elapsed = 0
        self.timer_lbl.setText("00:00:00")
        self.timer.start()

        exam = config["examination"]
        subj = config.get("subject") or "Mixed Subjects"
        self.header_lbl.setText(f"{exam} • {subj}")
        self._render_question()

    def resume(self, user_id, resume_data):
        """Restores a session the student previously quit — same
        question set, same answers so far, same elapsed time — and drops
        them back on the question they left off at."""
        self.user_id = user_id
        session = resume_data["session"]
        self.feedback_mode = session.feedback_mode
        self.questions = resume_data["questions"]
        self.session_id = session.id
        self.answers = resume_data["answers"]
        self.marked = set()
        self.index = resume_data["current_index"]
        self.seconds_elapsed = resume_data["seconds_elapsed"]
        self.timer_lbl.setText(format_timer(self.seconds_elapsed))
        self.timer.start()
        self.header_lbl.setText(f"{session.examination} • {session.subject}")
        self._render_question()

    def _tick(self):
        self.seconds_elapsed += 1
        self.timer_lbl.setText(format_timer(self.seconds_elapsed))

    def _render_question(self):
        q = self.questions[self.index]
        self.answer_locked = False
        self.progress_lbl.setText(f"Question {self.index + 1} of {len(self.questions)}")
        pct = round(((self.index) / len(self.questions)) * 100)
        self.progress_bar.setValue(pct)
        self.difficulty_badge.setText(q.difficulty)
        self.question_lbl.setText(q.question_text)

        from app.repositories.repo import BookmarkRepository
        from app.database.db import get_session
        is_marked = BookmarkRepository(get_session()).is_bookmarked(self.user_id, q.id)
        self.bookmark_btn.setIcon(get_icon("bookmarks", "#F97316" if is_marked else c("muted")))

        options = [("A", q.option_a), ("B", q.option_b), ("C", q.option_c), ("D", q.option_d)]
        for btn, (letter, text) in zip(self.option_buttons, options):
            btn.setText(f"{letter}.   {text}")
            btn.set_selected(False)
            btn.set_correct(False)
            btn.set_incorrect(False)
            btn.setChecked(False)
            btn.setEnabled(True)

        existing = self.answers.get(q.id)
        if existing:
            for btn in self.option_buttons:
                if btn.letter == existing:
                    btn.setChecked(True)
                    btn.set_selected(True)

        self.feedback_frame.setVisible(False)
        self.prev_btn.setEnabled(self.index > 0)
        is_last = self.index == len(self.questions) - 1
        self.next_btn.setVisible(not is_last)
        self.submit_btn.setVisible(is_last)

        if existing and self.feedback_mode == "instant":
            self._show_feedback(q, existing)

    def _select_option(self, letter):
        q = self.questions[self.index]
        for btn in self.option_buttons:
            btn.set_selected(btn.letter == letter)
        self.answers[q.id] = letter

        if self.feedback_mode == "instant":
            self._show_feedback(q, letter)

    def _show_feedback(self, q, selected_letter):
        is_correct = selected_letter == q.correct_answer
        for btn in self.option_buttons:
            btn.setEnabled(False)
            if btn.letter == q.correct_answer:
                btn.set_correct(True)
            elif btn.letter == selected_letter and not is_correct:
                btn.set_incorrect(True)

        self.feedback_frame.setVisible(True)
        if is_correct:
            self.feedback_title.setText("✓ Correct!")
            self.feedback_title.setStyleSheet("font-weight: 800; font-size: 14px; color: #16A34A;")
        else:
            self.feedback_title.setText("✗ Incorrect")
            self.feedback_title.setStyleSheet("font-weight: 800; font-size: 14px; color: #DC2626;")
        self.feedback_detail.setText(
            f"Your answer: {selected_letter}      Correct answer: {q.correct_answer}")
        self.explanation_lbl.setText(f"Explanation: {q.explanation or 'No explanation available.'}")

    def _go_next(self):
        if self.index < len(self.questions) - 1:
            self.index += 1
            self._render_question()

    def _go_prev(self):
        if self.index > 0:
            self.index -= 1
            self._render_question()

    def _toggle_bookmark(self):
        from app.repositories.repo import BookmarkRepository
        from app.database.db import get_session
        q = self.questions[self.index]
        now_marked = BookmarkRepository(get_session()).toggle(self.user_id, q.id)
        self.bookmark_btn.setIcon(get_icon("bookmarks", "#F97316" if now_marked else c("muted")))
        show_toast(self.window(), "Question bookmarked" if now_marked else "Bookmark removed", "success")

    def _report_question(self):
        show_toast(self.window(), "Thanks — this question has been reported for review.", "info")

    def _confirm_exit(self):
        ok = ConfirmDialog.ask(
            self, "Quit Practice?",
            "Your current progress will be saved. Are you sure you want to quit?",
            confirm_text="Quit Practice", cancel_text="Continue Practicing", danger=True)
        if not ok:
            return
        self.timer.stop()
        if self.session_id:
            practice_service.save_quit_state(
                self.session_id, self.index, self.answers, self.seconds_elapsed)
        self.exit_requested.emit()

    def _submit_session(self):
        self.timer.stop()
        total = len(self.questions)
        correct = 0
        for q in self.questions:
            selected = self.answers.get(q.id)
            practice_service.record_answer(self.session_id, q, selected)
            if selected == q.correct_answer:
                correct += 1

        practice_service.complete_session(self.session_id, total, correct,
                                           self.seconds_elapsed, self.user_id)
        self.session_finished.emit(self.session_id)


def get_icon_label(name):
    lbl = QLabel()
    lbl.setPixmap(get_icon(name, "#F97316").pixmap(QSize(14, 14)))
    lbl.setContentsMargins(0, 0, 4, 0)
    return lbl
