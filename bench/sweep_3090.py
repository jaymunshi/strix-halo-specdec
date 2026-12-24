"""3090 sweep: Qwen4-35B-A3B Q4_K_M on CUDA (RTX 3090, desktop), no drafter vs MTP head.
Reuses p2_sweep's server/request/summary code; only paths, configs and the desktop power check change.
Resumable (skips configs with a result file); stops on a STOP file.
Usage: python sweep_3090.py <root with prompts.json>
"""
import ctypes
import json
import os
import sys
import time

import p2_sweep as sw

LLAMA_DIR = r"C:\llm\llama.cpp"
M = r"C:\llm\models\Qwen4-35B-A3B"
TARGET = os.path.join(M, "Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf")
REST = 30  # desktop with a tower cooler: short rests are enough
THREADS1 = ["--threads", "1", "--threads-batch", "1", "--threads-draft", "1", "--threads-batch-draft", "1",
            "--threads-http", "1"]


def mtp(head, n):
    return ["-md", os.path.join(M, f"mtp-Qwen4-35B-A3B-{head}.gguf"), "--spec-type", "draft-mtp",
            "--spec-draft-n-max", str(n), "--spec-draft-p-min", "0"]


def configs(full):
    yield "base", []
    for n in (range(1, 7) if full else (2, 3, 4)):
        yield f"mtp_q8_n{n}", mtp("Q8_0", n)
    if full:
        yield "mtp_q4_n3", mtp("Q4_0", 3)
        # the Z13's threads=1 win (~9%) was a laptop finding: check it here with default thread pools
        yield "mtp_q8_n3_threads_default", mtp("Q8_0", 3) + ["THREADS_DEFAULT"]
    yield "base_end", []


def main():
    # sweep_3090.py ROOT [LLAMA_DIR PREFIX [short]]: one build's configs, result files named PREFIX_config
    root = sys.argv[1]
    global LLAMA_DIR
    if len(sys.argv) > 3:
        LLAMA_DIR = sys.argv[2]
    prefix = sys.argv[3] + "_" if len(sys.argv) > 3 else ""
    full = not (len(sys.argv) > 4 and sys.argv[4] == "short")
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    os.makedirs(os.path.join(root, "results"), exist_ok=True)
    os.makedirs(os.path.join(root, "logs"), exist_ok=True)
    sw.LLAMA = os.path.join(LLAMA_DIR, "llama-server.exe")
    sw.on_ac = lambda: True  # desktop: no battery
    sw.COMMON[sw.COMMON.index("-m") + 1] = TARGET
    common_threads1 = list(sw.COMMON)
    common_no_threads = [a for i, a in enumerate(sw.COMMON)
                         if a not in THREADS1[0::2] and (i == 0 or sw.COMMON[i - 1] not in THREADS1[0::2])]
    prompts = json.load(open(os.path.join(root, "prompts.json"), encoding="utf-8"))
    first = True
    for name, extra in configs(full):
        name = prefix + name
        out = os.path.join(root, "results", f"{name}.json")
        if os.path.exists(out):
            continue
        if os.path.exists(os.path.join(root, "STOP")):
            print("STOP file: stopped", flush=True)
            return 1
        if not first:
            time.sleep(REST)
        first = False
        if "THREADS_DEFAULT" in extra:
            extra = [a for a in extra if a != "THREADS_DEFAULT"]
            sw.COMMON[:] = common_no_threads
        else:
            sw.COMMON[:] = common_threads1
        print(f"{time.strftime('%F %T')} start {name}", flush=True)
        res = sw.run_config(name, extra, prompts, root)
        res["summary"] = sw.summary(res)
        with open(out + ".tmp", "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
        os.replace(out + ".tmp", out)
        print(f"{time.strftime('%F %T')} done {name}: {res['summary']}", flush=True)
    print(f"{time.strftime('%F %T')} sweep over", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
