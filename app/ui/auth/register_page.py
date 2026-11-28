from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QSizePolicy, QVBoxLayout, QWidget,
)

from app.services import auth_service
from app.ui.auth.auth_controls import AuthTextLink, PasswordField
from app.ui.components.buttons import PrimaryButton


class RegisterPage(QWidget):
    """Sign-up view used inside the shared authentication page."""

    register_success = Signal(object)
    # Ephemeral credentials for background Supabase Auth linking.  The local
    # bcrypt hash remains local and is never put in this signal.
    cloud_credentials_available = Signal(object, str, str, bool)
    login_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AuthPageBg")
        self.setAttribute(Qt.WA_StyledBackground, True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 18)
        outer.setAlignment(Qt.AlignCenter)

        self.card = QFrame()
        self.card.setObjectName("AuthFormCard")
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        self.card.setFixedWidth(480)
        self.card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(34, 22, 34, 22)
        layout.setSpacing(5)

        title = QLabel("Create your account")
        title.setObjectName("AuthFormTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        sub = QLabel("Start a focused preparation routine in less than a minute.")
        sub.setObjectName("AuthFormSubtitle")
        sub.setWordWrap(True)
        layout.addWidget(sub)
        layout.addSpacing(9)

        layout.addWidget(self._field_label("Full Name"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Adaeze Okonkwo")
        self.name_input.setMinimumHeight(42)
        layout.addWidget(self.name_input)

        layout.addSpacing(5)
        layout.addWidget(self._field_label("Email Address"))
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("you@example.com")
        self.email_input.setMinimumHeight(42)
        layout.addWidget(self.email_input)

        layout.addSpacing(5)
        layout.addWidget(self._field_label("Password"))
        self.password_input = PasswordField("At least 8 characters")
        self.password_input.textChanged.connect(self._update_password_hint)
        layout.addWidget(self.password_input)

        self.password_hint = QLabel("Use 8+ characters, one uppercase letter, and one number.")
        self.password_hint.setObjectName("AuthFormHint")
        self.password_hint.setWordWrap(True)
        layout.addWidget(self.password_hint)

        layout.addSpacing(2)
        layout.addWidget(self._field_label("Confirm Password"))
        self.confirm_input = PasswordField("Re-enter your password")
        layout.addWidget(self.confirm_input)

        self.error_lbl = QLabel("")
        self.error_lbl.setObjectName("AuthFormError")
        self.error_lbl.setWordWrap(True)
        self.error_lbl.hide()
        layout.addWidget(self.error_lbl)

        terms_row = QHBoxLayout()
        terms_row.setContentsMargins(0, 3, 0, 0)
        self.terms_check = QCheckBox("I agree to the")
        terms_row.addWidget(self.terms_check, alignment=Qt.AlignTop)
        legal_links = QLabel(
            "<a style='color:#F97316; text-decoration:none;' href='terms'>"
            "Terms &amp; Conditions</a> and "
            "<a style='color:#F97316; text-decoration:none;' href='privacy'>"
            "Privacy Policy</a>")
        legal_links.setObjectName("AuthLegalLinks")
        legal_links.setTextFormat(Qt.RichText)
        legal_links.setTextInteractionFlags(Qt.TextBrowserInteraction)
        legal_links.setOpenExternalLinks(False)
        legal_links.linkActivated.connect(self._show_legal)
        legal_links.setWordWrap(True)
        terms_row.addWidget(legal_links, 1, alignment=Qt.AlignTop)
        layout.addLayout(terms_row)

        layout.addSpacing(8)
        self.register_btn = PrimaryButton("Create Account", "arrow-right")
        self.register_btn.setMinimumHeight(46)
        self.register_btn.setAccessibleName("Create account")
        self.register_btn.clicked.connect(self._handle_register)
        layout.addWidget(self.register_btn)
        self.confirm_input.returnPressed.connect(self._handle_register)

        layout.addSpacing(9)
        footer = QHBoxLayout()
        footer.setAlignment(Qt.AlignCenter)
        footer.addWidget(QLabel("Already have an account?"))
        sign_in_link = AuthTextLink("Sign In")
        sign_in_link.clicked.connect(self.login_requested.emit)
        footer.addWidget(sign_in_link)
        layout.addLayout(footer)

        outer.addWidget(self.card, alignment=Qt.AlignCenter)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.card.setFixedWidth(max(0, min(480, self.width() - 48)))

    @staticmethod
    def _field_label(text):
        label = QLabel(text)
        label.setObjectName("AuthFieldLabel")
        return label

    def _update_password_hint(self, password):
        if not password:
            self.password_hint.setText(
                "Use 8+ characters, one uppercase letter, and one number.")
            self.password_hint.setProperty("valid", False)
        else:
            valid, _ = auth_service.validate_password(password)
            self.password_hint.setText(
                "Password requirements met." if valid else
                "Use 8+ characters, one uppercase letter, and one number.")
            self.password_hint.setProperty("valid", valid)
        self.password_hint.style().unpolish(self.password_hint)
        self.password_hint.style().polish(self.password_hint)

    def _show_legal(self, link):
        if link == "terms":
            title = "Terms & Conditions"
            message = (
                "ExamPro is a practice platform. Use your account responsibly "
                "and keep your login details private.")
        else:
            title = "Privacy Policy"
            message = (
                "ExamPro stores your account and practice progress locally so "
                "you can continue learning across sessions.")
        QMessageBox.information(self, title, message)

    def _set_error(self, message):
        self.error_lbl.setText(message)
        self.error_lbl.show()

    def _set_loading(self, loading):
        self.register_btn.setEnabled(not loading)
        self.register_btn.setText("Creating account..." if loading else "Create Account")

    def clear_fields(self):
        for field in [self.name_input, self.email_input]:
            field.clear()
        self.password_input.clear()
        self.confirm_input.clear()
        self.terms_check.setChecked(False)
        self.error_lbl.clear()
        self.error_lbl.hide()
        self._set_loading(False)

    def _handle_register(self):
        name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        password = self.password_input.text()
        confirm = self.confirm_input.text()
        self.error_lbl.hide()

        if not name:
            self._set_error("Enter your full name.")
            self.name_input.setFocus()
            return
        if not auth_service.validate_email(email):
            self._set_error("Enter a valid email address.")
            self.email_input.setFocus()
            return
        if not password:
            self._set_error("Create a password to continue.")
            self.password_input.setFocus()
            return
        if password != confirm:
            self._set_error("Passwords do not match.")
            self.confirm_input.setFocus()
            return
        valid, message = auth_service.validate_password(password)
        if not valid:
            self._set_error(message)
            self.password_input.setFocus()
            return
        if not self.terms_check.isChecked():
            self._set_error("Agree to the Terms & Conditions and Privacy Policy to continue.")
            return

        self._set_loading(True)
        QApplication.processEvents()
        try:
            user = auth_service.register(name, email, password, confirm)
            self.error_lbl.hide()
            self.register_success.emit(user)
            self.cloud_credentials_available.emit(user, user.email, password, True)
            self.password_input.clear()
            self.confirm_input.clear()
        except auth_service.AuthError as error:
            self._set_error(str(error))
        finally:
            self._set_loading(False)
