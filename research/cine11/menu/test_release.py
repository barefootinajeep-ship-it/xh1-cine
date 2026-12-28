"""Exercise the release checks without editing either startup file."""
import hashlib
import struct
import stat
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path

import card
from release_check import ROOT, PINS, ARCHIVE, verify_blob, verify_dir, verify_zip

class Packaging(unittest.TestCase):
    def test_final_pair_and_archive(self):
        verify_dir(ROOT / "SD-card")
        verify_zip(ROOT / ARCHIVE)

    def test_wrong_base(self):
        with self.assertRaisesRegex(ValueError, "unknown application image"):
            card.build((ROOT / "SD-card/ffboot.bin").read_bytes())

    def test_reject_single_byte_changes(self):
        data = bytearray((ROOT / "SD-card/ffboot.bin").read_bytes())
        for index in (0, card.LINKS, card.PAGE, card.ROW, card.VALUES, card.LIST, len(data)-1):
            data[index] ^= 1
            with self.assertRaisesRegex(ValueError, "Wrong SHA-256"):
                verify_blob("ffboot.bin", data)
            data[index] ^= 1
        verify_blob("ffboot.bin", data)

    def test_wrong_header(self):
        data = (ROOT / "SD-card/ffsys.bin").read_bytes()
        for wrong in [data[1:],data + b"0",data[1:]+bytes([data[0]^1])]:
            with self.assertRaises(ValueError):
                verify_blob("ffsys.bin", wrong)

    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with self.assertRaisesRegex(ValueError, "missing"):
                verify_dir(folder)
            p = folder / "ffsys.bin"
            p.symlink_to(ROOT / "SD-card/ffsys.bin")
            (folder / "ffboot.bin").touch()
            with self.assertRaisesRegex(ValueError, "regular"):
                verify_dir(folder)
            (folder / "extra").touch()
            with self.assertRaisesRegex(ValueError, "Extra"):
                verify_dir(folder)

    def test_archive_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic.zip"
            for names in (["ffsys.bin"], ["ffsys.bin","card/ffboot.bin"],
                          [*PINS,"extra"], [*PINS,"ffboot.bin"], ["ffsys.bin","../ffboot.bin"]):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    with zipfile.ZipFile(path,"w") as z:
                        for name in names:
                            z.writestr(name,b"test")
                with self.assertRaisesRegex(ValueError, "entry"):
                    verify_zip(path)
            with zipfile.ZipFile(path,"w") as z:
                for name in PINS:
                    link = zipfile.ZipInfo(name)
                    link.external_attr = (stat.S_IFLNK | 0o777) << 16
                    z.writestr(link,b"target")
            with self.assertRaisesRegex(ValueError, "regular"):
                verify_zip(path)

    def test_static_tables(self):
        data = (ROOT / "SD-card/ffboot.bin").read_bytes()
        def view(address, count):
            return data[address:address+count]
        self.assertEqual(view(card.LINKS,8), card.words(card.PAGE, card.LABELS))
        self.assertEqual(view(card.PAGE+8,8), card.words(7, card.ROW))
        keys = [key for key, address in struct.iter_unpack("<II", view(card.PAGE, 29*8))]
        self.assertEqual(len(set(keys)), 29, "Every row needs a distinct cursor key")
        self.assertEqual(view(card.LABELS+48,48), card.words(0x5cd,0x544)+bytes(40))
        self.assertEqual(view(card.ROW,32),
                         card.words(0x46,0x21a,8,0,card.PARENT,card.LIST,card.VALUES,0x78))
        for i,(mode,label) in enumerate(((18,0xafa),(1,0xaf6),(10,0xaf9),(14,0xdc3))):
            self.assertEqual(view(card.LIST+8*i,8),card.words(mode,0))
            self.assertEqual(view(card.VALUES+48*i,48),card.words(0,0,label)+bytes(36))
        self.assertEqual(view(card.LIST+32,8),card.words(0x7ffffffe,0))
        self.assertEqual(view(card.VALUES+192,48), b"\xff"*48)
        # Check all stock directory entries, including both terminators.
        for original,extended,width in [(card.KEYS,card.PAGE,8),(card.TEXT,card.LABELS,48)]:
            self.assertEqual(view(extended,width)+view(extended+width*2,width*28),
                             view(original,29*width))
        # Independent inversion of just these resource locations should
        # recover the precise stock SDK image digest.
        reconstructed = bytearray(data)
        reconstructed[card.LINKS:card.LINKS+8] = card.words(card.KEYS,card.TEXT)
        reconstructed[card.PAGE:card.PAGE+card.SIZE] = bytes(card.SIZE)
        self.assertEqual(hashlib.sha256(reconstructed).hexdigest(), card.STOCK[1][1])

if __name__ == "__main__":
    unittest.main()
