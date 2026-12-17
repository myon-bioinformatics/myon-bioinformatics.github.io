"""🎬 scripts/video_lab.py: the video workshop panel, its player module, and the Tools card."""
from __future__ import annotations

import html
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class VideoLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pysaiyanweboo as ui

        cls.lab = _load("portfolio_video_lab", "scripts/video_lab.py")
        cls.parts = cls.lab.video_panel(ui)
        cls.page = cls.parts[cls.lab.PANEL]
        if isinstance(cls.page, bytes):
            cls.page = cls.page.decode("utf-8")
        cls.player = cls.parts[cls.lab.PLAYER]

    def test_portal_has_the_video_card(self):
        front = _load("portfolio_front_page_video", "scripts/front_page.py")
        card = next(card for card in front.PORTAL if card["id"] == "video")
        self.assertEqual(card["title"], "🎬 動画工房")
        self.assertEqual(card["make"], "scripts/video_lab.py:video_panel")
        self.assertEqual(card["links"][0], ("開く →", "./tools/#video"))
        self.assertLessEqual(len(card["text"]), 70)
        self.assertTrue(card.get("text_en"))
        self.assertEqual(len(card["words"]["動画工房"]), 10)
        self.assertEqual(card["from"], ("PySaiyanWeBoo",))
        self.assertIn(f'<h1>{card["title"]}</h1>', self.page)

    def test_what_the_panel_and_module_say_is_the_manuscripts(self):
        """📝 Every word the panel or its module says is in docs/tool-video.md's app: video fence, and every one is used."""
        lab = self.lab
        said = json.loads(html.unescape(re.search(r'data-words="([^"]*)"', self.page)[1]))
        self.assertEqual(set(said), set(lab.SCRIPT_WORDS))
        self.assertTrue(set(lab.SCRIPT_WORDS) <= set(lab.WORDS))
        for name in lab.SCRIPT_WORDS:
            self.assertIn(f"words.{name}", self.player)
        unused = [name for name in lab.WORDS if name not in lab.SCRIPT_WORDS and "{" + name + "}" not in lab.EDITOR_HTML and name != "noscript"]
        self.assertEqual(unused, [])
        self.assertIn('<code translate="no">|1200</code>', self.page)
        example = html.escape(lab.WORDS["speech_example"], quote=True).replace("\n", "&#10;")
        self.assertIn(f'placeholder="{example}">{example}</textarea>', self.page)
        self.assertIn(f"<h1>{lab.TITLE}</h1>", self.page)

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
        self.assertEqual(set(self.parts), {self.lab.PANEL, self.lab.PLAYER})

    def test_archify_reuses_the_plan_input_and_webm_action(self):
        self.assertIn('import("../vendor/archify-viewer.mjs")', self.player)
        self.assertNotIn('src="../vendor/archify-viewer.mjs"', self.page)
        self.assertIn('shots:speechPlan()', self.player)
        self.assertIn('await exportWebM(state.story', self.player)
        self.assertEqual(self.page.count('id="video-export"'), 1)
        self.assertEqual(self.page.count('id="video-open-plan"'), 1)
        self.assertIn('id="video-archify" hidden', self.page)
        self.assertIn('name = "archify-viewer"', (ROOT / "pipelines/pages-browser-modules.toml").read_text())

    def test_player_reuses_pswb_timeline_and_exports_webm(self):
        self.assertIn('from "../vendor/pswb/js/media-timeline.js"', self.player)
        self.assertIn("createMediaTimeline", self.player)
        self.assertIn("mediaSpanTrack", self.player)
        self.assertIn("captureStream", self.player)
        self.assertIn("MediaRecorder", self.player)
        self.assertIn("speechSynthesis", self.player)
        self.assertIn("portfolio-video-plan/1", self.player)
        self.assertIn("requestAnimationFrame(tick)", self.player)


if __name__ == "__main__":
    unittest.main()
