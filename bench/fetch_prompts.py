"""Fetch SPEED-Bench 'qualitative' prompts once, via the HF dataset viewer API (no pyarrow).

Writes prompts.json: {category: [first-turn prompt, ...]} for the chosen categories,
in dataset order, so every benchmark run uses the same prompts.
Usage: python fetch_prompts.py --out prompts.json --per-cat 8
"""
import argparse
import ast
import json
import os
import time

import requests

API = "https://datasets-server.huggingface.co/rows"
CATS = ("coding", "writing")


def fetch_all():
    rows, offset = [], 0
    while True:
        r = requests.get(API, params={"dataset": "nvidia/SPEED-Bench", "config": "qualitative",
                                      "split": "test", "offset": offset, "length": 100},
                         headers={"User-Agent": "research-client"}, timeout=60)
        r.raise_for_status()
        page = r.json()["rows"]
        rows += [p["row"] for p in page]
        if len(page) < 100:
            return rows
        offset += 100
        time.sleep(1)


def first_turn(turns):
    t = ast.literal_eval(turns) if isinstance(turns, str) else turns
    return t[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-cat", type=int, default=8)
    a = ap.parse_args()
    rows = fetch_all()
    out = {c: [] for c in CATS}
    for row in rows:
        c = row["category"]
        if c in out and len(out[c]) < a.per_cat and row.get("multiturn") in (False, "False"):
            out[c].append(first_turn(row["turns"]))
    for c, ps in out.items():
        assert len(ps) == a.per_cat, f"{c}: only {len(ps)} prompts"
    with open(a.out + ".tmp", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    os.replace(a.out + ".tmp", a.out)
    print(f"{len(rows)} rows read; wrote {sum(len(v) for v in out.values())} prompts to {a.out}")


if __name__ == "__main__":
    main()
