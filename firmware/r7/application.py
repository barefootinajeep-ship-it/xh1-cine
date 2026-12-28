"""Build a sparse Movie Mode overlay for the offline 2.15 simulator.

Only the original application is read. The output is a sequence of
[offset, original bytes, changed bytes] understood by cine14. No camera
image, firmware updater or boot files are written.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import badges
import mode_data
from mode_data import need, p32

HERE = Path(__file__).resolve().parent
ORIGINAL = 'fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0'
UI_TEXT = 0xe78940
SETTINGS = 0x10ecf40
OPTIONS = 0x10ec800
CAPTIONS = 0x10ec840
IDS = (0, 1, 5, 2, 3, 4)
SITES = {
    'select_movie': (0x172c4dc, 'f04f2de9'),
    'display_resolution': (0x1737814, 'a83b00e3'),
    'allowed_fps': (0x17421c0, '0d0055e3'),
    'allowed_mbps': (0x1742288, '030055e3'),
    'captions': (0x157ac44, '020093e7'),
    'confirm': (0x1712f28, '0f00ace8'),
}
SYMBOLS = {
    'native_value': 0x1734e7c,
    'native_set': 0x172c4dc,
    'cine_selected': mode_data.CODE + 4,
    'lookup_done': 0x173a71c,
    'available_done': 0x17485cc,
}


def compile_ui():
    linker = os.environ.get('RUST_LLD') or shutil.which('rust-lld')
    need(linker, 'Set RUST_LLD to rust-lld')
    lines = ['ENTRY(select_movie)']
    lines += [f'{name} = {addr:#x};' for name, addr in SYMBOLS.items()]
    lines += ['SECTIONS {', f'.text {UI_TEXT:#x} : {{ *(.text) }}']
    for name, (addr, _) in sorted(SITES.items(), key=lambda x: x[1][0]):
        lines += [f'.ui_{name} {addr:#x} : {{ *(.ui_{name}) }}',
                  f'resume_{name} = {addr+4:#x};']
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / 'ui.ld').write_text('\n'.join(lines + ['}']) + '\n')
        subprocess.run(['clang', '-target', 'armv7-none-eabi', '-c',
                        str(HERE / 'movie_ui.S'), '-o', 'ui.o'], cwd=d, check=True)
        subprocess.run([str(Path(linker).resolve()), '-flavor', 'gnu', '-m', 'armelf',
                        '-T', 'ui.ld', '--nmagic', '-o', 'ui.elf', 'ui.o'], cwd=d, check=True)
        parts = list(mode_data.sections((d / 'ui.elf').read_bytes()))
    remaining = dict(SITES)
    changes = []
    for name, addr, data in parts:
        if name == '.text':
            need(addr == UI_TEXT and addr + len(data) <= 0xe79000, 'UI code space')
            changes.append((addr, bytes(len(data)), data))
        else:
            need(name.startswith('.ui_') and len(data) == 4 and data[3] == 0xea, name)
            site, expected = remaining.pop(name[4:])
            need(site == addr, name)
            changes.append((addr, bytes.fromhex(expected), data))
    need(not remaining and len(changes) == len(SITES)+1, 'missing selector code')
    return changes


def selector(image):
    # The first two strings occupy fixed slots. The rate badge, parent
    # label and footer use f7c, f7d and f7e. Bitrate uses Fuji's own text.
    edits = mode_data.ui_text(image, ('4K 2.39:1', '24P', '4K 2.39:1 24P', '3824 x 1600'))
    row = struct.pack('<12I', 0xdb9, 0xf7d, badges.FORMAT, 0xf7e, *([0]*8))
    for addr, table, loc, step, entry in (
            (0xf71524, 0xf686c8, OPTIONS, 8, p32(5) + p32(0)),
            (0xf71528, 0xfa0320, CAPTIONS, 48, row)):
        stock = image[table:table+5*step]
        data = stock[:2*step] + entry + stock[2*step:]
        if step == 8:
            data += p32(0x7ffffffe) + p32(0)
            need(struct.unpack('<14I', data)[::2] == IDS+(0x7ffffffe,), 'format order')
        edits.extend(((addr, p32(table), p32(loc)), (loc, bytes(len(data)), data)))
    return edits


def get_image(base):
    image = Path(base).read_bytes()
    need(sha256(image).hexdigest() == ORIGINAL, 'expected the original local X-H1 2.15 application')
    return image


def validate(image, result):
    need(len(image) == len(result), 'application size')
    for a, b in ((0, 0x40000), (0xf746b8, 0xf746e8), (0xf686c8, 0xf686f8),
                 (0xfa0320, 0xfa0410), (0x1bd7850, 0x1bd7f98), (0x1cf385c, 0x1cf3894),
                 (0x1bc2880, 0x1bc2b00), (0x1bc5048, 0x1bc5198),
                 (0x1c2e608, 0x1c2e608+28*71),
                 (0x1cf9690, 0x1cf9690+26*1152), (SETTINGS, SETTINGS+32)):
        need(image[a:b] == result[a:b], f'original region {a:#x}')
    need(result[SETTINGS:SETTINGS+32] == bytes(32), 'unexpected startup settings')
    need(struct.unpack_from('<2I', result, 0xf71524) == (OPTIONS, CAPTIONS), 'resolution tables')
    need(struct.unpack_from('<14I', result, OPTIONS)[::2] == IDS+(0x7ffffffe,), 'selector')
    for i, uid in enumerate(IDS):
        if uid == 5:
            continue
        pos = CAPTIONS + 48*i
        orig = 0xfa0320 + 48*uid
        need(result[pos:pos+48] == image[orig:orig+48], 'stock captions changed')
    for key in ('CINE FORMAT', 'BASE MOVIE MODE'):
        need(key.encode('utf-16le') not in result, 'obsolete popup label')


def apply(image, patches):
    out = bytearray(image)
    previous = 0x40000
    for at, old, new in patches:
        need(at >= previous and 0 < len(old) == len(new) and image[at:at+len(old)] == bytes(old),
             f'bad application field at {at:#x}')
        out[at:at+len(new)] = bytes(new)
        previous = at + len(old)
    validate(image, out)
    return out


def sparse(fields):
    for base, old, new in sorted(fields):
        changed = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]
        if not changed:
            continue
        first = last = changed[0]
        for i in changed[1:]:
            if i > last+5 or i-first >= 64:
                yield [base+first, list(old[first:last+1]), list(new[first:last+1])]
                first = i
            last = i
        yield [base+first, list(old[first:last+1]), list(new[first:last+1])]


def build(base):
    image = get_image(base)
    edits = sorted(selector(image) + badges.changes(image) + compile_ui() +
                   mode_data.compile_profile() + mode_data.profile_tables(image))
    result = apply(image, edits)
    # Prohibit all R6 sensor and rate changes, including timing helper indirections.
    for a, z in ((0x1a71000,0x1a85000),(0x1d027c0,0x1d03000),(0x1cf385c,0x1cf385c+118*56),
            (0x18d5000,0x18dca10),(0x18dca24,0x18e2000),(0x1925960,0x1925964),
            (0x1925a40,0x1925a44),(0x30dbe00,0x30dbe38),(0x2a00170,0x2a00174),
            (0x157ac48,0x157ac54)):
        need(result[a:z]==image[a:z],f'changed stock timing or badge at {a:#x}')
    overlay = list(sparse(edits))
    need(apply(image, overlay) == result, 'sparse round trip')
    return overlay, sha256(result).hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('overlay', type=Path, help='new .json file or file to compare')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    need(args.overlay.suffix == '.json', 'only .json overlays are supported')
    overlay, digest = build(args.original)
    encoded = json.dumps(overlay, separators=(',', ':')) + '\n'
    if args.verify:
        need(args.overlay.read_text() == encoded, 'different offline overlay')
    else:
        with args.overlay.open('x') as stream:
            stream.write(encoded)
    print(json.dumps(dict(virtual_only=True, image=digest, sections=len(overlay),
                          changed_bytes=sum(x != y for _, a, b in overlay for x,y in zip(a,b)),
                          overlay_sha256=sha256(encoded.encode()).hexdigest())))
