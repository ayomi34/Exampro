"""Pure UI-state helpers for the mock-exam screen.

Kept free of Qt imports so the exam-interface logic can be unit-tested
without a display server.
"""

WARN_SECONDS = 300      # countdown turns amber inside the last 5 minutes
DANGER_SECONDS = 60     # ...and red inside the last minute


def timer_state(remaining_seconds: int, warn_at: int = WARN_SECONDS,
                danger_at: int = DANGER_SECONDS) -> str:
    """Visual state for the countdown chip: normal | warn | danger."""
    try:
        remaining = int(remaining_seconds)
    except (TypeError, ValueError):
        remaining = 0
    if remaining <= danger_at:
        return "danger"
    if remaining <= warn_at:
        return "warn"
    return "normal"


def palette_status(is_answered: bool, is_marked: bool) -> str:
    """Status of one question-palette tile. Marking wins over answering."""
    if is_marked:
        return "marked"
    if is_answered:
        return "answered"
    return "unanswered"


def progress_percent(answered: int, total: int) -> int:
    """Completion percentage for the palette progress bar (0-100)."""
    try:
        answered, total = int(answered), int(total)
    except (TypeError, ValueError):
        return 0
    if total <= 0:
        return 0
    return max(0, min(100, int(round(100 * answered / total))))
