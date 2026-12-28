"""Run isolated movie UI and recorder regression checks on the assembled ARM code.

The simulator handles the end-to-end menu and recording tests separately.
These tests inject inputs directly into an independent offline interpreter.
"""
from hashlib import sha256
from itertools import product
import json
import random
import struct
import sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_LR, UC_ARM_REG_PC,
                                UC_ARM_REG_SP, UC_ARM_REG_CPSR)
from application import SITES, SYMBOLS, SETTINGS, get_image, apply
from mode_data import need, p32
from recorder_tests import arithmetic, counter, selector

SP = 0x3402000
FP = SP+0x400
OUT = SP+0x500
ROWS = (0xf71510, 0xf52118, 0xf489c8)
PARENT = 0xf746b8
STATE = 0x20bb394
MESSAGE = 0x1377208
MENU_ROW = 0x12e92d4
REGISTERS = [UC_ARM_REG_R0+i for i in range(13)] + [
    UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_CPSR, UC_ARM_REG_PC]


def u32(vm, addr):
    return int.from_bytes(vm.mem_read(addr, 4), 'little')


def menu(image):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0, 0x3100000)
    cpu.mem_write(0, image)
    cpu.mem_protect(0, 0x3100000, UC_PROT_READ | UC_PROT_EXEC)
    cpu.mem_protect(SETTINGS & ~4095, 4096, UC_PROT_READ | UC_PROT_WRITE)
    cpu.mem_map(0x3400000, 0x4000)
    rr = random.Random(0x215)
    totals = {}

    def invoke(name, inputs, stop=None, skip=()):
        pc = SITES[name][0]
        end = pc+4 if stop is None else stop
        i = totals.get(name, 0)
        reg = [rr.getrandbits(32) for _ in range(13)] + [SP, 0x6040, 0x13 | ((i%32)<<27), pc]
        for k, val in inputs.items():
            reg[k] = val
        cpu.reg_write(UC_ARM_REG_CPSR, reg[15])
        for r, val in zip(REGISTERS, reg):
            cpu.reg_write(r, val)
        cpu.emu_start(pc, end, count=160)
        now = [cpu.reg_read(r) for r in REGISTERS]
        reg[16] = end
        diff = [(k, hex(a), hex(b)) for k, (a,b) in enumerate(zip(reg, now))
                if k not in skip and a != b]
        need(not diff, f'{name} changed unexpected registers {diff}')
        totals[name] = i+1
        return now

    # Make no menu notification disappear. Preserve ip writeback, the
    # original 16 message bytes, NZCVQ and all visible registers.
    fields = [(0x219, 1), (0x21a, 14), (0x21b, 0), (0x21b, 1), (0x21b, 5),
              (0x21b, 0x105), (0x21d, 1), (0x21d, 5), (0x220, 2), (0x220, 0),
              (0x221, 6), (0x221, 0), (0x218, 1), (0x21c, 1), (0x4c0, 0), (0x121b, 5)]
    for event, (prop, val), row, preview, status, speed, variant in product(
            (1, 2, 3, 5, 9, 0x8045, 0x10001), fields, ROWS+(PARENT, 0xf498f0, 0x10ece90),
            (0, 1), (0, 0xf7d), (0, 6), (0, 1, 2)):
        data = [0x2c if variant!=1 else 3, prop, val, 0xf000 if variant!=2 else 0xf002]
        cpu.mem_write(OUT, b'_'*24)
        cpu.mem_write(MESSAGE, p32(event))
        cpu.mem_write(MENU_ROW, p32(row))
        cpu.mem_write(STATE+0x52, bytes([speed]))
        before = [preview, status, 0, 0, 0, 0, 18, 12]
        cpu.mem_write(SETTINGS, struct.pack('<8I', *before))
        values = dict(enumerate(data))
        values[12] = OUT
        after = invoke('confirm', values, skip=(12,))
        need(after[12] == OUT+16 and cpu.mem_read(OUT,24) == struct.pack('<4I', *data)+b'_'*8,
             'native message mismatch')
        if event == 1 and variant == 0 and prop in (0x219, 0x21a, 0x21b, 0x21d, 0x220, 0x221):
            active = (row in ROWS and preview == 1 and speed == 6 and
                      (prop,val) in ((0x21b,5), (0x21d,1), (0x220,2)))
            if active:
                before[1], before[7] = 0xf7d, 18
            else:
                before[0], before[1], before[6], before[7] = 0, 0, 255, 255
        need(cpu.mem_read(SETTINGS,32) == struct.pack('<8I', *before), 'commit mismatch')

    for caller, row, preview, status, prop in product(
            (0x15c2f04, 0x15c6eb0, 0x172f120, 0x15c6eb4), ROWS+(PARENT,0xf498f0),
            (0, 1), (0, 0xf7d), (0x4c0, 0x21b, 0x21a, 0x221)):
        cpu.mem_write(MENU_ROW, p32(row))
        before = [preview, status, 0, 0, 0, 0, 18, 12]
        cpu.mem_write(SETTINGS, struct.pack('<8I', *before))
        local = caller in (0x15c2f04,0x15c6eb0) and row in ROWS+(PARENT,)
        if local and prop == 0x21b and not preview:
            # Both full-profile helper calls are exercised by the whole application tests.
            stop = SYMBOLS['native_value']
            expected = [0x21a, 5]
        else:
            stop = None
            expected = [0x21a,14] if local and prop == 0x21b else [prop,5]
        if local and prop == 0x4c0:
            before[0], before[6] = int(status == 0xf7d), 12
        result = invoke('select_movie', {0:prop,1:5,14:caller}, stop,
                        skip=(0,1,2,3,12,13,14,15))
        need(result[:2] == expected, 'wrong property translation')
        need(result[13] == SP-(48 if stop else 36), 'stack mismatch')
        need(cpu.mem_read(SETTINGS,32) == struct.pack('<8I', *before), ('bad cancel or setter',hex(caller),hex(row),preview,status,hex(prop),before,struct.unpack('<8I', cpu.mem_read(SETTINGS,32))))

    for preview, lr in product((0,1), (0x157d838, 0x173b75c, 0x16af33c, 0x1737490)):
        cpu.mem_write(SETTINGS, p32(preview))
        cpu.mem_write(FP, p32(lr))
        cpu.mem_write(FP-40, p32(0x7ffffffe))
        active = preview and lr in (0x157d838,0x173b75c)
        stop = SYMBOLS['lookup_done'] if active else None
        invoke('display_resolution', {11:FP}, stop, skip=(3,15))
        need(u32(cpu, FP-40) == (5 if active else 0x7ffffffe), 'resolution leaked')

    for preview, prop, val, offset in product((0,1), (0x21b,0x21d,0x220), range(14), range(0,48,4)):
        cpu.mem_write(SETTINGS, p32(preview))
        cpu.mem_write(OUT,bytes(range(48)))
        result = invoke('captions', {2:offset, 3:OUT, 4:val, 5:prop}, skip=(0,))
        expected = u32(cpu,OUT+offset)
        if preview == 1 and prop == 0x21d and val == 1:
            expected = {4:0, 8:0xff000838, 12:0xf7c}.get(offset,expected)
        need(result[0]==expected, 'wrong caption')
    for name, allowed, original in [('allowed_fps',1,13), ('allowed_mbps',2,3)]:
        for preview, candidate in product((0,1), range(256)):
            cpu.mem_write(SETTINGS,p32(preview))
            stop = SYMBOLS['available_done'] if preview else None
            result = invoke(name, {5:candidate,4:5}, stop, skip=(3,4,15))
            if preview:
                need(result[4] == (0 if candidate == allowed else 2), 'invalid availability')
            else:
                need(result[4] == 5 and bool(result[15] & 1<<30) == (candidate == original),
                     'stock availability changed')

    for status, mode, speed, fps, key in product((0, 0xf7d), (0x2c,0x2d), (0,6), (1,0), range(0xbbb)):
        cpu.mem_write(SETTINGS+4,p32(status))
        cpu.mem_write(0x1300ba8,p32(mode))
        for offset, val in zip((0,2,0x49,0x52,0x58), (1,fps,2,speed,1)):
            cpu.mem_write(STATE+offset,bytes([val]))
        entry = 0x369688 + key*12
        result = invoke('live_rate', {2:entry, 13:SP-4}, skip=(0,))
        replace = (status == 0xf7d and mode == 0x2c and speed == 6 and fps == 1 and key == 0x1a9)
        expected = u32(cpu, 0x369688+0x1a3*12+8 if replace else entry+8)
        need(result[0] == expected, f'wrong live badge {key:#x}')
    return totals


def main(base, overlay):
    image = get_image(base)
    app = bytes(apply(image, json.loads(Path(overlay).read_bytes())))
    output = dict(simulation_only=True, application_sha256=sha256(app).hexdigest(),
                  ui=menu(app), recorder=arithmetic(image, app),
                  isolation=selector(image, app), timecode=counter(image, app))
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main(*sys.argv[1:])
