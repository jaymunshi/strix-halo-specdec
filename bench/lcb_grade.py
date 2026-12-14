"""Grade LiveCodeBench generations: run each solution against every test, one at a time, in a subprocess.

Run in WSL: python3 -I lcb_grade.py <root>. Reads <root>/problems.jsonl and <root>/gen/*.jsonl,
writes <root>/graded/<config>.json. Pass = all tests pass. Each test has a time limit; one process at a time.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

TEST_TIMEOUT = 6
CALL_HARNESS = r'''
import json, sys
sys.setrecursionlimit(1000000)
from typing import *
from collections import *
from itertools import *
from functools import *
from heapq import *
from bisect import *
import math
exec(open(sys.argv[1]).read())
args = [json.loads(line) for line in sys.stdin.read().split("\n") if line.strip()]
res = getattr(Solution(), sys.argv[2])(*args)
print(json.dumps(res))
'''


def extract_code(text):
    blocks = re.findall(r"```(?:python|py|Python)?\s*\n(.*?)```", text or "", re.S)
    return blocks[-1] if blocks else None


def same_stdout(got, want):
    g, w = got.split(), want.split()
    if g == w:
        return True
    if len(g) != len(w):
        return False
    try:
        return all(abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b))) for a, b in zip(g, w))
    except ValueError:
        return False


def run_one(code_path, harness_path, p, t):
    if p["func_name"]:
        cmd = [sys.executable, "-I", harness_path, code_path, p["func_name"]]
    else:
        cmd = [sys.executable, "-I", code_path]
    try:
        r = subprocess.run(cmd, input=t["input"], capture_output=True, text=True, timeout=TEST_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return "timeout"
    if r.returncode != 0:
        return "error"
    if p["func_name"]:
        try:
            return "pass" if json.loads(r.stdout.strip()) == json.loads(t["output"]) else "wrong"
        except json.JSONDecodeError:
            return "wrong"
    return "pass" if same_stdout(r.stdout, t["output"]) else "wrong"


def grade_problem(p, text, work):
    code = extract_code(text)
    if code is None:
        return "no_code"
    code_path = os.path.join(work, "sol.py")
    harness_path = os.path.join(work, "harness.py")
    with open(code_path, "w", encoding="utf-8") as f:
        f.write(code)
    with open(harness_path, "w", encoding="utf-8") as f:
        f.write(CALL_HARNESS)
    for t in p["tests"]:
        v = run_one(code_path, harness_path, p, t)
        if v != "pass":
            return v
    return "pass"


def main():
    root = sys.argv[1]
    with open(os.path.join(root, "problems.jsonl"), encoding="utf-8") as f:
        problems = {p["question_id"]: p for p in (json.loads(line) for line in f if line.strip())}
    os.makedirs(os.path.join(root, "graded"), exist_ok=True)
    for name in sorted(os.listdir(os.path.join(root, "gen"))):
        if not name.endswith(".jsonl"):
            continue
        with open(os.path.join(root, "gen", name), encoding="utf-8") as f:
            gens = [json.loads(line) for line in f if line.strip()]
        verdicts = {}
        with tempfile.TemporaryDirectory() as work:
            for g in gens:
                verdicts[g["id"]] = grade_problem(problems[g["id"]], g["text"], work)
        n_pass = sum(v == "pass" for v in verdicts.values())
        out = os.path.join(root, "graded", name.replace(".jsonl", ".json"))
        with open(out + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"n": len(verdicts), "pass": n_pass, "verdicts": verdicts}, f, indent=1)
        os.replace(out + ".tmp", out)
        print(name, f"{n_pass}/{len(verdicts)} pass", flush=True)


if __name__ == "__main__":
    main()
