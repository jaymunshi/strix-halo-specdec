# Builds

All builds are llama.cpp b13171 (88405c1) on Windows, MSVC + Ninja, `GGML_BACKEND_DL=ON`, one compile job.
Each folder under `$P2_TOOLS` starts as a copy of the release b13171 Windows Vulkan binaries; we replace only what we rebuilt.

| Folder | What is rebuilt | From |
|---|---|---|
| `llama.cpp-b13171` | nothing (release) | |
| `llama.cpp-b13171-p2vk` | `ggml-vulkan.dll` (`build_vulkan.cmd`) | b13171 + `patches/rows_table_b13171.diff` |
| `llama.cpp-b13171-clean` | `llama-server.exe` and its DLLs (`build_server.cmd`) | b13171 |
| `llama.cpp-b13171-pr31156` | `llama-server.exe` and its DLLs (`build_server.cmd`) | b13171 + `patches/pr31156_port_b13171.diff` |
| `llama.cpp-pr-base`, `llama.cpp-pr31156` | full build (server, `ggml-vulkan`, `ggml-cpu`), not a release copy | 77026f6, and PR #31156 head cd9748c |

`build_tests.cmd` builds `test-backend-ops` from the patched tree for the MUL_MAT check.

Example:

```
git clone https://github.com/ggml-org/llama.cpp src && cd src && git checkout 88405c1
git apply ..\patches\rows_table_b13171.diff
cd .. && build\build_vulkan.cmd src build-vk
copy build-vk\bin\ggml-vulkan.dll %P2_TOOLS%\llama.cpp-b13171-p2vk\
```
