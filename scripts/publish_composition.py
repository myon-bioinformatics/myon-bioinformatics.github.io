"""🎵 The music studio's composer: its editor and Tone.js player, mounted in the listen panel (tools/#listen, #composition).
A song is tracks played together: each has a voice, a transposition and a text of stamped or typed tokens (a pitch and its
note value, as note marks ♬ ♪ ♩ 🎵 🎶). The song model is Python, run in the page (Pyodide): QueRyu's arrange_text puts a track's parts in the song's
order, SciSeqInfSuites' note_plan gives the tokens their pitch and time, Ironmate's music_xml keeps the song as MusicXML.
Playback and timeline are PySaiyanWeBoo's; 🎛 the voices (〰️ … 🎸 🥁 💿) are the ones MAKIMONO's Tone build registers (its
receipt's ``voices``); the recorded ones are OSS recordings MAKIMONO adopts (the © beside the keypad credits their
sources; each licence ships beside its folder). ⌨️ The PC keyboard plays the song key's scale on the number row
(``number_row``, from SSIS's note_plan), as YouTube's 0–9 jump along a video."""
import argparse
import importlib.util
import json
from html import escape
from pathlib import Path

PLAYER = "tools/listen/audition.mjs"   # 🎵 the player beside the card's folder: its ../vendor/ is the screen's tools/vendor/
OCTAVE = "C D♭ D E♭ E F G♭ G A♭ A B♭ B".split()   # 🎹 one octave with its ♭ keys: the keypad and the song's key
KEYS = (("長調（五度圏の順）", "C G D A E B G♭ D♭ A♭ E♭ B♭ F"), ("短調（平行調）", "Am Em Bm F♯m C♯m G♯m E♭m B♭m Fm Cm Gm Dm"))   # ⭕ the song's keys
# ⌨️ The PC keyboard (⌨️ PC鍵盤, on from the start): the number row is the song key's scale, 1 its own note. Only ⇧ Shift is added,
# because Ctrl / ⌘ / Alt with a digit switch the browser's tabs (Alt on Linux) and Alt with an arrow goes back or forward.
PC_KEYS = (("1〜7", "🎵 度数（1＝キーの音）"), ("8 9", "⤴️ 1・2 の1オクターブ上"), ("0", "⏸ 休符 null"),
           ("⇧ Shift + 1〜9", "♭ 半音下げ"), ("⇧ Shift + ← →", "⭕ キーを五度圏の隣へ"), ("⇧ Shift + ↑ ↓", "🎚 オクターブ"))
# 🎚 The tracks the editor starts with: (name, its voice in MAKIMONO's build, 🎹 chords, 🔁 loops, its text). One more row is one more track.
TRACKS = (("🎤 メロディ", "piano", False, False, "C4 E4 G4 C5"), ("🎹 コード", "guitar", True, False, "Aメロ = I V vi IV\nサビ = IV V I I"),
          ("🥁 リズム", "drums", False, True, "C2♩ F♯2♩ D2♩ F♯2♩"), ("💿 効果音", "scratch", False, False, ""))

EDITOR_HTML = """<section id="composition" class="ui-panel" data-music-editor data-ui-records>
  <h2>Tone.js で作曲する</h2>
  <div class="ui-studio-row">
    <label>キー <select class="ui-input" id="song-key" data-ui-draft="portfolio-song-key">""" + "".join(   # ⭕ the circle of fifths: each key beside its neighbours, the relative minors after
        f'<optgroup label="{label}">' + "".join(f"<option>{name}</option>" for name in names.split()) + "</optgroup>" for label, names in KEYS) + """</select></label>
    <label><abbr title="beats per minute（1分あたりの拍数）">BPM</abbr> <input class="ui-input" type="number" id="song-bpm" list="song-bpm-presets" inputmode="numeric" autocomplete="off" data-ui-draft="portfolio-song-bpm" value="120" placeholder="例：120" min="30" max="300" required></label>
    <datalist id="song-bpm-presets"><option value="60"><option value="80"><option value="100"><option value="120"><option value="140"><option value="160"></datalist>
    <label>曲順 <input class="ui-input" id="song-order" list="song-order-presets" autocomplete="off" autocapitalize="off" data-ui-draft="portfolio-song-order" value="Aメロ サビ サビ" placeholder="例：Aメロ サビ サビ"></label>
    <datalist id="song-order-presets"><option value="Aメロ サビ サビ"><option value="Aメロ Bメロ サビ"><option value="イントロ Aメロ サビ アウトロ"></datalist>
  </div>
  <div class="listen-grid" data-song-tracks role="group" aria-label="トラック">
""" + "".join(f"""  <fieldset class="ui-field" data-song-track="{name}">
    <legend>{name}</legend>
    <div class="ui-studio-row">
      <label hidden>🎛 <select class="ui-input" data-track-voice="{voice}" aria-label="{name} の音色"></select></label>
      <label title="トランスポーズ（半音）">🎚 <input class="ui-input" type="number" data-track-transpose autocomplete="off" data-ui-draft="portfolio-song-transpose-{index}" value="0" min="-24" max="24" step="1" required aria-label="{name} のトランスポーズ（半音）"></label>
      <label title="コードを1音ずつ鳴らす"><input type="checkbox" switch data-track-chords data-ui-draft="portfolio-song-chords-{index}"{" checked" if chords else ""} aria-label="{name} をコードとして鳴らす"> 🎹</label>
      <label title="曲の長さまで繰り返す"><input type="checkbox" switch data-track-loop data-ui-draft="portfolio-song-loop-{index}"{" checked" if loop else ""} aria-label="{name} を曲の長さまで繰り返す"> 🔁</label>
    </div>
    <textarea class="ui-input" data-track-text autocomplete="off" autocapitalize="off" data-ui-draft="portfolio-song-track-{index}" rows="2" placeholder="例：{escape((text or 'C4♩ null♩').splitlines()[0], quote=True)}" aria-label="{name}（音名・I〜vii・null は休符、♩ などの音符で長さ、コードは I7・♭III・I on III、( … )*2 で繰り返し。パート名 = … の行は曲順どおりに並びます）">{text}</textarea>
  </fieldset>
""" for index, (name, voice, chords, loop, text) in enumerate(TRACKS)) + """  </div>
  <div id="song-keys" role="group" aria-label="🎹 鍵盤（鳴らして、押した音を最後に触れたトラックの終わりに足す）">
    <div class="listen-piano">""" + "".join(
    f'<button class="{"listen-piano-black" if "♭" in name else "listen-piano-white"}" type="button" translate="no" data-note="{name}">{name}</button>' for name in OCTAVE) + """</div>
    <div class="ui-studio-row">""" + "".join(
    f'<button class="ui-button" type="button" translate="no" data-token="{name}">{name}</button>' for name in ("I", "II", "iii", "IV", "V", "vi", "vii", "null")) + """<button class="ui-button" type="button" aria-label="⌫ 最後の音を消す">⌫</button></div>
  </div>
  <div class="ui-studio-row">
    <label>オクターブ <select class="ui-input" id="song-octave" data-ui-draft="portfolio-song-octave">""" + "".join(f"<option{' selected' if octave == 4 else ''}>{octave}</option>" for octave in range(1, 7)) + """</select></label>
    <label>音の長さ <select class="ui-input" id="song-unit" data-ui-draft="portfolio-song-mark">""" + "".join(   # the mark a stamp adds; its note value for a score opened from notes
        f'<option value="{mark}" data-value="{value}"{" selected" if value == 8 else ""}>{mark} {name}</option>' for mark, value, name in (
            ("🎶", 1, "全音符"), ("🎵", 2, "二分音符"), ("♩", 4, "四分音符"), ("♪", 8, "八分音符"), ("♬", 16, "十六分音符"))) + """</select></label>
    <label title="押した音をトラックに足す"><input type="checkbox" switch id="song-key-stamp" checked> ✍️ 入力</label>
    <label title="PCキーボードの数字キーで、キーの音階を弾く（1＝キーの音）"><input type="checkbox" switch id="song-pc-keys" checked> ⌨️ PC鍵盤</label>
    <small class="ui-muted" id="song-pc-hint"><kbd>1</kbd>〜<kbd>9</kbd> 🎵 <kbd>0</kbd> ⏸ <kbd>⇧</kbd> ♭⭕🎚</small>
    <button class="ui-button" type="button" id="song-pc-bind" aria-pressed="false" title="任意のPCキーを鍵盤に割り当てる">🎛 キー割当</button>
    <button class="ui-button" type="button" popovertarget="song-syntax-help" title="トラック記法の説明を開く">❓ 記法</button>
    <a href="https://github.com/myon-bioinformatics/MAKIMONO/blob/main/docs/browser-modules.md" title="🎼 録音: nbrosowsky/tonejs-instruments（CC BY 3.0）・sonic-pi-net/sonic-pi（CC0）・karolpiczak/ESC-50 の ESC-10（CC BY 3.0）">©</a>
  </div>
  <div id="song-syntax-help" popover class="ui-panel">
    <h3>✍️ トラック記法</h3>
    <p>音名（<code translate="no">C4 E4 G4</code>）・度数（<code translate="no">I V vi IV</code>）・休符（<code translate="no">null</code>）を空白区切りで書きます。</p>
    <p>長さは音符（🎶 全〜♬ 16分）、繰り返しは <code translate="no">(C4 E4)*2</code>、パート分けは <code translate="no">サビ = ...</code> です。</p>
    <h3>⌨️ PC鍵盤</h3>
    <dl id="song-pc-keys-help">""" + "".join(f"<dt><kbd>{escape(keys)}</kbd></dt><dd>{escape(action)}</dd>" for keys, action in PC_KEYS) + """</dl>
  </div>
  <div id="song-audio" class="ui-studio-row" hidden>
    <button class="ui-button" id="song-play" disabled>▶ 再生</button>
    <button class="ui-button" id="song-stop">■ 停止</button>
    <label class="ui-button" title="曲を繰り返し再生する"><input type="checkbox" id="song-loop" data-ui-draft="portfolio-song-loop" switch aria-label="曲を繰り返し再生する"> 🔁</label>
    <button class="ui-button" id="song-save" data-chrome-io="MusicXML を書き出す" title="MusicXML を書き出す">💾</button>
    <label class="ui-button" title="MusicXML を読み込む">📂<input type="file" id="song-open" accept=".musicxml,.xml" data-chrome-io="MusicXML を読み込む" hidden></label>
    <button class="ui-button" type="button" id="song-transpose-apply" title="選択中トラックのトランスポーズを譜面テキストへ反映">🎚→✍️</button>
  </div>
  <p class="ui-status" id="song-status" role="status"></p>
  <ol class="ui-current-items" id="song-sections" aria-label="曲順"></ol>
  <div id="song-timeline" hidden></div>
  <p class="ui-status" id="song-timeline-status" hidden></p>
  <label class="ui-field"><span data-texts='{"ja":"歌詞メモ","en":"Lyrics notes"}'>歌詞メモ</span><textarea class="ui-input" id="song-lyrics" autocomplete="off" autocapitalize="sentences" data-ui-draft="portfolio-song-lyrics" rows="4" placeholder="歌詞をメモ（任意・再生には使いません）" aria-describedby="song-lyrics-note"></textarea></label>
  <p class="ui-muted" id="song-lyrics-note" data-texts='{"ja":"曲データに保存されます。再生時に歌う機能ではありません。","en":"Saved with the score. These notes are not sung during playback."}'>曲データに保存されます。再生時に歌う機能ではありません。</p>
  <details class="ui-panel listen-cochlea-panel" name="listen-tools" data-cochlea-panel>
    <summary>👂 聴覚器（蝸牛 <abbr title="Equivalent Rectangular Bandwidth（聴覚フィルタの等価矩形帯域幅）">ERB</abbr> モデル）</summary>
    <p>外耳・中耳の通過特性 → 蝸牛基底膜（16 <abbr title="Equivalent Rectangular Bandwidth">ERB</abbr> 帯域: 100–3800 Hz）→ 有毛細胞整流・対数圧縮による発火分布をリアルタイム表示します。</p>
    <div class="ui-studio-row">
      <button class="ui-button" type="button" id="song-cochlea-mic" aria-pressed="false">🎙 マイクで聴く</button>
      <button class="ui-button" type="button" id="song-cochlea-python">🐍 Python 蝸牛モデルで解析</button>
    </div>
    <canvas class="listen-cochlea" id="song-cochlea-canvas" width="560" height="150" aria-label="蝸牛 ERB 発火マップ"></canvas>
    <p class="ui-status" id="song-cochlea-status" role="status">鍵盤を押すかマイクを開くと基底膜の発火を表示します。</p>
  </details>
  <details class="ui-panel listen-xy-panel" name="listen-tools" data-xy-panel>
    <summary>🎛 サンプラー＆XYパッド（エフェクター・音階演奏）</summary>
    <div class="ui-studio-row">
      <button class="ui-button" type="button" id="song-sample-rec" aria-pressed="false">⏺ 録音して鍵盤化（2秒）</button>
      <label title="録音した音を鍵盤で鳴らす"><input type="checkbox" switch id="song-sample-use" disabled> 🎹 録音音で弾く</label>
    </div>
    <p class="ui-status" id="song-sample-status" role="status">録音すると、その音程を基準に鍵盤で音階演奏できます。</p>
    <div class="ui-studio-row">
      <label>モード <select class="ui-input" id="song-xy-mode">
        <option value="scale">🎹 音階スワイプ（X: 音階 / Y: LPF・ビブラート）</option>
        <option value="effect">🎛 エフェクター（X: LPF周波数 / Y: レゾナンスQ）</option>
      </select></label>
    </div>
    <canvas class="listen-xy" id="song-xy-pad" width="320" height="180" aria-label="XY エフェクター・音階パッド"></canvas>
    <p class="ui-status" id="song-xy-status" role="status">パッドに触れて動かすと演奏・フィルタ操作ができます。</p>
  </details>
  <details class="ui-panel listen-soundtest-panel" name="listen-tools" data-soundtest-panel>
    <summary>🔊 サウンド＆マイクテスト</summary>
    <div class="ui-studio-row">
      <button class="ui-button" type="button" id="song-test-left">◀ 左 (L)</button>
      <button class="ui-button" type="button" id="song-test-right">▶ 右 (R)</button>
      <button class="ui-button" type="button" id="song-test-sweep">〰️ スイープ (100–3800 Hz)</button>
      <button class="ui-button" type="button" id="song-test-mic" aria-pressed="false">🎙 マイクレベル確認</button>
    </div>
    <p class="ui-status" id="song-soundtest-status" role="status">L/R・スイープ出力やマイク入力レベル（<abbr title="decibels relative to full scale（フルスケール基準のデシベル）">dBFS</abbr> / クリップ）を確認できます。</p>
  </details>
</section>"""

def python_sources(root: Path) -> dict[str, str]:
    """🐍 What the composer's Pyodide room loads (``tools/listen/python.json``): MAKIMONO's room module, QueRyu's row
    ordering, SSIS's note arithmetic and Ironmate's MusicXML (with the bounded XML parser it reads through), each as vendored."""
    from importlib.resources import files
    return {"makimono_pyodide.py": files("pswlib").joinpath("makimono_pyodide.py").read_text(encoding="utf-8"),
            **{name: (root / "vendor" / name).read_text(encoding="utf-8")
               for name in ("queryu.py", "ssislib/signal.py", "ironlib/music_xml.py", "ironlib/xml_structure.py")}}


def number_row(root: Path = Path(__file__).resolve().parents[1]) -> dict[str, list[list[int]]]:
    """⌨️ The number row as each song key's scale: ``{key: [naturals, flats]}``, each the semitones of 1…9 above the C of the
    chosen octave (1 is the key's own note, 8 and 9 are 1 and 2 an octave up; flats a semitone lower). SSIS's note_plan reads
    the degrees (I…VII, ♭ before one), so the keyboard and a typed degree agree; the page only adds the chosen octave."""
    spec = importlib.util.spec_from_file_location("portfolio_ssis_signal", root / "vendor/ssislib/signal.py")
    ssis = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ssis)
    degrees = ("I", "II", "III", "IV", "V", "VI", "VII")
    return {key: [[ssis.note_plan(flat + degrees[digit % 7], key=key)[0]["midi"] - 60 + 12 * (digit // 7) for digit in range(9)]
                  for flat in ("", "♭")] for _, names in KEYS for key in names.split()}


def audition_js(pyodide: str) -> str:
    """🎵 The audition player (an ES module the editor's page loads): it plays the notes the editor hands it and loads Tone on
    the first play gesture. 🐍 The song model is Python in a Pyodide room (``pyodide``: its runtime folder), booted when the
    editor is first touched. Written here, in Python, as the site's other scripts are (no .mjs in the repository)."""
    return (r"""import {setCurrentItem} from "../vendor/pswb/js/current-item.js";
import "../vendor/pswb/js/records.js";
import {pythonRoom} from "../vendor/pswb/js/async-task.js";
import {createAudioPlayer} from "../vendor/pswb/js/studio-audio.js";
import {createMediaTimeline, mediaAudioTrack, mediaDurationUs, mediaSpanTrack, secondsToMediaUs} from "../vendor/pswb/js/media-timeline.js";

// PSWB plays the editor's integer-microsecond note plan. Its observed clock reports seconds;
// convert that position once for both the timeline and current section.
let report = () => {};
let position, active, last;
const timelineHost = document.getElementById("song-timeline");
const timelineStatus = document.getElementById("song-timeline-status");
const timeline = timelineHost && createMediaTimeline(timelineHost);
const player = createAudioPlayer(() => import("../vendor/tone-studio.min.js"), undefined, 4000, {
  position: elapsed => {
    const positionUs = elapsed === null ? null : secondsToMediaUs(elapsed);
    timeline?.position(positionUs);
    position?.(positionUs);
  },
  end: () => {                          // 🔁 the song again, as it was played, until it is stopped
    if (last && document.getElementById("song-loop")?.checked) document.dispatchEvent(new CustomEvent("studio-audio-play", {detail: last}));
    else report("試聴が終わりました。");
  },
}, {gateRatio: 1}); // The editor's duration already includes its articulation; keep it unchanged.
// 🎛 The voices MAKIMONO's Tone build registers: its receipt lists them, so every track offers them before Tone loads
// (each starts on its own: data-track-voice).
fetch(new URL("../vendor/tone-studio.build.json", import.meta.url)).then(r => r.ok ? r.json() : null).then(receipt => {
  const voices = Object.entries(receipt?.voices ?? {});
  for (const voice of voices.length ? document.querySelectorAll("[data-track-voice]") : []) {
    voice.replaceChildren(...voices.map(([name, {icon}]) => new Option(`${icon} ${name}`, name)));
    if (Object.hasOwn(receipt.voices, voice.dataset.trackVoice)) voice.value = voice.dataset.trackVoice;
    voice.parentElement.hidden = false;
  }
}).catch(() => {});
const stop = () => {
  player.stop();
  timeline?.position(null); // also resets a play cancelled before the player starts watching
  active = null;
  position = undefined;
};
document.addEventListener("studio-audio-stop", () => { last = null; stop(); });
window.addEventListener("pagehide", () => { last = null; stop(); });
document.addEventListener("studio-audio-play", async ({detail}) => {
  stop();
  ({report, position} = last = detail);
  const said = report, request = {};
  active = request;
  timeline?.clear();
  if (timelineStatus) timelineStatus.hidden = true;
  try {
    // Both the player and the display consume these integer-microsecond plans: one per track, each note naming its voice.
    const plan = detail.tracks.flatMap(track => track.notes);
    if (timeline) {
      try {
        const tracks = detail.tracks.map(({name, notes}, index) => mediaAudioTrack(notes.filter(note => note.note != null), {id: "track-" + index, label: name}));
        const duration = Math.max(mediaDurationUs(tracks), ...plan.map(note => note.start_us + note.duration_us));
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
    const count = await player.play(plan);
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
  // PSWB localizes surrounding text but deliberately leaves textarea content alone.
  const hintLyrics = lang => {
    $("song-lyrics").placeholder = lang === "ja"
      ? "歌詞をメモ（任意・再生には使いません）"
      : "Optional lyrics notes (not used in playback)";
    $("song-open").dataset.chromeIo = lang === "ja" ? "MusicXML を読み込む" : "Import MusicXML";
    $("song-save").dataset.chromeIo = lang === "ja" ? "MusicXML を書き出す" : "Export MusicXML";
  };
  document.addEventListener("ui-lang", event => hintLyrics(event.detail?.lang));
  hintLyrics(document.querySelector("[data-ui-chrome]")?.lang ?? "ja");
  // 🐍 The song model is Python (MAKIMONO's Pyodide room): QueRyu puts the parts in the song's order, SSIS gives notes
  // their pitch and time. The room boots when the editor is first touched, so a play press seldom waits for it.
  const room = pythonRoom({runtime: PYODIDE, sources: new URL("./python.json", import.meta.url).href, module: "makimono_pyodide"});
  let booted, turn = 0;
  const boot = () => booted ??= room.boot().catch(error => { booted = undefined; throw error; });
  const told = error => String(error?.message ?? error).trim().split("\n").pop().replace(/^[\w.]+: /, "");   // Python's last line
  const invokePython = async (module, name, request) => {
    try { await boot(); } catch (error) { throw Object.assign(new Error("⚠️ 🐍 Python を読み込めません: " + told(error)), {room: true}); }
    return JSON.parse(await room.call("invoke_json", [module, name, JSON.stringify(request)]));
  };
  const python = (module, name, ...args) => invokePython(module, name, {args});
  const say = (error, hint) => error.room ? error.message : hint + told(error);   // the room's trouble is not the input's
  for (const touch of ["pointerdown", "focusin"]) editor.addEventListener(touch, () => boot().catch(() => {}), {once: true});
  // 🎚 A track: its voice, its transposition, whether it plays chords, and its text. A text with "name = …" lines is the
  // song's parts: QueRyu puts them in the song's order. SSIS reads the tokens (and moves the whole track).
  const tracks = () => [...editor.querySelectorAll("[data-song-track]")].map(box => ({
    name: box.dataset.songTrack, voice: box.querySelector("[data-track-voice]").value, chords: box.querySelector("[data-track-chords]").checked,
    loop: box.querySelector("[data-track-loop]").checked, transpose: Number(box.querySelector("[data-track-transpose]").value), text: box.querySelector("[data-track-text]").value}));
  const planned = async (track, transpose, times = 1) => {
    try {
      // 🔁 "( … )*N" repeats what it holds: QueRyu opens it, in a part's tokens, in the song's order, in a plain text.
      // A looping track is the same thing: its order, or its text, wrapped in "( … )*times".
      const again = text => times > 1 ? `(${text})*${times}` : text;
      const rows = track.text.includes("=") ? await python("queryu", "arrange_text", track.text, again($("song-order").value)) : null;
      const typed = rows || !again(track.text).includes("(") ? track.text : await python("queryu", "repeat_text", again(track.text));
      const notes = await python("ssislib.signal", "note_plan", rows ? rows.map(([, ...tokens]) => tokens.join(" ")) : typed,
        Number($("song-bpm").value), 8, $("song-key").value, transpose, track.chords);
      const starts = rows?.map((row, part) => notes.find(note => note.part === part)?.start_us);
      return {notes, sections: rows && {labels: rows.map(([name]) => name).filter((_, part) => starts[part] !== undefined),
        starts_us: starts.filter(start => start !== undefined)}};
    } catch (error) { throw error.room ? error : Object.assign(new Error(track.name + ": " + told(error)), {cause: error}); }
  };
  // 🎼 The song: every track that has notes, planned; a 🔁 track then again, as many times as reach the end of the
  // longest track that does not loop (a track's last entry, note or rest, is where it ends).
  const song = async moved => {
    const rows = [], end = row => row.notes.at(-1).start_us + row.notes.at(-1).duration_us;
    for (const track of tracks().filter(track => track.text.trim()))
      rows.push({...track, ...await planned(track, moved ? track.transpose : 0)});
    const length = Math.max(0, ...rows.filter(row => !row.loop).map(end));
    for (const row of rows.filter(row => row.loop && end(row) < length))
      Object.assign(row, await planned(row, moved ? row.transpose : 0, Math.min(64, Math.ceil(length / end(row)))));
    return rows;
  };
  const fields = () => [$("song-bpm"), ...editor.querySelectorAll("[data-track-transpose]")].every(field => field.reportValidity());
  const songSections = $("song-sections");
  $("song-play").onclick = async () => {
    $("song-stop").click();
    if (!fields()) return;
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      const played = await song(true);
      if (mine !== turn) return;
      if (!played.length) return report("トラックに音を入れてください（例 C4 E4 G4）。");
      const sections = played.find(track => track.sections)?.sections;
      songSections.replaceChildren(...(sections?.labels ?? []).map(name => Object.assign(document.createElement("li"), {textContent: name})));
      document.dispatchEvent(new CustomEvent("studio-audio-play", { detail: {
        tracks: played.map(({name, voice, notes}, track) => ({name, notes: notes.map(note => ({...note, track, voice: voice || undefined}))})),
        sections, report,
        position: sections && (positionUs => setCurrentItem(songSections, positionUs === null ? null : sections.starts_us.findLastIndex(start => start <= positionUs))),
      } }));
    } catch (error) { if (mine === turn) report(say(error, "入力を確認してください。")); }
  };
  $("song-play").disabled = false;
  $("song-stop").onclick = () => {
    turn++;                               // an answer Python is still working on is no longer wanted
    document.dispatchEvent(new Event("studio-audio-stop"));
    setCurrentItem(songSections, null);
    $("song-status").textContent = "停止しました。";
  };
  // 🎹 Keys & 👂 Cochlea: play the note immediately with Web Audio API, feed the 16-band ERB cochlear analyzer, and when
  // ✍️ 入力 is checked, stamp its pitch (or degree / rest) at the end of the track last touched; ⌫ takes that track's last token off.
  const SEMITONES = {C: 0, "D♭": 1, D: 2, "E♭": 3, E: 4, F: 5, "G♭": 6, G: 7, "A♭": 8, A: 9, "B♭": 10, B: 11};
  const erbRate = f => 21.4 * Math.log10(0.00437 * f + 1);
  const erbHz = e => (10 ** (e / 21.4) - 1) / 0.00437;
  const COCHLEA_BANDS = Array.from({length: 16}, (_, i) => {
    const f = erbHz(erbRate(100) + (erbRate(3800) - erbRate(100)) * (i / 15));
    const gain = Math.sqrt(((f / 250) ** 2 / (1 + (f / 250) ** 2)) * (1 / (1 + (f / 4500) ** 2)));
    return {hz: f, gain};
  });
  const NOTE_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"];
  const WAVE_VOICES = new Set(["sine", "triangle", "square", "sawtooth"]);
  let keyCtx = null, cochleaAnalyser = null, cochleaBins = null, cochleaTimer = 0, cochleaHoldUntil = 0, micStream = null, micSource = null;
  let keyTone = null, toneAnalyser = null, toneBins = null, activeAnalyser = null, activeSampleRate = 48000;
  const toneSynths = new Map();
  const drawCochlea = (levels, note) => {
    const canvas = $("song-cochlea-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d"), w = canvas.width, h = canvas.height, n = levels.length;
    ctx.fillStyle = "#0d1117";
    ctx.fillRect(0, 0, w, h);
    const padX = 12, padTop = 14, padBot = 24, barW = (w - padX * 2) / n;
    let peakIdx = 0, peakVal = 0;
    for (let i = 0; i < n; i++) {
      const v = Math.max(0, Math.min(1, levels[i]));
      if (v > peakVal) { peakVal = v; peakIdx = i; }
      const barH = v * (h - padTop - padBot), x = padX + i * barW + 2, y = h - padBot - barH;
      ctx.fillStyle = `hsl(${210 - v * 170}, 85%, ${42 + v * 22}%)`;
      ctx.fillRect(x, y, Math.max(2, barW - 4), barH);
    }
    ctx.fillStyle = "#8b949e";
    ctx.font = "11px sans-serif";
    ctx.fillText("100 Hz (Apex)", padX, h - 6);
    ctx.fillText("3800 Hz (Base)", w - padX - 82, h - 6);
    if (note && $("song-cochlea-status")) {
      $("song-cochlea-status").textContent = peakVal > 0.02
        ? `👂 最大発火: ch${peakIdx + 1} (${Math.round(COCHLEA_BANDS[peakIdx].hz)} Hz) / 強度 ${Math.round(peakVal * 100)}%`
        : "👂 無音（鍵盤を押すかマイクを開くと基底膜の発火を表示します）";
    }
  };
  const ensureAudio = () => {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    keyCtx ??= new AudioCtx();
    if (keyCtx.state === "suspended") keyCtx.resume().catch(() => {});
    if (!cochleaAnalyser) {
      cochleaAnalyser = keyCtx.createAnalyser();
      cochleaAnalyser.fftSize = 2048;
      cochleaAnalyser.smoothingTimeConstant = 0.65;
      cochleaBins = new Float32Array(cochleaAnalyser.frequencyBinCount);
    }
    if (!filterNode) {
      filterNode = keyCtx.createBiquadFilter();
      filterNode.type = "lowpass";
      filterNode.frequency.value = 8000;
      filterNode.Q.value = 0.7;
      filterNode.connect(keyCtx.destination);
      filterNode.connect(cochleaAnalyser);
    }
    return keyCtx;
  };
  let filterNode = null, sampledBuffer = null, sampledBaseMidi = 60, sampleRec = null, sampleTimer = 0;
  const estimateBaseMidi = (data, rate) => {
    const n = Math.min(data.length, rate), minLag = Math.floor(rate / 1000), maxLag = Math.min(Math.floor(rate / 70), n >> 1);
    let bestLag = 0, bestCorr = 0, rms = 0;
    for (let i = 0; i < n; i++) rms += data[i] * data[i];
    if (Math.sqrt(rms / Math.max(1, n)) < 0.01) return 60;
    for (let lag = minLag; lag <= maxLag; lag++) {
      let c = 0;
      for (let i = 0; i < n - lag; i++) c += data[i] * data[i + lag];
      if (c > bestCorr) { bestCorr = c; bestLag = lag; }
    }
    if (!bestLag) return 60;
    return Math.max(24, Math.min(96, Math.round(69 + 12 * Math.log2((rate / bestLag) / 440))));
  };
  const stepCochlea = () => {
    const analyser = activeAnalyser || cochleaAnalyser;
    const bins = analyser === toneAnalyser ? toneBins : cochleaBins;
    if (!analyser || !bins) return;
    analyser.getFloatFrequencyData(bins);
    const nyquist = activeSampleRate / 2, stepHz = nyquist / bins.length;
    const levels = COCHLEA_BANDS.map(({hz, gain}, idx) => {
      const lo = idx === 0 ? hz * 0.85 : Math.sqrt(COCHLEA_BANDS[idx - 1].hz * hz);
      const hi = idx === COCHLEA_BANDS.length - 1 ? hz * 1.15 : Math.sqrt(hz * COCHLEA_BANDS[idx + 1].hz);
      const b0 = Math.max(1, Math.floor(lo / stepHz)), b1 = Math.min(bins.length - 1, Math.ceil(hi / stepHz));
      let peakDb = -120;
      for (let b = b0; b <= b1; b++) if (bins[b] > peakDb) peakDb = bins[b];
      const lin = Math.max(0, 10 ** ((peakDb + 18) / 20)) * gain;
      return Math.log1p(20 * lin) / Math.log1p(20);
    });
    drawCochlea(levels, true);
    if (!micStream && performance.now() > cochleaHoldUntil) {
      clearInterval(cochleaTimer);
      cochleaTimer = 0;
    }
  };
  const startCochleaLoop = ms => {
    cochleaHoldUntil = Math.max(cochleaHoldUntil, performance.now() + ms);
    if (!cochleaTimer) cochleaTimer = setInterval(stepCochlea, 50);
  };
  const stopMic = () => {
    micSource?.disconnect();
    micSource = null;
    micStream?.getTracks().forEach(t => t.stop());
    micStream = null;
    if (sampleRec && sampleRec.state !== "inactive") { try { sampleRec.stop(); } catch {} }
    clearTimeout(sampleTimer);
    if (cochleaTimer && !micStream) { clearInterval(cochleaTimer); cochleaTimer = 0; }
    const btn = $("song-cochlea-mic");
    if (btn) { btn.textContent = "🎙 マイクで聴く"; btn.setAttribute("aria-pressed", "false"); }
  };
  document.addEventListener("studio-audio-stop", stopMic);
  window.addEventListener("pagehide", stopMic);
  if ($("song-cochlea-mic")) $("song-cochlea-mic").onclick = async () => {
    if (micStream) { stopMic(); return; }
    if (!navigator.mediaDevices?.getUserMedia) {
      $("song-cochlea-status").textContent = "⚠️ このブラウザではマイク入力を使えません。";
      return;
    }
    try {
      const ctx = ensureAudio();
      if (!ctx) return;
      micStream = await navigator.mediaDevices.getUserMedia({audio: true});
      micSource = ctx.createMediaStreamSource(micStream);
      micSource.connect(cochleaAnalyser);
      activeAnalyser = cochleaAnalyser;
      activeSampleRate = ctx.sampleRate;
      $("song-cochlea-mic").textContent = "⏹ マイクを止める";
      $("song-cochlea-mic").setAttribute("aria-pressed", "true");
      startCochleaLoop(1e9);
    } catch (error) {
      stopMic();
      $("song-cochlea-status").textContent = "⚠️ マイクを開けません: " + (error?.message ?? error);
    }
  };
  if ($("song-cochlea-python")) $("song-cochlea-python").onclick = async () => {
    const status = $("song-cochlea-status");
    try {
      status.textContent = "⏳ 🐍 蝸牛モデルを計算中…";
      const rate = 8000, hz = 440 * 2 ** (Number($("song-octave").value) - 4);
      const samples = [Array.from({length: 1200}, (_, i) => 0.5 * Math.sin(2 * Math.PI * hz * i / rate))];
      const resp = await invokePython("ssislib.signal", "cochlear_response", {
        args: [samples], kwargs: {rate, channels: 16, low_hz: 100, high_hz: 3800},
      });
      drawCochlea(resp.channels.map(ch => ch.firing), false);
      const peak = resp.channels[resp.peak_channel ?? 0];
      status.textContent = `🐍 A${$("song-octave").value} (${Math.round(hz)} Hz) → 最大発火 ch${peak.channel + 1} (${Math.round(peak.center_hz)} Hz, Q=${peak.q.toFixed(1)}, 発火 ${Math.round(peak.firing * 100)}%)`;
    } catch (error) { status.textContent = say(error, "解析できません: "); }
  };
  if ($("song-sample-rec")) $("song-sample-rec").onclick = async () => {
    const btn = $("song-sample-rec"), status = $("song-sample-status");
    if (sampleRec && sampleRec.state === "recording") { sampleRec.stop(); return; }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      status.textContent = "⚠️ このブラウザでは録音サンプラーを使えません。";
      return;
    }
    try {
      const ctx = ensureAudio();
      if (!ctx) return;
      const stream = await navigator.mediaDevices.getUserMedia({audio: true});
      const chunks = [];
      sampleRec = new MediaRecorder(stream);
      sampleRec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      sampleRec.onstop = async () => {
        clearTimeout(sampleTimer);
        stream.getTracks().forEach(t => t.stop());
        btn.textContent = "⏺ 録音して鍵盤化（2秒）";
        btn.setAttribute("aria-pressed", "false");
        try {
          const buf = await ctx.decodeAudioData(await new Blob(chunks).arrayBuffer());
          sampledBuffer = buf;
          sampledBaseMidi = estimateBaseMidi(buf.getChannelData(0), buf.sampleRate);
          const name = NOTE_NAMES[((sampledBaseMidi % 12) + 12) % 12] + (Math.floor(sampledBaseMidi / 12) - 1);
          if ($("song-sample-use")) { $("song-sample-use").disabled = false; $("song-sample-use").checked = true; }
          status.textContent = `🎙 録音完了（${buf.duration.toFixed(2)}s / 基準音 ${name}）— 鍵盤で弾けます。`;
        } catch (error) { status.textContent = "⚠️ 録音を変換できません: " + (error?.message ?? error); }
      };
      sampleRec.start();
      btn.textContent = "⏹ 録音停止";
      btn.setAttribute("aria-pressed", "true");
      status.textContent = "⏺ 録音中（最大2秒）…";
      sampleTimer = setTimeout(() => { if (sampleRec?.state === "recording") sampleRec.stop(); }, 2000);
    } catch (error) { status.textContent = "⚠️ 録音できません: " + (error?.message ?? error); }
  };
  const playWaveKey = (midi, wave) => {
    const ctx = ensureAudio();
    if (!ctx) return;
    const now = ctx.currentTime, gain = ctx.createGain();
    gain.connect(filterNode || ctx.destination);
    if ($("song-sample-use")?.checked && sampledBuffer) {
      const src = ctx.createBufferSource();
      src.buffer = sampledBuffer;
      src.playbackRate.setValueAtTime(2 ** ((midi - sampledBaseMidi) / 12), now);
      gain.gain.setValueAtTime(0.9, now);
      gain.gain.exponentialRampToValueAtTime(0.01, now + Math.min(1.2, sampledBuffer.duration));
      src.connect(gain);
      src.start(now);
      src.stop(now + Math.min(1.25, sampledBuffer.duration));
    } else {
      const osc = ctx.createOscillator();
      osc.type = WAVE_VOICES.has(wave) ? wave : "triangle";
      osc.frequency.setValueAtTime(440 * 2 ** ((midi - 69) / 12), now);
      gain.gain.setValueAtTime(0.001, now);
      gain.gain.linearRampToValueAtTime(0.18, now + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.35);
      osc.connect(gain);
      osc.start(now);
      osc.stop(now + 0.36);
    }
    activeAnalyser = cochleaAnalyser;
    activeSampleRate = ctx.sampleRate;
    if ($("song-cochlea-canvas")?.closest("details")?.open) startCochleaLoop(450);
  };
  const playKey = async (note, octave, transpose = 0, voice = "triangle") => {
    const semi = SEMITONES[note];
    if (semi === undefined) return;
    const midi = Math.max(0, Math.min(127, 12 * (octave + 1) + semi + (Number.isFinite(transpose) ? Math.trunc(transpose) : 0)));
    if ($("song-sample-use")?.checked && sampledBuffer) { playWaveKey(midi, "triangle"); return; }
    if (WAVE_VOICES.has(voice) || !voice) { playWaveKey(midi, voice || "triangle"); return; }
    try {
      keyTone ??= await import("../vendor/tone-studio.min.js");
      await keyTone.start();
      let synth = toneSynths.get(voice);
      if (!synth) {
        const preset = Object.hasOwn(keyTone.voices ?? {}, voice) ? keyTone.voices[voice] : null;
        const Make = preset && keyTone[preset.instrument];
        if (typeof Make !== "function") { playWaveKey(midi, "triangle"); return; }
        synth = new Make({...preset.options, volume: -18}).toDestination();
        if (!toneAnalyser) {
          const raw = keyTone.getContext().rawContext;
          toneAnalyser = raw.createAnalyser();
          toneAnalyser.fftSize = 2048;
          toneAnalyser.smoothingTimeConstant = 0.65;
          toneBins = new Float32Array(toneAnalyser.frequencyBinCount);
        }
        synth.connect(toneAnalyser);
        toneSynths.set(voice, synth);
      }
      if (keyTone.loaded) await keyTone.loaded();
      const noteName = NOTE_NAMES[((midi % 12) + 12) % 12] + (Math.floor(midi / 12) - 1);
      activeAnalyser = toneAnalyser;
      activeSampleRate = keyTone.getContext().rawContext.sampleRate;
      synth.triggerAttackRelease(noteName, 0.35);
      if ($("song-cochlea-canvas")?.closest("details")?.open) startCochleaLoop(550);
    } catch { playWaveKey(midi, "triangle"); }
  };
  const xyPad = $("song-xy-pad");
  if (xyPad) {
    const KEY_ROOTS = {C: 0, "D♭": 1, D: 2, "E♭": 3, E: 4, F: 5, "G♭": 6, G: 7, "A♭": 8, A: 9, "B♭": 10, B: 11};
    const drawXy = (nx, ny) => {
      const ctx = xyPad.getContext("2d"), w = xyPad.width, h = xyPad.height;
      ctx.fillStyle = "#0d1117";
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = "#30363d";
      ctx.lineWidth = 1;
      for (let i = 1; i < 7; i++) {
        ctx.beginPath();
        ctx.moveTo(w * i / 7, 0);
        ctx.lineTo(w * i / 7, h);
        ctx.stroke();
      }
      if (nx !== null && ny !== null) {
        const px = nx * w, py = (1 - ny) * h;
        ctx.strokeStyle = "#58a6ff";
        ctx.beginPath();
        ctx.moveTo(px, 0); ctx.lineTo(px, h);
        ctx.moveTo(0, py); ctx.lineTo(w, py);
        ctx.stroke();
        ctx.fillStyle = "#58a6ff";
        ctx.beginPath();
        ctx.arc(px, py, 6, 0, Math.PI * 2);
        ctx.fill();
      }
    };
    drawXy(null, null);
    let xyDown = false, lastStep = -1;
    const handleXy = event => {
      const rect = xyPad.getBoundingClientRect();
      const nx = Math.max(0, Math.min(1, (event.clientX - rect.left) / Math.max(1, rect.width)));
      const ny = Math.max(0, Math.min(1, 1 - (event.clientY - rect.top) / Math.max(1, rect.height)));
      drawXy(nx, ny);
      const ctx = ensureAudio();
      const mode = $("song-xy-mode")?.value || "scale";
      const cutoff = 150 * (40 ** nx);
      if (mode === "effect") {
        const q = 0.7 + ny * 11.3;
        if (filterNode && ctx) {
          filterNode.frequency.setTargetAtTime(cutoff, ctx.currentTime, 0.02);
          filterNode.Q.setTargetAtTime(q, ctx.currentTime, 0.02);
        }
        $("song-xy-status").textContent = `🎛 LPF ${Math.round(cutoff)} Hz / Q ${q.toFixed(1)}`;
        return;
      }
      const keyVal = $("song-key")?.value || "C";
      const minor = keyVal.endsWith("m");
      const root = KEY_ROOTS[minor ? keyVal.slice(0, -1) : keyVal] ?? 0;
      const scale = minor ? [0, 2, 3, 5, 7, 8, 10] : [0, 2, 4, 5, 7, 9, 11];
      const step = Math.min(13, Math.floor(nx * 14));
      const box = stamped?.closest("[data-song-track]");
      const transpose = Number(box?.querySelector("[data-track-transpose]")?.value) || 0;
      const voice = box?.querySelector("[data-track-voice]")?.value || "triangle";
      const octave = Number($("song-octave").value) + Math.floor(step / 7);
      const semi = (root + scale[step % 7]) % 12;
      const note = Object.keys(SEMITONES).find(k => SEMITONES[k] === semi) || "C";
      const yCut = 400 * (15 ** ny);
      if (filterNode && ctx) filterNode.frequency.setTargetAtTime(yCut, ctx.currentTime, 0.02);
      if (step !== lastStep) {
        lastStep = step;
        playKey(note, octave + Math.floor((root + scale[step % 7]) / 12), transpose, voice);
      }
      $("song-xy-status").textContent = `🎹 ${note}${octave} / LPF ${Math.round(yCut)} Hz`;
    };
    xyPad.addEventListener("pointerdown", e => { xyDown = true; lastStep = -1; xyPad.setPointerCapture(e.pointerId); handleXy(e); });
    xyPad.addEventListener("pointermove", e => { if (xyDown) handleXy(e); });
    const releaseXy = () => { xyDown = false; lastStep = -1; };
    xyPad.addEventListener("pointerup", releaseXy);
    xyPad.addEventListener("pointercancel", releaseXy);
  }
  let micLevelTimer = 0;
  const stopTestMic = () => {
    clearInterval(micLevelTimer);
    micLevelTimer = 0;
    const btn = $("song-test-mic");
    if (btn) { btn.textContent = "🎙 マイクレベル確認"; btn.setAttribute("aria-pressed", "false"); }
  };
  document.addEventListener("studio-audio-stop", stopTestMic);
  window.addEventListener("pagehide", stopTestMic);
  const playOutputTest = (pan, sweep) => {
    const ctx = ensureAudio();
    if (!ctx) return;
    const now = ctx.currentTime, osc = ctx.createOscillator(), gain = ctx.createGain();
    const dur = sweep ? 1.5 : 0.45;
    osc.type = "sine";
    if (sweep) {
      osc.frequency.setValueAtTime(100, now);
      osc.frequency.exponentialRampToValueAtTime(3800, now + dur);
    } else {
      osc.frequency.setValueAtTime(440, now);
    }
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(0.18, now + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + dur);
    osc.connect(gain);
    if (ctx.createStereoPanner && pan !== 0) {
      const panner = ctx.createStereoPanner();
      panner.pan.setValueAtTime(pan, now);
      gain.connect(panner);
      panner.connect(ctx.destination);
    } else {
      gain.connect(ctx.destination);
    }
    if (cochleaAnalyser) gain.connect(cochleaAnalyser);
    activeAnalyser = cochleaAnalyser;
    activeSampleRate = ctx.sampleRate;
    osc.start(now);
    osc.stop(now + dur + 0.02);
    if ($("song-cochlea-canvas")?.closest("details")?.open) startCochleaLoop((dur + 0.1) * 1000);
    $("song-soundtest-status").textContent = sweep
      ? "〰️ 100 → 3800 Hz スイープ再生中"
      : (pan < 0 ? "◀ 左 (L) 440 Hz 再生中" : "▶ 右 (R) 440 Hz 再生中");
  };
  if ($("song-test-left")) $("song-test-left").onclick = () => playOutputTest(-1, false);
  if ($("song-test-right")) $("song-test-right").onclick = () => playOutputTest(1, false);
  if ($("song-test-sweep")) $("song-test-sweep").onclick = () => playOutputTest(0, true);
  if ($("song-test-mic")) $("song-test-mic").onclick = async () => {
    const btn = $("song-test-mic"), status = $("song-soundtest-status");
    if (micLevelTimer) { stopTestMic(); stopMic(); status.textContent = "マイクテストを停止しました。"; return; }
    if (!micStream && $("song-cochlea-mic")) await $("song-cochlea-mic").click();
    if (!micStream || !cochleaAnalyser) return;
    btn.textContent = "⏹ レベル確認を止める";
    btn.setAttribute("aria-pressed", "true");
    const timeBuf = new Float32Array(cochleaAnalyser.fftSize);
    micLevelTimer = setInterval(() => {
      if (!micStream) { stopTestMic(); return; }
      cochleaAnalyser.getFloatTimeDomainData(timeBuf);
      let sum = 0, peak = 0;
      for (let i = 0; i < timeBuf.length; i++) {
        const a = Math.abs(timeBuf[i]);
        if (a > peak) peak = a;
        sum += a * a;
      }
      const rms = Math.sqrt(sum / timeBuf.length);
      const rmsDb = rms > 1e-6 ? (20 * Math.log10(rms)).toFixed(1) : "-∞";
      const peakDb = peak > 1e-6 ? (20 * Math.log10(peak)).toFixed(1) : "-∞";
      status.textContent = `🎙 RMS ${rmsDb} dBFS / Peak ${peakDb} dBFS${peak >= 0.98 ? " ⚠️ CLIP!" : ""}`;
    }, 100);
  };
  let stamped = editor.querySelector("[data-track-text]");
  editor.addEventListener("focusin", ({target}) => { if (target.matches("[data-track-text]")) stamped = target; });
  // 🎹 A key (button) sounds and is stamped in the chosen octave, or in the one the number row worked out (8 and 9 go above it).
  const press = (key, octave = Number($("song-octave").value)) => {
    const box = stamped?.closest("[data-song-track]");
    const transpose = Number(box?.querySelector("[data-track-transpose]")?.value) || 0;
    const voice = box?.querySelector("[data-track-voice]")?.value || "triangle";
    if (key.dataset.note) {
      playKey(key.dataset.note, octave, transpose, voice);
      if ($("song-key-stamp") && !$("song-key-stamp").checked) return;
    }
    const lines = stamped.value.split("\n"), tokens = lines.pop().split(/[ \t,]+/).filter(Boolean);
    const pitch = key.dataset.note ? key.dataset.note + octave : key.dataset.token;
    if (pitch) tokens.push(pitch + ($("song-unit").value === "♪" ? "" : $("song-unit").value));   // an eighth needs no mark
    else if (tokens.at(-1) !== "=") tokens.pop();            // a part keeps its "name ="
    stamped.value = [...lines, tokens.join(" ")].join("\n");
    stamped.dispatchEvent(new Event("input", {bubbles: true}));   // the draft keeps it, as a typed change
  };
  $("song-keys").addEventListener("click", ({target}) => {
    const key = target.closest("button");
    if (key) press(key);
  });
  // ⌨️ The number row is the song key's scale (Python's number_row: SSIS reads the degrees): 1–7 its degrees, 1 the key's own
  // note, 8 9 the first two an octave up, 0 a rest; ⇧ makes a degree ♭. ⇧ ← → moves the key round the circle of fifths, ⇧ ↑ ↓
  // the octave. Ctrl / ⌘ / Alt are left to the browser (tabs, back and forward), so nothing here takes them.
  const NUMBER_ROW = """ + json.dumps(number_row(), ensure_ascii=False) + r""";
  const PITCHES = Object.keys(SEMITONES);
  const degreeOf = (code, flat) => {
    const digit = /^(?:Digit|Numpad)([0-9])$/.exec(code)?.[1];
    if (!digit) return undefined;
    if (digit === "0") return {token: "null"};
    const above = NUMBER_ROW[$("song-key").value]?.[flat ? 1 : 0][digit - 1];
    if (above === undefined) return undefined;
    const midi = (Number($("song-octave").value) + 1) * 12 + above;
    return {note: PITCHES[midi % 12], octave: Math.floor(midi / 12) - 1, label: (flat ? "♭" : "") + digit};
  };
  const step = (select, by, wrap) => {      // the next option (⭕ within the key's own group); a change the draft keeps
    const options = [...(wrap ? select.selectedOptions[0].parentElement : select).querySelectorAll("option")];
    const next = wrap ? (options.indexOf(select.selectedOptions[0]) + by + options.length) % options.length
      : Math.max(0, Math.min(options.length - 1, select.selectedIndex + by));
    if (options[next] === select.selectedOptions[0]) return false;
    select.value = options[next].value;
    for (const type of ["input", "change"]) select.dispatchEvent(new Event(type, {bubbles: true}));
    return true;
  };
  const held = new Map();
  const KEY_MAP_STORAGE = "portfolio-song-pc-keys";
  let keyMap = {};
  try {
    const saved = JSON.parse(localStorage.getItem(KEY_MAP_STORAGE) || "null");
    if (saved && typeof saved === "object" && !Array.isArray(saved)) keyMap = saved;
  } catch {}
  let bindMode = false, bindingNote = null;
  if ($("song-pc-bind")) $("song-pc-bind").onclick = () => {
    bindMode = !bindMode;
    bindingNote = null;
    $("song-pc-bind").setAttribute("aria-pressed", String(bindMode));
    $("song-status").textContent = bindMode
      ? "割り当てたい鍵盤（C〜B）を押してから、使いたいPCキーを押してください。"
      : "キー割当モードを終了しました。";
  };
  $("song-keys")?.addEventListener("click", ({target}) => {
    if (!bindMode) return;
    const btn = target.closest("button[data-note]");
    if (!btn) return;
    bindingNote = btn.dataset.note;
    $("song-status").textContent = `🎹 ${bindingNote} に割り当てる PC キーを押してください（Esc で中止）。`;
  }, true);
  document.addEventListener("keydown", event => {
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
    if (editor.closest("[data-ui-view]")?.hidden) return;
    if (bindMode && bindingNote) {
      event.preventDefault();
      if (event.code === "Escape") { bindingNote = null; $("song-status").textContent = "キー割当を中止しました。"; return; }
      for (const [code, note] of Object.entries(keyMap)) if (note === bindingNote) delete keyMap[code];
      keyMap[event.code] = bindingNote;
      try { localStorage.setItem(KEY_MAP_STORAGE, JSON.stringify(keyMap)); } catch {}
      if ($("song-pc-keys")) $("song-pc-keys").checked = true;
      $("song-status").textContent = `✅ ${event.code} → ${bindingNote} を割り当てました。`;
      bindingNote = null;
      return;
    }
    if (!$("song-pc-keys")?.checked) return;
    const tag = event.target?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || event.target?.isContentEditable) return;
    const mapped = keyMap[event.code];          // 🎛 a key bound by hand comes first
    if (mapped) {
      const btn = $("song-keys")?.querySelector(`[data-note="${mapped}"]`);
      if (!btn) return;
      event.preventDefault();
      btn.classList.add("is-active");
      held.set(event.code, btn);
      btn.click();
      return;
    }
    const arrow = event.shiftKey && {ArrowLeft: [$("song-key"), -1, true], ArrowRight: [$("song-key"), 1, true],
      ArrowDown: [$("song-octave"), -1, false], ArrowUp: [$("song-octave"), 1, false]}[event.code];
    if (arrow) {
      event.preventDefault();
      if (step(...arrow)) $("song-status").textContent = arrow[2] ? `⭕ キー ${$("song-key").value}` : `🎚 オクターブ ${$("song-octave").value}`;
      return;
    }
    const degree = degreeOf(event.code, event.shiftKey);
    if (!degree) return;
    event.preventDefault();
    const btn = $("song-keys")?.querySelector(degree.token ? `[data-token="${degree.token}"]` : `[data-note="${degree.note}"]`);
    if (!btn) return;
    btn.classList.add("is-active");
    held.set(event.code, btn);
    press(btn, degree.octave);
    $("song-status").textContent = degree.token ? "⏸ 0 → null" : `🎵 ${degree.label} → ${degree.note}${degree.octave}`;
  });
  document.addEventListener("keyup", event => {
    held.get(event.code)?.classList.remove("is-active");
    held.delete(event.code);
  });
  if ($("song-transpose-apply")) $("song-transpose-apply").onclick = async () => {
    const box = stamped?.closest("[data-song-track]"), field = box?.querySelector("[data-track-transpose]");
    const textEl = box?.querySelector("[data-track-text]"), status = $("song-status");
    if (!box || !field || !textEl || !field.reportValidity()) return;
    const semitones = Math.trunc(Number(field.value) || 0);
    if (!semitones) { status.textContent = "トランスポーズが 0 です。"; return; }
    try {
      status.textContent = "⏳ 🐍 譜面を移調中…";
      const next = await python("ssislib.signal", "transpose_text", textEl.value, semitones);
      textEl.value = next;
      textEl.dispatchEvent(new Event("input", {bubbles: true}));
      field.value = "0";
      field.dispatchEvent(new Event("input", {bubbles: true}));
      status.textContent = `${box.dataset.songTrack}: ${semitones > 0 ? "+" : ""}${semitones} 半音を譜面へ反映しました。`;
    } catch (error) { status.textContent = say(error, "移調できません: "); }
  };
  // 💾 📂 The song as MusicXML (Ironmate): a part per track, written as typed (its transposition beside the notes).
  $("song-save").onclick = async () => {
    $("song-stop").click();
    if (!fields()) return;
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      const written = await song(false);
      const parts = tracks().map(track => ({...track, notes: written.find(row => row.name === track.name)?.notes ?? []}));
      const text = await python("ironlib.music_xml", "write_score", {key: $("song-key").value, bpm: Number($("song-bpm").value),
        order: $("song-order").value, lyrics: $("song-lyrics").value, tracks: parts});
      if (mine !== turn) return;
      const link = Object.assign(document.createElement("a"), {download: "song.musicxml",
        href: URL.createObjectURL(new Blob([text], {type: "application/vnd.recordare.musicxml+xml"}))});
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      report("💾 song.musicxml");
    } catch (error) { if (mine === turn) report(say(error, "保存できません: ")); }
  };
  $("song-open").onchange = async ({target}) => {
    const [file] = target.files;
    target.value = "";                    // the same file can be opened again
    if (!file) return;
    $("song-stop").click();
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      const score = await python("ironlib.music_xml", "read_score", await file.text());
      if (mine !== turn) return;
      const set = (field, value) => {
        if (field.type === "checkbox") field.checked = value;
        else if (field.tagName !== "SELECT" || [...field.options].some(option => option.value === String(value))) field.value = value;
        field.dispatchEvent(new Event("input", {bubbles: true}));
      };
      for (const name of ["key", "bpm", "order", "lyrics"]) set($("song-" + name), score[name]);
      const boxes = [...editor.querySelectorAll("[data-song-track]")];
      boxes.forEach((box, index) => {
        const track = score.tracks[index] ?? {voice: "", transpose: 0, chords: false, loop: false, text: ""};
        set(box.querySelector("[data-track-voice]"), track.voice);
        set(box.querySelector("[data-track-transpose]"), track.transpose);
        set(box.querySelector("[data-track-chords]"), track.chords);
        set(box.querySelector("[data-track-loop]"), track.loop);
        set(box.querySelector("[data-track-text]"), track.text ?? track.notes.map(({note, value}) =>
          (note ?? "null") + (value === 8 ? "" : $("song-unit").querySelector(`[data-value="${value}"]`).value)).join(" "));
      });
      report(`📂 ${file.name}（${Math.min(score.tracks.length, boxes.length)} / ${score.tracks.length} トラック）`);
    } catch (error) { if (mine === turn) report(say(error, "開けません: ")); }
  };
}
""").replace("PYODIDE", json.dumps(pyodide))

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
                # 🎸 🥁 🐕 the recordings' licences (CC BY 3.0, CC0) travel with them
                *(f"tools/vendor/{folder}.LICENSE.txt" for folder in ("guitar-acoustic", "sonic-pi", "esc-10")))
    for asset in required:
        if not (site / asset).is_file():
            raise ValueError(f"The staged music view needs its player asset: {asset}")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="path to the staged site")
    publish(parser.parse_args().site)
