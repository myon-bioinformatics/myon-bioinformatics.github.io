"""Publish the music editor and Tone.js player around Ironmate’s composition model."""
import argparse
from html import escape, unescape
from pathlib import Path
import re

_FRAME = re.compile(r'(<section id="browser-tools"[^>]*><template><iframe[^>]*\bsrcdoc=")([^"]*)(")')


EDITOR_HTML = """<section id="composition" class="ui-panel" data-music-editor data-ui-records>
  <h2>Tone.js で作曲する</h2>
  <label class="ui-field">メロディ（空白区切りの音名）
    <textarea class="ui-input" id="song-notes" data-ui-draft="portfolio-song-notes" rows="2">C4 E4 G4 C5</textarea>
  </label>
  <div class="ui-studio-row">
    <label>音の長さ <select class="ui-input" id="song-unit" data-ui-draft="portfolio-song-unit"><option value="4">四分音符</option><option value="8" selected>八分音符</option></select></label>
    <label>BPM <input class="ui-input" type="number" id="song-bpm" data-ui-draft="ironmate-song-bpm" value="120" min="30" max="300" required></label>
  </div>
  <div class="ui-studio-row">
    <button class="ui-button" id="song-melody" disabled>▶ メロディを再生</button>
    <button class="ui-button" id="song-stop">■ 停止</button>
  </div>
  <p class="ui-status" id="song-status" role="status"></p>
  <h3>曲順とコード進行</h3>
  <label class="ui-field">歌詞<textarea class="ui-input" id="song-lyrics" data-ui-draft="ironmate-song-lyrics" rows="4"></textarea></label>
  <label class="ui-field">パート別コード進行（パート名 = ローマ数字）<textarea class="ui-input" id="song-parts" data-ui-draft="ironmate-song-parts" rows="3">Aメロ = I V vi IV
サビ = IV V I I</textarea></label>
  <label class="ui-field">曲順（空白区切り）<input class="ui-input" id="song-order" data-ui-draft="ironmate-song-order" value="Aメロ サビ サビ"></label>
  <button class="ui-button" id="song-arrange">曲順に展開</button>
  <ol class="ui-current-items" id="song-sections" aria-label="曲順"></ol>
  <label class="ui-field">曲全体のコード進行<textarea class="ui-input" id="song-progression" rows="2" readonly></textarea></label>
  <div id="song-audio" class="ui-studio-row" hidden>
    <label>キー <select class="ui-input" id="song-key" data-ui-draft="ironmate-song-key"><option>C</option><option>D</option><option>E</option><option>F</option><option>G</option><option>A</option><option>B</option></select></label>
    <button class="ui-button" id="song-play">▶ 曲順で試聴</button>
    <button class="ui-button" id="song-arrangement-stop">■ 停止</button>
  </div>
</section>"""

_LISTEN = re.compile(r'(<section id="listen"[^>]*><template>)(.*?)(</template></section>)', re.DOTALL)
_LISTEN_ENTRY = ('<main class="ui-page"><a href="#composition">🎵 作曲する・試聴する</a></main>'
                 '<script>if (location.hash.split("?")[0] === "#listen") location.replace("#composition");</script>')


def join_listen(shell):
    """Put one listen panel after the existing Studio iframe, not in another copy of the Studio."""
    frame, listen = _FRAME.search(shell), _LISTEN.search(shell)
    if not frame or not listen or 'id="listen-lab"' not in listen[2]:
        raise ValueError("The staged Studio needs the generated listen panel")
    end = frame.end()
    close = "></iframe></template></section>"
    if not shell.startswith(close, end):
        raise ValueError("Unexpected staged Studio frame shape")
    insert = end + len("></iframe>")
    # The outer document owns the player and its relative URLs. The Studio's srcdoc and CSP stay untouched.
    edits = [(insert, insert, listen[2]), (listen.start(2), listen.end(2), _LISTEN_ENTRY)]
    for start, stop, replacement in sorted(edits, reverse=True):
        shell = shell[:start] + replacement + shell[stop:]
    return shell



def audition_js() -> str:
    """🎵 The audition player (an ES module the editor's page loads): it plays the notes the editor hands it and loads Tone on
    the first play gesture. Written here, in Python, as the site's other scripts are (no .mjs in the repository)."""
    return r"""import {setCurrentItem} from "../vendor/web-ui/js/current-item.js";
import "../vendor/web-ui/js/records.js";
import {audioPlan} from "../vendor/web-ui/js/studio-audio.js";
import {startTask} from "../vendor/web-ui/js/async-task.js";

// Synthesize the notes supplied by the editor. Load Tone on the first play gesture.
let generation = 0;
let voice;
let frame;
let clearPosition;
let startup;
function stop() {
  generation++;
  startup?.cancel();
  startup = undefined;
  cancelAnimationFrame(frame);
  voice?.dispose();
  voice = undefined;
  clearPosition?.();
  clearPosition = undefined;
}
document.addEventListener("studio-audio-stop", stop);
window.addEventListener("pagehide", stop);
document.addEventListener("studio-audio-play", async ({detail: {notes, report, position}}) => {
  stop();
  const current = generation;
  try {
    startup = startTask(async signal => {
      const tone = await import("../vendor/tone-studio.min.js");
      signal.throwIfAborted();
      await tone.start();
      return tone;
    }, {timeoutMs: 4000});
    const tone = await startup.promise;
    if (current !== generation) return;
    startup = undefined;
    voice = new tone.Synth({volume: -18, oscillator: {type: "sine"}}).toDestination();
    const start = tone.now() + 0.05;
    const context = tone.getContext().rawContext;
    const end = Math.max(...notes.map(note => note.start + note.duration));
    for (const note of notes) voice.triggerAttackRelease(note.pitch ?? note.hz, note.duration, start + note.start);
    clearPosition = () => position?.(null);
    function update() {
      const elapsed = context.currentTime - start;
      if (elapsed >= end) {
        stop();
        report("試聴が終わりました。");
        return;
      }
      if (elapsed >= 0) position?.(elapsed);
      frame = requestAnimationFrame(update);
    }
    frame = requestAnimationFrame(update);
    report(notes.length + "音を再生します。");
  } catch (error) {
    if (current === generation) {
      stop();
      report(error.name === "TimeoutError"
        ? "音源の起動がタイムアウトしました。"
        : "試聴できません: " + error.message);
    }
  }
});
document.getElementById("song-audio").hidden = false;

// Older Ironmate builds already bind their own editor.
if (document.querySelector("[data-music-editor]")) {
  const model = globalThis.IronmateComposition;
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
      const parts = model.arrangeSong($("song-parts").value, $("song-order").value);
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
      const {notes, starts} = model.planSong(parts, key, bpm);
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
    """Move the hosted editor into the listening view before PSWB indexes the hash routes."""
    tools, music = "tools/browser-tools/index.html", "tools/#listen"
    page, repo = panels.get(tools, (None, None))
    lab, owner = panels.get(music, (None, None))
    if not page or not lab:
        return False
    marker = rb'<section id="composition" data-ironmate-composition>.*?</section>'
    # Browser Tools keeps its navigation link. PSWB discovers #composition in the music view.
    page, count = re.subn(marker, b"", page, count=1, flags=re.S)
    if not count:
        return False
    page = page.replace(b'<a href="#composition">', b'<a target="_top" href="/tools/#composition">')
    panel = b'<details class="ui-panel listen-preview"'
    if panel not in lab:
        raise ValueError("The staged music view needs the listening disclosure")
    # The provider's combined model reads its inert package metadata at initialization.
    # Keep that contract even when only its composition API is used in this document.
    metadata = re.search(rb'<script type="application/json" id="workbench-shell">[^<]*</script>', page)
    if not metadata:
        raise ValueError("The staged Ironmate model needs its workbench-shell metadata")
    modules = (metadata[0] + b'<script src="/tools/slide-studio/model.js"></script>'
               b'<script type="module" src="/tools/browser-tools/audition.mjs"></script>')
    lab = lab.replace(panel, EDITOR_HTML.encode() + panel, 1).replace(b"</body>", modules + b"</body>", 1)
    panels[tools], panels[music] = (page, repo), (lab, owner)
    return True


def publish(site):
    """Attach audio to a legacy framed editor, or verify the assets of the native music view."""
    directory, shell = site / "tools/browser-tools", site / "tools/index.html"
    html = shell.read_text(encoding="utf-8") if shell.is_file() else ""
    if 'data-music-editor data-ui-records>' in html:
        if not (site / "tools/slide-studio/model.js").is_file() or not (directory / "audition.mjs").is_file():
            raise ValueError("The staged music view needs its model and player")
        return True
    frame = _FRAME.search(html)
    page = unescape(frame[2]) if frame else ""
    if 'id="song-audio"' not in page:
        print("⏸ 🎵 Ironmate's arrangement editor is not staged yet: no audition player")
        return False
    if not (directory / "async-task.js").is_file():
        raise ValueError("The staged Ironmate tools must include async-task.js")
    (directory / "audition.mjs").write_text(audition_js(), encoding="utf-8")         # 🎵 the player, written from here
    page = page.replace("</body>", '<script type="module" src="/tools/browser-tools/audition.mjs"></script></body>', 1)
    # Keep the shared screen's title and listening panel in sync with in-frame navigation.
    page = re.sub(r'<a href="#(composition|features|brand)">',
                  r'<a target="_top" href="/tools/#\1">', page)
    attached = html[:frame.start(2)] + escape(page) + html[frame.end(2):]
    shell.write_text(join_listen(attached), encoding="utf-8")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="path to the staged site")
    publish(parser.parse_args().site)
