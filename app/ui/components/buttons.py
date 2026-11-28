"""Reusable button widgets with consistent brand styling."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QPushButton

from app.utils.icons import icon as get_icon
from app.utils.live_theme import c


class PrimaryButton(QPushButton):
    def __init__(self, text="", icon_name=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("PrimaryBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(40)
        if icon_name:
            # White reads correctly on the orange primary-button background
            # in both themes, so this one is intentionally theme-invariant.
            self.setIcon(get_icon(icon_name, "#FFFFFF"))
            self.setIconSize(QSize(14, 14))


class SecondaryButton(QPushButton):
    def __init__(self, text="", icon_name=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("SecondaryBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(40)
        if icon_name:
            # Match the QSS text color logic (dark text in light mode,
            # white text in dark mode) so the icon never goes invisible.
            self.setIcon(get_icon(icon_name, c("text")))
            self.setIconSize(QSize(14, 14))


class GhostButton(QPushButton):
    def __init__(self, text="", icon_name=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("GhostBtn")
        self.setCursor(Qt.PointingHandCursor)
        if icon_name:
            self.setIcon(get_icon(icon_name, c("muted")))
            self.setIconSize(QSize(13, 13))


class DangerButton(QPushButton):
    def __init__(self, text="", icon_name=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("DangerBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(40)
        if icon_name:
            self.setIcon(get_icon(icon_name, c("danger")))


class NavyButton(QPushButton):
    def __init__(self, text="", icon_name=None, parent=None):
        super().__init__(text, parent)
        self.setObjectName("NavyBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(40)
        if icon_name:
            self.setIcon(get_icon(icon_name, "#FFFFFF"))


class IconButton(QPushButton):
    """Small square icon-only button, used in headers/toolbars.

    Call `set_color()` after a theme switch to re-tint the icon on buttons
    that are built once and kept alive for the app's lifetime (e.g. in the
    persistent header), since a plain global-stylesheet refresh cannot
    reach into an already-baked qtawesome icon pixmap.
    """
    def __init__(self, icon_name, color=None, tooltip="", size=38, parent=None):
        super().__init__(parent)
        self.setObjectName("IconBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(size, size)
        self.icon_name = icon_name
        self.setIcon(get_icon(icon_name, color or c("text")))
        self.setIconSize(QSize(15, 15))
        if tooltip:
            self.setToolTip(tooltip)

    def set_color(self, color):
        self.setIcon(get_icon(self.icon_name, color))
