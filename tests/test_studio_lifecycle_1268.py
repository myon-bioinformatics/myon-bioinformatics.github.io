"""Regression tests for #1268 (model-studio, listen-compose, motion export/audio lifecycle)."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestStudioLifecycle1268(unittest.TestCase):
    def test_model_studio_save_and_webgl_status(self):
        text = (ROOT / "scripts" / "model_studio.py").read_text(encoding="utf-8")
        # Workspace load must call prepareSave(data) so save/export buttons stay visible.
        ws_branch = re.search(r"else if \(loadedWorkspace\) \{(.*?)\n    \} else \{", text, re.S)
        self.assertIsNotNone(ws_branch)
        self.assertIn("prepareSave(data);", ws_branch.group(1))
        # WebGL unavailability must not be overwritten with "editable".
        self.assertIn('say(failure === "webgl_unavailable" ? "webgl_unavailable" : "editable");', text)
        # Re-entry disabled guards and UTF-8 charset MIMEs.
        self.assertIn("if (!workspace || saveWs.disabled) return;", text)
        self.assertIn("if (!data || save.disabled) return;", text)
        self.assertIn('"model-workspace.json", JSON.stringify(payload, null, 2) + "\\n", "application/json;charset=utf-8"', text)
        self.assertIn('"model-workspace.toon", text, "text/plain;charset=utf-8"', text)
        self.assertIn('"mesh3d.json", JSON.stringify(data, null, 2) + "\\n", "application/json;charset=utf-8"', text)
        self.assertIn('"mesh3d.toon", text, "text/plain;charset=utf-8"', text)
        self.assertIn('downloadText("local-marker.svg", svg, "image/svg+xml;charset=utf-8");', text)

    def test_publish_composition_audio_lifecycle_and_a11y(self):
        text = (ROOT / "scripts" / "publish_composition.py").read_text(encoding="utf-8")
        css = (ROOT / "scripts" / "listen_lab.py").read_text(encoding="utf-8")
        # Accessible save label & keyboard-focusable visually-hidden file inputs (preserving test_tooling.py prefixes).
        self.assertIn('id="song-save" data-chrome-io="{w("song_export")}" title="{w("song_export")}" aria-label="{w("song_export")}"', text)
        self.assertIn('id="song-open" accept=".musicxml,.xml" data-chrome-io="{w("song_import")}" class="ui-visually-hidden"', text)
        self.assertIn('id="song-open-toon" accept=".toon,text/plain" data-chrome-io="{w("song_import_toon")}" class="ui-visually-hidden"', text)
        self.assertIn("label.ui-button:has(input.ui-visually-hidden:focus-visible)", css)
        self.assertIn('id="song-timeline-status" role="status" hidden', text)
        self.assertIn('id="song-mic-meter" hidden', text)
        # Web Audio lifecycle fixes.
        self.assertIn('padAudio.resume().catch(() => {});', text)
        stop_mic = re.search(r"const stopMic = \(\) => \{(.*?)\n  \};", text, re.S)
        self.assertIsNotNone(stop_mic)
        self.assertNotIn("sampleRequest", stop_mic.group(1))
        self.assertNotIn("stopSample", stop_mic.group(1))
        self.assertIn("const stopAllAudio = () => { stopMic(); stopSampleRec(); stopOutputTest(); };", text)
        self.assertIn("if (!micStream) await startMic();", text)
        self.assertNotIn('await $("song-cochlea-mic").click()', text)
        self.assertIn("rec.onerror = event =>", text)
        self.assertIn('if (!chunks.length) throw new Error("empty recording");', text)
        self.assertIn("new Blob(chunks, rec.mimeType ? {type: rec.mimeType} : undefined)", text)
        self.assertIn("src.onended = cleanup(src);", text)
        self.assertIn("osc.onended = cleanup(osc);", text)
        self.assertIn("osc.onended = release;", text)
        self.assertIn("panner?.disconnect();", text)
        # Pad persistence failure must warn instead of silently swallowing.
        self.assertEqual(text.count("try { await rememberPadSample(pad.index, sample); } catch { persisted = false; }"), 2)
        # Export MIMEs with UTF-8 charset.
        self.assertIn('"application/vnd.recordare.musicxml+xml;charset=utf-8"', text)
        self.assertIn('"song.toon", text, "text/plain;charset=utf-8"', text)

    def test_motion_lab_export_controls_and_recorder(self):
        text = (ROOT / "scripts" / "motion_lab.py").read_text(encoding="utf-8")
        # Both secondary export buttons declare data-ui-operation(-en) for project_pages.py notification panel.
        self.assertIn('id="video-export-mp4" data-ui-operation=', text)
        self.assertIn('id="video-annotation-gif" data-ui-operation=', text)
        self.assertIn("let activeExportControl = $(\"video-export\");", text)
        self.assertIn("const exportStatus = (status, progress = null, control = activeExportControl) =>", text)
        self.assertIn('const exportControl = mp4 ? $("video-export-mp4") : $("video-export");', text)
        self.assertIn('const fallbackMime = mp4 ? (narration.length ? nativeMp4AudioType : nativeMp4Type) : audioOnly ? "audio/webm" : "video/webm";', text)
        self.assertIn("recorder.onerror = event => reject(event?.error || new Error(\"MediaRecorder error\"));", text)
        self.assertIn('const btn = $("video-save-plan");\n  if (btn.disabled) return;\n  btn.disabled = true;', text)
        self.assertIn('{type: "text/plain;charset=utf-8"}', text)
        self.assertIn('{type: "application/json;charset=utf-8"}', text)


if __name__ == "__main__":
    unittest.main()
