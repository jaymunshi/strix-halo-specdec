"""Hold the system awake (not the display) while P2 benchmarks run.

Stops when the file STOP_AWAKE exists next to this script, or after MAX_HOURS.
"""
import ctypes
import os
import time

ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
MAX_HOURS = 6
stop = os.path.join(os.path.dirname(os.path.abspath(__file__)), "STOP_AWAKE")
end = time.time() + MAX_HOURS * 3600
if not ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
    raise SystemExit("SetThreadExecutionState failed")
print(time.strftime("%F %T"), "holding system awake", flush=True)
while time.time() < end and not os.path.exists(stop):
    time.sleep(30)
ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
print(time.strftime("%F %T"), "released", flush=True)
