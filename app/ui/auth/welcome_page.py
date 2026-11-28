"""Brand panel shared by the authentication views."""
import os

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.config import APP_NAME, APP_SUBTITLE, APP_TAGLINE, ASSETS_DIR
from app.utils.icons import icon as get_icon


class _WelcomeLeftPanel(QWidget):
    """Brand panel with a softly faded, full-panel background image."""

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self._background = QPixmap(image_path)
        self.setObjectName("AuthBrandPanel")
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


def build_auth_brand_panel(parent=None):
    """Build the reusable left-side brand panel for authentication views."""
    left = _WelcomeLeftPanel(
        os.path.join(ASSETS_DIR, "auth", "student-exam.png"), parent)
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
    subtitle.setStyleSheet(
        "color: #FF8A3D; font-size: 15px; font-weight: 700; letter-spacing: 1px;")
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
        label = QLabel(text)
        label.setStyleSheet("color: #E4E7EC; font-size: 13px;")
        row.addWidget(label)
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
    return left
