"""Summarise the P2 sweep: tok/s by config and category, and measured ms per round."""
import glob
import json
import os
import statistics

def load(name):
    return json.load(open(os.path.join("results", name + ".json")))

def round_ms(res, n):
    # every round drafts n tokens (p_min 0), so rounds = draft_n / n; time = pred_n / tps
    t = sum(r["pred_n"] / r["pred_tps"] for r in res["rows"])
    rounds = sum(r["draft_n"] for r in res["rows"]) / n
    return 1000 * t / rounds

base = load("base")
b_ms = 1000 / statistics.median(r["pred_tps"] for r in base["rows"])
print(f"base: {b_ms:.0f} ms/token")
print("synthetic (rate 0.8): n, ms/round, tok/s")
for n in range(1, 9):
    r = load(f"mtp_synth80_n{n}")
    print(f"  {n}  {round_ms(r, n):6.0f}  {statistics.median(x['pred_tps'] for x in r['rows']):5.1f}")
for fam, ns in (("mtp", range(1, 7)), ("dflash", (2, 3, 4, 5, 7))):
    print(f"{fam}: n, code tok/s (acc), writing tok/s (acc), ms/round")
    for n in ns:
        r = load(f"{fam}_n{n}")
        s = r["summary"]
        print(f"  {n}  {s['coding']['median_tps']:5.1f} ({s['coding']['accept']:.2f})  "
              f"{s['writing']['median_tps']:5.1f} ({s['writing']['accept']:.2f})  {round_ms(r, n):5.0f}")
