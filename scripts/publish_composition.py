"""🎵 The music studio's composer: its editor and Tone.js player, mounted in the listen panel (tools/#listen, #composition).
The song model (parts → order → notes) and the player are PySaiyanWeBoo's studio-audio.js."""
import argparse
from pathlib import Path

PLAYER = "tools/listen/audition.mjs"   # 🎵 the player beside the card's folder: its ../vendor/ is the screen's tools/vendor/

EDITOR_HTML = """<section id="composition" class="ui-panel" data-music-editor data-ui-records>
  <h2>Tone.js で作曲する</h2>
  <label class="ui-field">メロディ（空白区切りの音名）
    <textarea class="ui-input" id="song-notes" data-ui-draft="portfolio-song-notes" rows="2">C4 E4 G4 C5</textarea>
  </label>
  <div class="ui-studio-row">
    <label>音の長さ <select class="ui-input" id="song-unit" data-ui-draft="portfolio-song-unit"><option value="4">四分音符</option><option value="8" selected>八分音符</option></select></label>
    <label>BPM <input class="ui-input" type="number" id="song-bpm" data-ui-draft="portfolio-song-bpm" value="120" min="30" max="300" required></label>
  </div>
  <div class="ui-studio-row">
    <button class="ui-button" id="song-melody" disabled>▶ メロディを再生</button>
    <button class="ui-button" id="song-stop">■ 停止</button>
  </div>
  <p class="ui-status" id="song-status" role="status"></p>
  <h3>曲順とコード進行</h3>
  <label class="ui-field">歌詞<textarea class="ui-input" id="song-lyrics" data-ui-draft="portfolio-song-lyrics" rows="4"></textarea></label>
  <label class="ui-field">パート別コード進行（パート名 = ローマ数字）<textarea class="ui-input" id="song-parts" data-ui-draft="portfolio-song-parts" rows="3">Aメロ = I V vi IV
サビ = IV V I I</textarea></label>
  <label class="ui-field">曲順（空白区切り）<input class="ui-input" id="song-order" data-ui-draft="portfolio-song-order" value="Aメロ サビ サビ"></label>
  <button class="ui-button" id="song-arrange">曲順に展開</button>
  <ol class="ui-current-items" id="song-sections" aria-label="曲順"></ol>
  <label class="ui-field">曲全体のコード進行<textarea class="ui-input" id="song-progression" rows="2" readonly></textarea></label>
  <div id="song-audio" class="ui-studio-row" hidden>
    <label>キー <select class="ui-input" id="song-key" data-ui-draft="portfolio-song-key"><option>C</option><option>D</option><option>E</option><option>F</option><option>G</option><option>A</option><option>B</option></select></label>
    <button class="ui-button" id="song-play">▶ 曲順で試聴</button>
    <button class="ui-button" id="song-arrangement-stop">■ 停止</button>
  </div>
</section>"""

def audition_js() -> str:
    """🎵 The audition player (an ES module the editor's page loads): it plays the notes the editor hands it and loads Tone on
    the first play gesture. Written here, in Python, as the site's other scripts are (no .mjs in the repository)."""
    return r"""import {setCurrentItem} from "../vendor/web-ui/js/current-item.js";
import "../vendor/web-ui/js/records.js";
import {arrangeSong, audioPlan, createAudioPlayer, planSong} from "../vendor/web-ui/js/studio-audio.js";

// PSWB's one player plays the notes the editor hands it (seconds), loads Tone on the first play gesture, and says
// where it is and when the last note ends; this page only turns that into words and the lit part.
let report = () => {};
let position;
const player = createAudioPlayer(() => import("../vendor/tone-studio.min.js"), undefined, 4000, {
  position: elapsed => position?.(elapsed),
  end: () => report("試聴が終わりました。"),
}, {gateRatio: 1}); // The editor's duration already includes its articulation; keep it unchanged.
const stop = () => player.stop();
document.addEventListener("studio-audio-stop", stop);
window.addEventListener("pagehide", stop);
document.addEventListener("studio-audio-play", async ({detail}) => {
  stop();
  ({report, position} = detail);
  const said = report;
  try {
    const count = await player.play(detail.notes.map(note => ({
      note: note.pitch ?? note.hz, start_us: note.start * 1e6, duration_us: note.duration * 1e6,
    })));
    if (count) said(count + "音を再生します。");
  } catch (error) {
    stop();
    said(error.message === "audio start timeout"
      ? "音源の起動がタイムアウトしました。"
      : "試聴できません: " + error.message);
  }
});
document.getElementById("song-audio").hidden = false;

if (document.querySelector("[data-music-editor]")) {
  const $ = id => document.getElementById(id);
  $("song-melody").onclick = () => {
    stop();
    if (!$("song-bpm").reportValidity()) return;
    const report = text => { $("song-status").textContent = text; };
    try {
      const plan = audioPlan($("song-notes").value, Number($("song-bpm").value), Number($("song-unit").value));
      const notes = plan.map(note => ({
        pitch: note.note, start: note.start_us / 1e6, duration: note.duration_us / 1e6,
      }));
      document.dispatchEvent(new CustomEvent("studio-audio-play", {detail: {notes, report}}));
    } catch (error) { report("音名を確認してください（例 C4 E4 G4）。" + error.message); }
  };
  $("song-melody").disabled = false;
  $("song-arrangement-stop").onclick = () => $("song-stop").click();
  const songSections = $("song-sections");
  function updateArrangement() {
    setCurrentItem(songSections, null);
    try {
      const parts = arrangeSong($("song-parts").value, $("song-order").value);
      songSections.replaceChildren(...parts.map(({name}) => {
        const item = document.createElement("li");
        item.textContent = name;
        return item;
      }));
      $("song-progression").value = parts.flatMap(part => part.chords).join(" ");
      $("song-status").textContent = "曲順に展開しました。";
      return parts;
    } catch (err) {
      songSections.replaceChildren();
      $("song-progression").value = "";
      $("song-status").textContent = err.message;
      return null;
    }
  }
  $("song-arrange").onclick = () => {
    $("song-stop").click();
    updateArrangement();
  };
  $("song-stop").onclick = () => {
    document.dispatchEvent(new Event("studio-audio-stop"));
    setCurrentItem(songSections, null);
    $("song-status").textContent = "停止しました。";
  };
  $("song-play").onclick = () => {
    $("song-stop").click();
    const parts = updateArrangement();
    if (!parts || !$("song-bpm").reportValidity()) return;
    try {
      const key = $("song-key").value;
      const bpm = Number($("song-bpm").value);
      const {notes, starts} = planSong(parts, key, bpm);
      document.dispatchEvent(new CustomEvent("studio-audio-play", { detail: {
        notes,
        report: text => { $("song-status").textContent = text; },
        position: elapsed => setCurrentItem(songSections, elapsed === null ? null : starts.findLastIndex(start => start <= elapsed)),
      } }));
    } catch (err) { $("song-status").textContent = err.message; }
  };
}
"""

def attach_music_view(panels):
    """Mount the composer in the music view (``tools/#listen``); False when that view is not staged or the composer is already
    there. No other tool's page is read: the model and the player come with PySaiyanWeBoo's modules."""
    music = "tools/#listen"
    lab, owner = panels.get(music, (None, None))
    # The original listen panel remains after mounting; use the mounted editor as the repeat-call guard.
    if not lab or b"data-music-editor data-ui-records>" in lab:
        return False
    panel = b'<details class="ui-panel listen-preview"'
    if panel not in lab or b"</body>" not in lab:
        raise ValueError("The staged music view needs the listening disclosure and closing body")
    player = f'<script type="module" src="/{PLAYER}"></script>'.encode()
    panels[music] = (lab.replace(panel, EDITOR_HTML.encode() + panel, 1).replace(b"</body>", player + b"</body>", 1), owner)
    return True


def publish(site):
    """Check the staged music view has the player it loads; ⏸ False when the composer is not mounted (no listen panel)."""
    shell = site / "tools/index.html"
    if 'data-music-editor data-ui-records>' not in (shell.read_text(encoding="utf-8") if shell.is_file() else ""):
        print("⏸ 🎵 the composer is not staged (no listen panel in this build)")
        return False
    if not (site / PLAYER).is_file() or not (site / "tools/vendor/web-ui/js/studio-audio.js").is_file():
        raise ValueError("The staged music view needs its player and PySaiyanWeBoo's studio-audio.js")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="path to the staged site")
    publish(parser.parse_args().site)
