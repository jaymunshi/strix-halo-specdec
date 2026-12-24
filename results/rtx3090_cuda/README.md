# RTX 3090 (CUDA) results

Desktop: RTX 3090 24 GB (350 W), i9-13900KF, 32 GB DDR5-4800, Windows 11, NVIDIA driver 621.01 (CUDA 13.5).
Model: Qwen4-35B-A3B. llama.cpp uses the ggml-org Q4_K_M (3 shards) with the ggml-org MTP heads. Basalt-Ampere uses the official NVFP4 `.basalt` pack.
Same method as the Strix Halo runs: 16 SPEED-Bench prompts (8 code, 8 writing), up to 512 tokens, temperature 0, one slot, thinking off, median tok/s.

| Folder | What | Script |
|---|---|---|
| `sweep/release_*` | llama.cpp b13678 release (win-cuda-13.5-x64): no drafter, MTP Q8 head n=1..6, Q4 head n=3, thread pools default vs 1 | `bench/sweep_3090.py <root> <llama dir> release` |
| `sweep/clean_*`, `sweep/pr31156_*` | b13678 built from source with and without `patches/pr31156_port_b13678.diff`, same flags (`build/build_cuda.cmd`) | `bench/sweep_3090.py <root> <dir> clean short` |
| `same_prompts/` | the same 16 prompts through each engine's OpenAI-compatible server, decode tok/s timed from the stream (first to last token) by one script | `bench/xbench.py`, driven by `bench/xbench_run.ps1` |
| `basalt/` | `basalt-bench -t conv,struct,prose -p 16384 --seed 1 -- --kv int8 --ple-io direct --max-context 32768`, and with `--drafter mtp` and `--spec 0` | Basalt-Ampere v0.10.0-ampere.2 prebuilt |

`sweep/*.json` take speeds and draft counts from llama.cpp's own timings. `same_prompts/*.json` hold per-prompt token counts, decode tok/s and a SHA-256 of each reply.
For a cross-check, llama.cpp + MTP Q4 n=3 measured 204.2 / 143.0 from its own timings and 201.7 / 142.5 through `xbench.py`.

Windows note: WDDM charges GPU allocations to commit (RAM + page file). With the default system-managed page file (about 1.6 GB, commit limit 33 GB) Basalt stopped while loading, with "RAM ran out loading", and the llama.cpp MTP runs reached 39/39 GB. A fixed 32 GB page file (commit limit 63.7 GB) fixed both.
