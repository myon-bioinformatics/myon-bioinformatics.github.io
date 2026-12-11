"""The music mount needs the listen panel alone; no other tool's page is read or changed."""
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
METADATA = b'<script type="application/json" id="workbench-shell">{"origin":"slides"}</script>'


class CompositionMountTests(unittest.TestCase):
    def setUp(self):
        self.panels = {
            LISTEN: (b'<body><details class="ui-panel listen-preview"></details></body>', None),
            SLIDES: (b'<body><a href="#composition">Slides</a>' + METADATA + b"</body>", "Ironmate"),
        }

    def test_the_music_view_keeps_one_composer_and_player(self):
        slides = self.panels[SLIDES]
        self.assertTrue(music.attach_music_view(self.panels))
        self.assertEqual(self.panels[SLIDES], slides)
        doc, owner = self.panels[LISTEN]
        self.assertIsNone(owner)
        self.assertEqual(doc.count(b'data-music-editor'), 1)
        self.assertLess(doc.index(b'data-music-editor'), doc.index(b'listen-preview'))
        self.assertLess(doc.index(b'/' + music.PLAYER.encode()), doc.index(b'</body>'))
        self.assertNotIn(b'workbench-shell', doc)                               # nothing of the Slide Studio is read
        self.assertNotIn(b'model.js', doc)
        self.assertFalse(music.attach_music_view(self.panels))                 # mounted once
        self.assertEqual(doc.count(b'id="song-timeline"'), 1)
        self.assertIn(b'id="song-timeline" hidden', doc)
        self.assertIn('pswb/js/media-timeline.js', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('python("queryu", "arrange_text", track.text, ', music.audition_js('https://runtime.example/pyodide/'))
        self.assertEqual(music.audition_js('https://runtime.example/pyodide/').count('createAudioPlayer('), 1)
        self.assertNotIn('requestAnimationFrame(', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('detail.notes.map(', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('note.start_us / 1e6', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('note.pitch ?? note.hz', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('const notes = await python("ssislib.signal", "note_plan", ', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('chord_plan', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('starts.map(secondsToMediaUs)', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('secondsToMediaUs(note.', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'class="listen-piano"', doc)
        self.assertEqual(doc.count(b'class="listen-piano-white"'), 7)
        self.assertEqual(doc.count(b'class="listen-piano-black"'), 5)
        self.assertIn(b'id="song-key-stamp"', doc)
        self.assertIn(b'data-cochlea-panel', doc)
        self.assertIn(b'id="song-cochlea-canvas"', doc)
        self.assertIn(b'id="song-cochlea-mic"', doc)
        self.assertIn(b'id="song-cochlea-python"', doc)
        self.assertIn('const playKey = ', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('AudioContext', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('invokePython("ssislib.signal", "cochlear_response"', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('args: [samples], kwargs: {rate, channels: 16, low_hz: 100, high_hz: 3800}', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('box?.querySelector("[data-track-transpose]")', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('box?.querySelector("[data-track-voice]")', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('toneSynths.get(voice)', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'data-xy-panel', doc)
        self.assertIn(b'id="song-sample-rec"', doc)
        self.assertIn(b'id="song-sample-use"', doc)
        self.assertIn(b'id="song-xy-pad"', doc)
        self.assertIn(b'id="song-xy-mode"', doc)
        self.assertIn('MediaRecorder', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('createBiquadFilter', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'data-soundtest-panel', doc)
        self.assertIn(b'id="song-test-left"', doc)
        self.assertIn(b'id="song-test-right"', doc)
        self.assertIn(b'id="song-test-sweep"', doc)
        self.assertIn(b'id="song-test-mic"', doc)
        self.assertIn('createStereoPanner', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'id="song-transpose-apply"', doc)
        self.assertIn('python("ssislib.signal", "transpose_text"', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'id="song-pc-keys"', doc)
        self.assertIn(b'id="song-pc-bind"', doc)
        self.assertIn('KeyA', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('KEY_MAP_STORAGE', music.audition_js('https://runtime.example/pyodide/'))
        self.assertRegex(doc, rb'<textarea [^>]*id="song-lyrics"[^>]*placeholder="[^"]+"')
        for status_id in ("song-status", "song-cochlea-status", "song-sample-status",
                          "song-xy-status", "song-soundtest-status"):
            self.assertIn(f'id="{status_id}" role="status"'.encode(), doc)

    def test_the_composer_mounts_without_a_slide_studio(self):
        del self.panels[SLIDES]
        self.assertTrue(music.attach_music_view(self.panels))
        self.assertIn(b'data-music-editor', self.panels[LISTEN][0])

    def test_a_listen_panel_without_its_disclosure_fails_before_mutation(self):
        self.panels[LISTEN] = b"<body>Incomplete listen panel</body>", None
        original = self.panels.copy()
        with self.assertRaisesRegex(ValueError, "listening disclosure"):
            music.attach_music_view(self.panels)
        self.assertEqual(self.panels, original)
