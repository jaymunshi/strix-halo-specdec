"""MoE sweep: Qwen4-35B-A3B, no drafter vs MTP head at n_max 1..7, 16 prompts, one config at a time.
Resumable (skips configs with a result file); stops on STOP file or battery. Holds the system awake.
Usage: python moe_sweep.py <root with prompts.json>
"""
import ctypes
import json
import os
import sys
import time

import p2_sweep as sw
import paths

M = paths.MOE_DIR
REST = 120


def configs():
    yield "moe_base", []
    mtp = ["-md", os.path.join(M, "mtp-Qwen4-35B-A3B-Q8_0.gguf"), "--spec-type", "draft-mtp", "--spec-draft-p-min", "0"]
    for n in range(1, 8):
        yield f"moe_mtp_n{n}", mtp + ["--spec-draft-n-max", str(n)]
    # p-min check (12-13 replay): same args with the stop rule; p-min given last overrides the 0 above
    yield "moe_mtp_n3_t1", mtp + ["--spec-draft-n-max", "3"]
    for x in ("0.9", "0.8"):
        yield f"moe_mtp_n7_pmin{x}", mtp + ["--spec-draft-n-max", "7", "--spec-draft-p-min", x]


def main():
    root = sys.argv[1]
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    sw.TARGET = paths.MOE_GGUF
    sw.COMMON[sw.COMMON.index("-m") + 1] = sw.TARGET
    prompts = json.load(open(os.path.join(root, "prompts.json"), encoding="utf-8"))
    first = True
    for name, extra in configs():
        out = os.path.join(root, "results", f"{name}.json")
        if os.path.exists(out):
            continue
        if os.path.exists(os.path.join(root, "STOP")) or not sw.on_ac():
            print("STOP file or battery: stopped", flush=True)
            return 1
        if not first:
            time.sleep(REST)
        first = False
        res = sw.run_config(name, extra, prompts, root)
        with open(out + ".tmp", "w", encoding="utf-8") as f:
            json.dump(res, f)
        os.replace(out + ".tmp", out)
        print(f"{time.strftime('%F %T')} done {name} {sw.summary(res)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
