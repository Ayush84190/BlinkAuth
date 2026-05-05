import sys
import os
import time
import ctypes
import subprocess
import logging
import threading
from pathlib import Path

try:
    import win32serviceutil
    import win32service
    import win32event
    import servicemanager
    PYWIN32_OK = True
except ImportError:
    PYWIN32_OK = False
    print("pywin32 not found. Run: pip install pywin32")

LOG_PATH = Path(os.environ.get("PROGRAMDATA", "C:/ProgramData")) / "BlinkAuth" / "service.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(LOG_PATH),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("BlinkAuthService")

if PYWIN32_OK:
    class BlinkAuthService(win32serviceutil.ServiceFramework):
        _svc_name_ = "BlinkAuthService"
        _svc_display_name_ = "BlinkAuth Eye Lock"
        _svc_description_ = "Eye blink screen lock authentication service"

        def __init__(self, args):
            win32serviceutil.ServiceFramework.__init__(self, args)
            self._stop_event = win32event.CreateEvent(None, 0, 0, None)
            self._running = True

        def SvcStop(self):
            self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
            win32event.SetEvent(self._stop_event)
            self._running = False

        def SvcDoRun(self):
            servicemanager.LogMsg(servicemanager.EVENTLOG_INFORMATION_TYPE, servicemanager.PYS_SERVICE_STARTED, (self._svc_name_, ""))
            self._main_loop()

        def _main_loop(self):
            script = str(Path(__file__).parent / "main.py")
            python = sys.executable
            last_launch = 0

            while self._running:
                rc = win32event.WaitForSingleObject(self._stop_event, 5000)
                if rc == win32event.WAIT_OBJECT_0:
                    break

                try:
                    now = time.time()
                    if now - last_launch > 10:
                        session_id = ctypes.windll.kernel32.WTSGetActiveConsoleSessionId()
                        if session_id != 0xFFFFFFFF:
                            cmd = f'"{python}" "{script}" --lock'
                            subprocess.Popen(cmd, shell=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
                            log.info(f"Lock screen launched (session {session_id})")
                            last_launch = now
                except Exception as e:
                    log.error(f"Loop error: {e}")

def install_service():
    if PYWIN32_OK:
        win32serviceutil.InstallService(
            pythonClassString=f"{Path(__file__).stem}.BlinkAuthService",
            serviceName="BlinkAuthService",
            displayName="BlinkAuth Eye Lock",
            description="Eye blink screen lock authentication service",
            startType=win32service.SERVICE_AUTO_START,
        )
        print("Service installed. Run: net start BlinkAuthService")

def remove_service():
    if PYWIN32_OK:
        win32serviceutil.RemoveService("BlinkAuthService")
        print("Service removed.")

def start_service():
    win32serviceutil.StartService("BlinkAuthService")
    print("Service started.")

def stop_service():
    win32serviceutil.StopService("BlinkAuthService")
    print("Service stopped.")

if __name__ == "__main__":
    if not PYWIN32_OK:
        sys.exit(1)
    if len(sys.argv) == 1:
        servicemanager.Initialize()
        servicemanager.PrepareToHostSingle(BlinkAuthService)
        servicemanager.StartServiceCtrlDispatcher()
    else:
        cmd = sys.argv[1].lower()
        if cmd == "install":
            install_service()
        elif cmd == "remove":
            remove_service()
        elif cmd == "start":
            start_service()
        elif cmd == "stop":
            stop_service()
        else:
            win32serviceutil.HandleCommandLine(BlinkAuthService)