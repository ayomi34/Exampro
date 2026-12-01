"""Plain-text maths segmentation and conversion for textbook-quality typesetting.

Question content in the bank is plain text that mixes prose with mathematics in
several dialects: flattened exponents ("3x2 - 4x - 5 = 0"), unicode operators
("t=√(pq/r−r2q)"), plain-text matrices ("|-2 0 4; 0 -1 6; 5 6 3|"), scientific
shorthand ("2.9x105kg"), chemical formulas ("ZnSO4.7H2O") and already-written
LaTeX ("\\(2H_2(g) + O_2(g)\\)").

This module splits such text into alternating runs of ordinary prose and
mathematics, and converts each maths run into *Typst* maths source - the
markup consumed by :mod:`app.services.math_render`.  The conversion is
deliberately conservative: anything ambiguous stays as prose, and every maths
segment keeps its original text so callers can fall back to it verbatim if
typesetting fails.  Raw markup must never reach the user's screen.

Public API:
    segment_text(text) -> list[Segment]
    Segment(kind, content, raw) - kind is "text" or "math".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

__all__ = ["Segment", "segment_text"]


@dataclass(frozen=True)
class Segment:
    """One run of a mixed text: ordinary prose or mathematics."""

    kind: str        # "text" | "math"
    content: str     # text: literal string; math: Typst maths source
    raw: str         # original source text (used for plain-text fallback)


# --------------------------------------------------------------------------
# vocabulary
# --------------------------------------------------------------------------

_FUNC_WORDS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "cosec",
    "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh",
    "log", "ln", "lg", "exp", "lim", "max", "min", "det", "gcd", "lcm",
}

_CONNECTOR_WORDS = {"or", "and"}

# two-letter english words that must never be read as products of variables
_TWO_LETTER_STOPWORDS = {
    "of", "in", "is", "it", "to", "an", "as", "at", "by", "be", "we", "do",
    "he", "so", "no", "up", "if", "on", "go", "my", "me", "us", "am", "oh",
    "um", "ah",
}

_UNIT_WORDS = {
    "kg", "mg", "km", "cm", "mm", "m3", "cm3", "dm3", "ml",
    "min", "ms", "kPa", "kW", "kWh", "Hz", "atm", "rev", "rad", "deg",
    "rpm", "mol",
}

_ELEMENT_WORDS = {
    "H", "He", "Li", "Be", "B", "C", "N", "O", "F", "Ne", "Na", "Mg", "Al",
    "Si", "P", "S", "Cl", "Ar", "K", "Ca", "Sc", "Ti", "V", "Cr", "Mn", "Fe",
    "Co", "Ni", "Cu", "Zn", "Ga", "Ge", "As", "Se", "Br", "Kr", "Rb", "Sr",
    "Y", "Zr", "Nb", "Mo", "Ag", "Cd", "Sn", "Sb", "Te", "I", "Xe", "Ba",
    "La", "W", "Pt", "Au", "Hg", "Pb", "Bi", "Ra", "U",
}

_GREEK_MAP = {
    "α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon",
    "ζ": "zeta", "η": "eta", "θ": "theta", "ι": "iota", "κ": "kappa",
    "λ": "lambda", "μ": "mu", "ν": "nu", "ξ": "xi", "π": "pi", "ρ": "rho",
    "σ": "sigma", "τ": "tau", "υ": "upsilon", "φ": "phi", "χ": "chi",
    "ψ": "psi", "ω": "omega",
    "Γ": "Gamma", "Δ": "Delta", "Θ": "Theta", "Λ": "Lambda", "Ξ": "Xi",
    "Π": "Pi", "Σ": "Sigma", "Φ": "Phi", "Ψ": "Psi", "Ω": "Omega",
}

_SUP_MAP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ", "0123456789+-=()ni")
_SUB_MAP = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋₌ₐₑₒₓₕₖₗₘₙₚₛₜ", "0123456789+-=aeoxhklmnpst")


# --------------------------------------------------------------------------
# tokeniser
# --------------------------------------------------------------------------

_TOKEN_RE = re.compile(
    r"(?P<ws>\s+)"
    r"|(?P<num>\d+(?:\.\d+)?)"
    r"|(?P<sup>[" + re.escape("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ") + r"]+)"
    r"|(?P<sub>[" + re.escape("₀₁₂₃₄₅₆₇₈₉₊₋₌ₐₑₒₓₕₖₗₘₙₚₛₜ") + r"]+)"
    r"|(?P<greek>[" + re.escape("".join(_GREEK_MAP)) + r"])"
    r"|(?P<word>[A-Za-z][A-Za-z']*)"
    r"|(?P<sym>.)"
)


@dataclass
class _Tok:
    kind: str      # num | word | greek | sup | sub | sym
    text: str
    space: bool    # whitespace immediately before this token


def _tokenize(text: str) -> list[_Tok]:
    toks: list[_Tok] = []
    pending_space = False
    for m in _TOKEN_RE.finditer(text):
        kind = m.lastgroup
        if kind == "ws":
            pending_space = True
            continue
        toks.append(_Tok(kind, m.group(), pending_space))
        pending_space = False
    return toks


# --------------------------------------------------------------------------
# element splitting (chemistry)
# --------------------------------------------------------------------------

_ELEM_BY_LEN = sorted(_ELEMENT_WORDS, key=len, reverse=True)


def _element_split(word: str) -> list[str] | None:
    """Split a word into chemical element symbols, or None if impossible."""
    parts: list[str] = []
    i = 0
    while i < len(word):
        for e in _ELEM_BY_LEN:
            if word.startswith(e, i):
                parts.append(e)
                i += len(e)
                break
        else:
            return None
    return parts or None


def _looks_chemical(toks: list[_Tok]) -> bool:
    raw = "".join(t.text for t in toks)
    if re.search(r"\((?:g|s|l|aq|solid|liquid|gas)\)", raw):
        return True
    if "→" in raw or "⟶" in raw:
        return True
    for i, t in enumerate(toks):
        if t.kind == "word" and (t.text in _ELEMENT_WORDS or _element_split(t.text)):
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if nxt and nxt.kind == "num" and not nxt.space:
                return True
    return False


# --------------------------------------------------------------------------
# maths-run detection (token level)
# --------------------------------------------------------------------------

_OPEN = "([{"
_CLOSE = ")]}"
_LOW_OPS = "+-−–—=<>,≤≥≠≈≡→←"
_MID_OPS = "×*∗÷/"
_OP_SYMS = set(_LOW_OPS + _MID_OPS + "^_=±√∫∑→←")
_TRIM_EDGE_SYMS = set("+-−–—×÷*/,.")   # never start/end a run with these


def _is_var_product(w: str) -> bool:
    """"pq", "xy": short lowercase runs are products of single-letter variables."""
    return (len(w) == 2 and w.islower() and w.isalpha()
            and w not in _TWO_LETTER_STOPWORDS
            and w not in _FUNC_WORDS and w not in _UNIT_WORDS)


def _is_mathish(t: _Tok, allow_words: set[str]) -> bool:
    if t.kind in ("num", "greek", "sup", "sub"):
        return True
    if t.kind == "sym":
        return t.text in _OP_SYMS or t.text in _OPEN or t.text in _CLOSE or t.text in ".|'"
    if t.kind == "word":
        w = t.text
        return (len(w) == 1 or w.lower() in _FUNC_WORDS or w in allow_words
                or _element_split(w) is not None or _is_var_product(w))
    return False


def _is_atomish(t: _Tok) -> bool:
    return t.kind in ("num", "greek", "sup", "sub") or (
        t.kind == "word" and (len(t.text) == 1 or t.text.lower() in _FUNC_WORDS))


def _group_extent(toks: list[_Tok], start: int) -> int | None:
    """If toks[start] opens/closes a balanced group, return the other end index."""
    if toks[start].kind != "sym":
        return None
    if toks[start].text in _OPEN:
        depth = 0
        for j in range(start, len(toks)):
            t = toks[j]
            if t.kind == "sym" and t.text in _OPEN:
                depth += 1
            elif t.kind == "sym" and t.text in _CLOSE:
                depth -= 1
                if depth == 0:
                    return j
        return None
    if toks[start].text in _CLOSE:
        depth = 0
        for j in range(start, -1, -1):
            t = toks[j]
            if t.kind == "sym" and t.text in _CLOSE:
                depth += 1
            elif t.kind == "sym" and t.text in _OPEN:
                depth -= 1
                if depth == 0:
                    return j
        return None
    return None


def _prev_atom(toks: list[_Tok], i: int):
    j = i - 1
    while j >= 0 and toks[j].kind == "sym" and toks[j].text in ".'":
        j -= 1
    if j < 0:
        return None
    if toks[j].kind == "sym" and toks[j].text in _CLOSE:
        return toks[j] if _group_extent(toks, j) is not None else None
    return toks[j] if _is_atomish(toks[j]) else None


def _next_atom(toks: list[_Tok], i: int):
    j = i + 1
    if j >= len(toks):
        return None
    if toks[j].kind == "sym" and toks[j].text in _OPEN:
        return toks[j] if _group_extent(toks, j) is not None else None
    return toks[j] if _is_atomish(toks[j]) else None


def _triggers(toks: list[_Tok]) -> list[int]:
    out = []
    for i, t in enumerate(toks):
        if t.kind == "sym":
            if t.text in _OP_SYMS and t.text not in "._,":
                if t.text == "/":
                    if _prev_atom(toks, i) is not None and _next_atom(toks, i) is not None:
                        out.append(i)
                elif t.text in ("-", "−", "–", "—"):
                    if _prev_atom(toks, i) is not None and _next_atom(toks, i) is not None:
                        out.append(i)
                else:
                    out.append(i)
        elif t.kind in ("sup", "sub"):
            out.append(i)
        elif t.kind == "word":
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if nxt and nxt.kind == "num" and not nxt.space:
                out.append(i)
    return out


def _walk_edges(toks: list[_Tok], lo: int, hi: int, occupied: set[int],
                allow: set[str]) -> tuple[int, int]:
    """Expand [lo, hi) outward over mathish tokens, honouring bracket depth."""
    depth = 0
    i = lo - 1
    while i >= 0:
        if i in occupied:
            break
        t = toks[i]
        if t.kind == "sym":
            if t.text in _CLOSE:
                depth += 1
            elif t.text in _OPEN:
                if depth > 0:
                    depth -= 1
                else:
                    break
            elif t.text == ":":
                break
        if not _is_mathish(t, allow):
            break
        lo = i
        i -= 1
    depth = 0
    i = hi
    while i < len(toks):
        if i in occupied:
            break
        t = toks[i]
        if t.kind == "sym":
            if t.text in _OPEN:
                depth += 1
            elif t.text in _CLOSE:
                if depth > 0:
                    depth -= 1
                else:
                    break
            elif t.text == ":":
                break
        if not _is_mathish(t, allow):
            break
        hi = i + 1
        i += 1
    return lo, hi


def _expand(toks: list[_Tok], anchor: int, occupied: set[int]) -> tuple[int, int]:
    allow = _FUNC_WORDS | _UNIT_WORDS | _ELEMENT_WORDS | _CONNECTOR_WORDS
    lo, hi = anchor, anchor + 1
    for _ in range(4):
        nlo, nhi = _walk_edges(toks, lo, hi, occupied, allow)
        # close brackets that straddle the run edges:  n(n - 1/2)
        if nlo > 0 and toks[nlo - 1].kind == "sym" and toks[nlo - 1].text in _OPEN:
            ci = _group_extent(toks, nlo - 1)
            if ci is not None and nlo <= ci < nhi:
                nlo -= 1
        if nhi < len(toks) and toks[nhi].kind == "sym" and toks[nhi].text in _CLOSE:
            oi = _group_extent(toks, nhi)
            if oi is not None and nlo <= oi < nhi:
                nhi += 1
        if (nlo > 0 and nhi < len(toks)
                and toks[nlo - 1].kind == "sym" and toks[nlo - 1].text in _OPEN
                and toks[nhi].kind == "sym" and toks[nhi].text in _CLOSE
                and _group_extent(toks, nlo - 1) == nhi):
            nlo -= 1
            nhi += 1
        if (nlo, nhi) == (lo, hi):
            break
        lo, hi = nlo, nhi
    # trim lone edge punctuation ("5 = 0." keeps the full stop in prose)
    while hi > lo and toks[hi - 1].kind == "sym" and toks[hi - 1].text in _TRIM_EDGE_SYMS:
        hi -= 1
    while lo < hi and toks[lo].kind == "sym" and toks[lo].text in _TRIM_EDGE_SYMS:
        lo += 1
    return lo, hi


def _weak_runs(toks: list[_Tok], occupied: set[int]) -> list[tuple[int, int]]:
    """Pure expressions like '2x + 3' that carry no strong anchor."""
    allow = _FUNC_WORDS | _UNIT_WORDS | _ELEMENT_WORDS | _CONNECTOR_WORDS
    runs = []
    i = 0
    while i < len(toks):
        if i in occupied or not _is_mathish(toks[i], allow):
            i += 1
            continue
        j = i
        depth = 0
        ops = 0
        while j < len(toks):
            t = toks[j]
            if j in occupied and j != i:
                break
            if t.kind == "sym":
                if t.text in _OPEN:
                    depth += 1
                elif t.text in _CLOSE:
                    if depth == 0:
                        break
                    depth -= 1
                elif t.text in (",", "."):
                    if depth == 0:
                        break
                elif t.text in _LOW_OPS + _MID_OPS + "^±":
                    ops += 1
            if not _is_mathish(t, allow):
                break
            j += 1
        if j - i >= 3 and ops >= 1:
            runs.append((i, j))
        i = max(j, i + 1)
    return runs


# --------------------------------------------------------------------------
# run -> Typst maths source
# --------------------------------------------------------------------------

def _quote(s: str) -> str:
    """Upright literal text inside maths mode (typst string)."""
    inner = s.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{inner}"'


_SYM_OUT = {
    "−": " - ", "–": " - ", "—": " - ",
    "×": " times ", "∗": " times ", "*": " dot ", "·": " dot ",
    "÷": " div ",
    "±": " plus.minus ", "∓": " minus.plus ",
    "≤": " <= ", "≥": " >= ", "≠": " != ",
    "≈": " approx ", "≡": " == ", "≅": " approx ",
    "→": " -> ", "⟶": " -> ", "←": " <- ",
    "∞": " infinity ",
    "∫": " integral ", "∑": " sum ", "∏": " product ",
    "∂": " diff ", "∆": " Delta ", "|": " | ",
    "{": " lr({) ", "}": " lr(}) ",
}


class _Emitter:
    def __init__(self, toks: list[_Tok], chemistry: bool):
        self.toks = [t for t in toks if t.kind != "ws"]
        self.chem = chemistry

    def emit(self) -> str:
        out = self._expr()
        if self.toks:
            raise ValueError("unconsumed tokens in maths run")
        return out.strip()

    # expr := sum ( (=,<=,<,...,comma) sum )*
    # sum  := prod ( (+,-) prod )*
    # prod := frac ( (times|div|juxt) frac )*
    # frac := chain ( '/' chain )*
    # chain := attach+      (implicit multiplication)
    # attach := atom ( (^|_) arg | flattened digit )*

    def _expr(self) -> str:
        parts = [self._sum()]
        ops: list[str] = []
        while self.toks:
            t = self.toks[0]
            if t.kind == "sym" and t.text in ("=", "<", ">", "≤", "≥", "≠", "≈", "≡", "→", "←", ","):
                self.toks.pop(0)
                op = {"≤": "<=", "≥": ">=", "≠": "!=", "≈": "approx", "≡": "==",
                      "→": "->", "←": "<-", ",": ","}.get(t.text, t.text)
                ops.append(f" {op} ")
                parts.append(self._sum() if self.toks else "")
            else:
                break
        out = parts[0]
        for op, p in zip(ops, parts[1:]):
            out += op + p
        return out

    def _sum(self) -> str:
        out = self._prod()
        while self.toks:
            t = self.toks[0]
            if t.kind == "sym" and t.text in ("+", "-", "−", "–", "—"):
                self.toks.pop(0)
                sign = "-" if t.text != "+" else "+"
                out += f" {sign} " + (self._prod() if self.toks else "")
            else:
                break
        return out

    def _prod(self) -> str:
        out = self._frac()
        while self.toks:
            t = self.toks[0]
            if t.kind == "sym" and t.text in ("×", "∗"):
                self.toks.pop(0)
                out += " times " + (self._frac() if self.toks else "")
            elif t.kind == "sym" and t.text in ("*", "·"):
                self.toks.pop(0)
                out += " dot " + (self._frac() if self.toks else "")
            elif t.kind == "sym" and t.text == "÷":
                self.toks.pop(0)
                out += " div " + (self._frac() if self.toks else "")
            elif self._starts_atom():
                out += " " + self._frac()      # implicit multiplication
            else:
                break
        return out

    def _frac(self) -> str:
        out = self._chain()
        while self.toks and self.toks[0].kind == "sym" and self.toks[0].text == "/":
            self.toks.pop(0)
            den = self._chain() if self._starts_atom() else "1"
            out = f"frac({out}, {den})"
        return out

    def _chain(self) -> str:
        """Juxtaposed atoms; fraction sides span the whole product (42w/5l)."""
        out = self._attach()
        while self._starts_atom():
            out += " " + self._attach()
        return out

    def _starts_atom(self) -> bool:
        if not self.toks:
            return False
        t = self.toks[0]
        return t.kind in ("num", "greek", "sup", "sub", "word") or (
            t.kind == "sym" and (t.text in _OPEN or t.text in "|√∫∑∏"))

    def _attach(self) -> str:
        out = self._atom()
        while self.toks:
            t = self.toks[0]
            if t.kind == "sym" and t.text in ("^", "_"):
                self.toks.pop(0)
                out += t.text + self._attach_arg()
            elif t.kind == "sup":
                self.toks.pop(0)
                out += "^(" + t.text.translate(_SUP_MAP) + ")"
            elif t.kind == "sub":
                self.toks.pop(0)
                out += "_(" + t.text.translate(_SUB_MAP) + ")"
            else:
                break
        return out

    def _attach_arg(self) -> str:
        if not self.toks:
            return "()"
        t = self.toks[0]
        if t.kind == "sym" and t.text in _OPEN:
            return self._atom()
        if t.kind == "num":
            self.toks.pop(0)
            return t.text if len(t.text) == 1 else f"({t.text})"
        if t.kind == "word":
            self.toks.pop(0)
            return self._word_out(t.text)
        if t.kind == "greek":
            self.toks.pop(0)
            return _GREEK_MAP[t.text]
        if t.kind in ("sup", "sub"):
            self.toks.pop(0)
            mapper = _SUP_MAP if t.kind == "sup" else _SUB_MAP
            return "(" + t.text.translate(mapper) + ")"
        self.toks.pop(0)
        return _quote(t.text)

    def _atom(self) -> str:
        t = self.toks.pop(0)
        if t.kind == "num":
            # unary minus directly attached: "-2"
            return t.text
        if t.kind == "greek":
            return _GREEK_MAP[t.text]
        if t.kind in ("sup", "sub"):
            mapper = _SUP_MAP if t.kind == "sup" else _SUB_MAP
            return ("^(" if t.kind == "sup" else "_(") + t.text.translate(mapper) + ")"
        if t.kind == "word":
            return self._word_atom(t)
        if t.kind == "sym":
            if t.text == "√":
                return self._sqrt()
            if t.text in _OPEN:
                return self._group(t.text)
            if t.text in ("-", "−", "–", "—") and self._starts_atom():
                return "-" + self._chain()
            return _SYM_OUT.get(t.text, _quote(t.text))
        return _quote(t.text)

    def _sqrt(self) -> str:
        if not self.toks:
            return "sqrt(1)"
        if self.toks[0].kind == "sym" and self.toks[0].text in _OPEN:
            grp = self._atom()
            return f"sqrt{grp}" if grp.startswith("(") else f"sqrt({grp})"
        return "sqrt(" + self._attach() + ")"

    def _group(self, open_ch: str) -> str:
        depth = 1
        inner: list[_Tok] = []
        close_ch = {"(": ")", "[": "]", "{": "}"}[open_ch]
        while self.toks:
            t = self.toks.pop(0)
            if t.kind == "sym" and t.text in _OPEN:
                depth += 1
            elif t.kind == "sym" and t.text in _CLOSE:
                depth -= 1
                if depth == 0:
                    close_ch = t.text
                    break
            inner.append(t)
        inner_src = _Emitter(inner, self.chem)._expr() if inner else ""
        o = _SYM_OUT.get(open_ch, open_ch)
        c = _SYM_OUT.get(close_ch, close_ch)
        return o + inner_src + c

    def _word_atom(self, t: _Tok) -> str:
        w = t.text
        nxt = self.toks[0] if self.toks else None
        if nxt is not None and nxt.kind == "num" and not nxt.space:
            self.toks.pop(0)
            base = self._word_out(w)
            if self.chem and _element_split(w):
                return f"{base}_{nxt.text}" if len(nxt.text) == 1 else f"{base}_({nxt.text})"
            return f"{base}^{nxt.text}" if len(nxt.text) == 1 else f"{base}^({nxt.text})"
        return self._word_out(w)

    def _word_out(self, w: str) -> str:
        if len(w) == 1:
            return w                      # single letters are always variables
        low = w.lower()
        if low in _FUNC_WORDS:
            return low
        if low in _CONNECTOR_WORDS:
            return _quote(low)
        if self.chem:
            if _element_split(w):
                return _quote(w)          # one upright run: "ZnSO", not "Zn" "S" "O"
        if _is_var_product(w):
            return " ".join(w)            # pq -> p q  (implicit multiplication)
        if w in _ELEMENT_WORDS:
            return w
        if w in _UNIT_WORDS or low in _UNIT_WORDS:
            return _quote(w)
        return _quote(low)


def _run_to_typst(toks: list[_Tok], chemistry: bool) -> str:
    if chemistry:
        # hydrate dots: "ZnSO4.7H2O" -> "ZnSO4 · 7H2O"
        raw = "".join((" " if t.space else "") + t.text for t in toks)
        raw = re.sub(r"(?<=\d)\.(?=\d[A-Z])", " · ", raw)
        toks = _tokenize(raw)
    return _Emitter(toks, chemistry).emit()


# --------------------------------------------------------------------------
# explicit-markup and pattern extraction
# --------------------------------------------------------------------------

_EXPLICIT_RE = re.compile(
    r"\$\$(?P<d1>.*?)\$\$"
    r"|\\\[(?P<d2>.*?)\\\]"
    r"|\\\((?P<i1>.*?)\\\)"
    r"|(?<![\w$])\$(?P<i2>[^$]+?)\$(?![\w$])",
    re.S,
)

_MATRIX_RE = re.compile(r"\|(?P<body>[^|]+)\|")
_SCI_RE = re.compile(
    r"(?P<mant>\d+(?:\.\d+)?)\s*(?P<x>[x×X*])\s*10\s*(?P<caret>\^?)\s*"
    r"(?P<exp>[−-]?\d+)"
)
_UNIT_TAIL_RE = re.compile(
    r"(kg|mg|km|cm|mm|dm3|cm3|m3|mL|ml|mol|kJ|kWh|km/h)\b")


def _latex_to_typst(src: str) -> str:
    """Translate the small LaTeX subset found in the bank into Typst maths.

    The output is *direct* Typst source (not re-tokenised), so multi-character
    operators such as "->" and quoted upright text stay intact.
    """
    s = src
    for _ in range(6):
        ns = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"frac(\1, \2)", s)
        if ns == s:
            break
        s = ns
    for _ in range(6):
        ns = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"sqrt(\1)", s)
        if ns == s:
            break
        s = ns
    rep = {
        r"\left(": "(", r"\right)": ")", r"\left[": "[", r"\right]": "]",
        r"\left\{": " lr({) ", r"\right\}": " lr(}) ",
        r"\left|": " | ", r"\right|": " | ",
        r"\times": " times ", r"\cdot": " dot ", r"\div": " div ",
        r"\pm": " plus.minus ", r"\mp": " minus.plus ",
        r"\leq": " <= ", r"\le": " <= ", r"\geq": " >= ", r"\ge": " >= ",
        r"\neq": " != ", r"\approx": " approx ", r"\equiv": " == ",
        r"\to": " -> ", r"\rightarrow": " -> ", r"\longrightarrow": " -> ",
        r"\sum": " sum ", r"\int": " integral ", r"\infty": " infinity ",
        r"\quad": " #h(1em) ", r"\qquad": " #h(2em) ",
        r"\%": "\\%", r"\{": " lr({) ", r"\}": " lr(}) ",
    }
    for k, v in rep.items():
        s = s.replace(k, v)
    s = re.sub(
        r"\\(alpha|beta|gamma|delta|epsilon|zeta|eta|theta|iota|kappa|"
        r"lambda|mu|nu|xi|rho|sigma|tau|upsilon|phi|chi|psi|omega|pi|"
        r"Gamma|Delta|Theta|Lambda|Xi|Pi|Sigma|Phi|Psi|Omega)\b",
        lambda m: " pi " if m.group(1) == "pi" else f" {m.group(1)} ", s)
    s = re.sub(r"\^\{([^{}]*)\}", r"^(\1)", s)
    s = re.sub(r"_\{([^{}]*)\}", r"_(\1)", s)
    s = re.sub(r"\\text\s*\{([^{}]*)\}", lambda m: _quote(m.group(1)), s)
    s = re.sub(r"\\mathrm\s*\{([^{}]*)\}", lambda m: _quote(m.group(1)), s)
    s = re.sub(r"\\[a-zA-Z]+", " ", s)   # any leftover commands
    # raw unicode symbols found in the bank -> typst maths tokens
    for k, v in _SYM_OUT.items():
        s = s.replace(k, v)
    for k, v in _GREEK_MAP.items():
        s = s.replace(k, f" {v} ")
    s = _sanitise_bare_words(s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


_TYPST_KEYWORDS = frozenset(
    list(_FUNC_WORDS) + list(_CONNECTOR_WORDS) + [
        "dif", "sum", "product", "integral", "infinity", "pi", "dot", "times",
        "div", "plus", "minus", "lr", "h", "rgb", "none", "mat", "vec",
        "cases", "abs", "root", "and", "or", "not", "tilde", "hat", "bar",
        "arrow", "stretch", "sym", "upright", "italic", "bold", "op", "mid",
        "thin", "wide", "class", "attach", "scripts", "limit", "limits",
    ]) | frozenset(_GREEK_MAP.values())


def _sanitise_bare_words(s: str) -> str:
    """Make bare multi-letter words safe inside Typst maths.

    Quoted spans are left alone; differentials like dx become upright
    "dif x"; other words are spaced into variable products (d x).
    """
    out: list[str] = []
    for i, part in enumerate(re.split(r'("[^"]*")', s)):
        if i % 2:                      # quoted upright text
            out.append(part)
            continue
        part = re.sub(r"\bd([a-z])\b", r"dif \1", part)

        def fix(m: re.Match) -> str:
            w = m.group(0)
            if w.lower() in _TYPST_KEYWORDS:
                return w
            return " ".join(w)

        part = re.sub(r"\b[A-Za-z]{2,}\b", fix, part)
        out.append(part)
    return "".join(out)


def _matrix_to_typst(body: str) -> str:
    rows = [r for r in re.split(r"[;]", body) if r.strip()]
    cells = []
    for r in rows:
        row = [c for c in re.split(r"\s+|,", r.strip()) if c]
        cells.append(", ".join(_fragment(c) for c in row))
    return "mat(" + "; ".join(cells) + ")"


def _fragment(text: str) -> str:
    toks = _tokenize(text)
    return _run_to_typst(toks, chemistry=False) if toks else '""'


# --------------------------------------------------------------------------
# public entry point
# --------------------------------------------------------------------------

def _plain_fallback(src: str) -> str:
    """Human-readable plain text for un-renderable markup: never backslashes."""
    s = src
    for _ in range(6):
        ns = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
        if ns == s:
            break
        s = ns
    s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"√(\1)", s)
    s = re.sub(r"\\(?:text|mathrm)\s*\{([^{}]*)\}", r"\1", s)
    rep = {
        r"\times": "×", r"\cdot": "·", r"\div": "÷", r"\pm": "±", r"\mp": "∓",
        r"\leq": "≤", r"\le": "≤", r"\geq": "≥", r"\ge": "≥", r"\neq": "≠",
        r"\approx": "≈", r"\to": "→", r"\rightarrow": "→",
        r"\sum": "∑", r"\int": "∫", r"\infty": "∞",
        r"\left": "", r"\right": "", r"\quad": " ", r"\qquad": " ",
    }
    for k, v in rep.items():
        s = s.replace(k, v)
    name2char = {v: k for k, v in _GREEK_MAP.items()}
    s = re.sub(
        r"\\(alpha|beta|gamma|delta|epsilon|zeta|eta|theta|iota|kappa|"
        r"lambda|mu|nu|xi|rho|sigma|tau|upsilon|phi|chi|psi|omega|pi)\b",
        lambda m: name2char.get(m.group(1), ""), s)
    s = re.sub(r"\\[a-zA-Z]+", "", s)      # drop any remaining commands
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def segment_text(text: str) -> list[Segment]:
    """Split *text* into prose and maths segments (Typst maths source)."""
    if not text:
        return []
    spans: list[tuple[int, int, str, str]] = []

    for m in _EXPLICIT_RE.finditer(text):
        src = m.group("d1") or m.group("d2") or m.group("i1") or m.group("i2") or ""
        if not src.strip():
            continue
        try:
            src_typst = _latex_to_typst(src)
        except Exception:
            continue          # leave unparseable markup as plain text
        if src_typst.strip():
            spans.append((m.start(), m.end(), src_typst, _plain_fallback(src)))

    def free(pos: int) -> bool:
        return not any(s <= pos < e for s, e, _, _ in spans)

    for m in _MATRIX_RE.finditer(text):
        if not free(m.start()):
            continue
        body = m.group("body")
        if ";" not in body:
            continue
        if not re.fullmatch(r"[0-9\s.,+\-−()'A-Za-z^_;]*", body):
            continue
        spans.append((m.start(), m.end(), _matrix_to_typst(body), text[m.start():m.end()]))

    for m in _SCI_RE.finditer(text):
        if not free(m.start()):
            continue
        mant = m.group("mant")
        exp = m.group("exp").replace("−", "-").replace("--", "-")
        end = m.end()
        unit = ""
        um = _UNIT_TAIL_RE.match(text, end)
        if um:
            unit = um.group(1)
            end = um.end()
        src = f"{mant} times 10^({exp})"
        if unit:
            src += " " + _quote(unit)
        spans.append((m.start(), end, src, text[m.start():end]))

    for s, e, src in _scan_runs(text, {(s, e) for s, e, _, _ in spans}):
        spans.append((s, e, src, text[s:e]))

    spans.sort(key=lambda x: (x[0], -(x[1])))
    merged: list[tuple[int, int, str, str]] = []
    for s, e, src, disp in spans:
        if merged and s < merged[-1][1]:
            continue
        merged.append((s, e, src, disp))

    out: list[Segment] = []
    pos = 0
    for s, e, src, disp in merged:
        if s > pos:
            gap = text[pos:s]
            if out and out[-1].kind == "text":
                out[-1] = replace(out[-1], content=out[-1].content + gap,
                                  raw=out[-1].raw + gap)
            else:
                out.append(Segment("text", gap, gap))
        out.append(Segment("math", src, disp))
        pos = e
    if pos < len(text):
        tail = text[pos:]
        if out and out[-1].kind == "text":
            out[-1] = replace(out[-1], content=out[-1].content + tail,
                              raw=out[-1].raw + tail)
        else:
            out.append(Segment("text", tail, tail))

    out = [s for s in out if s.content.strip() or s.kind == "math"]
    return _merge_adjacent_math(out)


def _merge_adjacent_math(segs: list[Segment]) -> list[Segment]:
    """Join maths runs separated by nothing, or by whitespace/=/comma only."""
    merged: list[Segment] = []
    for seg in segs:
        if merged and seg.kind == "math" and merged[-1].kind == "math":
            prev = merged.pop()
            merged.append(Segment("math", prev.content + " " + seg.content,
                                  prev.raw + seg.raw))
        elif (merged and seg.kind == "math" and merged[-1].kind == "text"
                and len(merged) >= 2 and merged[-2].kind == "math"
                and re.fullmatch(r"[\s=,]*", merged[-1].content or "")):
            gap = merged.pop()
            prev = merged.pop()
            glue = re.sub(r"=", " = ", gap.content)
            glue = re.sub(r",", " , ", glue)
            merged.append(Segment("math", prev.content + glue + seg.content,
                                  prev.raw + gap.raw + seg.raw))
        else:
            merged.append(seg)
    return merged


def _scan_runs(text: str, occupied_spans: set[tuple[int, int]]) -> list[tuple[int, int, str]]:
    results: list[tuple[int, int, str]] = []
    cuts = sorted(occupied_spans)
    regions = []
    pos = 0
    for s, e in cuts:
        if s > pos:
            regions.append((pos, s))
        pos = max(pos, e)
    if pos < len(text):
        regions.append((pos, len(text)))

    for rlo, rhi in regions:
        chunk = text[rlo:rhi]
        if not re.search(r"[0-9A-Za-z=√^∫∑±≤≥≠]", chunk):
            continue
        toks = _tokenize(chunk)
        spans: list[tuple[int, int]] = []
        for m in _TOKEN_RE.finditer(chunk):
            if m.lastgroup == "ws":
                continue
            spans.append((m.start(), m.end()))
        if not spans:
            continue
        occ: set[int] = set()
        runs: list[tuple[int, int]] = []
        for a in _triggers(toks):
            if a in occ:
                continue
            lo, hi = _expand(toks, a, occ)
            if hi > lo:
                runs.append((lo, hi))
                occ.update(range(lo, hi))
        for lo, hi in _weak_runs(toks, occ):
            runs.append((lo, hi))
            occ.update(range(lo, hi))
        kept: list[tuple[int, int, str]] = []
        for lo, hi in sorted(runs):
            frag = toks[lo:hi]
            if not frag or not any(_is_atomish(t) for t in frag):
                continue
            try:
                src = _run_to_typst(frag, _looks_chemical(frag))
            except Exception:
                continue
            if not src.strip():
                continue
            kept.append((rlo + spans[lo][0], rlo + spans[hi - 1][1], src))
        results.extend(kept)
    return results
