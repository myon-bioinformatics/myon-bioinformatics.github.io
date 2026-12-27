"""The music mount needs the listen panel alone; no other tool's page is read or changed."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from scripts.cli_support import load_module

music = load_module("portfolio_publish_composition", "scripts/publish_composition.py")

SLIDES = "tools/slide-studio/index.html"
LISTEN = "tools/#listen-compose"
METADATA = b'<script type="application/json" id="workbench-shell">{"origin":"slides"}</script>'


class CompositionMountTests(unittest.TestCase):
    def setUp(self):
        self.panels = {
            LISTEN: (b'<body><details class="ui-panel listen-preview"></details></body>', None),
            SLIDES: (b'<body><a href="#composition">Slides</a>' + METADATA + b"</body>", "Ironmate"),
        }

    def test_publish_cli_does_not_import_the_composer_provider(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-S", "scripts/publish_composition.py", directory],
                cwd=root, check=True, capture_output=True, text=True,
            )
        self.assertIn("the composer is not staged", result.stdout)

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
        player = music.audition_js('https://runtime.example/pyodide/')
        self.assertIn("appearanceFontCss", player)
        self.assertIn("node.style.fontFamily = family", player)
        self.assertIn('node.style.removeProperty("font-weight")', player)
        self.assertNotIn("node.style.font = font", player)
        self.assertIn("[data-track-name], [data-track-text], .ui-media-label, .ui-media-clip", player)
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
        self.assertEqual(doc.count(b'data-track-solo'), len(music.song()['tracks']))
        self.assertEqual(doc.count(b'data-track-mute'), len(music.song()['tracks']))
        self.assertEqual(doc.count(b'data-track-now'), len(music.song()['tracks']))
        js = music.audition_js('https://runtime.example/pyodide/')
        self.assertIn('allRows.some(row => row.solo)', js)
        self.assertIn('words.song_all_muted', js)
        self.assertIn('resetNow()', js)
        self.assertIn(b'id="song-channel"', doc)
        self.assertIn(b'id="song-pad"', doc)
        self.assertIn(b'id="song-pad-family"', doc)
        self.assertIn(b'id="song-pad-assign"', doc)
        self.assertIn('const PAD_SLOTS = 1024;', js)
        self.assertIn('buildSoundPads(receipt.voices)', js)
        self.assertIn(b'id="song-pad-register"', doc)
        self.assertIn(b'data-song-pad-sampler', doc)
        self.assertLess(doc.index(b'id="song-pad-register"'), doc.index(b'data-xy-panel'))
        # 🗂️ the core stays in sight (basics, tracks, keyboard); 🎛 pads, 🎨 look and 📝 lyrics fold after it, closed, each with its controls inside
        folds = re.findall(rb'<details class="ui-panel listen-fold" id="([a-z-]+)" data-[a-z]+-panel>(.*?)</details>', doc, re.S)
        self.assertEqual([name for name, _ in folds], [b"song-pads", b"song-look", b"song-lyrics-fold"])
        for (_, body), inside in zip(folds, ((b'id="song-channel"', b'id="song-pad"', b'id="song-pad-assign"', b'id="song-sample-rec"', b'id="song-pad-register"', b'id="song-pad-status"'),
                                             (b"data-song-appearance-host",), (b'id="song-lyrics"', b'id="song-lyrics-note"'))):
            for mark in inside:
                self.assertIn(mark, body)
        self.assertLess(doc.index(b'id="song-pc-bind"'), doc.index(b'id="song-pads"'))
        self.assertLess(doc.index(b'id="song-lyrics"'), doc.index(b'data-xy-panel'))
        self.assertIn(b'aria-labelledby="song-lyrics-label"', doc)
        # 👂 the cochlea panel is one piece (cochlea_html), after the other folds
        self.assertEqual(doc.count(music.cochlea_html().encode()), 1)
        self.assertLess(doc.index(b'data-soundtest-panel'), doc.index(b'data-cochlea-panel'))
        self.assertIn('rememberPadSample(pad.index, sample)', js)
        self.assertIn('voice.dataset.trackVoice = track.voice', js)
        self.assertIn('const kept = voice.dataset.trackVoice || voice.value', js)

    def test_sound_bank_fills_1024_pads_from_registered_voices(self):
        voices = {}
        for name in ("sine", "triangle", "square", "sawtooth"):
            voices[name] = {"icon": "", "instrument": "Synth", "options": {}}
        for name in ("guitar", "piano", "harmonium", "organ", "harp", "violin", "contrabass",
                     "flute", "bassoon", "trumpet", "french-horn", "trombone", "tuba", "xylophone"):
            voices[name] = {"icon": "", "instrument": "Sampler", "options": {"urls": {"C4": "a.mp3", "E4": "b.mp3"}}}
        voices["drums"] = {"icon": "", "instrument": "Sampler",
                           "options": {"urls": {key: "a.flac" for key in
                                                ("C2", "D2", "F#2", "A2", "A#2", "B2", "C#3", "D3", "G#3")}}}
        for name in ("scratch", "backspin", "dog", "rooster", "crow", "bell", "door", "swoosh", "snap"):
            voices[name] = {"icon": "", "instrument": "Sampler", "options": {"urls": {"C4": "a.flac"}}}
        bank = music.sound_bank(voices)
        self.assertEqual(len(bank), 1024)
        self.assertEqual([pad["index"] for pad in bank], list(range(1024)))
        self.assertEqual({pad["voice"] for pad in bank}, set(voices))
        self.assertEqual({pad["kind"] for pad in bank}, {"wave", "instrument", "drum", "sfx"})
        self.assertEqual(len({(pad["voice"], pad["midi"]) for pad in bank}), 1024)
        self.assertTrue(all(pad["note"] for pad in bank))
        with self.assertRaises(ValueError):
            music.sound_bank({})

    def test_live_music_design_mount_preserves_fixed_regions(self):
        import pysaiyanweboo as ui
        from scripts import listen_lab
        from html.parser import HTMLParser
        from unittest.mock import patch

        # This mounts the real UI without generating or playing any audio.
        doc = listen_lab.listen_document(ui, {"rate": 8000, "clips": []})
        panels = {LISTEN: (doc.encode(), None)}
        self.assertTrue(music.attach_music_view(panels))
        self.assertFalse(music.attach_music_view(panels))
        class Regions(HTMLParser):
            def __init__(self):
                super().__init__()
                self.regions, self.labels, self.spec = [], {}, None
            def handle_starttag(self, tag, attrs):
                row = dict(attrs)
                if row.get("data-ui-design-scope") == "listen-compose":
                    self.spec = json.loads(row["data-music-design"])
                if "data-ui-design-region" in row:
                    self.regions.append((row["data-ui-design-region"], "data-ui-design-live" in row))
                if "data-ui-design-iconic" in row:
                    self.labels[row.get("id", tag)] = (row["data-ui-design-iconic"], row["data-ui-design-words"])
        result = Regions()
        result.feed(panels[LISTEN][0].decode())
        self.assertEqual(result.regions, [("composer", True), ("listening", True)])
        self.assertEqual(result.spec["regions"], ["composer", "listening"])
        self.assertEqual(result.spec["movable"], [])
        self.assertEqual(result.spec["default"], "standard")
        self.assertEqual([p["labels"] for p in result.spec["presets"]], ["iconic", "words"])
        self.assertEqual(result.labels["song-play"], ("▶ 再生", "再生"))
        self.assertEqual(result.labels["song-stop"], ("■ 停止", "停止"))
        self.assertEqual(result.labels["summary"], ("🎧 試聴する", "試聴する"))
        self.assertNotIn("song-sample-rec", result.labels)
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn("bindDesignPresets(home", js)
        self.assertEqual(js.count("createAudioPlayer("), 1)
        with patch.object(listen_lab._rm, "app_layout", return_value={"workspace": ["listening", "composer"]}):
            with self.assertRaisesRegex(ValueError, "retain their order"):
                listen_lab.listen_document(ui, {"rate": 8000, "clips": []})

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
    def test_manuscript_code_markup_is_confined_to_syntax_prose(self):
        """A manuscript edit must not introduce HTML markup or quotes into control attributes."""
        from html import escape
        from unittest.mock import patch

        text = '`C4 & "note"` <tag>'
        with patch.dict(music.WORDS, {"song_voice_of": "{name}: " + text, "song_syntax_notes": text}):
            self.assertEqual(music._said("song_voice_of", name='Piano'), escape('Piano: ' + text, quote=True))
            self.assertEqual(music._said("song_syntax_notes", inline_code=True),
                             '<code translate="no">C4 &amp; &quot;note&quot;</code> &lt;tag&gt;')


class AoiFormulaTests(unittest.TestCase):
    """📐 The studio's Hz and seconds against Aoi's unitcalc (vendor/unitcalc.py: exact fractions with units), not a second calculator:
    a pitch, a note value or a cochlea band the page uses that leaves its formula fails here."""

    def same(self, value, expression):
        from fractions import Fraction
        from scripts.cli_support import rich_markdown
        told = rich_markdown._equation_unitcalc().answer(expression)
        self.assertTrue(told["ok"], told)
        exact = Fraction(told["mid"])
        self.assertLessEqual(abs(Fraction(value) - exact), abs(exact) / 10 ** 12 + Fraction(told["rad"]), expression)

    def test_every_keypad_note_and_the_listening_chord_are_equal_tempered(self):
        signal, listen = music._signal(), load_module("portfolio_listen_lab", "scripts/listen_lab.py")
        for octave in range(1, 7):
            for step, name in enumerate(music.OCTAVE):
                self.same(signal.note_frequency(f"{name}{octave}"), f"440 Hz * 2^(({12 * (octave + 1) + step} - 69)/12) -> Hz")
        for hz, step in zip(listen.CHORD_HZ, (0, 4, 7), strict=True):
            self.same(hz, f"{listen.SINE_HZ} Hz * 2^({step}/12) -> Hz")

    def test_the_xy_pad_plays_and_shows_every_keys_scale(self):
        """🎼 Two octaves of each key the page offers (♯ minors too), in Node: the note is the key's own tonic + scale + 12 per 7 steps."""
        import json
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        js = music.audition_js("https://runtime.example/pyodide/")
        body = js[js.index("      const semi = NUMBER_ROW["):js.index("      const yCut = ")]
        self.assertIn("playKey(note, octave, transpose, voice)", js)
        self.assertIn("🎹 ${note}${octave} /", js)
        got = json.loads(subprocess.run(["node", "-e", re.search(r"const SEMITONES = .+?;", js)[0] + re.search(r"const NUMBER_ROW = .+?;", js)[0]
            + "let key; const $ = id => ({value: id === 'song-key' ? key : 4}), out = {};"
            "for (key of Object.keys(NUMBER_ROW)) { out[key] = []; for (let step = 0; step < 14; step++) {" + body +
            "out[key].push(12 * (octave + 1) + SEMITONES[note]);}} console.log(JSON.stringify(out))"],
            capture_output=True, text=True, check=True).stdout)
        letters, marks = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}, {"♯": 1, "♭": -1}   # the names read by hand, not by SSIS
        keys = [key for _, names in music.KEYS for key in names.split()]
        self.assertEqual(sorted(got), sorted(keys))
        for key in keys:
            tonic = letters[key[0]] + marks.get(key[1:2], 0)
            scale = (0, 2, 3, 5, 7, 8, 10) if key.endswith("m") else (0, 2, 4, 5, 7, 9, 11)
            self.assertEqual(got[key], [60 + tonic + 12 * octave + above for octave in (0, 1) for above in scale], key)

    def test_a_note_mark_lasts_its_value_at_the_songs_tempo(self):
        for row in music.DATA["notes"]:
            length = music._signal().note_plan("C4" + row["mark"], bpm=music.song()["bpm"])[0]["duration_us"]
            self.same(length, f"60 s / {music.song()['bpm']} * 4 / {row['value']} -> us")

    def test_the_cochlea_bands_are_evenly_spaced_on_the_erb_scale(self):
        """👂 Glasberg & Moore: equal ERB-rate steps make 1 + 0.00437 f a geometric row, which unitcalc's roots can say (it has no log)."""
        count, low, high = map(int, re.search(r"(\d+) ERB 帯域: (\d+)–(\d+) Hz", music.WORDS["song_cochlea_about"]).groups())
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn(f"kwargs: {{rate, channels: {count}, low_hz: {low}, high_hz: {high}}}", js)          # 🐍 what the page asks SSIS for
        for band in music._signal().cochlear_bands(rate=8000, channels=count, low_hz=low, high_hz=high):
            part = f"{band['channel']}/{count - 1}"
            ratio = f"((1 + 0.00437*{low})^(1 - {part}) * (1 + 0.00437*{high})^({part}))"
            self.same(band["center_hz"], f"({ratio} - 1) / (0.00437/Hz) -> Hz")
            self.same(band["bandwidth_hz"], f"24.7 Hz * {ratio} -> Hz")
