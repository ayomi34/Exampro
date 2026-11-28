from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QFrame

from app.services import auth_service
from app.ui.components.buttons import PrimaryButton, GhostButton


class ForgotPasswordPage(QWidget):
    reset_success = Signal(object)
    login_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # self's background must be set via object name, never via a local
        # widget.setStyleSheet() call — see LoginPage.__init__ for the full
        # explanation.
        self.setObjectName("AuthPageBg")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("Card")   # reuses the app's existing themed card style
        card.setFixedWidth(420)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 32, 36, 30)
        layout.setSpacing(8)

        back_btn = GhostButton("←  Back to login")
        back_btn.clicked.connect(self.back_requested.emit)
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)

        title = QLabel("Reset your password")
        title.setStyleSheet("font-size: 21px; font-weight: 800; color: #172033;")
        layout.addWidget(title)
        sub = QLabel("Enter your account email and choose a new password.")
        sub.setStyleSheet("color: #667085; font-size: 12.5px;")
        sub.setWordWrap(True)
        layout.addWidget(sub)
        layout.addSpacing(10)

        layout.addWidget(self._label("Email Address"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("you@example.com")
        self.email_input.setMinimumHeight(42)
        layout.addWidget(self.email_input)

        layout.addSpacing(6)
        layout.addWidget(self._label("New Password"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setMinimumHeight(42)
        layout.addWidget(self.password_input)

        layout.addSpacing(6)
        layout.addWidget(self._label("Confirm New Password"))
        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(QLineEdit.Password)
        self.confirm_input.setMinimumHeight(42)
        layout.addWidget(self.confirm_input)

        self.error_lbl = QLabel("")
        self.error_lbl.setObjectName("FieldError")
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        layout.addWidget(self.error_lbl)

        layout.addSpacing(10)
        reset_btn = PrimaryButton("Reset Password")
        reset_btn.setMinimumHeight(44)
        reset_btn.clicked.connect(self._handle_reset)
        layout.addWidget(reset_btn)

        outer.addWidget(card, alignment=Qt.AlignCenter)

    def _label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def clear_fields(self):
        for f in [self.email_input, self.password_input, self.confirm_input]:
            f.clear()
        self.error_lbl.hide()

    def _handle_reset(self):
        try:
            user = auth_service.reset_password(
                self.email_input.text(), self.password_input.text(), self.confirm_input.text())
            self.error_lbl.hide()
            self.reset_success.emit(user)
        except auth_service.AuthError as e:
            self.error_lbl.setText(str(e))
            self.error_lbl.show()
