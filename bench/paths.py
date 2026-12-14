"""Where the llama.cpp builds and the models live. Set these for your machine.

P2_TOOLS:  folder that holds one subfolder per llama.cpp build (see build/README.md for the names).
P2_MODELS: folder that holds the GGUF files, in subfolders qwen3.8-27b/ and qwen4-35b-a3b/.
P2_MOE_GGUF: optional, full path of the 35B-A3B target GGUF if it is named differently.
"""
import os
import sys

TOOLS = os.environ.get("P2_TOOLS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
MODELS = os.environ.get("P2_MODELS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models"))
EXE = ".exe" if sys.platform == "win32" else ""


def tool(build, name="llama-server"):
    """Path of a binary in one build folder, e.g. tool("llama.cpp-b13171")."""
    return os.path.join(TOOLS, build, name + EXE)


MOE_DIR = os.path.join(MODELS, "qwen4-35b-a3b")
MOE_GGUF = os.environ.get("P2_MOE_GGUF", os.path.join(MOE_DIR, "Qwen4-35B-A3B-Q4_K_M.gguf"))
