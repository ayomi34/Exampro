from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QSizePolicy, QVBoxLayout, QWidget,
)

from app.services import auth_service, settings_service
from app.ui.auth.auth_controls import AuthTextLink, PasswordField
from app.ui.components.buttons import PrimaryButton


class LoginPage(QWidget):
    """Sign-in view used inside the shared authentication page."""

    login_success = Signal(object)
    # Separate from the existing local-login signal so callers that do not
    # need cloud sync remain compatible.  The password is passed only through
    # the in-memory Qt signal to the worker and is never persisted.
    cloud_credentials_available = Signal(object, str, str, bool)
    register_requested = Signal()
    forgot_password_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AuthPageBg")
        self.setAttribute(Qt.WA_StyledBackground, True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.setAlignment(Qt.AlignCenter)

        self.card = QFrame()
        self.card.setObjectName("AuthFormCard")
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        self.card.setFixedWidth(440)
        self.card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(34, 28, 34, 28)
        card_layout.setSpacing(6)

        title = QLabel("Sign in to ExamPro")
        title.setObjectName("AuthFormTitle")
        card_layout.addWidget(title)

        sub = QLabel("Pick up your preparation right where you left off.")
        sub.setObjectName("AuthFormSubtitle")
        sub.setWordWrap(True)
        card_layout.addWidget(sub)
        card_layout.addSpacing(14)

        card_layout.addWidget(self._field_label("Email Address / Username"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("you@example.com")
        self.email_input.setMinimumHeight(44)
        self.email_input.returnPressed.connect(self._handle_login)
        card_layout.addWidget(self.email_input)

        card_layout.addSpacing(8)
        card_layout.addWidget(self._field_label("Password"))
        self.password_input = PasswordField("Enter your password")
        card_layout.addWidget(self.password_input)

        self.error_lbl = QLabel("")
        self.error_lbl.setObjectName("AuthFormError")
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        card_layout.addWidget(self.error_lbl)

        options_row = QHBoxLayout()
        options_row.setContentsMargins(0, 3, 0, 0)
        self.remember_check = QCheckBox("Remember me")
        options_row.addWidget(self.remember_check)
        options_row.addStretch()
        forgot_btn = AuthTextLink("Forgot password?")
        forgot_btn.clicked.connect(self.forgot_password_requested.emit)
        options_row.addWidget(forgot_btn)
        card_layout.addLayout(options_row)

        card_layout.addSpacing(12)
        self.login_btn = PrimaryButton("Sign In", "arrow-right")
        self.login_btn.setMinimumHeight(46)
        self.login_btn.setAccessibleName("Sign in")
        self.login_btn.clicked.connect(self._handle_login)
        card_layout.addWidget(self.login_btn)

        card_layout.addSpacing(14)
        footer = QHBoxLayout()
        footer.setAlignment(Qt.AlignCenter)
        footer.addWidget(QLabel("Don't have an account?"))
        sign_up_link = AuthTextLink("Sign Up")
        sign_up_link.clicked.connect(self.register_requested.emit)
        footer.addWidget(sign_up_link)
        card_layout.addLayout(footer)

        outer.addWidget(self.card, alignment=Qt.AlignCenter)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Keep the form comfortable on narrow windows without allowing it to
        # run wider than the desktop card design.
        self.card.setFixedWidth(max(0, min(440, self.width() - 48)))

    @staticmethod
    def _field_label(text):
        label = QLabel(text)
        label.setObjectName("AuthFieldLabel")
        return label

    def _set_error(self, message):
        self.error_lbl.setText(message)
        self.error_lbl.show()

    def _set_loading(self, loading):
        self.login_btn.setEnabled(not loading)
        self.login_btn.setText("Signing in..." if loading else "Sign In")

    def clear_fields(self):
        self.email_input.clear()
        self.password_input.clear()
        self.remember_check.setChecked(False)
        self.error_lbl.clear()
        self.error_lbl.hide()
        self._set_loading(False)

    def _handle_login(self):
        email_or_username = self.email_input.text().strip()
        password = self.password_input.text()
        self.error_lbl.hide()

        if not email_or_username:
            self._set_error("Enter your email address or username.")
            self.email_input.setFocus()
            return
        if not password:
            self._set_error("Enter your password.")
            self.password_input.setFocus()
            return
        if "@" in email_or_username and not auth_service.validate_email(email_or_username):
            self._set_error("Enter a valid email address.")
            self.email_input.setFocus()
            return

        self._set_loading(True)
        QApplication.processEvents()
        try:
            user = auth_service.login(email_or_username, password)
            settings_service.update_setting(
                user.id, "remember_me", self.remember_check.isChecked())
            self.error_lbl.hide()
            self.login_success.emit(user)
            self.cloud_credentials_available.emit(user, user.email, password, False)
            self.password_input.clear()
        except auth_service.AuthError as error:
            self._set_error(str(error))
        finally:
            self._set_loading(False)
