"""A/B of llama.cpp PR #31156 (graph arenas per topology) against its base master 77026f6, on the Z13.

Qwen4-35B-A3B + MTP head, 16 SPEED-Bench prompts, 512 tokens, temperature 0, all thread pools at 1.
Order: base n3, pr n3, base pmin0.9, pr pmin0.9 (pairs back to back). Saves generated text for identity checks.
One server at a time (port guard), REST between configs, stops on STOP file or battery.
Usage: python pr_ab.py <root with prompts.json>
"""
import ctypes
import json
import os
import sys
import time

import requests

import p2_sweep as sw
import paths
import moe_sweep as ms

BUILDS = {"base": paths.tool("llama.cpp-pr-base"),
          "pr": paths.tool("llama.cpp-pr31156")}
REST = 120
MTP = ["-md", os.path.join(ms.M, "mtp-Qwen4-35B-A3B-Q8_0.gguf"), "--spec-type", "draft-mtp"]
MODES = {"n3": ["--spec-draft-n-max", "3", "--spec-draft-p-min", "0"],
         "pmin09": ["--spec-draft-n-max", "7", "--spec-draft-p-min", "0.9"]}


def ask_text(prompt, max_tokens):
    r = requests.post(f"http://127.0.0.1:{sw.PORT}/v1/chat/completions", timeout=sw.REQ_TIMEOUT,
                      json={"messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
                            "temperature": 0, "seed": 1729, "chat_template_kwargs": {"enable_thinking": False}})
    r.raise_for_status()
    j = r.json()
    t = j["timings"]
    return {"pred_n": t.get("predicted_n"), "pred_tps": t.get("predicted_per_second"),
            "draft_n": t.get("draft_n", 0), "draft_acc": t.get("draft_n_accepted", 0),
            "text": j["choices"][0]["message"]["content"]}


def main():
    root = sys.argv[1]
    dense = len(sys.argv) > 2 and sys.argv[2] == "27b"  # PR base 77026f6 predates qwen4 support
    if len(sys.argv) > 2 and sys.argv[2] == "port":  # b13171 clean vs b13171 + PR port (MSVC both)
        BUILDS["base"] = paths.tool("llama.cpp-b13171-clean")
        BUILDS["pr"] = paths.tool("llama.cpp-b13171-pr31156")
    global MTP  # noqa: PLW0603  set once from argv
    if dense:
        MTP = ["-md", sw.MTP, "--spec-type", "draft-mtp"]
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    for d in ("logs", "results"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    if not dense:
        sw.TARGET = paths.MOE_GGUF
    sw.COMMON[sw.COMMON.index("-m") + 1] = sw.TARGET
    sw.ask = ask_text
    prompts = json.load(open(os.path.join(root, "prompts.json"), encoding="utf-8"))
    first = True
    for mode, margs in MODES.items():
        for build, exe in BUILDS.items():
            name = f"{build}_{mode}"
            out = os.path.join(root, "results", f"{name}.json")
            if os.path.exists(out):
                continue
            if os.path.exists(os.path.join(root, "STOP")) or not sw.on_ac():
                print("STOP file or battery: stopped", flush=True)
                return 1
            if not first:
                time.sleep(REST)
            first = False
            sw.LLAMA = exe
            res = sw.run_config(name, MTP + margs, prompts, root)
            res["summary"] = sw.summary(res)
            with open(out + ".tmp", "w", encoding="utf-8") as f:
                json.dump(res, f)
            os.replace(out + ".tmp", out)
            print(f"{time.strftime('%F %T')} done {name} {res['summary']}", flush=True)
    print(f"{time.strftime('%F %T')} ab over", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
