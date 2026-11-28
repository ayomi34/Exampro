"""Runtime accessor for the *currently active* theme palette.

Most of the app's colors are already driven by the global QSS stylesheet
(see styles/theme.py + object names), which updates automatically whenever
the theme switches. However, a number of widgets set colors directly via
`setStyleSheet("color: #172033;")` or bake a fixed color into a qtawesome
icon pixmap — neither of those is touched by re-applying the global
stylesheet. This module gives those call sites a single place to ask
"what color should this be *right now*", so switching themes doesn't leave
stale, low-contrast colors behind.

Usage:
    from app.utils.live_theme import c
    label.setStyleSheet(f"color: {c('text')};")
"""
from app.state import state
from styles.theme import palette as _palette


def current_palette() -> dict:
    return _palette(state.theme_mode)


def c(token: str) -> str:
    """Look up a single color token from the currently active palette."""
    return current_palette().get(token, "#172033")


def neutral_tint_bg(alpha_light=0.06, alpha_dark=0.12) -> str:
    """A subtle neutral icon-wrap background that reads correctly on both
    a light card (dark tint) and a dark card (light tint)."""
    if state.theme_mode == "dark":
        return f"rgba(255,255,255,{alpha_dark})"
    return f"rgba(11,31,58,{alpha_light})"
