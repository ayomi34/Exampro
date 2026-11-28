from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QCheckBox, QFrame,
)

from app.config import APP_NAME
from app.services import auth_service
from app.ui.components.buttons import PrimaryButton, GhostButton
from app.utils.icons import icon as get_icon


class LoginPage(QWidget):
    login_success = Signal(object)
    register_requested = Signal()
    forgot_password_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # self's background must be set via object name, never via a local
        # widget.setStyleSheet() call — a local stylesheet on an ancestor
        # with styled descendants (the card, its buttons, its field
        # labels) shadows the global stylesheet for those descendants.
        # This is what was previously making the Login button and field
        # labels render incorrectly. See styles/theme.py's #AuthPageBg /
        # #Card rules for the safe pattern.
        self.setObjectName("AuthPageBg")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("Card")   # reuses the app's existing themed card style
        card.setFixedWidth(420)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(36, 36, 36, 32)
        card_layout.setSpacing(6)

        back_btn = GhostButton("←  Back", None)
        back_btn.clicked.connect(self.back_requested.emit)
        card_layout.addWidget(back_btn, alignment=Qt.AlignLeft)

        title = QLabel("Welcome back")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #172033;")
        card_layout.addWidget(title)
        sub = QLabel(f"Log in to continue practicing on {APP_NAME}")
        sub.setStyleSheet("color: #667085; font-size: 12.5px;")
        card_layout.addWidget(sub)
        card_layout.addSpacing(14)

        card_layout.addWidget(self._field_label("Email or Username"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("you@example.com")
        self.email_input.setMinimumHeight(42)
        card_layout.addWidget(self.email_input)

        card_layout.addSpacing(8)
        card_layout.addWidget(self._field_label("Password"))
        pw_row = QHBoxLayout()
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("Enter your password")
        self.password_input.setMinimumHeight(42)
        pw_row.addWidget(self.password_input)
        card_layout.addLayout(pw_row)

        self.error_lbl = QLabel("")
        self.error_lbl.setObjectName("FieldError")
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        card_layout.addWidget(self.error_lbl)

        opts_row = QHBoxLayout()
        self.remember_check = QCheckBox("Remember me")
        opts_row.addWidget(self.remember_check)
        opts_row.addStretch()
        forgot_btn = GhostButton("Forgot password?")
        forgot_btn.clicked.connect(self.forgot_password_requested.emit)
        opts_row.addWidget(forgot_btn)
        card_layout.addLayout(opts_row)

        card_layout.addSpacing(10)
        login_btn = PrimaryButton("Login")
        login_btn.setMinimumHeight(44)
        login_btn.clicked.connect(self._handle_login)
        card_layout.addWidget(login_btn)
        self.password_input.returnPressed.connect(self._handle_login)

        card_layout.addSpacing(14)
        bottom_row = QHBoxLayout()
        bottom_row.setAlignment(Qt.AlignCenter)
        bottom_row.addWidget(QLabel("Don't have an account?"))
        create_btn = GhostButton("Create Account")
        create_btn.clicked.connect(self.register_requested.emit)
        bottom_row.addWidget(create_btn)
        card_layout.addLayout(bottom_row)

        outer.addWidget(card, alignment=Qt.AlignCenter)

    def _field_label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def clear_fields(self):
        self.email_input.clear()
        self.password_input.clear()
        self.error_lbl.hide()

    def _handle_login(self):
        try:
            user = auth_service.login(self.email_input.text(), self.password_input.text())
            self.error_lbl.hide()
            self.login_success.emit(user)
        except auth_service.AuthError as e:
            self.error_lbl.setText(str(e))
            self.error_lbl.show()
