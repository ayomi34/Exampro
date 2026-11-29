"""Practice instruction/setup-confirmation screen shown between choosing
practice filters and actually seeing the first question."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea

from app.ui.components.cards import Card, DetailTile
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

        self.title_lbl = QLabel("PRACTICE")
        self.title_lbl.setAlignment(Qt.AlignCenter)
        self.title_lbl.setStyleSheet(
            f"font-size: 24px; font-weight: 800; color: {c('text')}; letter-spacing: 0.5px;")
        card.layout_().addWidget(self.title_lbl)

        self.sub_lbl = QLabel("Get ready to test your knowledge.")
        self.sub_lbl.setAlignment(Qt.AlignCenter)
        self.sub_lbl.setObjectName("MutedLabel")
        card.layout_().addWidget(self.sub_lbl)
        card.layout_().addSpacing(6)

        self.details_row = QHBoxLayout()
        self.details_row.setSpacing(14)
        card.layout_().addLayout(self.details_row)
        card.layout_().addSpacing(6)

        instr_title = QLabel("Instructions")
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
        quit_btn = SecondaryButton("Quit")
        quit_btn.setMinimumHeight(46)
        quit_btn.clicked.connect(self.quit_requested.emit)
        btn_row.addWidget(quit_btn)
        btn_row.addStretch()
        start_btn = PrimaryButton("Start Practice", "play")
        start_btn.setMinimumHeight(46)
        start_btn.clicked.connect(self.start_requested.emit)
        btn_row.addWidget(start_btn)
        card.layout_().addLayout(btn_row)

        layout.addWidget(card, alignment=Qt.AlignHCenter)

    def load_config(self, config):
        """Populates the dynamic detail tiles from the actual resolved
        practice configuration (subject, count, difficulty, mode)."""
        self.config = config
        subject = config.get("subject") or "Mixed Subjects"
        self.title_lbl.setText(f"{subject.upper()} PRACTICE")

        while self.details_row.count():
            item = self.details_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        tiles = [
            DetailTile("QUESTIONS", str(config.get("count", "—"))),
            DetailTile("SUBJECT", subject),
            DetailTile("DIFFICULTY", config.get("difficulty") or "Mixed"),
            DetailTile("MODE", "Instant Feedback"
                       if config.get("feedback_mode") == "instant"
                       else "Feedback at End"),
        ]
        for tile in tiles:
            self.details_row.addWidget(tile, 1)
