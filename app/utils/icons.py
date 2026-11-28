"""Central icon provider — keeps icon usage consistent across the app.

Uses qtawesome (Font Awesome / Material icon fonts bundled as a Qt icon
provider) so every icon in the UI shares the same visual language instead of
mixing emoji or ad-hoc images.
"""
import qtawesome as qta

_CACHE = {}

# Maps our internal semantic names -> qtawesome glyph names.
_MAP = {
    "logo": "fa5s.graduation-cap",
    "overview": "fa5s.th-large",
    "practice": "fa5s.pencil-alt",
    "mock-exam": "fa5s.clock",
    "subjects": "fa5s.layer-group",
    "performance": "fa5s.chart-line",
    "bookmarks": "fa5s.bookmark",
    "history": "fa5s.history",
    "leaderboard": "fa5s.trophy",
    "study-plan": "fa5s.calendar-alt",
    "notifications": "fa5s.bell",
    "settings": "fa5s.cog",
    "profile": "fa5s.user-circle",
    "logout": "fa5s.sign-out-alt",
    "search": "fa5s.search",
    "chevron-down": "fa5s.chevron-down",
    "chevron-left": "fa5s.chevron-left",
    "chevron-right": "fa5s.chevron-right",
    "menu": "fa5s.bars",
    "close": "fa5s.times",
    "check": "fa5s.check",
    "check-circle": "fa5s.check-circle",
    "x-circle": "fa5s.times-circle",
    "flag": "fa5s.flag",
    "flame": "fa5s.fire",
    "trophy": "fa5s.trophy",
    "target": "fa5s.bullseye",
    "star": "fa5s.star",
    "medal": "fa5s.medal",
    "award": "fa5s.award",
    "book-open": "fa5s.book-open",
    "trending-up": "fa5s.arrow-up",
    "trending-down": "fa5s.arrow-down",
    "arrow-left": "fa5s.arrow-left",
    "arrow-right": "fa5s.arrow-right",
    "play": "fa5s.play",
    "shuffle": "fa5s.random",
    "download": "fa5s.download",
    "eye": "fa5s.eye",
    "eye-off": "fa5s.eye-slash",
    "lock": "fa5s.lock",
    "mail": "fa5s.envelope",
    "user": "fa5s.user",
    "edit": "fa5s.edit",
    "trash": "fa5s.trash-alt",
    "plus": "fa5s.plus",
    "waec": "fa5s.book",
    "neco": "fa5s.file-alt",
    "utme": "fa5s.university",
    "math": "fa5s.square-root-alt",
    "science": "fa5s.flask",
    "language": "fa5s.language",
    "arts": "fa5s.palette",
    "commercial": "fa5s.chart-pie",
    "sun": "fa5s.sun",
    "moon": "fa5s.moon",
    "desktop": "fa5s.desktop",
    "refresh": "fa5s.sync-alt",
    "bell-outline": "fa5.bell",
    "info": "fa5s.info-circle",
    "warning": "fa5s.exclamation-triangle",
    "calendar": "fa5s.calendar-day",
    "clock": "fa5s.clock",
}


def icon(name: str, color: str = "#172033", size=None):
    key = (name, color)
    if key not in _CACHE:
        glyph = _MAP.get(name, "fa5s.circle")
        _CACHE[key] = qta.icon(glyph, color=color)
    return _CACHE[key]
