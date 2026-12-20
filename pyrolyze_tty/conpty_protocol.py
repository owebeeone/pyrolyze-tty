"""Wire format shared by toolkit adapters for the isolated Windows helper."""
import json
import sys
from pathlib import Path


def command_line(shell, size):
    helper = Path(__file__).with_name("_conpty.py")
    cols, rows = size
    return [sys.executable, "-I", "-u", str(helper), shell or "powershell", str(cols), str(rows)]


def message(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return (json.dumps(value) + "\n").encode("ascii")
