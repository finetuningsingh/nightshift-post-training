"""Verify files against a pin list: ``python3 -I verify_sha256.py ROOT PINS [--exact]`` where PINS has lines ``<sha256>  <relative path>``.
Exit 1 and print every mismatch or missing file; a path that is absolute or contains ``..`` is refused. ``--exact`` also refuses an empty
list and every file or link below ROOT that PINS does not name, except PINS itself and the Hub downloader's ``.cache/``. Portable (no
sha256sum)."""
import hashlib
import os
import sys


def main(root, pins_file, exact=False):
    bad = []
    pinned = set()
    with open(pins_file) as fh:
        for n, line in enumerate(fh, 1):
            line = line.rstrip("\n")
            if not line.strip():
                continue
            digest, sep, rel = line.partition("  ")
            if not sep or len(digest) != 64 or not rel or rel.startswith("/") or ".." in rel.split("/"):
                bad.append(f"line {n}: malformed or unsafe pin {line[:80]!r}")
                continue
            pinned.add(os.path.normpath(rel))
            path = os.path.join(root, rel)
            if os.path.islink(path) or not os.path.isfile(path):
                bad.append(f"{rel}: missing or not a regular file")
                continue
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 22), b""):
                    h.update(chunk)
            if h.hexdigest() != digest:
                bad.append(f"{rel}: sha256 {h.hexdigest()} != pinned {digest}")
    if exact:
        if not pinned:
            bad.append(f"{pins_file}: no pins")
        for folder, dirs, files in os.walk(root):
            if folder == root and ".cache" in dirs:
                dirs.remove(".cache")
            for name in files + [d for d in dirs if os.path.islink(os.path.join(folder, d))]:
                path = os.path.join(folder, name)
                if os.path.relpath(path, root) not in pinned and os.path.abspath(path) != os.path.abspath(pins_file):
                    bad.append(f"{os.path.relpath(path, root)}: not in the pin list")
    for b in bad:
        print(b, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], exact=sys.argv[3:] == ["--exact"]))
