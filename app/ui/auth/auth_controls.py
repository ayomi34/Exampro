"""Small controls shared by the authentication forms."""
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QToolButton, QWidget

from app.ui.components.buttons import GhostButton
from app.utils.icons import icon as get_icon
from app.utils.live_theme import c


class _PasswordLineEdit(QLineEdit):
    focusChanged = Signal(bool)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focusChanged.emit(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.focusChanged.emit(False)


class PasswordField(QWidget):
    """A themed password input with an accessible show/hide toggle."""

    returnPressed = Signal()
    textChanged = Signal(str)

    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self.setObjectName("PasswordField")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._visible = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 5, 2)
        layout.setSpacing(4)

        self.input = _PasswordLineEdit()
        self.input.setObjectName("PasswordFieldInput")
        self.input.setEchoMode(QLineEdit.Password)
        self.input.setPlaceholderText(placeholder)
        self.input.setMinimumHeight(38)
        self.input.textChanged.connect(self.textChanged.emit)
        self.input.returnPressed.connect(self.returnPressed.emit)
        self.input.focusChanged.connect(self._set_focused)
        layout.addWidget(self.input, 1)

        self.toggle = QToolButton()
        self.toggle.setObjectName("PasswordToggle")
        self.toggle.setCursor(Qt.PointingHandCursor)
        self.toggle.setCheckable(True)
        self.toggle.setFixedSize(34, 34)
        self.toggle.setIconSize(QSize(16, 16))
        self.toggle.clicked.connect(self._toggle_visibility)
        layout.addWidget(self.toggle)
        self._update_toggle()

    def _set_focused(self, focused):
        self.setProperty("focused", bool(focused))
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def _toggle_visibility(self, checked):
        self._visible = bool(checked)
        self.input.setEchoMode(
            QLineEdit.Normal if self._visible else QLineEdit.Password)
        self._update_toggle()

    def _update_toggle(self):
        name = "eye-off" if self._visible else "eye"
        label = "Hide password" if self._visible else "Show password"
        self.toggle.setIcon(get_icon(name, c("muted")))
        self.toggle.setToolTip(label)
        self.toggle.setAccessibleName(label)

    def set_password_visible(self, visible):
        self.toggle.setChecked(bool(visible))
        self._toggle_visibility(bool(visible))

    def text(self):
        return self.input.text()

    def clear(self):
        self.input.clear()
        self.set_password_visible(False)

    def setFocus(self, reason=Qt.OtherFocusReason):
        self.input.setFocus(reason)


class AuthTextLink(GhostButton):
    """A compact text-only action used for auth navigation."""

    def __init__(self, text, parent=None):
        super().__init__(text, parent=parent)
        self.setObjectName("AuthTextLink")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(30)
        self.setContentsMargins(0, 0, 0, 0)
