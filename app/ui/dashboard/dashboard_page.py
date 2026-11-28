from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QScrollArea, QSizePolicy,
    QProgressBar,
)

from app.config import EXAMINATIONS
from app.services.stats_service import dashboard_stats
from app.services import study_plan_service
from app.ui.components.cards import StatCard, HeroCard, ExamCard, Card
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.utils.live_theme import c


class DashboardPage(QWidget):
    navigate_practice = Signal(str)      # exam code
    navigate_practice_generic = Signal()
    start_practice_requested = Signal(int)   # study_plan_entry id
    view_study_plan_requested = Signal()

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

        title = QLabel("Overview")
        title.setObjectName("PageTitle")
        self.layout_.addWidget(title)

        self.stats_grid = QGridLayout()
        self.stats_grid.setSpacing(16)
        self.layout_.addLayout(self.stats_grid)

        self.today_plan_card = Card(padding=22)
        self.layout_.addWidget(self.today_plan_card)

        self.hero_container = QVBoxLayout()
        self.layout_.addLayout(self.hero_container)

        exam_title = QLabel("Choose an examination to practice")
        exam_title.setObjectName("SectionTitle")
        self.layout_.addWidget(exam_title)

        self.exam_row = QHBoxLayout()
        self.exam_row.setSpacing(16)
        self.layout_.addLayout(self.exam_row)

        self.layout_.addStretch()

    def refresh(self, user_id):
        self.user_id = user_id
        stats = dashboard_stats(user_id)

        self._clear_layout(self.stats_grid)
        cards = [
            StatCard("practice", f"{stats['questions_practiced']:,}", "Questions Practiced",
                     "+12% this week", True),
            StatCard("performance", f"{stats['average_score']}%", "Average Score",
                     "+4% this week", True),
            StatCard("flame", f"{stats['study_streak']} days", "Study Streak", None),
            StatCard("mock-exam", f"{stats['mock_exams_completed']} completed", "Mock Exams", None),
        ]
        for i, c_ in enumerate(cards):
            self.stats_grid.addWidget(c_, 0, i)

        self._render_today_plan()

        self._clear_layout(self.hero_container)
        hero = HeroCard(
            "Continue your preparation",
            f"You're {stats['weekly_goal_pct']}% through your weekly study goal "
            f"({stats['weekly_progress_questions']}/{stats['weekly_goal_questions']} questions).",
            stats['weekly_goal_pct'], "Continue Practice",
            on_click=lambda: self.navigate_practice_generic.emit(),
        )
        self.hero_container.addWidget(hero)

        self._clear_layout(self.exam_row)
        exam_info = {
            "WAEC": ("West African Examinations Council",
                     "Mathematics, English, Biology, Chemistry, Physics & more.", "waec"),
            "NECO": ("National Examinations Council",
                     "Full SSCE-style subject coverage with detailed explanations.", "neco"),
            "UTME": ("Joint Admissions and Matriculation Board",
                     "UTME-style CBT practice across your chosen subjects.", "utme"),
        }
        for code in ["WAEC", "NECO", "UTME"]:
            full, desc, icon_name = exam_info[code]
            card = ExamCard(code, full, desc, icon_name,
                             on_click=lambda checked=False, c=code: self.navigate_practice.emit(c))
            self.exam_row.addWidget(card)

    def _render_today_plan(self):
        layout = self.today_plan_card.layout_()
        self._clear_layout(layout)

        header = QLabel("Today's Study Plan")
        header.setObjectName("SectionTitle")
        layout.addWidget(header)

        entry = study_plan_service.get_today_view(self.user_id)
        if not entry:
            empty_lbl = QLabel("No study session scheduled for today.")
            empty_lbl.setObjectName("MutedLabel")
            layout.addWidget(empty_lbl)
            view_btn = SecondaryButton("View Study Plan", "study-plan")
            view_btn.clicked.connect(self.view_study_plan_requested.emit)
            layout.addWidget(view_btn, alignment=Qt.AlignLeft)
            return

        date_lbl = QLabel(f"{entry['weekday']}  •  {entry['date_display']}")
        date_lbl.setObjectName("MutedLabel")
        layout.addWidget(date_lbl)

        if entry["is_review"]:
            review_lbl = QLabel("📖  Review Day — go over your bookmarked and missed questions.")
            review_lbl.setWordWrap(True)
            review_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {c('text')};")
            layout.addWidget(review_lbl)
            return

        subj_lbl = QLabel(entry["subject"])
        subj_lbl.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {c('text')};")
        layout.addWidget(subj_lbl)

        if entry["status"] == "completed":
            done_lbl = QLabel(f"✓ Today's Goal Completed  —  {entry['completed']} / {entry['target']} Questions")
            done_lbl.setStyleSheet("color: #16A34A; font-weight: 700; font-size: 13px;")
            layout.addWidget(done_lbl)
        else:
            bar = QProgressBar()
            bar.setRange(0, max(1, entry["target"]))
            bar.setValue(entry["completed"])
            bar.setFixedHeight(10)
            bar.setTextVisible(False)
            layout.addWidget(bar)
            prog_lbl = QLabel(f"{entry['completed']} / {entry['target']} completed")
            prog_lbl.setObjectName("MutedLabel")
            layout.addWidget(prog_lbl)

            btn_text = "Continue Practice" if entry["status"] == "in_progress" else "Start Practice"
            start_btn = PrimaryButton(btn_text, "play")
            start_btn.clicked.connect(lambda: self.start_practice_requested.emit(entry["id"]))
            layout.addWidget(start_btn, alignment=Qt.AlignLeft)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
