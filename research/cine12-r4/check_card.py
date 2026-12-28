"""Local file checks for the X-H1 2.15 R4 SD pair. No camera interface."""
import hashlib
import json
from pathlib import Path
import stat
import sys
import zipfile

ARCHIVE="XH1-2.15-Cine-239-60p-SD-R4.zip"
STOCK_APP="fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0"
INPUT="98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0"
BUILD="f4657265137e0c1ae8e0a1123870655411ec2251b25d4a9187d1fd3f8759920b"
FILES={
    "ffsys.bin":(2048,"d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693"),
    "ffboot.bin":(51232768,BUILD),
}

def require(ok,message):
    if not ok:raise ValueError(message)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def check(name,b):
    n,h=FILES[name]
    require(len(b)==n and digest(b)==h,"Size or SHA-256 mismatch for "+name)
    return {"bytes":n,"sha256":h}

def verify_folder(path):
    require(path.is_dir() and not path.is_symlink(),"Expected an unpacked R4 directory")
    require(sorted(f.name for f in path.iterdir())==sorted(FILES),"Extra or missing files")
    result={}
    for name,(length,_) in FILES.items():
        f=path/name
        require(f.is_file() and not f.is_symlink() and f.stat().st_size==length,"Bad input "+name)
        result[name]=check(name,f.read_bytes())
    return result

def verify_zip(path):
    require(path.is_file() and not path.is_symlink(),"Expected an R4 SD archive")
    with zipfile.ZipFile(path) as z:
        require(z.namelist()==list(FILES) and not z.comment,"ZIP must contain only the two root files")
        result={}
        for f in z.infolist():
            n=f.filename
            require(not f.is_dir() and not f.flag_bits & 1 and f.file_size==FILES[n][0]
                    and not f.extra and not f.comment and stat.S_ISREG(f.external_attr>>16)
                    and f.compress_type==zipfile.ZIP_DEFLATED, "Unexpected ZIP metadata for "+n)
            result[n]=check(n,z.read(f))
        return result

def check_package(root):
    a=verify_folder(root/"SD-card")
    require(verify_zip(root/ARCHIVE)==a,"Archive and directory differ")
    return {"application":"Fujifilm X-H1 2.15", "revision":4, "files":a,
            "zip":ARCHIVE, "archive_sha256":digest((root/ARCHIVE).read_bytes()),
            "physical_boot_verified":False}

if __name__=="__main__":
    target=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
    if target.is_file(): result=verify_zip(target)
    elif (target/ARCHIVE).exists(): result=check_package(target)
    else: result=verify_folder(target)
    print(json.dumps(result,indent=2))
