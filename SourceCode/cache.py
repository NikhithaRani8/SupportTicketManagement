"""Per-user in-memory cache with time-based expiry."""
import time

TTL_SECONDS = 60
_store = {}  # user_id -> (saved_at, data)


def get(user_id):
    entry = _store.get(user_id)
    if entry and time.time() - entry[0] < TTL_SECONDS:
        return entry[1]
    _store.pop(user_id, None)
    return None


def put(user_id, data):
    _store[user_id] = (time.time(), data)


def invalidate(user_id):
    _store.pop(user_id, None)


def clear():
    _store.clear()
