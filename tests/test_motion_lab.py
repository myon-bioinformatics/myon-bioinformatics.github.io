"""🎬 scripts/motion_lab.py: the video & GIF workshop panel, its player module, its 📝 manuscript scenes, and the Tools card."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MotionWaveAcceptanceTests(unittest.TestCase):
    def test_silence_requires_coverage_of_the_whole_window(self):
        probe = _load("portfolio_motion_wave_check", "scripts/motion_wave_check.py")
        # SSIS output for a 5 ms, 1 kHz transient in an otherwise quiet 2 s
        # window at 16 kHz: overall RMS is below the threshold.
        transient = {"not_silent": False, "ok": False, "rms_dbfs": -45.51,
                     "silence_spans": [{"start": 0, "end": 16001},
                                       {"start": 16080, "end": 32000}]}
        for spans, expected in ((transient["silence_spans"], False),
                                ([{"start": 0, "end": 31999}], False),
                                ([{"start": 0, "end": 32000}], True)):
            with self.subTest(spans=spans):
                self.assertIs(probe._window_passed({**transient, "silence_spans": spans},
                                                  frames=32000, expected_hz=None), expected)

    def test_pitch_still_uses_ssis_verdict(self):
        probe = _load("portfolio_motion_wave_check", "scripts/motion_wave_check.py")
        for ok in (True, False):
            self.assertIs(probe._window_passed({"ok": ok}, frames=800, expected_hz=440), ok)


class MotionLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pysaiyanweboo as ui

        cls.lab = _load("portfolio_motion_lab", "scripts/motion_lab.py")
        cls.parts = cls.lab.motion_panel(ui)
        cls.page = cls.parts[cls.lab.PANEL]
        if isinstance(cls.page, bytes):
            cls.page = cls.page.decode("utf-8")
        cls.player = cls.parts[cls.lab.PLAYER]

    def test_portal_has_one_video_and_gif_card(self):
        front = _load("portfolio_front_page_motion", "scripts/front_page.py")
        card = next(card for card in front.PORTAL if card["id"] == "motion")
        self.assertEqual(card["title"], "🎬 動画・GIF工房")
        self.assertEqual(card["make"], "scripts/motion_lab.py:motion_panel")
        self.assertEqual(card["links"][0], ("開く →", "./tools/#motion"))
        self.assertFalse({"gif", "video"} & {card["id"] for card in front.PORTAL})   # 🎞 🎬 one workshop
        self.assertLessEqual(len(card["text"]), 70)
        self.assertTrue(card.get("text_en"))
        self.assertEqual(len(card["words"]["動画・GIF工房"]), 10)
        self.assertEqual(card["from"], ("markdown", "DRAgoWing", "MAKIMONO", "PySaiyanWeBoo"))
        self.assertIn(f'<h1>{card["title"]}</h1>', self.page)

    def test_panel_groups_sound_visual_and_intermediate_data(self):
        self.assertIn('class="ui-grid" data-video-workspace', self.page)
        self.assertIn('data-video-preview', self.page)
        self.assertIn('data-video-tracks', self.page)
        self.assertLess(self.page.index('id="video-play"'), self.page.index('id="video-timeline"'))
        self.assertLess(self.page.index('id="video-timeline"'), self.page.index('id="video-stage"'))
        self.assertLess(self.page.index('id="video-stage"'), self.page.index('id="video-speech"'))
        self.assertIn('data-video-sound', self.page)
        self.assertIn('data-video-visual', self.page)
        self.assertIn('id="video-speech"', self.page)
        self.assertIn('id="video-clips"', self.page)
        self.assertIn('id="video-layer"', self.page)
        self.assertIn('id="video-export"', self.page)
        self.assertIn(f'src="/{self.lab.PLAYER}"', self.page)
        self.assertEqual(set(self.parts), {self.lab.PANEL, self.lab.PLAYER})   # 🎨 the appearance module is PSWB's, served with it

    def test_archify_reuses_the_plan_input_and_webm_action(self):
        self.assertIn('import("../vendor/archify-viewer.mjs")', self.player)
        self.assertNotIn('src="../vendor/archify-viewer.mjs"', self.page)
        self.assertIn('shots:speechPlan()', self.player)
        self.assertIn('await exportWebM(state.story', self.player)
        self.assertEqual(self.page.count('id="video-export"'), 1)
        self.assertEqual(self.page.count('id="video-open-plan"'), 1)
        self.assertIn('id="video-archify" hidden', self.page)

    def test_player_reuses_pswb_timeline_and_exports_webm(self):
        self.assertIn('from "../vendor/pswb/js/media-timeline.js"', self.player)
        self.assertIn("createMediaTimeline", self.player)
        self.assertIn("mediaSpanTrack", self.player)
        self.assertIn("captureStream", self.player)
        self.assertIn("MediaRecorder", self.player)
        self.assertIn("speechSynthesis", self.player)
        self.assertIn("portfolio-video-plan/1", self.player)
        self.assertIn("requestAnimationFrame(tick)", self.player)
        self.assertIn("plan.tracks.map(({id, label, clips}) => ({id, label, clips}))", self.player)

    def test_manuscript_scenes_fill_speech_clips_and_the_gif_maker(self):
        import html
        import json
        import re

        self.assertLess(self.page.index('id="motion-script"'), self.page.index('id="video-speech"'))
        self.assertLess(self.page.index('id="video-speech"'), self.page.index('id="gif-make"'))   # 🎞 the GIF maker is in the same panel
        self.assertEqual(self.page.count('id="gif-files"'), 1)
        self.assertIn("function bindMaker", self.page)                                             # PySaiyanWeBoo's gif.js
        box = re.search(r'<textarea[^>]*id="motion-script"[^>]*>', self.page)[0]
        scenes = json.loads(html.unescape(re.search(r'data-scenes="([^"]*)"', box)[1]))
        room = json.loads(html.unescape(re.search(r'data-room="([^"]*)"', box)[1]))
        self.assertEqual([scene["caption"] for scene in scenes], ["🎬 動画・GIF工房", "📊 道具の数", "📈 コマが増える"])
        self.assertEqual([scene["ms"] for scene in scenes], [1500, 2500, 2500])
        self.assertEqual([len(scene["frames"]) for scene in scenes], [0, 1, 1])               # ⬛ words alone, then a DRAgoWing figure each
        self.assertTrue(all(frame.startswith("data:image/svg+xml;base64,") for scene in scenes for frame in scene["frames"]))
        self.assertEqual(room["sources"], "rich-markdown/python.json")                           # 🐍 the room 📝 Better than Word ships
        for piece in ('["rich_markdown", "motion"', 'module: "makimono_pyodide"', "new DataTransfer()", '$("gif-names").checked = true'):
            self.assertIn(piece, self.player)

    def test_plan_is_kept_as_a_toon_original_by_ironmate(self):
        # 🧾 💾 writes video-plan.toon with Ironmate's dump_toon in the 📝 room; 📂 reads TOON with parse_toon and JSON as before.
        for piece in ('["ironlib.json_structure", "dump_toon"], plan', '["ironlib.json_structure", "parse_toon"], text',
                      '"video-plan.toon"', 'words.saved_plan_json'):
            self.assertIn(piece, self.player)
        self.assertIn('accept=".toon,application/json,.json"', self.page)
        structure = _load("portfolio_json_structure_motion", "vendor/ironlib/json_structure.py")
        plan = {"schema": "portfolio-video-plan/1", "duration_us": 2400000,
                "speech": [{"id": "speech-0", "label": "水位", "text": "水位を比較する, 2つ", "start_us": 0, "duration_us": 1200000},
                           {"id": "speech-1", "label": "次", "text": "次へ", "start_us": 1200000, "duration_us": 1200000}],
                "sfx": [], "visuals": [], "tracks": [{"id": "speech", "label": "🗣️", "clips": [
                    {"id": "speech-0", "label": "水位", "start_us": 0, "duration_us": 1200000}]}]}
        text = structure.dump_toon(plan)
        self.assertTrue(text.startswith("schema: portfolio-video-plan/1\n"))
        self.assertEqual(structure.parse_toon(text), plan)

    def test_motion_draws_animated_and_still_figures_as_frames(self):
        rich = _load("portfolio_rich_markdown_motion", "tools/rich_markdown.py")
        draw = lambda body: rich.render_fragment(body, build_time={})
        text = ("# 🎞 動く|1200\n\n```toon\ngif-series:\n  series[1]:\n    - name: s\n      x[3]: 0,1,2\n      y[3]: 0,1,4\n  frames: 4\n```\n\n---\n\n"
                "# 📊 止まる\n\n```toon\nbar:\n  labels[2]: a,b\n  values[2]: 1,2\n```\n\n---\n\nただの文")
        scenes = rich.motion(text, draw=draw)
        self.assertEqual([(scene["caption"], scene["ms"]) for scene in scenes], [("🎞 動く", 1200), ("📊 止まる", None), ("", None)])
        self.assertTrue(scenes[0]["frames"][0].startswith("data:image/gif;base64,R0lGOD"))
        self.assertTrue(scenes[1]["frames"][0].startswith("data:image/svg+xml;base64,"))
        self.assertEqual(scenes[2]["frames"], [])


if __name__ == "__main__":
    unittest.main()
