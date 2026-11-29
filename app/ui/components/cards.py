"""Card widgets: statistic tiles, exam cards, subject cards, hero card."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QVBoxLayout, QLabel, QGraphicsDropShadowEffect,
    QProgressBar, QSizePolicy,
)
from PySide6.QtGui import QColor

from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.icons import icon as get_icon
import app.utils.live_theme as c_helper


def apply_card_shadow(widget, blur=22, y_offset=6, alpha=26):
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, y_offset)
    shadow.setColor(QColor(11, 31, 58, alpha))
    widget.setGraphicsEffect(shadow)


class Card(QFrame):
    def __init__(self, parent=None, padding=18):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setProperty("class", "Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(10)
        apply_card_shadow(self)

    def layout_(self):
        return self._layout


class DetailTile(QFrame):
    """A labelled fact tile for briefing screens (duration, subjects, …).

    Gives summary values their own tinted panel with breathing room instead
    of squeezing bare label pairs together, so instruction screens read as a
    proper briefing rather than a cramped form.
    """

    def __init__(self, label, value, parent=None):
        super().__init__(parent)
        self.setObjectName("DetailTile")
        self.setProperty("class", "DetailTile")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(4)

        self.value_lbl = QLabel(str(value))
        self.value_lbl.setWordWrap(True)
        self.value_lbl.setStyleSheet(
            f"font-size: 19px; font-weight: 800; color: {c_helper.c('text')};"
            " background: transparent; border: none;")
        layout.addWidget(self.value_lbl)

        self.name_lbl = QLabel(str(label))
        self.name_lbl.setStyleSheet(
            f"font-size: 11px; font-weight: 600; letter-spacing: 1px;"
            f" color: {c_helper.c('muted')}; background: transparent; border: none;")
        layout.addWidget(self.name_lbl)

    def set_value(self, value):
        self.value_lbl.setText(str(value))


class StatCard(Card):
    def __init__(self, icon_name, value, label, trend_text=None, trend_up=True, parent=None):
        super().__init__(parent, padding=18)
        top = QHBoxLayout()
        icon_wrap = QLabel()
        icon_wrap.setFixedSize(38, 38)
        icon_wrap.setAlignment(Qt.AlignCenter)
        icon_wrap.setStyleSheet(
            "background-color: rgba(249,115,22,0.12); border-radius: 10px;")
        icon_wrap.setPixmap(get_icon(icon_name, "#F97316").pixmap(QSize(17, 17)))
        top.addWidget(icon_wrap)
        top.addStretch()
        if trend_text:
            trend = QLabel(trend_text)
            trend.setObjectName("TrendUp" if trend_up else "TrendDown")
            top.addWidget(trend)
        self.layout_().addLayout(top)

        value_lbl = QLabel(str(value))
        value_lbl.setObjectName("StatValue")
        self.layout_().addWidget(value_lbl)

        label_lbl = QLabel(label)
        label_lbl.setObjectName("StatLabel")
        self.layout_().addWidget(label_lbl)
        self.layout_().addStretch()
        self.setMinimumHeight(120)


class HeroCard(QFrame):
    """Large 'Continue Learning' dashboard hero card — navy + orange branding."""
    def __init__(self, title, subtitle, progress_pct, button_text, on_click=None, parent=None):
        super().__init__(parent)
        self.setObjectName("HeroCard")
        self.setStyleSheet("""
            #HeroCard {
                background-color: #0B1F3A;
                border-radius: 16px;
            }
            #HeroTitle { color: white; font-size: 19px; font-weight: 700; }
            #HeroSubtitle { color: #C9D3E0; font-size: 13px; }
            #HeroPct { color: #FF8A3D; font-size: 13px; font-weight: 700; }
        """)
        apply_card_shadow(self, blur=28, y_offset=10, alpha=60)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(14)

        title_lbl = QLabel(title)
        title_lbl.setObjectName("HeroTitle")
        layout.addWidget(title_lbl)

        sub_lbl = QLabel(subtitle)
        sub_lbl.setObjectName("HeroSubtitle")
        sub_lbl.setWordWrap(True)
        layout.addWidget(sub_lbl)

        prog_row = QHBoxLayout()
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(progress_pct)
        bar.setFixedHeight(10)
        bar.setTextVisible(False)
        bar.setStyleSheet("""
            QProgressBar { background-color: rgba(255,255,255,0.15); border-radius: 5px; }
            QProgressBar::chunk { background-color: #F97316; border-radius: 5px; }
        """)
        prog_row.addWidget(bar, 1)
        pct_lbl = QLabel(f"{progress_pct}%")
        pct_lbl.setObjectName("HeroPct")
        prog_row.addWidget(pct_lbl)
        layout.addLayout(prog_row)

        btn_row = QHBoxLayout()
        btn = PrimaryButton(button_text, "play")
        if on_click:
            btn.clicked.connect(on_click)
        btn_row.addWidget(btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)


class ExamCard(Card):
    def __init__(self, code, full_name, description, icon_name, on_click=None, parent=None):
        super().__init__(parent, padding=20)
        top = QHBoxLayout()
        icon_wrap = QLabel()
        icon_wrap.setFixedSize(42, 42)
        icon_wrap.setAlignment(Qt.AlignCenter)
        icon_wrap.setStyleSheet(f"background-color: {c_helper.neutral_tint_bg()}; border-radius: 11px;")
        icon_wrap.setPixmap(get_icon(icon_name, c_helper.c("text")).pixmap(QSize(19, 19)))
        top.addWidget(icon_wrap)
        top.addStretch()
        self.layout_().addLayout(top)

        code_lbl = QLabel(code)
        code_lbl.setStyleSheet(f"font-size: 17px; font-weight: 800; color: {c_helper.c('text')};")
        self.layout_().addWidget(code_lbl)

        full_lbl = QLabel(full_name)
        full_lbl.setObjectName("MutedLabel")
        full_lbl.setWordWrap(True)
        self.layout_().addWidget(full_lbl)

        desc_lbl = QLabel(description)
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet(f"font-size: 12px; color: {c_helper.c('muted')};")
        self.layout_().addWidget(desc_lbl)
        self.layout_().addStretch()

        btn = PrimaryButton(f"Practice {code}", "arrow-right")
        if on_click:
            btn.clicked.connect(on_click)
        self.layout_().addWidget(btn)
        self.setMinimumHeight(210)


class SubjectCard(Card):
    def __init__(self, name, icon_name, total, completed, progress_pct, on_click=None, parent=None):
        super().__init__(parent, padding=16)
        top = QHBoxLayout()
        icon_wrap = QLabel()
        icon_wrap.setFixedSize(36, 36)
        icon_wrap.setAlignment(Qt.AlignCenter)
        icon_wrap.setStyleSheet("background-color: rgba(249,115,22,0.10); border-radius: 9px;")
        icon_wrap.setPixmap(get_icon(icon_name, "#F97316").pixmap(QSize(16, 16)))
        top.addWidget(icon_wrap)
        top.addStretch()
        count_lbl = QLabel(f"{total} Qs")
        count_lbl.setObjectName("MutedLabel")
        top.addWidget(count_lbl)
        self.layout_().addLayout(top)

        name_lbl = QLabel(name)
        name_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {c_helper.c('text')};")
        name_lbl.setWordWrap(True)
        self.layout_().addWidget(name_lbl)

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(progress_pct)
        bar.setFixedHeight(7)
        bar.setTextVisible(False)
        self.layout_().addWidget(bar)

        prog_lbl = QLabel(f"{completed} completed • {progress_pct}%")
        prog_lbl.setObjectName("MutedLabel")
        self.layout_().addWidget(prog_lbl)

        btn = SecondaryButton("Practice", "play")
        if on_click:
            btn.clicked.connect(on_click)
        self.layout_().addWidget(btn)
        self.setMinimumHeight(190)
