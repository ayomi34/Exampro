"""Mock Exam Selection page — the first step: choose which examination
type to attempt. This is deliberately lightweight; the detailed
duration/questions/subjects breakdown and full instructions live on the
separate MockExamInstructionPage that follows it."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea

from app.config import EXAMINATIONS
from app.services import exam_service
from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c
from PySide6.QtCore import QSize

_ICONS = {"WAEC": "waec", "NECO": "neco", "UTME": "utme", "Mixed Practice": "shuffle"}


class MockExamIntroPage(QWidget):
    continue_to_instructions = Signal(str)   # examination code
    resume_requested = Signal(int)           # saved attempt id
    cancel = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        self.selected_exam = EXAMINATIONS[0]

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

        title = QLabel("Mock Examination")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        sub = QLabel("Choose an examination to simulate under timed conditions.")
        sub.setObjectName("PageSubtitle")
        layout.addWidget(sub)

        self.resume_attempt_id = None
        self.resume_card = Card(padding=14)
        self.resume_card.setObjectName("ExamResumeCard")
        resume_row = QHBoxLayout()
        resume_copy = QVBoxLayout()
        self.resume_title = QLabel("Resume saved examination")
        self.resume_title.setObjectName("SectionTitle")
        resume_copy.addWidget(self.resume_title)
        self.resume_detail = QLabel("")
        self.resume_detail.setObjectName("MutedLabel")
        resume_copy.addWidget(self.resume_detail)
        resume_row.addLayout(resume_copy, 1)
        resume_btn = PrimaryButton("Resume", "play")
        resume_btn.clicked.connect(self._resume_saved)
        resume_row.addWidget(resume_btn)
        discard_btn = SecondaryButton("Discard")
        discard_btn.clicked.connect(self._discard_saved)
        resume_row.addWidget(discard_btn)
        self.resume_card.layout_().addLayout(resume_row)
        self.resume_card.hide()
        layout.addWidget(self.resume_card)

        self.cards = {}
        self.exam_cards_layout = QVBoxLayout()
        self.exam_cards_layout.setSpacing(18)
        layout.addLayout(self.exam_cards_layout)
        layout.addStretch()
        self.refresh_catalog()

    def refresh_catalog(self):
        """Rebuild the choices from the local synced exam catalogue."""
        current = self.selected_exam
        self.cards.clear()
        while self.exam_cards_layout.count():
            item = self.exam_cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        examinations = exam_service.available_examinations()
        available_codes = {exam["code"] for exam in examinations}
        if current not in available_codes:
            current = examinations[0]["code"] if examinations else EXAMINATIONS[0]
            self.selected_exam = current

        for exam in examinations:
            code = exam["code"]
            card = Card(padding=18)
            row = QHBoxLayout()
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(40, 40)
            icon_lbl.setAlignment(Qt.AlignCenter)
            icon_lbl.setStyleSheet("background-color: rgba(11,31,58,0.06); border-radius: 10px;")
            icon_lbl.setPixmap(
                get_icon(_ICONS.get(code, "mock-exam"), "#0B1F3A").pixmap(QSize(18, 18)))
            row.addWidget(icon_lbl)

            text_col = QVBoxLayout()
            text_col.setSpacing(2)
            name_lbl = QLabel(exam["name"])
            name_lbl.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {c('text')};")
            text_col.addWidget(name_lbl)
            blurb_lbl = QLabel(exam["description"])
            blurb_lbl.setObjectName("MutedLabel")
            blurb_lbl.setWordWrap(True)
            text_col.addWidget(blurb_lbl)
            row.addLayout(text_col, 1)

            select_btn = PrimaryButton("Select")
            select_btn.clicked.connect(lambda checked=False, e=code: self._select(e))
            row.addWidget(select_btn)
            card.layout_().addLayout(row)
            self.cards[code] = card
            self.exam_cards_layout.addWidget(card)

    def preset(self, examination):
        if examination:
            self._select(examination)

    def refresh(self, user_id):
        self.user_id = user_id
        self.refresh_catalog()
        attempt = exam_service.get_resumable_attempt(user_id)
        if attempt:
            self.resume_attempt_id = attempt.id
            self.resume_title.setText(f"Resume {attempt.examination} examination")
            state = attempt.resume_state if isinstance(attempt.resume_state, dict) else {}
            answered = len(state.get("answers", {}))
            total = len(state.get("question_ids", [])) or attempt.total_questions
            self.resume_detail.setText(
                f"{answered} of {total} answered • {state.get('remaining_seconds', 0) // 60} minutes remaining")
            self.resume_card.show()
        else:
            self.resume_attempt_id = None
            self.resume_card.hide()

    def _resume_saved(self):
        if self.resume_attempt_id is not None:
            self.resume_requested.emit(self.resume_attempt_id)

    def _discard_saved(self):
        if self.resume_attempt_id is None:
            return
        exam_service.discard_resume_state(self.resume_attempt_id, self.user_id)
        self.resume_attempt_id = None
        self.resume_card.hide()

    def _select(self, exam):
        self.selected_exam = exam
        self.continue_to_instructions.emit(exam)
