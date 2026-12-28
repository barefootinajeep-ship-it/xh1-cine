"""Test the offline package reader with broken inputs, leaving the release intact."""
from pathlib import Path
import stat
import sys
import tempfile
import unittest
import zipfile
import check_card as cc

ROOT=Path(__file__).resolve().parents[1]
class RejectWrongPackage(unittest.TestCase):
    def test_unrelated_revision(self):
        with self.assertRaises(ValueError):
            cc.check('ffboot.bin',b'abc')
    def test_one_changed_byte(self):
        data=bytearray((ROOT/'SD-card/ffboot.bin').read_bytes())
        data[0x1b21900]^=1
        with self.assertRaises(ValueError):
            cc.check('ffboot.bin',data)
    def test_extra_files_and_subfolders(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i,names in enumerate([['ffboot.bin'],['sub/ffsys.bin','sub/ffboot.bin'],[*cc.FILES,'FWUP0015.DAT']]):
                q=p/(str(i)+'.zip')
                with zipfile.ZipFile(q,'x') as z:
                    for name in names:z.writestr(name,b'')
                with self.assertRaises(ValueError):cc.verify_zip(q)
    def test_symbolic_link_entry(self):
        with tempfile.TemporaryDirectory() as d:
            q=Path(d)/'bad.zip'
            with zipfile.ZipFile(q,'x') as z:
                info=zipfile.ZipInfo('ffsys.bin')
                info.create_system=3
                info.external_attr=(stat.S_IFLNK|0o644)<<16
                z.writestr(info,(ROOT/'SD-card/ffsys.bin').read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
                z.writestr('ffboot.bin',b'')
            with self.assertRaisesRegex(ValueError,'metadata'):cc.verify_zip(q)
    def test_real_pair_and_zip(self):
        result=cc.check_package(ROOT)
        self.assertEqual(result['files']['ffboot.bin']['sha256'],cc.BUILD)
        self.assertFalse(result['physical_boot_verified'])

if __name__=='__main__':unittest.main()
