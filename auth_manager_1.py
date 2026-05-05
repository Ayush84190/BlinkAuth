"""
auth_manager.py  —  BlinkAuth Authentication Manager
=====================================================
Provides:
  • attempt_blink_auth(live_face)  ← called by lock_screen on double-blink
  • verify_pin(entered)            ← called by lock_screen PIN pad
  • attempts_left()
  • is_locked_out() / lockout_remaining()
  • save_pattern() / verify() / has_pattern()  ← used by main.py
  • decode_pattern()
"""

import json
import hashlib
import time
import logging
from pathlib import Path

# ── Storage ───────────────────────────────────────────────────────────────────
CONFIG_DIR  = Path.home() / ".eye_auth"
AUTH_FILE   = CONFIG_DIR / "auth.json"
AUTH_LOG    = CONFIG_DIR / "audit.log"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(AUTH_LOG),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

# ── Constants ─────────────────────────────────────────────────────────────────
MAX_ATTEMPTS    = 3
LOCKOUT_SECONDS = 60
AUTH_TIMEOUT    = 15.0

# PIN stored in auth.json — change here or re-run setup
DEFAULT_PIN     = "3016"

# Blink-pattern timing
GROUP_WINDOW    = 0.45   # blinks within this gap = same group
MIN_PAUSE       = 0.55   # gap larger = new group


class AuthManager:

    def __init__(self):
        self._data           = self._load()
        self._failed         = 0
        self._lockout_until  = 0.0

    # ══════════════════════════════════════════════════════════════════════════
    #  Called by lock_screen.py
    # ══════════════════════════════════════════════════════════════════════════

    def attempt_blink_auth(self, live_face: bool = True) -> bool:
        """
        Called every time a double-blink is detected.
        Returns True → unlock,  False → deny.
        """
        if self.is_locked_out():
            logging.warning("Blink auth attempt during lockout.")
            return False

        if not live_face:
            logging.warning("Liveness check failed — rejecting.")
            self._record_failure()
            return False

        # For double-blink mode we always grant if face is live & not locked out
        logging.info("Blink auth SUCCESS.")
        self._failed = 0
        return True

    def verify_pin(self, entered: str) -> bool:
        """Check entered PIN against stored PIN."""
        stored = self._data.get("pin", DEFAULT_PIN)
        if entered == stored:
            logging.info("PIN auth SUCCESS.")
            self._failed = 0
            return True
        logging.warning(f"PIN auth FAILED. Entered: {'*' * len(entered)}")
        self._record_failure()
        return False

    def attempts_left(self) -> int:
        return max(0, MAX_ATTEMPTS - self._failed)

    def is_locked_out(self) -> bool:
        return time.time() < self._lockout_until

    def lockout_remaining(self) -> int:
        return max(0, int(self._lockout_until - time.time()))

    # ══════════════════════════════════════════════════════════════════════════
    #  Called by main.py  (pattern-based auth)
    # ══════════════════════════════════════════════════════════════════════════

    def save_pattern(self, timestamps: list) -> str:
        pattern = self._encode(timestamps)
        if not pattern:
            raise ValueError("No blinks recorded.")
        hashed = hashlib.sha256(pattern.encode()).hexdigest()
        self._data["pattern"] = pattern
        self._data["hash"]    = hashed
        self._data["created"] = time.time()
        self._save()
        logging.info(f"Pattern enrolled: {pattern}")
        return pattern

    def verify(self, timestamps: list) -> bool:
        if not self._data or self.is_locked_out():
            return False
        candidate = self._encode(timestamps)
        stored    = self._data.get("pattern", "")
        match     = (candidate == stored)
        if match:
            self._failed = 0
            logging.info("Pattern auth SUCCESS.")
        else:
            logging.warning(f"Pattern auth FAILED. Got: {candidate!r} Expected: {stored!r}")
            self._record_failure()
        return match

    def has_pattern(self) -> bool:
        return bool(self._data.get("pattern"))

    def decode_pattern(self, timestamps: list) -> str:
        pattern = self._encode(timestamps)
        if not pattern:
            return "No pattern"
        groups = pattern.split("-")
        words  = {"1": "single", "2": "double"}.get
        return " → ".join(words(g, f"{g}x") for g in groups)

    # ══════════════════════════════════════════════════════════════════════════
    #  Internal helpers
    # ══════════════════════════════════════════════════════════════════════════

    def _record_failure(self):
        self._failed += 1
        if self._failed >= MAX_ATTEMPTS:
            self._lockout_until = time.time() + LOCKOUT_SECONDS
            logging.warning(f"LOCKED OUT for {LOCKOUT_SECONDS}s after {self._failed} failures.")

    def _encode(self, timestamps: list) -> str:
        if not timestamps:
            return ""
        groups, current = [], [timestamps[0]]
        for ts in timestamps[1:]:
            if ts - current[-1] < GROUP_WINDOW:
                current.append(ts)
            else:
                groups.append(len(current))
                current = [ts]
        groups.append(len(current))
        return "-".join(str(g) for g in groups)

    def _load(self) -> dict:
        if AUTH_FILE.exists():
            try:
                return json.loads(AUTH_FILE.read_text())
            except Exception:
                pass
        # Default: just store the PIN
        return {"pin": DEFAULT_PIN}

    def _save(self):
        AUTH_FILE.write_text(json.dumps(self._data, indent=2))
        AUTH_FILE.chmod(0o600)
