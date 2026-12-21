"""Ironmate structural round trip and exact PSWB boundary projection."""
from unittest import TestCase

from scripts.motion_fcpxml import project
from vendor.ironlib.json_structure import dump_toon, parse_toon
from vendor.ironlib.xml_structure import fcpxml_to_structure


def tree(edits):
    raw = f"""<!DOCTYPE fcpxml>
    <fcpxml version="1.10"><resources>
      <format id="f" frameDuration="1001/30000s"/>
      <asset id="a"><media-rep src="file:///never-open.png"/></asset>
    </resources><library><event><project>
      <sequence format="f" tcStart="3600s" duration="1s"><spine>{edits}</spine></sequence>
    </project></event></library></fcpxml>"""
    return parse_toon(dump_toon(fcpxml_to_structure(raw.encode())))


class MotionImport(TestCase):
    def test_boundaries_do_not_accumulate_rounding(self):
        clip = '<asset-clip ref="a" duration="1001/30000s"/>'
        data, images, sounds = project(tree('<gap duration="1001/30000s"/>' + clip * 2),
                                        [('a', 'local.png')])
        self.assertEqual([(c["start_us"], c["duration_us"]) for c in data["visuals"]],
                         [(33367, 33366), (66733, 33367)])
        self.assertEqual(data["duration_us"], 1000000)
        self.assertEqual(data["fcpxml"]["frameDuration"], "1001/30000")
        self.assertEqual(data["fcpxml"]["edits"][1]["sources"], ["file:///never-open.png"])
        self.assertEqual([p.name for p in images], ["local.png"] * 2)
        self.assertFalse(sounds)

    def test_absolute_offset(self):
        data, _, _ = project(tree('<asset-clip ref="a" offset="7201/2s" duration="1/4s"/>'),
                             [('a', 'x.png')])
        self.assertEqual(data["visuals"][0]["start_us"], 500000)

    def test_unsupported_is_not_silently_flattened(self):
        for edit in ['<transition/>', '<asset-clip><timeMap/></asset-clip>',
                     '<asset-clip ref="a" duration="1s" lane="1"/>',
                     '<asset-clip ref="a" duration="1s" start="1s"/>',
                     '<asset-clip ref="a" duration="1/0s"/>',
                     '<asset-clip ref="missing" duration="1s"/>',
                     '<gap duration="1s"/><asset-clip ref="a" offset="3600s" duration="1s"/>']:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                project(tree(edit), [('a', 'local.png')])
