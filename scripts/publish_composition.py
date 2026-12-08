"""🎵 The music studio's composer: its editor and Tone.js player, mounted in the listen panel (tools/#listen, #composition).
The song model is Python, run in the page (Pyodide): QueRyu's arrange_text puts the parts in the song's order, SciSeqInfSuites'
note_plan / chord_plan give the notes their pitch and time. Playback and timeline are PySaiyanWeBoo's; 🎛 the voices
(〰️ … 🎸) are the ones MAKIMONO's Tone build registers (its receipt's ``voices``); the 🎼 sampled ones play recordings
MAKIMONO adopts (CC BY 3.0 edits of CC0 / unrestricted originals: the © beside the select credits their source; each
licence ships beside its folder)."""
import argparse
import json
from pathlib import Path

PLAYER = "tools/listen/audition.mjs"   # 🎵 the player beside the card's folder: its ../vendor/ is the screen's tools/vendor/
OCTAVE = "C D♭ D E♭ E F G♭ G A♭ A B♭ B".split()   # 🎹 one octave with its ♭ keys: the keypad (octave 4) and the song's key

EDITOR_HTML = """<section id="composition" class="ui-panel" data-music-editor data-ui-records>
  <h2>Tone.js で作曲する</h2>
  <label class="ui-field">メロディ（空白区切りの音名）
    <textarea class="ui-input" id="song-notes" data-ui-draft="portfolio-song-notes" rows="2">C4 E4 G4 C5</textarea>
  </label>
  <div class="ui-studio-row" id="song-keys" role="group" aria-label="🎹 押した音をメロディの最後に足す">""" + "".join(
    f'<button class="ui-button" type="button" data-note="{name}4">{name}</button>' for name in OCTAVE) + """<button class="ui-button" type="button" aria-label="⌫ 最後の音を消す">⌫</button></div>
  <div class="ui-studio-row">
    <label>音の長さ <select class="ui-input" id="song-unit" data-ui-draft="portfolio-song-unit"><option value="4">四分音符</option><option value="8" selected>八分音符</option></select></label>
    <label>BPM <input class="ui-input" type="number" id="song-bpm" data-ui-draft="portfolio-song-bpm" value="120" min="30" max="300" required></label>
    <label hidden>🎛 音色 <select class="ui-input" id="song-voice"></select> <a href="https://github.com/nbrosowsky/tonejs-instruments" title="🎼 録音: nbrosowsky/tonejs-instruments（CC BY 3.0）— University of Iowa MIS・VSCO 2 CE（CC0）・Freesound（CC0）">©</a></label>
  </div>
  <div class="ui-studio-row">
    <button class="ui-button" id="song-melody" disabled>▶ メロディを再生</button>
    <button class="ui-button" id="song-stop">■ 停止</button>
  </div>
  <p class="ui-status" id="song-status" role="status"></p>
  <div id="song-timeline" hidden></div>
  <p class="ui-status" id="song-timeline-status" hidden></p>
  <h3>曲順とコード進行</h3>
  <label class="ui-field">歌詞<textarea class="ui-input" id="song-lyrics" data-ui-draft="portfolio-song-lyrics" rows="4"></textarea></label>
  <label class="ui-field">パート別コード進行（パート名 = ローマ数字）<textarea class="ui-input" id="song-parts" data-ui-draft="portfolio-song-parts" rows="3">Aメロ = I V vi IV
サビ = IV V I I</textarea></label>
  <label class="ui-field">曲順（空白区切り）<input class="ui-input" id="song-order" data-ui-draft="portfolio-song-order" value="Aメロ サビ サビ"></label>
  <button class="ui-button" id="song-arrange">曲順に展開</button>
  <ol class="ui-current-items" id="song-sections" aria-label="曲順"></ol>
  <label class="ui-field">曲全体のコード進行<textarea class="ui-input" id="song-progression" rows="2" readonly></textarea></label>
  <div id="song-audio" class="ui-studio-row" hidden>
    <label>キー <select class="ui-input" id="song-key" data-ui-draft="portfolio-song-key">""" + "".join(f"<option>{name}</option>" for name in OCTAVE) + """</select></label>
    <button class="ui-button" id="song-play">▶ 曲順で試聴</button>
    <button class="ui-button" id="song-arrangement-stop">■ 停止</button>
  </div>
</section>"""

def python_sources(root: Path) -> dict[str, str]:
    """🐍 What the composer's Pyodide room loads (``tools/listen/python.json``): MAKIMONO's room module, QueRyu's row
    ordering and SSIS's note arithmetic, each as vendored."""
    from importlib.resources import files
    return {"makimono_pyodide.py": files("pswlib").joinpath("makimono_pyodide.py").read_text(encoding="utf-8"),
            "queryu.py": (root / "vendor/queryu.py").read_text(encoding="utf-8"),
            "ssislib/signal.py": (root / "vendor/ssislib/signal.py").read_text(encoding="utf-8")}


def audition_js(pyodide: str) -> str:
    """🎵 The audition player (an ES module the editor's page loads): it plays the notes the editor hands it and loads Tone on
    the first play gesture. 🐍 The song model is Python in a Pyodide room (``pyodide``: its runtime folder), booted when the
    editor is first touched. Written here, in Python, as the site's other scripts are (no .mjs in the repository)."""
    return r"""import {setCurrentItem} from "../vendor/pswb/js/current-item.js";
import "../vendor/pswb/js/records.js";
import {pythonRoom} from "../vendor/pswb/js/async-task.js";
import {createAudioPlayer} from "../vendor/pswb/js/studio-audio.js";
import {createMediaTimeline, mediaAudioTrack, mediaDurationUs, mediaSpanTrack, secondsToMediaUs} from "../vendor/pswb/js/media-timeline.js";

// PSWB plays the editor's integer-microsecond note plan. Its observed clock reports seconds;
// convert that position once for both the timeline and current section.
let report = () => {};
let position, active;
const timelineHost = document.getElementById("song-timeline");
const timelineStatus = document.getElementById("song-timeline-status");
const timeline = timelineHost && createMediaTimeline(timelineHost);
const player = createAudioPlayer(() => import("../vendor/tone-studio.min.js"), undefined, 4000, {
  position: elapsed => {
    const positionUs = elapsed === null ? null : secondsToMediaUs(elapsed);
    timeline?.position(positionUs);
    position?.(positionUs);
  },
  end: () => report("試聴が終わりました。"),
}, {gateRatio: 1}); // The editor's duration already includes its articulation; keep it unchanged.
// 🎛 The voices MAKIMONO's Tone build registers: its receipt lists them, so they are offered before Tone loads.
const voice = document.getElementById("song-voice");
if (voice) fetch(new URL("../vendor/tone-studio.build.json", import.meta.url)).then(r => r.ok ? r.json() : null).then(receipt => {
  const voices = Object.entries(receipt?.voices ?? {});
  if (!voices.length) return;
  voice.replaceChildren(...voices.map(([name, {icon}]) => new Option(`${icon} ${name}`, name)));
  voice.parentElement.hidden = false;
}).catch(() => {});
const stop = () => {
  player.stop();
  timeline?.position(null); // also resets a play cancelled before the player starts watching
  active = null;
  position = undefined;
};
document.addEventListener("studio-audio-stop", stop);
window.addEventListener("pagehide", stop);
document.addEventListener("studio-audio-play", async ({detail}) => {
  stop();
  ({report, position} = detail);
  const said = report, request = {};
  active = request;
  timeline?.clear();
  if (timelineStatus) timelineStatus.hidden = true;
  try {
    // Both the player and the display consume this one integer-microsecond plan.
    const plan = detail.notes;
    if (timeline) {
      try {
        const tracks = [mediaAudioTrack(plan)];
        const duration = mediaDurationUs(tracks);
        if (detail.sections) tracks.unshift(mediaSpanTrack(detail.sections.labels, detail.sections.starts_us,
          duration, {label: "曲順"}));
        timeline.render(tracks, duration, {label: "試聴タイムライン"});
      } catch (error) {
        // A display-only bound (e.g. overlap or a long section label) must not prevent an existing playable score.
        timeline.clear();
        if (timelineStatus) {
          timelineStatus.textContent = "タイムラインを表示できません: " + error.message;
          timelineStatus.hidden = false;
        }
      }
    }
    const count = await player.play(plan, voice?.value || undefined);
    if (active === request && count) said(count + "音を再生します。");
  } catch (error) {
    if (active !== request) return; // a cancelled audition cannot overwrite its successor's status
    stop();
    said(error.message === "audio start timeout"
      ? "音源の起動がタイムアウトしました。"
      : "試聴できません: " + error.message);
  }
});
document.getElementById("song-audio").hidden = false;

const editor = document.querySelector("[data-music-editor]");
if (editor) {
  const $ = id => document.getElementById(id);
  // 🐍 The song model is Python (MAKIMONO's Pyodide room): QueRyu puts the parts in the song's order, SSIS gives notes
  // their pitch and time. The room boots when the editor is first touched, so a play press seldom waits for it.
  const room = pythonRoom({runtime: PYODIDE, sources: new URL("./python.json", import.meta.url).href, module: "makimono_pyodide"});
  let booted, turn = 0;
  const boot = () => booted ??= room.boot().catch(error => { booted = undefined; throw error; });
  const told = error => String(error?.message ?? error).trim().split("\n").pop().replace(/^[\w.]+: /, "");   // Python's last line
  const python = async (module, name, ...args) => {
    try { await boot(); } catch (error) { throw Object.assign(new Error("⚠️ 🐍 Python を読み込めません: " + told(error)), {room: true}); }
    return JSON.parse(await room.call("invoke_json", [module, name, JSON.stringify({args})]));
  };
  const say = (error, hint) => error.room ? error.message : hint + told(error);   // the room's trouble is not the input's
  for (const touch of ["pointerdown", "focusin"]) editor.addEventListener(touch, () => boot().catch(() => {}), {once: true});
  $("song-melody").onclick = async () => {
    stop();
    if (!$("song-bpm").reportValidity()) return;
    const report = text => { $("song-status").textContent = text; }, mine = ++turn;
    try {
      report("⏳ 🐍");
      const notes = await python("ssislib.signal", "note_plan", $("song-notes").value, Number($("song-bpm").value), Number($("song-unit").value));
      if (mine === turn) document.dispatchEvent(new CustomEvent("studio-audio-play", {detail: {notes, report}}));
    } catch (error) { if (mine === turn) report(say(error, "音名を確認してください（例 C4 E4 G4）。")); }
  };
  $("song-melody").disabled = false;
  // 🎹 One octave of keys: a press adds its note at the melody's end (note_plan reads it as typed text), ⌫ takes the last off.
  $("song-keys").addEventListener("click", ({target}) => {
    const key = target.closest("button");
    if (!key) return;
    const notes = $("song-notes").value.split(/[\s,]+/).filter(Boolean);
    if (key.dataset.note) notes.push(key.dataset.note); else notes.pop();
    $("song-notes").value = notes.join(" ");
    $("song-notes").dispatchEvent(new Event("input", {bubbles: true}));   // the draft keeps it, as a typed change
  });
  $("song-arrangement-stop").onclick = () => $("song-stop").click();
  const songSections = $("song-sections");
  async function updateArrangement(mine) {
    setCurrentItem(songSections, null);
    try {
      $("song-status").textContent = "⏳ 🐍";
      const rows = await python("queryu", "arrange_text", $("song-parts").value, $("song-order").value);
      if (mine !== turn) return null;
      const parts = rows.map(([name, ...chords]) => ({name, chords}));   // a row: the part's name, then its chords
      songSections.replaceChildren(...parts.map(({name}) => {
        const item = document.createElement("li");
        item.textContent = name;
        return item;
      }));
      $("song-progression").value = parts.flatMap(part => part.chords).join(" ");
      $("song-status").textContent = "曲順に展開しました。";
      return parts;
    } catch (err) {
      if (mine !== turn) return null;
      songSections.replaceChildren();
      $("song-progression").value = "";
      $("song-status").textContent = say(err, "パートと曲順を確認してください。");
      return null;
    }
  }
  $("song-arrange").onclick = () => {
    $("song-stop").click();
    updateArrangement(turn);
  };
  $("song-stop").onclick = () => {
    turn++;                               // an answer Python is still working on is no longer wanted
    document.dispatchEvent(new Event("studio-audio-stop"));
    setCurrentItem(songSections, null);
    $("song-status").textContent = "停止しました。";
  };
  $("song-play").onclick = async () => {
    $("song-stop").click();
    const mine = turn, parts = await updateArrangement(mine);
    if (!parts || !$("song-bpm").reportValidity()) return;
    try {
      const {notes, starts_us} = await python("ssislib.signal", "chord_plan", parts, $("song-key").value, Number($("song-bpm").value));
      if (mine !== turn) return;
      document.dispatchEvent(new CustomEvent("studio-audio-play", { detail: {
        notes,
        sections: {labels: parts.map(part => part.name), starts_us},
        report: text => { $("song-status").textContent = text; },
        position: positionUs => setCurrentItem(songSections, positionUs === null ? null : starts_us.findLastIndex(start => start <= positionUs)),
      } }));
    } catch (err) { if (mine === turn) $("song-status").textContent = say(err, "コード・キー・BPM を確認してください。"); }
  };
}
""".replace("PYODIDE", json.dumps(pyodide))

def attach_music_view(panels):
    """Mount the composer in the music view (``tools/#listen``); False when that view is not staged or the composer is already
    there. No other tool's page is read: the model comes from QueRyu and SSIS, the player from PySaiyanWeBoo."""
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
    required = (PLAYER, "tools/vendor/pswb/js/studio-audio.js", "tools/vendor/pswb/js/media-timeline.js",
                "tools/listen/python.json",
                "tools/vendor/guitar-acoustic.LICENSE.txt")   # 🎸 the recordings' licence (CC BY 3.0) travels with them
    for asset in required:
        if not (site / asset).is_file():
            raise ValueError(f"The staged music view needs its player asset: {asset}")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="path to the staged site")
    publish(parser.parse_args().site)
