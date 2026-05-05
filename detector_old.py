"""
detector.py — Core Eye Blink Detection Engine
Uses MediaPipe Face Mesh + EAR (Eye Aspect Ratio) algorithm
"""

import cv2
import mediapipe as mp
import numpy as np
import time
from collections import deque

# ─── MediaPipe Face Mesh landmark indices for each eye ───────────────────────
LEFT_EYE_IDX  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_IDX = [33,  160, 158, 133, 153, 144]

# ─── Tunable constants ────────────────────────────────────────────────────────
EAR_THRESHOLD    = 0.22   # EAR below this → eye is closed
EAR_CONSEC_FRAMES = 2     # min consecutive closed frames to register a blink
FACE_CONF        = 0.70   # face detection confidence
TRACK_CONF       = 0.70   # face tracking confidence


class BlinkDetector:
    """
    Detects eye blinks in real-time using MediaPipe Face Mesh.

    EAR (Eye Aspect Ratio) Formula:
        EAR = (‖p2−p6‖ + ‖p3−p5‖) / (2 × ‖p1−p4‖)
    When EAR drops below threshold for ≥ CONSEC frames → blink confirmed.
    """

    def __init__(self, max_blink_history: int = 30):
        self.mp_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=FACE_CONF,
            min_tracking_confidence=TRACK_CONF,
        )
        self.blink_count      = 0
        self.closed_frames    = 0
        self.blink_timestamps = deque(maxlen=max_blink_history)
        self.face_detected    = False
        self.last_ear         = 1.0

    # ── Public API ────────────────────────────────────────────────────────────

    def process_frame(self, frame: np.ndarray):
        """
        Analyse one BGR camera frame.
        Returns: (blink_detected: bool, ear: float, annotated_frame: ndarray)
        """
        h, w = frame.shape[:2]
        rgb  = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self.face_mesh.process(rgb)
        rgb.flags.writeable = True

        blink_detected   = False
        ear              = 1.0
        self.face_detected = False

        if results.multi_face_landmarks:
            self.face_detected = True
            landmarks = results.multi_face_landmarks[0].landmark

            left_ear  = self._ear(landmarks, LEFT_EYE_IDX,  w, h)
            right_ear = self._ear(landmarks, RIGHT_EYE_IDX, w, h)
            ear = (left_ear + right_ear) / 2.0
            self.last_ear = ear

            if ear < EAR_THRESHOLD:
                self.closed_frames += 1
            else:
                if self.closed_frames >= EAR_CONSEC_FRAMES:
                    blink_detected = True
                    self.blink_count += 1
                    self.blink_timestamps.append(time.time())
                self.closed_frames = 0

            self._draw_landmarks(frame, landmarks, w, h)

        return blink_detected, ear, frame

    def get_timestamps(self) -> list:
        return list(self.blink_timestamps)

    def reset(self):
        self.blink_count      = 0
        self.closed_frames    = 0
        self.blink_timestamps.clear()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _ear(self, landmarks, eye_idx: list, w: int, h: int) -> float:
        pts = [(landmarks[i].x * w, landmarks[i].y * h) for i in eye_idx]
        A = np.linalg.norm(np.array(pts[1]) - np.array(pts[5]))
        B = np.linalg.norm(np.array(pts[2]) - np.array(pts[4]))
        C = np.linalg.norm(np.array(pts[0]) - np.array(pts[3]))
        return (A + B) / (2.0 * C + 1e-6)

    def _draw_landmarks(self, frame, landmarks, w, h):
        color = (0, 255, 100)
        for idx in LEFT_EYE_IDX + RIGHT_EYE_IDX:
            cx = int(landmarks[idx].x * w)
            cy = int(landmarks[idx].y * h)
            cv2.circle(frame, (cx, cy), 2, color, -1)
