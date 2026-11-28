"""Mock Exam Instruction Page — a real, separate page in the navigation
flow between selecting an examination and actually starting it. Shows the
duration/questions/subjects breakdown and the full examination
instructions, dynamically generated from the selected mock exam."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QGridLayout

from app.services import exam_service
from app.ui.components.cards import Card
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
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 40, 28, 28)
        layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        layout.setSpacing(18)

        card = Card(padding=32)
        card.setMaximumWidth(640)

        self.heading_lbl = QLabel("MOCK EXAMINATION")
        self.heading_lbl.setAlignment(Qt.AlignCenter)
        self.heading_lbl.setStyleSheet(
            f"font-size: 20px; font-weight: 800; color: {c('text')}; letter-spacing: 0.5px;")
        card.layout_().addWidget(self.heading_lbl)
        card.layout_().addSpacing(14)

        self.stats_grid = QGridLayout()
        self.stats_grid.setSpacing(18)
        card.layout_().addLayout(self.stats_grid)
        card.layout_().addSpacing(12)

        self.subjects_label = QLabel("Subjects")
        self.subjects_label.setObjectName("SectionTitle")
        card.layout_().addWidget(self.subjects_label)
        self.subjects_list_layout = QVBoxLayout()
        self.subjects_list_layout.setSpacing(4)
        card.layout_().addLayout(self.subjects_list_layout)

        self.rules_label = QLabel("")
        self.rules_label.setWordWrap(True)
        self.rules_label.setObjectName("ExamRulesLabel")
        card.layout_().addWidget(self.rules_label)
        card.layout_().addSpacing(14)

        instr_title = QLabel("Examination Instructions")
        instr_title.setObjectName("SectionTitle")
        card.layout_().addWidget(instr_title)
        for text in INSTRUCTIONS:
            row = QHBoxLayout()
            dot = QLabel("•")
            dot.setStyleSheet("color: #F97316; font-weight: 900;")
            row.addWidget(dot, alignment=Qt.AlignTop)
            lbl = QLabel(text)
            lbl.setWordWrap(True)
            lbl.setStyleSheet(f"font-size: 12.5px; color: {c('text')};")
            row.addWidget(lbl, 1)
            card.layout_().addLayout(row)

        card.layout_().addSpacing(18)
        btn_row = QHBoxLayout()
        cancel_btn = SecondaryButton("Cancel")
        cancel_btn.clicked.connect(self.cancel_requested.emit)
        btn_row.addWidget(cancel_btn)
        btn_row.addStretch()
        self.start_btn = PrimaryButton("Start Examination", "play")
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

        while self.stats_grid.count():
            item = self.stats_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        hours = bp["duration_minutes"] // 60
        mins = bp["duration_minutes"] % 60
        duration_text = f"{hours}h {mins}m" if mins else f"{hours} Hours"
        for i, (label, value) in enumerate(
            [("Duration", duration_text), ("Questions", str(bp["questions"])),
             ("Subjects", str(len(subjects)))]):
            l = QLabel(label)
            l.setObjectName("MutedLabel")
            v = QLabel(value)
            v.setStyleSheet(f"font-weight: 800; font-size: 15px; color: {c('text')};")
            self.stats_grid.addWidget(l, 0, i)
            self.stats_grid.addWidget(v, 1, i)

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
            dot = QLabel("•")
            dot.setStyleSheet("color: #F97316; font-weight: 900;")
            row.addWidget(dot)
            lbl = QLabel(s)
            lbl.setStyleSheet(f"color: {c('text')}; font-size: 13px;")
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
