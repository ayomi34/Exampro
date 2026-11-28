from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel

from app.ui.components.buttons import PrimaryButton
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c, neutral_tint_bg


class EmptyState(QWidget):
    def __init__(self, icon_name, title, subtitle, action_text=None, on_action=None, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(10)
        layout.setContentsMargins(20, 50, 20, 50)

        icon_lbl = QLabel()
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setFixedSize(64, 64)
        icon_lbl.setStyleSheet(f"background-color: {neutral_tint_bg()}; border-radius: 32px;")
        icon_lbl.setPixmap(get_icon(icon_name, c("muted")).pixmap(QSize(26, 26)))
        layout.addWidget(icon_lbl, alignment=Qt.AlignCenter)

        title_lbl = QLabel(title)
        title_lbl.setAlignment(Qt.AlignCenter)
        title_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {c('text')};")
        layout.addWidget(title_lbl)

        sub_lbl = QLabel(subtitle)
        sub_lbl.setAlignment(Qt.AlignCenter)
        sub_lbl.setWordWrap(True)
        sub_lbl.setStyleSheet(f"font-size: 12.5px; color: {c('muted')};")
        sub_lbl.setMaximumWidth(360)
        layout.addWidget(sub_lbl, alignment=Qt.AlignCenter)

        if action_text:
            btn = PrimaryButton(action_text)
            if on_action:
                btn.clicked.connect(on_action)
            layout.addSpacing(6)
            layout.addWidget(btn, alignment=Qt.AlignCenter)
