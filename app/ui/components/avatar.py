from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPainter, QColor
from PySide6.QtWidgets import QWidget

from app.utils.helpers import initials

_PALETTE = ["#0B1F3A", "#F97316", "#0E7490", "#7C3AED", "#BE185D", "#15803D"]


def _color_for(name: str) -> QColor:
    idx = sum(ord(c) for c in (name or "U")) % len(_PALETTE)
    return QColor(_PALETTE[idx])


class Avatar(QWidget):
    def __init__(self, full_name="User", size=40, parent=None):
        super().__init__(parent)
        self.full_name = full_name
        self.setFixedSize(size, size)

    def set_name(self, name):
        self.full_name = name
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = _color_for(self.full_name)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(0, 0, self.width(), self.height())

        painter.setPen(QColor("white"))
        font = QFont("Segoe UI", max(9, self.width() // 3))
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(self.rect(), Qt.AlignCenter, initials(self.full_name))
