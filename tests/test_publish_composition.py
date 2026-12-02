"""The music mount follows the retained Slide Studio, not the browser-tools provider."""
import importlib.util
from pathlib import Path
import unittest

_SPEC = importlib.util.spec_from_file_location(
    "portfolio_publish_composition", Path(__file__).resolve().parents[1] / "scripts/publish_composition.py",
)
music = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(music)

TOOLS = "tools/browser-tools/index.html"
SLIDES = "tools/slide-studio/index.html"
LISTEN = "tools/#listen"
METADATA = b'<script type="application/json" id="workbench-shell">{"origin":"slides"}</script>'
LEGACY_EDITOR = b'<section id="composition" data-ironmate-composition>legacy</section>'


class CompositionMountTests(unittest.TestCase):
    def setUp(self):
        self.panels = {
            LISTEN: (b'<body><details class="ui-panel listen-preview"></details></body>', None),
            SLIDES: (b"<body>" + METADATA + b"</body>", "Ironmate"),
            TOOLS: (b"<body><main>Independent browser tools</main></body>", "PySaiyanWeBoo"),
        }

    def test_independent_browser_tools_keep_one_composer_and_player(self):
        original_tools = self.panels[TOOLS]
        self.assertTrue(music.attach_music_view(self.panels))
        self.assertEqual(self.panels[TOOLS], original_tools)
        doc, owner = self.panels[LISTEN]
        self.assertIsNone(owner)
        self.assertEqual(doc.count(b'data-music-editor'), 1)
        self.assertLess(doc.index(b'data-music-editor'), doc.index(b'listen-preview'))
        model = doc.index(b'/tools/slide-studio/model.js')
        audio = doc.index(b'/tools/browser-tools/audition.mjs')
        self.assertLess(doc.index(METADATA), model)
        self.assertLess(model, audio)
        self.assertLess(audio, doc.index(b'</body>'))

    def test_outgoing_duplicate_is_removed_without_using_its_metadata(self):
        stale = METADATA.replace(b'"slides"', b'"old-tools"')
        self.panels[TOOLS] = (LEGACY_EDITOR + stale + b'<a href="#composition">link</a>', "Ironmate")
        self.assertTrue(music.attach_music_view(self.panels))
        self.assertNotIn(LEGACY_EDITOR, self.panels[TOOLS][0])
        self.assertIn(b'<a target="_top" href="/tools/#composition">', self.panels[TOOLS][0])
        self.assertIn(METADATA, self.panels[LISTEN][0])
        self.assertNotIn(stale, self.panels[LISTEN][0])

    def test_missing_metadata_in_staged_slides_fails_before_mutation(self):
        self.panels[SLIDES] = b"<body>Incomplete Slides</body>", "Ironmate"
        original = self.panels.copy()
        with self.assertRaisesRegex(ValueError, "Slide Studio model"):
            music.attach_music_view(self.panels)
        self.assertEqual(self.panels, original)
