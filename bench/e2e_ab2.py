"""Rows-table A/B, rerun after the independent review: official b13171 (stock rule) vs our DLL with the table.

Counterbalanced ABBA per n-max (official, table, table, official) so neither arm always runs second.
Same 16 prompts, temp 0, all thread pools 1 (p2_sweep.COMMON). Temperature gate between configs.
Usage: python e2e_ab2.py --root ../bench_ab2
"""
import argparse
import json
import os
import time

import e2e_ab
import lcb_run
import p2_sweep as sw
import paths

OFFICIAL = paths.tool("llama.cpp-b13171")
P2VK = paths.tool("llama.cpp-b13171-p2vk")


def plan():
    runs = []
    for n in (3, 6, 7):
        extra = ["-md", sw.DFLASH, "--spec-type", "draft-dflash", "--spec-draft-n-max", str(n), "--spec-draft-p-min", "0"]
        for rep, arm in enumerate(("official", "table", "table", "official")):
            runs.append((f"dflash_n{n}_{arm}_{rep}", extra, arm))
    return runs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    a = ap.parse_args()
    __import__('ctypes').windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    sw._orig_ask = sw.ask
    sw.ask = lambda p, n: e2e_ab.ask_text(p) if n == sw.OSL else sw._orig_ask(p, n)
    for d in ("results", "logs"):
        os.makedirs(os.path.join(a.root, d), exist_ok=True)
    prompts = json.load(open(os.path.join(a.root, "prompts.json"), encoding="utf-8"))
    first = True
    for name, extra, arm in plan():
        out = os.path.join(a.root, "results", f"{name}.json")
        if os.path.exists(out):
            continue
        if lcb_run.stopped(a.root):
            print("STOP file or battery: stopped", flush=True)
            return 1
        if not first:
            time.sleep(sw.REST)
        first = False
        before, after, waited = lcb_run.cool_down(a.root)
        print(f"  temp {before} C -> {after} C, extra wait {waited} s", flush=True)
        os.environ.pop("GGML_VK_P2_WIDE_ROWS", None)
        sw.LLAMA = OFFICIAL
        if arm == "table":
            sw.LLAMA = P2VK
            os.environ["GGML_VK_P2_WIDE_ROWS"] = e2e_ab.TABLE
        print(f"{time.strftime('%F %T')} start {name} ({sw.LLAMA})", flush=True)
        res = sw.run_config(name, extra, prompts, a.root)
        res["summary"] = sw.summary(res)
        res["server"] = sw.LLAMA
        res["table_env"] = os.environ.get("GGML_VK_P2_WIDE_ROWS")
        with open(out + ".tmp", "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
        os.replace(out + ".tmp", out)
        print(f"{time.strftime('%F %T')} done {name}: {res['summary']}", flush=True)
    print(f"{time.strftime('%F %T')} ab2 over", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
