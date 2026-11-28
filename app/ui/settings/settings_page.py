from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QButtonGroup, QPushButton,
    QScrollArea, QFileDialog,
)

from app.services.settings_service import (
    get_settings, update_setting, reset_progress, clear_question_history, export_data,
)
from app.ui.components.cards import Card
from app.ui.components.buttons import SecondaryButton, DangerButton
from app.ui.components.modal import ConfirmDialog
from app.ui.components.toast import show_toast


class ThemeTile(QPushButton):
    def __init__(self, label, icon_name, parent=None):
        super().__init__(label, parent)
        self.setObjectName("ThemeTile")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(56)


class SettingsPage(QWidget):
    theme_changed = Signal(str)
    logout_requested = Signal()
    change_password_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 24, 28, 28)
        layout.setSpacing(20)
        layout.setAlignment(Qt.AlignTop)

        title = QLabel("Settings")
        title.setObjectName("PageTitle")
        layout.addWidget(title)

        # ---- Appearance ----
        layout.addWidget(self._section_label("Appearance"))
        appearance_card = Card(padding=20)
        theme_row = QHBoxLayout()
        self.theme_group = QButtonGroup(self)
        self.theme_tiles = {}
        for key, label, icon_name in [("light", "Light Mode", "sun"),
                                       ("dark", "Dark Mode", "moon"),
                                       ("system", "System Default", "desktop")]:
            tile = ThemeTile(label, icon_name)
            tile.clicked.connect(lambda checked, k=key: self._set_theme(k))
            self.theme_group.addButton(tile)
            self.theme_tiles[key] = tile
            theme_row.addWidget(tile)
        appearance_card.layout_().addLayout(theme_row)
        layout.addWidget(appearance_card)

        # ---- Practice ----
        layout.addWidget(self._section_label("Practice"))
        practice_card = Card(padding=20)
        self.instant_feedback_chk = self._toggle_row(practice_card, "Instant Answer Feedback",
                                                       "instant_feedback")
        self.sound_chk = self._toggle_row(practice_card, "Sound Effects", "sound_effects")
        self.auto_next_chk = self._toggle_row(practice_card, "Auto Next Question", "auto_next_question")
        self.show_explanations_chk = self._toggle_row(practice_card, "Show Explanations",
                                                        "show_explanations")
        layout.addWidget(practice_card)

        # ---- Notifications ----
        layout.addWidget(self._section_label("Notifications"))
        notif_card = Card(padding=20)
        self.daily_reminder_chk = self._toggle_row(notif_card, "Daily Reminder", "daily_reminder")
        self.streak_reminder_chk = self._toggle_row(notif_card, "Study Streak Reminder",
                                                      "streak_reminder")
        self.exam_reminder_chk = self._toggle_row(notif_card, "Exam Reminder", "exam_reminder")
        layout.addWidget(notif_card)

        # ---- Data ----
        layout.addWidget(self._section_label("Data"))
        data_card = Card(padding=20)
        export_btn = SecondaryButton("Export Data", "download")
        export_btn.clicked.connect(self._export_data)
        data_card.layout_().addWidget(export_btn)

        reset_btn = DangerButton("Reset Progress", "refresh")
        reset_btn.clicked.connect(self._reset_progress)
        data_card.layout_().addWidget(reset_btn)

        clear_btn = DangerButton("Clear Question History", "trash")
        clear_btn.clicked.connect(self._clear_history)
        data_card.layout_().addWidget(clear_btn)
        layout.addWidget(data_card)

        # ---- Account ----
        layout.addWidget(self._section_label("Account"))
        account_card = Card(padding=20)
        pw_btn = SecondaryButton("Change Password", "lock")
        pw_btn.clicked.connect(self.change_password_requested.emit)
        account_card.layout_().addWidget(pw_btn)
        logout_btn = DangerButton("Logout", "logout")
        logout_btn.clicked.connect(self.logout_requested.emit)
        account_card.layout_().addWidget(logout_btn)
        layout.addWidget(account_card)

    def _section_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("SectionTitle")
        return lbl

    def _toggle_row(self, card, label_text, field):
        row = QHBoxLayout()
        lbl = QLabel(label_text)
        # No explicit color: it inherits the theme-aware default text color
        # from the global QWidget rule, so it stays correct across
        # Light/Dark Mode without needing to be rebuilt (this row is only
        # ever constructed once, in __init__).
        lbl.setStyleSheet("font-size: 13px;")
        row.addWidget(lbl)
        row.addStretch()
        chk = QCheckBox()
        chk.stateChanged.connect(lambda state, f=field: self._on_toggle(f, state))
        row.addWidget(chk)
        card.layout_().addLayout(row)
        return chk

    def _on_toggle(self, field, state):
        if self._loading or not self.user_id:
            return
        update_setting(self.user_id, field, bool(state))

    def refresh(self, user_id):
        self.user_id = user_id
        self._loading = True
        s = get_settings(user_id)
        self.theme_tiles.get(s.theme_mode, self.theme_tiles["light"]).setChecked(True)
        self.instant_feedback_chk.setChecked(s.instant_feedback)
        self.sound_chk.setChecked(s.sound_effects)
        self.auto_next_chk.setChecked(s.auto_next_question)
        self.show_explanations_chk.setChecked(s.show_explanations)
        self.daily_reminder_chk.setChecked(s.daily_reminder)
        self.streak_reminder_chk.setChecked(s.streak_reminder)
        self.exam_reminder_chk.setChecked(s.exam_reminder)
        self._loading = False

    def _set_theme(self, mode):
        update_setting(self.user_id, "theme_mode", mode)
        self.theme_changed.emit(mode)

    def _export_data(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Data", "exampro_export.json",
                                               "JSON Files (*.json)")
        if not path:
            return
        try:
            export_data(self.user_id, path)
            show_toast(self.window(), "Your data has been exported successfully.", "success")
        except Exception:
            show_toast(self.window(), "Could not export data.", "error")

    def _reset_progress(self):
        ok = ConfirmDialog.ask(
            self, "Reset Progress",
            "This permanently deletes all your practice sessions, mock exam attempts, and "
            "bookmarks. Your account will remain, but all progress will be lost. Continue?",
            confirm_text="Reset Progress", cancel_text="Cancel", danger=True)
        if ok:
            reset_progress(self.user_id)
            show_toast(self.window(), "Your progress has been reset.", "success")

    def _clear_history(self):
        ok = ConfirmDialog.ask(
            self, "Clear Question History",
            "This will remove your practice session history. Mock exam attempts are kept. Continue?",
            confirm_text="Clear History", cancel_text="Cancel", danger=True)
        if ok:
            clear_question_history(self.user_id)
            show_toast(self.window(), "Question history cleared.", "success")
