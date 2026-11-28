from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QFrame

from app.services import auth_service
from app.ui.components.buttons import PrimaryButton, GhostButton


class RegisterPage(QWidget):
    register_success = Signal(object)
    login_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # self's background must be set via object name, never via a local
        # widget.setStyleSheet() call — see LoginPage.__init__ for the full
        # explanation of why that shadows the global stylesheet for
        # descendants (buttons, field labels) and was previously making
        # the Create Account button and labels render incorrectly.
        self.setObjectName("AuthPageBg")
        self.setAttribute(Qt.WA_StyledBackground, True)
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)

        card = QFrame()
        card.setObjectName("Card")   # reuses the app's existing themed card style
        card.setFixedWidth(440)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(36, 32, 36, 30)
        layout.setSpacing(6)

        back_btn = GhostButton("←  Back")
        back_btn.clicked.connect(self.back_requested.emit)
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)

        title = QLabel("Create your account")
        title.setStyleSheet("font-size: 22px; font-weight: 800; color: #172033;")
        layout.addWidget(title)
        sub = QLabel("Start practicing for WAEC, NECO or UTME in minutes.")
        sub.setStyleSheet("color: #667085; font-size: 12.5px;")
        layout.addWidget(sub)
        layout.addSpacing(12)

        layout.addWidget(self._label("Full Name"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Adaeze Okonkwo")
        self.name_input.setMinimumHeight(42)
        layout.addWidget(self.name_input)

        layout.addSpacing(6)
        layout.addWidget(self._label("Email Address"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("you@example.com")
        self.email_input.setMinimumHeight(42)
        layout.addWidget(self.email_input)

        layout.addSpacing(6)
        layout.addWidget(self._label("Password"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("At least 8 characters, 1 uppercase, 1 number")
        self.password_input.setMinimumHeight(42)
        layout.addWidget(self.password_input)

        layout.addSpacing(6)
        layout.addWidget(self._label("Confirm Password"))
        self.confirm_input = QLineEdit()
        self.confirm_input.setEchoMode(QLineEdit.Password)
        self.confirm_input.setPlaceholderText("Re-enter your password")
        self.confirm_input.setMinimumHeight(42)
        layout.addWidget(self.confirm_input)

        self.error_lbl = QLabel("")
        self.error_lbl.setObjectName("FieldError")
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        layout.addWidget(self.error_lbl)

        layout.addSpacing(10)
        create_btn = PrimaryButton("Create Account")
        create_btn.setMinimumHeight(44)
        create_btn.clicked.connect(self._handle_register)
        layout.addWidget(create_btn)
        self.confirm_input.returnPressed.connect(self._handle_register)

        layout.addSpacing(12)
        bottom_row = QHBoxLayout()
        bottom_row.setAlignment(Qt.AlignCenter)
        bottom_row.addWidget(QLabel("Already have an account?"))
        login_btn = GhostButton("Login")
        login_btn.clicked.connect(self.login_requested.emit)
        bottom_row.addWidget(login_btn)
        layout.addLayout(bottom_row)

        outer.addWidget(card, alignment=Qt.AlignCenter)

    def _label(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def clear_fields(self):
        for f in [self.name_input, self.email_input, self.password_input, self.confirm_input]:
            f.clear()
        self.error_lbl.hide()

    def _handle_register(self):
        try:
            user = auth_service.register(
                self.name_input.text(), self.email_input.text(),
                self.password_input.text(), self.confirm_input.text(),
            )
            self.error_lbl.hide()
            self.register_success.emit(user)
        except auth_service.AuthError as e:
            self.error_lbl.setText(str(e))
            self.error_lbl.show()
