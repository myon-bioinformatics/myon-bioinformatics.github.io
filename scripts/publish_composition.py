"""Publish the music editor and Tone.js player around Ironmate’s composition model."""
import argparse
from html import escape, unescape
from pathlib import Path
import re

_FRAME = re.compile(r'(<section id="browser-tools"[^>]*><template><iframe[^>]*\bsrcdoc=")([^"]*)(")')


EDITOR_HTML = """<section id="composition" data-music-editor data-ui-records>
        <h2>🎵 音楽工房</h2>

        <label>歌詞<textarea id="song-lyrics" data-ui-draft="ironmate-song-lyrics" rows="4"></textarea></label>
        <label>パート別コード進行（パート名 = ローマ数字）<textarea id="song-parts" data-ui-draft="ironmate-song-parts" rows="3">Aメロ = I V vi IV
サビ = IV V I I</textarea></label>
        <label>曲順（空白区切り）<input id="song-order" data-ui-draft="ironmate-song-order" value="Aメロ サビ サビ"></label>
        <button id="song-arrange">曲順に展開</button>
        <ol class="ui-current-items" id="song-sections" aria-label="曲順"></ol>
        <label>曲全体のコード進行<textarea id="song-progression" rows="2" readonly></textarea></label>
        <fieldset id="song-audio" hidden><legend>曲を試聴</legend>
          <label>キー<select id="song-key" data-ui-draft="ironmate-song-key"><option>C</option><option>D</option><option>E</option><option>F</option><option>G</option><option>A</option><option>B</option></select></label>
          <label>BPM<input type="number" id="song-bpm" data-ui-draft="ironmate-song-bpm" value="120" min="30" max="300" required></label>
          <button id="song-play">▶ 曲順で試聴</button><button id="song-stop">■ 停止</button>
        </fieldset>
        <p id="song-status" role="status"></p>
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
import {startTask} from "./async-task.js";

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
    for (const note of notes) voice.triggerAttackRelease(note.hz, note.duration, start + note.start);
    clearPosition = () => position?.(null);
    function update() {
      const elapsed = context.currentTime - start;
      if (elapsed >= end) {
        clearPosition();
        clearPosition = undefined;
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
  const heading = document.querySelector("main > h1");
  const toolsHeading = heading.textContent;
  const toolsTitle = document.title;
  const musicTitle = $("composition").querySelector("h2").textContent;
  function updateTitle() {
    const music = location.hash.split("?")[0] === "#composition";
    document.title = music ? musicTitle : toolsTitle;
    heading.textContent = music ? musicTitle : toolsHeading;
  }
  window.addEventListener("hashchange", updateTitle);
  updateTitle();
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

def publish(site):
    """🎵 Returns True when the player was attached. ⏸ Until Ironmate's default branch has the arrangement editor (a pull
    request preview stages it from its branch), there is nothing to attach: the deploy goes on without audio. The editor is
    Browser Tools, framed in tools/index.html; the player loads from its folder (``/tools/browser-tools/audition.mjs``)."""
    directory, shell = site / "tools/browser-tools", site / "tools/index.html"
    html = shell.read_text(encoding="utf-8") if shell.is_file() else ""
    frame = _FRAME.search(html)
    page = unescape(frame[2]) if frame else ""
    # The standalone provider links to the hosted editor from this section.
    page = re.sub(r'<section id="composition" data-ironmate-composition>.*?</section>',
                  lambda _: EDITOR_HTML, page, count=1, flags=re.DOTALL)
    if 'id="song-audio"' not in page:
        print("⏸ 🎵 Ironmate's arrangement editor is not staged yet: no audition player")
        return False
    if not (directory / "async-task.js").is_file():
        raise ValueError("The staged Ironmate tools must include async-task.js")
    (directory / "audition.mjs").write_text(audition_js(), encoding="utf-8")         # 🎵 the player, written from here
    page = page.replace("</body>", '<script type="module" src="/tools/browser-tools/audition.mjs"></script></body>', 1)
    # Keep the shared screen's title and listening panel in sync with in-frame navigation.
    page = re.sub(r'<a href="#(composition|digest|features|brand)">',
                  r'<a target="_top" href="/tools/#\1">', page)
    attached = html[:frame.start(2)] + escape(page) + html[frame.end(2):]
    shell.write_text(join_listen(attached), encoding="utf-8")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="path to the staged site")
    publish(parser.parse_args().site)
