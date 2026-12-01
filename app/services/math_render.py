"""Typeset maths source (Typst) into high-resolution images with baseline metrics.

The renderer is intentionally free of Qt so it can be unit-tested headlessly.
It compiles a small Typst document containing the expression plus a tiny
magenta baseline probe, scans the resulting PNG pixels, erases the probe and
returns tight-cropped RGBA pixels together with exact ascent/descent metrics
around the maths baseline.  Callers draw the image so that its baseline row
lands on the surrounding text baseline.

If Typst is unavailable or the source fails to compile, `render_math` returns
None and callers must fall back to the plain text of the expression - raw
markup must never be shown to the learner.
"""

from __future__ import annotations

import functools
import struct
import zlib
from dataclasses import dataclass

try:
    import typst as _typst
except Exception:  # pragma: no cover - exercised only without the dependency
    _typst = None

__all__ = ["MathImage", "render_math", "have_typst"]


def have_typst() -> bool:
    return _typst is not None


@dataclass(frozen=True)
class MathImage:
    """Rendered maths: PNG bytes plus geometry in *device* pixels."""

    png: bytes
    width: int
    ascent: int
    descent: int

    @property
    def height(self) -> int:
        return self.ascent + self.descent


_MARKER = (255, 0, 255)

_TEMPLATE = """\
#set page(width: auto, height: auto, margin: 0pt, fill: none)
#set text(font: ("New Computer Modern", "DejaVu Serif", "Liberation Serif"),
          size: {size}pt, fill: rgb("{color}"))
$ {src} #h(2pt) #rect(width: 1pt, height: 1pt, fill: rgb("#ff00ff")) $
"""


# --------------------------------------------------------------------------
# PNG decoding (only the subsets Typst emits: 8-bit grey/RGB/RGBA)
# --------------------------------------------------------------------------

def _decode_png(data: bytes):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a png")
    pos = 8
    width = height = None
    color_type = None
    idat = bytearray()
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, depth, color_type, _comp, _filter, interlace = struct.unpack(
                ">IIBBBBB", chunk)
            if depth != 8 or interlace != 0:
                raise ValueError("unsupported png layout")
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if width is None:
        raise ValueError("bad png")
    raw = zlib.decompress(bytes(idat))
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(color_type)
    if channels is None:
        raise ValueError("unsupported png color")
    stride = width * channels
    out = bytearray(width * height * 4)
    prev = bytearray(stride)
    pos = 0
    for y in range(height):
        f = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        if f == 1:      # Sub
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif f == 2:    # Up
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:    # Average
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif f == 4:    # Paeth
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                up = prev[i]
                ul = prev[i - channels] if i >= channels else 0
                p = left + up - ul
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - ul)
                pred = left if (pa <= pb and pa <= pc) else (up if pb <= pc else ul)
                line[i] = (line[i] + pred) & 0xFF
        prev = line
        base = y * width * 4
        if channels == 4:
            out[base:base + stride] = line
        elif channels == 3:
            for x in range(width):
                out[base + 4 * x:base + 4 * x + 3] = line[3 * x:3 * x + 3]
                out[base + 4 * x + 3] = 255
        elif channels == 2:
            for x in range(width):
                g, a = line[2 * x], line[2 * x + 1]
                out[base + 4 * x:base + 4 * x + 4] = bytes((g, g, g, a))
        else:
            for x in range(width):
                g = line[x]
                out[base + 4 * x:base + 4 * x + 4] = bytes((g, g, g, 255))
    return width, height, out


def _encode_png(width: int, height: int, rgba: bytes) -> bytes:
    def chunk(ctype: bytes, payload: bytes) -> bytes:
        return (struct.pack(">I", len(payload)) + ctype + payload
                + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF))

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw.extend(rgba[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


# --------------------------------------------------------------------------
# probe analysis
# --------------------------------------------------------------------------

def _is_marker(px: bytes, i: int) -> bool:
    r, g, b, a = px[i], px[i + 1], px[i + 2], px[i + 3]
    return a > 128 and r > 190 and g < 90 and b > 190


def _analyze(width: int, height: int, px: bytearray):
    """Erase the magenta probe, return (crop box, baseline row) or None."""
    marker_rows = []
    for y in range(height):
        for x in range(width):
            i = 4 * (y * width + x)
            if _is_marker(px, i):
                marker_rows.append((y, x))
    if not marker_rows:
        return None
    ys = [y for y, _ in marker_rows]
    m_top, m_bot = min(ys), max(ys)
    # erase marker + one pixel of antialias fringe
    mxs = {x for _, x in marker_rows}
    m_x0, m_x1 = min(mxs), max(mxs)
    for y in range(max(0, m_top - 1), min(height, m_bot + 2)):
        for x in range(max(0, m_x0 - 1), min(width, m_x1 + 2)):
            px[4 * (y * width + x) + 3] = 0
    # tight crop over remaining ink
    top = bot = left = right = None
    for y in range(height):
        for x in range(width):
            if px[4 * (y * width + x) + 3] > 8:
                top = y if top is None else min(top, y)
                bot = y if bot is None else max(bot, y)
                left = x if left is None else min(left, x)
                right = x if right is None else max(right, x)
    if top is None:
        return None
    baseline = m_bot + 1        # first row strictly below the baseline
    return (left, top, right, bot, baseline)


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------

@functools.lru_cache(maxsize=4096)
def render_math(src: str, em_px: float, dpr: float = 1.0,
                color: str = "#111827") -> MathImage | None:
    """Typeset maths *src*; returns pixels + baseline metrics, or None on failure.

    ``em_px`` is the surrounding text size in device pixels; ``dpr`` the device
    pixel ratio.  The image is rendered at device resolution so it stays crisp
    at any zoom; logical size = pixels / dpr.
    """
    if not _typst or not src or not src.strip():
        return None
    try:
        size_pt = max(4.0, float(em_px) / max(dpr, 0.5))
        doc = _TEMPLATE.format(size=round(size_pt, 2), color=color.lstrip("#"), src=src)
        data = _typst.compile(doc.encode("utf-8"), format="png",
                              ppi=72.0 * max(dpr, 0.5))
        width, height, px = _decode_png(data)
        analysis = _analyze(width, height, px)
        if analysis is None:
            # no probe found: approximate metrics rather than failing
            left, top, right, bot = 0, 0, width - 1, height - 1
            baseline = int(round(height * 0.75))
        else:
            left, top, right, bot, baseline = analysis
        if right < left or bot < top:
            return None
        cw, ch = right - left + 1, bot - top + 1
        out = bytearray(cw * ch * 4)
        for y in range(ch):
            src_off = 4 * ((y + top) * width + left)
            out[4 * y * cw:4 * y * cw + 4 * cw] = px[src_off:src_off + 4 * cw]
        ascent = max(1, baseline - top)
        descent = max(0, ch - ascent)
        return MathImage(_encode_png(cw, ch, bytes(out)), cw, ascent, descent)
    except Exception:
        return None
