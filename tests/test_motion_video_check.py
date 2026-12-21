"""Optional integration with the same SSIS checkout used for Motion audio."""
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


@unittest.skipUnless(find_spec("btklib") and find_spec("ssislib") and
                     find_spec("ssislib.waveform_compare"), "Requires BTK and full SSIS")
class VideoWaves(unittest.TestCase):
    def setUp(self):
        from scripts import motion_video_check
        self.m = motion_video_check
        self.pts = [0, 45000, 69000, 127000, 219000]
        self.raw = bytearray(self.m.STRIDE * len(self.pts))
        self.raw[self.m.STRIDE * 2 + 3 * (7 * 16 + 7)] = 13

    def test_one_frame_and_threshold(self):
        def check(a, b, limit=12):
            return self.m.inspect(self.pts, self.raw, a, b, "000000", limit, (7, 7, 2, 2))
        self.assertTrue(check(0, 69000)["ok"])
        self.assertTrue(check(0, 219000, 13)["ok"])
        self.assertEqual(check(0, 219000)["failed_pts_us"], [69000])
        self.assertFalse(check(85000, 86000)["ok"])
        with self.assertRaises(ValueError):
            check(0, 220000)

    def test_reuse_and_invalidation(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(
                self.m, "decode", return_value=(self.pts, bytes(self.raw))) as decoder:
            root = Path(temp)
            path = root / "sample.webm"
            path.write_bytes(b"one")
            self.assertFalse(self.m.snapshot(path, root)[2])
            self.assertEqual(self.m.snapshot(path, root), (self.pts, bytes(self.raw), True))
            decoder.assert_called_once()
            next(root.glob("*.gz")).write_bytes(b"broken")
            self.assertFalse(self.m.snapshot(path, root)[2])
            path.write_bytes(b"two")
            self.assertFalse(self.m.snapshot(path, root)[2])
            self.assertEqual(decoder.call_count, 3)
