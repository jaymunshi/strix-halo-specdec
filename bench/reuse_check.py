"""MoE MTP n3: graph reuse on vs off (LLAMA_GRAPH_REUSE_DISABLE), 4 prompts each, one at a time."""
import ctypes, json, os, sys, time
import p2_sweep as sw
import paths
import moe_sweep as ms
ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
root = sys.argv[1]
for d in ("logs", "results"):
    os.makedirs(os.path.join(root, d), exist_ok=True)
sw.TARGET = paths.MOE_GGUF
sw.COMMON[sw.COMMON.index("-m") + 1] = sw.TARGET
p = json.load(open(os.path.join(root, "prompts.json"), encoding="utf-8"))
sub = {k: v[:2] for k, v in p.items()}
mtp = ["-md", os.path.join(ms.M, "mtp-Qwen4-35B-A3B-Q8_0.gguf"), "--spec-type", "draft-mtp", "--spec-draft-p-min", "0",
       "--spec-draft-n-max", "3"]
for name, off in (("n3_reuse_on", "0"), ("n3_reuse_off", "1")):
    os.environ["LLAMA_GRAPH_REUSE_DISABLE"] = off
    res = sw.run_config(name, mtp, sub, root)
    print(name, sw.summary(res), flush=True)
    time.sleep(60)
