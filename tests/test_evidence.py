from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from budget import budget
from lcd import unpack_panel
from movcheck import boxes
from verify import validate_run, verify


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.run_data=json.loads((ROOT/'evidence/runs/rc6moving.json').read_text())
        self.plan=json.loads((ROOT/'emulator/scenarios/rc6moving.json').read_text())

    def rejected(self):
        with self.assertRaises(ValueError):
            validate_run(self.run_data,self.plan,180)

    def test_all_reports(self):
        verify()

    def test_bad_sensor_clock(self):
        self.run_data['raw']['counters'][0]-=1
        self.rejected()

    def test_overridden_period(self):
        self.plan['period']=900000
        self.rejected()

    def test_wrong_rate(self):
        self.run_data['movie']['tracks']['vide']['fps']='60'
        self.rejected()

    def test_audio_drift(self):
        self.run_data['movie']['tracks']['soun']['samples']=144000
        self.rejected()

    def test_timecode_gap(self):
        self.run_data['movie']['tracks']['tmcd']['continuous']=False
        self.rejected()

    def test_frame_repeated(self):
        self.run_data['decoder']['slow_indices'][31]=self.run_data['decoder']['slow_indices'][30]
        self.rejected()

    def test_size_label_only(self):
        self.run_data['movie']['tracks']['vide']['sps']['coded'][1]=2160
        self.rejected()

    def test_missing_completion(self):
        self.run_data['avc']['acks']['count']-=1
        self.rejected()

    def test_sd_busy(self):
        self.run_data['sd']['busy']=True
        self.rejected()

    def test_lost(self):
        self.run_data['observations'][5]['lost']=1
        self.rejected()

    def test_bad_panel(self):
        png=bytearray((ROOT/'evidence/screens/r6-mode.png').read_bytes())
        png[62]^=16
        with self.assertRaises(ValueError):unpack_panel(bytes(png))

    def test_truncated_movie(self):
        with self.assertRaises(ValueError):list(boxes(b'\0\0\0\x20moov',0,8))

    def test_limits(self):
        r=budget(3824,1600,Fraction(60000,1001))
        self.assertEqual(r['macroblocks_per_frame'],23900)
        self.assertEqual(r['fits_avc_size_and_rate'],{'51':False,'52':True})
        self.assertTrue(budget(3136,1312,Fraction(60000,1001))['fits_avc_size_and_rate']['51'])
        self.assertEqual(budget(3840,2560,24)['spare_bytes'],-1966080)
        self.assertEqual(budget(3600,2400,24)['spare_bytes'],414720)
        self.assertFalse(budget(3600,2400,24)['fits_current_model_geometry'])


if __name__=='__main__':
    unittest.main()
