"""Mock Exam Instruction Page — a real, separate page in the navigation
flow between selecting an examination and actually starting it. Shows the
duration/questions/subjects breakdown and the full examination
instructions, dynamically generated from the selected mock exam."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
)

from app.services import exam_service
from app.ui.components.cards import Card, DetailTile
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.live_theme import c

INSTRUCTIONS = [
    "Read each question carefully.",
    "Select the best answer for each question.",
    "You can move between questions during the examination.",
    "You can mark questions for review.",
    "The examination will automatically end when the timer reaches zero.",
    "Make sure you have enough time to review your answers before submitting.",
]


class MockExamInstructionPage(QWidget):
    start_requested = Signal(str)     # examination code
    cancel_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        self.examination = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 40, 36, 36)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        layout.setSpacing(20)

        card = Card(padding=40)
        card.setMaximumWidth(860)
        card.layout_().setSpacing(14)

        self.heading_lbl = QLabel("MOCK EXAMINATION")
        self.heading_lbl.setAlignment(Qt.AlignCenter)
        self.heading_lbl.setStyleSheet(
            f"font-size: 24px; font-weight: 800; color: {c('text')}; letter-spacing: 0.5px;")
        card.layout_().addWidget(self.heading_lbl)

        subtitle = QLabel(
            "Review the examination details below before you begin.")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setObjectName("MutedLabel")
        card.layout_().addWidget(subtitle)
        card.layout_().addSpacing(6)

        self.stats_row = QHBoxLayout()
        self.stats_row.setSpacing(14)
        card.layout_().addLayout(self.stats_row)
        card.layout_().addSpacing(6)

        self.subjects_label = QLabel("Subjects")
        self.subjects_label.setObjectName("SectionTitle")
        card.layout_().addWidget(self.subjects_label)
        self.subjects_list_layout = QVBoxLayout()
        self.subjects_list_layout.setSpacing(8)
        card.layout_().addLayout(self.subjects_list_layout)

        self.rules_label = QLabel("")
        self.rules_label.setWordWrap(True)
        self.rules_label.setObjectName("ExamRulesLabel")
        card.layout_().addWidget(self.rules_label)
        card.layout_().addSpacing(6)

        instr_title = QLabel("Examination Instructions")
        instr_title.setObjectName("SectionTitle")
        card.layout_().addWidget(instr_title)
        instr_layout = QVBoxLayout()
        instr_layout.setSpacing(9)
        for text in INSTRUCTIONS:
            row = QHBoxLayout()
            row.setSpacing(10)
            dot = QLabel("•")
            dot.setStyleSheet("color: #F97316; font-weight: 900; font-size: 14px;")
            row.addWidget(dot, alignment=Qt.AlignTop)
            lbl = QLabel(text)
            lbl.setWordWrap(True)
            lbl.setStyleSheet(f"font-size: 13.5px; color: {c('text')};")
            row.addWidget(lbl, 1)
            instr_layout.addLayout(row)
        card.layout_().addLayout(instr_layout)

        card.layout_().addSpacing(16)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)
        cancel_btn = SecondaryButton("Cancel")
        cancel_btn.setMinimumHeight(46)
        cancel_btn.clicked.connect(self.cancel_requested.emit)
        btn_row.addWidget(cancel_btn)
        btn_row.addStretch()
        self.start_btn = PrimaryButton("Start Examination", "play")
        self.start_btn.setMinimumHeight(46)
        self.start_btn.clicked.connect(lambda: self.start_requested.emit(self.examination))
        btn_row.addWidget(self.start_btn)
        card.layout_().addLayout(btn_row)

        layout.addWidget(card, alignment=Qt.AlignHCenter)

    def load(self, examination, user_id):
        self.examination = examination
        self.user_id = user_id
        bp = exam_service.get_effective_blueprint(examination, user_id)
        subjects = bp["subjects"]

        self.heading_lbl.setText(f"{examination} MOCK EXAMINATION")

        while self.stats_row.count():
            item = self.stats_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        hours = bp["duration_minutes"] // 60
        mins = bp["duration_minutes"] % 60
        duration_text = f"{hours}h {mins}m" if mins else f"{hours} Hours"
        tiles = [
            DetailTile("DURATION", duration_text),
            DetailTile("QUESTIONS", str(bp["questions"])),
            DetailTile("SUBJECTS", str(len(subjects))),
        ]
        for tile in tiles:
            self.stats_row.addWidget(tile, 1)

        has_questions = bp["questions"] > 0
        self.start_btn.setEnabled(has_questions)
        self.start_btn.setText("Start Examination" if has_questions else "No Questions Available")
        self.start_btn.setToolTip(
            "" if has_questions else "There are no questions available for these subjects.")

        while self.subjects_list_layout.count():
            item = self.subjects_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for s in subjects:
            row = QHBoxLayout()
            row.setSpacing(10)
            dot = QLabel("•")
            dot.setStyleSheet("color: #F97316; font-weight: 900; font-size: 13px;")
            row.addWidget(dot)
            lbl = QLabel(s)
            lbl.setStyleSheet(f"color: {c('text')}; font-size: 13.5px;")
            row.addWidget(lbl)
            row.addStretch()
            self.subjects_list_layout.addLayout(row)

        rules = exam_service.get_scoring_rules(examination)
        timing = exam_service.get_timing_rules(examination)
        if rules["negative_marking"]:
            ratio = rules["negative_mark_ratio"]
            scoring_text = (
                f"Scoring: +1 mark for a correct answer and -{ratio:g} mark "
                "for each wrong answer. Unanswered questions are not penalized.")
        else:
            scoring_text = "Scoring: +1 mark for a correct answer. Wrong and unanswered answers receive 0 marks."
        timeout_text = (
            "Time expires: the examination is submitted automatically; unanswered questions receive 0 marks."
            if timing["auto_submit_on_timeout"] else
            "Time expires: the examination will stop and keep your saved progress.")
        self.rules_label.setText(f"{scoring_text}\n{timeout_text}")
