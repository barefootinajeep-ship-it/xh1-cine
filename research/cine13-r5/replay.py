"""Repeat a saved emulator session from local files in a new scratch folder."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from application import get_image, apply, ORIGINAL
from check_release import R5, DELTA
from evidence import logs, digest, require, expand
from lcd import pack_panel


def main():
    package=Path(__file__).resolve().parents[1]
    source=package.parents[1]/'work'
    scenarios=json.loads((package/'emulator/scenarios.json').read_text())
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scenario',choices=sorted(scenarios))
    parser.add_argument('input',type=Path,help='path to local X-H1 2.15 update')
    parser.add_argument('output',type=Path,help='new subfolder of work/v13 on the Mac')
    parser.add_argument('--base',type=Path,default=source/'fw-base')
    parser.add_argument('--simulator',type=Path,default=source/'v6/target/debug/examples/cine13')
    ns=parser.parse_args()
    cfg=scenarios[ns.scenario]
    out=ns.output.resolve()
    require(out.parent==(source/'v13').resolve() and not out.exists(), 'use a new work/v13 subfolder')
    require(ns.input.is_file() and ns.simulator.is_file(),'missing simulator or X-H1 input')
    require(shutil.disk_usage(out.parent).free>=96*1024**2,'insufficient scratch space')
    original=get_image(ns.base/'ffboot.bin')
    overlay=package/'emulator/movie-mode.json'
    if cfg['application']==ORIGINAL:
        spec='stock'
    else:
        spec=str(overlay)
        require(digest(overlay.read_bytes())==DELTA, 'overlay mismatch')
        require(digest(apply(original,json.loads(overlay.read_text())))==cfg['application']==R5, 'application mismatch')
    del original
    argv=[ns.simulator.resolve(),ns.input.resolve(),ns.base.resolve(),spec,cfg['plan'],
          str(cfg['scope_period_override']),str(cfg['movie_ticks_override']),cfg['language']]
    out.mkdir()
    with (out/'guest.log').open('xb') as fp:
        subprocess.run(argv,cwd=out,stdout=fp,stderr=subprocess.STDOUT,check=True)
    current=logs(out)
    saved=logs(package/'evidence'/ns.scenario)
    def cards(rows):
        return [(x['card_path'],x['sha256']) for x in rows if 'card_path'in x]
    def panels(rows):
        return [(x['panel'],x['rgba_sha256']) for x in rows if 'panel'in x]
    require(cards(current)==cards(saved), 'virtual movie differs')
    require(panels(current)==panels(saved), 'screen sequence differs')
    for name,h in panels(current):
        frame=expand(out/(name+'.rgba.zst'))
        require(digest(frame)==h, 'capture mismatch')
        (out/(name+'.png')).write_bytes(pack_panel(frame))
    print('Verified',ns.scenario, len(panels(current)),'screens and',len(cards(current)),'virtual movies')


if __name__=='__main__':
    main()
