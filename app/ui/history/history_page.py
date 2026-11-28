from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView,
)

from app.services.stats_service import history_rows
from app.ui.components.empty_state import EmptyState
from app.utils.helpers import format_date, format_seconds
from app.utils.live_theme import c


class HistoryPage(QWidget):
    row_activated = Signal(str, int)   # kind, id

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows_data = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 28)
        layout.setSpacing(16)

        title = QLabel("History")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        sub = QLabel("Your previous practice sessions and mock examinations. Click a row to view details.")
        sub.setObjectName("PageSubtitle")
        layout.addWidget(sub)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["Date", "Exam", "Subject", "Questions", "Score", "Time", "Status"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.cellDoubleClicked.connect(self._on_activate)
        layout.addWidget(self.table, 1)

        self.empty = EmptyState("history", "No history yet",
                                 "Complete a practice session or mock exam to see your history here.")
        layout.addWidget(self.empty)
        self.empty.hide()

    def refresh(self, user_id):
        self.rows_data = history_rows(user_id)
        if not self.rows_data:
            self.table.hide()
            self.empty.show()
            return
        self.table.show()
        self.empty.hide()

        self.table.setRowCount(len(self.rows_data))
        for r, row in enumerate(self.rows_data):
            values = [
                format_date(row["date"]), row["exam"], row["subject"],
                str(row["questions"]), f"{row['score']}%",
                format_seconds(row["time_seconds"]), row["status"],
            ]
            for col, val in enumerate(values):
                item = QTableWidgetItem(val)
                if col == 4:
                    from PySide6.QtGui import QColor
                    if row["score"] >= 70:
                        color = QColor(c("success"))
                    elif row["score"] >= 50:
                        color = QColor(c("orange"))
                    else:
                        color = QColor(c("danger"))
                    item.setForeground(color)
                self.table.setItem(r, col, item)

    def _on_activate(self, row, _col):
        if row < len(self.rows_data):
            data = self.rows_data[row]
            self.row_activated.emit(data["kind"], data["id"])
