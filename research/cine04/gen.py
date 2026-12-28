from elf import build
from common import *
core=(F/'image/CINE.ARM').read_bytes()
check(sha(core)=='0927949f5590bb18242e0e228d102ba51ae4b56cb8ed8e9b7bca7fea1737aced','base')
loader=build('loader','reset')
worker=build('worker','tick')
assert len(core)+len(worker)<=16384 and len(loader)<8192
payload=(core+worker).ljust(16384,b'\0')
Path('CINE.ARM').write_bytes(payload)
Path('monitor.arm').write_bytes(loader)
print(len(loader),len(worker),sha(payload))
