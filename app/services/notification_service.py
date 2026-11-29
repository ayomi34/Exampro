from app.database.db import get_session
from app.repositories.repo import NotificationRepository


def notify(user_id, title, message, icon="bell"):
    db = get_session()
    return NotificationRepository(db).add(user_id, title, message, icon)


def get_notifications(user_id, limit=30):
    db = get_session()
    return NotificationRepository(db).for_user(user_id, limit=limit)


def unread_count(user_id):
    db = get_session()
    return NotificationRepository(db).unread_count(user_id)


def mark_all_read(user_id):
    db = get_session()
    NotificationRepository(db).mark_all_read(user_id)
