"""Practice instruction/setup-confirmation screen shown between choosing
practice filters and actually seeing the first question."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QGridLayout

from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.live_theme import c

INSTRUCTIONS = [
    "Answer each question carefully — you can change your answer before moving on.",
    "You can move freely between questions using Previous and Next.",
    "Bookmark difficult questions to review them later from the Bookmarks page.",
    "Your progress is saved automatically, and you can quit at any time.",
]


class PracticeInstructionPage(QWidget):
    start_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = None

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
        card.setMaximumWidth(620)

        self.title_lbl = QLabel("PRACTICE")
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setStyleSheet(f"font-size: 20px; font-weight: 800; color: {c('text')}; letter-spacing: 0.5px;")
        card.layout_().addWidget(self.title_lbl)

        self.sub_lbl = QLabel("Get ready to test your knowledge.")
        self.sub_lbl.setAlignment(Qt.AlignCenter)
        self.sub_lbl.setObjectName("MutedLabel")
        card.layout_().addWidget(self.sub_lbl)
        card.layout_().addSpacing(10)

        self.details_grid = QGridLayout()
        self.details_grid.setSpacing(10)
        card.layout_().addLayout(self.details_grid)
        card.layout_().addSpacing(14)

        instr_title = QLabel("Instructions")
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
        quit_btn = SecondaryButton("Quit")
        quit_btn.clicked.connect(self.quit_requested.emit)
        btn_row.addWidget(quit_btn)
        btn_row.addStretch()
        start_btn = PrimaryButton("Start Practice", "play")
        start_btn.clicked.connect(self.start_requested.emit)
        btn_row.addWidget(start_btn)
        card.layout_().addLayout(btn_row)

        layout.addWidget(card, alignment=Qt.AlignHCenter)

    def load_config(self, config):
        """Populates the dynamic detail rows from the actual resolved
        practice configuration (subject, count, difficulty, mode)."""
        self.config = config
        subject = config.get("subject") or "Mixed Subjects"
        self.title_lbl.setText(f"{subject.upper()} PRACTICE")

        while self.details_grid.count():
            item = self.details_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        rows = [
            ("Questions", str(config.get("count", "—"))),
            ("Subject", subject),
            ("Difficulty", config.get("difficulty") or "Mixed"),
            ("Mode", "Instant Feedback" if config.get("feedback_mode") == "instant" else "Feedback at End"),
        ]
        for i, (label, value) in enumerate(rows):
            l = QLabel(label)
            l.setObjectName("MutedLabel")
            v = QLabel(value)
            v.setStyleSheet(f"font-weight: 700; color: {c('text')}; font-size: 13px;")
            self.details_grid.addWidget(l, i, 0)
            self.details_grid.addWidget(v, i, 1)
