"""Confirmation modal dialog matching the ExamPro brand style."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel

from app.ui.components.buttons import PrimaryButton, SecondaryButton, DangerButton
from app.utils.live_theme import c


class ConfirmDialog(QDialog):
    def __init__(self, title, message, confirm_text="Confirm", cancel_text="Cancel",
                 danger=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedWidth(400)
        self.setStyleSheet(f"""
            QDialog {{ background-color: {c('surface')}; border-radius: 14px; }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {c('text')};")
        layout.addWidget(title_lbl)

        msg_lbl = QLabel(message)
        msg_lbl.setWordWrap(True)
        msg_lbl.setStyleSheet(f"font-size: 13px; color: {c('muted')};")
        layout.addWidget(msg_lbl)

        layout.addSpacing(8)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_btn = SecondaryButton(cancel_text)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        confirm_btn = DangerButton(confirm_text) if danger else PrimaryButton(confirm_text)
        confirm_btn.clicked.connect(self.accept)
        btn_row.addWidget(confirm_btn)
        layout.addLayout(btn_row)

    @staticmethod
    def ask(parent, title, message, confirm_text="Confirm", cancel_text="Cancel", danger=False):
        dlg = ConfirmDialog(title, message, confirm_text, cancel_text, danger, parent)
        return dlg.exec() == QDialog.Accepted
