from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QGridLayout, QScrollArea,
)

from app.config import EXAMINATIONS, DIFFICULTIES
from app.services import practice_service
from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton


class PracticeSetupPage(QWidget):
    start_practice = Signal(dict)   # {examination, subject, topic, difficulty, feedback_mode}
    resume_requested = Signal(int)  # practice_session id

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 24, 28, 28)
        layout.setSpacing(18)

        title = QLabel("Practice Questions")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        sub = QLabel("Choose your filters below, then start practicing.")
        sub.setObjectName("PageSubtitle")
        layout.addWidget(sub)

        self.resume_card = Card(padding=18)
        self.resume_card.hide()
        layout.addWidget(self.resume_card)

        card = Card(padding=24)
        grid = QGridLayout()
        grid.setSpacing(16)
        card.layout_().addLayout(grid)

        self.exam_combo = self._combo(["Mixed Practice"] + EXAMINATIONS[:-1])
        self.exam_combo.currentTextChanged.connect(self._on_exam_changed)
        grid.addWidget(self._field("Examination", self.exam_combo), 0, 0)

        self.subject_combo = self._combo(["All Subjects"] + practice_service.get_subjects())
        self.subject_combo.currentTextChanged.connect(self._on_subject_changed)
        grid.addWidget(self._field("Subject", self.subject_combo), 0, 1)

        self.topic_combo = self._combo(["All Topics"] + practice_service.get_topics())
        grid.addWidget(self._field("Topic", self.topic_combo), 1, 0)

        self.difficulty_combo = self._combo(["All Levels"] + DIFFICULTIES)
        grid.addWidget(self._field("Difficulty", self.difficulty_combo), 1, 1)

        self.feedback_combo = self._combo(["Instant feedback", "Feedback after completing set"])
        grid.addWidget(self._field("Feedback Mode", self.feedback_combo), 2, 0)

        self.count_combo = self._combo(["10 questions", "20 questions", "30 questions", "50 questions"])
        grid.addWidget(self._field("Number of Questions", self.count_combo), 2, 1)

        layout.addWidget(card)

        self.availability_lbl = QLabel("")
        self.availability_lbl.setObjectName("MutedLabel")
        layout.addWidget(self.availability_lbl)
        self._update_availability()

        btn_row = QHBoxLayout()
        start_btn = PrimaryButton("Start Practice", "play")
        start_btn.clicked.connect(lambda: self._start(randomize=False))
        btn_row.addWidget(start_btn)

        random_btn = SecondaryButton("Random Practice", "shuffle")
        random_btn.clicked.connect(lambda: self._start(randomize=True))
        btn_row.addWidget(random_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addStretch()

    def _combo(self, items):
        c = QComboBox()
        c.addItems(items)
        c.setMinimumHeight(40)
        return c

    def _field(self, label, widget):
        wrap = QWidget()
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        lbl = QLabel(label)
        lbl.setObjectName("FieldLabel")
        v.addWidget(lbl)
        v.addWidget(widget)
        return wrap

    def _on_exam_changed(self, exam):
        self._update_availability()

    def _on_subject_changed(self, subject):
        subj = None if subject == "All Subjects" else subject
        self.topic_combo.clear()
        self.topic_combo.addItems(["All Topics"] + practice_service.get_topics(subj))
        self._update_availability()

    def _update_availability(self):
        exam = self.exam_combo.currentText()
        subj = self.subject_combo.currentText()
        subj = None if subj == "All Subjects" else subj
        exam_filter = None if exam == "Mixed Practice" else exam
        count = practice_service.question_bank_size(exam_filter, subj)
        self.availability_lbl.setText(f"{count} question(s) available for the selected filters.")

    def preset(self, examination=None, subject=None):
        if examination:
            idx = self.exam_combo.findText(examination)
            if idx >= 0:
                self.exam_combo.setCurrentIndex(idx)
        if subject:
            idx = self.subject_combo.findText(subject)
            if idx >= 0:
                self.subject_combo.setCurrentIndex(idx)

    def refresh(self, user_id):
        """Repopulates the subject filter with the student's own active
        subjects (from onboarding) rather than the full global question
        bank, per the app's subject-personalization rules."""
        self.user_id = user_id
        current = self.subject_combo.currentText()
        subjects = practice_service.get_subjects(user_id)
        self.subject_combo.blockSignals(True)
        self.subject_combo.clear()
        self.subject_combo.addItems(["All Subjects"] + subjects)
        idx = self.subject_combo.findText(current)
        self.subject_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.subject_combo.blockSignals(False)
        self._on_subject_changed(self.subject_combo.currentText())
        self._render_resume_banner(user_id)

    def _render_resume_banner(self, user_id):
        from app.utils.layout_helpers import clear_layout
        clear_layout(self.resume_card.layout_())
        resumable = practice_service.get_resumable_session(user_id)
        if not resumable:
            self.resume_card.hide()
            return
        self.resume_card.show()
        answered = len(resumable.resume_state.get("answers", {}))
        header = QLabel("Continue where you left off")
        header.setObjectName("SectionTitle")
        self.resume_card.layout_().addWidget(header)
        row = QHBoxLayout()
        info = QLabel(f"{resumable.examination} • {resumable.subject} — "
                       f"{answered} question(s) answered")
        info.setObjectName("MutedLabel")
        row.addWidget(info, 1)
        continue_btn = PrimaryButton("Continue", "play")
        continue_btn.clicked.connect(lambda: self.resume_requested.emit(resumable.id))
        row.addWidget(continue_btn)
        self.resume_card.layout_().addLayout(row)

    def _start(self, randomize):
        exam = self.exam_combo.currentText()
        subject = self.subject_combo.currentText()
        topic = self.topic_combo.currentText()
        difficulty = self.difficulty_combo.currentText()
        feedback_mode = "instant" if self.feedback_combo.currentIndex() == 0 else "end"
        count = int(self.count_combo.currentText().split(" ")[0])

        config = {
            "examination": exam,
            "subject": None if subject == "All Subjects" else subject,
            "topic": None if topic == "All Topics" else topic,
            "difficulty": None if difficulty == "All Levels" else difficulty,
            "feedback_mode": feedback_mode,
            "count": count,
            "randomize": randomize or subject == "All Subjects",
        }
        self.start_practice.emit(config)
