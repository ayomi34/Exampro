from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QScrollArea, QLineEdit,
)

from app.database.db import get_session
from app.repositories.repo import UserRepository, AchievementRepository
from app.services.onboarding_service import get_profile
from app.services.stats_service import dashboard_stats
from app.services.achievement_service import evaluate_achievements
from app.services import auth_service
from app.ui.components.avatar import Avatar
from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton, DangerButton
from app.ui.components.toast import show_toast
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c
from app.utils.layout_helpers import clear_layout
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QGridLayout as _QGridLayout


class ProfilePage(QWidget):
    change_password_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        self.layout_ = QVBoxLayout(content)
        self.layout_.setContentsMargins(28, 24, 28, 28)
        self.layout_.setSpacing(20)
        self.layout_.setAlignment(Qt.AlignTop)

        title = QLabel("Profile")
        title.setObjectName("PageTitle")
        self.layout_.addWidget(title)

        self.header_card = Card(padding=24)
        self.layout_.addWidget(self.header_card)

        self.stats_grid = QGridLayout()
        self.stats_grid.setSpacing(16)
        self.layout_.addLayout(self.stats_grid)

        detail_title = QLabel("Preparation Details")
        detail_title.setObjectName("SectionTitle")
        self.layout_.addWidget(detail_title)
        self.detail_card = Card(padding=20)
        self.layout_.addWidget(self.detail_card)

        ach_title = QLabel("Achievements")
        ach_title.setObjectName("SectionTitle")
        self.layout_.addWidget(ach_title)
        self.achievements_grid = _QGridLayout()
        self.achievements_grid.setSpacing(14)
        self.layout_.addLayout(self.achievements_grid)

        btn_row = QHBoxLayout()
        edit_btn = SecondaryButton("Edit Profile", "edit")
        edit_btn.clicked.connect(self._edit_profile)
        btn_row.addWidget(edit_btn)

        pw_btn = SecondaryButton("Change Password", "lock")
        pw_btn.clicked.connect(self.change_password_requested.emit)
        btn_row.addWidget(pw_btn)

        btn_row.addStretch()
        self.layout_.addLayout(btn_row)

    def refresh(self, user):
        self.user = user
        profile = get_profile(user.id)
        stats = dashboard_stats(user.id)

        hl = self.header_card.layout_()
        clear_layout(hl)
        row = QHBoxLayout()
        avatar = Avatar(user.full_name, 72)
        row.addWidget(avatar)
        col = QVBoxLayout()
        name_lbl = QLabel(user.full_name)
        name_lbl.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {c('text')};")
        col.addWidget(name_lbl)
        email_lbl = QLabel(user.email)
        email_lbl.setObjectName("MutedLabel")
        col.addWidget(email_lbl)
        exam_lbl = QLabel(f"{profile.examination} Candidate")
        exam_lbl.setStyleSheet("color: #F97316; font-weight: 700; font-size: 12px;")
        col.addWidget(exam_lbl)
        row.addLayout(col)
        row.addStretch()
        hl.addLayout(row)

        clear_layout(self.stats_grid)
        stat_items = [
            ("Current Streak", f"{stats['study_streak']} days"),
            ("Total Questions", f"{profile.total_questions:,}"),
            ("Average Score", f"{stats['average_score']}%"),
            ("Mock Exams", f"{stats['mock_exams_completed']}"),
        ]
        for i, (label, value) in enumerate(stat_items):
            stat_card = Card(padding=16)
            v = QLabel(value)
            v.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {c('text')};")
            stat_card.layout_().addWidget(v)
            l = QLabel(label)
            l.setObjectName("MutedLabel")
            stat_card.layout_().addWidget(l)
            self.stats_grid.addWidget(stat_card, 0, i)

        dl = self.detail_card.layout_()
        clear_layout(dl)
        details = [
            ("Examination Preference", profile.examination),
            ("Subjects", ", ".join(profile.subjects) if profile.subjects else "Not set"),
            ("Study Goal", profile.study_goal),
            ("Daily Target", f"{profile.daily_target} questions/day"),
        ]
        for label, value in details:
            row = QHBoxLayout()
            l = QLabel(label)
            l.setObjectName("MutedLabel")
            l.setMinimumWidth(180)
            row.addWidget(l)
            v = QLabel(value)
            v.setWordWrap(True)
            v.setStyleSheet(f"font-weight: 600; color: {c('text')}; font-size: 12.5px;")
            row.addWidget(v, 1)
            dl.addLayout(row)

        self._clear(self.achievements_grid)
        evaluate_achievements(user.id)
        achievements = AchievementRepository(get_session()).for_user(user.id)
        for i, a in enumerate(achievements):
            card = Card(padding=14)
            row = QHBoxLayout()
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(38, 38)
            icon_lbl.setAlignment(Qt.AlignCenter)
            bg = "rgba(249,115,22,0.14)" if a.unlocked else "rgba(11,31,58,0.05)"
            color = "#F97316" if a.unlocked else "#94A3B8"
            icon_lbl.setStyleSheet(f"background-color: {bg}; border-radius: 10px;")
            icon_lbl.setPixmap(get_icon(a.icon or "award", color).pixmap(QSize(17, 17)))
            row.addWidget(icon_lbl)
            col = QVBoxLayout()
            col.setSpacing(1)
            title_lbl = QLabel(a.title)
            title_lbl.setStyleSheet(
                f"font-weight: 700; font-size: 12.5px; color: {c('text') if a.unlocked else c('muted')};")
            col.addWidget(title_lbl)
            desc_lbl = QLabel(a.description if a.unlocked else "Locked")
            desc_lbl.setWordWrap(True)
            desc_lbl.setObjectName("MutedLabel")
            col.addWidget(desc_lbl)
            row.addLayout(col, 1)
            card.layout_().addLayout(row)
            self.achievements_grid.addWidget(card, i // 3, i % 3)

    def _clear(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _edit_profile(self):
        show_toast(self.window(), "Use Settings to update your preferences.", "info")
