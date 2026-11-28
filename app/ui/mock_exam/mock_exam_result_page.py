from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout, QScrollArea, QFileDialog,
)

from app.repositories.repo import SessionRepository
from app.database.db import get_session
from app.services import exam_service
from app.ui.components.cards import Card
from app.ui.components.charts import ScoreRing, BarChart
from app.ui.components.buttons import PrimaryButton, SecondaryButton
from app.ui.components.toast import show_toast
from app.utils.helpers import format_seconds
from app.utils.live_theme import c as theme_c


class MockExamResultPage(QWidget):
    review_requested = Signal(int)     # attempt id
    try_again_requested = Signal(str)  # examination
    back_to_dashboard = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.attempt = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        self.layout_ = QVBoxLayout(content)
        self.layout_.setContentsMargins(28, 28, 28, 28)
        self.layout_.setSpacing(20)
        self.layout_.setAlignment(Qt.AlignTop)

    def load_attempt(self, attempt_id):
        db = get_session()
        self.attempt = SessionRepository(db).attempt_by_id(attempt_id)
        self._render()

    def _clear(self):
        while self.layout_.count():
            item = self.layout_.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_sub(item.layout())

    def _clear_sub(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _render(self):
        self._clear()
        a = self.attempt
        pct = exam_service.score_percentage(
            a.score or 0.0, a.max_score or 0.0,
            a.correct_answers or 0, a.total_questions or 0)
        timed_out = bool(getattr(a, "timed_out", False))

        header = QVBoxLayout()
        badge = QLabel("TIME EXPIRED — AUTO-SUBMITTED" if timed_out else "EXAM COMPLETED")
        badge.setObjectName("Badge")
        badge.setFixedHeight(24)
        badge.setAlignment(Qt.AlignCenter)
        header.addWidget(badge, alignment=Qt.AlignHCenter)
        title = QLabel(f"{a.examination} Mock Examination Results")
        title.setStyleSheet(f"font-size: 21px; font-weight: 800; color: {theme_c('text')};")
        title.setAlignment(Qt.AlignCenter)
        header.addWidget(title)
        self.layout_.addLayout(header)

        ring_card = Card(padding=30)
        ring_row = QHBoxLayout()
        ring_row.setAlignment(Qt.AlignCenter)
        ring = ScoreRing(size=180)
        ring_row.addWidget(ring)
        ring_card.layout_().addLayout(ring_row)
        label = QLabel("Your Score")
        label.setAlignment(Qt.AlignCenter)
        label.setObjectName("MutedLabel")
        ring_card.layout_().addWidget(label)
        self.layout_.addWidget(ring_card)
        QTimer.singleShot(80, lambda: ring.animate_to(pct))

        stats_grid = QGridLayout()
        stats_grid.setSpacing(16)
        score = (a.score or 0.0) if a.max_score else (a.correct_answers or 0)
        max_score = a.max_score if a.max_score else (a.total_questions or 0)
        score_text = f"{score:g} / {max_score:g}"
        negative_text = f"-{(a.negative_marks or 0):g} marks" if (a.negative_marks or 0) else "None"
        stats = [
            ("Correct Answers", f"{a.correct_answers} / {a.total_questions}"),
            ("Score", score_text),
            ("Negative Marks", negative_text),
            ("Time Used", format_seconds(a.time_used_seconds)),
            ("Accuracy", f"{pct}%"),
            ("Duration Allowed", f"{a.duration_minutes} min"),
        ]
        for i, (label_text, value) in enumerate(stats):
            stat_card = Card(padding=16)
            v = QLabel(value)
            v.setStyleSheet(f"font-size: 19px; font-weight: 800; color: {theme_c('text')};")
            stat_card.layout_().addWidget(v)
            l = QLabel(label_text)
            l.setObjectName("MutedLabel")
            stat_card.layout_().addWidget(l)
            stats_grid.addWidget(stat_card, i // 3, i % 3)
        self.layout_.addLayout(stats_grid)

        breakdown_card = Card(padding=22)
        breakdown_title = QLabel("Performance Breakdown by Subject")
        breakdown_title.setObjectName("SectionTitle")
        breakdown_card.layout_().addWidget(breakdown_title)

        chart_data = []
        for subj, d in (a.subject_breakdown or {}).items():
            subj_pct = exam_service.score_percentage(
                d.get("score", 0), d.get("max_score", 0),
                d.get("correct", 0), d.get("total", 0))
            chart_data.append((subj[:10], subj_pct))
        chart = BarChart(chart_data, max_value=100)
        chart.setMinimumHeight(200)
        breakdown_card.layout_().addWidget(chart)

        for subj, d in (a.subject_breakdown or {}).items():
            subj_pct = exam_service.score_percentage(
                d.get("score", 0), d.get("max_score", 0),
                d.get("correct", 0), d.get("total", 0))
            row = QHBoxLayout()
            row.addWidget(QLabel(subj))
            row.addStretch()
            score_lbl = QLabel(f"{subj_pct}%")
            score_lbl.setStyleSheet("font-weight: 800; color: #F97316;")
            row.addWidget(score_lbl)
            breakdown_card.layout_().addLayout(row)
        self.layout_.addWidget(breakdown_card)

        btn_row = QHBoxLayout()
        review_btn = PrimaryButton("Review Answers", "eye")
        review_btn.clicked.connect(lambda: self.review_requested.emit(a.id))
        btn_row.addWidget(review_btn)

        retry_btn = SecondaryButton("Try Again", "refresh")
        retry_btn.clicked.connect(lambda: self.try_again_requested.emit(a.examination))
        btn_row.addWidget(retry_btn)

        dash_btn = SecondaryButton("Back to Dashboard", "overview")
        dash_btn.clicked.connect(self.back_to_dashboard.emit)
        btn_row.addWidget(dash_btn)

        download_btn = SecondaryButton("Download Result", "download")
        download_btn.clicked.connect(self._download_result)
        btn_row.addWidget(download_btn)
        btn_row.addStretch()
        self.layout_.addLayout(btn_row)

    def _download_result(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Result", f"exampro_{self.attempt.examination}_result.txt", "Text Files (*.txt)")
        if not path:
            return
        a = self.attempt
        pct = exam_service.score_percentage(
            a.score or 0.0, a.max_score or 0.0,
            a.correct_answers or 0, a.total_questions or 0)
        score = (a.score or 0.0) if a.max_score else (a.correct_answers or 0)
        max_score = a.max_score if a.max_score else (a.total_questions or 0)
        lines = [
            f"ExamPro Mock Exam Result — {a.examination}",
            f"Score: {score:g} / {max_score:g} ({pct}%)",
            f"Correct: {a.correct_answers} / {a.total_questions}",
            f"Negative marks: {(a.negative_marks or 0):g}",
            f"Time Used: {format_seconds(a.time_used_seconds)}",
            f"Status: {'Time expired — auto-submitted' if a.timed_out else 'Completed'}",
            "",
            "Subject Breakdown:",
        ]
        for subj, d in (a.subject_breakdown or {}).items():
            subj_pct = exam_service.score_percentage(
                d.get("score", 0), d.get("max_score", 0),
                d.get("correct", 0), d.get("total", 0))
            lines.append(f"  {subj}: {subj_pct}% ({d.get('correct', 0)}/{d.get('total', 0)})")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines))
            show_toast(self.window(), "Result downloaded successfully.", "success")
        except Exception:
            show_toast(self.window(), "Could not save the file.", "error")
