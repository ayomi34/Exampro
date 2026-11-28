from PySide6.QtCore import Qt, QTimer, QSize
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar

from app.config import APP_NAME, APP_SUBTITLE, APP_TAGLINE
from app.services.supabase_client import SupabaseClient
from app.utils.icons import icon as get_icon


class SplashPage(QWidget):
    def __init__(self, on_done, parent=None):
        super().__init__(parent)
        self.on_done = on_done
        # Background set via object name, not a local setStyleSheet() call
        # — see LoginPage.__init__ for why that matters. This widget has no
        # buttons, so the practical risk here is low, but the pattern is
        # kept consistent everywhere for safety.
        self.setObjectName("SplashRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(88, 88)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #F97316; border-radius: 44px;")
        icon_lbl.setPixmap(get_icon("logo", "#FFFFFF").pixmap(QSize(40, 40)))
        layout.addWidget(icon_lbl, alignment=Qt.AlignCenter)

        title = QLabel(APP_NAME)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: white; font-size: 34px; font-weight: 800; letter-spacing: 1px;")
        layout.addWidget(title)

        subtitle = QLabel(APP_SUBTITLE.upper())
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #FF8A3D; font-size: 13px; font-weight: 700; letter-spacing: 2px;")
        layout.addWidget(subtitle)

        tagline = QLabel(APP_TAGLINE)
        tagline.setAlignment(Qt.AlignCenter)
        tagline.setStyleSheet("color: #94A3B8; font-size: 13px; font-style: italic;")
        layout.addWidget(tagline)

        cloud_status = QLabel(
            "Cloud: Configured — sign in to sync"
            if SupabaseClient().configured else
            "Cloud: Local mode — configure Supabase to sync"
        )
        cloud_status.setAlignment(Qt.AlignCenter)
        cloud_status.setStyleSheet("color: #CBD5E1; font-size: 11px; font-weight: 600;")
        layout.addWidget(cloud_status)

        layout.addSpacing(20)
        bar = QProgressBar()
        bar.setFixedWidth(220)
        bar.setFixedHeight(6)
        bar.setRange(0, 0)
        bar.setTextVisible(False)
        bar.setStyleSheet("""
            QProgressBar { background-color: rgba(255,255,255,0.12); border-radius: 3px; }
            QProgressBar::chunk { background-color: #F97316; border-radius: 3px; }
        """)
        layout.addWidget(bar, alignment=Qt.AlignCenter)

        QTimer.singleShot(1400, self._finish)

    def _finish(self):
        if self.on_done:
            self.on_done()
