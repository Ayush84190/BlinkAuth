"""
blink_detector.py - Eye Blink Detection using MediaPipe
"""

import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
import time
import urllib.request
import os

LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_landmarker.task")
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"

def _download_model():
    if not os.path.exists(MODEL_PATH):
        print("[BlinkAuth] Downloading face landmarker model (~30MB)...")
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
    def __init__(self, ear_threshold=0.21, consecutive_frames=2):
        _download_model()
        self.ear_threshold = ear_threshold
        self.consecutive_frames = consecutive_frames
        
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
        self._landmarker = mp_vision.FaceLandmarker.create_from_options(options)
        
        self.blink_counter = 0
        self.total_blinks = 0
        self.last_blink_time = 0.0
        self.double_blink_timeout = 0.5
        self.ear_history = []
        self.live_face = True
        self.face_detected = False
        self.ear = 0.0
        self._timestamps = []
    
    @property
    def blink_count(self):
        return self.total_blinks
    
    def process_frame(self, frame):
        blink_detected = False
        self.ear = 0.0
        self.face_detected = False
        
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect(mp_img)
        
        if result.face_landmarks:
            self.face_detected = True
            lm = result.face_landmarks[0]
            
            l_e = _ear(lm, LEFT_EYE, w, h)
            r_e = _ear(lm, RIGHT_EYE, w, h)
            self.ear = (l_e + r_e) / 2.0
            
            self.ear_history.append(self.ear)
            if len(self.ear_history) > 30:
                self.ear_history.pop(0)
            
            if self.ear < self.ear_threshold:
                self.blink_counter += 1
            else:
                if self.blink_counter >= self.consecutive_frames:
                    blink_detected = True
                    self.total_blinks += 1
                    self._timestamps.append(time.time())
                    self.last_blink_time = self._timestamps[-1]
                self.blink_counter = 0
            
            if len(self.ear_history) > 10:
                self.live_face = np.var(self.ear_history) > 0.0005
            else:
                self.live_face = True
        else:
            self.face_detected = False
            self.blink_counter = 0
        
        return blink_detected, float(self.ear), bool(self.face_detected)
    
    def check_double_blink(self, blink_detected):
        if not blink_detected:
            return False
        current_time = time.time()
        time_since_last = current_time - self.last_blink_time
        if 0.05 < time_since_last < self.double_blink_timeout:
            return True
        return False
    
    def is_live_face(self):
        return self.live_face
    
    def get_timestamps(self):
        return self._timestamps
    
    def reset(self):
        self._timestamps = []
        self.total_blinks = 0
        self.blink_counter = 0
        self.last_blink_time = 0.0
    
    def release(self):
        self._landmarker.close()