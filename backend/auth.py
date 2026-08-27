from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from backend.config import SESSION_PIN


@dataclass
class LockStatus:
    locked: bool
    has_pin: bool


class SessionPinLock:
    def __init__(self, pin: str | None = None) -> None:
        self._pin_hash = self._hash(pin) if pin else None
        self._locked = False

    @staticmethod
    def _hash(pin: str | None) -> str | None:
        if not pin:
            return None
        return hashlib.sha256(pin.encode("utf-8")).hexdigest()

    def set_pin(self, pin: str) -> None:
        self._pin_hash = self._hash(pin)

    def verify_pin(self, pin: str) -> bool:
        if not self._pin_hash:
            return True
        return hmac.compare_digest(self._pin_hash, self._hash(pin) or "")

    def lock(self) -> None:
        if self._pin_hash:
            self._locked = True

    def unlock(self, pin: str) -> bool:
        if self.verify_pin(pin):
            self._locked = False
            return True
        return False

    def status(self) -> LockStatus:
        return LockStatus(locked=self._locked, has_pin=bool(self._pin_hash))


pin_lock = SessionPinLock(SESSION_PIN)
