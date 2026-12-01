from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea

from app.database.db import get_session
from app.repositories.repo import BookmarkRepository
from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, GhostButton
from app.ui.components.empty_state import EmptyState
from app.ui.components.math_label import MathLabel
from app.ui.components.toast import show_toast
from app.utils.helpers import format_date
from app.utils.live_theme import c


class BookmarksPage(QWidget):
    practice_question = Signal(int)   # question id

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
        self.layout_ = QVBoxLayout(content)
        self.layout_.setContentsMargins(28, 24, 28, 28)
        self.layout_.setSpacing(16)
        self.layout_.setAlignment(Qt.AlignTop)

        title = QLabel("Saved Questions")
        title.setObjectName("PageTitle")
        self.layout_.addWidget(title)
        sub = QLabel("Questions you've bookmarked for extra review.")
        sub.setObjectName("PageSubtitle")
        self.layout_.addWidget(sub)

    def refresh(self, user_id):
        self.user_id = user_id
        while self.layout_.count() > 2:
            item = self.layout_.takeAt(2)
            if item.widget():
                item.widget().deleteLater()

        db = get_session()
        bookmarks = BookmarkRepository(db).for_user(user_id)

        if not bookmarks:
            empty = EmptyState("bookmarks", "No saved questions yet",
                                "Bookmark difficult questions during practice to review them here later.")
            self.layout_.addWidget(empty)
            return

        for b in bookmarks:
            q = b.question
            card = Card(padding=16)
            top_row = QHBoxLayout()
            meta = QLabel(f"{q.examination} • {q.subject} • {q.topic or 'General'} • {q.difficulty}")
            meta.setObjectName("MutedLabel")
            top_row.addWidget(meta)
            top_row.addStretch()
            date_lbl = QLabel(format_date(b.created_at))
            date_lbl.setObjectName("MutedLabel")
            top_row.addWidget(date_lbl)
            card.layout_().addLayout(top_row)

            q_lbl = MathLabel(q.question_text)
            q_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 600; color: {c('text')};")
            card.layout_().addWidget(q_lbl)

            btn_row = QHBoxLayout()
            practice_btn = PrimaryButton("Practice", "play")
            practice_btn.clicked.connect(lambda checked=False, qid=q.id: self.practice_question.emit(qid))
            btn_row.addWidget(practice_btn)

            remove_btn = GhostButton("Remove Bookmark", "trash")
            remove_btn.clicked.connect(lambda checked=False, bid=b.id: self._remove(bid))
            btn_row.addWidget(remove_btn)
            btn_row.addStretch()
            card.layout_().addLayout(btn_row)

            self.layout_.addWidget(card)

    def _remove(self, bookmark_id):
        db = get_session()
        BookmarkRepository(db).remove(bookmark_id)
        show_toast(self.window(), "Bookmark removed.", "success")
        self.refresh(self.user_id)
