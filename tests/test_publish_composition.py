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
        self.assertIn(b'id="song-pc-keys" checked', doc)                       # ⌨️ the number row plays from the start
        self.assertEqual(doc.count(b'<dt><kbd>'), len(music.PC_KEYS))
        self.assertNotIn('KeyA', music.audition_js('https://runtime.example/pyodide/'))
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


class EffectsTests(unittest.TestCase):
    """💥 The manuscript's ``sfx`` rows are PySaiyanWeBoo's sfx.js cards in the composer: ▶ from a press, 🎛 values, 💾 WAV."""

    def test_every_declared_effect_is_one_card_with_its_values(self):
        panels = {LISTEN: (b'<body><details class="ui-panel listen-preview"></details></body>', None)}
        self.assertTrue(music.attach_music_view(panels))
        doc = panels[LISTEN][0].decode()
        editor = doc[doc.index("data-music-editor"):doc.index("listen-preview")]
        self.assertGreater(len(music.SFX), 0)
        self.assertEqual(editor.count("data-sfx-panel"), 1)                     # one 💥 disclosure, inside the composer
        self.assertIn('name="listen-tools" data-sfx-panel', editor)
        self.assertEqual(editor.count("data-sfx-effect="), len(music.SFX))
        self.assertEqual(editor.count('from "./vendor/pswb/js/sfx.js";'), len(music.SFX))
        self.assertNotIn("autoplay", editor)
        for row in music.SFX:
            card = editor[editor.index(f'id="song-sfx-{row["id"]}"'):]
            card = card[:card.index("</script>")]
            self.assertIn(f'data-sfx-effect="{row["effect"]}"', card)
            self.assertIn(f'"{row["id"]}.wav"', card)                             # 💾 <id>.wav, for 🎬 the video studio's 💿 too
            for name, value in row.items():
                if name not in ("id", "title", "effect"):
                    self.assertTrue(f'name="{name}" value="{value}"' in card or f"<option selected>{value}</option>" in card, (row["id"], name))

    def test_a_declaration_the_effects_do_not_know_stops_the_build(self):
        for row in ({"id": "x", "title": "x", "effect": "motif"}, {"id": "x", "title": "x", "effect": "tone", "base": 1},
                    {"id": "x", "title": "x", "effect": "tone", "type": "pulse"}, {"id": "a b", "title": "x", "effect": "tone"}):
            with self.assertRaises(ValueError, msg=row):
                music.effects_html([row])
        self.assertEqual(music.effects_html([]), "")


class NumberRowTests(unittest.TestCase):
    """⌨️ 1–9 are the song key's scale (1 its own note), as SSIS reads the degrees; ⇧ is the only modifier taken."""

    def test_every_key_starts_on_its_own_note(self):
        row = music.number_row()
        keys = [key for _, names in music.KEYS for key in names.split()]
        self.assertEqual(sorted(row), sorted(keys))
        self.assertEqual(len(keys), 24)
        for key, (naturals, flats) in row.items():
            tonic = key.removesuffix("m").replace("♯", "#")
            self.assertEqual(music.OCTAVE[naturals[0] % 12].replace("♭", "b"),
                             {"F#": "Gb", "C#": "Db", "G#": "Ab"}.get(tonic, tonic).replace("♭", "b"), key)
            self.assertEqual(naturals[7:], [naturals[0] + 12, naturals[1] + 12], key)     # 8 9: 1 2 an octave up
            self.assertEqual(flats, [n - 1 for n in naturals], key)
            steps = [b - a for a, b in zip(naturals, naturals[1:8])]
            self.assertEqual(steps, [2, 1, 2, 2, 1, 2, 2] if key.endswith("m") else [2, 2, 1, 2, 2, 2, 1], key)

    def test_c_and_a_minor(self):
        row = music.number_row()
        self.assertEqual(row["C"][0], [0, 2, 4, 5, 7, 9, 11, 12, 14])
        self.assertEqual(row["Am"][0], [9, 11, 12, 14, 16, 17, 19, 21, 23])

    def test_ctrl_command_and_alt_stay_the_browsers(self):
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn("event.ctrlKey || event.metaKey || event.altKey) return;", js)
        self.assertEqual(js.count("event.shiftKey"), 2)
        self.assertFalse(any(word in keys for keys, _ in music.PC_KEYS for word in ("Ctrl", "Alt", "⌘", "Cmd")))
        self.assertIn('"Am": [[9, 11, 12', js)


class CompositionWordsTests(unittest.TestCase):
    def test_what_the_composer_says_is_the_manuscripts(self):
        """🎼 The composer's words (its page and player) are docs/site.md#listen's ``song_`` words in the app: listen fence."""
        import json
        import re
        root = Path(__file__).resolve().parents[1]
        source = (root / "scripts/publish_composition.py").read_text(encoding="utf-8")
        code = "\n".join(line.split("#")[0].split("// ")[0] for line in source.split('"""', 1)[1].split('"""', 1)[1].splitlines())
        self.assertIsNone(re.search("[ぁ-んァ-ヶ一-龯]", code))                   # 🗣️ none left in the code, comments aside
        self.assertIn(music.WORDS["song_cochlea_hint"], music.EDITOR_HTML)
        self.assertIn('<abbr title="beats per minute', music.EDITOR_HTML)
        self.assertEqual([name for name, *_ in music.TRACKS][1], music.WORDS["song_chords"])
        js = music.audition_js("https://runtime.example/pyodide/")
        said = json.loads(re.search(r"const words = (\{.*?\}), word = ", js)[1])
        self.assertEqual(said, {name: text for name, text in music.WORDS.items() if name.startswith("song_")})
        used = set(re.findall(r'words\.(song_\w+)|word\("(song_\w+)"', js)) | set(re.findall(r'said\("(song_\w+)"\)', js))
        used = {name for pair in used for name in (pair if isinstance(pair, tuple) else (pair,)) if name}
        self.assertTrue(used <= set(said), used - set(said))

    def test_manuscript_code_markup_is_confined_to_syntax_prose(self):
        """A manuscript edit must not introduce HTML markup or quotes into control attributes."""
        from html import escape
        from unittest.mock import patch

        text = '`C4 & "note"` <tag>'
        with patch.dict(music.WORDS, {"song_voice_of": "{name}: " + text, "song_syntax_notes": text}):
            self.assertEqual(music._said("song_voice_of", name='Piano'), escape('Piano: ' + text, quote=True))
            self.assertEqual(music._said("song_syntax_notes", inline_code=True),
                             '<code translate="no">C4 &amp; &quot;note&quot;</code> &lt;tag&gt;')
