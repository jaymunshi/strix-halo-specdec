"""LiveCodeBench speed + pass run on the Z13: same problems, one server config at a time.

Generation only (grading is lcb_grade.py, in WSL). Temperature 0, thinking off, max 4096 tokens.
Resumable: one JSONL line per finished problem; a config restarts where it stopped.
Stops on STOP file or battery. Holds the system awake. All llama.cpp thread pools at 1 (p2_sweep.COMMON).
Usage: python lcb_run.py --root <dir with problems.jsonl> [--only NAME ...]
"""
import argparse
import ctypes
import json
import os
import subprocess
import time

import requests

import p2_sweep as sw
import paths

OFFICIAL = paths.tool("llama.cpp-b13171")
PORT = paths.tool("llama.cpp-b13171-pr31156")
P2VK = paths.tool("llama.cpp-b13171-p2vk")
MOE_DIR = paths.MOE_DIR
MOE = paths.MOE_GGUF
MOE_MTP = os.path.join(MOE_DIR, "mtp-Qwen4-35B-A3B-Q8_0.gguf")
MAX_TOKENS = 4096
REST = 300
COOL_FRACTION = 0.5  # after each problem rest half its generation time (Z13: ASUS hibernates under sustained load)
COOL_MAX_S = 180
TABLE = "0,0,0,0,1,1,2,2"

# name, server exe, target gguf, extra args, extra env
CONFIGS = [
    ("q27_stock", OFFICIAL, sw.TARGET, [], {}),
    ("q27_fix", P2VK, sw.TARGET, ["-md", sw.DFLASH, "--spec-type", "draft-dflash", "--spec-draft-n-max", "6",
                                  "--spec-draft-p-min", "0"], {"GGML_VK_P2_WIDE_ROWS": TABLE}),
    ("moe_base", OFFICIAL, MOE, [], {}),
    ("moe_mtp_n3", OFFICIAL, MOE, ["-md", MOE_MTP, "--spec-type", "draft-mtp", "--spec-draft-n-max", "3",
                                   "--spec-draft-p-min", "0"], {}),
    ("moe_mtp_n3_pr31156", PORT, MOE, ["-md", MOE_MTP, "--spec-type", "draft-mtp", "--spec-draft-n-max", "3",
                                       "--spec-draft-p-min", "0"], {}),
]

SYSTEM = ("You are an expert Python programmer. You will be given a question (problem specification) and will "
          "generate a correct Python program that matches the specification and passes all tests.")
STDIN_FMT = ("### Format: Read the inputs from stdin solve the problem and write the answer to stdout (do not directly "
             "test on the sample inputs). Enclose your code within delimiters as follows. Ensure that when the python "
             "program runs, it reads the inputs, runs the algorithm and writes output to STDOUT.\n"
             "```python\n# YOUR CODE HERE\n```\n\n")
FUNC_FMT = ("### Format: You will use the following starter code to write the solution to the problem and enclose "
            "your code within delimiters.\n```python\n{starter}\n```\n\n")
# LiveCodeBench chat prompt format, plus one line (ours): without it the model reasons in plain text past 4096 tokens
CODE_ONLY = "Reply with the code block only, no explanation."


def prompt_for(p):
    fmt = FUNC_FMT.format(starter=p["starter_code"]) if p.get("starter_code") else STDIN_FMT
    return ("### Question:\n" + p["question_content"] + "\n\n" + fmt
            + "### Answer: (use the provided format with backticks)\n\n" + CODE_ONLY)


def ask(prompt, max_tokens=MAX_TOKENS):
    r = requests.post(f"http://127.0.0.1:{sw.PORT}/v1/chat/completions", timeout=sw.REQ_TIMEOUT,
                      json={"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                            "max_tokens": max_tokens,
                            "temperature": 0, "seed": 1729, "chat_template_kwargs": {"enable_thinking": False}})
    r.raise_for_status()
    j = r.json()
    t = j["timings"]
    return {"pred_n": t.get("predicted_n"), "pred_ms": t.get("predicted_ms"), "pred_tps": t.get("predicted_per_second"),
            "draft_n": t.get("draft_n", 0), "draft_acc": t.get("draft_n_accepted", 0),
            "finish": j["choices"][0].get("finish_reason"), "text": j["choices"][0]["message"]["content"]}


COOL_TO_C = 70.0      # hottest ACPI thermal zone must be at or below this before the next problem
COOL_WAIT_MAX_S = 600


def zone_temp_c():
    """Hottest ACPI thermal zone in C (Windows perf counter, no admin). None if unreadable."""
    cmd = ["powershell", "-NoProfile", "-Command",
           "((Get-Counter '\\Thermal Zone Information(*)\\High Precision Temperature').CounterSamples"
           " | Measure-Object CookedValue -Maximum).Maximum"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=True,
                             creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip()
        return round(float(out) / 10.0 - 273.15, 1)
    except (subprocess.SubprocessError, ValueError):
        return None


def cool_down(root):
    """Wait until the hottest zone is at or below COOL_TO_C (bounded). Returns (temp before, temp after, waited s)."""
    t0, before = time.time(), zone_temp_c()
    now = before
    while now is not None and now > COOL_TO_C and time.time() - t0 < COOL_WAIT_MAX_S and not stopped(root):
        time.sleep(20)
        now = zone_temp_c()
    return before, now, round(time.time() - t0)


def stopped(root):
    return os.path.exists(os.path.join(root, "STOP")) or not sw.on_ac()


def run_config(cfg, problems, root, max_tokens, ctx):
    name, exe, target, extra, env_extra = cfg
    out = os.path.join(root, "gen", f"{name}.jsonl")
    done = set()
    if os.path.exists(out):
        with open(out, encoding="utf-8") as f:
            done = {json.loads(line)["id"] for line in f if line.strip()}
    todo = [p for p in problems if p["question_id"] not in done]
    if not todo:
        return "complete"
    if sw.port_busy():
        raise RuntimeError("port in use: another run is active")
    common = list(sw.COMMON)
    common[common.index("-m") + 1] = target
    common[common.index("-c") + 1] = str(ctx)
    log = open(os.path.join(root, "logs", f"{name}.server.log"), "a", encoding="utf-8")
    proc = subprocess.Popen([exe] + common + extra, stdout=log, stderr=subprocess.STDOUT,
                            env=dict(os.environ, **env_extra), creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        sw.wait_ready(proc)
        ask("Say hello in five words.")  # warmup
        with open(out, "a", encoding="utf-8") as f:
            for p in todo:
                if stopped(root):
                    return "stopped"
                row = ask(prompt_for(p), max_tokens)
                row["id"] = p["question_id"]
                row["temp_c_after_gen"] = zone_temp_c()
                f.write(json.dumps(row) + "\n")
                f.flush()
                print(f"  {name} {p['question_id']}: {row['pred_n']} tok {row['pred_tps']:.1f} tok/s "
                      f"{row['finish']}", flush=True)
                time.sleep(min(COOL_MAX_S, COOL_FRACTION * (row["pred_ms"] or 0) / 1000.0))
                before, after, waited = cool_down(root)
                print(f"    temp {before} C -> {after} C, extra wait {waited} s", flush=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        log.close()
    return "complete"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    ap.add_argument("--ctx", type=int, default=16384)
    a = ap.parse_args()
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    for d in ("gen", "logs"):
        os.makedirs(os.path.join(a.root, d), exist_ok=True)
    with open(os.path.join(a.root, "problems.jsonl"), encoding="utf-8") as f:
        problems = [json.loads(line) for line in f if line.strip()]
    first = True
    for cfg in CONFIGS:
        if a.only and cfg[0] not in a.only:
            continue
        if stopped(a.root):
            print("STOP file or battery: stopped", flush=True)
            return 1
        if not first:
            time.sleep(REST)
        first = False
        print(f"{time.strftime('%F %T')} start {cfg[0]}", flush=True)
        state = run_config(cfg, problems, a.root, a.max_tokens, a.ctx)
        print(f"{time.strftime('%F %T')} {state} {cfg[0]}", flush=True)
        if state == "stopped":
            return 1
    print(f"{time.strftime('%F %T')} run over", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
