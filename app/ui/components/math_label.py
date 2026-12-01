"""Widgets that display mixed prose and typeset mathematics.

MathLabel paints ordinary text and rendered maths images in one wrapped flow,
aligning every maths image's baseline with the surrounding text baseline for
textbook-quality inline equations.  OptionCard is a clickable answer option
with a letter badge and a MathLabel body.

Both widgets fall back to the plain source text whenever typesetting is not
possible - raw markup must never appear in the interface.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter, QPalette
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout

from app.services import math_render
from app.utils import mathify


def _font_em_px(font) -> float:
    """Approximate em size of *font* in logical pixels."""
    px = font.pixelSize()
    if px > 0:
        return float(px)
    pt = font.pointSizeF()
    if pt > 0:
        return max(6.0, pt * 96.0 / 72.0)
    return 13.0


class MathLabel(QLabel):
    """A word-wrapped label that typesets maths inline with the text."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.setWordWrap(True)          # accepted for API compatibility
        self._raw = text or ""
        self._items = []                # per-paragraph: [(kind, payload)]
        self._has_math = False
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        pol = self.sizePolicy()
        pol.setHeightForWidth(True)
        self.setSizePolicy(pol)
        self._rebuild()

    # -- public API (QLabel compatible) ----------------------------------
    def setText(self, text: str) -> None:      # noqa: N802 (Qt API)
        self._raw = text or ""
        self._rebuild()
        self.updateGeometry()
        self.update()

    def text(self) -> str:                     # noqa: N802 (Qt API)
        return self._raw

    def setWordWrap(self, on: bool) -> None:   # noqa: N802 (Qt API)
        super().setWordWrap(True)              # wrapping is always on

    # -- internals -------------------------------------------------------
    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (event.Type.FontChange, event.Type.PaletteChange,
                            event.Type.EnabledChange, event.Type.StyleChange):
            self._rebuild()
            self.updateGeometry()
            self.update()

    def _text_color(self) -> QColor:
        if not self.isEnabled():
            return self.palette().color(QPalette.Disabled, QPalette.Text)
        return self.palette().color(self.foregroundRole())

    def _rebuild(self) -> None:
        self._items = []
        self._has_math = False
        if not self._raw:
            return
        em = _font_em_px(self.font())
        dpr = float(self.devicePixelRatioF() or 1.0)
        color = self._text_color().name()
        paragraphs = self._raw.split("\n")
        cache_ok = math_render.have_typst()
        for para in paragraphs:
            items: list = []
            for seg in mathify.segment_text(para):
                if seg.kind == "text":
                    items.append(("text", seg.content))
                else:
                    img = None
                    if cache_ok:
                        img = math_render.render_math(
                            seg.content, em_px=em * dpr, dpr=dpr, color=color)
                    if img is None:
                        items.append(("text", seg.raw))   # safe fallback
                    else:
                        qimg = QImage()
                        qimg.loadFromData(img.png)
                        qimg.setDevicePixelRatio(dpr)
                        items.append(("img", (img, dpr, qimg)))
                        self._has_math = True
            self._items.append(items)

    def _wrap(self, width: float):
        """Greedy wrap into lines of items; returns [(ascent, descent, [(kind,payload,x,w)])]."""
        fm = QFontMetrics(self.font())
        space_w = fm.horizontalAdvance(" ")
        lines = []
        for para in self._items:
            units = []            # (kind, payload, width) atomic pieces
            for kind, payload in para:
                if kind == "img":
                    img, dpr, _q = payload
                    units.append(("img", payload, img.width / dpr))
                else:
                    for word in payload.split(" "):
                        if word == "":
                            continue
                        units.append(("text", word + " ", fm.horizontalAdvance(word) + space_w))
            if not units:
                lines.append((fm.ascent(), fm.descent(), []))
                continue
            cur = []
            cur_w = 0.0
            for kind, payload, w in units:
                if cur and cur_w + w > width:
                    lines.append(self._line_metrics(cur, fm))
                    cur = []
                    cur_w = 0.0
                cur.append((kind, payload, cur_w, w))
                cur_w += w
            if cur:
                lines.append(self._line_metrics(cur, fm))
        return lines

    def _line_metrics(self, cur, fm):
        asc, desc = fm.ascent(), fm.descent()
        for kind, payload, _x, _w in cur:
            if kind == "img":
                img, dpr, _q = payload
                asc = max(asc, img.ascent / dpr)
                desc = max(desc, img.descent / dpr)
        return (asc, desc, cur)

    def heightForWidth(self, w: int) -> int:   # noqa: N802 (Qt API)
        if not self._items:
            return QFontMetrics(self.font()).height()
        fm = QFontMetrics(self.font())
        leading = max(0, fm.lineSpacing() - fm.ascent() - fm.descent())
        total = 0
        for asc, desc, _cur in self._wrap(max(16, w - self.contentsMargins().left()
                                              - self.contentsMargins().right())):
            total += int(asc + desc) + leading
        return total + self.contentsMargins().top() + self.contentsMargins().bottom()

    def sizeHint(self) -> QSize:               # noqa: N802 (Qt API)
        fm = QFontMetrics(self.font())
        full = 0.0
        for para in self._items:
            for kind, payload in para:
                if kind == "img":
                    img, dpr, _q = payload
                    full += img.width / dpr
                else:
                    full += fm.horizontalAdvance(payload)
        w = int(min(max(full + 8, 120), 560))
        return QSize(w, self.heightForWidth(w))

    def minimumSizeHint(self) -> QSize:        # noqa: N802 (Qt API)
        return QSize(80, QFontMetrics(self.font()).height())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.setFont(self.font())
        color = self._text_color()
        painter.setPen(color)
        margins = self.contentsMargins()
        x0 = margins.left()
        y = margins.top()
        fm = QFontMetrics(self.font())
        leading = max(0, fm.lineSpacing() - fm.ascent() - fm.descent())
        width = max(16, self.width() - margins.left() - margins.right())
        for asc, desc, cur in self._wrap(width):
            baseline = y + asc
            for kind, payload, x, w in cur:
                if kind == "text":
                    painter.drawText(QPointF(x0 + x, baseline), payload.rstrip())
                else:
                    img, dpr, qimg = payload
                    if not qimg.isNull():
                        painter.drawImage(
                            QPointF(x0 + x, baseline - img.ascent / dpr), qimg)
            y = baseline + desc + leading
        painter.end()


class OptionCard(QFrame):
    """Clickable multiple-choice option with typeset content."""

    clicked = Signal(bool)

    def __init__(self, letter: str, text: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("OptionCard")
        self.setProperty("selected", "false")
        self.setProperty("correct", "false")
        self.setProperty("incorrect", "false")
        self.setCursor(Qt.PointingHandCursor)
        self.letter = letter
        self._checked = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)   # padding comes from the stylesheet
        lay.setSpacing(10)
        self.letter_lbl = QLabel(f"{letter}.")
        self.letter_lbl.setObjectName("OptionLetter")
        self.letter_lbl.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        lay.addWidget(self.letter_lbl)
        self.body = MathLabel(text)
        self.body.setObjectName("OptionBody")
        lay.addWidget(self.body, 1)

    # -- content ---------------------------------------------------------
    def set_text(self, text: str) -> None:
        self.body.setText(text or "")

    def setText(self, text: str) -> None:      # noqa: N802 (Qt API)
        # tolerant API: accept "A.   body" strings from call sites
        if text.startswith(f"{self.letter}."):
            text = text[len(self.letter) + 1:].lstrip()
        self.set_text(text)

    # -- state -----------------------------------------------------------
    def set_selected(self, val: bool) -> None:
        self.setProperty("selected", "true" if val else "false")
        self._refresh()

    def set_correct(self, val: bool) -> None:
        self.setProperty("correct", "true" if val else "false")
        self._refresh()

    def set_incorrect(self, val: bool) -> None:
        self.setProperty("incorrect", "true" if val else "false")
        self._refresh()

    def setChecked(self, val: bool) -> None:    # noqa: N802 (Qt API)
        self._checked = bool(val)
        self.set_selected(self._checked)

    def isChecked(self) -> bool:               # noqa: N802 (Qt API)
        return self._checked

    def setEnabled(self, val: bool) -> None:    # noqa: N802 (Qt API)
        super().setEnabled(val)
        self.body.setEnabled(val)
        self.letter_lbl.setEnabled(val)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self.isEnabled():
            self._checked = True
            self.clicked.emit(True)
        super().mouseReleaseEvent(event)

    def _refresh(self) -> None:
        self.style().unpolish(self)
        self.style().polish(self)
