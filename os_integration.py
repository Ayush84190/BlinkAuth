"""
os_integration.py — Screen Lock / Unlock Integration
Supports Windows, Linux (GNOME / KDE / generic), and macOS.
"""
from pathlib import Path
import platform
import subprocess
import sys
import logging

OS = platform.system()


def lock_screen():
    """Lock the OS screen."""
    try:
        if OS == "Windows":
            import ctypes
            ctypes.windll.user32.LockWorkStation()

        elif OS == "Linux":
            desktop = _get_linux_desktop()
            if "gnome" in desktop:
                subprocess.run(["gnome-screensaver-command", "--lock"], check=False)
            elif "kde" in desktop:
                subprocess.run(["qdbus", "org.freedesktop.ScreenSaver",
                                "/ScreenSaver", "Lock"], check=False)
            else:
                subprocess.run(["loginctl", "lock-session"], check=False)

        elif OS == "Darwin":
            subprocess.run([
                "osascript", "-e",
                'tell application "System Events" to keystroke "q" '
                'using {command down, control down}'
            ], check=False)

        logging.info("Screen locked.")
    except Exception as e:
        logging.error(f"lock_screen failed: {e}")


def unlock_screen():
    """
    Signal the OS to dismiss the lock screen after successful auth.
    Note: on Windows a full credential-provider integration is needed for
    a production deployment; this sends a synthetic keypress for demo use.
    """
    try:
        if OS == "Windows":
            import ctypes
            # Simulate ENTER to dismiss lock UI (works when password field is active)
            ctypes.windll.user32.keybd_event(0x0D, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0x0D, 0, 0x0002, 0)

        elif OS == "Linux":
            desktop = _get_linux_desktop()
            if "gnome" in desktop:
                subprocess.run(["gnome-screensaver-command", "--deactivate"], check=False)
            elif "kde" in desktop:
                subprocess.run(["qdbus", "org.kde.screensaver",
                                "/ScreenSaver", "SetActive", "false"], check=False)
            else:
                subprocess.run(["loginctl", "unlock-session"], check=False)

        elif OS == "Darwin":
            subprocess.run([
                "osascript", "-e",
                'tell application "System Events" to key code 53'
            ], check=False)

        logging.info("Screen unlock signal sent.")
    except Exception as e:
        logging.error(f"unlock_screen failed: {e}")


def show_notification(title: str, message: str):
    """Show a desktop notification."""
    try:
        if OS == "Windows":
            # Requires win10toast: pip install win10toast
            try:
                from win10toast import ToastNotifier
                ToastNotifier().show_toast(title, message, duration=3, threaded=True)
            except ImportError:
                pass

        elif OS == "Linux":
            subprocess.run(["notify-send", title, message], check=False)

        elif OS == "Darwin":
            subprocess.run([
                "osascript", "-e",
                f'display notification "{message}" with title "{title}"'
            ], check=False)
    except Exception:
        pass


def startup_register():
    """
    Register eye_auth to launch at system startup (optional helper).
    Call once during setup to add to startup sequence.
    """
    script_path = sys.argv[0]

    if OS == "Windows":
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE
        )
        winreg.SetValueEx(key, "EyeAuth", 0, winreg.REG_SZ,
                          f'pythonw "{script_path}" --auth')
        winreg.CloseKey(key)

    elif OS == "Linux":
        autostart_dir = Path.home() / ".config" / "autostart"
        autostart_dir.mkdir(parents=True, exist_ok=True)
        desktop_entry = autostart_dir / "eye_auth.desktop"
        desktop_entry.write_text(
            f"[Desktop Entry]\nType=Application\nName=EyeAuth\n"
            f"Exec=python3 {script_path} --auth\nHidden=false\n"
            f"NoDisplay=false\nX-GNOME-Autostart-enabled=true\n"
        )

    elif OS == "Darwin":
        plist = Path.home() / "Library" / "LaunchAgents" / "com.eyeauth.plist"
        plist.write_text(
            f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.eyeauth</string>
  <key>ProgramArguments</key>
  <array><string>python3</string><string>{script_path}</string>
  <string>--auth</string></array>
  <key>RunAtLoad</key><true/>
</dict>
</plist>"""
        )


def _get_linux_desktop() -> str:
    import os
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    session  = os.environ.get("DESKTOP_SESSION", "").lower()
    return desktop + session


# Allow running standalone for testing
if __name__ == "__main__":
    print(f"OS detected: {OS}")
    print("Sending lock signal in 3 s…")
    import time; time.sleep(3)
    lock_screen()
