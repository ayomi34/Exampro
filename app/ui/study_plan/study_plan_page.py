"""Date-based Study Plan page: a real scheduled period (start date -> end
date), one actionable entry per day, each locked to a subject drawn only
from the student's own onboarding subject selection."""
from datetime import date, datetime

from PySide6.QtCore import Qt, Signal, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QScrollArea,
    QProgressBar, QDateEdit, QSpinBox, QGridLayout, QSizePolicy,
)

from app.services import study_plan_service
from app.services.study_plan_service import StudyPlanError
from app.services.onboarding_service import get_active_subjects
from app.ui.components.cards import Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.ui.components.empty_state import EmptyState
from app.ui.components.toast import show_toast
from app.utils.live_theme import c
from app.utils.layout_helpers import clear_layout

REVIEW_LABEL = "Review Day"

_STATUS_STYLE = {
    "upcoming": ("#94A3B8", "🔒 UPCOMING"),
    "today": ("#F97316", "READY"),
    "in_progress": ("#F97316", "IN PROGRESS"),
    "completed": ("#16A34A", "✓ COMPLETED"),
    "missed": ("#DC2626", "MISSED"),
    "review": ("#0B1F3A", "REVIEW"),
}


def _status_badge(status):
    color, text = _STATUS_STYLE.get(status, ("#94A3B8", status.upper()))
    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"background-color: rgba(0,0,0,0.04); color: {color}; font-size: 10px; "
        f"font-weight: 800; letter-spacing: 0.5px; border-radius: 6px; padding: 3px 8px;")
    return lbl


class StudyPlanPage(QWidget):
    start_practice_requested = Signal(int)   # study_plan_entry id

    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        self.layout_ = QVBoxLayout(content)
        self.layout_.setContentsMargins(28, 24, 28, 28)
        self.layout_.setSpacing(20)
        self.layout_.setAlignment(Qt.AlignTop)

        title = QLabel("Study Plan")
        title.setObjectName("PageTitle")
        self.layout_.addWidget(title)
        sub = QLabel("A dated, actionable schedule built from your selected subjects.")
        sub.setObjectName("PageSubtitle")
        self.layout_.addWidget(sub)

        self.today_card = Card(padding=22)
        self.layout_.addWidget(self.today_card)

        range_title = QLabel("Study Plan Period")
        range_title.setObjectName("SectionTitle")
        self.layout_.addWidget(range_title)

        self.range_card = Card(padding=20)
        range_layout = QHBoxLayout()
        range_layout.setSpacing(14)

        start_col = QVBoxLayout()
        start_lbl = QLabel("Start Date")
        start_lbl.setObjectName("FieldLabel")
        start_col.addWidget(start_lbl)
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDisplayFormat("dd MMM yyyy")
        self.start_date_edit.setMinimumHeight(38)
        start_col.addWidget(self.start_date_edit)
        range_layout.addLayout(start_col)

        end_col = QVBoxLayout()
        end_lbl = QLabel("End Date")
        end_lbl.setObjectName("FieldLabel")
        end_col.addWidget(end_lbl)
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDisplayFormat("dd MMM yyyy")
        self.end_date_edit.setMinimumHeight(38)
        end_col.addWidget(self.end_date_edit)
        range_layout.addLayout(end_col)

        range_layout.addStretch()
        apply_btn = PrimaryButton("Update Plan Period")
        apply_btn.clicked.connect(self._apply_range)
        btn_col = QVBoxLayout()
        btn_col.addWidget(QLabel(""))
        btn_col.addWidget(apply_btn)
        range_layout.addLayout(btn_col)

        self.range_card.layout_().addLayout(range_layout)
        self.layout_.addWidget(self.range_card)

        schedule_title = QLabel("Daily Schedule")
        schedule_title.setObjectName("SectionTitle")
        self.layout_.addWidget(schedule_title)

        self.schedule_container = QVBoxLayout()
        self.schedule_container.setSpacing(12)
        self.layout_.addLayout(self.schedule_container)

    # ------------------------------------------------------------------
    def refresh(self, user_id):
        self.user_id = user_id
        self.active_subjects = get_active_subjects(user_id)
        self._render_today()
        self._render_range()
        self._render_schedule()

    def _render_today(self):
        tl = self.today_card.layout_()
        clear_layout(tl)
        header = QLabel("Today's Study Plan")
        header.setObjectName("SectionTitle")
        tl.addWidget(header)

        entry = study_plan_service.get_today_view(self.user_id)
        if not entry:
            empty_lbl = QLabel("No study session scheduled for today.")
            empty_lbl.setObjectName("MutedLabel")
            tl.addWidget(empty_lbl)
            return

        date_row = QHBoxLayout()
        date_lbl = QLabel(f"{entry['weekday']} • {entry['date_display']}")
        date_lbl.setObjectName("MutedLabel")
        date_row.addWidget(date_lbl)
        date_row.addStretch()
        date_row.addWidget(_status_badge(entry["status"]))
        tl.addLayout(date_row)

        if entry["is_review"]:
            review_lbl = QLabel("📖  Review Day — go over your bookmarked and missed questions.")
            review_lbl.setWordWrap(True)
            review_lbl.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {c('text')};")
            tl.addWidget(review_lbl)
            return

        subj_lbl = QLabel(entry["subject"])
        subj_lbl.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {c('text')};")
        tl.addWidget(subj_lbl)

        if entry["status"] == "completed":
            done_lbl = QLabel(f"✓ Today's Goal Completed — {entry['completed']} / {entry['target']} Questions")
            done_lbl.setStyleSheet("color: #16A34A; font-weight: 700; font-size: 13px;")
            tl.addWidget(done_lbl)
        else:
            bar = QProgressBar()
            bar.setRange(0, max(1, entry["target"]))
            bar.setValue(entry["completed"])
            bar.setFixedHeight(10)
            bar.setTextVisible(False)
            tl.addWidget(bar)
            prog_lbl = QLabel(f"{entry['completed']} / {entry['target']} completed")
            prog_lbl.setObjectName("MutedLabel")
            tl.addWidget(prog_lbl)

            start_btn = PrimaryButton("Start Practice", "play")
            start_btn.clicked.connect(lambda: self.start_practice_requested.emit(entry["id"]))
            tl.addWidget(start_btn, alignment=Qt.AlignLeft)

    def _render_range(self):
        view = study_plan_service.get_plan_view(self.user_id)
        today = QDate.currentDate()
        start = QDate.fromString(view["start_date"], "yyyy-MM-dd") if view["start_date"] else today
        end = QDate.fromString(view["end_date"], "yyyy-MM-dd") if view["end_date"] else today.addDays(6)
        self.start_date_edit.setDate(start)
        self.end_date_edit.setDate(end)

    def _render_schedule(self):
        clear_layout(self.schedule_container)
        view = study_plan_service.get_plan_view(self.user_id)

        if not view["entries"]:
            self.schedule_container.addWidget(EmptyState(
                "study-plan", "No schedule yet",
                "Set a start and end date above to generate your daily study schedule."))
            return

        for entry in view["entries"]:
            self.schedule_container.addWidget(self._build_day_card(entry))

    def _build_day_card(self, entry):
        card = Card(padding=16)
        row = QHBoxLayout()
        row.setSpacing(14)

        date_col = QVBoxLayout()
        date_col.setSpacing(2)
        weekday_lbl = QLabel(entry["weekday"])
        weekday_lbl.setStyleSheet(f"font-weight: 800; font-size: 13px; color: {c('text')};")
        date_col.addWidget(weekday_lbl)
        date_lbl = QLabel(entry["date_display"])
        date_lbl.setObjectName("MutedLabel")
        date_col.addWidget(date_lbl)
        date_col_wrap = QWidget()
        date_col_wrap.setLayout(date_col)
        date_col_wrap.setMinimumWidth(110)
        row.addWidget(date_col_wrap)

        if entry["is_review"]:
            review_lbl = QLabel("📖  " + REVIEW_LABEL)
            review_lbl.setStyleSheet(f"font-weight: 700; color: {c('text')}; font-size: 13px;")
            row.addWidget(review_lbl, 1)
            row.addWidget(_status_badge("review"))
            card.layout_().addLayout(row)
            return card

        subj_combo = QComboBox()
        subj_combo.addItems(self.active_subjects)
        idx = subj_combo.findText(entry["subject"] or "")
        subj_combo.setCurrentIndex(idx if idx >= 0 else 0)
        subj_combo.setMinimumHeight(36)
        subj_combo.setMinimumWidth(180)
        subj_combo.currentTextChanged.connect(
            lambda text, d=entry["date"], t=entry["target"]: self._on_day_changed(d, text, t))
        row.addWidget(subj_combo, 1)

        target_spin = QSpinBox()
        target_spin.setRange(1, 200)
        target_spin.setValue(entry["target"] or 20)
        target_spin.setSuffix(" Qs")
        target_spin.setMinimumHeight(36)
        target_spin.valueChanged.connect(
            lambda val, d=entry["date"]: self._on_target_changed(d, val))
        row.addWidget(target_spin)

        row.addWidget(_status_badge(entry["status"]))

        status = entry["status"]
        if status == "completed":
            action_btn = SecondaryButton("Review", "eye")
            action_btn.clicked.connect(lambda: self.start_practice_requested.emit(entry["id"]))
        elif status == "upcoming":
            # Locked — future-dated sessions cannot be started early. This
            # is a UI convenience only; the same rule is enforced again in
            # study_plan_service.practice_config_for_entry() regardless of
            # how the request reaches it.
            action_btn = SecondaryButton(f"Available {entry['date_display']}", "lock")
            action_btn.setEnabled(False)
            action_btn.setToolTip(f"This session unlocks on {entry['date_display']}.")
        elif status == "in_progress":
            action_btn = PrimaryButton("Continue Practice", "play")
            action_btn.clicked.connect(lambda: self.start_practice_requested.emit(entry["id"]))
        elif status == "missed":
            action_btn = PrimaryButton("Practice Now", "play")
            action_btn.clicked.connect(lambda: self.start_practice_requested.emit(entry["id"]))
        else:   # "today" / ready
            action_btn = PrimaryButton("Start Practice", "play")
            action_btn.clicked.connect(lambda: self.start_practice_requested.emit(entry["id"]))
        row.addWidget(action_btn)

        card.layout_().addLayout(row)

        if status == "missed":
            missed_lbl = QLabel("This study session was not completed.")
            missed_lbl.setStyleSheet("color: #DC2626; font-size: 11.5px;")
            card.layout_().addWidget(missed_lbl)

        if status == "completed" and entry.get("score") is not None:
            score_lbl = QLabel(f"Score: {entry['score']}%")
            score_lbl.setStyleSheet("color: #16A34A; font-weight: 700; font-size: 12px;")
            card.layout_().addWidget(score_lbl)

        prog_row = QHBoxLayout()
        bar = QProgressBar()
        bar.setRange(0, max(1, entry["target"]))
        bar.setValue(entry["completed"])
        bar.setFixedHeight(7)
        bar.setTextVisible(False)
        prog_row.addWidget(bar, 1)
        prog_lbl = QLabel(f"{entry['completed']} / {entry['target']}")
        prog_lbl.setObjectName("MutedLabel")
        prog_row.addWidget(prog_lbl)
        card.layout_().addLayout(prog_row)

        return card

    # ------------------------------------------------------------------
    def _apply_range(self):
        start = self.start_date_edit.date().toString("yyyy-MM-dd")
        end = self.end_date_edit.date().toString("yyyy-MM-dd")
        try:
            study_plan_service.set_plan_range(self.user_id, start, end)
            show_toast(self.window(), "Study plan period updated.", "success")
            self.refresh(self.user_id)
        except StudyPlanError as e:
            show_toast(self.window(), str(e), "error")

    def _on_day_changed(self, study_date, subject_name, target):
        try:
            study_plan_service.set_day(self.user_id, study_date, subject_name=subject_name,
                                        target_questions=target)
            self._render_schedule()
        except StudyPlanError as e:
            show_toast(self.window(), str(e), "error")
            self._render_schedule()

    def _on_target_changed(self, study_date, target):
        db_entry = None
        view = study_plan_service.get_plan_view(self.user_id)
        for e in view["entries"]:
            if e["date"] == study_date:
                db_entry = e
                break
        if not db_entry or db_entry["is_review"]:
            return
        try:
            study_plan_service.set_day(self.user_id, study_date, subject_name=db_entry["subject"],
                                        target_questions=target)
        except StudyPlanError as e:
            show_toast(self.window(), str(e), "error")
