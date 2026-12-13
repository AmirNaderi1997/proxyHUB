"""One local SQLite database per Hub. Only digests are retained for invitations."""
from contextlib import closing
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time


def username(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{3,32}', value):
        raise ValueError()
    return value.lower()


def derive(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3,
                          maxmem=64 * 1024 * 1024, dklen=32)


def digest(code):
    return hashlib.sha256(code.encode()).digest()


class Accounts:
    def __init__(self, path, initial):
        self.path = path
        with closing(self.connect()) as db, db:
            path.chmod(0o600)
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    name TEXT PRIMARY KEY, salt BLOB NOT NULL, verifier BLOB NOT NULL,
                    created INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS invitations (
                    digest BLOB PRIMARY KEY, expires INTEGER NOT NULL);
            """)
            if not db.execute("SELECT 1 FROM users WHERE name='operator'").fetchone():
                if not initial or len(initial) < 16:
                    raise RuntimeError('Missing operator bootstrap credential.')
                self.insert(db, 'operator', initial)
        self.dummy = os.urandom(16), os.urandom(32)

    def connect(self):
        return sqlite3.connect(self.path, timeout=5)

    @staticmethod
    def insert(db, name, password):
        salt = os.urandom(16)
        db.execute('INSERT INTO users VALUES (?, ?, ?, ?)',
                   (name, salt, derive(password, salt), int(time.time())))

    def verify(self, name, password):
        with closing(self.connect()) as db:
            row = db.execute('SELECT salt, verifier FROM users WHERE name=?', (name,)).fetchone()
        salt, expected = row or self.dummy
        return hmac.compare_digest(derive(password, salt), expected) and row is not None

    def invite(self):
        code = secrets.token_urlsafe(24)
        with closing(self.connect()) as db, db:
            db.execute('DELETE FROM invitations WHERE expires <= ?', (time.time(),))
            db.execute('INSERT INTO invitations VALUES (?, ?)', (digest(code), int(time.time()) + 86400))
        return code

    def register(self, name, password, code):
        try:
            with closing(self.connect()) as db, db:
                used = db.execute('DELETE FROM invitations WHERE digest=? AND expires>?',
                                  (digest(code), time.time()))
                if not used.rowcount:
                    return False
                self.insert(db, name, password)
            return True
        except sqlite3.IntegrityError:
            return False
