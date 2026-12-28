"""Read-only check of the two local files and their ZIP. Python 3.9+."""
from hashlib import sha256
from pathlib import Path
import json
import stat
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "XH1-2.15-Movie-Menu-SD-R2.zip"
PINS = {
    "ffsys.bin": (2048, "d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693"),
    "ffboot.bin": (51232768, "4fec99f4e660eb388eb8f1d2d729a652e086b795636a51fd294f92a739114724"),
}
UPDATE = "98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0"

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def verify_blob(filename, blob):
    length, digest = PINS[filename]
    require(len(blob) == length, "Wrong size for " + filename)
    require(sha256(blob).hexdigest() == digest, "Wrong SHA-256 for " + filename)

def verify_dir(folder):
    require(folder.is_dir() and not folder.is_symlink(), "Missing local pair directory")
    require({p.name for p in folder.iterdir()} == set(PINS), "Extra or missing startup files")
    for name, (length, _) in PINS.items():
        path = folder / name
        require(path.is_file() and not path.is_symlink(), "Expected a regular file")
        require(path.stat().st_size == length, "Incorrect length for " + name)
        verify_blob(name, path.read_bytes())

def verify_zip(path):
    require(path.is_file() and not path.is_symlink(), "Missing archive")
    with ZipFile(path) as z:
        require(sorted(z.namelist()) == sorted(PINS), "Unexpected, nested or repeated entry")
        for entry in z.infolist():
            name = entry.filename
            require(entry.orig_filename == name and not entry.is_dir(), "Invalid path")
            require(stat.S_ISREG(entry.external_attr >> 16), "Expected a regular file inside the ZIP")
            require(entry.file_size == PINS[name][0], "Wrong uncompressed size")
            verify_blob(name, z.read(entry))  # Also checks ZIP CRC.

def verify_release(root=ROOT):
    verify_dir(root / "SD-card")
    archive = root / ARCHIVE
    verify_zip(archive)
    manifest = json.loads((root / "manifest.json").read_text())
    require((manifest["model"], manifest["version"]) == ("X-H1", "2.15"), "Wrong target")
    require(manifest["physical_verified"] is False and manifest["rom_startup_verified"] is False,
            "Unexpected test status")
    require(manifest["revision"] == 2 and manifest["shortcut_key"] == 7, "Unexpected revision")
    require(manifest["changed_bytes"] == 374 and manifest["preset_ids"] == [18,1,10,14],
            "Incorrect build description")
    require(manifest["update_sha256"] == UPDATE, "Unexpected firmware input")
    expected = {k: {"bytes": size, "sha256": digest} for k,(size,digest) in PINS.items()}
    require(manifest["sd_files"] == expected, "Wrong manifest content")
    require(manifest["archive"]["filename"] == ARCHIVE
            and manifest["archive"]["sha256"] == sha256(archive.read_bytes()).hexdigest()
            and manifest["archive"]["bytes"] == archive.stat().st_size, "Archive differs from manifest")
    print("PASS  X-H1 2.15 R2 • both local startup files and both ZIP entries match")
    print("      No physical startup verified.")

if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("Usage: python3 -B tools/release_check.py")
    verify_release()
