"""🎬 scripts/motion_lab.py: the video & GIF workshop panel, its player module, its 📝 manuscript scenes, and the Tools card."""
from __future__ import annotations

import contextlib
import io
import json
import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import urllib.parse
import wave
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from scripts.cli_support import load_module as _load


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


    @staticmethod
    def _wav(path, hz=440):
        rate = 16000
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            out.writeframes(b"".join(struct.pack("<h", round(8000 * math.sin(2 * math.pi * hz * i / rate)))
                                     for i in range(rate)))

    def _invoke(self, probe, path, *args):
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            status = probe.main([str(path), *args])
        return status, json.loads(stdout.getvalue())

    def _invalid(self, probe, path, *args):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exit:
            probe.main([str(path), *args])
        self.assertEqual(exit.exception.code, 2)

    def test_container_cover_picture_is_not_a_video_track(self):
        probe = _load("portfolio_motion_wave_check", "scripts/motion_wave_check.py")
        data = {"streams": [{"index": 0, "codec_type": "audio"},
                            {"index": 1, "codec_type": "video", "disposition": {"attached_pic": 1}}],
                "packets": [{"stream_index": 0, "pts_time": "0.0"},
                            {"stream_index": 1, "pts_time": "0.0"}]}
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "cover.mp3"
            file.touch()
            with patch.object(probe.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(data), "")) as run:
                self.assertEqual(probe.inspect_tracks(file), ({"audio": 0, "video": None}, None))
                self.assertEqual(run.call_count, 1)
            data["packets"] = [{"stream_index": 0, "pts_time": "nan"}]
            with patch.object(probe.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(data), "")):
                with self.assertRaisesRegex(ValueError, "Missing media packet timestamps"):
                    probe.inspect_tracks(file)

    @unittest.skipUnless(shutil.which("ffprobe"), "optional local media probe needs ffprobe")
    def test_actual_audio_only_track_and_non_media(self):
        probe = _load("portfolio_motion_wave_check", "scripts/motion_wave_check.py")
        with tempfile.TemporaryDirectory() as folder:
            # The content, not the extension, identifies this audio-only file.
            audio = Path(folder) / "sound.data"
            self._wav(audio)
            status, receipt = self._invoke(probe, audio, "--expect-tracks", "audio")
            self.assertEqual(status, 0)
            self.assertEqual(receipt["tracks"], {"audio": 0, "video": None})
            self.assertEqual(receipt["windows"], [])
            self.assertEqual(self._invoke(probe, audio, "--expect-tracks", "video")[0], 1)
            invalid = Path(folder) / "wrong.webm"
            invalid.write_text("not a media file", encoding="utf-8")
            self._invalid(probe, invalid, "--expect-tracks", "audio-video")
            playlist = Path(folder) / "local.m3u8"
            playlist.write_text(f"#EXTM3U\n#EXTINF:1,\n{audio.name}\n", encoding="utf-8")
            self._invalid(probe, playlist, "--expect-tracks", "audio")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "optional local media probe needs FFmpeg")
    def test_actual_video_only_and_audiovisual_track_contract(self):
        probe = _load("portfolio_motion_wave_check", "scripts/motion_wave_check.py")
        with tempfile.TemporaryDirectory() as folder:
            audio, video, combined = (Path(folder) / name for name in ("a.wav", "v.mp4", "av.mp4"))
            self._wav(audio)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=32x32:r=10:d=1",
                            "-c:v", "mpeg4", str(video)], check=True, capture_output=True, timeout=20)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video), "-i", str(audio),
                            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
                            str(combined)], check=True, capture_output=True, timeout=20)
            for path, kind, tracks in ((video, "video", {"audio": None, "video": 0}),
                                       (combined, "audio-video", {"audio": 1, "video": 0})):
                with self.subTest(kind=kind):
                    status, receipt = self._invoke(probe, path, "--expect-tracks", kind)
                    self.assertEqual(status, 0)
                    self.assertEqual(receipt["tracks"], tracks)
                    self.assertEqual(receipt["windows"], [])
                    self.assertEqual(self._invoke(probe, path, "--expect-tracks", "audio")[0], 1)
            self._invalid(probe, video, "--window", "0.1", "0.5", "silence")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "optional local media probe needs FFmpeg")
    def test_actual_audio_only_windows_do_not_pad_missing_audio(self):
        try:
            from ssislib.audio_probe import verify_audio_probe  # optional existing SSIS checkout
        except ImportError:
            self.skipTest("optional SSIS audio_probe checkout not on PYTHONPATH")
        probe = _load("portfolio_motion_wave_check", "scripts/motion_wave_check.py")
        with tempfile.TemporaryDirectory() as folder:
            tone, silence = (Path(folder) / name for name in ("tone.wav", "silence.wav"))
            self._wav(tone)
            self._wav(silence, hz=0)
            for path, hz in ((tone, "440"), (silence, "silence")):
                with self.subTest(hz=hz):
                    status, receipt = self._invoke(probe, path, "--expect-tracks", "audio", "--window", "0.1", "1.0", hz)
                    self.assertEqual(status, 0)
                    self.assertTrue(receipt["windows"][0]["ok"])
            # Existing window-only output remains an array; wrong pitch fails.
            status, result = self._invoke(probe, tone, "--window", "0.1", "0.8", "880")
            self.assertEqual(status, 1)
            self.assertIsInstance(result, list)
            self.assertFalse(result[0]["ok"])
            self._invalid(probe, silence, "--window", "0.8", "1.1", "silence")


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

    def test_panel_groups_sound_and_visual(self):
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
        self.assertIn('id="video-export"', self.page)
        self.assertIn(f'src="/{self.lab.PLAYER}"', self.page)
        self.assertEqual(set(self.parts), {self.lab.PANEL, self.lab.PLAYER, "tools/motion/speech.mjs", "tools/audio/python.json",
                                           "tools/vendor/speech/openjtalk-wasm-wrapper.js",
                                           *("tools/vendor/speech/" + name for name in self.lab.SPEECH_FILES)})
        self.assertIn("configureMemory", self.parts["tools/vendor/speech/openjtalk-wasm-wrapper.js"].decode())
        self.assertTrue(self.parts["tools/vendor/speech/open_jtalk_dic_utf_8-1.11.tar.gz"].startswith(b"\x1f\x8b"))

    def test_labels_notes_and_8px_controls_sit_where_they_act(self):
        import html
        import json
        import re

        # 🗣️ the narration box has a name; 🔇 what WebM leaves out is said by the export, not inside a closed ⋯ panel
        self.assertRegex(self.page, r'<textarea class="ui-input" id="video-speech" aria-label="[^"]+"')
        note = self.page.index('id="video-export-note"')
        self.assertLess(self.page.index('id="video-export"'), note)
        self.assertLess(note, self.page.index('class="ui-grid" data-video-workspace'))
        self.assertIn("WebM", self.page[note:self.page.index("</p>", note)])
        # Global IO belongs to the transport, not the currently selected editor tab.
        transport = self.page.split('id="video-transport"',1)[1].split('</div>',1)[0]
        for track, button in (("sfx", "video-sfx-files"), ("gif", "video-gif-files")):
            card = self.page[self.page.index(f'data-video-track="{track}"'):]
            card = card[:card.index("</fieldset>")]
            self.assertNotIn(f'id="{button}"', card)
            self.assertIn(f'id="{button}"', transport)
            self.assertEqual(self.page.count(f'id="{button}"'),1)
            self.assertIn(html.escape(self.lab.WORDS[f"{track}_open"], quote=True), transport[:transport.index(f'id="{button}"')])
        # External voice files use the existing timed clip input; the plan does not carry the assets.
        sfx = self.page.split('data-video-track="sfx"', 1)[1].split("</fieldset>", 1)[0]
        note_texts = json.loads(html.unescape(re.search(r"data-texts='([^']*)'", sfx)[1]))
        self.assertEqual(note_texts, {lang: self.lab.WORDS["sfx_note" + suffix] for lang, suffix in (("ja", ""), ("en", "_en"))})
        self.assertIn("利用許諾", note_texts["ja"])
        self.assertIn("計画保存に含まれない", note_texts["ja"])
        self.assertIn("credits separately", note_texts["en"])
        self.assertEqual(transport.count('id="video-sfx-files"'), 1)
        # 🎨 the appearance row's 🌐 option has its words (an empty first option read as a blank <select>), no math glyphs
        said = json.loads(html.unescape(re.search(r'data-words="([^"]*)"', self.page)[1]))
        self.assertTrue(said["studio_appearance_all"])
        self.assertFalse(re.search("[\U0001D400-\U0001D7FF]", json.dumps(said, ensure_ascii=False)))
        # 📏 8px steps: 48px rows, a 48px colour swatch, labels on one line, no fractional rem gaps left in the lab
        for rule in ("{block-size:48px;padding-block:0", "inline-size:48px;block-size:48px", "white-space:nowrap", "position:sticky"):
            self.assertIn(rule, self.lab.CSS)
        self.assertFalse(re.findall(r"(?:gap|padding|margin):[^;}]*\.\d+rem", self.lab.CSS))

    def test_whole_motion_design_uses_fixed_live_regions_and_canonical_preference(self):
        from pswlib import theme as psw_theme
        import copy
        import html
        import json
        import re
        import pysaiyanweboo as ui

        manuscript = self.lab._RM.read(self.lab.MANUSCRIPT)
        spec = self.lab._RM.app_designs(ui, manuscript, "motion")
        vocabulary = {"regions": ("preview", "tracks"), "movable": (), "variables": ("--ui-motion-gap","--ui-motion-tracks")}
        design = psw_theme.validate_design_presets(spec, **vocabulary)
        self.assertEqual([p["id"] for p in design["presets"]], ["standard","editing"])
        self.assertEqual([p["regions"] for p in design["presets"]], [["preview","tracks"]]*2)
        for mutation in ("reorder","bad-region","bad-length"):
            broken = copy.deepcopy(spec)
            row = broken["presets"][1]
            if mutation == "reorder":
                row["regions"] = ["tracks","preview"]
            elif mutation == "bad-region":
                row["regions"] = ["preview","<script>"]
            else:
                row["vars"]["--ui-motion-gap"] = "url(x)"
            with self.assertRaises(ValueError):
                psw_theme.validate_design_presets(broken, **vocabulary)
        self.assertIn('id="video-idle"', self.page)
        self.assertIn('<code translate="no">---</code>', self.page)
        self.assertIn('<code translate="no">|1500</code>', self.page)
        self.assertEqual(self.page.count('data-ui-design-region="preview" data-ui-design-live'),1)
        self.assertEqual(self.page.count('data-ui-design-region="tracks" data-ui-design-live'),1)
        self.assertNotIn("data-ui-design-movable",self.page)
        self.assertEqual(self.page.count('data-ui-draft="motion-design"'),1)
        self.assertEqual(json.loads(re.search(r'\}\)\(\.\.\.(\["motion-design-panel".+?\]), null\);',self.page)[1]),["motion-design-panel",design,"motion-design"])
        self.assertIn('<main class="ui-page" id="motion-design-panel" data-ui-design-scope="motion"',self.page)
        self.assertIn('data-ui-design-words="再生"',self.page)
        for id in ("video-stage","video-canvas","video-timeline","video-speech","motion-script","video-save-plan","gif-make"):
            self.assertEqual(self.page.count(f'id="{id}"'),1)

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
        self.assertIn('from "./speech.mjs"', self.player)
        self.assertIn("createSpeechAssets", self.player)
        self.assertIn("loadSpeech", self.lab.SPEECH_MJS)
        self.assertIn("waveformCodec(inRoom)", self.player)
        self.assertIn("data-video-voice", self.page)
        self.assertNotIn("speechSynthesis", self.player)   # 🗣️ the voice is the workshop's own, on every device
        self.assertIn("portfolio-video-plan/1", self.player)
        self.assertIn("requestAnimationFrame(tick)", self.player)
        self.assertIn("plan.tracks.map(({id, label, clips}) => ({id, label, clips}))", self.player)

    def test_manuscript_scenes_fill_speech_clips_and_the_gif_maker(self):
        import html
        import json
        import re

        self.assertLess(self.page.index('id="motion-script"'), self.page.index('id="video-speech"'))
        # One existing common artifact rail, with fixed reading order and independent dynamic track editors.
        tracks = self.page[self.page.index('<section data-video-tracks'):]
        panels = re.findall(r'<section data-video-page="([^"]+)"([^>]*)>', tracks)
        self.assertEqual([name for name, _ in panels], ["script", "sound", "visual", "look", "add", "gif-maker"])
        self.assertNotIn(" hidden", panels[0][1])
        self.assertTrue(all(" hidden" in attrs for _, attrs in panels[1:-1]))
        self.assertIn(" inert", panels[-1][1])
        self.assertIn('id="video-track-tabs"', tracks)
        self.assertIn('id="video-track-add"', tracks)
        self.assertIn('bindArtifactTabs(videoRail', self.player)
        self.assertNotIn('name="motion-tracks"', tracks)
        maker = tracks[tracks.index("data-motion-gif"):]
        self.assertIn('id="gif-make"', maker)
        self.assertIn('<option value="1000" selected>', maker)
        self.assertIn('value="1000" min="40"', self.page)
        self.assertEqual(self.page.count('id="gif-files"'), 1)
        self.assertIn("function bindMaker", self.page)                                             # PySaiyanWeBoo's gif.js
        box = re.search(r'<textarea[^>]*id="motion-script"[^>]*>', self.page)[0]
        scenes = json.loads(html.unescape(re.search(r'data-scenes="([^"]*)"', box)[1]))
        room = json.loads(html.unescape(re.search(r'data-room="([^"]*)"', box)[1]))
        self.assertEqual([scene["caption"] for scene in scenes], ["🎬 動画・GIF工房", "📊 道具の数", "📈 コマが増える"])
        self.assertEqual([scene["ms"] for scene in scenes], [1500, 2500, 2500])
        self.assertEqual([len(scene["frames"]) for scene in scenes], [0, 1, 1])               # ⬛ words alone, then a DRAgoWing figure each
        self.assertEqual([scene.get("mocks") for scene in scenes], [[], [], []])
        rich = _load("portfolio_motion_mocks", "tools/rich_markdown.py")
        mocked = rich.motion("""# 会話|1500

```toon
ui-mock:
  title: 会話
  chrome: phone
  parts[1]:
    - kind: text
      text: Tools
```
""", draw=lambda body: rich.render_fragment(body, build_time={}))
        self.assertEqual(mocked[0]["frames"], [])
        self.assertEqual(len(mocked[0]["mocks"]), 1)
        self.assertIn("aa-mock", mocked[0]["mocks"][0])
        framed = rich.motion("""# 画面|1800

```toon
frames:
  title: 画面
  frames[2]:
    - label: 会話
      ui-mock:
        parts[1]:
          - kind: text
            text: Tools
    - label: 動画
      ui-mock:
        parts[1]:
          - kind: text
            text: 再生
```
""", draw=lambda body: rich.render_fragment(body, build_time={}))
        self.assertEqual(len(framed[0]["mocks"]), 2)
        self.assertIn("会話", framed[0]["mocks"][0])
        self.assertIn("再生", framed[0]["mocks"][1])
        self.assertTrue(all(frame.startswith("data:image/svg+xml,%3Csvg ") for scene in scenes for frame in scene["frames"]))
        # 🐍 the room 📝 Better than Word ships: the bundles other rooms load too, then its own
        self.assertEqual(room["sources"], [*_load("portfolio_rich_markdown_rooms", "tools/rich_markdown.py").room_addresses(), "audio/python.json"])
        self.assertEqual(room["sources"][-2], "rich-markdown/python.json")
        voice = json.loads(self.parts["tools/audio/python.json"])
        self.assertEqual(voice["vendor/cli_args.py"], {"same": "cli_args.py"})
        self.assertEqual(voice["vendor/makimonolib/_cacherecycle.py"], {"same": "pswlib/cacherecycle.py"})
        for name, body in voice.items():
            if isinstance(body, str):
                provider = "LICENSE" if name == "talkcompress.LICENSE" else name
                self.assertEqual(body, (self.lab.ROOT / "vendor/talkcompress" / provider).read_text(encoding="utf-8"))
        for piece in ('["rich_markdown", "motion"', 'module: "makimono_pyodide"', "new DataTransfer()", '$("gif-names").checked = true'):
            self.assertIn(piece, self.player)

    def test_plan_is_kept_as_a_toon_original_by_ironmate(self):
        # 🧾 💾 writes video-plan.toon with Ironmate's dump_toon in the 📝 room; 📂 reads TOON with parse_toon and JSON as before.
        for piece in ('["ironlib.json_structure", "dump_toon"], plan', '["ironlib.json_structure", "parse_toon"], text',
                      '"video-plan.toon"', 'words.saved_plan_json'):
            self.assertIn(piece, self.player)
        self.assertIn('accept=".toon,application/json,.json"', self.page)
        from scripts.cli_support import toon as structure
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
        self.assertTrue(scenes[1]["frames"][0].startswith("data:image/svg+xml,%3Csvg "))
        self.assertEqual(scenes[2]["frames"], [])
        # 🖼️ a frame leaves its page, so it carries its namespace and the light scheme; a GIF never takes the next figure's SVG
        still = urllib.parse.unquote(scenes[1]["frames"][0])
        self.assertIn('<svg xmlns="http://www.w3.org/2000/svg" style="color-scheme:only light;color:#111;', still)
        ElementTree.fromstring(still.partition(",")[2])
        both = rich.motion(text.replace("\n\n---\n\n# 📊 止まる", ""), draw=draw)[0]["frames"]
        self.assertEqual([frame.partition(";")[0].partition(",")[0] for frame in both], ["data:image/gif", "data:image/svg+xml"])


if __name__ == "__main__":
    unittest.main()
