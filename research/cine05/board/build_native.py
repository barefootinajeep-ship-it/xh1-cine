"""Build the model and optionally isolate the XPP port from a patched checkout."""
import argparse,subprocess,sys,tempfile,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
def make_rig(repo):
    source=(repo/'crates/emulator-xpp/src/lens.rs').read_text()
    focus=(repo/'crates/emulator-xpp/src/focus.rs').read_text()
    if focus!=(root/'focus.rs').read_text():raise ValueError('model mismatch')
    def section(a,b):
        i=source.index(a)
        return source[i:source.index(b,i)]
    template=(root/'port_test.rs.in').read_text()
    inserts={
        'FOCUS':focus.replace('#[cfg_attr(feature = "xh1-focus-lab", derive(serde::Serialize, serde::Deserialize))]',''),
        'PROTOCOL':section('pub const PAGE_BYTES:', '/// What the lens answers:'),
        'METHODS':section('pub(crate) fn with_lab_focus','    fn set_ready(')+section('    fn close(','    fn power('),
        'ADVANCE':section('        #[cfg(feature = "xh1-focus-lab")]\n        if let Some(axis)', '    }\n    fn next_deadline(')}
    for key,part in inserts.items():
        template=template.replace('// INCLUDE_'+key,part)
    return template

def build(compiler,src,dest,extra=()):
    mac=sys.platform=='darwin'
    cmd=[compiler,'-C','panic=abort','-C','opt-level=2','--edition=2021','--crate-type','cdylib']
    if mac:cmd+=['-l','System']
    path=root/('lib'+dest+('.dylib' if mac else '.so'))
    subprocess.run([*cmd,*extra,str(src),'-o',str(path)],check=True,cwd=root)
    print(path.name,hashlib.sha256(path.read_bytes()).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--rustc',default='rustc')
    p.add_argument('--patched',type=Path)
    args=p.parse_args()
    build(args.rustc,root/'bridge.rs','xh1focus')
    if args.patched:
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'test_port.rs'
            src.write_text(make_rig(args.patched))
            build(args.rustc,src,'xh1port',['--cfg','feature="xh1-focus-lab"'])
