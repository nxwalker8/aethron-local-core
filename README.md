# AETHRON — Local Core

AETHRON is a locally operated AI workspace with a branded web interface, a local HTTP API, conversation history and lightweight retrieval memory. The application layer and runtime configuration are versioned here; model weights are downloaded separately during setup and are never committed to Git.\n\n**Documentation website:** https://aethron-local-core-docs-nxwalker8-6483.vercel.app

## 8 GB constrained profile

The default runtime is tuned for an 8 GB host:
- Memory-mapped model weights (no explicit memory locking).
- 512-token context.
- Prompt batch 64 and micro-batch 32.
- One parallel request.
- Four CPU threads by default.
- 384-token default response cap.

The weight file is 6.16 GB (about 5.74 GiB). On Windows 11, use the WSL2 configuration helper, which caps WSL at 6 GB RAM and configures 12 GB swap. On native Linux, you can enable 12 GB swap with `sudo ./scripts/enable_swap.sh`. Keep at least 20 GB free on an SSD and close other applications.

**Performance honesty:** this is a best-effort constrained configuration, not a speed guarantee. Swap is much slower than RAM. Depending on the CPU, storage, operating system and background memory use, model startup or generation may be slow or fail. The end-to-end smoke test must pass on the target computer.

## Requirements

- 64-bit Ubuntu Linux or Windows 11 with WSL2 Ubuntu.
- 8 GB RAM minimum target; an SSD is strongly preferred.
- At least 20 GB free disk space.
- Internet for the one-time 6.16 GB model download and runtime source checkout.
- CMake, C++ compiler, Git and Python 3.10+.

## Install — Ubuntu / native Linux

```bash
sudo apt update
sudo apt install -y git cmake build-essential python3 python3-venv python3-pip curl
git clone https://github.com/nxwalker8/aethron-local-core.git
cd aethron-local-core
chmod +x scripts/setup_linux.sh scripts/enable_swap.sh start_aethron.sh
./scripts/setup_linux.sh
# Optional, recommended on a native 8 GB Linux system with no swap:
sudo ./scripts/enable_swap.sh
./start_aethron.sh
```

Open http://127.0.0.1:5000 for documentation and http://127.0.0.1:5000/app for chat.

## Install — Windows 11 / WSL2

1. In Administrator PowerShell: `wsl --install -d Ubuntu`.
2. Clone this repository inside Ubuntu's Linux home directory, not under `/mnt/c`.
3. In Windows PowerShell, write the WSL2 resource profile to your Windows user profile:

   ```powershell
   @'
   [wsl2]
   memory=6GB
   swap=12GB
   processors=4
   localhostForwarding=true
   '@ | Set-Content "$env:USERPROFILE\.wslconfig" -Encoding ascii
   wsl --shutdown
   ```
4. Reopen Ubuntu, then run the Linux installation steps above. The optional `scripts/configure_wsl_8gb.ps1` helper performs the same configuration and backs up an existing file.

The WSL helper backs up an existing `.wslconfig` before writing a 6 GB WSL memory cap, 12 GB swap and 4 processor limit. Windows itself may become memory-constrained while inference is active; close other applications.

## Configuration

| Variable | Default | Purpose |
|---|---:|---|
| `AETHRON_CTX_SIZE` | `512` | Context tokens |
| `AETHRON_BATCH_SIZE` | `64` | Prompt batch |
| `AETHRON_UBATCH_SIZE` | `32` | Micro-batch |
| `AETHRON_THREADS` | `4` | CPU threads |
| `AETHRON_MAX_TOKENS` | `384` | Response token cap |
| `AETHRON_INFERENCE_URL` | `http://127.0.0.1:8080` | Local inference endpoint |
| `AETHRON_DB_PATH` | `data/aethron.sqlite3` | Local database |

## API

- `GET /health` — application health.
- `GET /api/status` — inference connectivity and local counts.
- `POST /api/chat` — JSON body `{"prompt":"Hello AETHRON"}`.
- `GET /api/history` — recent local conversations.
- `POST /api/feedback` — JSON body `{"id":"…","rating":1}` or `-1`.

Positive feedback adds an interaction to lexical retrieval memory. It does not train or modify model weights.

## Tests

```bash
python -m unittest discover -s tests -v
python scripts/smoke_test.py
```

Unit tests mock inference. The smoke test requires the real model server to be running and exercises a complete local request.

## Third-party notices

AETHRON's interface and application layer are maintained as AETHRON. The model weights and patched inference runtime are third-party components. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The project does not claim that third-party foundation weights were independently trained by AETHRON. Required attribution and licence notices are retained.

## Security and limitations

- Services bind to localhost by default; do not expose them publicly without authentication, TLS, rate limiting and a security review.
- Conversation history and retrieval memory are stored locally in SQLite.
- Memory is lexical retrieval, not neural memory.
- Tool execution, arbitrary code execution, web browsing, voice, cloud sync and public multi-user accounts are not included in this local-core release.
