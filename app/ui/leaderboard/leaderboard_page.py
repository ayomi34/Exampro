from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QPushButton, QButtonGroup,
)

from app.services.catalog_service import leaderboard


class LeaderboardPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.user_id = None
        self.user_name = None
        self.period = "weekly"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 28)
        layout.setSpacing(16)

        title = QLabel("Leaderboard")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        sub = QLabel("See how you rank against other students preparing for their exams.")
        sub.setObjectName("PageSubtitle")
        layout.addWidget(sub)

        tabs_row = QHBoxLayout()
        self.tab_group = QButtonGroup(self)
        self.tab_buttons = {}
        for key, label in [("weekly", "Weekly"), ("monthly", "Monthly"), ("all_time", "All-Time")]:
            btn = QPushButton(label)
            btn.setObjectName("PillTab")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setMinimumHeight(34)
            btn.clicked.connect(lambda checked, k=key: self._set_period(k))
            self.tab_group.addButton(btn)
            self.tab_buttons[key] = btn
            tabs_row.addWidget(btn)
        tabs_row.addStretch()
        layout.addLayout(tabs_row)
        self.tab_buttons["weekly"].setChecked(True)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Rank", "Student", "Score", "Questions", "Streak"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)

    def refresh(self, user_id, user_name):
        self.user_id = user_id
        self.user_name = user_name
        self._render()

    def _set_period(self, key):
        self.period = key
        self._render()

    def _render(self):
        if not self.user_id:
            return
        rows = leaderboard(self.user_id, self.user_name, self.period)
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            is_current = row.get("is_current_user", False)
            values = [f"#{row['rank']}", row["name"], f"{row['score']}%",
                      str(row["questions"]), f"{row['streak']}d"]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                if is_current:
                    from PySide6.QtGui import QColor, QBrush
                    # This highlight is intentionally a fixed light-peach
                    # badge (like the app's orange badges elsewhere) rather
                    # than a theme-adaptive color, so it must be paired with
                    # an explicit dark foreground — otherwise it inherits
                    # the theme's white dark-mode text and becomes
                    # unreadable against the light background.
                    item.setBackground(QBrush(QColor(255, 237, 213)))
                    item.setForeground(QBrush(QColor("#7C2D12")))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(r, col, item)
