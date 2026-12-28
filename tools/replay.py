#!/usr/bin/env python3
"""Run an offline virtual board in a new local working directory. No camera API."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / 'emulator/scenarios'
EXPECTED = {'ffsys.bin':'d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693',
            'ffboot.bin':'fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0',
            'dat':'98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0'}
DELTAS = {'rc6':'19998d56acb974fa8e48b07f12a1ace1aee5d74279b305747e17ef24c92ab540',
          'control24':'55f239d68ff7cf128de2335dc4e47775331cc55c3b90dea6b7beeef565a83740',
          'cine24':'e9320103c5dc2f0e15bca3a7d1a79a141090d955817486ec0510a62479d909ee',
          'narrow':'890287ea7cc187db9fd848a92aca4bcbdac7c54d68591388601d231526211410'}

def check(file, expected):
    if not file.is_file() or sha256(file.read_bytes()).hexdigest() != expected:
        raise ValueError('Incorrect input for this experiment: '+file.name)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scenario', choices=sorted(f.stem for f in SCENARIOS.glob('*.json')))
    p.add_argument('input',type=Path,help='Local FWUP0015.DAT and original ffsys.bin, ffboot.bin')
    p.add_argument('examples',type=Path,help='Directory holding cine14 and cine14plain')
    p.add_argument('output',type=Path,help='New local folder outside this repository')
    p.add_argument('--overlay',type=Path,help='Generated JSON overlay, except for stock controls')
    p.add_argument('--check',action='store_true',help='Validate all inputs without starting the board')
    a=p.parse_args()
    cfg=json.loads((SCENARIOS/(a.scenario+'.json')).read_text())
    if cfg['tool'] not in ('cine14','cine14plain') or cfg['period'] != 0:
        p.error('Unknown runner or sensor timing override')
    inputs=a.input.resolve(strict=True)
    binary=a.examples.resolve(strict=True)/cfg['tool']
    if not binary.is_file():p.error('Build the emulator first')
    dat=inputs/'FWUP0015.DAT'
    check(dat,EXPECTED['dat'])
    for n in ('ffsys.bin','ffboot.bin'):check(inputs/n,EXPECTED[n])
    target=a.output.resolve()
    if (target.exists() or a.output.is_symlink() or ROOT in target.parents or inputs in target.parents
        or Path('/Volumes') in target.parents or Path('/dev') in target.parents):
        p.error('Use an unused local scratch path outside the repository and input directory')
    overlay='stock'
    if cfg['kind']!='stock':
        if not a.overlay:p.error('--overlay required for '+cfg['kind'])
        check(a.overlay,DELTAS[cfg['kind']])
        overlay=str(a.overlay.resolve())
    elif a.overlay:
        p.error('Stock comparison takes no overlay')
    print(a.scenario, cfg['kind'], cfg['tool'], 'sensor clock from scan registers',flush=True)
    if a.check:return
    target.mkdir(parents=True)
    with (target/'guest.log').open('xb') as log:
        subprocess.run([str(binary),str(dat),str(inputs),overlay,cfg['plan'],'0',str(cfg['cost']),cfg['lang']],
                       cwd=target,check=True,stdout=log,stderr=subprocess.STDOUT)

if __name__=='__main__':main()
