import ctypes
import ctypes.wintypes as wt
import subprocess
import winreg
import os
import sys
import time
from pathlib import Path

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WM_WTSSESSION_CHANGE = 0x02B1
WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8
NOTIFY_FOR_THIS_SESSION = 0

STARTUP_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "BlinkAuth"

def lock_workstation() -> bool:
    return bool(user32.LockWorkStation())

def is_screen_locked() -> bool:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return True
    length = user32.GetWindowTextLengthW(hwnd) + 1
    buf = ctypes.create_unicode_buffer(length)
    user32.GetWindowTextW(hwnd, buf, length)
    title = buf.value.lower()
    locked_titles = ("lockapp", "logonui", "windows default lock screen")
    return any(t in title for t in locked_titles)

def get_current_username() -> str:
    buf = ctypes.create_unicode_buffer(256)
    size = wt.DWORD(256)
    kernel32.GetUserNameW(buf, ctypes.byref(size))
    return buf.value

def add_to_startup(script_path: str = None) -> bool:
    if script_path is None:
        script_path = str(Path(__file__).parent / "main.py")
    python_exe = sys.executable
    cmd = f'"{python_exe}" "{script_path}" --lock'
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        winreg.CloseKey(key)
        return True
    except OSError:
        return False

def remove_from_startup() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False

def is_in_startup() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_READ)
        winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except FileNotFoundError:
        return False

def show_toast(title: str, message: str):
    ps_script = f'''
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    $template = [Windows.UI.Notifications.ToastTemplateType]::ToastText02
    $xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($template)
    $text = $xml.GetElementsByTagName('text')
    $text[0].AppendChild($xml.CreateTextNode('{title}')) | Out-Null
    $text[1].AppendChild($xml.CreateTextNode('{message}')) | Out-Null
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('BlinkAuth')
    $notifier.Show($toast)
    '''
    try:
        subprocess.run(["powershell", "-WindowStyle", "Hidden", "-NonInteractive", "-Command", ps_script], capture_output=True, timeout=5)
    except Exception:
        print(f"[BlinkAuth] {title}: {message}")

class SessionMonitor:
    def __init__(self, on_lock=None, on_unlock=None):
        self.on_lock = on_lock or (lambda: None)
        self.on_unlock = on_unlock or (lambda: None)
        self._hwnd = None
        self._running = False

    def start(self):
        import threading
        self._running = True
        threading.Thread(target=self._message_loop, daemon=True).start()

    def stop(self):
        self._running = False
        if self._hwnd:
            user32.PostMessageW(self._hwnd, 0x0012, 0, 0)

    def _message_loop(self):
        WNDPROC_TYPE = ctypes.WINFUNCTYPE(ctypes.c_long, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
        
        def wnd_proc(hwnd, msg, wparam, lparam):
            if msg == WM_WTSSESSION_CHANGE:
                if wparam == WTS_SESSION_LOCK:
                    self.on_lock()
                elif wparam == WTS_SESSION_UNLOCK:
                    self.on_unlock()
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
        
        wnd_proc_cb = WNDPROC_TYPE(wnd_proc)
        
        class WNDCLASS(ctypes.Structure):
            _fields_ = [
                ("style", wt.UINT),
                ("lpfnWndProc", WNDPROC_TYPE),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wt.HINSTANCE),
                ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE),
                ("hbrBackground", wt.HBRUSH),
                ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR),
            ]
        
        wc = WNDCLASS()
        wc.lpfnWndProc = wnd_proc_cb
        wc.hInstance = kernel32.GetModuleHandleW(None)
        wc.lpszClassName = "BlinkAuthSessionWatcher"
        
        user32.RegisterClassW(ctypes.byref(wc))
        hwnd = user32.CreateWindowExW(0, wc.lpszClassName, "BlinkAuth Watcher", 0, 0, 0, 0, 0, None, None, wc.hInstance, None)
        self._hwnd = hwnd
        
        wtsapi32 = ctypes.windll.LoadLibrary("Wtsapi32.dll")
        wtsapi32.WTSRegisterSessionNotification(hwnd, NOTIFY_FOR_THIS_SESSION)
        
        msg = wt.MSG()
        while self._running:
            if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            else:
                time.sleep(0.01)
        
        wtsapi32.WTSUnRegisterSessionNotification(hwnd)
        user32.DestroyWindow(hwnd)

if __name__ == "__main__":
    print(f"Current user: {get_current_username()}")
    print(f"Screen locked: {is_screen_locked()}")
    print(f"In startup: {is_in_startup()}")