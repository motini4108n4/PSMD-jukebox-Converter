"""Remove absolute compiler source paths from copies of the reviewed audio binaries.

This preserves each NUL-terminated string's byte length and changes no code.
The input directory is read-only. The destination must not exist.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--review-rebuild", action="store_true",
                        help="Allow separately rebuilt toolchain output for local review")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    original = json.loads((root / "source-audio-runtime.lock.json").read_text())
    expected = json.loads((root / "audio-runtime.lock.json").read_text())
    if args.destination.exists():
        raise FileExistsError("Destination must be new")
    outputs = {}
    for name, digest in original.items():
        data = (args.source / name).read_bytes()
        if not args.review_rebuild and sha(data) != digest:
            raise ValueError("Input hash mismatch: " + name)
        def replace(match):
            full = match.group()
            basename = full.rsplit(b"/", 1)[-1]
            prefix_length = len(full) - len(basename)
            if prefix_length < 5:
                return full
            return b"src/" + b"_" * (prefix_length - 5) + b"/" + basename
        data = re.sub(rb"[A-Za-z]:/[^\x00\r\n]*?\.(?:c|h)(?=\x00)", replace, data)
        if not args.review_rebuild and sha(data) != expected[name]:
            raise ValueError("Output hash mismatch: " + name)
        outputs[name] = data
    args.destination.mkdir(parents=True)
    for name, data in outputs.items():
        (args.destination / name).write_bytes(data)
    if args.review_rebuild:
        (args.destination / "review-hashes.json").write_text(
            json.dumps({name: sha(data) for name, data in outputs.items()}, indent=2) + "\n")


if __name__ == "__main__":
    main()
