"""Cross-engine decode benchmark: the same 16 SPEED-Bench prompts against any OpenAI-compatible server.

Decode tok/s is measured the same way for every engine, from the stream: (tokens - 1) / (t_last - t_first),
so prompt reading and time to first token are excluded. Tokens are the server's usage.completion_tokens.
Temperature 0, 512 tokens, thinking off (both chat_template_kwargs.enable_thinking=false and
reasoning_effort=none are sent; each server ignores the field it does not know).
Usage: python xbench.py --url http://127.0.0.1:8080 --model NAME --name LABEL --root DIR
"""
import argparse
import hashlib
import json
import os
import statistics
import time

import requests

OSL = 512


def ask(url, model, prompt):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": OSL,
            "temperature": 0, "seed": 1729, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False}, "reasoning_effort": "none"}
    t_first = t_last = None
    text, usage = [], None
    with requests.post(f"{url}/v1/chat/completions", json=body, stream=True, timeout=1800) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line.startswith(b"data: "):
                continue
            data = line[6:]
            if data == b"[DONE]":
                break
            ev = json.loads(data)
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices") or []:
                d = ch.get("delta") or {}
                piece = (d.get("content") or "") + (d.get("reasoning_content") or "")
                if piece:
                    now = time.perf_counter()
                    t_first = t_first or now
                    t_last = now
                    text.append(piece)
    n = usage["completion_tokens"] if usage else None
    tps = (n - 1) / (t_last - t_first) if n and t_last and t_last > t_first else None
    return {"tokens": n, "decode_tps": tps, "sha256": hashlib.sha256("".join(text).encode()).hexdigest()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--model", default="default")
    ap.add_argument("--name", required=True)
    ap.add_argument("--root", required=True)
    a = ap.parse_args()
    prompts = json.load(open(os.path.join(a.root, "prompts.json"), encoding="utf-8"))
    ask(a.url, a.model, "Say hello in five words.")  # warmup
    rows = []
    for cat, ps in prompts.items():
        for i, p in enumerate(ps):
            row = ask(a.url, a.model, p)
            row.update({"cat": cat, "i": i})
            rows.append(row)
            print(f"  {a.name} {cat}#{i}: {row['decode_tps']:.1f} tok/s ({row['tokens']} tok)", flush=True)
    summary = {cat: round(statistics.median(r["decode_tps"] for r in rows if r["cat"] == cat), 1)
               for cat in prompts}
    os.makedirs(os.path.join(a.root, "xresults"), exist_ok=True)
    with open(os.path.join(a.root, "xresults", f"{a.name}.json"), "w", encoding="utf-8") as f:
        json.dump({"name": a.name, "summary": summary, "rows": rows}, f, indent=1)
    print(f"{a.name}: median decode tok/s {summary}", flush=True)


if __name__ == "__main__":
    main()
