import os

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame

from app.config import APP_NAME, APP_SUBTITLE, APP_TAGLINE, ASSETS_DIR
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.icons import icon as get_icon


class _WelcomeLeftPanel(QWidget):
    """Brand panel with a softly faded, full-panel background image."""

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self._background = QPixmap(image_path)
        self.setObjectName("WelcomeLeftPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)

    def paintEvent(self, event):
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#0B1F3A"))

        if not self._background.isNull() and self.width() > 0 and self.height() > 0:
            size = self.size()
            scaled = self._background.scaled(
                size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            x = max(0, (scaled.width() - size.width()) // 2)
            y = max(0, (scaled.height() - size.height()) // 2)
            cropped = scaled.copy(x, y, size.width(), size.height())

            # Keep the classroom scene visible without competing with the
            # white brand copy and orange accent elements.
            painter.setOpacity(0.24)
            painter.drawPixmap(0, 0, cropped)
            painter.setOpacity(1.0)
            painter.fillRect(self.rect(), QColor(7, 20, 38, 105))

        painter.end()


class WelcomePage(QWidget):
    login_requested = Signal()
    register_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # self's own background is never actually visible — the left and
        # right panels below fill the entire widget edge-to-edge — so it
        # deliberately has no background/objectName of its own. (Giving it
        # one anyway, via a local setStyleSheet() call, is exactly what
        # previously broke the Login/Create-account buttons: a local
        # stylesheet on an ancestor with styled descendants shadows the
        # global stylesheet for those descendants. See WelcomeLeftPanel /
        # WelcomeRightPanel and styles/theme.py for the safe pattern.)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        # ---- Left brand panel ----
        left = _WelcomeLeftPanel(
            os.path.join(ASSETS_DIR, "auth", "student-exam.png"))
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(70, 70, 70, 70)
        left_layout.setAlignment(Qt.AlignVCenter)
        left_layout.setSpacing(18)

        logo_row = QHBoxLayout()
        logo_icon = QLabel()
        logo_icon.setFixedSize(52, 52)
        logo_icon.setAlignment(Qt.AlignCenter)
        logo_icon.setStyleSheet("background-color: #F97316; border-radius: 14px;")
        logo_icon.setPixmap(get_icon("logo", "#FFFFFF").pixmap(QSize(26, 26)))
        logo_row.addWidget(logo_icon)
        logo_row.addStretch()
        left_layout.addLayout(logo_row)

        title = QLabel(APP_NAME)
        title.setStyleSheet("color: white; font-size: 38px; font-weight: 800;")
        left_layout.addWidget(title)

        subtitle = QLabel(APP_SUBTITLE)
        subtitle.setStyleSheet("color: #FF8A3D; font-size: 15px; font-weight: 700; letter-spacing: 1px;")
        left_layout.addWidget(subtitle)

        tagline = QLabel(APP_TAGLINE)
        tagline.setStyleSheet("color: #C9D3E0; font-size: 15px;")
        tagline.setWordWrap(True)
        left_layout.addWidget(tagline)

        left_layout.addSpacing(20)
        for text in [
            "Thousands of past-question style practice items",
            "Realistic timed mock examinations",
            "Detailed performance analytics and study plans",
        ]:
            row = QHBoxLayout()
            check = QLabel()
            check.setPixmap(get_icon("check-circle", "#F97316").pixmap(QSize(16, 16)))
            row.addWidget(check)
            lbl = QLabel(text)
            lbl.setStyleSheet("color: #E4E7EC; font-size: 13px;")
            row.addWidget(lbl)
            row.addStretch()
            left_layout.addLayout(row)

        logos_title = QLabel("EXAMINATIONS YOU CAN PREPARE FOR")
        logos_title.setObjectName("AuthExamLogosTitle")
        left_layout.addSpacing(22)
        left_layout.addWidget(logos_title)

        logos_row = QHBoxLayout()
        logos_row.setSpacing(10)
        for name, filename in [
            ("WAEC", "waec.png"),
            ("JAMB", "jamb.png"),
            ("NECO", "neco.png"),
        ]:
            tile = QFrame()
            tile.setObjectName("AuthExamLogoTile")
            tile.setAttribute(Qt.WA_StyledBackground, True)
            tile.setFixedSize(124, 108)
            tile.setToolTip(name)
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(8, 8, 8, 8)

            logo = QLabel()
            logo.setAlignment(Qt.AlignCenter)
            logo.setFixedSize(108, 92)
            pixmap = QPixmap(os.path.join(ASSETS_DIR, "exam_logos", filename))
            if pixmap.isNull():
                logo.setText(name)
            else:
                logo.setPixmap(pixmap.scaled(
                    logo.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            tile_layout.addWidget(logo)
            logos_row.addWidget(tile)
        logos_row.addStretch()
        left_layout.addLayout(logos_row)

        root.addWidget(left, 1)

        # ---- Right action panel ----
        right = QWidget()
        right.setObjectName("WelcomeRightPanel")
        right.setAttribute(Qt.WA_StyledBackground, True)
        right_layout = QVBoxLayout(right)
        right_layout.setAlignment(Qt.AlignCenter)
        right_layout.setSpacing(16)
        right_layout.setContentsMargins(60, 60, 60, 60)

        heading = QLabel("Welcome")
        heading.setStyleSheet("font-size: 26px; font-weight: 800; color: #172033;")
        right_layout.addWidget(heading, alignment=Qt.AlignCenter)

        sub = QLabel("Sign in to continue your preparation, or create a\nfree account to get started.")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #667085; font-size: 13px;")
        right_layout.addWidget(sub, alignment=Qt.AlignCenter)

        right_layout.addSpacing(20)

        login_btn = PrimaryButton("Login to your account", "user")
        login_btn.setFixedWidth(300)
        login_btn.setMinimumWidth(220)
        login_btn.clicked.connect(self.login_requested.emit)
        right_layout.addWidget(login_btn, alignment=Qt.AlignCenter)

        register_btn = SecondaryButton("Create a new account", "plus")
        register_btn.setFixedWidth(300)
        register_btn.setMinimumWidth(220)
        register_btn.clicked.connect(self.register_requested.emit)
        right_layout.addWidget(register_btn, alignment=Qt.AlignCenter)

        root.addWidget(right, 1)
