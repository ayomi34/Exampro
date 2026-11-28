"""A small, safe calculator dialog for timed examinations."""
import ast
import math
import operator

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QGridLayout, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout


_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
}


def _calculate(expression):
    """Evaluate only basic arithmetic; never execute arbitrary Python."""
    if len(expression) > 120:
        raise ValueError("Expression is too long")

    def visit(node):
        if isinstance(node, ast.Expression):
            return visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError("Use numbers and +, −, ×, ÷, %, and parentheses")

    value = visit(ast.parse(expression, mode="eval"))
    if not math.isfinite(value):
        raise ValueError("Result is not a finite number")
    return value


class CalculatorDialog(QDialog):
    """Basic arithmetic calculator designed for use during a mock exam."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ExamCalculator")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Exam Calculator")
        self.setModal(False)
        self.setMinimumWidth(300)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        self.display = QLineEdit()
        self.display.setPlaceholderText("0")
        self.display.setAlignment(Qt.AlignRight)
        self.display.setMinimumHeight(42)
        self.display.returnPressed.connect(self._evaluate)
        layout.addWidget(self.display)

        grid = QGridLayout()
        grid.setSpacing(7)
        buttons = [
            ("C", 0, 0), ("⌫", 0, 1), ("(", 0, 2), (")", 0, 3),
            ("7", 1, 0), ("8", 1, 1), ("9", 1, 2), ("÷", 1, 3),
            ("4", 2, 0), ("5", 2, 1), ("6", 2, 2), ("×", 2, 3),
            ("1", 3, 0), ("2", 3, 1), ("3", 3, 2), ("−", 3, 3),
            ("0", 4, 0), (".", 4, 1), ("%", 4, 2), ("+", 4, 3),
        ]
        for text, row, column in buttons:
            button = QPushButton(text)
            button.setMinimumHeight(38)
            button.clicked.connect(lambda checked=False, value=text: self._press(value))
            grid.addWidget(button, row, column)
        layout.addLayout(grid)

        bottom = QHBoxLayout()
        equals = QPushButton("Calculate")
        equals.setObjectName("PrimaryBtn")
        equals.setMinimumHeight(40)
        equals.clicked.connect(self._evaluate)
        bottom.addWidget(equals)
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        layout.addLayout(bottom)

    def _press(self, value):
        if value == "C":
            self.display.clear()
        elif value == "⌫":
            self.display.backspace()
        else:
            self.display.insert({"÷": "/", "×": "*", "−": "-"}.get(value, value))

    def _evaluate(self):
        try:
            value = _calculate(self.display.text().strip() or "0")
            self.display.setText(str(round(value, 10)).rstrip("0").rstrip(".")
                                 if isinstance(value, float) else str(value))
        except (SyntaxError, ValueError, ZeroDivisionError):
            self.display.setText("Error")
