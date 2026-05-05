"""
session_watcher.py — BlinkAuth Session Watcher (Windows-fixed)
===============================================================
Watches for screen lock events and launches main.py --auth automatically.
System-tray icon shows status. Runs in background.

Fix applied
-----------
  Win32 message windows MUST be created on the thread that runs
  the message pump (PeekMessage / DispatchMessage).  The old code
  created the HWND on a worker thread but pumped messages on a
  different one — causing "Could not create message window."

  Solution: one dedicated daemon thread owns both the HWND and the
  message loop. The tray icon is also created on that same thread.

Requirements
------------
    pip install pywin32 pillow pystray
    python pywin32_postinstall.py -install   (run once, as admin)
"""

import sys
import os
import time
import logging
import threading
import subprocess
from pathlib import Path

# ── Logging ──────────────────────────────────────────────────────────────────
LOG_FILE = Path.home() / ".eye_auth" / "watcher.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("watcher")

# ── Resolve paths ─────────────────────────────────────────────────────────────
PYTHON  = sys.executable
SCRIPT  = Path(__file__).parent / "main.py"

log.info("[BlinkAuth Session Watcher]")
log.info(f"  Python  : {PYTHON}")
log.info(f"  Script  : {SCRIPT}")

# ── Guard: Windows only ───────────────────────────────────────────────────────
if sys.platform != "win32":
    log.error("session_watcher.py is Windows-only. Use systemd/launchd on Linux/macOS.")
    sys.exit(1)

import ctypes
import ctypes.wintypes as wintypes

try:
    import win32api
    import win32con
    import win32gui
    import win32ts
    import winerror
except ImportError:
    log.error("pywin32 not found.  Run:  pip install pywin32")
    log.error("Then (as admin):  python pywin32_postinstall.py -install")
    sys.exit(1)

# ── Optional tray ─────────────────────────────────────────────────────────────
try:
    import pystray
    from PIL import Image, ImageDraw
    TRAY_AVAILABLE = True
    log.info("  Tray    : enabled")
except ImportError:
    TRAY_AVAILABLE = False
    log.warning("  Tray    : disabled (pip install pystray pillow to enable)")


# ═════════════════════════════════════════════════════════════════════════════
#  Win32 Session-Change Listener
# ═════════════════════════════════════════════════════════════════════════════

WM_WTSSESSION_CHANGE = 0x02B1
WTS_SESSION_LOCK     = 0x7
WTS_SESSION_UNLOCK   = 0x8
_WNDCLASS_NAME       = "BlinkAuthMsgWnd_v2"     # unique name avoids re-reg clash

_auth_proc = None          # subprocess handle
_hwnd      = None          # message-window handle (set by listener thread)
_stop_evt  = threading.Event()


def _launch_auth():
    """Spawn main.py --auth in a new console window."""
    global _auth_proc
    if _auth_proc and _auth_proc.poll() is None:
        log.info("Auth already running — skipping duplicate launch.")
        return
    log.info("Screen locked — launching BlinkAuth…")
    _auth_proc = subprocess.Popen(
        [PYTHON, str(SCRIPT), "--auth"],
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )


def _wnd_proc(hwnd, msg, wparam, lparam):
    """Win32 window procedure — runs on the listener thread."""
    if msg == WM_WTSSESSION_CHANGE:
        if wparam == WTS_SESSION_LOCK:
            log.info("Session LOCKED")
            threading.Thread(target=_launch_auth, daemon=True).start()
        elif wparam == WTS_SESSION_UNLOCK:
            log.info("Session UNLOCKED")
    elif msg == win32con.WM_DESTROY:
        win32gui.PostQuitMessage(0)
    return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)


def _listener_thread():
    """
    Dedicated thread that:
      1. Registers a window class
      2. Creates a hidden message-only window
      3. Subscribes to WTS session notifications
      4. Runs the Win32 message pump until _stop_evt is set
    """
    global _hwnd

    # ── 1. Register window class ──────────────────────────────────────────
    wc = win32gui.WNDCLASS()
    wc.hInstance     = win32api.GetModuleHandle(None)
    wc.lpszClassName = _WNDCLASS_NAME
    wc.lpfnWndProc   = _wnd_proc

    # Unregister stale class from a previous crash (ignore errors)
    try:
        win32gui.UnregisterClass(_WNDCLASS_NAME, wc.hInstance)
    except Exception:
        pass

    try:
        win32gui.RegisterClass(wc)
    except Exception as e:
        log.error(f"RegisterClass failed: {e}")
        return

    # ── 2. Create message-only window (HWND_MESSAGE parent) ──────────────
    HWND_MESSAGE = -3
    try:
        _hwnd = win32gui.CreateWindow(
            _WNDCLASS_NAME,        # class name
            "BlinkAuth Watcher",   # window title (invisible)
            0,                     # style: none
            0, 0, 0, 0,            # x, y, w, h (irrelevant — hidden)
            HWND_MESSAGE,          # message-only parent  ← key fix
            0,                     # no menu
            wc.hInstance,
            None,
        )
        log.info(f"Message window created (HWND=0x{_hwnd:08X})")
    except Exception as e:
        log.error(f"CreateWindow failed: {e}")
        log.error("Possible causes:")
        log.error("  • pywin32 post-install not run (python pywin32_postinstall.py -install)")
        log.error("  • Another instance already holds the window class")
        return

    # ── 3. Subscribe to WTS (session change) notifications ───────────────
    try:
        win32ts.WTSRegisterSessionNotification(_hwnd, win32ts.NOTIFY_FOR_THIS_SESSION)
        log.info("WTS session notifications registered.")
    except Exception as e:
        log.warning(f"WTSRegisterSessionNotification failed: {e} — using polling fallback")
        threading.Thread(target=_poll_fallback, daemon=True).start()

    # ── 4. Message pump ───────────────────────────────────────────────────
    log.info("Message pump running…  (Ctrl+C or tray → Quit to stop)")
    while not _stop_evt.is_set():
        try:
            win32gui.PumpWaitingMessages()
        except Exception as e:
            log.error(f"Message pump error: {e}")
            break
        time.sleep(0.05)

    # ── Cleanup ───────────────────────────────────────────────────────────
    try:
        win32ts.WTSUnRegisterSessionNotification(_hwnd)
    except Exception:
        pass
    try:
        win32gui.DestroyWindow(_hwnd)
        win32gui.UnregisterClass(_WNDCLASS_NAME, wc.hInstance)
    except Exception:
        pass
    log.info("Listener thread exited.")


def _poll_fallback():
    """
    Fallback if WTS registration fails: poll the workstation lock state
    every second using OpenInputDesktop.
    """
    log.info("Polling fallback active (checks every 1 s).")
    was_locked = False
    while not _stop_evt.is_set():
        try:
            hDesk = ctypes.windll.user32.OpenInputDesktop(0, False, 0x0100)
            locked = (hDesk == 0)
            if hDesk:
                ctypes.windll.user32.CloseDesktop(hDesk)
        except Exception:
            locked = False

        if locked and not was_locked:
            log.info("[Poll] Screen locked — launching auth")
            threading.Thread(target=_launch_auth, daemon=True).start()
        was_locked = locked
        time.sleep(1)


# ═════════════════════════════════════════════════════════════════════════════
#  System Tray
# ═════════════════════════════════════════════════════════════════════════════

def _make_tray_icon() -> "Image.Image":
    """Draw a simple eye icon for the tray."""
    img  = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Eye outline
    draw.ellipse([4, 20, 60, 44], fill=(30, 200, 120), outline=(255, 255, 255), width=2)
    # Pupil
    draw.ellipse([24, 26, 40, 38], fill=(10, 10, 10))
    # Highlight
    draw.ellipse([30, 28, 35, 32], fill=(255, 255, 255))
    return img


def _run_tray():
    if not TRAY_AVAILABLE:
        return

    def on_quit(icon, _):
        log.info("Quit requested from tray.")
        _stop_evt.set()
        icon.stop()

    def on_test(icon, _):
        log.info("Manual auth test triggered from tray.")
        threading.Thread(target=_launch_auth, daemon=True).start()

    icon = pystray.Icon(
        "BlinkAuth",
        _make_tray_icon(),
        "BlinkAuth Watcher",
        menu=pystray.Menu(
            pystray.MenuItem("Test Auth Now", on_test),
            pystray.MenuItem("Quit",          on_quit),
        ),
    )
    icon.run()          # blocks until icon.stop()
    _stop_evt.set()     # ensure listener exits too


# ═════════════════════════════════════════════════════════════════════════════
#  Entry Point
# ═════════════════════════════════════════════════════════════════════════════

def main():
    # Start the Win32 listener on its own thread
    t = threading.Thread(target=_listener_thread, name="ListenerThread", daemon=True)
    t.start()

    # Give the listener a moment to initialise before tray starts
    time.sleep(0.8)

    if TRAY_AVAILABLE:
        log.info("Starting system tray (right-click for options)…")
        _run_tray()        # blocks on main thread (required by pystray on Windows)
    else:
        log.info("Running without tray. Press Ctrl+C to stop.")
        try:
            while not _stop_evt.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            log.info("KeyboardInterrupt — shutting down.")
            _stop_evt.set()

    t.join(timeout=3)
    log.info("Watcher stopped.")


if __name__ == "__main__":
    main()