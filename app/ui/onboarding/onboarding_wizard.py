"""First-time-user onboarding wizard.

This wizard is the single source of truth for a student's active-subject
profile (see app.services.onboarding_service). It is mandatory: there is
no skip/close/bypass route to the dashboard, every applicable step
requires a valid answer before Next becomes clickable, English Language
and Mathematics can never be deselected, and progress is persisted after
every step so closing the app mid-onboarding never loses answers already
given.
"""
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
    QButtonGroup, QFrame, QGridLayout, QSizePolicy, QScrollArea,
)

from app.config import APP_NAME, EXAMINATIONS, STUDY_GOALS, DAILY_TARGETS, ALL_SUBJECTS, MANDATORY_SUBJECTS
from app.services.onboarding_service import complete_onboarding, save_progress, get_profile, get_active_subjects
from app.repositories.repo import UserSubjectRepository
from app.database.db import get_session
from app.ui.components.buttons import PrimaryButton, GhostButton
from app.utils.icons import icon as get_icon

STEP_TITLES = ["Welcome", "Examination", "Subjects", "Study Goal", "Daily Target", "Finish"]


class SelectableTile(QPushButton):
    """A large selectable option card. Sized to its content — padding and
    spacing are generous by default, and the card grows to fit whatever
    title/subtitle text it's given rather than clipping it."""

    def __init__(self, title, subtitle="", icon_name="check", parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(64)   # a floor only — real height comes from content below
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.setStyleSheet("""
            QPushButton {
                background-color: white; border: 1.5px solid #E4E7EC; border-radius: 12px;
                text-align: left;
            }
            QPushButton:hover { border: 1.5px solid #FF8A3D; }
            QPushButton:checked { border: 2px solid #F97316; background-color: rgba(249,115,22,0.06); }
            QPushButton:focus { border: 2px solid #0B1F3A; }
        """)
        layout = QHBoxLayout(self)
        # IMPORTANT: Qt does NOT apply a QPushButton's QSS `padding` to a
        # custom child layout set directly on that button (verified: the
        # button's contentsRect() equals its full rect() regardless of any
        # `padding` declared in the stylesheet above). The layout's own
        # margins are therefore the *only* real spacing mechanism here —
        # this is deliberately generous, not decorative.
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(18)   # generous gap between icon and text so they never crowd each other

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(42, 42)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: rgba(11,31,58,0.06); border-radius: 11px;")
        icon_lbl.setPixmap(get_icon(icon_name, "#0B1F3A").pixmap(QSize(18, 18)))
        layout.addWidget(icon_lbl, alignment=Qt.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(6)
        t = QLabel(title)
        t.setStyleSheet("font-size: 15px; font-weight: 700; color: #172033;")
        t.setWordWrap(True)
        t.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        text_col.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setStyleSheet("font-size: 12.5px; color: #667085; line-height: 140%;")
            s.setWordWrap(True)
            s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
            text_col.addWidget(s)
        layout.addLayout(text_col, 1)


class SubjectTile(QPushButton):
    """A compact subject toggle. Required subjects (English Language,
    Mathematics) render permanently checked with a lock glyph and cannot
    be turned off — attempting to uncheck one snaps it back on."""

    def __init__(self, subject, required=False, parent=None):
        super().__init__(parent)
        self.subject = subject
        self.required = required
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor if not required else Qt.ArrowCursor)
        self.setMinimumHeight(46)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        label = f"🔒  {subject}" if required else subject
        self.setText(label)
        if required:
            self.setToolTip(f"{subject} is a required subject and cannot be removed.")
        self.setStyleSheet("""
            QPushButton { background: white; border: 1.5px solid #E4E7EC; border-radius: 10px;
                          padding: 6px 12px; font-size: 12.5px; font-weight: 600; color: #172033;
                          text-align: left; }
            QPushButton:hover { border: 1.5px solid #FF8A3D; }
            QPushButton:checked { border: 2px solid #F97316; background-color: rgba(249,115,22,0.08); color: #F97316; }
            QPushButton:focus { border: 2px solid #0B1F3A; }
        """)
        if required:
            self.setChecked(True)
            self.toggled.connect(self._prevent_uncheck)

    def _prevent_uncheck(self, checked):
        if not checked:
            self.setChecked(True)


class OnboardingWizard(QWidget):
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # Backgrounds are set via object name (styles/theme.py), never via
        # a local widget.setStyleSheet() call — a local stylesheet on an
        # ancestor with styled descendants (buttons, tiles) shadows the
        # global stylesheet for those descendants.
        self.setObjectName("OnboardingRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.user_id = None
        self.selected_exam = None
        self.selected_subjects = set(MANDATORY_SUBJECTS)
        self.selected_goal = None
        self.selected_target = 20

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # progress header
        header = QWidget()
        header.setObjectName("OnboardingHeader")
        header.setAttribute(Qt.WA_StyledBackground, True)
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(50, 20, 50, 16)
        header_layout.setSpacing(10)

        top_row = QHBoxLayout()
        logo = QLabel(APP_NAME)
        logo.setStyleSheet("font-weight: 800; font-size: 15px; color: #0B1F3A;")
        top_row.addWidget(logo)
        top_row.addStretch()
        self.step_lbl = QLabel("Step 1 of 6")
        self.step_lbl.setObjectName("MutedLabel")
        top_row.addWidget(self.step_lbl)
        header_layout.addLayout(top_row)

        self.dots_row = QHBoxLayout()
        self.dots_row.setSpacing(6)
        self.dots = []
        for i in range(len(STEP_TITLES)):
            dot = QFrame()
            dot.setFixedHeight(5)
            dot.setStyleSheet("background-color: #E4E7EC; border-radius: 2px;")
            self.dots.append(dot)
            self.dots_row.addWidget(dot, 1)
        header_layout.addLayout(self.dots_row)
        root.addWidget(header)

        # ---- body: scrollable, so tall steps (e.g. the subjects grid)
        # never get clipped or push the Back/Next footer off-screen on
        # smaller windows — the footer below lives in its own dedicated
        # widget outside this scroll area, so it never scrolls away. ----
        self.stack = QStackedWidget()

        body_scroll = QScrollArea()
        body_scroll.setWidgetResizable(True)
        body_scroll.setFrameShape(QFrame.NoFrame)
        body_scroll.setObjectName("OnboardingScroll")
        body_scroll.setWidget(self.stack)
        root.addWidget(body_scroll, 1)

        self.stack.addWidget(self._build_welcome_step())
        self.stack.addWidget(self._build_exam_step())
        self.stack.addWidget(self._build_subjects_step())
        self.stack.addWidget(self._build_goal_step())
        self.stack.addWidget(self._build_target_step())
        self.stack.addWidget(self._build_finish_step())

        # footer nav — a dedicated, always-visible container. No skip,
        # close, or "go to dashboard" control exists anywhere here or
        # elsewhere in the wizard: Next is the only way forward, and it
        # only becomes clickable once the current step is answered.
        footer = QWidget()
        footer.setObjectName("OnboardingFooter")
        footer.setAttribute(Qt.WA_StyledBackground, True)
        footer_outer = QVBoxLayout(footer)
        footer_outer.setContentsMargins(50, 10, 50, 16)
        footer_outer.setSpacing(8)

        self.hint_lbl = QLabel("")
        self.hint_lbl.setObjectName("FieldError")
        self.hint_lbl.setAlignment(Qt.AlignRight)
        self.hint_lbl.hide()
        footer_outer.addWidget(self.hint_lbl)

        footer_layout = QHBoxLayout()
        self.back_btn = GhostButton("Back")
        self.back_btn.clicked.connect(self._go_back)
        footer_layout.addWidget(self.back_btn)
        footer_layout.addStretch()
        self.next_btn = PrimaryButton("Get Started")
        self.next_btn.clicked.connect(self._go_next)
        footer_layout.addWidget(self.next_btn)
        footer_outer.addLayout(footer_layout)
        root.addWidget(footer)

        self._update_step_ui()

    # ---------- Step builders -----------------------------------------------
    def _center_wrap(self, inner, max_width=620, force_width=False):
        wrap = QWidget()
        outer = QVBoxLayout(wrap)
        outer.setAlignment(Qt.AlignCenter)
        outer.setContentsMargins(20, 20, 20, 20)
        if force_width:
            # `addWidget(..., alignment=...)` sizes a widget to its natural
            # sizeHint, not to max_width — setMaximumWidth alone only caps
            # an already-larger sizeHint, it never stretches a *smaller*
            # one up to the cap. That's what made the goal-step cards end
            # up far narrower than the exam-step cards even though both
            # used the same max_width: short titles have a small natural
            # sizeHint, long ones don't. Fixing the width outright makes
            # every card in a grid step the same reliable size regardless
            # of how short or long its own text happens to be.
            inner.setFixedWidth(max_width)
        else:
            inner.setMaximumWidth(max_width)
        outer.addWidget(inner, alignment=Qt.AlignCenter)
        return wrap

    def _build_welcome_step(self):
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(84, 84)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #0B1F3A; border-radius: 42px;")
        icon_lbl.setPixmap(get_icon("logo", "#F97316").pixmap(QSize(38, 38)))
        layout.addWidget(icon_lbl, alignment=Qt.AlignCenter)

        title = QLabel(f"Welcome to {APP_NAME}!")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: 800; color: #172033;")
        layout.addWidget(title)

        sub = QLabel("Let's personalize your study experience in a few quick steps "
                      "so we can build the right practice plan for you.")
        sub.setAlignment(Qt.AlignCenter)
        sub.setWordWrap(True)
        sub.setStyleSheet("font-size: 13.5px; color: #667085;")
        layout.addWidget(sub)
        return self._center_wrap(inner, max_width=560)

    def _build_exam_step(self):
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setSpacing(14)
        layout.addWidget(self._step_heading("Which examination are you preparing for?",
                                             "This helps us tailor your question bank and mock exams."))

        self.exam_group = QButtonGroup(inner)
        self.exam_group.setExclusive(True)
        icons = {"WAEC": "waec", "NECO": "neco", "UTME": "utme", "Mixed Practice": "shuffle"}
        subs = {
            "WAEC": "West African Examinations Council",
            "NECO": "National Examinations Council",
            "UTME": "Joint Admissions and Matriculation Board",
            "Mixed Practice": "Practice across all examination types",
        }
        grid_wrap = QWidget()
        grid = QGridLayout(grid_wrap)
        grid.setSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        # 2 x 2: exactly four options, two per row.
        for i, exam in enumerate(EXAMINATIONS):
            tile = SelectableTile(exam, subs[exam], icons[exam])
            tile.setMinimumHeight(136)
            tile.clicked.connect(lambda checked, e=exam: self._select_exam(e))
            self.exam_group.addButton(tile)
            grid.addWidget(tile, i // 2, i % 2)
        layout.addWidget(grid_wrap)
        return self._center_wrap(inner, max_width=504, force_width=True)

    def _build_subjects_step(self):
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setSpacing(14)
        layout.addWidget(self._step_heading(
            "Select your preferred subjects",
            "English Language and Mathematics are required for every student. "
            "Add any other subjects you'd like to focus on."))

        grid_wrap = QWidget()
        grid = QGridLayout(grid_wrap)
        grid.setSpacing(10)
        self.subject_buttons = {}
        # Required subjects always lead the grid so they're immediately visible.
        ordered = list(MANDATORY_SUBJECTS) + [s for s in ALL_SUBJECTS if s not in MANDATORY_SUBJECTS]
        for i, subj in enumerate(ordered):
            required = subj in MANDATORY_SUBJECTS
            btn = SubjectTile(subj, required=required)
            if not required:
                btn.clicked.connect(lambda checked, s=subj: self._toggle_subject(s, checked))
            self.subject_buttons[subj] = btn
            grid.addWidget(btn, i // 3, i % 3)
        layout.addWidget(grid_wrap)
        return self._center_wrap(inner, max_width=660)

    def _build_goal_step(self):
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setSpacing(14)
        layout.addWidget(self._step_heading("What's your main study goal?",
                                             "We'll use this to shape reminders and recommendations."))
        self.goal_group = QButtonGroup(inner)
        self.goal_group.setExclusive(True)
        grid_wrap = QWidget()
        grid = QGridLayout(grid_wrap)
        grid.setSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        # 3 x 2: five options fill the grid row-by-row; the sixth cell
        # (row 2, col 1) is simply left empty rather than forcing a spacer
        # widget — QGridLayout already leaves an unaddressed cell blank.
        for i, goal in enumerate(STUDY_GOALS):
            tile = SelectableTile(goal, icon_name="target")
            tile.setMinimumHeight(104)
            tile.clicked.connect(lambda checked, g=goal: self._select_goal(g))
            self.goal_group.addButton(tile)
            grid.addWidget(tile, i // 2, i % 2)
        layout.addWidget(grid_wrap)
        return self._center_wrap(inner, max_width=504, force_width=True)

    def _build_target_step(self):
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setSpacing(14)
        layout.addWidget(self._step_heading("Set your daily practice target",
                                             "How many questions would you like to practice each day?"))
        self.target_group = QButtonGroup(inner)
        self.target_group.setExclusive(True)
        row = QHBoxLayout()
        row.setSpacing(10)
        for target in DAILY_TARGETS:
            tile = QPushButton(f"{target}\nquestions")
            tile.setCheckable(True)
            tile.setCursor(Qt.PointingHandCursor)
            tile.setMinimumSize(96, 78)
            tile.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
            tile.setStyleSheet("""
                QPushButton { background: white; border: 1.5px solid #E4E7EC; border-radius: 12px;
                              font-weight: 700; font-size: 13px; color: #172033; }
                QPushButton:hover { border: 1.5px solid #FF8A3D; }
                QPushButton:checked { border: 2px solid #F97316; background-color: rgba(249,115,22,0.08); color: #F97316; }
                QPushButton:focus { border: 2px solid #0B1F3A; }
            """)
            tile.clicked.connect(lambda checked, t=target: self._select_target(t))
            self.target_group.addButton(tile)
            if target == 20:
                tile.setChecked(True)
            row.addWidget(tile)
        layout.addLayout(row)
        return self._center_wrap(inner, max_width=580)

    def _build_finish_step(self):
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(84, 84)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: rgba(22,163,74,0.12); border-radius: 42px;")
        icon_lbl.setPixmap(get_icon("check-circle", "#16A34A").pixmap(QSize(38, 38)))
        layout.addWidget(icon_lbl, alignment=Qt.AlignCenter)

        title = QLabel("You're all set!")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: 800; color: #172033;")
        layout.addWidget(title)

        self.finish_summary = QLabel("")
        self.finish_summary.setAlignment(Qt.AlignCenter)
        self.finish_summary.setWordWrap(True)
        self.finish_summary.setStyleSheet("font-size: 13px; color: #667085;")
        layout.addWidget(self.finish_summary)
        return self._center_wrap(inner, max_width=560)

    def _step_heading(self, title, subtitle):
        wrap = QWidget()
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 0, 8)
        layout.setSpacing(4)
        t = QLabel(title)
        t.setStyleSheet("font-size: 19px; font-weight: 800; color: #172033;")
        t.setWordWrap(True)
        layout.addWidget(t)
        s = QLabel(subtitle)
        s.setStyleSheet("font-size: 12.5px; color: #667085;")
        s.setWordWrap(True)
        layout.addWidget(s)
        return wrap

    # ---------- Selection handlers -----------------------------------------
    def _select_exam(self, exam):
        self.selected_exam = exam
        self._refresh_validation()

    def _toggle_subject(self, subject, checked):
        if subject in MANDATORY_SUBJECTS:
            return   # required subjects can never be removed
        if checked:
            self.selected_subjects.add(subject)
        else:
            self.selected_subjects.discard(subject)
        self._refresh_validation()

    def _select_goal(self, goal):
        self.selected_goal = goal
        self._refresh_validation()

    def _select_target(self, target):
        self.selected_target = target
        self._refresh_validation()

    # ---------- Validation ---------------------------------------------
    def _current_step_valid(self):
        idx = self.stack.currentIndex()
        if idx == 1:
            return self.selected_exam is not None
        if idx == 2:
            return set(MANDATORY_SUBJECTS).issubset(self.selected_subjects)
        if idx == 3:
            return self.selected_goal is not None
        if idx == 4:
            return self.selected_target is not None
        return True   # Welcome and Finish have no gated selection of their own

    def _validation_message(self):
        idx = self.stack.currentIndex()
        return {
            1: "Please select an examination before continuing.",
            2: "English Language and Mathematics are required subjects.",
            3: "Please select a study goal before continuing.",
            4: "Please select a daily practice target before continuing.",
        }.get(idx, "")

    def _refresh_validation(self):
        valid = self._current_step_valid()
        self.next_btn.setEnabled(valid)
        if valid:
            self.hint_lbl.hide()
        else:
            self.hint_lbl.setText(self._validation_message())
            self.hint_lbl.show()

    # ---------- Navigation ----------------------------------------------
    def start_for_user(self, user_id):
        """Loads whatever the student has already answered — whether from
        a previous session that was closed mid-onboarding, or from a
        completed profile via 'Restart Onboarding' — so nothing already
        answered is ever lost or presented as blank. A genuinely new
        registration (no prior answers at all) starts with English
        Language and Mathematics pre-checked (they're required anyway)
        and every other step empty, so Next stays disabled until the
        student actually makes each choice themselves."""
        self.user_id = user_id
        profile = get_profile(user_id)
        existing_subjects = UserSubjectRepository(get_session()).get_names(user_id)
        has_progress = bool(existing_subjects) or (profile.onboarding_step or 0) > 0

        if has_progress:
            self.selected_exam = profile.examination
            self.selected_subjects = set(existing_subjects) if existing_subjects else set(MANDATORY_SUBJECTS)
            self.selected_goal = profile.study_goal
            self.selected_target = profile.daily_target or 20
            start_index = profile.onboarding_step or 0
        else:
            self.selected_exam = None
            self.selected_subjects = set(MANDATORY_SUBJECTS)
            self.selected_goal = None
            self.selected_target = 20
            start_index = 0

        for btn in self.exam_group.buttons():
            btn.setChecked(False)
        if self.selected_exam in EXAMINATIONS:
            self.exam_group.buttons()[EXAMINATIONS.index(self.selected_exam)].setChecked(True)

        for name, btn in self.subject_buttons.items():
            btn.setChecked(name in self.selected_subjects or btn.required)

        for btn in self.goal_group.buttons():
            btn.setChecked(False)
        if self.selected_goal in STUDY_GOALS:
            self.goal_group.buttons()[STUDY_GOALS.index(self.selected_goal)].setChecked(True)

        for btn in self.target_group.buttons():
            btn.setChecked(False)
        if self.selected_target in DAILY_TARGETS:
            self.target_group.buttons()[DAILY_TARGETS.index(self.selected_target)].setChecked(True)
        elif DAILY_TARGETS:
            self.selected_target = 20
            self.target_group.buttons()[DAILY_TARGETS.index(20)].setChecked(True)

        self.stack.setCurrentIndex(min(max(start_index, 0), len(STEP_TITLES) - 1))
        self._update_step_ui()

    def _go_next(self):
        idx = self.stack.currentIndex()
        if not self._current_step_valid():
            # Safety net — Next should already be disabled for an invalid
            # step, so this should be unreachable, but never silently
            # advance if it somehow is.
            self._refresh_validation()
            return

        if idx == len(STEP_TITLES) - 1:
            complete_onboarding(self.user_id, self.selected_exam, sorted(self.selected_subjects),
                                 self.selected_goal, self.selected_target)
            self.finished.emit()
            return

        if self.user_id:
            save_progress(self.user_id, step=idx + 1, examination=self.selected_exam,
                           subjects=sorted(self.selected_subjects), goal=self.selected_goal,
                           target=self.selected_target)

        if idx == len(STEP_TITLES) - 2:
            self.finish_summary.setText(
                f"You're preparing for <b>{self.selected_exam}</b>, focusing on "
                f"<b>{len(self.selected_subjects)}</b> subject(s), with a goal to "
                f"<b>{(self.selected_goal or '').lower()}</b> — practicing "
                f"<b>{self.selected_target}</b> questions a day. You can change this anytime "
                f"from Settings."
            )

        self.stack.setCurrentIndex(idx + 1)
        self._update_step_ui()

    def _go_back(self):
        idx = self.stack.currentIndex()
        if idx == 0:
            return
        self.stack.setCurrentIndex(idx - 1)
        self._update_step_ui()

    def _update_step_ui(self):
        idx = self.stack.currentIndex()
        self.step_lbl.setText(f"Step {idx + 1} of {len(STEP_TITLES)}")
        for i, dot in enumerate(self.dots):
            color = "#F97316" if i <= idx else "#E4E7EC"
            dot.setStyleSheet(f"background-color: {color}; border-radius: 2px;")
        self.back_btn.setVisible(idx > 0)
        is_finish = idx == len(STEP_TITLES) - 1
        self.next_btn.setText(
            "Start Practicing" if is_finish else ("Continue" if idx > 0 else "Let's Begin"))
        self._refresh_validation()
