from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit

from app.services import auth_service
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.live_theme import c


class ChangePasswordDialog(QDialog):
    def __init__(self, user_id, parent=None):
        super().__init__(parent)
        self.user_id = user_id
        self.setWindowTitle("Change Password")
        self.setFixedWidth(400)
        self.setStyleSheet(f"QDialog {{ background-color: {c('surface')}; border-radius: 14px; }}")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 22)
        layout.setSpacing(10)

        title = QLabel("Change Password")
        title.setStyleSheet(f"font-size: 16px; font-weight: 800; color: {c('text')};")
        layout.addWidget(title)

        layout.addWidget(self._label("Current Password"))
        self.current_input = QLineEdit()
        self.current_input.setEchoMode(QLineEdit.Password)
        self.current_input.setMinimumHeight(40)
        layout.addWidget(self.current_input)

        layout.addWidget(self._label("New Password"))
        self.new_input = QLineEdit()
        self.new_input.setEchoMode(QLineEdit.Password)
        self.new_input.setMinimumHeight(40)
        layout.addWidget(self.new_input)

        layout.addWidget(self._label("Confirm New Password"))
        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(QLineEdit.Password)
        self.confirm_input.setMinimumHeight(40)
        layout.addWidget(self.confirm_input)

        self.error_lbl = QLabel("")
        self.error_lbl.setObjectName("FieldError")
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        layout.addWidget(self.error_lbl)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = SecondaryButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        save_btn = PrimaryButton("Update Password")
        save_btn.clicked.connect(self._submit)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def _submit(self):
        try:
            auth_service.change_password(
                self.user_id, self.current_input.text(),
                self.new_input.text(), self.confirm_input.text())
            self.accept()
        except auth_service.AuthError as e:
            self.error_lbl.setText(str(e))
            self.error_lbl.show()
