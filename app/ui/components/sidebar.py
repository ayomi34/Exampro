"""Left navigation sidebar: navy background, collapsible, animated."""
from PySide6.QtCore import Qt, Signal, QPropertyAnimation, QEasingCurve, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QButtonGroup, QFrame,
)
from PySide6.QtGui import QPalette, QColor

from app.config import APP_NAME, APP_SUBTITLE, SIDEBAR_EXPANDED_WIDTH, SIDEBAR_COLLAPSED_WIDTH
from app.utils.icons import icon as get_icon

# The sidebar is always navy (in both Light and Dark Mode — see styles/theme.py),
# so its own text/icon colors are theme-invariant by design. Defined once here
# so the QSS string, the qtawesome icon tint, and the QPalette fallback below
# can never drift out of sync with each other.
SIDEBAR_TEXT_COLOR = "#C9D3E0"
SIDEBAR_TEXT_COLOR_STRONG = "#FFFFFF"   # checked/active item text

NAV_ITEMS = [
    ("overview", "Overview", "overview"),
    ("practice", "Practice", "practice"),
    ("mock_exam", "Mock Exam", "mock-exam"),
    ("subjects", "Subjects", "subjects"),
    ("performance", "Performance", "performance"),
    ("bookmarks", "Bookmarks", "bookmarks"),
    ("history", "History", "history"),
    ("leaderboard", "Leaderboard", "leaderboard"),
    ("study_plan", "Study Plan", "study-plan"),
]

BOTTOM_ITEMS = [
    ("notifications", "Notifications", "notifications"),
    ("settings", "Settings", "settings"),
    ("profile", "Profile", "profile"),
]


class NavButton(QPushButton):
    def __init__(self, key, label, icon_name, parent=None):
        super().__init__(parent)
        self.key = key
        self.label_text = label
        self.icon_name = icon_name
        self.setObjectName("NavItem")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(40)
        self.setFocusPolicy(Qt.StrongFocus)

        # setFlat() drops the native button "chrome" (bevel/shading) that
        # some platform styles paint on top of — and can visually clash
        # with — the stylesheet's own background/border, which is part of
        # what causes native styles to under-render QSS text color in the
        # default (unhovered) state.
        self.setFlat(True)

        # Belt-and-suspenders fix for a known Qt/native-style quirk: on
        # some platform styles (Windows' default "windowsvista" style in
        # particular), a QPushButton's stylesheet `color:` is only
        # reliably repainted once a pseudo-state (:hover, :checked) forces
        # a full QSS redraw — the base/default state can silently fall
        # back to the native palette instead, which is exactly the
        # "invisible until hover" symptom. Setting the palette explicitly
        # means the button is correctly colored even if a given style
        # ignores the stylesheet's `color:` property in its default state.
        self._apply_text_palette(SIDEBAR_TEXT_COLOR)

        self.setIcon(get_icon(icon_name, SIDEBAR_TEXT_COLOR))
        self.setIconSize(QSize(15, 15))
        self.setText(f"  {label}")
        self.setToolTip(label)

        self.toggled.connect(self._on_toggled)

    def _apply_text_palette(self, color_hex):
        palette = self.palette()
        color = QColor(color_hex)
        for role in (QPalette.ButtonText, QPalette.WindowText, QPalette.Text):
            palette.setColor(QPalette.Active, role, color)
            palette.setColor(QPalette.Inactive, role, color)
        self.setPalette(palette)

    def _on_toggled(self, checked):
        # Keep the palette fallback in sync with the checked/active state
        # (bold white) vs. the normal state (light blue-gray) so it never
        # contradicts whatever the stylesheet is doing.
        if checked:
            self._apply_text_palette(SIDEBAR_TEXT_COLOR_STRONG)
            self.setIcon(get_icon(self.icon_name, SIDEBAR_TEXT_COLOR_STRONG))
        else:
            self._apply_text_palette(SIDEBAR_TEXT_COLOR)
            self.setIcon(get_icon(self.icon_name, SIDEBAR_TEXT_COLOR))

    def set_collapsed(self, collapsed: bool):
        self.setText("" if collapsed else f"  {self.label_text}")


class Sidebar(QWidget):
    navigate = Signal(str)
    logout_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        # A plain QWidget's paintEvent does nothing by default — it never
        # actually fills in a stylesheet `background-color` unless this
        # attribute is set. Without it, #Sidebar's navy background silently
        # never renders, and whatever's behind it (the app's much lighter
        # main background in Light Mode) shows through instead — which is
        # the true root cause of the nav items looking invisible until
        # hover (the NavButton's own :hover background *does* paint
        # correctly, since QPushButton always honors stylesheet
        # backgrounds, which is why hover "fixed" it but nothing else did).
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.collapsed = False
        self.setFixedWidth(SIDEBAR_EXPANDED_WIDTH)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 20, 16, 16)
        root.setSpacing(4)

        # ---- Logo / brand -------------------------------------------------
        logo_row = QHBoxLayout()
        logo_row.setSpacing(10)
        logo_icon = QLabel()
        logo_icon.setFixedSize(36, 36)
        logo_icon.setAlignment(Qt.AlignCenter)
        logo_icon.setStyleSheet("background-color: #F97316; border-radius: 10px;")
        logo_icon.setPixmap(get_icon("logo", "#FFFFFF").pixmap(QSize(18, 18)))
        logo_row.addWidget(logo_icon)

        self.logo_text_wrap = QVBoxLayout()
        self.logo_text_wrap.setSpacing(0)
        name_lbl = QLabel(APP_NAME)
        name_lbl.setObjectName("SidebarLogoText")
        self.logo_text_wrap.addWidget(name_lbl)
        sub_lbl = QLabel(APP_SUBTITLE)
        sub_lbl.setObjectName("SidebarLogoSub")
        self.logo_text_wrap.addWidget(sub_lbl)
        self._logo_labels = [name_lbl, sub_lbl]
        logo_row.addLayout(self.logo_text_wrap)
        logo_row.addStretch()
        root.addLayout(logo_row)
        root.addSpacing(20)

        # ---- Nav items ------------------------------------------------------
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = {}
        for key, label, icon_name in NAV_ITEMS:
            btn = NavButton(key, label, icon_name)
            btn.clicked.connect(lambda checked, k=key: self.navigate.emit(k))
            self.nav_group.addButton(btn)
            self.nav_buttons[key] = btn
            root.addWidget(btn)

        root.addStretch()

        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFixedHeight(1)
        root.addWidget(divider)
        root.addSpacing(6)

        for key, label, icon_name in BOTTOM_ITEMS:
            btn = NavButton(key, label, icon_name)
            btn.clicked.connect(lambda checked, k=key: self.navigate.emit(k))
            self.nav_group.addButton(btn)
            self.nav_buttons[key] = btn
            root.addWidget(btn)

        logout_btn = QPushButton("  Logout")
        logout_btn.setObjectName("LogoutBtn")
        logout_btn.setCursor(Qt.PointingHandCursor)
        logout_btn.setFocusPolicy(Qt.StrongFocus)
        logout_btn.setFlat(True)
        logout_pal = logout_btn.palette()
        logout_color = QColor("#FCA5A5")
        for role in (QPalette.ButtonText, QPalette.WindowText, QPalette.Text):
            logout_pal.setColor(QPalette.Active, role, logout_color)
            logout_pal.setColor(QPalette.Inactive, role, logout_color)
        logout_btn.setPalette(logout_pal)
        logout_btn.setIcon(get_icon("logout", "#FCA5A5"))
        logout_btn.setIconSize(QSize(14, 14))
        logout_btn.setMinimumHeight(38)
        logout_btn.clicked.connect(self.logout_requested.emit)
        root.addSpacing(8)
        root.addWidget(logout_btn)
        self.logout_btn = logout_btn

        collapse_btn = QPushButton()
        collapse_btn.setObjectName("CollapseBtn")
        collapse_btn.setCursor(Qt.PointingHandCursor)
        collapse_btn.setFocusPolicy(Qt.StrongFocus)
        collapse_btn.setFlat(True)
        collapse_btn.setFixedSize(32, 32)
        collapse_btn.setIcon(get_icon("chevron-left", "#FFFFFF"))
        collapse_btn.clicked.connect(self.toggle_collapse)
        self.collapse_btn = collapse_btn
        collapse_row = QHBoxLayout()
        collapse_row.addStretch()
        collapse_row.addWidget(collapse_btn)
        root.addSpacing(8)
        root.addLayout(collapse_row)

        self.set_active("overview")

        self._anim = QPropertyAnimation(self, b"minimumWidth")
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim2 = QPropertyAnimation(self, b"maximumWidth")
        self._anim2.setDuration(220)
        self._anim2.setEasingCurve(QEasingCurve.OutCubic)

    def set_active(self, key):
        for k, btn in self.nav_buttons.items():
            btn.setChecked(k == key)

    def toggle_collapse(self):
        self.collapsed = not self.collapsed
        target = SIDEBAR_COLLAPSED_WIDTH if self.collapsed else SIDEBAR_EXPANDED_WIDTH
        self._anim.setStartValue(self.width())
        self._anim.setEndValue(target)
        self._anim2.setStartValue(self.width())
        self._anim2.setEndValue(target)
        self._anim.start()
        self._anim2.start()

        for lbl in self._logo_labels:
            lbl.setVisible(not self.collapsed)
        for btn in self.nav_buttons.values():
            btn.set_collapsed(self.collapsed)
        self.logout_btn.setText("" if self.collapsed else "  Logout")
        icon_name = "chevron-right" if self.collapsed else "chevron-left"
        self.collapse_btn.setIcon(get_icon(icon_name, "#FFFFFF"))

    def apply_theme(self, mode=None):
        """The sidebar is intentionally navy in both Light and Dark Mode
        (see styles/theme.py — 'navy' is the same value in both palettes),
        so its light-blue-gray nav text/icons already contrast correctly
        in both themes and need no re-tinting. This is a no-op kept for
        symmetry with header.apply_theme(), in case that branding choice
        ever changes."""
        pass
