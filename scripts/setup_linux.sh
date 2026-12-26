#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
for command in git cmake c++ python3 curl sha256sum; do
  command -v "$command" >/dev/null 2>&1 || { echo "Missing prerequisite: $command"; exit 1; }
done
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt huggingface_hub
mkdir -p vendor/upstream-assets/runtime models
WEIGHTS="$ROOT/models/aethron.gguf"
EXPECTED="fd6c4ab8bad7bd626b70c14fe139818b2501c54ced96130672afc01aed8ec079"
export AETHRON_ROOT="$ROOT"
python - <<'PY'
from huggingface_hub import hf_hub_download
from pathlib import Path
import os, shutil
root = Path(os.environ["AETHRON_ROOT"])
assets = root / "vendor" / "upstream-assets"
assets.mkdir(parents=True, exist_ok=True)
files = ["runtime/llama-cpp-explicit-post.patch", "runtime/llama-cpp-base-commit.txt"]
if not (root / "models" / "aethron.gguf").is_file():
    print("Downloading model weights (6.16 GB); this is a one-time download...")
    files.insert(0, "loyal-6gb.gguf")
for filename in files:
    downloaded = hf_hub_download(repo_id="LoyalAI/loyal-6gb", filename=filename, local_dir=assets)
    if filename == "loyal-6gb.gguf":
        shutil.copy2(downloaded, root / "models" / "aethron.gguf")
PY
PATCH="$ROOT/vendor/upstream-assets/runtime/llama-cpp-explicit-post.patch"
COMMIT_FILE="$ROOT/vendor/upstream-assets/runtime/llama-cpp-base-commit.txt"
[[ -s "$PATCH" && -s "$COMMIT_FILE" && -s "$WEIGHTS" ]] || { echo "Required model or runtime assets are missing."; exit 1; }
ACTUAL="$(sha256sum "$WEIGHTS" | awk '{print $1}')"
[[ "$ACTUAL" == "$EXPECTED" ]] || { echo "Model checksum mismatch; refusing to install."; exit 1; }
PINNED="$(tr -d '\r\n' < "$COMMIT_FILE")"
[[ "$PINNED" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid pinned runtime commit."; exit 1; }
if [[ ! -d vendor/llama.cpp/.git ]]; then git clone https://github.com/ggml-org/llama.cpp.git vendor/llama.cpp; fi
git -C vendor/llama.cpp fetch --all --tags
git -C vendor/llama.cpp checkout "$PINNED"
git -C vendor/llama.cpp reset --hard "$PINNED"
git -C vendor/llama.cpp clean -fd
git -C vendor/llama.cpp apply --check "$PATCH"
git -C vendor/llama.cpp apply "$PATCH"
cmake -S vendor/llama.cpp -B vendor/llama.cpp/build -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=OFF -DLLAMA_BUILD_SERVER=ON
cmake --build vendor/llama.cpp/build --config Release -j1 --target llama-server
[[ -x vendor/llama.cpp/build/bin/llama-server ]] || { echo "Inference server build failed."; exit 1; }
echo "AETHRON setup complete. Low-memory defaults: 512 context, batch 64, micro-batch 32, one request slot."
echo "Configure SSD-backed swap before launching on constrained hardware."
