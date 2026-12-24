# strix-halo-specdec

Speculative decoding with llama.cpp (Vulkan) on an AMD Strix Halo laptop iGPU: the measurements, the scripts and the patches behind two comments on llama.cpp pull requests.
Also, since 2026-12-24: the same benchmark on a desktop RTX 3090 (CUDA), with llama.cpp against Basalt-Ampere. See [RTX 3090 (CUDA)](#rtx-3090-cuda) below.

- PR #29679 (MMVQ rows per workgroup on RDNA3): https://github.com/ggml-org/llama.cpp/pull/29679#issuecomment-7701566666
- PR #31156 (graph arenas per topology, by am17an): https://github.com/ggml-org/llama.cpp/pull/31156#issuecomment-7701461620

## Results

Hardware and software: ASUS ROG Flow Z13, Radeon 8060S (gfx1151, RDNA3.5 iGPU), Windows 11, AMD proprietary Vulkan driver 26.10.32.01, llama.cpp b13171 (88405c1).
Unless stated: median tokens/s over 16 SPEED-Bench prompts (8 code, 8 writing), 512 output tokens, temperature 0, one slot, all thread pools at 1, `enable_thinking: false`.

| Model and setup | Code tok/s | Writing tok/s |
|---|---:|---:|
| Qwen3.8-27B Q4_K_M, no drafter | 10.7 | 10.7 |
| 27B + DFlash2 drafter, release build (best n: 3) | 30.2 | 20.3 |
| 27B + DFlash2 n=6 + rows table (`GGML_VK_P2_WIDE_ROWS=0,0,0,0,1,1,2,2`) | **46.2** | 20.2 |
| Qwen4-35B-A3B MoE Q4_K_M, no drafter | 48.8 | 47.8 |
| MoE + MTP head n=3 | 72.1 to 72.8 | 53.2 |
| MoE + MTP n=3 + PR #31156 (local port to b13171) | **75.0** | 54.6 |
| MoE + MTP p-min 0.9 + PR #31156 | 71.8 | 54.7 |

Rows table vs the release build, counterbalanced (order release, table, table, release), per-prompt ratio table/release:

| `--spec-draft-n-max` (verify columns) | code | writing | identical text + accept counts |
|---|---|---|---|
| 3 (4, control) | 1.00 | 1.00 | 48/48 |
| 6 (7) | 1.56 (1.53-1.62), 8/8 faster | 1.41 (1.39-1.52), 8/8 | 48/48 |
| 7 (8) | 1.14 (1.12-1.17), 8/8 | 1.15 (1.10-1.17), 8/8 | 48/48 |

`test-backend-ops test -b Vulkan0 -o MUL_MAT -p 'n=[5-8],'` with the table: 640/640 passed.

PR #31156 on the MoE (single pass, base first): p-min 0.9 went from 58.9 / 43.0 to 71.8 / 54.7 tok/s (per-prompt +20% / +26%, 8/8); the fixed n=3 control moved +4%, so read the gain as roughly 16-22%. Graphs reused 916 -> 2,630. Output and draft/accept counts identical 32/32. On the dense 27B (PR as-is on its base 77026f6) reuse rose 792 -> 2,034 with no speed change.

LiveCodeBench (code_generation_lite release test6, newest 40 medium/hard problems, thinking off, 4,096-token cap):

| Config | tok/s | Passed |
|---|--:|--:|
| 27B, no drafter | 10.5 | 12/40 |
| 27B + DFlash2 n=6 + rows table | 29.3 | 12/40 |
| MoE, no drafter | 51.6 | 8/40 |
| MoE + MTP n=3 | 70.8 | 9/40 |
| MoE + MTP n=3 + PR #31156 port | 72.8 | 9/40 |

These pass rates are a baseline for the A/B only, not comparable to the leaderboard: thinking off, one added prompt line ("Reply with the code block only, no explanation."), a 4k cap, and problems from Mar-Apr 2025.

Every number above has a file in `results/`.

## RTX 3090 (CUDA)

Desktop RTX 3090 24 GB, i9-13900KF, 32 GB RAM, Windows 11, Qwen4-35B-A3B, same 16 prompts and settings as above (output capped at 512 tokens; replies run 102-512 tokens and differ between engines). One pass per config. Details and files: [`results/rtx3090_cuda/`](results/rtx3090_cuda/README.md).

Same prompts through both engines' servers, timed by one script (`bench/xbench.py`):

| Engine | Code tok/s | Writing tok/s |
|---|---:|---:|
| llama.cpp b13678 release, Q4_K_M + MTP Q4_0 head n=3 (best combined code + writing setting tested) | 201.7 | 142.5 |
| [Basalt-Ampere](https://github.com/dunkman/Basalt-Ampere) v0.10.0-ampere.2, NVFP4 pack, DFlash 2 (default) | **353.1** | **239.6** |

The quantizations differ (NVFP4 experts vs Q4_K_M), and so does the context (32768 vs 16384). Each engine ran once, llama.cpp first.

llama.cpp sweep (llama.cpp's own timings, release build):

| Setup | Code | Writing |
|---|---:|---:|
| no drafter | 121.3 | 117.0 |
| MTP Q8 head n=1 / 2 / 3 | 152.6 / 180.9 / 191.4 | 134.4 / 142.6 / 135.4 |
| MTP Q8 head n=4 / 5 / 6 | 205.4 / 195.7 / 207.0 | 124.3 / 114.7 / 110.2 |
| MTP Q4_0 head n=3 | 204.2 | 143.0 |
| MTP Q8 n=3, default thread pools (vs 1) | 193.2 (191.4) | 136.1 (135.4) |

The thread-pool saving from the laptop (about 9%) does not appear on this desktop. No-drafter row: `base_end`. The first release `base` (104.0 / 101.9) ran right after a cold start.

PR #31156, ported to b13678 (`patches/pr31156_port_b13678.diff`; arenas off while the MoE cache is on), against the same commit built with the same flags. Single pass, not counterbalanced: the clean build ran first, then the PR build. MTP Q8 head, p-min 0:

| n_max | clean code / writing | PR code / writing | change |
|---|---|---|---|
| no drafter | 120.7 / 116.6 | 122.2 / 117.2 | +1.2% / +0.5% |
| 2 | 181.9 / 134.5 | 187.7 / 143.7 | +3.2% / +6.8% |
| 3 | 188.5 / 130.0 | 195.4 / 136.9 | +3.7% / +5.3% |
| 4 | 200.1 / 121.8 | 202.7 / 123.7 | +1.3% / +1.6% |

**No measurable gain.** Graph reuse is almost the same in both builds (server logs, "graphs reused": 2401 vs 2412 at n=3, 2840 vs 2851 at n=2, 6843 vs 6855 without a drafter). So at fixed n, b13678 on CUDA already reuses its graphs. The differences above are within run-to-run noise: the PR build's own start/end no-drafter runs differ by 3.7% (122.2 vs 117.8), and with `base_end` the no-drafter change is -1.9% / -0.7%. The unpatched release gets the same writing numbers (142.6 / 135.4 at n=2 / 3). Draft and accept counts match between builds. The comparable Strix result is the fixed-n=3 control (+4%), not the p-min 0.9 gain (16-22%).

Basalt's own `basalt-bench` (its fixtures, not SPEED-Bench): DFlash 2 conv 258 / struct 468 / prose 201 tok/s, prefill 16K 7,054 tok/s; MTP drafter 254 / 438 / 207; no drafter 142 / 141 / 142. Community preset: 377.8, token-weighted, so mostly the struct fixture (unweighted mean 310). Prefill 7,142 at 16K and 6,964 at 64K.
Not measured: output quality of the NVFP4 pack against Q4_K_M.

## What is ours and what is not

| Item | Whose |
|---|---|
| Rows-per-column table for the 4-row MMVQ rule on gfx1151 + AMD proprietary driver | Ours (measurement and table). Builds on PR #29679 by Makdok (keeps the 4-row rule only at 8 columns, measured on an RX 7900 XTX) and PR #27909 by SimonTeixidor (added the 4-row rule, tuned on a Strix Halo machine) |
| Default-sized draft, batch and HTTP thread pools cost ~9% on this laptop | Ours (measurement only; not checked on other machines) |
| Graph arenas per topology (PR #31156) | **Not ours.** By am17an. Our port to b13171 is a local test to run the MoE, not a proposal |
| Port of PR #31156 to b13678 (`patches/pr31156_port_b13678.diff`) | **Not ours** (am17an's PR); ours is the merge with b13678's MoE cache, for local testing |
| Basalt-Ampere | **Not ours.** dunkman's Ampere fork of KurrynDev13's Basalt-Ada, of jesdga95's Basalt. We only benchmarked the prebuilt release |
| p-min early stop | llama.cpp's own `--spec-draft-p-min`. We measured why it lost here (graph rebuilds) |

## Open questions

- The n=6 rows-table gain was +24% in a first, back-to-back run (12-12, our own build as baseline, table arm always second) and +56% in the counterbalanced rerun against the release. Likely the change of all thread pools to 1 in between; not proven.
- n=7 (8 verify columns) gains about 14% end to end, but llama-bench shows no gain at 8 columns. Possibly the DFlash drafter's own batches; not checked.
- Drafter vs no drafter, the generated text is not identical (1-2 of 40 LiveCodeBench answers match), also on the release build alone. Likely floating-point differences between one-token and batched verify at temperature 0; not proven. Drafter vs drafter comparisons are identical.
- With PR #31156, p-min still trails a replay model of the logged rounds (~72 vs ~80 tok/s code).
- Our MSVC build is a few percent slower than the release at the stock rule; cause not found. The rows-table A/B therefore uses the release as baseline.

## How to reproduce

You need: Windows with MSVC, CMake and Ninja, the Vulkan SDK, Python 3.12 with `requests`, and for grading a Linux or WSL Python 3. Builds and benchmarks run one job at a time; a laptop will throttle or sleep otherwise.

1. **Models.** Put the GGUFs under `$P2_MODELS` (see `bench/paths.py`):
   - `qwen3.8-27b/Qwen3.8-27B-Q4_K_M.gguf`, `qwen3.8-27b/mtp-Qwen3.8-27B-Q8_0.gguf`, `qwen3.8-27b/dflash-Qwen3.8-27B-Q8_0.gguf`
   - `qwen4-35b-a3b/Qwen4-35B-A3B-Q4_K_M.gguf` (or set `P2_MOE_GGUF`), `qwen4-35b-a3b/mtp-Qwen4-35B-A3B-Q8_0.gguf`

   Sources: all three 27B files are from https://huggingface.co/ggml-org/Qwen3.8-27B-GGUF, and the MoE MTP head is from https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF. The MoE target we measured was a Q4_K_M from another local copy, not the ggml-org file; the ggml-org Q4_K_M (3 shards) should behave the same, but our numbers were not measured with it.
2. **Builds.** Put each build in its own folder under `$P2_TOOLS`. See `build/README.md`:
   - `llama.cpp-b13171`: the release b13171 Windows Vulkan binaries.
   - `llama.cpp-b13171-p2vk`: a copy of the release with `ggml-vulkan.dll` rebuilt from b13171 + `patches/rows_table_b13171.diff`.
   - `llama.cpp-b13171-clean` and `llama.cpp-b13171-pr31156`: copies of the release with `llama-server` and its DLLs rebuilt from b13171, and from b13171 + `patches/pr31156_port_b13171.diff`.
   - `llama.cpp-pr-base` and `llama.cpp-pr31156`: full builds of 77026f6 and of the PR head cd9748c.
3. **Prompts.** `python bench/fetch_prompts.py --out <root>/prompts.json --per-cat 8` (SPEED-Bench from Hugging Face; not redistributed here).
4. **Runs.** Each script holds the system awake, rests between configs, stops on battery or a `STOP` file, and skips configs that already have a result file.
   - Rows table, counterbalanced: `python bench/e2e_ab2.py --root <root>`
   - Rows sweep (llama-bench): `python bench/rows_sweep.py <out dir>`; width curve: `python bench/width_bench.py --help`
   - MoE sweep: `python bench/moe_sweep.py <root>`
   - PR #31156: `python bench/pr_ab.py <root> port` (MoE on the port) or `python bench/pr_ab.py <root> 27b` (27B on the PR as-is)
   - Graph reuse off: `python bench/reuse_check.py <root>`
   - LiveCodeBench: download `test6.jsonl` from the `livecodebench/code_generation_lite` dataset, then `python -I bench/lcb_prep.py test6.jsonl <root>/problems.jsonl 40`, `python bench/lcb_run.py --root <root>`, and in Linux/WSL `python3 -I bench/lcb_grade.py <root>`. The grader runs model-written code; run it in a sandbox or a throwaway VM.

The server flags are in `bench/p2_sweep.py` (`COMMON`) and in each script's config list. The core of it:

```
llama-server -m <target.gguf> -ngl 99 -fa on -c 16384 --parallel 1 --jinja \
  --threads 1 --threads-batch 1 --threads-draft 1 --threads-batch-draft 1 --threads-http 1 \
  -md <drafter.gguf> --spec-type draft-dflash|draft-mtp --spec-draft-n-max N --spec-draft-p-min 0
```

Rows table: set `GGML_VK_P2_WIDE_ROWS=0,0,0,0,1,1,2,2` in the server's environment (with the patched `ggml-vulkan.dll`). Values are rows per workgroup by column count from 1; 0 keeps the stock choice.

## Data not included

SPEED-Bench prompts and LiveCodeBench problems are not redistributed; the fetch scripts download them from their sources (see each dataset card for its licence). Generated text is replaced by SHA-256 hashes in `results/`, which is enough to check that two runs produced identical output.

## Licence

MIT (same as llama.cpp). The PR #31156 diff is am17an's work under llama.cpp's licence.

Written with Claude.
