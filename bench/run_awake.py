"""Run one command as a child process while holding the system awake (ASUS idle sleep on the Z13).

Usage: python run_awake.py <log file> -- <command> [args...]
Exit code is the child's.
"""
import ctypes
import subprocess
import sys

ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def main():
    if len(sys.argv) < 4 or sys.argv[2] != "--":
        raise SystemExit(__doc__)
    log, cmd = sys.argv[1], sys.argv[3:]
    if not ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
        raise SystemExit("SetThreadExecutionState failed")
    with open(log, "w", encoding="utf-8") as out:
        rc = subprocess.run(cmd, stdout=out, stderr=subprocess.STDOUT, check=False).returncode
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
