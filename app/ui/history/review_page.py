from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame

from app.database.db import get_session
from app.repositories.repo import SessionRepository
from app.ui.components.buttons import GhostButton
from app.ui.components.cards import Card
from app.utils.live_theme import c


class ReviewAnswersPage(QWidget):
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        header = QFrame()
        header.setObjectName("TopHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(28, 16, 28, 16)
        back_btn = GhostButton("←  Back")
        back_btn.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(back_btn)
        self.title_lbl = QLabel("Review Answers")
        self.title_lbl.setObjectName("PageTitle")
        header_layout.addWidget(self.title_lbl)
        header_layout.addStretch()
        outer.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll, 1)
        content = QWidget()
        scroll.setWidget(content)
        self.layout_ = QVBoxLayout(content)
        self.layout_.setContentsMargins(28, 22, 28, 28)
        self.layout_.setSpacing(14)
        self.layout_.setAlignment(Qt.AlignTop)

    def load(self, kind, obj_id):
        db = get_session()
        repo = SessionRepository(db)
        while self.layout_.count():
            item = self.layout_.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if kind == "exam":
            attempt = repo.attempt_by_id(obj_id)
            answers = repo.answers_for_attempt(obj_id)
            self.title_lbl.setText(f"Review — {attempt.examination} Mock Exam")
        else:
            session = repo.session_by_id(obj_id)
            answers = repo.answers_for_session(obj_id)
            self.title_lbl.setText(f"Review — {session.examination} {session.subject} Practice")

        for i, ans in enumerate(answers, start=1):
            q = ans.question
            if not q:
                continue
            card = Card(padding=18)
            top_row = QHBoxLayout()
            num_lbl = QLabel(f"Question {i}")
            num_lbl.setStyleSheet(f"font-weight: 700; color: {c('muted')}; font-size: 11.5px;")
            top_row.addWidget(num_lbl)
            top_row.addStretch()
            status_lbl = QLabel("✓ Correct" if ans.is_correct else "✗ Incorrect")
            status_lbl.setStyleSheet(
                f"font-weight: 800; font-size: 11.5px; color: {c('success') if ans.is_correct else c('danger')};")
            top_row.addWidget(status_lbl)
            card.layout_().addLayout(top_row)

            q_lbl = QLabel(q.question_text)
            q_lbl.setWordWrap(True)
            q_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {c('text')};")
            card.layout_().addWidget(q_lbl)

            options = {"A": q.option_a, "B": q.option_b, "C": q.option_c, "D": q.option_d}
            for letter, text in options.items():
                row = QHBoxLayout()
                tag = ""
                color = c("text")
                if letter == q.correct_answer:
                    tag = "  ✓ Correct answer"
                    color = c("success")
                elif letter == ans.selected_option and not ans.is_correct:
                    tag = "  ✗ Your answer"
                    color = c("danger")
                lbl = QLabel(f"{letter}. {text}{tag}")
                lbl.setStyleSheet(f"color: {color}; font-size: 12.5px; "
                                   f"font-weight: {'700' if tag else '400'};")
                lbl.setWordWrap(True)
                row.addWidget(lbl)
                card.layout_().addLayout(row)

            if q.explanation:
                exp = QLabel(f"Explanation: {q.explanation}")
                exp.setWordWrap(True)
                exp.setObjectName("ExplanationBox")
                card.layout_().addWidget(exp)

            self.layout_.addWidget(card)
