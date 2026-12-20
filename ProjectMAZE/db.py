# db.py
import sqlite3
import json
import hashlib
import os
import uuid
from card import build_card_pool

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "game.db")

_POOL = None

def _pool_by_key():
    """Ленивый словарь 'ключ карты -> объект' для восстановления колоды."""
    global _POOL
    if _POOL is None:
        _POOL = {c.key(): c for c in build_card_pool()}
    return _POOL

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    with get_conn() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            deck_json TEXT DEFAULT '[]',
            wins INTEGER DEFAULT 0,
            deaths INTEGER DEFAULT 0
        )""")
        _ensure_columns(conn)   # <-- добавь эту строку


def _hash(password, salt):
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()

def register(username, password):
    """Возвращает (успех, сообщение)."""
    init_db()
    if len(username) < 3:
        return False, "Логин: минимум 3 символа"
    if len(password) < 4:
        return False, "Пароль: минимум 4 символа"
    with get_conn() as conn:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE username=?", (username,)).fetchone()
        if exists:
            return False, "Такой логин уже занят"
        salt = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO users(username, password_hash, salt) VALUES(?,?,?)",
            (username, _hash(password, salt), salt))
    return True, "Аккаунт создан. Теперь войдите."

def login(username, password):
    """Возвращает dict пользователя или None."""
    init_db()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, password_hash, salt FROM users WHERE username=?",
            (username,)).fetchone()
    if not row:
        return None
    user_id, password_hash, salt = row
    if _hash(password, salt) != password_hash:
        return None
    return {"id": user_id, "username": username}

# ---------- колода и статистика ----------

def save_deck(user_id, deck):
    """Колода карт-объектов -> JSON по ключам card.key()."""
    data = [list(c.key()) for c in deck]
    with get_conn() as conn:
        conn.execute("UPDATE users SET deck_json=? WHERE id=?",
                     (json.dumps(data), user_id))

def load_deck(user_id):
    """JSON -> список карт. None, если ещё не сохранена."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT deck_json FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or not row[0]:
        return None
    pool = _pool_by_key()
    deck = []
    for item in json.loads(row[0]):
        card = pool.get(tuple(item))
        if card:
            deck.append(card)
    return deck or None

def add_win(user_id):
    with get_conn() as conn:
        conn.execute("UPDATE users SET wins=wins+1 WHERE id=?", (user_id,))

def add_death(user_id):
    with get_conn() as conn:
        conn.execute("UPDATE users SET deaths=deaths+1 WHERE id=?", (user_id,))
def delete_user(username):
    """Удаляет аккаунт со всей его статистикой и колодой."""
    init_db()
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM users WHERE username=?", (username,))
    return cur.rowcount > 0   # True, если аккаунт существовал

def reset_password(username, new_password):
    """Перезаписывает хеш пароля. Возвращает (успех, сообщение)."""
    init_db()
    if len(new_password) < 4:
        return False, "Пароль: минимум 4 символа"
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if not row:
            return False, "Пользователь не найден"
        salt = uuid.uuid4().hex
        conn.execute(
            "UPDATE users SET password_hash=?, salt=? WHERE id=?",
            (_hash(new_password, salt), salt, row[0]))
    return True, "Пароль обновлён. Теперь войдите."


# ---------- прогресс: апгрейды и уровень сложности ----------

def _ensure_columns(conn):
    """Добавляет новые колонки в существующую таблицу (для старых game.db)."""
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)")]
    new_cols = [
        ("base_em", "INTEGER DEFAULT 4"),
        ("base_hand", "INTEGER DEFAULT 5"),
        ("attack_mult", "REAL DEFAULT 1.0"),
        ("start_shield", "INTEGER DEFAULT 0"),
        ("regen", "INTEGER DEFAULT 0"),
        ("bosses_killed", "INTEGER DEFAULT 0"),
        ("maze_level", "INTEGER DEFAULT 1"),
        ("pos_x", "INTEGER DEFAULT -1"),
        ("pos_y", "INTEGER DEFAULT -1"),
        ("enemies_left", "INTEGER DEFAULT -1"),
        ("completed_once", "INTEGER DEFAULT 0"),
        ("keys", "INTEGER DEFAULT 0"),
        ("key_x", "INTEGER DEFAULT -1"),
        ("key_y", "INTEGER DEFAULT -1"),
        ("boss_done", "INTEGER DEFAULT 0"),
        ("seen_json", "TEXT DEFAULT '[]'"),
        ("maze_json", "TEXT DEFAULT ''"),

    ]
    for name, decl in new_cols:
        if name not in cols:
            conn.execute(f"ALTER TABLE users ADD COLUMN {name} {decl}")


def save_stats(user_id, base_em, base_hand, attack_mult, start_shield, regen):
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET base_em=?, base_hand=?, attack_mult=?, "
            "start_shield=?, regen=? WHERE id=?",
            (base_em, base_hand, attack_mult, start_shield, regen, user_id))


def load_stats(user_id):
    """Возвращает (base_em, base_hand, attack_mult, start_shield, regen) или None."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT base_em, base_hand, attack_mult, start_shield, regen "
            "FROM users WHERE id=?", (user_id,)).fetchone()
    return row


def save_difficulty(user_id, bosses_killed):
    with get_conn() as conn:
        conn.execute("UPDATE users SET bosses_killed=? WHERE id=?",
                     (bosses_killed, user_id))


def load_difficulty(user_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT bosses_killed FROM users WHERE id=?", (user_id,)).fetchone()
    return row[0] if row else 0

# ---------- прогресс забега ----------

def save_progress(user_id, maze_level, pos_x, pos_y, enemies_left,
                  key_x=-1, key_y=-1, boss_done=0):
    with get_conn() as conn:
        conn.execute("UPDATE users SET maze_level=?, pos_x=?, pos_y=?, "
                     "enemies_left=?, key_x=?, key_y=?, boss_done=? WHERE id=?",
                     (maze_level, pos_x, pos_y, enemies_left,
                      key_x, key_y, boss_done, user_id))

def load_progress(user_id):
    """(maze_level, pos_x, pos_y, enemies_left, key_x, key_y, boss_done) или None."""
    with get_conn() as conn:
        return conn.execute(
            "SELECT maze_level, pos_x, pos_y, enemies_left, key_x, key_y, boss_done "
            "FROM users WHERE id=?", (user_id,)).fetchone()

def save_keys(user_id, keys):
    with get_conn() as conn:
        conn.execute("UPDATE users SET keys=? WHERE id=?", (keys, user_id))

def load_keys(user_id):
    with get_conn() as conn:
        row = conn.execute("SELECT keys FROM users WHERE id=?", (user_id,)).fetchone()
    return row[0] if row else 0

def save_completed(user_id, flag):
    with get_conn() as conn:
        conn.execute("UPDATE users SET completed_once=? WHERE id=?",
                     (1 if flag else 0, user_id))

def load_completed(user_id):
    with get_conn() as conn:
        row = conn.execute("SELECT completed_once FROM users WHERE id=?",
                           (user_id,)).fetchone()
    return bool(row[0]) if row else False

def save_map(user_id, maze_json, seen_json):
    """Сохраняем сам лабиринт и исследованные клетки."""
    with get_conn() as conn:
        conn.execute("UPDATE users SET maze_json=?, seen_json=? WHERE id=?",
                     (maze_json, seen_json, user_id))

def load_map(user_id):
    """(maze_json, seen_json) — строки могут быть пустыми."""
    with get_conn() as conn:
        row = conn.execute("SELECT maze_json, seen_json FROM users WHERE id=?",
                           (user_id,)).fetchone()
    if not row:
        return "", "[]"
    return row[0] or "", row[1] or "[]"

def reset_progress(user_id):
    """Полный сброс (кнопка 'Сбросить аккаунт' в окне входа)."""
    with get_conn() as conn:
        conn.execute("""UPDATE users SET deck_json='[]', base_em=4, base_hand=5,
                        attack_mult=1.0, start_shield=0, regen=0, bosses_killed=0,
                        maze_level=1, pos_x=-1, pos_y=-1, enemies_left=-1,
                        completed_once=0, keys=0, key_x=-1, key_y=-1, boss_done=0,
                        seen_json='[]', maze_json='' WHERE id=?""", (user_id,))
