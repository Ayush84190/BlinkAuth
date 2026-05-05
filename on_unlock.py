"""
on_unlock.py - Runs BlinkAuth when Windows unlocks
"""

import subprocess
import sys
from pathlib import Path

script_path = Path(__file__).parent / "main.py"
python_exe = sys.executable

subprocess.Popen(
    [python_exe, str(script_path), "--lock"],
    creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
)
