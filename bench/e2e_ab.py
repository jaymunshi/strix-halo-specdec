"""F5 end-to-end A/B: real DFlash2 generation, default rows vs the per-column rows table.

Same server build (official b13171 + our ggml-vulkan.dll), same 16 prompts, temp 0. Saves the
generated text so A and B can be compared token for token. REST between configs, stop on battery/STOP.
Usage: python e2e_ab.py --root <dir with prompts.json>
"""
import argparse
import json
import os
import time

import requests

import p2_sweep as sw
import paths

sw.LLAMA = paths.tool("llama.cpp-b13171-p2vk")
TABLE = "0,0,0,0,1,1,2,2"


def ask_text(prompt):
    r = requests.post(f"http://127.0.0.1:{sw.PORT}/v1/chat/completions", timeout=sw.REQ_TIMEOUT,
                      json={"messages": [{"role": "user", "content": prompt}], "max_tokens": sw.OSL,
                            "temperature": 0, "seed": 1729, "chat_template_kwargs": {"enable_thinking": False}})
    r.raise_for_status()
    j = r.json()
    t = j["timings"]
    return {"pred_n": t.get("predicted_n"), "pred_tps": t.get("predicted_per_second"),
            "draft_n": t.get("draft_n", 0), "draft_acc": t.get("draft_n_accepted", 0),
            "text": j["choices"][0]["message"]["content"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    a = ap.parse_args()
    __import__('ctypes').windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # keep the system awake while this runs
    sw.ask = lambda p, n: ask_text(p) if n == sw.OSL else sw.__dict__["_orig_ask"](p, n)
    os.makedirs(os.path.join(a.root, "results"), exist_ok=True)
    os.makedirs(os.path.join(a.root, "logs"), exist_ok=True)
    prompts = json.load(open(os.path.join(a.root, "prompts.json"), encoding="utf-8"))
    runs = []
    for n in (3, 6, 7):
        extra = ["-md", sw.DFLASH, "--spec-type", "draft-dflash", "--spec-draft-n-max", str(n), "--spec-draft-p-min", "0"]
        runs += [(f"dflash_n{n}_default", extra, None), (f"dflash_n{n}_table", extra, TABLE)]
    first = True
    for name, extra, table in runs:
        out = os.path.join(a.root, "results", f"{name}.json")
        if os.path.exists(out):
            continue
        if os.path.exists(os.path.join(a.root, "STOP")) or not sw.on_ac():
            print("STOP file or battery: stopped", flush=True)
            return 1
        if not first:
            time.sleep(sw.REST)
        first = False
        os.environ.pop("GGML_VK_P2_WIDE_ROWS", None)
        if table:
            os.environ["GGML_VK_P2_WIDE_ROWS"] = table
        print(f"{time.strftime('%F %T')} start {name}", flush=True)
        res = sw.run_config(name, extra, prompts, a.root)
        res["summary"] = sw.summary(res)
        with open(out + ".tmp", "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
        os.replace(out + ".tmp", out)
        print(f"{time.strftime('%F %T')} done {name}: {res['summary']}", flush=True)
    print(f"{time.strftime('%F %T')} ab over", flush=True)
    return 0


if __name__ == "__main__":
    sw._orig_ask = sw.ask
    raise SystemExit(main())
