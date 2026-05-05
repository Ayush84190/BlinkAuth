"""
blink_detector.py
-----------------
Compatible with mediapipe 0.10.30+ and Python 3.12+
Uses FaceLandmarker (new Tasks API) with EAR blink detection.
"""

import cv2
import numpy as np
import time
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
import urllib.request
import os

LEFT_EYE  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33,  160, 158, 133, 153, 144]

EAR_CLOSE_THRESHOLD = 0.21
CONSEC_FRAMES_MIN   = 2
CONSEC_FRAMES_MAX   = 30
DOUBLE_BLINK_WINDOW = 2.0

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_landmarker.task")
MODEL_URL  = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"


def _download_model():
    if not os.path.exists(MODEL_PATH):
        print("[BlinkAuth] Downloading face landmarker model (~30MB), please wait...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        print("[BlinkAuth] Model ready.")


def _ear(landmarks, indices, w, h):
    pts = [(landmarks[i].x * w, landmarks[i].y * h) for i in indices]
    p1, p2, p3, p4, p5, p6 = [np.array(p) for p in pts]
    A = np.linalg.norm(p2 - p6)
    B = np.linalg.norm(p3 - p5)
    C = np.linalg.norm(p1 - p4)
    return (A + B) / (2.0 * C + 1e-6)


class BlinkDetector:

    def __init__(self):
        _download_model()
        base_options = mp_python.BaseOptions(model_asset_path=MODEL_PATH)
        options = mp_vision.FaceLandmarkerOptions(
            base_options=base_options,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._detector      = mp_vision.FaceLandmarker.create_from_options(options)
        self._closed_frames = 0
        self._blink_times   = []
        self._ear_history   = []

    def process_frame(self, frame):
        h, w  = frame.shape[:2]
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._detector.detect(mp_img)

        if not result.face_landmarks:
            self._closed_frames = 0
            return False, 1.0, False

        lm  = result.face_landmarks[0]
        l_e = _ear(lm, LEFT_EYE,  w, h)
        r_e = _ear(lm, RIGHT_EYE, w, h)
        avg = (l_e + r_e) / 2.0

        self._ear_history.append(avg)
        if len(self._ear_history) > 90:
            self._ear_history.pop(0)

        blink_detected = False
        if avg < EAR_CLOSE_THRESHOLD:
            self._closed_frames += 1
        else:
            if CONSEC_FRAMES_MIN <= self._closed_frames <= CONSEC_FRAMES_MAX:
                blink_detected = True
            self._closed_frames = 0

        return blink_detected, avg, True

    def check_double_blink(self, blink_detected):
        if not blink_detected:
            return False
        now = time.time()
        self._blink_times.append(now)
        self._blink_times = [t for t in self._blink_times if now - t <= DOUBLE_BLINK_WINDOW]
        if len(self._blink_times) >= 2:
            self._blink_times.clear()
            return True
        return False

    def is_live_face(self):
        if len(self._ear_history) < 30:
            return True
        return np.var(self._ear_history) > 0.0003

    def draw_debug(self, frame, ear, face_found, blink_count):
        h, w = frame.shape[:2]
        bar_w = int(ear * 400)
        cv2.rectangle(frame, (10, h - 30), (10 + bar_w, h - 14), (80, 200, 140), -1)
        cv2.putText(frame, f"EAR: {ear:.3f}", (10, h - 35), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, f"Blinks: {blink_count}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180, 230, 180), 1)
        status = "FACE OK" if face_found else "NO FACE"
        colour = (80, 220, 100) if face_found else (80, 80, 220)
        cv2.putText(frame, status, (w - 100, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, 1)
        return frame

    def release(self):
        self._detector.close()