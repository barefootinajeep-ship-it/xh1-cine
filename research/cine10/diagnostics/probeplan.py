from pathlib import Path
p=Path('original.plan').read_text()
p=p.replace('1340 save u','1340 save checkpoint u').replace('1500 save m','1500 save ram m').replace('movie 4000 save','movie 4000 save ram').replace('300 released 4000 save','300 released 4000 save ram')
Path('probestock.plan').write_text(p)
