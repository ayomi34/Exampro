from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from app.ui.auth.login_page import LoginPage
from app.ui.auth.register_page import RegisterPage
from app.ui.auth.welcome_page import build_auth_brand_panel


class AuthenticationPage(QWidget):
    """Split authentication surface with in-place sign-in/sign-up switching."""

    login_success = Signal(object)
    register_success = Signal(object)
    cloud_credentials_available = Signal(object, str, str, bool)
    forgot_password_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AuthPageBg")
        self.setAttribute(Qt.WA_StyledBackground, True)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(build_auth_brand_panel(), 1)

        right = QWidget()
        right.setObjectName("AuthFormPanel")
        right.setAttribute(Qt.WA_StyledBackground, True)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        self.views = QStackedWidget()
        self.views.setObjectName("AuthViewStack")
        right_layout.addWidget(self.views)
        self.cloud_status_lbl = QLabel()
        self.cloud_status_lbl.setAlignment(Qt.AlignCenter)
        self.cloud_status_lbl.setStyleSheet("color: #667085; font-size: 11px; font-weight: 600; padding: 8px 0 14px;")
        right_layout.addWidget(self.cloud_status_lbl)
        root.addWidget(right, 1)

        self.login_view = LoginPage()
        self.register_view = RegisterPage()
        self.views.addWidget(self.login_view)
        self.views.addWidget(self.register_view)

        self.login_view.register_requested.connect(self.show_sign_up)
        self.login_view.forgot_password_requested.connect(
            self.forgot_password_requested.emit)
        self.login_view.login_success.connect(self.login_success.emit)
        self.login_view.cloud_credentials_available.connect(
            self.cloud_credentials_available.emit)
        self.login_view.back_requested.connect(self.back_requested.emit)

        self.register_view.login_requested.connect(self.show_sign_in)
        self.register_view.register_success.connect(self.register_success.emit)
        self.register_view.cloud_credentials_available.connect(
            self.cloud_credentials_available.emit)
        self.register_view.back_requested.connect(self.back_requested.emit)

        self.set_cloud_status("configured" if self._cloud_configured() else "disabled")
        self.show_sign_in()

    @staticmethod
    def _cloud_configured():
        from app.services.supabase_client import SupabaseClient
        return SupabaseClient().configured

    def set_cloud_status(self, status, details=None):
        labels = {
            "configured": "Cloud: Configured — sign in to sync",
            "syncing": "Cloud: Syncing…",
            "synced": "Cloud: Synced",
            "disabled": "Cloud: Local mode — configure Supabase to sync",
            "unauthenticated": "Cloud: Sign in required",
            "confirmation_required": "Cloud: Confirm your email",
            "auth_failed": "Cloud: Authentication failed",
            "offline": "Cloud: Offline",
            "identity_conflict": "Cloud: Account conflict",
            "account_suspended": "Cloud: Account suspended",
            "account_pending": "Cloud: Account pending",
            "error": "Cloud: Sync issue",
        }
        text = labels.get(status, "Cloud: Checking…")
        if details and details.get("error"):
            self.cloud_status_lbl.setToolTip(str(details["error"]))
        else:
            self.cloud_status_lbl.setToolTip("Cloud status is shown here and in the app header.")
        self.cloud_status_lbl.setText(text)

    def show_sign_in(self):
        self.login_view.clear_fields()
        self.views.setCurrentWidget(self.login_view)
        self.login_view.email_input.setFocus()

    def show_sign_up(self):
        self.register_view.clear_fields()
        self.views.setCurrentWidget(self.register_view)
        self.register_view.name_input.setFocus()

    def clear_fields(self):
        self.login_view.clear_fields()
        self.register_view.clear_fields()
