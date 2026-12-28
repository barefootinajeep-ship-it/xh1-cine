"""Build or check an X-H1 2.15 movie menu in an ordinary local directory.

Input is the owner's matching, unmodified OpenFugaku startup pair.
Only application menu resources are edited. No camera API is used.
"""

from hashlib import sha256
import json
from pathlib import Path
import struct
import sys


NAMES = ("ffsys.bin", "ffboot.bin")
STOCK = (
    (2048, "d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693"),
    (51232768, "fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0"),
)

# X-H1 2.15 Movie Setting page in the stock full image.
PARENT = 0xF746B8
LINKS = PARENT + 20
KEYS = 0xF518F0
TEXT = 0xF3FFE8
ROWS = 28
KEY_SIZE = 8
TEXT_SIZE = 48

# Empty aligned space immediately following the application image section.
# Its lifetime has only been checked during the tested virtual sessions.
PAGE = 0x10EC800
SIZE = 0x800
LABELS = PAGE + 0xF0
ROW = PAGE + 0x690
VALUES = PAGE + 0x6B0
LIST = PAGE + 0x7A0

SHORTCUT_KEY = 7
TITLE = 0x544  # SELECT CUSTOM SETTING in the stock English bank.
PROPERTY = 0x21A  # UI_SETP_MOVIE_PIXEL_MODE
# Native preset IDs paired with existing full-width popup messages.
PRESETS = ((18, 0xAFA), (1, 0xAF6), (10, 0xAF9), (14, 0xDC3))


def need(condition, description):
    if not condition:
        raise ValueError(description)


def read(path, size):
    need(path.is_file() and not path.is_symlink(), "Expected a regular file")
    need(path.stat().st_size == size, "Incorrect file size for " + path.name)
    return path.read_bytes()


def digest(value):
    return sha256(value).hexdigest()


def words(*items):
    return struct.pack("<%dI" % len(items), *items)


def pair(src):
    buffers = []
    for name, (length, expected) in zip(NAMES, STOCK):
        data = read(src / name, length)
        need(digest(data) == expected, "An exact stock 2.15 startup pair is required")
        buffers.append(data)
    return buffers


def build(boot):
    need(digest(boot) == STOCK[1][1], "Refusing unknown application image")
    need(boot[LINKS:LINKS+8] == words(KEYS, TEXT), "Unexpected original movie lists")
    need(boot[PAGE:PAGE+SIZE] == bytes(SIZE), "Menu space is not empty")

    keys = boot[KEYS:KEYS+(ROWS+1)*KEY_SIZE]
    labels = boot[TEXT:TEXT+(ROWS+1)*TEXT_SIZE]
    key_end = words(0x7FFFFFFE, 0)
    label_end = b"\xff" * TEXT_SIZE
    need(keys.endswith(key_end) and labels.endswith(label_end), "Unexpected page structure")
    original = {k for k, _ in struct.iter_unpack("<II", keys[:-KEY_SIZE])}
    need(len(original) == ROWS and SHORTCUT_KEY not in original, "Menu key collision")
    need(len(set(k for k, _ in PRESETS)) == len(PRESETS), "Repeated preset ID")

    parts = (
        (PAGE, keys[:KEY_SIZE] + words(SHORTCUT_KEY, ROW) + keys[KEY_SIZE:]),
        (LABELS, labels[:TEXT_SIZE] + words(0x5CD, TITLE) + bytes(40) + labels[TEXT_SIZE:]),
        (ROW, words(0x46, PROPERTY, 8, 0, PARENT, LIST, VALUES, 0x78)),
        (VALUES, b"".join(words(0, 0, msg) + bytes(36) for _, msg in PRESETS) + label_end),
        (LIST, b"".join(words(mode, 0) for mode, _ in PRESETS) + key_end),
    )
    out = bytearray(boot)
    end = PAGE
    for addr, data in parts:
        need(end <= addr and addr + len(data) <= PAGE+SIZE, "Table overlap or overflow")
        end = addr + len(data)
        out[addr:end] = data
    out[LINKS:LINKS+8] = words(PAGE, LABELS)
    return bytes(out)
