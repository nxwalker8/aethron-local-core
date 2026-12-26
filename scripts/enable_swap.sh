#!/usr/bin/env bash
set -euo pipefail
SIZE_GB="${AETHRON_SWAP_GB:-12}"
SWAPFILE="${AETHRON_SWAPFILE:-/swapfile-aethron}"
if [[ "$EUID" -ne 0 ]]; then echo "Run with sudo: sudo ./scripts/enable_swap.sh" >&2; exit 1; fi
if ! [[ "$SIZE_GB" =~ ^[0-9]+$ ]] || (( SIZE_GB < 4 || SIZE_GB > 24 )); then echo "AETHRON_SWAP_GB must be between 4 and 24." >&2; exit 1; fi
if swapon --show=NAME --noheadings | grep -Fxq "$SWAPFILE"; then echo "$SWAPFILE is already active."; exit 0; fi
if [[ -e "$SWAPFILE" ]]; then echo "$SWAPFILE exists but is not active; inspect it manually." >&2; exit 1; fi
FREE_KB="$(df -Pk "$(dirname "$SWAPFILE")" | awk 'NR==2 {print $4}')"
NEEDED_KB=$((SIZE_GB * 1024 * 1024))
if (( FREE_KB < NEEDED_KB + 1048576 )); then echo "Not enough free disk space for ${SIZE_GB} GiB swap plus 1 GiB reserve." >&2; exit 1; fi
fallocate -l "${SIZE_GB}G" "$SWAPFILE" || dd if=/dev/zero of="$SWAPFILE" bs=1M count=$((SIZE_GB * 1024)) status=progress
chmod 600 "$SWAPFILE"
mkswap "$SWAPFILE"
swapon "$SWAPFILE"
if ! grep -Fq "$SWAPFILE none swap sw 0 0" /etc/fstab; then printf '%s\n' "$SWAPFILE none swap sw 0 0" >> /etc/fstab; fi
echo "Enabled ${SIZE_GB} GiB swap at $SWAPFILE. Confirm with: swapon --show"
