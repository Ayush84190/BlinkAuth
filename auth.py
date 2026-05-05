"""
auth.py - Blink Pattern Authentication Manager
"""

import json
import hashlib
import time
from pathlib import Path

CONFIG_DIR = Path.home() / ".eye_auth"
PATTERN_FILE = CONFIG_DIR / "pattern.json"
MAX_ATTEMPTS = 3
AUTH_TIMEOUT = 15.0

class AuthManager:
    def __init__(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._pattern = None
        self._failed_attempts = 0
        self._lockout_until = 0
        self._load()
    
    def _load(self):
        if PATTERN_FILE.exists():
            try:
                data = json.loads(PATTERN_FILE.read_text())
                self._pattern = data.get("pattern")
                self._failed_attempts = data.get("failed_attempts", 0)
                self._lockout_until = data.get("lockout_until", 0)
            except:
                pass
    
    def _save(self):
        data = {
            "pattern": self._pattern,
            "failed_attempts": self._failed_attempts,
            "lockout_until": self._lockout_until,
        }
        PATTERN_FILE.write_text(json.dumps(data, indent=2))
    
    def has_pattern(self):
        return self._pattern is not None
    
    def save_pattern(self, timestamps):
        intervals = []
        for i in range(1, len(timestamps)):
            intervals.append(timestamps[i] - timestamps[i-1])
        pattern = []
        for interval in intervals:
            if interval < 0.3:
                pattern.append(1)
            elif interval < 0.7:
                pattern.append(2)
            else:
                pattern.append(3)
        self._pattern = "-".join(map(str, pattern))
        self._failed_attempts = 0
        self._save()
        return self._pattern
    
    def decode_pattern(self, timestamps):
        intervals = []
        for i in range(1, len(timestamps)):
            intervals.append(timestamps[i] - timestamps[i-1])
        desc = []
        for interval in intervals:
            if interval < 0.3:
                desc.append("fast blink")
            elif interval < 0.7:
                desc.append("normal blink")
            else:
                desc.append("slow blink")
        return " → ".join(desc)
    
    def verify(self, timestamps):
        if self.is_locked_out():
            return False
        if not self._pattern:
            return False
        intervals = []
        for i in range(1, len(timestamps)):
            intervals.append(timestamps[i] - timestamps[i-1])
        pattern = []
        for interval in intervals:
            if interval < 0.3:
                pattern.append(1)
            elif interval < 0.7:
                pattern.append(2)
            else:
                pattern.append(3)
        pattern_str = "-".join(map(str, pattern))
        if pattern_str == self._pattern:
            self._failed_attempts = 0
            self._save()
            return True
        else:
            self._failed_attempts += 1
            if self._failed_attempts >= MAX_ATTEMPTS:
                self._lockout_until = time.time() + 60
            self._save()
            return False
    
    def is_locked_out(self):
        return self._lockout_until > time.time()
    
    def lockout_remaining(self):
        if self._lockout_until > time.time():
            return int(self._lockout_until - time.time())
        return 0
    
    def attempts_left(self):
        return max(0, MAX_ATTEMPTS - self._failed_attempts)
    
    def reset(self):
        self._pattern = None
        self._failed_attempts = 0
        self._lockout_until = 0
        self._save()