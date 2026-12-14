"""F5 sweep: rows 1..3 for 5-8 columns, two passes, widths 5-8 (+1 and 4 as controls)."""
import json, os, sys, time
import width_bench as wb
import paths
wb.BENCH = paths.tool("llama.cpp-b13171-p2vk", "llama-bench")
wb.WIDTHS = "1,4,5,6,7,8"
root = sys.argv[1]
os.makedirs(root, exist_ok=True)
runs = [(f"r{r}_pass{p}", {"GGML_VK_P2_WIDE_ROWS": f"0,0,0,0,{r},{r},{r},{r}"}) for p in (1, 2) for r in (1, 2, 3)]
for i, (name, env) in enumerate(runs):
    path = os.path.join(root, f"{name}.json")
    if os.path.exists(path):
        continue
    if not wb.sw.on_ac() or os.path.exists(os.path.join(root, "STOP")):
        sys.exit("battery or STOP")
    if i:
        time.sleep(60)
    ms = wb.run(name, env, root)
    json.dump(ms, open(path, "w"))
    print(f"{time.strftime('%F %T')} done {name}: {ms}", flush=True)
