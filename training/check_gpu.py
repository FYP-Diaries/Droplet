"""Checks that the lab PC is ready to fine-tune Droplet's assistant.

Run inside the training environment:  python training/check_gpu.py
Every line should say OK. Fix the first line that says FAIL before going on.
Ollama is only needed on the computer that serves the model, not for training.
"""

import shutil
import subprocess


def ok(label: str, good: bool, detail: str = "") -> None:
    print(f"{'OK  ' if good else 'FAIL'} {label}{f' ({detail})' if detail else ''}")


try:
    import torch

    ok("PyTorch installed", True, torch.__version__)
    ok("CUDA visible to PyTorch", torch.cuda.is_available())
    if torch.cuda.is_available():
        name = torch.cuda.get_device_name(0)
        total_gb = torch.cuda.get_device_properties(0).total_memory / 1024**3
        ok("GPU found", True, f"{name}, {total_gb:.1f} GB")
        ok("bf16 supported (needed for Qwen3.5 LoRA)", torch.cuda.is_bf16_supported())
        free, _ = torch.cuda.mem_get_info()
        ok("At least 11 GB free for the 4B fine-tune (2B needs 6)", free / 1024**3 >= 11, f"{free / 1024**3:.1f} GB free")
except ImportError:
    ok("PyTorch installed", False, "pip install torch with the CUDA build first")

try:
    import unsloth  # noqa: F401

    ok("Unsloth installed", True)
except Exception as exc:  # Unsloth raises if the GPU setup is wrong
    ok("Unsloth installed", False, str(exc)[:120])

ollama = shutil.which("ollama")
print("Ollama:", "found" if ollama else "not installed (fine on the lab PC)")
if ollama:
    listed = subprocess.run([ollama, "list"], capture_output=True, text=True).stdout
    for tag in ("qwen3.5:2b", "qwen3-embedding:0.6b"):
        ok(f"Ollama has {tag}", tag in listed)
    running = subprocess.run([ollama, "ps"], capture_output=True, text=True).stdout.strip().splitlines()
    ok("No model loaded in Ollama (run `ollama stop <name>` before training)", len(running) <= 1)