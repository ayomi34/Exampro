"""Mock Exam Selection page — the first step: choose which examination
type to attempt. This is deliberately lightweight; the detailed
duration/questions/subjects breakdown and full instructions live on the
separate MockExamInstructionPage that follows it."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea

from app.config import EXAMINATIONS, MOCK_EXAM_BLUEPRINTS
from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c
from PySide6.QtCore import QSize

_ICONS = {"WAEC": "waec", "NECO": "neco", "UTME": "utme", "Mixed Practice": "shuffle"}
_BLURBS = {
    "WAEC": "West African Examinations Council",
    "NECO": "National Examinations Council",
    "UTME": "Joint Admissions and Matriculation Board",
    "Mixed Practice": "Practice across all examination types",
}


class MockExamIntroPage(QWidget):
    continue_to_instructions = Signal(str)   # examination code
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

        self.cards = {}
        for exam in EXAMINATIONS:
            card = Card(padding=18)
            row = QHBoxLayout()
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(40, 40)
            icon_lbl.setAlignment(Qt.AlignCenter)
            icon_lbl.setStyleSheet("background-color: rgba(11,31,58,0.06); border-radius: 10px;")
            icon_lbl.setPixmap(get_icon(_ICONS[exam], "#0B1F3A").pixmap(QSize(18, 18)))
            row.addWidget(icon_lbl)

            text_col = QVBoxLayout()
            text_col.setSpacing(2)
            name_lbl = QLabel(exam)
            name_lbl.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {c('text')};")
            text_col.addWidget(name_lbl)
            blurb_lbl = QLabel(_BLURBS[exam])
            blurb_lbl.setObjectName("MutedLabel")
            blurb_lbl.setWordWrap(True)
            text_col.addWidget(blurb_lbl)
            row.addLayout(text_col, 1)

            select_btn = PrimaryButton("Select")
            select_btn.clicked.connect(lambda checked=False, e=exam: self._select(e))
            row.addWidget(select_btn)
            card.layout_().addLayout(row)
            self.cards[exam] = card
            layout.addWidget(card)

        layout.addStretch()

    def preset(self, examination):
        if examination in EXAMINATIONS:
            self._select(examination)

    def refresh(self, user_id):
        self.user_id = user_id

    def _select(self, exam):
        self.selected_exam = exam
        self.continue_to_instructions.emit(exam)
