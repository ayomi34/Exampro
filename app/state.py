"""Lightweight in-memory application state for the current desktop session."""


class AppState:
    def __init__(self):
        self.current_user = None       # models.User
        self.theme_mode = "light"      # 'light' | 'dark'

    @property
    def is_authenticated(self):
        return self.current_user is not None

    def set_user(self, user):
        self.current_user = user

    def clear(self):
        self.current_user = None


state = AppState()
