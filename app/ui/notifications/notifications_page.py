from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea

from app.services.notification_service import get_notifications, mark_all_read
from app.ui.components.cards import Card
from app.ui.components.buttons import GhostButton
from app.ui.components.empty_state import EmptyState
from app.utils.helpers import time_ago
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c, neutral_tint_bg
from PySide6.QtCore import QSize


class NotificationsPage(QWidget):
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
        self.layout_.setSpacing(14)
        self.layout_.setAlignment(Qt.AlignTop)

        header_row = QHBoxLayout()
        title = QLabel("Notifications")
        title.setObjectName("PageTitle")
        header_row.addWidget(title)
        header_row.addStretch()
        mark_btn = GhostButton("Mark all as read")
        mark_btn.clicked.connect(self._mark_all_read)
        header_row.addWidget(mark_btn)
        self.layout_.addLayout(header_row)

    def refresh(self, user_id):
        self.user_id = user_id
        while self.layout_.count() > 1:
            item = self.layout_.takeAt(1)
            if item.widget():
                item.widget().deleteLater()

        notifs = get_notifications(user_id)
        if not notifs:
            self.layout_.addWidget(EmptyState("notifications", "You're all caught up",
                                                "New notifications about your progress and achievements will appear here."))
            return

        for n in notifs:
            card = Card(padding=14)
            row = QHBoxLayout()
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(36, 36)
            icon_lbl.setAlignment(Qt.AlignCenter)
            bg = "rgba(249,115,22,0.12)" if not n.is_read else neutral_tint_bg()
            icon_lbl.setStyleSheet(f"background-color: {bg}; border-radius: 10px;")
            icon_lbl.setPixmap(get_icon(n.icon or "bell", "#F97316").pixmap(QSize(15, 15)))
            row.addWidget(icon_lbl)

            col = QVBoxLayout()
            col.setSpacing(2)
            title_lbl = QLabel(n.title)
            title_lbl.setStyleSheet(f"font-weight: {'800' if not n.is_read else '600'}; "
                                     f"font-size: 13px; color: {c('text')};")
            col.addWidget(title_lbl)
            msg_lbl = QLabel(n.message)
            msg_lbl.setWordWrap(True)
            msg_lbl.setObjectName("MutedLabel")
            col.addWidget(msg_lbl)
            row.addLayout(col, 1)

            time_lbl = QLabel(time_ago(n.created_at))
            time_lbl.setObjectName("MutedLabel")
            row.addWidget(time_lbl, alignment=Qt.AlignTop)

            card.layout_().addLayout(row)
            self.layout_.addWidget(card)

    def _mark_all_read(self):
        if self.user_id:
            mark_all_read(self.user_id)
            self.refresh(self.user_id)
