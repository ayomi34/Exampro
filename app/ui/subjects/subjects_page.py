from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QScrollArea

from app.config import SUBJECT_CATEGORIES
from app.services.catalog_service import subjects_overview
from app.ui.components.cards import SubjectCard

_ICONS = {
    "Science": "science", "Commercial": "commercial", "Arts": "arts", "Languages": "language",
}
_SUBJECT_ICONS = {
    "Mathematics": "math", "Biology": "science", "Chemistry": "science", "Physics": "science",
    "Agricultural Science": "science", "English Language": "language", "Yoruba": "language",
    "Igbo": "language", "Hausa": "language",
}


class SubjectsPage(QWidget):
    practice_subject = Signal(str)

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

        title = QLabel("Subjects")
        title.setObjectName("PageTitle")
        self.layout_.addWidget(title)
        sub = QLabel("Browse subjects by category and track your progress in each.")
        sub.setObjectName("PageSubtitle")
        self.layout_.addWidget(sub)

    def refresh(self, user_id):
        self.user_id = user_id
        # clear previous category sections (keep title/sub, which are first 2 items)
        while self.layout_.count() > 2:
            item = self.layout_.takeAt(2)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

        overview = subjects_overview(user_id)
        for category, subjects in overview.items():
            cat_title = QLabel(category)
            cat_title.setObjectName("SectionTitle")
            self.layout_.addWidget(cat_title)

            grid = QGridLayout()
            grid.setSpacing(16)
            for i, subj in enumerate(subjects):
                icon_name = _SUBJECT_ICONS.get(subj["name"], _ICONS.get(category, "subjects"))
                card = SubjectCard(
                    subj["name"], icon_name, subj["total_questions"],
                    subj["completed"], subj["progress_pct"],
                    on_click=lambda checked=False, s=subj["name"]: self.practice_subject.emit(s))
                grid.addWidget(card, i // 4, i % 4)
            self.layout_.addLayout(grid)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())
