from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QScrollArea

from app.services.stats_service import performance_summary
from app.ui.components.cards import Card
from app.ui.components.charts import LineChart, BarChart
from app.utils.live_theme import c as theme_c


class PerformancePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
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

        title = QLabel("Performance Analytics")
        title.setObjectName("PageTitle")
        self.layout_.addWidget(title)
        sub = QLabel("A detailed look at your progress and accuracy over time.")
        sub.setObjectName("PageSubtitle")
        self.layout_.addWidget(sub)

    def refresh(self, user_id):
        while self.layout_.count() > 2:
            item = self.layout_.takeAt(2)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear(item.layout())

        data = performance_summary(user_id)

        stats_grid = QGridLayout()
        stats_grid.setSpacing(16)
        stats = [
            ("Average Score", f"{data['average_score']}%"),
            ("Questions Attempted", f"{data['questions_attempted']:,}"),
            ("Correct Answers", f"{data['correct_answers']:,}"),
            ("Incorrect Answers", f"{data['incorrect_answers']:,}"),
            ("Accuracy", f"{data['accuracy']}%"),
            ("Study Time", f"{data['study_hours']} hrs"),
            ("Current Streak", f"{data['current_streak']} days"),
            ("Best Score", f"{data['best_score']}%"),
        ]
        for i, (label, value) in enumerate(stats):
            stat_card = Card(padding=16)
            v = QLabel(value)
            v.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {theme_c('text')};")
            stat_card.layout_().addWidget(v)
            l = QLabel(label)
            l.setObjectName("MutedLabel")
            stat_card.layout_().addWidget(l)
            stats_grid.addWidget(stat_card, i // 4, i % 4)
        self.layout_.addLayout(stats_grid)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(16)

        score_card = Card(padding=20)
        score_title = QLabel("Score Over Time")
        score_title.setObjectName("SectionTitle")
        score_card.layout_().addWidget(score_title)
        score_chart = LineChart(data["score_timeline"], max_value=100)
        score_card.layout_().addWidget(score_chart)
        charts_row.addWidget(score_card)

        daily_card = Card(padding=20)
        daily_title = QLabel("Questions Practiced (Last 7 Days)")
        daily_title.setObjectName("SectionTitle")
        daily_card.layout_().addWidget(daily_title)
        max_daily = max([v for _, v in data["per_day"]] + [10])
        daily_chart = BarChart(data["per_day"], max_value=max_daily, bar_color=theme_c("text"))
        daily_card.layout_().addWidget(daily_chart)
        charts_row.addWidget(daily_card)

        self.layout_.addLayout(charts_row)

        subj_card = Card(padding=20)
        subj_title = QLabel("Subject Performance")
        subj_title.setObjectName("SectionTitle")
        subj_card.layout_().addWidget(subj_title)
        subj_items = list(data["subject_scores"].items())
        if subj_items:
            chart_data = [(s[:10], v) for s, v in subj_items]
            subj_chart = BarChart(chart_data, max_value=100)
            subj_card.layout_().addWidget(subj_chart)
        else:
            empty = QLabel("Practice a few questions to see subject performance here.")
            empty.setObjectName("MutedLabel")
            subj_card.layout_().addWidget(empty)
        self.layout_.addWidget(subj_card)

    def _clear(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear(item.layout())
