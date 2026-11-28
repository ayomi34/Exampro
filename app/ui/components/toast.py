"""Floating toast notifications, anchored to the bottom-right of a host widget."""
from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QPoint, QEasingCurve
from PySide6.QtWidgets import QLabel, QHBoxLayout, QGraphicsOpacityEffect

from app.utils.icons import icon as get_icon

_KIND_COLORS = {
    "success": "#16A34A",
    "error": "#DC2626",
    "info": "#F97316",
}
_KIND_ICONS = {
    "success": "check-circle",
    "error": "x-circle",
    "info": "info",
}


class Toast(QLabel):
    def __init__(self, host, message, kind="info", duration=2600):
        super().__init__(host)
        self.setObjectName("Toast")
        self.host = host
        color = _KIND_COLORS.get(kind, _KIND_COLORS["info"])

        container_layout = QHBoxLayout(self)
        container_layout.setContentsMargins(14, 10, 16, 10)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_icon(_KIND_ICONS.get(kind, "info"), color).pixmap(16, 16))
        container_layout.addWidget(icon_lbl)
        text_lbl = QLabel(message)
        text_lbl.setStyleSheet("color: white; font-size: 12.5px; font-weight: 600;")
        text_lbl.setWordWrap(True)
        container_layout.addWidget(text_lbl)

        self.setStyleSheet(
            "#Toast { background-color: #071426; border-radius: 10px; }"
        )
        self.adjustSize()
        self.setFixedWidth(min(360, max(220, self.sizeHint().width())))
        self.setMinimumHeight(44)

        self._opacity = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity)
        self._opacity.setOpacity(0)

        self._reposition()
        self.show()
        self.raise_()

        self._fade_in = QPropertyAnimation(self._opacity, b"opacity")
        self._fade_in.setDuration(220)
        self._fade_in.setStartValue(0)
        self._fade_in.setEndValue(1)
        self._fade_in.start()

        QTimer.singleShot(duration, self._fade_out)

    def _reposition(self):
        host_rect = self.host.rect()
        x = host_rect.width() - self.width() - 24
        y = host_rect.height() - self.height() - 24
        existing = [c for c in self.host.children() if isinstance(c, Toast) and c is not self]
        y -= len(existing) * (self.height() + 10)
        self.move(max(10, x), max(10, y))

    def _fade_out(self):
        anim = QPropertyAnimation(self._opacity, b"opacity", self)
        anim.setDuration(260)
        anim.setStartValue(1)
        anim.setEndValue(0)
        anim.finished.connect(self.deleteLater)
        anim.start()
        self._fade_out_anim = anim


def show_toast(host, message, kind="info"):
    return Toast(host, message, kind)
