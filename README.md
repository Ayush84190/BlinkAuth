# BlinkAuth — Eye Blink Screen Authentication System
### Final Year Project | Computer Vision & Human-Computer Interaction

---

## Overview

BlinkAuth is a non-contact screen authentication system that uses real-time
eye-blink detection as the unlock mechanism. A user positions their face in
front of the webcam and performs a deliberate **double blink** — two blinks
within 2 seconds — to dismiss a full-screen lock overlay.

No keyboard, no mouse, no PIN required during normal operation.

---

## How It Works (Technical Summary)

```
Camera frame (30 fps)
        │
        ▼
MediaPipe Face Mesh        ← 468 3D facial landmarks at ~40 fps
        │
        ▼
Eye Aspect Ratio (EAR)     ← EAR = (A+B) / 2C  (6 landmarks per eye)
        │                     EAR ≈ 0.3 → open eye
        │                     EAR < 0.21 → closed eye
        ▼
Blink State Machine        ← 2+ consecutive closed frames = 1 blink
        │                     2 blinks within 2 seconds = double blink
        ▼
Auth Manager               ← Liveness check + attempt counter
        │
        ▼
Lock Screen dismissed      ← tkinter fullscreen overlay removed
```

### EAR Formula

Given 6 landmarks around one eye (p1 = outer corner, p4 = inner corner,
p2/p6 and p3/p5 = upper/lower lid pairs):

```
          ||p2-p6|| + ||p3-p5||
EAR  =  ───────────────────────
               2 · ||p1-p4||
```

This ratio is close to 0.3 when the eye is open and drops sharply below 0.2
during a blink, making it highly sensitive and robust to head rotation.

---

## Project Structure

```
blink_auth/
├── main.py             Entry point — setup GUI, demo mode, lock command
├── blink_detector.py   Core detection: MediaPipe + EAR + double-blink logic
├── auth_manager.py     Auth state: attempt counting, lockout, PIN fallback
├── lock_screen.py      Full-screen lock overlay (tkinter)
├── requirements.txt    Python dependencies
└── auth_log.json       Auto-generated auth event log
```

---

## Installation

### Prerequisites
- Python 3.10 or higher
- A working webcam

### Steps

```bash
# 1. Clone or copy the project folder
cd blink_auth

# 2. Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate.bat       # Windows

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Usage

### First-time setup
```bash
python main.py setup
```
Opens a settings GUI where you can:
- Set a PIN fallback (stored as SHA-256 hash — never in plaintext)
- Test the blink detection live
- View the auth event log

### Lock screen
```bash
python main.py lock
```
Displays the full-screen overlay immediately. Double-blink to unlock.

### Demo / calibration mode
```bash
python main.py demo
```
Opens a live camera window showing EAR values and blink counts.
Useful for testing in your specific lighting environment.

---

## Extra Features

| Feature | Description |
|---|---|
| Anti-spoofing | EAR variance check — printed photos have near-zero EAR variance |
| Lockout guard | 3 failed attempts triggers a 30-second lockout |
| PIN fallback | Press Ctrl+P during lock screen to enter a PIN instead |
| Event logging | Every auth event written to `auth_log.json` |
| Liveness detection | EAR time-series must show natural fluctuation |
| No OS changes | Uses a tkinter overlay — does NOT modify OS settings |

---

## Security Considerations

1. **Not a replacement for OS authentication** — this is a custom overlay lock,
   not a Windows Hello / PAM module. The OS session remains active underneath.

2. **Environment sensitivity** — performance degrades in low light.
   Use in well-lit environments for reliable detection.

3. **Anti-spoofing is limited** — EAR variance is a basic liveness check.
   A video replay attack could bypass it. For higher security, add IR depth
   sensing (like Windows Hello hardware).

4. **PIN hash storage** — PINs are stored as SHA-256 hashes in `auth_log.json`.
   Do not share this file.

5. **Medical note** — Blink rates and EAR values vary across individuals.
   If you have a condition affecting blinking (dry eyes, blepharospasm, etc.),
   you may need to adjust `EAR_CLOSE_THRESHOLD` in `blink_detector.py`.

---

## Possible Extensions (for project marks)

- **IR camera support** — near-infrared cameras work in complete darkness
- **3D depth liveness** — use Intel RealSense for spoofing resistance
- **Custom blink patterns** — e.g., left-right-left as a personalised key
- **Gaze direction** — require looking left then right to prevent photo attack
- **Windows Hello integration** — hook into Windows Biometric Framework via WHCP
- **Raspberry Pi deployment** — run on a Pi with a Pi Camera Module
- **Multi-user support** — store per-user EAR baselines for accuracy

---

## Dependencies

| Library | Purpose |
|---|---|
| `opencv-python` | Camera capture and image processing |
| `mediapipe` | Real-time face mesh (468 landmarks) |
| `numpy` | EAR vector math |
| `Pillow` | Converting CV2 frames for tkinter display |

All dependencies are MIT or Apache 2.0 licensed.

---

## References

- Soukupová & Čech (2016) — *Real-Time Eye Blink Detection using Facial Landmarks*
  (original paper introducing the EAR formula)
- MediaPipe Face Mesh — https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker
- OpenCV documentation — https://docs.opencv.org

---

*BlinkAuth v1.0 — Final Year Project*
