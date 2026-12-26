# AETHRON — Local Core

A local AI workspace with a branded web interface, local HTTP API, conversation history and lightweight retrieval memory.

## 8 GB constrained profile

This release is configured for an 8 GB host using memory-mapped model weights, a 512-token context, batch size 64, micro-batch size 32, one inference slot, four CPU threads by default and a 384-token response cap. On Windows 11, the supplied WSL2 profile uses a 6 GB memory cap plus 12 GB swap. Native Linux users can configure 12 GB SSD-backed swap with `sudo ./scripts/enable_swap.sh`.

This is a best-effort low-memory configuration, not a speed guarantee. Swap is disk-backed and can make inference very slow. Close other applications and use an SSD. Hardware performance must be verified on the target machine.

## Get the source package

The complete tested source tree is packaged in `source/` as base64 parts because the connected repository writer supports text-file commits. Reassemble and extract it with:

```bash
python scripts/unpack_source.py
```

Then follow the extracted project's `README.md`. Model weights are downloaded separately during setup and are not stored in this repository.

## Install

```bash
sudo apt update
sudo apt install -y git cmake build-essential python3 python3-venv python3-pip curl
chmod +x scripts/unpack_source.py
python scripts/unpack_source.py
```

For Windows 11, install WSL2 Ubuntu first. After extracting the package, run `scripts/configure_wsl_8gb.ps1` from Windows PowerShell and execute `wsl --shutdown` before opening Ubuntu again.

## Important model and licence information

AETHRON's application layer and user experience are maintained as AETHRON. The model weights and patched inference runtime are third-party components. Required provenance and licence notices are included in the extracted source package. The repository does not claim that third-party foundation weights were independently trained by AETHRON.

## Status

The application test suite contains nine passing tests. These tests mock model inference; they do not prove that the 6.16 GB model will load or run at a useful speed on every 8 GB computer. Run the supplied end-to-end smoke test after installation.
