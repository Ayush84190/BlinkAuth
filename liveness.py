"""
liveness.py - Anti-Spoofing Detection
"""

import numpy as np
import time
from collections import deque

class LivenessChecker:
    WINDOW = 3.0
    MIN_EAR_STD = 0.003
    MIN_FACE_FRAMES = 20
    
    def __init__(self):
        self._ear_history = deque()
        self._face_sizes = deque()
    
    def update(self, ear: float, face_width_px: float):
        now = time.time()
        self._ear_history.append((now, ear))
        self._face_sizes.append((now, face_width_px))
        self._prune(now)
    
    def is_live(self):
        if len(self._ear_history) < self.MIN_FACE_FRAMES:
            return True, "Insufficient data"
        
        ears = [e for _, e in self._ear_history]
        ear_std = float(np.std(ears))
        
        if ear_std < self.MIN_EAR_STD:
            return False, f"EAR std {ear_std:.5f} too low"
        
        widths = [w for _, w in self._face_sizes]
        width_std = float(np.std(widths))
        if width_std > 40:
            return False, f"Face size unstable"
        
        return True, "Liveness OK"
    
    def reset(self):
        self._ear_history.clear()
        self._face_sizes.clear()
    
    def _prune(self, now: float):
        cutoff = now - self.WINDOW
        while self._ear_history and self._ear_history[0][0] < cutoff:
            self._ear_history.popleft()
        while self._face_sizes and self._face_sizes[0][0] < cutoff:
            self._face_sizes.popleft()