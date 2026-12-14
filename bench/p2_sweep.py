"""P2 baseline sweep on the Z13: speculative decoding throughput by draft length, slow and cool.

For each config: start llama-server, warm up, send the 16 cached prompts one at a time
(temperature 0, max_tokens OSL), record llama.cpp's own timings, stop the server, rest.
Heat: a 'base' run opens and closes the sweep (drift check), REST seconds between configs,
stop on battery or when the STOP file exists. Resumable: a config with a result file is skipped.
Usage: python p2_sweep.py --root <bench dir> [--only NAME ...]
"""
import argparse
import ctypes
import json
import os
import statistics
import subprocess
import time

import requests

import paths

LLAMA = paths.tool("llama.cpp-b13171")
MODELS = os.path.join(paths.MODELS, "qwen3.8-27b")
TARGET = os.path.join(MODELS, "Qwen3.8-27B-Q4_K_M.gguf")
MTP = os.path.join(MODELS, "mtp-Qwen3.8-27B-Q8_0.gguf")
DFLASH = os.path.join(MODELS, "dflash-Qwen3.8-27B-Q8_0.gguf")
PORT = 9931
OSL = 512
REST = 300
LOAD_TIMEOUT = 900
REQ_TIMEOUT = 1800
COMMON = ["-m", TARGET, "-ngl", "99", "-fa", "on", "-c", "16384", "--parallel", "1", "--jinja",
          "--threads", "1", "--threads-batch", "1", "--threads-draft", "1", "--threads-batch-draft", "1",
          "--threads-http", "1", "--host", "127.0.0.1", "--port", str(PORT), "--no-webui"]


def configs():
    c = [("base", [])]
    for n in range(1, 9):  # pure verify cost: fixed synthetic acceptance, so only n changes
        c.append((f"mtp_synth80_n{n}", ["-md", MTP, "--spec-type", "draft-mtp", "--spec-draft-n-max", str(n),
                                        "--spec-draft-p-min", "0", "--spec-synth-rates", ",".join(["0.8"] * n)]))
    for n in range(1, 7):
        c.append((f"mtp_n{n}", ["-md", MTP, "--spec-type", "draft-mtp", "--spec-draft-n-max", str(n),
                                "--spec-draft-p-min", "0"]))
    for n in (2, 3, 4, 5, 7):
        c.append((f"dflash_n{n}", ["-md", DFLASH, "--spec-type", "draft-dflash", "--spec-draft-n-max", str(n),
                                   "--spec-draft-p-min", "0"]))
    c.append(("base_end", []))
    return c


def on_ac():
    class S(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_ubyte), ("bf", ctypes.c_ubyte), ("pct", ctypes.c_ubyte), ("sf", ctypes.c_ubyte),
                    ("t1", ctypes.c_ulong), ("t2", ctypes.c_ulong)]
    s = S()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        raise RuntimeError("GetSystemPowerStatus failed")
    return s.ac == 1


def wait_ready(proc):
    t0 = time.time()
    while time.time() - t0 < LOAD_TIMEOUT:
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server exited with {proc.returncode} during load")
        try:
            if requests.get(f"http://127.0.0.1:{PORT}/health", timeout=5).status_code == 200:
                return time.time() - t0
        except requests.RequestException:
            pass
        time.sleep(3)
    raise RuntimeError("llama-server not ready in time")


def ask(prompt, max_tokens):
    r = requests.post(f"http://127.0.0.1:{PORT}/v1/chat/completions", timeout=REQ_TIMEOUT,
                      json={"messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
                            "temperature": 0, "seed": 1729,
                            "chat_template_kwargs": {"enable_thinking": False}})
    r.raise_for_status()
    t = r.json()["timings"]
    return {"pred_n": t.get("predicted_n"), "pred_tps": t.get("predicted_per_second"),
            "prompt_tps": t.get("prompt_per_second"), "draft_n": t.get("draft_n", 0),
            "draft_acc": t.get("draft_n_accepted", 0)}


def port_busy():
    try:
        requests.get(f"http://127.0.0.1:{PORT}/health", timeout=3)
        return True
    except requests.RequestException:
        return False


def run_config(name, extra, prompts, root):
    if port_busy():  # another benchmark server is up: never run two jobs at once
        raise RuntimeError(f"port {PORT} already in use: another run is active")
    log = open(os.path.join(root, "logs", f"{name}.server.log"), "w", encoding="utf-8")
    proc = subprocess.Popen([LLAMA] + COMMON + extra, stdout=log, stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        load_s = wait_ready(proc)
        ask("Say hello in five words.", 16)  # warmup
        rows = []
        for cat, ps in prompts.items():
            for i, p in enumerate(ps):
                if os.path.exists(os.path.join(root, "STOP")) or not on_ac():
                    raise SystemExit("STOP file or battery: sweep stopped")
                row = ask(p, OSL)
                row.update({"cat": cat, "i": i})
                rows.append(row)
                print(f"  {name} {cat}#{i}: {row['pred_tps']:.1f} tok/s acc {row['draft_acc']}/{row['draft_n']}",
                      flush=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
    return {"name": name, "args": extra, "load_s": round(load_s, 1), "rows": rows}


def summary(res):
    out = {}
    for cat in sorted({r["cat"] for r in res["rows"]}):
        rs = [r for r in res["rows"] if r["cat"] == cat]
        dn = sum(r["draft_n"] for r in rs)
        out[cat] = {"median_tps": round(statistics.median(r["pred_tps"] for r in rs), 2),
                    "accept": round(sum(r["draft_acc"] for r in rs) / dn, 3) if dn else None}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    os.makedirs(os.path.join(a.root, "results"), exist_ok=True)
    os.makedirs(os.path.join(a.root, "logs"), exist_ok=True)
    prompts = json.load(open(os.path.join(a.root, "prompts.json"), encoding="utf-8"))
    first = True
    for name, extra in configs():
        if a.only and name not in a.only:
            continue
        out = os.path.join(a.root, "results", f"{name}.json")
        if os.path.exists(out):
            continue
        if os.path.exists(os.path.join(a.root, "STOP")) or not on_ac():
            print("STOP file or battery: sweep stopped", flush=True)
            return 1
        if not first:
            time.sleep(REST)
        first = False
        print(f"{time.strftime('%F %T')} start {name}", flush=True)
        res = run_config(name, extra, prompts, a.root)
        res["summary"] = summary(res)
        with open(out + ".tmp", "w") as f:
            json.dump(res, f, indent=1)
        os.replace(out + ".tmp", out)
        print(f"{time.strftime('%F %T')} done {name}: {res['summary']}", flush=True)
    print(f"{time.strftime('%F %T')} sweep over", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
