"""
setup_windows.py — One-click setup & fix for BlinkAuth on Windows
Run this ONCE (as Administrator) to install all dependencies correctly.

    Right-click setup_windows.py → "Run as administrator"
    OR:
    python setup_windows.py
"""

import subprocess
import sys
import os
from pathlib import Path

PYTHON = sys.executable

def run(cmd, desc):
    print(f"\n  ▶  {desc}")
    print(f"     {' '.join(cmd)}")
    r = subprocess.run(cmd, capture_output=False)
    if r.returncode != 0:
        print(f"  ⚠  Warning: command exited with code {r.returncode}")
    else:
        print(f"  ✓  Done")
    return r.returncode == 0

print("=" * 55)
print("  BlinkAuth — Windows Setup")
print("=" * 55)

# 1. Core pip packages
packages = [
    "opencv-python",
    "mediapipe",
    "numpy",
    "pywin32",
    "pystray",
    "pillow",
]
run([PYTHON, "-m", "pip", "install", "--upgrade", "pip"], "Upgrading pip")
run([PYTHON, "-m", "pip", "install"] + packages, "Installing packages")

# 2. pywin32 post-install (CRITICAL — this is what fixes the message-window error)
print("\n  ▶  Running pywin32 post-install (fixes message window error)…")
postinstall = Path(PYTHON).parent / "Scripts" / "pywin32_postinstall.py"
if postinstall.exists():
    result = subprocess.run(
        [PYTHON, str(postinstall), "-install"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print("  ✓  pywin32 post-install complete")
    else:
        print("  ⚠  pywin32 post-install needs admin rights.")
        print("     Please right-click and 'Run as administrator', OR run:")
        print(f"     python \"{postinstall}\" -install")
else:
    # Newer pywin32 versions bundle this differently
    print("  ℹ  pywin32_postinstall.py not found at expected path.")
    print("     Trying alternative method…")
    run([PYTHON, "-c", "import win32api; print('win32api OK')"], "Verifying win32api")

# 3. Verify camera access
print("\n  ▶  Checking camera…")
try:
    import cv2
    cap = cv2.VideoCapture(0)
    if cap.isOpened():
        print("  ✓  Camera accessible (index 0)")
        cap.release()
    else:
        print("  ⚠  Camera not found at index 0.")
        print("     Try index 1:  cv2.VideoCapture(1)")
except Exception as e:
    print(f"  ✗  OpenCV error: {e}")

# 4. Verify mediapipe
print("\n  ▶  Checking mediapipe…")
try:
    import mediapipe as mp
    print(f"  ✓  mediapipe {mp.__version__}")
except Exception as e:
    print(f"  ✗  mediapipe error: {e}")

# 5. Verify win32
print("\n  ▶  Checking pywin32…")
try:
    import win32gui, win32api, win32ts
    print("  ✓  pywin32 imports OK")
except Exception as e:
    print(f"  ✗  pywin32 error: {e}")
    print("     Run as Administrator and re-run this script.")

# 6. Create config dir
config = Path.home() / ".eye_auth"
config.mkdir(parents=True, exist_ok=True)
print(f"\n  ✓  Config directory: {config}")

print("\n" + "=" * 55)
print("  Setup complete!  Next steps:")
print()
print("  1. Enroll your blink pattern:")
print("       python main.py --enroll")
print()
print("  2. Test authentication:")
print("       python main.py --auth")
print()
print("  3. Start the background watcher:")
print("       python session_watcher.py")
print()
print("  4. View auth audit log:")
print("       python main.py --audit")
print("=" * 55)
