"""Verify cost by batch width on the Z13: llama-bench prompt processing of N tokens at depth 512.

A batch of N tokens through the target is what one speculative verify round does with N-1 drafts.
Runs each Vulkan kernel switch (env var) as its own config, REST seconds apart, stop on battery/STOP.
Usage: python width_bench.py --root <dir> [--only NAME ...]
"""
import argparse
import json
import os
import subprocess
import time

import p2_sweep as sw
import paths

BENCH = paths.tool("llama.cpp-b13171", "llama-bench")
WIDTHS = ",".join(str(n) for n in range(1, 17))
REST = 180
CONFIGS = [
    ("default", {}),
    ("no_mmvq", {"GGML_VK_DISABLE_MMVQ": "1"}),
    ("force_mmvq", {"GGML_VK_FORCE_MMVQ": "1"}),
    ("no_narrow", {"GGML_VK_DISABLE_NARROW_MUL_MAT": "1"}),
    ("table", {"GGML_VK_P2_WIDE_ROWS": "0,0,0,0,1,1,2,2"}),  # needs --bench from the p2vk folder
]


def run(name, env_extra, root):
    env = dict(os.environ, **env_extra)
    cmd = [BENCH, "-m", sw.TARGET, "-ngl", "99", "-fa", "on", "-t", "1", "-d", "512",
           "-p", WIDTHS, "-n", "0", "-r", "3", "-o", "json"]
    out = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=3600, check=True,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    rows = json.loads(out.stdout)
    return {r["n_prompt"]: round(1000.0 * r["n_prompt"] / r["avg_ts"], 2) for r in rows}  # ms per batch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--model", help="target gguf (default: the 27B)")
    ap.add_argument("--bench", help="llama-bench.exe to use")
    a = ap.parse_args()
    global BENCH  # noqa: PLW0603  script-level setting from argv, set once
    if a.model:
        sw.TARGET = a.model
    if a.bench:
        BENCH = a.bench
    __import__('ctypes').windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # keep the system awake while this runs
    os.makedirs(a.root, exist_ok=True)
    first = True
    for name, env_extra in CONFIGS:
        if a.only and name not in a.only:
            continue
        path = os.path.join(a.root, f"width_{name}.json")
        if os.path.exists(path):
            continue
        if os.path.exists(os.path.join(a.root, "STOP")) or not sw.on_ac():
            print("STOP file or battery: stopped", flush=True)
            return 1
        if not first:
            time.sleep(REST)
        first = False
        ms = run(name, env_extra, a.root)
        with open(path + ".tmp", "w") as f:
            json.dump(ms, f)
        os.replace(path + ".tmp", path)
        print(f"{time.strftime('%F %T')} done {name}: {ms}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
