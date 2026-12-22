"""Password policy and per-process throttling for the local web service."""

import hashlib
import re
import secrets
from collections import deque
from threading import BoundedSemaphore, Lock
from time import monotonic
from unicodedata import normalize

from fastapi import HTTPException


def weak(value, login):
    # Normalize only for screening. The hash uses the exact input.
    key = "".join(c for c in normalize("NFKC", value).casefold() if c.isalnum())
    if len(value.strip()) < 15 or len(set(value.casefold())) < 5:
        return True
    if key and (key in login.casefold() or re.fullmatch(r"(.{1,8})\1+", key)):
        return True
    sequences = ("abcdefghijklmnopqrstuvwxyz", "qwertyuiopasdfghjklzxcvbnm",
                 "1q2w3e4r5t6y7u8i9o0p", "0123456789" * 14,
                 "йцукенгшщзхъфывапролджэячсмитьбю")
    if len(key) >= 8 and any(key in seq or key in seq[::-1] for seq in sequences):
        return True
    base = key.strip("0123456789")
    if base and base == "".join(c for c in login.casefold() if c.isalnum()).strip("0123456789"):
        return True
    return base in {
        "password", "pssw0rd", "p4ssw0rd", "passw0rd", "abc", "abcdef", "passwordpassword", "пароль", "парольпароль", "changeme",
        "admin", "администратор", "administrator", "letmein", "arabicvision",
        "qwerty", "qwertyuiop", "qwertyuiopasdfghjkl", "йцукен", "iloveyou",
        "localdevelopmentonly", "postgres", login.casefold(),
    }


def validate(value, login):
    if weak(value, login):
        raise HTTPException(422, "Выберите уникальную парольную фразу от 15 символов без простых повторов и логина.")


_slots = BoundedSemaphore(3)


def derive(value, salt, parallelism):
    if not _slots.acquire(timeout=2):
        raise HTTPException(429, "Сервер занят. Повторите попытку позже.")
    try:
        return hashlib.scrypt(value.encode(), salt=bytes.fromhex(salt),
                              n=16384, r=8, p=parallelism, dklen=64).hex()
    finally:
        _slots.release()


def encode(value):
    salt = secrets.token_hex(16)
    return "s2:" + salt + ":" + derive(value, salt, 5)


def verify(value, stored):
    current = stored.startswith("s2:")
    fields = stored.removeprefix("s2:").split(":")
    if len(fields) != 2 or not re.fullmatch("[0-9a-f]{32}", fields[0]):
        return False
    return secrets.compare_digest(derive(value, fields[0], 5 if current else 1), fields[1])


class Attempts:
    """Reserve a slot before hashing, including concurrent requests."""

    def __init__(self):
        self.lock = Lock()
        self.events = {}

    def reserve(self, host, login):
        with self.lock:
            now = monotonic()
            for key, times in list(self.events.items()):
                while times and times[0] <= now - 60:
                    times.popleft()
                if not times:
                    del self.events[key]
            keys = (("host", host), ("account", login))
            if (len(self.events) >= 4096 or len(self.events.get(keys[0], ())) >= 30
                    or len(self.events.get(keys[1], ())) >= 5):
                raise HTTPException(429, "Слишком много попыток. Подождите минуту.",
                                    headers={"Retry-After": "60"})
            for key in keys:
                self.events.setdefault(key, deque()).append(now)

    def success(self, login):
        with self.lock:
            self.events.pop(("account", login), None)


attempts = Attempts()
