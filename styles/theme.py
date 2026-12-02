"""Central theme definitions for ExamPro.

Two palettes are provided (light / dark). `build_stylesheet(mode)` renders a
complete QSS stylesheet string from the palette so every widget in the app
stays visually consistent and themeable at runtime.
"""

LIGHT = {
    "navy": "#0B1F3A",
    "deep_navy": "#071426",
    "orange": "#F97316",
    "orange_light": "#FF8A3D",
    "white": "#FFFFFF",
    "bg": "#F5F7FA",
    "surface": "#FFFFFF",
    "text": "#172033",
    "muted": "#667085",
    "border": "#E4E7EC",
    "success": "#16A34A",
    "success_bg": "#ECFDF3",
    "danger": "#DC2626",
    "danger_bg": "#FEF3F2",
    "sidebar_text": "#C9D3E0",
    "sidebar_hover": "#12294B",
    "shadow": "rgba(11, 31, 58, 0.08)",
}

DARK = {
    "navy": "#0B1F3A",
    "deep_navy": "#050D18",
    "orange": "#F97316",
    "orange_light": "#FF8A3D",
    "white": "#FFFFFF",
    "bg": "#071426",
    "surface": "#0D2038",
    "text": "#FFFFFF",
    "muted": "#94A3B8",
    "border": "#1B2E4A",
    "success": "#34D399",
    "success_bg": "#0B2E22",
    "danger": "#F87171",
    "danger_bg": "#3A1414",
    "sidebar_text": "#B7C4D9",
    "sidebar_hover": "#0A1930",
    "shadow": "rgba(0, 0, 0, 0.35)",
}

FONT_FAMILY = "Segoe UI, Inter, 'Helvetica Neue', Arial, sans-serif"


def palette(mode: str = "light") -> dict:
    return DARK if mode == "dark" else LIGHT


def build_stylesheet(mode: str = "light") -> str:
    c = palette(mode)
    return f"""
* {{
    font-family: {FONT_FAMILY};
    outline: none;
}}

QWidget {{
    background-color: transparent;
    color: {c['text']};
    font-size: 13px;
}}

QMainWindow, #AppRoot {{
    background-color: {c['bg']};
}}

/* ---------- Scrollbars ---------- */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: transparent;
    width: 9px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {c['border']};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar:horizontal {{ height: 0px; background: transparent; }}

/* ---------- Sidebar ---------- */
#Sidebar {{
    background-color: {c['navy']};
    border: none;
}}
#SidebarLogoText {{
    color: {c['white']};
    font-size: 17px;
    font-weight: 700;
}}
#SidebarLogoSub {{
    color: {c['sidebar_text']};
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.5px;
}}
QPushButton#NavItem {{
    color: {c['sidebar_text']};
    background: transparent;
    border: 1.5px solid transparent;
    border-radius: 10px;
    text-align: left;
    padding: 10px 12px;
    font-size: 13px;
    font-weight: 500;
}}
QPushButton#NavItem:hover {{
    background-color: {c['sidebar_hover']};
    color: {c['white']};
}}
QPushButton#NavItem:checked {{
    background-color: rgba(249, 115, 22, 0.16);
    color: {c['white']};
    font-weight: 600;
    border-left: 3px solid {c['orange']};
}}
QPushButton#NavItem:focus {{
    border: 1.5px solid {c['orange']};
}}
#SidebarSection {{
    color: {c['muted']};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QPushButton#LogoutBtn {{
    color: #FCA5A5;
    background: transparent;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 10px;
    text-align: left;
    padding: 10px 12px;
    font-weight: 600;
}}
QPushButton#LogoutBtn:hover {{
    background-color: rgba(220, 38, 38, 0.18);
}}
QPushButton#LogoutBtn:focus {{
    border: 1.5px solid #FCA5A5;
}}
QPushButton#CollapseBtn {{
    background: {c['sidebar_hover']};
    border: 1.5px solid transparent;
    border-radius: 8px;
    color: {c['white']};
}}
QPushButton#CollapseBtn:hover {{ background-color: rgba(249,115,22,0.25); }}
QPushButton#CollapseBtn:focus {{ border: 1.5px solid {c['orange']}; }}

/* ---------- Header ---------- */
#TopHeader {{
    background-color: {c['surface']};
    border-bottom: 1px solid {c['border']};
}}
#HeaderGreeting {{
    color: {c['text']};
    font-size: 20px;
    font-weight: 700;
}}
#HeaderSubtitle {{
    color: {c['muted']};
    font-size: 12.5px;
}}
#SearchBox {{
    background-color: {c['bg']};
    border: 1px solid {c['border']};
    border-radius: 10px;
    padding: 6px 12px;
    color: {c['text']};
}}
#SearchBox:focus {{ border: 1px solid {c['orange']}; }}
#IconBtn {{
    background-color: {c['bg']};
    border: 1px solid {c['border']};
    border-radius: 10px;
}}
#IconBtn:hover {{ border: 1px solid {c['orange']}; background-color: rgba(249,115,22,0.08); }}
#NotifBadge {{
    background-color: {c['orange']};
    color: white;
    font-size: 9px;
    font-weight: 700;
    border-radius: 8px;
}}

/* ---------- Cards / surfaces ---------- */
.Card, #Card {{
    background-color: {c['surface']};
    border: 1px solid {c['border']};
    border-radius: 14px;
}}
#PageTitle {{
    font-size: 22px;
    font-weight: 700;
    color: {c['text']};
}}
#PageSubtitle {{
    font-size: 13px;
    color: {c['muted']};
}}
#SectionTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {c['text']};
}}
#MutedLabel {{ color: {c['muted']}; font-size: 12px; }}
#StatValue {{
    font-size: 26px;
    font-weight: 800;
    color: {c['text']};
}}
#StatLabel {{
    font-size: 12px;
    color: {c['muted']};
    font-weight: 600;
}}
#TrendUp {{ color: {c['success']}; font-size: 11px; font-weight: 700; }}
#TrendDown {{ color: {c['danger']}; font-size: 11px; font-weight: 700; }}

/* ---------- Buttons ---------- */
QPushButton#PrimaryBtn {{
    background-color: {c['orange']};
    color: white;
    border: 2px solid transparent;
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton#PrimaryBtn:hover {{ background-color: {c['orange_light']}; }}
QPushButton#PrimaryBtn:pressed {{ background-color: #E0630A; }}
QPushButton#PrimaryBtn:focus {{ border: 2px solid {c['deep_navy'] if mode == 'light' else c['white']}; }}
QPushButton#PrimaryBtn:disabled {{ background-color: #FCC59B; color: #FFF7F0; }}

QPushButton#SecondaryBtn {{
    background-color: transparent;
    color: {c['navy'] if mode == 'light' else c['white']};
    border: 1.5px solid {c['border']};
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 600;
    font-size: 13px;
}}
QPushButton#SecondaryBtn:hover {{ border: 1.5px solid {c['orange']}; color: {c['orange']}; }}
QPushButton#SecondaryBtn:pressed {{ background-color: rgba(249,115,22,0.10); border: 1.5px solid {c['orange']}; color: {c['orange']}; }}
QPushButton#SecondaryBtn:focus {{ border: 1.5px solid {c['orange']}; }}
QPushButton#SecondaryBtn:disabled {{ color: {c['muted']}; border: 1.5px solid {c['border']}; background-color: transparent; }}

QPushButton#GhostBtn {{
    background-color: transparent;
    color: {c['muted']};
    border: none;
    padding: 8px 14px;
    font-weight: 600;
}}
QPushButton#GhostBtn:hover {{ color: {c['orange']}; }}

QPushButton#DangerBtn {{
    background-color: {c['danger_bg']};
    color: {c['danger']};
    border: 1px solid {c['danger']};
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 700;
}}
QPushButton#DangerBtn:hover {{ background-color: {c['danger']}; color: white; }}

QPushButton#NavyBtn {{
    background-color: {c['navy']};
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 20px;
    font-weight: 700;
}}
QPushButton#NavyBtn:hover {{ background-color: {c['deep_navy']}; }}

/* ---------- Inputs ---------- */
QLineEdit, QComboBox, QSpinBox {{
    background-color: {c['surface']};
    border: 1.5px solid {c['border']};
    border-radius: 10px;
    padding: 10px 12px;
    color: {c['text']};
    font-size: 13px;
    selection-background-color: {c['orange']};
}}
QLineEdit:focus, QComboBox:focus {{ border: 1.5px solid {c['orange']}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox QAbstractItemView {{
    background-color: {c['surface']};
    border: 1px solid {c['border']};
    selection-background-color: rgba(249,115,22,0.16);
    selection-color: {c['text']};
    outline: none;
    padding: 4px;
}}
QLabel#FieldLabel {{ font-size: 12.5px; font-weight: 600; color: {c['text']}; }}
QLabel#FieldError {{ font-size: 11.5px; color: {c['danger']}; }}
QCheckBox {{ color: {c['text']}; font-size: 12.5px; spacing: 7px; }}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    background-color: {c['surface']};
    border: 1.5px solid {c['border']};
    border-radius: 4px;
}}
QCheckBox::indicator:hover {{ border: 1.5px solid {c['orange']}; }}
QCheckBox::indicator:checked {{
    background-color: {c['orange']};
    border: 1.5px solid {c['orange']};
}}
QRadioButton {{ color: {c['text']}; font-size: 13px; }}

/* ---------- Answer options ---------- */
#OptionCard {{
    background-color: {c['surface']};
    border: 1.5px solid {c['border']};
    border-radius: 12px;
    padding: 14px 16px;
    text-align: left;
    font-size: 13.5px;
    color: {c['text']};
}}
#OptionCard:hover {{ border: 1.5px solid {c['orange_light']}; background-color: rgba(249,115,22,0.05); }}
#OptionCard[selected="true"] {{
    border: 2px solid {c['orange']};
    background-color: rgba(249,115,22,0.10);
    font-weight: 600;
}}
#OptionCard[correct="true"] {{
    border: 2px solid {c['success']};
    background-color: {c['success_bg']};
}}
#OptionCard[incorrect="true"] {{
    border: 2px solid {c['danger']};
    background-color: {c['danger_bg']};
}}
#OptionCard:disabled {{ color: {c['muted']}; }}
#OptionCard:disabled:hover {{ border: 1.5px solid {c['border']}; background-color: {c['surface']}; }}

QPushButton#ThemeTile {{
    background-color: {c['surface']};
    border: 1.5px solid {c['border']};
    border-radius: 10px;
    font-weight: 700;
    font-size: 12.5px;
    color: {c['text']};
}}
QPushButton#ThemeTile:checked {{
    border: 2px solid {c['orange']};
    background-color: rgba(249,115,22,0.08);
    color: {c['orange']};
}}

/* ---------- Progress ---------- */
QProgressBar {{
    background-color: {c['border']};
    border: none;
    border-radius: 6px;
    height: 10px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background-color: {c['orange']};
    border-radius: 6px;
}}

/* ---------- Table ---------- */
QTableWidget {{
    background-color: {c['surface']};
    border: 1px solid {c['border']};
    border-radius: 12px;
    gridline-color: {c['border']};
    selection-background-color: rgba(249,115,22,0.12);
    selection-color: {c['text']};
}}
QHeaderView::section {{
    background-color: {c['bg']};
    color: {c['muted']};
    border: none;
    border-bottom: 1px solid {c['border']};
    padding: 10px;
    font-weight: 700;
    font-size: 11.5px;
}}
QTableWidget::item {{ padding: 8px; border-bottom: 1px solid {c['border']}; }}

/* ---------- Misc ---------- */
/* ---------- Dropdown / context menus ---------- */
QMenu {{
    background-color: {c['surface']};
    color: {c['text']};
    border: 1px solid {c['border']};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    background-color: transparent;
    color: {c['text']};
    padding: 8px 14px;
    border-radius: 6px;
    font-size: 12.5px;
}}
QMenu::item:selected {{
    background-color: rgba(249,115,22,0.12);
    color: {c['text']};
}}
QMenu::item:disabled {{
    color: {c['muted']};
}}
QMenu::separator {{
    height: 1px;
    background-color: {c['border']};
    margin: 6px 4px;
}}

QToolTip {{
    background-color: {c['deep_navy']};
    color: white;
    border: none;
    padding: 6px 10px;
    border-radius: 6px;
    font-size: 11.5px;
}}
QSlider::groove:horizontal {{
    background: {c['border']};
    height: 6px;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {c['orange']};
    width: 16px;
    margin: -6px 0;
    border-radius: 8px;
}}
#Divider {{ background-color: {c['border']}; max-height: 1px; min-height: 1px; }}

/* ---------- Mock exam / practice full-screen surfaces ---------- */
/* These pages are built once at startup and never rebuilt, so their
   panels/text are styled entirely via object name (this stylesheet is
   reapplied on every theme switch) rather than inline hex, which would
   otherwise freeze at whichever theme was active when the app started. */
#ExamBody, #SessionBody {{ background-color: {c['bg']}; }}
#ExamTopBar {{ background-color: {c['navy']}; border: none; border-bottom: 2px solid {c['orange']}; }}
#ExamHeaderTitle {{ color: {c['white']}; font-size: 15px; font-weight: 800; letter-spacing: 1px; }}
#ExamHeaderCaption {{ color: {c['sidebar_text']}; font-size: 10.5px; font-weight: 600; letter-spacing: 0.6px; }}
#ExamHeaderCounter {{ color: {c['white']}; font-size: 12.5px; font-weight: 700; }}
QProgressBar#ExamProgress {{ background-color: rgba(255,255,255,0.16); border: none; border-radius: 3px; }}
QProgressBar#ExamProgress::chunk {{ background-color: {c['orange']}; border-radius: 3px; }}
QProgressBar#ExamPaletteProgress {{ background-color: {c['bg']}; border: none; border-radius: 3px; }}
QProgressBar#ExamPaletteProgress::chunk {{ background-color: {c['orange']}; border-radius: 3px; }}
#ExamTimerChip {{ background-color: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.18); border-radius: 13px; }}
#ExamTimerChip[state="warn"] {{ background-color: rgba(249,115,22,0.18); border: 1px solid rgba(249,115,22,0.55); }}
#ExamTimerChip[state="danger"] {{ background-color: rgba(220,38,38,0.22); border: 1px solid rgba(248,113,113,0.65); }}
#ExamTimerCaption {{ color: {c['sidebar_text']}; font-size: 9px; font-weight: 700; letter-spacing: 1.4px; }}
#ExamTimerValue {{ color: {c['orange_light']}; font-size: 20px; font-weight: 800; font-family: 'Consolas', 'JetBrains Mono', 'Courier New', monospace; }}
#ExamTimerValue[state="warn"] {{ color: #FFB020; }}
#ExamTimerValue[state="danger"] {{ color: #FCA5A5; }}
QPushButton#ExamQuitBtn {{
    background-color: transparent; color: #FCA5A5;
    border: 1px solid rgba(255,255,255,0.25); border-radius: 8px;
    padding: 6px 14px; font-weight: 700; font-size: 11.5px;
}}
QPushButton#ExamQuitBtn:hover {{ background-color: rgba(220,38,38,0.18); border-color: rgba(248,113,113,0.6); }}
#ExamQuestionCard {{ background-color: {c['surface']}; border: 1px solid {c['border']}; border-radius: 16px; }}
#ExamQuestionChip {{
    background-color: {c['navy']}; color: {c['white']};
    border-radius: 10px; padding: 5px 13px;
    font-size: 13px; font-weight: 800; letter-spacing: 0.5px;
}}
#ExamKeyboardHint {{ color: {c['muted']}; font-size: 11px; }}
#ExamSavePill {{
    background-color: {c['success_bg']}; border: 1px solid rgba(22,163,74,0.35);
    border-radius: 10px;
}}
#ExamSaveLabel {{ color: {c['success']}; font-size: 11px; font-weight: 700; }}
#ExamStatChip {{ background-color: {c['bg']}; border: 1px solid {c['border']}; border-radius: 12px; }}
#ExamStatLabel {{ color: {c['muted']}; font-size: 8.5px; font-weight: 700; letter-spacing: 1px; }}
QPushButton#SecondaryBtn[marked="true"] {{
    background-color: rgba(249,115,22,0.12); color: {c['orange']};
    border: 1.5px solid {c['orange']};
}}
#SessionTopBar {{ background-color: {c['surface']}; border-bottom: 1px solid {c['border']}; }}
#ExamActionBar, #SessionActionBar {{ background-color: {c['surface']}; border-top: 1px solid {c['border']}; }}
#ExamNavPanel {{ background-color: {c['surface']}; border-left: 1px solid {c['border']}; }}
#ExamQuestionText, #SessionQuestionText {{ font-size: 16px; font-weight: 600; color: {c['text']}; }}
#ExamNavTitle {{ font-weight: 800; font-size: 14px; color: {c['text']}; }}
QPushButton#ExamToolBtn {{
    background-color: rgba(255,255,255,0.10);
    color: {c['white']};
    border: 1px solid rgba(255,255,255,0.24);
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 11.5px;
    font-weight: 700;
}}
QPushButton#ExamToolBtn:hover {{ background-color: rgba(249,115,22,0.28); }}
QPushButton#ExamFilterBtn {{
    background-color: {c['bg']};
    color: {c['muted']};
    border: 1px solid {c['border']};
    border-radius: 7px;
    padding: 5px 6px;
    font-size: 10px;
    font-weight: 700;
}}
QPushButton#ExamFilterBtn:hover {{ border: 1px solid {c['orange']}; color: {c['orange']}; }}
QPushButton#ExamFilterBtn:checked {{
    background-color: rgba(249,115,22,0.12);
    border: 1.5px solid {c['orange']};
    color: {c['orange']};
}}
#ExamResumeCard {{
    background-color: {c['surface']};
    border: 1px solid {c['orange']};
    border-radius: 14px;
}}
#ExamLegendLabel {{ font-size: 10.5px; color: {c['muted']}; }}
#ExamRulesLabel {{
    background-color: rgba(249,115,22,0.08);
    border: 1px solid rgba(249,115,22,0.22);
    border-radius: 10px;
    color: {c['text']};
    padding: 13px 16px;
    font-size: 12.5px;
}}
#DetailTile {{
    background-color: rgba(249,115,22,0.08);
    border: 1px solid rgba(249,115,22,0.22);
    border-radius: 12px;
}}
/* The calculator stays light even when the student uses ExamPro's dark
   theme, so number keys and the display remain familiar and high contrast. */
#ExamCalculator {{
    background-color: #FFFFFF;
    color: #172033;
    border: 1px solid #E4E7EC;
    border-radius: 12px;
}}
#ExamCalculator QLineEdit {{
    background-color: #FFFFFF;
    color: #172033;
    border: 1px solid #D0D5DD;
    border-radius: 8px;
    selection-background-color: #FFEDD5;
    selection-color: #172033;
}}
#ExamCalculator QPushButton {{
    background-color: #F5F7FA;
    color: #172033;
    border: 1px solid #D0D5DD;
    border-radius: 8px;
    padding: 6px 10px;
    font-weight: 600;
}}
#ExamCalculator QPushButton:hover {{
    background-color: #FFF7ED;
    border: 1px solid #F97316;
    color: #172033;
}}
#ExamCalculator QPushButton#PrimaryBtn {{
    background-color: #F97316;
    color: #FFFFFF;
    border: 1px solid #F97316;
}}
#ExamCalculator QPushButton#PrimaryBtn:hover {{
    background-color: #FF8A3D;
    color: #FFFFFF;
}}
#SessionHeaderLabel {{ font-weight: 700; font-size: 13.5px; color: {c['text']}; }}

/* ---------- Auth / onboarding / splash full-screen surfaces ---------- */
/* Same rationale as above: these are plain QWidget containers whose own
   background must be set via object name (never via a local
   widget.setStyleSheet() call). A local setStyleSheet() on a container
   with styled descendants (buttons, field labels) has been observed to
   shadow the global stylesheet for those descendants — e.g. a PrimaryBtn
   or #FieldLabel losing its own #PrimaryBtn/#FieldLabel rule and instead
   inheriting the ancestor's plain background/border — which is what was
   causing the invisible auth buttons and boxed-looking field labels.
   Routing every such background through this global stylesheet (matched
   by object name only) avoids creating that local stylesheet scope. */
#AuthPageBg {{ background-color: {c['bg']}; }}
#AuthBrandPanel {{ background-color: {c['navy']}; }}
#AuthFormPanel {{ background-color: {c['bg']}; }}
#AuthFormCard {{
    background-color: {c['surface']};
    border: 1px solid {c['border']};
    border-radius: 22px;
}}
#AuthFormTitle {{
    color: {c['text']};
    font-size: 25px;
    font-weight: 800;
}}
#AuthFormSubtitle {{
    color: {c['muted']};
    font-size: 12.5px;
}}
QLabel#AuthFieldLabel {{
    color: {c['text']};
    font-size: 12px;
    font-weight: 700;
}}
QLabel#AuthFormError {{
    color: {c['danger']};
    background-color: {c['danger_bg']};
    border-radius: 8px;
    padding: 7px 9px;
    font-size: 11.5px;
}}
QLabel#AuthFormHint {{
    color: {c['muted']};
    font-size: 10.5px;
}}
QLabel#AuthFormHint[valid="true"] {{ color: {c['success']}; }}
QLabel#AuthLegalLinks {{
    color: {c['muted']};
    font-size: 11.5px;
}}
QLabel#AuthLegalLinks a {{
    color: {c['orange']};
    font-weight: 700;
    text-decoration: none;
}}
QPushButton#AuthTextLink {{
    background-color: transparent;
    border: none;
    color: {c['orange']};
    padding: 4px 0;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#AuthTextLink:hover {{ color: {c['orange_light']}; }}
QPushButton#AuthTextLink:focus {{ color: {c['orange_light']}; border-bottom: 1px solid {c['orange']}; }}
QWidget#PasswordField {{
    background-color: {c['surface']};
    border: 1.5px solid {c['border']};
    border-radius: 10px;
}}
QWidget#PasswordField[focused="true"] {{ border: 1.5px solid {c['orange']}; }}
QLineEdit#PasswordFieldInput {{
    background-color: transparent;
    border: none;
    padding: 8px 2px;
    color: {c['text']};
    font-size: 13px;
}}
QToolButton#PasswordToggle {{
    background-color: transparent;
    border: none;
    border-radius: 7px;
}}
QToolButton#PasswordToggle:hover {{ background-color: rgba(249, 115, 22, 0.10); }}
QToolButton#PasswordToggle:checked {{ background-color: rgba(249, 115, 22, 0.14); }}
#AuthExamLogosTitle {{
    color: {c['sidebar_text']};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.2px;
}}
#AuthExamLogoTile {{
    background-color: rgba(255, 255, 255, 0.96);
    border: 1px solid rgba(255, 255, 255, 0.38);
    border-radius: 14px;
}}
#AuthExamLogoTile:hover {{
    background-color: {c['white']};
    border: 1px solid {c['orange']};
}}
#OnboardingRoot {{ background-color: {c['bg']}; }}
#OnboardingHeader {{ background-color: {c['surface']}; border-bottom: 1px solid {c['border']}; }}
#OnboardingFooter {{ background-color: {c['surface']}; border-top: 1px solid {c['border']}; }}
#SplashRoot {{ background-color: {c['navy']}; }}
#ExplanationBox {{
    font-size: 12.5px; color: {c['text']};
    background-color: {c['bg']}; border-radius: 8px; padding: 10px;
}}
#Toast {{
    background-color: {c['deep_navy']};
    border-radius: 10px;
    color: white;
}}
QPushButton#PillTab {{
    background-color: {c['surface']};
    border: 1.5px solid {c['border']};
    border-radius: 8px;
    padding: 4px 16px;
    font-weight: 600;
    font-size: 12px;
    color: {c['muted']};
}}
QPushButton#PillTab:checked {{
    border: 1.5px solid {c['orange']};
    color: {c['orange']};
    background-color: rgba(249,115,22,0.08);
}}
#Badge {{
    background-color: rgba(249,115,22,0.14);
    color: {c['orange']};
    border-radius: 8px;
    font-weight: 700;
    font-size: 10.5px;
}}
#BadgeMuted {{
    background-color: {c['bg']};
    color: {c['muted']};
    border-radius: 8px;
    font-size: 10.5px;
    font-weight: 600;
}}
"""
