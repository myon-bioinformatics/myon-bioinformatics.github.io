"""The music mount follows the retained Slide Studio; no other tool's page is read or changed."""
import importlib.util
from pathlib import Path
import unittest

_SPEC = importlib.util.spec_from_file_location(
    "portfolio_publish_composition", Path(__file__).resolve().parents[1] / "scripts/publish_composition.py",
)
music = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(music)

SLIDES = "tools/slide-studio/index.html"
LISTEN = "tools/#listen"
OTHER = "tools/heatmap/index.html"
METADATA = b'<script type="application/json" id="workbench-shell">{"origin":"slides"}</script>'


class CompositionMountTests(unittest.TestCase):
    def setUp(self):
        self.panels = {
            LISTEN: (b'<body><details class="ui-panel listen-preview"></details></body>', None),
            SLIDES: (b"<body>" + METADATA + b"</body>", "Ironmate"),
            OTHER: (b'<body><a href="#composition">Another tool</a>' + METADATA.replace(b'"slides"', b'"other"') + b"</body>", "DRAgoWing"),
        }

    def test_the_music_view_keeps_one_composer_and_player(self):
        untouched = {name: self.panels[name] for name in (SLIDES, OTHER)}
        self.assertTrue(music.attach_music_view(self.panels))
        self.assertEqual({name: self.panels[name] for name in (SLIDES, OTHER)}, untouched)
        doc, owner = self.panels[LISTEN]
        self.assertIsNone(owner)
        self.assertEqual(doc.count(b'data-music-editor'), 1)
        self.assertLess(doc.index(b'data-music-editor'), doc.index(b'listen-preview'))
        model = doc.index(b'/tools/slide-studio/model.js')
        audio = doc.index(b'/' + music.PLAYER.encode())
        self.assertLess(doc.index(METADATA), model)
        self.assertLess(model, audio)
        self.assertLess(audio, doc.index(b'</body>'))
        self.assertNotIn(b'"other"', doc)
        self.assertFalse(music.attach_music_view(self.panels))                 # mounted once

    def test_missing_metadata_in_staged_slides_fails_before_mutation(self):
        self.panels[SLIDES] = b"<body>Incomplete Slides</body>", "Ironmate"
        original = self.panels.copy()
        with self.assertRaisesRegex(ValueError, "Slide Studio model"):
            music.attach_music_view(self.panels)
        self.assertEqual(self.panels, original)
