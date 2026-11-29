"""Top header bar shown above the main content area."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QLineEdit, QMenu,
)

from app.ui.components.buttons import IconButton
from app.ui.components.avatar import Avatar
from app.utils.icons import icon as get_icon
from app.utils.helpers import greeting_for_hour
from app.utils.live_theme import c


class TopHeader(QWidget):
    search_changed = Signal(str)
    search_activated = Signal(str)
    search_result_chosen = Signal(str, str)   # kind, value
    notifications_clicked = Signal()
    profile_clicked = Signal()
    settings_clicked = Signal()
    logout_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TopHeader")
        # See Sidebar.__init__ for why this is required: a plain QWidget
        # ignores stylesheet background-color without this attribute.
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedHeight(78)

        root = QHBoxLayout(self)
        root.setContentsMargins(28, 14, 28, 14)
        root.setSpacing(16)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.greeting_lbl = QLabel("Good morning, Student")
        self.greeting_lbl.setObjectName("HeaderGreeting")
        text_col.addWidget(self.greeting_lbl)
        self.subtitle_lbl = QLabel("Ready to improve your score today?")
        self.subtitle_lbl.setObjectName("HeaderSubtitle")
        text_col.addWidget(self.subtitle_lbl)
        root.addLayout(text_col)
        root.addStretch()

        self.sync_lbl = QLabel("Cloud: Checking…")
        self.sync_lbl.setObjectName("SyncStatusLabel")
        self.sync_lbl.setToolTip(
            "Local SQLite stays available offline. Cloud changes retry in the background.")
        root.addWidget(self.sync_lbl)

        self.search_box = QLineEdit()
        self.search_box.setObjectName("SearchBox")
        self.search_box.setPlaceholderText("Search questions, subjects, topics...")
        self.search_box.setFixedWidth(280)
        self.search_box.setFixedHeight(38)
        self.search_icon_action = self.search_box.addAction(
            get_icon("search", c("muted")), QLineEdit.LeadingPosition)
        self.search_box.textChanged.connect(self.search_changed.emit)
        self.search_box.returnPressed.connect(lambda: self.search_activated.emit(self.search_box.text()))
        root.addWidget(self.search_box)

        self.search_menu = QMenu(self)

        self.notif_btn = IconButton("notifications", c("text"), "Notifications")
        self.notif_btn.clicked.connect(self.notifications_clicked.emit)
        root.addWidget(self.notif_btn)

        self.notif_badge = QLabel("", self.notif_btn)
        self.notif_badge.setObjectName("NotifBadge")
        self.notif_badge.setAlignment(Qt.AlignCenter)
        self.notif_badge.setFixedSize(16, 16)
        self.notif_badge.move(24, 2)
        self.notif_badge.hide()

        profile_wrap = QWidget()
        profile_row = QHBoxLayout(profile_wrap)
        profile_row.setContentsMargins(4, 0, 4, 0)
        profile_row.setSpacing(8)
        self.avatar = Avatar("Student", 38)
        profile_row.addWidget(self.avatar)
        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        self.name_lbl = QLabel("Student")
        self.name_lbl.setStyleSheet("font-weight: 700; font-size: 12.5px;")
        name_col.addWidget(self.name_lbl)
        self.role_lbl = QLabel("Student")
        self.role_lbl.setObjectName("MutedLabel")
        name_col.addWidget(self.role_lbl)
        profile_row.addLayout(name_col)

        # Clearly-visible dropdown trigger in both themes — re-tinted by
        # apply_theme() whenever the user switches Light/Dark Mode, since a
        # qtawesome icon is a baked pixmap that a stylesheet swap alone
        # cannot recolor.
        self.menu_btn = IconButton("chevron-down", c("muted"), "More options", size=26)
        profile_row.addWidget(self.menu_btn)
        root.addWidget(profile_wrap)

        self.menu = QMenu(self)
        self.menu.addAction("View Profile", self.profile_clicked.emit)
        self.menu.addAction("Settings", self.settings_clicked.emit)
        self.menu.addSeparator()
        self.menu.addAction("Logout", self.logout_clicked.emit)
        self.menu_btn.clicked.connect(self._open_menu)
        self.avatar.mousePressEvent = lambda e: self._open_menu()

    def apply_theme(self, mode=None):
        """Re-tint icons that were baked as static pixmaps at construction
        time and therefore don't follow a plain stylesheet reload — this is
        what keeps the top-right dropdown arrow and notification icon
        visible after switching Light/Dark Mode."""
        self.search_icon_action.setIcon(get_icon("search", c("muted")))
        self.notif_btn.set_color(c("text"))
        self.menu_btn.set_color(c("muted"))

    def _open_menu(self):
        self.menu.exec(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomRight()))

    def show_search_suggestions(self, results):
        self.search_menu.clear()
        has_any = False
        subjects = results.get("subjects", [])
        topics = results.get("topics", [])
        questions = results.get("questions", [])
        history = results.get("history", [])

        if subjects:
            has_any = True
            self.search_menu.addSection("Subjects")
            for s in subjects[:5]:
                act = self.search_menu.addAction(s)
                act.triggered.connect(lambda checked=False, v=s: self.search_result_chosen.emit("subject", v))
        if topics:
            has_any = True
            self.search_menu.addSection("Topics")
            for t in topics[:5]:
                act = self.search_menu.addAction(t)
                act.triggered.connect(lambda checked=False, v=t: self.search_result_chosen.emit("topic", v))
        if questions:
            has_any = True
            self.search_menu.addSection("Questions")
            for q in questions[:4]:
                text = (q.question_text[:60] + "…") if len(q.question_text) > 60 else q.question_text
                act = self.search_menu.addAction(f"{q.subject}: {text}")
                act.triggered.connect(lambda checked=False, v=q.subject: self.search_result_chosen.emit("subject", v))
        if history:
            has_any = True
            self.search_menu.addSection("History")
            for h in history[:4]:
                act = self.search_menu.addAction(f"{h['exam']} • {h['subject']} — {h['score']}%")
                act.setEnabled(False)

        if not has_any:
            act = self.search_menu.addAction("No matching results")
            act.setEnabled(False)

        self.search_menu.exec(self.search_box.mapToGlobal(self.search_box.rect().bottomLeft()))

    def set_user(self, full_name, examination="Student"):
        self.greeting_lbl.setText(f"{greeting_for_hour()}, {full_name.split(' ')[0]}")
        self.name_lbl.setText(full_name)
        self.role_lbl.setText(f"{examination} Candidate")
        self.avatar.set_name(full_name)

    def set_unread_count(self, count):
        if count > 0:
            self.notif_badge.setText(str(min(count, 9)) if count < 10 else "9+")
            self.notif_badge.show()
        else:
            self.notif_badge.hide()

    def set_sync_status(self, status, details=None):
        """Keep sync feedback subtle; the offline app never needs a modal."""
        labels = {
            "syncing": ("Syncing…", "#F97316"),
            "synced": ("Synced", "#16A34A"),
            "offline": ("Offline", "#667085"),
            "disabled": ("Cloud off", "#667085"),
            "unauthenticated": ("Cloud sign-in needed", "#B54708"),
            "confirmation_required": ("Confirm email", "#B54708"),
            "auth_failed": ("Cloud unavailable", "#B42318"),
            "identity_conflict": ("Cloud account conflict", "#B42318"),
            "account_suspended": ("Account suspended", "#B42318"),
            "account_pending": ("Account pending", "#B54708"),
            "error": ("Sync issue", "#B42318"),
        }
        text, color = labels.get(status, ("Offline", "#667085"))
        self.sync_lbl.setText(f"Cloud: {text}")
        self.sync_lbl.setStyleSheet(f"color: {color}; font-size: 11px; font-weight: 700;")
        if details and details.get("error"):
            self.sync_lbl.setToolTip(
                f"{details['error']}\nLocal SQLite remains available; retrying automatically.")
        else:
            self.sync_lbl.setToolTip(
                "Local SQLite stays available offline. Cloud changes retry in the background.")
