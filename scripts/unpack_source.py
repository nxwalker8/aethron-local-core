#!/usr/bin/env python3
"""Reassemble and extract the AETHRON source package committed in source/."""
from __future__ import annotations
import argparse
import base64
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", default="aethron-source")
    args = parser.parse_args()
    parts = sorted(SOURCE.glob("part-*.b64"))
    if len(parts) != 8:
        raise SystemExit(f"Expected 8 source parts; found {len(parts)}.")
    encoded = "".join(p.read_text(encoding="ascii").strip() for p in parts)
    archive = base64.b64decode(encoded, validate=True)
    destination = (ROOT / args.destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    import io
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tf:
        root = destination
        for member in tf.getmembers():
            target = (root / member.name).resolve()
            if root != target and root not in target.parents:
                raise SystemExit("Unsafe path detected in source archive.")
        tf.extractall(destination, filter="data")
    print(f"Extracted AETHRON source to {destination}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
