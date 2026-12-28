#!/usr/bin/env python3
"""Apply the X-H1 additions to a separate, clean OpenFugaku source checkout."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import shutil
import subprocess

LAB = Path(__file__).resolve().parents[1] / "emulator"
INDEX = json.loads((LAB / "sources.json").read_text())
PATCH = LAB / "openfugaku.patch"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def destination(root, key):
    path = root / key
    require(not path.is_symlink() and root in path.resolve().parents, f"Invalid path {key}")
    return path


def verify(root, hashes):
    for name, expected in hashes.items():
        f = destination(root, name)
        require(f.is_file() and sha256(f.read_bytes()).hexdigest() == expected,
                f"Unexpected file or revision at {f}")


def prepare(root, check=False, verify_only=False):
    root = root.resolve(strict=True)
    if verify_only:
        verify(root, {**INDEX["patched"], **INDEX["added"]})
        return
    verify(root, INDEX["prior"])
    verify(LAB / "new", INDEX["added"])
    for key in INDEX["added"]:
        require(not destination(root, key).exists(), f"Refusing to replace {key}")
    # The patch contains only the 18 listed text files. Do not accept another tree.
    headers = [s[6:] for s in PATCH.read_text().splitlines() if s.startswith("+++ b/")]
    require(sorted(headers) == sorted(INDEX["patched"]), "Unexpected patch targets")
    subprocess.run(["git", "apply", "--check", str(PATCH)], cwd=root, check=True)
    if check:
        return
    subprocess.run(["git", "apply", str(PATCH)], cwd=root, check=True)
    for key in INDEX["added"]:
        target = destination(root, key)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            with (LAB / "new" / key).open("rb") as source:
                shutil.copyfileobj(source, output)
    verify(root, {**INDEX["patched"], **INDEX["added"]})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout", type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Check the source without editing")
    group.add_argument("--verify", action="store_true", help="Verify a previously prepared tree")
    a = p.parse_args()
    prepare(a.checkout, a.check, a.verify)
    print("OK", INDEX["upstream_revision"], len(INDEX["prior"]), "changes and", len(INDEX["added"]), "new files")
