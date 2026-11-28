"""Lightweight custom-painted visualisations: circular score ring, bar chart,
and line chart. Kept dependency-free (pure QPainter) for reliability."""
from PySide6.QtCore import Qt, QRectF, QPropertyAnimation, Property, QEasingCurve
from PySide6.QtGui import QPainter, QPen, QColor, QFont
from PySide6.QtWidgets import QWidget

from app.utils.live_theme import c


class ScoreRing(QWidget):
    """Animated circular progress ring used on exam result screens."""
    def __init__(self, value=0, size=170, parent=None, track_color=None,
                 progress_color=None, text_color=None):
        super().__init__(parent)
        # Resolved at construction time (not as a default-argument literal)
        # so each chart picks up whichever theme is active when it's built —
        # these widgets are recreated on every page refresh, so this alone
        # keeps them correct across Light/Dark Mode switches.
        track_color = track_color or c("border")
        progress_color = progress_color or c("orange")
        text_color = text_color or c("text")
        self._value = 0
        self._target = value
        self.setFixedSize(size, size)
        self.track_color = QColor(track_color)
        self.progress_color = QColor(progress_color)
        self.text_color = QColor(text_color)
        self._anim = QPropertyAnimation(self, b"value")
        self._anim.setDuration(900)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def getValue(self):
        return self._value

    def setValue(self, v):
        self._value = v
        self.update()

    value = Property(float, getValue, setValue)

    def animate_to(self, target):
        self._target = target
        self._anim.stop()
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(target)
        self._anim.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(10, 10, self.width() - 20, self.height() - 20)

        pen = QPen(self.track_color, 12, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(pen)
        painter.drawArc(rect, 0, 360 * 16)

        pen.setColor(self.progress_color)
        painter.setPen(pen)
        span = int(-self._value / 100 * 360 * 16)
        painter.drawArc(rect, 90 * 16, span)

        painter.setPen(self.text_color)
        font = QFont("Segoe UI", 24, QFont.Bold)
        painter.setFont(font)
        painter.drawText(self.rect(), Qt.AlignCenter, f"{int(self._value)}%")


class BarChart(QWidget):
    """Simple, clean vertical bar chart. data: list[(label, value)] 0-100 scale unless max_value set."""
    def __init__(self, data=None, max_value=100, bar_color=None,
                 axis_color=None, parent=None):
        super().__init__(parent)
        bar_color = bar_color or c("orange")
        axis_color = axis_color or c("muted")
        self.data = data or []
        self.max_value = max_value
        self.bar_color = QColor(bar_color)
        self.axis_color = QColor(axis_color)
        self.setMinimumHeight(180)

    def set_data(self, data, max_value=None):
        self.data = data
        if max_value:
            self.max_value = max_value
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not self.data:
            return
        w, h = self.width(), self.height()
        margin_bottom = 24
        margin_top = 10
        chart_h = h - margin_bottom - margin_top
        n = len(self.data)
        gap = 14
        bar_w = max(10, (w - gap * (n + 1)) / n)

        font = QFont("Segoe UI", 8)
        painter.setFont(font)

        for i, (label, value) in enumerate(self.data):
            x = gap + i * (bar_w + gap)
            ratio = min(1.0, (value or 0) / self.max_value) if self.max_value else 0
            bar_h = ratio * chart_h
            y = margin_top + (chart_h - bar_h)
            painter.setPen(Qt.NoPen)
            painter.setBrush(self.bar_color)
            painter.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 4, 4)

            painter.setPen(self.axis_color)
            painter.drawText(QRectF(x - 5, h - margin_bottom + 4, bar_w + 10, margin_bottom - 4),
                              Qt.AlignCenter, str(label))


class LineChart(QWidget):
    """Simple minimal line chart. data: list[(label, value)] 0-100 scale."""
    def __init__(self, data=None, max_value=100, line_color=None, parent=None):
        super().__init__(parent)
        line_color = line_color or c("orange")
        self.data = data or []
        self.max_value = max_value
        self.line_color = QColor(line_color)
        self.setMinimumHeight(180)

    def set_data(self, data, max_value=None):
        self.data = data
        if max_value:
            self.max_value = max_value
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if len(self.data) < 2:
            if self.data:
                painter.setPen(QColor(c("muted")))
                painter.drawText(self.rect(), Qt.AlignCenter, "Not enough data yet")
            return
        w, h = self.width(), self.height()
        margin = 24
        chart_w = w - margin * 2
        chart_h = h - margin * 2
        n = len(self.data)
        step = chart_w / (n - 1)

        points = []
        for i, (label, value) in enumerate(self.data):
            ratio = min(1.0, (value or 0) / self.max_value) if self.max_value else 0
            x = margin + i * step
            y = margin + (chart_h - ratio * chart_h)
            points.append((x, y))

        # gridline
        painter.setPen(QPen(QColor(c("border")), 1))
        painter.drawLine(margin, h - margin, w - margin, h - margin)

        # fill under line
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.moveTo(points[0][0], h - margin)
        for x, y in points:
            path.lineTo(x, y)
        path.lineTo(points[-1][0], h - margin)
        path.closeSubpath()
        fill_color = QColor(self.line_color)
        fill_color.setAlpha(28)
        painter.setPen(Qt.NoPen)
        painter.setBrush(fill_color)
        painter.drawPath(path)

        # line
        pen = QPen(self.line_color, 2.4)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        for i in range(len(points) - 1):
            painter.drawLine(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])

        # points + labels
        painter.setPen(Qt.NoPen)
        painter.setBrush(self.line_color)
        font = QFont("Segoe UI", 8)
        painter.setFont(font)
        for i, (x, y) in enumerate(points):
            painter.drawEllipse(x - 3, y - 3, 6, 6)
            painter.setPen(QColor(c("muted")))
            painter.drawText(QRectF(x - 20, h - margin + 4, 40, 16), Qt.AlignCenter,
                              str(self.data[i][0]))
            painter.setPen(Qt.NoPen)
