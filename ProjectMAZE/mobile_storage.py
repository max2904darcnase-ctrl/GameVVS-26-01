"""Локальные аккаунты и полное сохранение игры в SQLite."""
import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager


class Storage:
    def __init__(self, path):
        self.path = str(path)
        with self.connection() as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                salt TEXT NOT NULL, password_hash TEXT NOT NULL,
                save_json TEXT)''')

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _hash(self, password, salt):
        return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 120000).hex()

    def register(self, username, password):
        username = username.strip()
        if not 3 <= len(username) <= 32:
            raise ValueError('Логин: от 3 до 32 символов.')
        if not 4 <= len(password) <= 128:
            raise ValueError('Пароль: от 4 до 128 символов.')
        salt = secrets.token_hex(16)
        try:
            with self.connection() as conn:
                cursor = conn.execute('INSERT INTO profiles(username, salt, password_hash) VALUES(?,?,?)',
                                      (username, salt, self._hash(password, salt)))
                return cursor.lastrowid, username
        except sqlite3.IntegrityError:
            raise ValueError('Этот логин уже занят.') from None

    def login(self, username, password):
        with self.connection() as conn:
            row = conn.execute('SELECT id, username, salt, password_hash FROM profiles WHERE username=?',
                               (username.strip(),)).fetchone()
        if not row or not hmac.compare_digest(self._hash(password, row[2]), row[3]):
            raise ValueError('Неверный логин или пароль.')
        return row[0], row[1]

    def save(self, profile_id, data):
        with self.connection() as conn:
            conn.execute('UPDATE profiles SET save_json=? WHERE id=?',
                         (json.dumps(data, ensure_ascii=False), profile_id))

    def load(self, profile_id):
        with self.connection() as conn:
            row = conn.execute('SELECT save_json FROM profiles WHERE id=?', (profile_id,)).fetchone()
        return json.loads(row[0]) if row and row[0] else None
