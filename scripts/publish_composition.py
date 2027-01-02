"""🎵 The music studio's composer: its editor and Tone.js player, mounted in the listen panel (tools/#listen-compose, #composition).
A song is its key and tracks played together: each has a voice, an octave and its notes as rows (a degree of the key, I…VII,
an octave and a note value: scripts/song_toon.py says the shape; no note name and no notation of our own is kept, so changing
the key moves the song). Notes are entered with the keypad and the number row and shown as chips. The song model is Python, run in the page (Pyodide): QueRyu's arrange_text puts a track's parts in the song's
order, SciSeqInfSuites' note_plan (through song_toon's) gives the tokens their pitch and time, Ironmate's music_xml keeps the song as MusicXML.
Playback and timeline are PySaiyanWeBoo's; 🎛 the voices (〰️ … 🎸 🥁 💿) are the ones MAKIMONO's Tone build registers (its
receipt's ``voices``); the recorded ones are OSS recordings MAKIMONO adopts (the © beside the keypad credits their
sources; each licence ships beside its folder). ⌨️ The PC keyboard plays the song key's scale on the number row
(``number_row``, from SSIS's note_plan), as YouTube's 0–9 jump along a video. 💥 The sound effects are PySaiyanWeBoo's sfx.js
cards (``effects_html``), declared in the manuscript's ``sfx``: ▶ heard, 🎛 edited, 💾 written as WAV."""
import argparse
import functools
import json
import re
import sys
from html import escape
from pathlib import Path

# 📦 The sibling-module loader is scripts/cli_support.py's (#622); the repository root goes on sys.path so this
# file finds it however the caller loaded it (by path, as a script, or as scripts.publish_composition).
if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.cli_support import load_module as _load_module, makimono_room_source, rich_markdown as _rm


def _beside(name):
    """A sibling module of this script (also mounted in the composer's Pyodide room), loaded by path."""
    return _load_module("portfolio_" + name, Path(__file__).resolve().parent / (name + ".py"))



PLAYER = "tools/listen/audition.mjs"   # 🎵 the player beside the card's folder: its ../vendor/ is the screen's tools/vendor/
OCTAVE = "C D♭ D E♭ E F G♭ G A♭ A B♭ B".split()   # 🎹 one octave with its ♭ keys: the keypad and the song's key
# 📝 What the composer says is the manuscript's: docs/site.md#listen-compose, its app: listen-compose fence (the ``song_`` words, and ``abbr``),
# read with the site's rich Markdown, as 🎧 listen_lab.py reads the same fence.
_, WORDS, ABBR = _rm.app_words(_rm.read("docs/site.md#listen-compose"), "listen-compose")
DATA = _rm.app_data(_rm.read("docs/site.md#listen-compose"), "listen-compose")   # 📜 the same fence's tables
# 💥 The sound effects the studio offers: an id, a title, a PySaiyanWeBoo sfx.js effect and its values (a blank cell is the effect's own).
SFX = [{name: value for name, value in row.items() if value != ""} for row in DATA["sfx"]]
KEYS = tuple((row["label"], row["names"]) for row in DATA["keys"])   # ⭕ the song's keys
# ⌨️ The PC keyboard (⌨️ on from the start): the number row is the song key's scale, 1 its own note. Only ⇧ Shift is added,
# because Ctrl / ⌘ / Alt with a digit switch the browser's tabs (Alt on Linux) and Alt with an arrow goes back or forward.
PC_KEYS = tuple((row["keys"], row["does"]) for row in DATA["pc_keys"])
# 🎚 The song the composer opens with is the manuscript's: the same fence's ``song`` (a song TOON original, as 💾 TOON writes one).
@functools.cache
def song() -> dict:
    """🎚 The song the composer opens with: the manuscript's ``song``, read when the composer is built (it checks each look with
    PySaiyanWeBoo's element appearance, which the ``-S`` publish check never imports)."""
    return _beside("song_toon").read_song({"song": DATA["song"]})


def _track_fieldset(index, track):
    """One track editor box: domain controls, its parts and its notes as chips (the page draws them from the song's rows); its
    appearance is edited in the shared 🎨 row (one set per track)."""
    w, name = _said, track["name"]
    from pswlib.element_appearance import default_appearance, resolve_appearance   # 🎨 PSWB: own → 🌐 song → defaults
    color = resolve_appearance(track["appearance"], song()["appearance"], default_appearance(index))["color"]
    return f"""  <fieldset class="ui-field" data-song-track="{escape(name, quote=True)}" data-track-id="{escape(track["id"], quote=True)}" style="--studio-track-color:{color}">
    <legend><input class="ui-input" type="text" data-track-name autocomplete="off" value="{escape(name, quote=True)}" aria-label="{w("song_name_of", name=name)}"> <button class="ui-button" type="button" data-track-remove title="{w("song_remove_track")}" aria-label="{w("song_remove_of", name=name)}">➖</button> <code class="ui-muted" data-track-now translate="no"></code></legend>
    <div class="ui-studio-row">
      <label hidden>🎛 <select class="ui-input" data-track-voice="{escape(track["voice"], quote=True)}" aria-label="{w("song_voice_of", name=name)}"></select></label>
      <label title="{w("song_track_octave")}">🎚 <input class="ui-input" type="number" data-track-octave autocomplete="off" value="{track["octave_shift"]}" min="-2" max="2" step="1" required aria-label="{w("song_track_octave_of", name=name)}"></label>
      <label title="{w("song_chords_title")}"><input type="checkbox" switch data-track-chords{" checked" if track["chords"] else ""} aria-label="{w("song_chords_of", name=name)}"> 🎹 {w("song_chords_label")}</label>
      <label title="{w("song_loop_title")}"><input type="checkbox" switch data-track-loop{" checked" if track["loop"] else ""} aria-label="{w("song_loop_of", name=name)}"> 🔁 {w("song_loop_label")}</label>
      <label title="{w("song_input_track_title")}"><input type="checkbox" switch data-track-input aria-label="{w("song_input_track_of", name=name)}"> 🎹 {w("song_input_track_label")}</label>
      <label title="{w("song_solo_title")}"><input type="checkbox" switch data-track-solo aria-label="{w("song_solo_of", name=name)}"> 🎧 {w("song_solo_label")}</label>
      <label title="{w("song_mute_title")}"><input type="checkbox" switch data-track-mute aria-label="{w("song_mute_of", name=name)}"> 🔇 {w("song_mute_label")}</label>
    </div>
    <div class="listen-notes">
      <span class="listen-parts" data-track-parts>
        <select class="ui-input" data-track-part aria-label="{w("song_part_of", name=name)}" hidden></select>
        <input class="ui-input" type="text" data-part-name autocomplete="off" autocapitalize="off" size="6" placeholder="{w("song_part")}" title="{w("song_part_title")}" aria-label="{w("song_part_name_of", name=name)}">
        <button class="ui-button" type="button" data-part-add title="{w("song_part_add")}" aria-label="{w("song_part_add")}">➕</button>
        <button class="ui-button" type="button" data-part-remove title="{w("song_part_remove")}" aria-label="{w("song_part_remove")}">➖</button>
      </span>
      <span data-track-notes role="group" translate="no" aria-label="{w("song_notes_of", name=name)}" data-empty="{w("song_notes_empty")}"></span>
    </div>
  </fieldset>
"""


def _said(word, /, *, inline_code=False, **values):
    """A word, filled and escaped for HTML; only syntax prose turns `code` into markup."""
    text = escape(WORDS[word].format_map(values) if values else WORDS[word], quote=True)
    return re.sub(r"`([^`]+)`", r'<code translate="no">\1</code>', text) if inline_code else text


def _marked(name, *terms):
    """A word with its abbreviations (the manuscript's ``abbr``, these terms only) marked up."""
    return _rm.abbr_marked(WORDS[name], {term: ABBR[term] for term in terms})


def _texts(name):
    """⌨️ PySaiyanWeBoo's data-texts: the word in Japanese and English (``<name>_en``), for the site's language switch."""
    said = json.dumps({"ja": WORDS[name], "en": WORDS[name + "_en"]}, ensure_ascii=False, separators=(",", ":"))
    return escape(said, quote=False).replace("'", "&#x27;")


def editor_html():
    """Render the composer with the pinned PSWB provider when mounting it."""
    from pswlib.forms import input_enterkeyhint
    from pswlib.theme import design_label_attrs
    from pswlib.controls import artifact_tabs_html, operation_bar_html

    w = _said
    orders = WORDS["song_orders"].split("、")

    return f"""<section id="composition" class="ui-panel" data-ui-design-region="composer" data-ui-design-live data-music-editor data-ui-records>
  <h2>{w("song_title")}</h2>
  <div class="ui-studio-row">
    <label>{w("song_key")} <select class="ui-input" id="song-key">""" + "".join(   # ⭕ the circle of fifths: each key beside its neighbours, the relative minors after
        f'<optgroup label="{escape(label, quote=True)}">' + "".join(f"<option{' selected' if name == song()['key'] else ''}>{name}</option>"
                                                                   for name in names.split()) + "</optgroup>" for label, names in KEYS) + f"""</select></label>
    <span role="group" aria-label="{w("song_transpose")}"><button class="ui-button" type="button" id="song-key-down" title="{w("song_transpose_down")}" aria-label="{w("song_transpose_down")}">◀</button><button class="ui-button" type="button" id="song-key-up" title="{w("song_transpose_up")}" aria-label="{w("song_transpose_up")}">▶</button></span>
    <label>{_marked("song_bpm", "BPM")} <input class="ui-input" type="number" id="song-bpm"{input_enterkeyhint("next")} list="song-bpm-presets" inputmode="numeric" autocomplete="off" value="{song()['bpm']}" placeholder="{w("song_example", text="120")}" min="30" max="300" required></label>
    <datalist id="song-bpm-presets"><option value="60"><option value="80"><option value="100"><option value="120"><option value="140"><option value="160"></datalist>
    <label>{w("song_order")} <input class="ui-input" id="song-order"{input_enterkeyhint("done")} list="song-order-presets" autocomplete="off" autocapitalize="off" value="{escape(song()['order'], quote=True)}" placeholder="{w("song_example", text=orders[0])}"></label>
    <datalist id="song-order-presets">""" + "".join(f'<option value="{escape(order, quote=True)}">' for order in orders) + f"""</datalist>
  </div>
  <div id="song-audio" class="ui-studio-row" hidden>
""" + operation_bar_html(f'''<button class="ui-button" type="button" id="song-play" disabled{design_label_attrs(WORDS["studio_play"])}>{w("studio_play")}</button>
    <button class="ui-button" type="button" id="song-stop"{design_label_attrs(WORDS["studio_stop"])}>{w("studio_stop")}</button>
    <label class="ui-button" title="{w("song_repeat")}"><input type="checkbox" id="song-loop" data-ui-draft="portfolio-song-loop" switch aria-label="{w("song_repeat")}"> 🔁 {w("song_repeat_label")}</label>''', label=WORDS["song_title"]) + f"""
    <button class="ui-button" type="button" id="song-preview" disabled{design_label_attrs("🔍 " + WORDS["song_timeline"])}>🔍 {w("song_timeline")}</button>
    <button class="ui-button" type="button" id="song-save" data-chrome-io="{w("song_export")}" title="{w("song_export")}" aria-label="{w("song_export")}">💾</button>
    <label class="ui-button" title="{w("song_import")}">📂<input type="file" id="song-open" accept=".musicxml,.xml" data-chrome-io="{w("song_import")}" class="ui-visually-hidden"></label>
    <button class="ui-button" type="button" id="song-save-toon" data-chrome-io="{w("song_export_toon")}" title="{w("song_export_toon")}">💾 TOON</button>
    <label class="ui-button" title="{w("song_import_toon")}">📂 TOON<input type="file" id="song-open-toon" accept=".toon,text/plain" data-chrome-io="{w("song_import_toon")}" class="ui-visually-hidden"></label>
  </div>
""" + artifact_tabs_html(label=WORDS["studio_track_choose"], rail_id="song-track-tabs", add=("song-track-add", WORDS["song_add_track"])) + f"""
  <div class="listen-grid" data-song-tracks role="group" aria-label="{w("studio_track_choose")}">
""" + "".join(_track_fieldset(index, track) for index, track in enumerate(song()["tracks"])) + f"""  </div>
  <div class="ui-studio-row">
    <label title="{w("song_stamp_title")}"><input type="checkbox" switch id="song-key-stamp"> {w("song_stamp")}</label>
    <label title="{w("song_pc_title")}"><input type="checkbox" switch id="song-pc-keys" checked> {w("song_pc")}</label>
    <small class="ui-muted" id="song-pc-hint"><kbd>1</kbd>〜<kbd>9</kbd> 🎵 <kbd>0</kbd> ⏸ <kbd>⇧</kbd> ♭⭕🎚</small>
    <button class="ui-button" type="button" id="song-pc-bind" aria-pressed="false" title="{w("song_bind_title")}">{w("song_bind")}</button>
    <button class="ui-button" type="button" popovertarget="song-syntax-help" title="{w("song_syntax_title")}">{w("song_syntax")}</button>
    <a href="https://github.com/myon-bioinformatics/MAKIMONO/blob/main/docs/browser-modules.md" title="{w("song_credit")}">©</a>
  </div>
  <div id="song-syntax-help" popover class="ui-panel">
    <h3>{w("song_syntax_heading")}</h3>
    <p>{w("song_syntax_notes", inline_code=True)}</p>
    <p>{w("song_syntax_more", inline_code=True)}</p>
    <p>{w("song_syntax_kit", inline_code=True)}</p>
    <h3>{w("song_pc")}</h3>
    <dl id="song-pc-keys-help">""" + "".join(f"<dt><kbd>{escape(keys)}</kbd></dt><dd>{escape(action)}</dd>" for keys, action in PC_KEYS) + f"""</dl>
  </div>
  <p class="ui-status" id="song-status" role="status"></p>
  <ol class="ui-current-items" id="song-sections" aria-label="{w("song_order")}"></ol>
  <div id="song-timeline" hidden></div>
  <p class="ui-status" id="song-timeline-status" role="status" hidden></p>
  <div class="fold-tabs" data-song-folds>
  <details class="ui-panel listen-fold" id="song-keys-fold" data-keys-panel>
    <summary title="{w("song_keypad_title")}">{w("song_keypad")}</summary>
    <div id="song-keys" role="group" aria-label="{w("song_keypad")}">
      <div class="listen-piano">""" + "".join(
    f'<button class="{"listen-piano-black" if "♭" in name else "listen-piano-white"}" type="button" translate="no" data-note="{name}">{name}</button>' for name in OCTAVE) + """</div>
      <div class="ui-studio-row">""" + "".join(
    f'<button class="ui-button" type="button" translate="no" data-token="{name}">{name}</button>' for name in ("I", "II", "iii", "IV", "V", "vi", "vii", "null")) + f"""<button class="ui-button" type="button" aria-label="{w("song_backspace")}">⌫</button></div>
    </div>
    <div class="ui-studio-row">
      <label>{w("song_octave")} <select class="ui-input" id="song-octave" data-ui-draft="portfolio-song-octave">""" + "".join(f"<option{' selected' if octave == 4 else ''}>{octave}</option>" for octave in range(1, 7)) + f"""</select></label>
      <label>{w("song_unit")} <select class="ui-input" id="song-unit" data-ui-draft="portfolio-song-mark">""" + "".join(   # the mark a stamp adds; its note value for a score opened from notes
        f'<option value="{row["mark"]}" data-value="{row["value"]}"{" selected" if row["value"] == 8 else ""}>{row["mark"]} {escape(row["label"])}</option>'
        for row in DATA["notes"]) + f"""</select></label>
      <label title="{w("song_ending_title")}">{w("song_ending")} <select class="ui-input" id="song-ending"><option value="">—</option>""" + "".join(
        f"<option>{escape(ending)}</option>" for ending in WORDS["song_endings"].split("、")) + f"""</select></label>
      <label title="{w("song_on_title")}">{w("song_on")} <select class="ui-input" id="song-on" translate="no"><option value="">—</option>""" + "".join(
        f"<option>{degree}</option>" for degree in _song_toon().degree_names("C")) + f"""</select></label>
    </div>
  </details>
  <details class="ui-panel listen-fold" id="song-pads" name="listen-tools" data-pads-panel>
    <summary>🎛 {w("song_pad")}</summary>
    <div class="ui-studio-row" data-song-pads>
      <label>{w("song_channel")} <select class="ui-input" id="song-channel" aria-label="{w("song_channel")}"></select></label>
      <label>{w("song_pad_family")} <select class="ui-input" id="song-pad-family" aria-label="{w("song_pad_family")}">
        {"".join(f'<option value="{row["id"]}">{escape(row["label"])}</option>' for row in DATA["pads"])}
      </select></label>
      <label>{w("song_pad")} <select class="ui-input" id="song-pad" aria-label="{w("song_pad")}"></select></label>
      <button class="ui-button" type="button" id="song-pad-preview">{w("song_pad_preview")}</button>
      <button class="ui-button" type="button" id="song-pad-assign">{w("song_pad_assign")}</button>
    </div>
    <div class="ui-studio-row" data-song-pad-sampler>
      <button class="ui-button" type="button" id="song-sample-rec" aria-pressed="false">{w("song_record")}</button>
      <label title="{w("song_sample_title")}"><input type="checkbox" switch id="song-sample-use" disabled> {w("song_sample_use")}</label>
      <button class="ui-button" type="button" id="song-pad-register">{w("song_pad_register")}</button>
      <button class="ui-button" type="button" id="song-sample-track" disabled>{w("song_sample_track")}</button>
      <label class="ui-button">{w("song_vocal_import")}<input id="song-vocal-import" type="file" aria-describedby="song-vocal-note" accept=".wav,audio/wav,audio/x-wav" hidden data-chrome-io="{w("song_vocal_import")}"></label>
      <label title="{w("song_vocal_pitch_note")}"><input type="checkbox" switch id="song-vocal-pitch" disabled> {w("song_vocal_pitch")}</label>
    </div>
    <p class="ui-muted" id="song-vocal-note" data-texts='{_texts("song_vocal_note")}'>{w("song_vocal_note")}</p>
    <p class="ui-status" id="song-sample-status" role="status">{w("song_sample_hint")}</p>
    <p class="ui-status" id="song-pad-status" role="status">{w("song_pad_hint")}</p>
  </details>
  <details class="ui-panel listen-fold" id="song-look" name="listen-tools" data-look-panel>
    <summary>🎨 {w("studio_track_appearance")}</summary>
    <div data-song-appearance-host role="group" aria-label="{w("studio_track_appearance")}"></div>
  </details>
  <details class="ui-panel listen-fold" id="song-lyrics-fold" name="listen-tools" data-lyrics-panel{" open" if song()['lyrics'] else ""}>
    <summary>📝 <span id="song-lyrics-label" data-texts='{_texts("song_lyrics")}'>{w("song_lyrics")}</span></summary>
    <textarea class="ui-input" id="song-lyrics" autocomplete="off" autocapitalize="sentences" rows="4" placeholder="{w("song_lyrics_hint")}" aria-labelledby="song-lyrics-label" aria-describedby="song-lyrics-note">{escape(song()['lyrics'], quote=False)}</textarea>
    <p class="ui-muted" id="song-lyrics-note" data-texts='{_texts("song_lyrics_note")}'>{w("song_lyrics_note")}</p>
  </details>
  <details class="ui-panel listen-xy-panel" name="listen-tools" data-xy-panel>
    <summary>{w("song_sampler")}</summary>
    <div class="ui-studio-row">
      <label>{w("song_mode")} <select class="ui-input" id="song-xy-mode">
        <option value="scale">{w("song_xy_scale")}</option>
        <option value="effect">{w("song_xy_effect")}</option>
      </select></label>
    </div>
    <canvas class="listen-xy" id="song-xy-pad" width="320" height="180" aria-label="{w("song_xy_pad")}"></canvas>
    <p class="ui-status" id="song-xy-status" role="status">{w("song_xy_hint")}</p>
  </details>
  <details class="ui-panel listen-soundtest-panel" name="listen-tools" data-soundtest-panel>
    <summary>{w("song_soundtest")}</summary>
    <div class="ui-studio-row">
      <button class="ui-button" type="button" id="song-test-left">{w("song_left")}</button>
      <button class="ui-button" type="button" id="song-test-right">{w("song_right")}</button>
      <button class="ui-button" type="button" id="song-test-sweep">{w("song_sweep")}</button>
      <button class="ui-button" type="button" id="song-test-mic" aria-pressed="false">{w("song_mic_level")}</button>
    </div>
    <p class="ui-status" id="song-soundtest-status" role="status">{_marked("song_soundtest_hint", "dBFS")}</p>
    <p class="ui-muted" id="song-mic-meter" hidden></p>
  </details>
""" + cochlea_html() + (effects_html() + "\n" if SFX else "") + "  </div>\n</section>"


def cochlea_html():
    """👂 The cochlea panel, whole: its fold, 🎙 microphone and 🐍 Python buttons, canvas and status. Its words are the manuscript's
    ``_cochlea`` group, its look ``.listen-cochlea`` / ``.listen-cochlea-panel`` (listen_lab.py) and its script the ``cochlea*`` /
    ``COCHLEA_BANDS`` / ``drawCochlea`` / ``stepCochlea`` / ``startCochleaLoop`` / ``stopMic`` names of
    ``audition_js`` (what writes to ``#song-cochlea-*``), so the panel can be lifted out to another studio as one piece."""
    w = _said
    return f"""  <details class="ui-panel listen-cochlea-panel" name="listen-tools" data-cochlea-panel>
    <summary>{_marked("song_cochlea", "ERB")}</summary>
    <p>{_marked("song_cochlea_about", "ERB")}</p>
    <div class="ui-studio-row">
      <button class="ui-button" type="button" id="song-cochlea-mic" aria-pressed="false">{w("song_mic")}</button>
      <button class="ui-button" type="button" id="song-cochlea-python">{w("song_cochlea_python")}</button>
    </div>
    <canvas class="listen-cochlea" id="song-cochlea-canvas" width="560" height="150" aria-label="{w("song_cochlea_map")}"></canvas>
    <p class="ui-status" id="song-cochlea-status" role="status">{w("song_cochlea_hint")}</p>
  </details>
"""


def effects_html(effects=SFX):
    """💥 Each declared effect as PySaiyanWeBoo's card (``pswlib.sfx.effect_html``): ▶ plays it from the press, 🎛 its values are
    fields, 💾 renders it offline to ``<id>.wav`` (for 🎬 the video studio's 💿 track too). Its sfx.js is the screen's
    tools/vendor/pswb/js/sfx.js."""
    from pswlib.sfx import effect_html
    cards = []
    for row in effects:
        values = {name: value for name, value in row.items() if name not in ("id", "title", "effect")}
        cards.append(effect_html(row["effect"], id="song-sfx-" + row["id"], module_base="./vendor/pswb", title=row["title"],
                                 params=values, edit=True, wav=row["id"] + ".wav"))
    return (f'  <details class="ui-panel listen-sfx-panel" name="listen-tools" data-sfx-panel>\n    <summary>{_said("song_effects")}</summary>\n'
            f'    <div class="listen-grid">{"".join(cards)}</div>\n  </details>') if cards else ""


def python_sources(root: Path) -> dict[str, str]:
    """🐍 What the composer's Pyodide room loads (``tools/listen/python.json``): MAKIMONO's room module, QueRyu's row
    ordering, SSIS's note arithmetic and Ironmate's MusicXML (with the bounded XML parser it reads through), each as vendored."""
    from importlib.resources import files
    sources = {**makimono_room_source(),
               **{f"pswlib/{name}": files("pswlib").joinpath(name).read_text(encoding="utf-8")
                  for name in ("__init__.py", "element_appearance.py")},   # 🎨 PSWB's appearance, for song_toon
               # 🏷 the HTML writer that appearance calls is Ironmate's, installed beside pswlib under its own name
               "ironlib/html_structure.py": files("pswlib").joinpath("../ironlib/html_structure.py").read_text(encoding="utf-8"),
               "song_toon.py": (root / "scripts/song_toon.py").read_text(encoding="utf-8"),
               **{name: (root / "vendor" / name).read_text(encoding="utf-8")
                  for name in ("queryu.py", "ssislib/signal.py", "ironlib/music_xml.py", "ironlib/xml_structure.py")}}
    sources |= {name: Path(path).read_text(encoding="utf-8") for name, path in _rm.waveform_shared_paths().items()}
    return sources | _rm.toon_sources(root)


@functools.cache
def _signal(root: Path = Path(__file__).resolve().parents[1]):
    """SSIS pitch names, from the vendored signal module the composer already uses for ``note_plan`` (loaded once per root,
    not once per pad)."""
    return _load_module("portfolio_ssis_signal", root / "vendor/ssislib/signal.py")


def cochlea_bands() -> list[dict[str, float]]:
    """👂 The live panel's 16 bands from SSIS (its center and the ear's weight there), the ones the page's 🐍 button asks for."""
    return [{"hz": band["center_hz"], "gain": band["middle_ear_gain"]}
            for band in _signal().cochlear_bands(rate=8000, channels=16, low_hz=100, high_hz=3800)]


@functools.cache
def _song_toon():
    """🎼 The song model beside this script (scripts/song_toon.py), loaded once."""
    return _beside("song_toon")


def number_row(root: Path = Path(__file__).resolve().parents[1]) -> dict[str, list[list[int]]]:
    """⌨️ The number row as each song key's scale: ``{key: [naturals, flats]}``, each the semitones of 1…9 above the C of the
    chosen octave (1 is the key's own note, 8 and 9 are 1 and 2 an octave up; flats a semitone lower). SSIS's note_plan reads
    the degrees (I…VII, ♭ before one), so the keyboard and a typed degree agree; the page only adds the chosen octave."""
    ssis = _signal(root)
    degrees = ("I", "II", "III", "IV", "V", "VI", "VII")
    return {key: [[ssis.note_plan(flat + degrees[digit % 7], key=key)[0]["midi"] - 60 + 12 * (digit // 7) for digit in range(9)]
                  for flat in ("", "♭")] for _, names in KEYS for key in names.split()}


def semitone_keys(root: Path = Path(__file__).resolve().parents[1]) -> dict[str, list[str]]:
    """🎚 Transposing is moving the key: each song key's neighbours a semitone ``[down, up]``, as the manuscript's ``keys``
    spell them, on the flat side (C → D♭, Am → B♭m; a major key stays major, a minor one minor). SSIS says which note a key name is."""
    ssis, steps = _signal(root), {}
    for _, names in KEYS:
        at = {ssis.note_number(key.removesuffix("m")): key for key in names.split()}
        steps |= {key: [at[(note - 1) % 12], at[(note + 1) % 12]] for note, key in at.items()}
    return steps


def degree_names() -> dict[str, tuple[str, ...]]:
    """🎼 Each song key's twelve semitones, from its own note up, as the degrees a song keeps (song_toon's ``degree_names``,
    from SSIS): a key pressed on the keypad is written with these, so the page and Python spell a note alike."""
    song_toon = _beside("song_toon")
    return {key: song_toon.degree_names(key) for _, names in KEYS for key in names.split()}


def audition_js(pyodide: str, sources: tuple[str, ...] = ("./python.json",)) -> str:
    """🎵 The audition player (an ES module the editor's page loads): it plays the notes the editor hands it and loads Tone on
    the first play gesture. 🐍 The song model is Python in a Pyodide room (``pyodide``: its runtime folder), booted when the
    editor is first touched; ``sources`` are its bundles, in order, from this module's folder. Written here, in Python, as the site's other scripts are (no .mjs in the repository)."""
    from pswlib.element_appearance import TRACK_COLORS   # 🎨 the palette element-appearance.js is handed
    return (r"""import {setCurrentItem} from "../vendor/pswb/js/current-item.js";
import {downloadText} from "../vendor/pswb/js/records.js";
import {pythonRoom} from "../vendor/pswb/js/async-task.js";
import {createAudioPlayer} from "../vendor/pswb/js/studio-audio.js";
import {createMediaTimeline, mediaAudioTrack, mediaDurationUs, mediaSpanTrack, secondsToMediaUs} from "../vendor/pswb/js/media-timeline.js";
import {keeper, bindOperationBar} from "../vendor/pswb/js/ui.js";
import {bindArtifactTabs} from "../vendor/pswb/js/artifact-tabs.js";
import {wavBlob, waveformCodec, waveformStoredBytes} from "../vendor/pswb/js/sfx.js";
import {bindStudioTrackAppearance, explicitAppearance, keptAppearance, resolveAppearance, defaultAppearance, applyTrackChrome, paintTimelineAppearances, appearanceFontCss} from "../vendor/pswb/js/element-appearance.js";

// 🔤 font shorthand would pin weight and hide the current clip's bold. Family, size, and slant stay on the track;
// weight is written only when the track sets bold, so an unset clip can still follow aria-current.
const paintTrackFont = (root, appearance) => {
  if (!root || !appearance) return;
  const sample = appearanceFontCss(appearance);
  const family = sample.slice(sample.lastIndexOf("px ") + 3);
  root.querySelectorAll("[data-track-name], [data-track-notes], .ui-media-label, .ui-media-clip").forEach(node => {
    node.style.fontFamily = family;
    node.style.fontSize = appearance.size + "px";
    if (appearance.italic === true) node.style.fontStyle = "italic";
    else node.style.removeProperty("font-style");
    if (appearance.bold === true || appearance.bold === false) node.style.fontWeight = appearance.bold ? "700" : "400";
    else node.style.removeProperty("font-weight");
  });
};

// PSWB plays the editor's integer-microsecond note plan. Its observed clock reports seconds;
// convert that position once for both the timeline and current section.
const words = SONG_WORDS, word = (name, values) => words[name].replace(/[{](\w+)[}]/g, (_, key) => values[key]);
let report = () => {};
let position, active, last;
const home = document.getElementById("song-audio").closest("main") ?? document;
const songTransport=bindOperationBar(home.querySelector("#song-play").closest("[data-ui-operation-bar]"));   // ♻️ the view's own nodes, in the page or held out of it while another view shows
const timelineHost = document.getElementById("song-timeline");
const timelineStatus = document.getElementById("song-timeline-status");
const timeline = timelineHost && createMediaTimeline(timelineHost);
const TRACK_COLORS = SONG_TRACK_COLORS, SONG = SONG_DEFAULT;   // 🎚 the manuscript's song (docs/site.md#listen-compose ``song``)
const player = createAudioPlayer(() => import("../vendor/tone-studio.min.js"), undefined, 4000, {
  position: elapsed => {
    const positionUs = elapsed === null ? null : secondsToMediaUs(elapsed);
    timeline?.position(positionUs);
    position?.(positionUs);
  },
  end: () => {                          // 🔁 the song again, as it was played, until it is stopped
    active=null;position=undefined;  // the shared player has released its prepared samples
    if (last && home.querySelector("#song-loop")?.checked) document.dispatchEvent(new CustomEvent("studio-audio-play", {detail: last}));
    else {songTransport(false);report(words.song_ended);}
  },
}, {gateRatio: 1}); // The editor's duration already includes its articulation; keep it unchanged.
// 🎛 The voices MAKIMONO's Tone build registers: its receipt lists them, so every track offers them before Tone loads
// (each starts on its own: data-track-voice).
let soundPads = [];
const padSamples = new Map();   // 🎙 pad index → {buffer, baseMidi}: a recording registered on that pad
let sampleSources = [], sampleEpoch=0;
const stopPadSamples = () => {
  sampleEpoch++;
  for (const release of sampleSources.splice(0))try{release()}catch{}
};
const padStore = () => new Promise((resolve, reject) => {
  const open = indexedDB.open("portfolio-song-pads", 1);
  open.onupgradeneeded = () => open.result.createObjectStore("samples");
  open.onsuccess = () => resolve(open.result);
  open.onerror = () => reject(open.error);
});
const writePadSample=async(index,row)=>{
  const db=await padStore();
  try{await new Promise((resolve,reject)=>{
    const tx=db.transaction("samples","readwrite");tx.objectStore("samples").put(row,index);
    tx.oncomplete=resolve;tx.onabort=tx.onerror=()=>reject(tx.error);
  })}finally{db.close()}
};
const rememberPadSample = async (index, sample) => {
  const wav = await wavBlob(sample.buffer).arrayBuffer();
  await writePadSample(index,{wav,baseMidi:sample.baseMidi});
};
// A lawful imported vocal retains the original integer PCM WAV bytes via TalkCompress.
// The original waveform is not re-encoded from AudioBuffer and the held row is encoded only.
const VOCAL_SOURCE_LIMIT=8*1024*1024,VOCAL_DECODE_LIMIT=16*1024*1024,VOCAL_ACTIVE_DECODE_LIMIT=32*1024*1024,VOCAL_STORE_LIMIT=32*1024*1024;
let vocalCodec=null,vocalBusy=false,vocalAuditionBytes=0;
const vocalMeta=meta=>meta?.format==="wav"&&Object.keys(meta).sort().join(",")==="channels,format,frames,period_frames,sample_rate,sample_width,signed"&&
  typeof meta.signed==="boolean"&&meta.period_frames===null&&[1,2].includes(meta.channels)&&[1,2,3,4].includes(meta.sample_width)&&
  Number.isSafeInteger(meta.frames)&&meta.frames>0&&meta.frames*meta.channels*4<=VOCAL_DECODE_LIMIT&&
  Number.isSafeInteger(meta.sample_rate)&&meta.sample_rate>=8000&&meta.sample_rate<=192000;
const VOCAL_ROW_KEYS=new Set(["vocal","storage","sourceSha256","sourceBytes","storedBytes","meta","baseMidi","pitch"]);
const vocalRow=row=>{
  if(!(row?.vocal===true&&Object.keys(row).every(key=>VOCAL_ROW_KEYS.has(key))&&vocalMeta(row.meta)&&typeof row.pitch==="boolean"&&
     Number.isSafeInteger(row.baseMidi)&&row.baseMidi>=0&&row.baseMidi<=127&&
     typeof row.sourceSha256==="string"&&/^[0-9a-f]{64}$/.test(row.sourceSha256)&&Number.isSafeInteger(row.sourceBytes)&&row.sourceBytes>0&&row.sourceBytes<=VOCAL_SOURCE_LIMIT&&
     Number.isSafeInteger(row.storedBytes)&&row.storedBytes>0&&row.storedBytes<=VOCAL_STORE_LIMIT))return false;
  try{return waveformStoredBytes(row.storage)===row.storedBytes}catch{return false}
};
const checkVocalDecodeBudget=(samples,already=0)=>{
  const bytes=[...new Set(samples)].reduce((total,sample)=>total+(sample.vocal?sample.meta.frames*sample.meta.channels*4:0),0);
  if(bytes+already>VOCAL_ACTIVE_DECODE_LIMIT)throw Error(words.song_vocal_decode_budget);return bytes
};
const vocalStoredBytes=except=>[...padSamples].reduce((total,[index,row])=>total+(index!==except&&row.vocal===true?row.storedBytes:0),0);
const packVocal=async(raw,baseMidi,index)=>{
  if(!(raw instanceof Uint8Array)||!raw.byteLength||raw.byteLength>VOCAL_SOURCE_LIMIT)throw Error(words.song_vocal_invalid);
  const packed=await vocalCodec.pack(raw);
  if(!vocalMeta(packed.meta)||!packed.sourceSha256Verified||packed.sourceBytes!==raw.byteLength)throw Error(words.song_vocal_invalid);
  if(packed.storedBytes+vocalStoredBytes(index)>VOCAL_STORE_LIMIT)throw Error(words.song_vocal_budget);
  return {vocal:true,storage:packed.storage,sourceSha256:packed.sourceSha256,sourceBytes:packed.sourceBytes,
    storedBytes:packed.storedBytes,meta:packed.meta,baseMidi,pitch:false};
};
const restorePadSamples = async () => {
  if (!globalThis.indexedDB) return;
  const db = await padStore();
  const read=make=>new Promise((resolve,reject)=>{
    const tx=db.transaction("samples","readonly"),request=make(tx.objectStore("samples"));
    tx.oncomplete=()=>resolve(request.result);tx.onabort=tx.onerror=()=>reject(tx.error);
  });
  let ctx=null;
  try{for(const index of await read(store=>store.getAllKeys())){
    if(!Number.isSafeInteger(index)||index<0||soundPads[index]?.index!==index)continue;
    // Read one known pad at a time. Do not retain every raw/invalid IDB row before validating its receipt.
    const row=await read(store=>store.get(index));
    // A marked vocal must satisfy its receipt. Never interpret a corrupt vocal as legacy raw audio.
    if(row?.vocal===true){
      if(vocalRow(row)&&vocalStoredBytes(index)+row.storedBytes<=VOCAL_STORE_LIMIT)padSamples.set(index,row);
      continue;
    }
    if (!row?.wav) continue;
    // Existing recorded instrument pads retain their original path and pitch.
    ctx??=new (window.AudioContext || window.webkitAudioContext)();
    try{const buffer = await ctx.decodeAudioData(row.wav.slice(0));
      padSamples.set(index,{buffer,baseMidi:row.baseMidi??60})}catch{}
  }}finally{db.close();await ctx?.close()}
};
const decodePadSample=async sample=>{
  if(!sample.vocal)return sample;
  if(!vocalRow(sample))throw Error(words.song_vocal_invalid);
  const restored=await vocalCodec.restore(sample.storage,{expected_source_sha256:sample.sourceSha256});
  if(restored.source_sha256_verified!==true||restored.raw.byteLength!==sample.sourceBytes||!vocalMeta(restored.meta)||
      !["channels","sample_width","frames","sample_rate"].every(key=>restored.meta[key]===sample.meta[key]))throw Error(words.song_vocal_invalid);
  const Decode=window.OfflineAudioContext||window.webkitOfflineAudioContext;
  if(!Decode)throw Error(words.song_vocal_invalid);
  const context=new Decode(sample.meta.channels,1,sample.meta.sample_rate);
  const original=restored.raw.byteOffset===0&&restored.raw.byteLength===restored.raw.buffer.byteLength?restored.raw.buffer:
    restored.raw.buffer.slice(restored.raw.byteOffset,restored.raw.byteOffset+restored.raw.byteLength);
  const buffer=await context.decodeAudioData(original);
  if(buffer.numberOfChannels!==sample.meta.channels||buffer.length!==sample.meta.frames||buffer.sampleRate!==sample.meta.sample_rate)throw Error(words.song_vocal_invalid);
  return {buffer,baseMidi:sample.baseMidi,pitch:sample.pitch,vocal:true};
};
let padAudio = null;
const padContext = () => {
  if (!padAudio) padAudio = new (window.AudioContext || window.webkitAudioContext)();
  if (padAudio.state === "suspended") padAudio.resume().catch(() => {});
  return padAudio;
};
const schedulePadSample=(ctx,midi,sample,start,duration,ended=()=>{})=>{
  let source=ctx.createBufferSource(),gain=ctx.createGain();
  const release=()=>{if(source){source.onended=null;try{source.stop()}catch{}try{source.disconnect();gain.disconnect()}catch{}source=gain=null;ended()}};
  try {
    source.buffer=sample.buffer;source.playbackRate.value=sample.pitch===false?1:2**((midi-sample.baseMidi)/12);
    gain.gain.value=0.9;source.connect(gain);gain.connect(ctx.destination);
    source.onended=release;source.start(start);
    source.stop(start+Math.min(duration,sample.buffer.duration/Math.max(0.01,source.playbackRate.value))+0.02);
    return release;
  }catch(error){release();throw error}
};
const playPadSample = async (midi, sample, when = 0, duration = 0.35,current=()=>true) => {
  const bytes=checkVocalDecodeBudget([sample],vocalAuditionBytes+(active?.decodedBytes??0));
  vocalAuditionBytes+=bytes;let reserved=true;
  const unreserve=()=>{if(reserved){reserved=false;vocalAuditionBytes-=bytes}};
  try{
    const mine=sampleEpoch,ctx=padContext(); // the explicit press still unlocks WebAudio before an async restore
    const decoded=await decodePadSample(sample);
    if(mine!==sampleEpoch||!current()){unreserve();return null}
    let release;
    release=schedulePadSample(ctx,midi,decoded,ctx.currentTime+Math.max(0,when),
      decoded.vocal&&decoded.pitch===false?decoded.buffer.duration:duration,
      ()=>{unreserve();const at=sampleSources.indexOf(release);if(at>=0)sampleSources.splice(at,1)});
    sampleSources.push(release);return release;
  }catch(error){unreserve();throw error}
};
const sampleForTrack = trackId => {
  const box = [...home.querySelectorAll("[data-song-track]")].find(node => node.dataset.trackId === trackId);
  const index = box?.dataset.trackPad;
  return index === undefined || index === "" ? null : padSamples.get(Number(index)) ?? null;
};
const PAD_SLOTS = 1024;
const WAVE_VOICES = new Set(["sine", "triangle", "square", "sawtooth"]);
// ♭ One spelling a pitch, as song_toon's flat_name says it: these for a reader; a plan's own names (Db4) are a machine's.
const FLAT_NAMES = """ + json.dumps(OCTAVE, ensure_ascii=False) + r""";
const noteOfMidi = midi => FLAT_NAMES[((midi % 12) + 12) % 12] + (Math.floor(midi / 12) - 1);
const shownNote = name => typeof name === "string" ? name.replace(/^([A-G])b/, "$1♭") : name;
const midiOfNote = name => {
  const match = /^([A-G])([#b]?)(-?[0-9])$/.exec(name);
  if (!match) return null;
  const step = FLAT_NAMES.indexOf(match[1]) + ({"": 0, "#": 1, b: -1}[match[2]]);
  const midi = (Number(match[3]) + 1) * 12 + step;
  return midi >= 0 && midi <= 127 ? midi : null;
};
const voiceKind = (name, spec) => {
  if (name === "drums") return "drum";
  const urls = spec?.options?.urls ?? {};
  if (spec?.instrument === "Sampler" && Object.keys(urls).length <= 1) return "sfx";
  if (WAVE_VOICES.has(name) || spec?.instrument === "Synth") return "wave";
  return "instrument";
};
const buildSoundPads = voices => {
  const ordered = Object.entries(voices ?? {});
  const pads = [];
  const push = (name, spec, midi, kind) => {
    if (pads.length >= PAD_SLOTS || midi < 0 || midi > 127) return;
    const note = noteOfMidi(midi), index = pads.length;
    pads.push({index, voice: name, midi, note, kind, label: `${index} · ${spec.icon ?? ""} ${name} · ${note}`.trim()});
  };
  const kinds = Object.fromEntries(ordered.map(([name, spec]) => [name, voiceKind(name, spec)]));
  const homes = {};
  for (const [name, spec] of ordered) {
    const urls = spec?.options?.urls ?? {};
    const kind = kinds[name];
    const keys = Object.keys(urls).map(midiOfNote).filter(midi => midi !== null);
    homes[name] = kind === "drum" && keys.length ? Math.min(...keys) : 60;
    push(name, spec, homes[name], kind);
  }
  const queues = ordered.map(([name, spec]) => {
    const kind = kinds[name], urls = spec?.options?.urls ?? {};
    const pitches = kind === "drum"
      ? [...new Set(Object.keys(urls).map(midiOfNote).filter(midi => midi !== null && midi !== homes[name]))].sort((a, b) => a - b)
      : Array.from({length: 60}, (_, i) => 36 + i).filter(midi => midi !== homes[name]);
    return [name, spec, kind, pitches];
  });
  const cursor = queues.map(() => 0);
  while (pads.length < PAD_SLOTS) {
    let progressed = false;
    for (let i = 0; i < queues.length && pads.length < PAD_SLOTS; i++) {
      const [name, spec, kind, pitches] = queues[i];
      if (cursor[i] < pitches.length) {
        push(name, spec, pitches[cursor[i]++], kind);
        progressed = true;
      }
    }
    if (!progressed) break;
  }
  let low = 35, high = 96;
  while (pads.length < PAD_SLOTS && (low >= 0 || high <= 127)) {
    for (const [name, spec] of ordered) {
      if (kinds[name] === "drum") continue;
      if (low >= 0) push(name, spec, low, kinds[name]);
      if (pads.length < PAD_SLOTS && high <= 127) push(name, spec, high, kinds[name]);
      if (pads.length >= PAD_SLOTS) break;
    }
    low -= 1;
    high += 1;
  }
  return pads;
};
// 🥁 A voice the key does not move: null for a pitched voice, a kit's sounds (their MIDI numbers, in order: a row's
// sound names one) or [] for one recording (its degrees are read in C). song_toon's note_plan takes the same value.
let voiceSpecs = {}, onVoices = () => {};
const kitOf = voice => {
  const spec = Object.hasOwn(voiceSpecs, voice) ? voiceSpecs[voice] : null, kind = spec ? voiceKind(voice, spec) : "";
  if (kind !== "drum") return kind === "sfx" ? [] : null;
  return [...new Set(Object.keys(spec.options?.urls ?? {}).map(midiOfNote).filter(midi => midi !== null))].sort((a, b) => a - b);
};
// 🥁 A drum's MIDI number → the name a row keeps (song_toon's DRUMS, General MIDI's percussion).
const DRUMS = """ + json.dumps({midi: name for name, midi in _song_toon().DRUMS.items()}) + r""";
const kitNames = voice => Object.entries(voiceSpecs[voice]?.options?.urls ?? {}).map(([note, file]) => [midiOfNote(note), file])
  .filter(([midi]) => midi !== null).sort(([a], [b]) => a - b).map(([, file]) => String(file).replace(/^.*\//, "").replace(/\.\w+$/, "").replace(/^drum_/, ""));
const kits = () => Object.fromEntries(Object.keys(voiceSpecs).map(voice => [voice, kitOf(voice)]).filter(([, kit]) => kit));
const channelPad = () => {
  const id = home.querySelector("#song-channel")?.value;
  const box = [...home.querySelectorAll("[data-song-track]")].find(node => node.dataset.trackId === id)
    ?? home.querySelector("[data-song-track]");
  return box?.dataset.trackPad ?? "";
};
const syncVocalControls=()=>{
  const select=home.querySelector("#song-pad"),pitch=home.querySelector("#song-vocal-pitch"),row=select?.value?padSamples.get(Number(select.value)):null;
  if(pitch){pitch.disabled=vocalBusy||!row?.vocal;pitch.checked=Boolean(row?.vocal&&row.pitch)}
};
const fillPadSelect = (prefer = "") => {
  const family = home.querySelector("#song-pad-family")?.value || "all";
  const select = home.querySelector("#song-pad");
  if (!select) return;
  const kept = prefer || select.value || channelPad();
  const shown = soundPads.filter(pad => family === "all" || pad.kind === family);
  select.replaceChildren(...shown.map(pad => new Option(padSamples.has(pad.index) ? `${pad.label} · ${padSamples.get(pad.index).vocal?words.song_vocal_sample:words.song_pad_sample}` : pad.label, String(pad.index))));
  if (kept && [...select.options].some(option => option.value === String(kept))) select.value = String(kept);
  syncVocalControls();
};
home.querySelector("#song-pad-family")?.addEventListener("change", fillPadSelect);
home.querySelector("#song-pad")?.addEventListener("change",syncVocalControls);
let padsRestored = Promise.resolve();
const voicesLoaded = fetch(new URL("../vendor/tone-studio.build.json", import.meta.url)).then(r => r.ok ? r.json() : null).then(receipt => {
  const voices = Object.entries(receipt?.voices ?? {});
  voiceSpecs = receipt?.voices ?? {};
  for (const voice of voices.length ? home.querySelectorAll("[data-track-voice]") : []) {
    const kept = voice.dataset.trackVoice || voice.value;
    voice.replaceChildren(...voices.map(([name, {icon}]) => new Option(`${icon} ${name}`, name)));
    if (Object.hasOwn(receipt.voices, kept)) voice.value = kept;
    if (voice.value) voice.dataset.trackVoice = voice.value;
    voice.parentElement.hidden = false;
  }
  if (voices.length) {
    soundPads = buildSoundPads(receipt.voices);
    padsRestored = restorePadSamples().catch(() => {}).finally(fillPadSelect);
    const status = home.querySelector("#song-pad-status");
    if (status && soundPads.length === PAD_SLOTS) status.textContent = words.song_pad_ready.replace("{count}", String(soundPads.length));
  }
  onVoices();
}).catch(() => {});
const stop = (repeating=false) => {
  try{if(!repeating)songTransport(false)}finally{
    try{player.stop()}finally{
      stopPadSamples();active=null;position=undefined;
      timeline?.position(null); // also resets a play cancelled before the player starts watching
    }
  }
};
document.addEventListener("studio-audio-stop", () => { last = null; stop(); });
const songRoute=name=>["listen-compose","composition"].includes(name);
const songHomeActive=()=>home.isConnected&&!home.closest?.("[data-ui-view]")?.hidden&&
  (!document.documentElement.dataset.uiViewLoading||songRoute(document.documentElement.dataset.uiViewLoading));
const leaveSong=()=>{
  last=null;
  const control=home.querySelector("#song-stop");
  // The existing stop entry also invalidates the editor's pending arrangement turn.
  if(control?.onclick)control.click();else stop();
};
window.addEventListener("pagehide",leaveSong);
for(const event of ["ui-view-loading","ui-chrome-view"])document.addEventListener(event,({detail})=>{
  if(!songRoute(detail?.name))leaveSong();
});
const renderSongTimeline = detail => {
  if (!timeline) return false;
  timeline.clear();
  if (timelineStatus) timelineStatus.hidden = true;
  try {
    const plan = detail.tracks.flatMap(track => track.notes);
    const tracks = detail.tracks.map(({id, name, notes}, index) => mediaAudioTrack(notes.filter(note => note.note != null).map(note => ({...note, note: shownNote(note.note)})),
      {id: id || ("track-" + index), label: name}));
    const duration = Math.max(mediaDurationUs(tracks), ...plan.map(note => note.start_us + note.duration_us));
    if (detail.sections) tracks.unshift(mediaSpanTrack(detail.sections.labels, detail.sections.starts_us,
      duration, {label: words.song_order}));
    timeline.render(tracks, duration, {label: words.song_timeline});
    paintTimelineAppearances(timelineHost, detail.tracks);
    for (const track of detail.tracks) {
      const lane = timelineHost.querySelector(`.ui-media-track[data-track="${CSS.escape(track.id)}"]`);
      if (!lane || !track.appearance) continue;
      paintTrackFont(lane, track.appearance);
    }
    return true;
  } catch (error) {
    // A display-only bound must not prevent an existing playable score.
    timeline.clear();
    if (timelineStatus) {
      timelineStatus.textContent = words.studio_no_timeline + error.message;
      timelineStatus.hidden = false;
    }
    return false;
  }
};
document.addEventListener("studio-audio-play", async ({detail}) => {
  if(!songHomeActive())return;
  const repeating=detail===last; // a natural loop keeps its existing surface; never steals another owner's pin
  stop(repeating);
  ({report, position} = last = detail);
  const said = report, request = {};
  active = request;
  try {
    // Both the player and the display consume these integer-microsecond plans: one per track, each note naming its voice.
    const plan = detail.tracks.flatMap(track => track.notes);
    stopPadSamples();
    const sampleNotes = [], toneNotes = [];
    for (const note of plan) {
      const sample = note.note == null ? null : sampleForTrack(note.track);
      if (sample && Number.isFinite(note.midi)) sampleNotes.push({note, sample});
      else toneNotes.push(note);
    }
    renderSongTimeline(detail);
    if(sampleNotes.some(({sample})=>sample.vocal))said(words.song_vocal_preparing);
    const decodedBytes=checkVocalDecodeBudget(sampleNotes.map(({sample})=>sample),vocalAuditionBytes);
    request.decodedBytes=decodedBytes;
    const decoded=new Map(),prepared=[];
    for(const {note,sample} of sampleNotes){
      if(!decoded.has(sample))decoded.set(sample,await decodePadSample(sample));
      if(active!==request)return;
      const held=decoded.get(sample);
      prepared.push({start_us:note.start_us,duration_us:Math.max(50000,note.duration_us),
        schedule:(ctx,when,duration)=>schedulePadSample(ctx,note.midi,held,when,duration)});
    }
    const count=await player.play(toneNotes,undefined,prepared);
    if(active===request){
      if(count){if(!repeating)songTransport(true);said(word("song_playing",{count}));}
      else songTransport(false);
    }
  } catch (error) {
    if (active !== request) return; // a cancelled audition cannot overwrite its successor's status
    try{stop()}catch{}
    said(error.message === "audio start timeout"
      ? words.song_timeout
      : words.song_cannot_play + error.message);
  }
});
document.getElementById("song-audio").hidden = false;

const editor = document.querySelector("[data-music-editor]");
if (editor) {
  const $ = id => home.querySelector("#" + id);
  // PSWB localizes surrounding text but deliberately leaves textarea content alone.
  const hintLyrics = lang => {
    const said = name => words[lang === "ja" ? name : name + "_en"];
    $("song-lyrics").placeholder = said("song_lyrics_hint");
    $("song-open").dataset.chromeIo = said("song_import");
    $("song-save").dataset.chromeIo = said("song_export");
    $("song-open-toon").dataset.chromeIo = said("song_import_toon");
    $("song-save-toon").dataset.chromeIo = said("song_export_toon");
  };
  document.addEventListener("ui-lang", event => hintLyrics(event.detail?.lang));
  hintLyrics(document.querySelector("[data-ui-chrome]")?.lang ?? "ja");
  // 🐍 The song model is Python (MAKIMONO's Pyodide room): QueRyu puts the parts in the song's order, SSIS gives notes
  // their pitch and time. The room boots when the editor is first touched, so a play press seldom waits for it.
  const room = pythonRoom({runtime: PYODIDE, sources: SOURCES.map(source => new URL(source, import.meta.url).href), module: "makimono_pyodide"});
  let booted, turn = 0;
  const boot = () => booted ??= room.boot().catch(error => { booted = undefined; throw error; });
  const told = error => String(error?.message ?? error).trim().split("\n").pop().replace(/^[\w.]+: /, "");   // Python's last line
  const invokePython = async (module, name, request) => {
    try { await boot(); } catch (error) { throw Object.assign(new Error(words.song_no_python + told(error)), {room: true}); }
    return JSON.parse(await room.call("invoke_json", [module, name, JSON.stringify(request)]));
  };
  const python = (module, name, ...args) => invokePython(module, name, {args});
  vocalCodec=waveformCodec(([module,name],...args)=>python(module,name,...args));
  const say = (error, hint) => error.room ? error.message : hint + told(error);   // the room's trouble is not the input's
  for (const touch of ["pointerdown", "focusin"]) editor.addEventListener(touch, () => boot().catch(() => {}), {once: true});
  // 🎚 A track: its voice, its octave, whether it plays chords, and its notes: rows (song_toon's shape) in one or more parts.
  // QueRyu puts named parts in the song's order and SSIS gives the rows pitch and time, both through song_toon's track_plan.
  // 🎼 What the page holds of a track's notes: {parts: [{name, notes: [row]}], at: the part shown, picked: the chip chosen}.
  const scores = new WeakMap();
  const scoreOf = box => scores.get(box) ?? scores.set(box, {parts: [{name: "", notes: []}], at: 0, picked: null}).get(box);
  const setScore = (box, track = {}) => scores.set(box, {at: 0, picked: null, parts: Array.isArray(track.parts) && track.parts.length
    ? track.parts.map(part => ({name: String(part.name ?? ""), notes: (part.notes ?? []).map(note => ({...note}))}))
    : [{name: "", notes: (Array.isArray(track.notes) ? track.notes : []).map(note => ({...note}))}]});
  const keptScore = box => {                                   // as an original keeps it: notes, or parts by name
    const {parts} = scoreOf(box);
    return parts.length === 1 && !parts[0].name ? {notes: parts[0].notes} : {parts: parts.map(({name, notes}) => ({name, notes}))};
  };
  const trackBoxes = () => [...editor.querySelectorAll("[data-song-track]")];
  // 🎯 Input can target several tracks explicitly; otherwise the last touched track stays the default.
  let current = trackBoxes()[0];
  // Navigate the already-authored tracks without changing their input routes, solo/mute, notes or simultaneous playback.
  const trackTabs=bindArtifactTabs($("song-track-tabs").closest("[data-ui-artifact-tabs]"),{
    read:()=>{
      const boxes=trackBoxes(),items=boxes.map((box,index)=>({id:box.dataset.trackId,
        label:box.querySelector("[data-track-name]").value.trim()||box.dataset.songTrack||word("song_track_default",{n:index+1})}));
      // An invalid local draft is not a second identity model: refuse its ambiguous rail rather than invent IDs.
      if(items.some(item=>!item.id)||new Set(items.map(item=>item.id)).size!==items.length)return{items:[],selected:null};
      return {items,selected:(boxes.includes(current)?current:boxes[0])?.dataset.trackId??null,canAdd:boxes.length<16};
    },
    select:id=>{
      const box=trackBoxes().find(node=>node.dataset.trackId===id);if(!box)return;
      touch(box);
      const grid=box.parentElement,b=box.getBoundingClientRect(),r=grid.getBoundingClientRect();
      if(b.left<r.left)grid.scrollLeft+=b.left-r.left;
      else if(b.right>r.right)grid.scrollLeft+=b.right-r.right;
    },
    add:()=>addTrackFromRail(),
  });
  const touch = box => {
    if (!box || box === current) return;
    current?.removeAttribute("data-current");
    (current = box).setAttribute("data-current", "");
    trackTabs.render();
  };
  current.setAttribute("data-current", "");
  const inputTracks = () => {
    const boxes = trackBoxes(), chosen = boxes.filter(box => box.querySelector("[data-track-input]").checked);
    return chosen.length ? chosen : [boxes.includes(current) ? current : boxes[0]].filter(Boolean);
  };
  for (const kind of ["pointerdown", "focusin"]) editor.querySelector("[data-song-tracks]").addEventListener(kind, ({target}) => touch(target.closest("[data-song-track]")));
  // A removal must not change any surviving track ID. Imported IDs may use this same prefix.
  let nextTrackNumber = 5;
  const allocateTrackId = () => {
    const active = new Set(trackBoxes().map(box => box.dataset.trackId));
    let id;
    do { id = "track-" + nextTrackNumber++; } while (active.has(id));
    return id;
  };
  // 🎨 One appearance per track: its own fields (only those set) over the song's (🌐) over the defaults.
  const trackAppearances = new Map(SONG.tracks.map(track => [track.id, explicitAppearance(track.appearance)]));
  let songAppearance = explicitAppearance(SONG.appearance);
  const trackIndex = id => Math.max(0, trackBoxes().findIndex(box => box.dataset.trackId === id));
  const baseOf = id => defaultAppearance(id ? trackIndex(id) : 0, TRACK_COLORS);
  const readAppearance = id => resolveAppearance(trackAppearances.get(id), songAppearance, baseOf(id));
  const syncTrackChrome = box => {
    const appearance = readAppearance(box.dataset.trackId);
    applyTrackChrome(box, appearance);
    paintTrackFont(box, appearance);
    const lane = document.getElementById("song-timeline")?.querySelector(`.ui-media-track[data-track="${CSS.escape(box.dataset.trackId)}"]`);
    if (lane) paintTrackFont(lane, appearance);
    const name = box.querySelector("[data-track-name]")?.value?.trim();
    if (name) box.dataset.songTrack = name;
  };
  const syncAllTrackChrome = () => trackBoxes().forEach(syncTrackChrome);
  let appearancePanel;
  const appearanceHost = editor.querySelector("[data-song-appearance-host]");
  if (appearanceHost) {
    appearancePanel = bindStudioTrackAppearance({
      words, host: appearanceHost,
      listTracks: () => trackBoxes().map(box => ({
        id: box.dataset.trackId,
        label: box.querySelector("[data-track-name]").value.trim() || box.dataset.songTrack,
      })),
      readOwn: id => trackAppearances.get(id), writeOwn: (id, record) => trackAppearances.set(id, record),
      readParent: () => songAppearance, writeParent: record => { songAppearance = record; },
      baseOf, onChange: () => { syncAllTrackChrome(); keepDraft(); },
    });
  }
  const voiceOf = box => box?.querySelector("[data-track-voice]")?.value || box?.querySelector("[data-track-voice]")?.dataset.trackVoice || "";
  const octaveOf = box => kitOf(voiceOf(box))?.length ? 0 : Number(box?.querySelector("[data-track-octave]")?.value) || 0;   // 🥁 a kit has no octaves
  const tracks = () => trackBoxes().map(box => ({
    id: box.dataset.trackId, name: box.querySelector("[data-track-name]").value.trim() || box.dataset.songTrack,
    voice: voiceOf(box), kit: kitOf(voiceOf(box)),
    pad: box.dataset.trackPad ?? "",
    chords: box.querySelector("[data-track-chords]").checked,
    loop: box.querySelector("[data-track-loop]").checked, solo: box.querySelector("[data-track-solo]").checked,
    mute: box.querySelector("[data-track-mute]").checked, now: box.querySelector("[data-track-now]"),
    octave_shift: octaveOf(box),
    appearance: readAppearance(box.dataset.trackId),
    ...keptScore(box), sounding: scoreOf(box).parts.some(part => part.notes.length)}));
  const addTrackBox = ({id, name, voice, appearance, pad, notes, parts, chords = false, loop = false, octave_shift = 0} = {}) => {
    const host = editor.querySelector("[data-song-tracks]");
    const model = trackBoxes()[0];
    const box = model.cloneNode(true);
    const index = trackBoxes().length;
    const trackId = id || allocateTrackId();
    box.dataset.trackId = trackId;
    box.dataset.songTrack = name || word("song_track_default", {n: index + 1});
    trackAppearances.set(trackId, explicitAppearance(appearance));
    box.querySelector("[data-track-name]").value = name || word("song_track_default", {n: index + 1});
    box.querySelector("[data-track-voice]").dataset.trackVoice = voice || "piano";
    box.querySelector("[data-track-voice]").value = voice || "piano";
    if (pad == null) delete box.dataset.trackPad;
    else box.dataset.trackPad = String(pad);
    box.querySelector("[data-track-octave]").value = String(octave_shift);
    box.querySelector("[data-track-chords]").checked = Boolean(chords);
    box.querySelector("[data-track-loop]").checked = Boolean(loop);
    box.querySelector("[data-track-input]").checked = false;
    box.querySelector("[data-track-solo]").checked = false;
    box.querySelector("[data-track-mute]").checked = false;
    box.querySelector("[data-track-now]").textContent = "";
    box.removeAttribute("data-current");
    host.append(box);
    setScore(box, {notes, parts});
    drawNotes(box);
    syncTrackChrome(box);
    appearancePanel?.refreshOptions();
    syncChannels();
    return box;
  };
  const syncChannels = () => {
    trackTabs.render(); // membership, names and restored stable IDs use the same projection as the channel list
    const select = $("song-channel");
    if (!select) return;
    const chosen = select.value;
    select.replaceChildren(...trackBoxes().map((box, index) => {
      const name = box.querySelector("[data-track-name]")?.value?.trim() || box.dataset.songTrack || word("song_track_default", {n: index + 1});
      return new Option(`${index + 1} · ${name}`, box.dataset.trackId);
    }));
    if ([...select.options].some(option => option.value === chosen)) select.value = chosen;
  };
  const ensureTrackBoxes = count => {
    while (trackBoxes().length < count) addTrackBox({});
    while (trackBoxes().length > count) trackAppearances.delete(trackBoxes().at(-1).dataset.trackId), trackBoxes().at(-1).remove();
  };
  const applyTrack = (box, track) => {
    const set = (field, value) => {
      if (!field) return;
      if (field.type === "checkbox") field.checked = Boolean(value);
      else field.value = value;
      field.dispatchEvent(new Event("input", {bubbles: true}));
    };
    set(box.querySelector("[data-track-name]"), track.name);
    const voice = box.querySelector("[data-track-voice]");
    if (voice && track.voice) {
      voice.dataset.trackVoice = track.voice;
      if ([...voice.options].some(option => option.value === track.voice)) voice.value = track.voice;
    }
    if (track.pad === "" || track.pad == null) delete box.dataset.trackPad;
    else box.dataset.trackPad = String(track.pad);
    set(box.querySelector("[data-track-octave]"), track.octave_shift ?? track.octave ?? 0);   // 📥 octave: a draft from before the shift had its own name
    set(box.querySelector("[data-track-chords]"), track.chords);
    set(box.querySelector("[data-track-loop]"), track.loop);
    // Routing is transient editor state, not part of a song or imported score.
    box.querySelector("[data-track-input]").checked = false;
    for (const name of ["solo", "mute"]) if (track[name] !== undefined)
      set(box.querySelector(`[data-track-${name}]`), track[name]);
    setScore(box, track);
    drawNotes(box);
    syncTrackChrome(box);
  };
  // 📂 A whole song into the editor: a TOON original, the 📝 draft, or MusicXML (which carries no appearance). Its notes are
  // rows by now: what was written as text or with note names went through song_toon's degrees where it was opened.
  const applyScore = (score, {looks = true, draft = false} = {}) => {
    const set = (field, value) => {
      if (value === undefined) return;
      if (field.tagName === "SELECT" && ![...field.options].some(option => option.value === String(value))) return;
      field.value = value;
      field.dispatchEvent(new Event("input", {bubbles: true}));
    };
    for (const name of ["key", "bpm", "order", "lyrics"]) set($("song-" + name), score[name]);
    if (looks) songAppearance = explicitAppearance(score.appearance);
    for (const box of trackBoxes()) releaseTrackSynth(box.dataset.trackId);
    ensureTrackBoxes(score.tracks.length);
    const boxes = trackBoxes();
    // Resolve all final IDs and looks before mutating boxes. A box's temporary ID
    // can already be another box's restored ID (including swaps).
    const restored = boxes.map((box, index) => {
      const track = score.tracks[index] ?? {};
      return {
        id: track.id || box.dataset.trackId,
        appearance: track.id || track.appearance ? explicitAppearance(track.appearance)
          : trackAppearances.get(box.dataset.trackId) ?? {},
        track,
      };
    });
    trackAppearances.clear();
    boxes.forEach((box, index) => {
      const {id, appearance} = restored[index];
      box.dataset.trackId = id;
      trackAppearances.set(id, appearance);
    });
    boxes.forEach((box, index) => {
      applyTrack(box, restored[index].track);
      if (draft) box.querySelector("[data-track-input]").checked = restored[index].track.input_target === true;
    });
    if (!current.isConnected) touch(trackBoxes()[0]);
    syncAllTrackChrome();
    appearancePanel?.refreshOptions();
    syncChannels();
    older = false;
  };
  editor.querySelector("[data-song-tracks]").addEventListener("input", ({target}) => {
    const box = target.closest("[data-song-track]");
    if (box && target.matches("[data-track-name]")) {
      syncTrackChrome(box);
      appearancePanel?.refreshOptions();
      syncChannels();
    }
  });
  editor.querySelector("[data-song-tracks]").addEventListener("click", ({target}) => {
    const remove = target.closest("[data-track-remove]");
    if (!remove || trackBoxes().length <= 1) return;
    const removed = remove.closest("[data-song-track]");
    releaseTrackSynth(removed.dataset.trackId);
    trackAppearances.delete(removed.dataset.trackId);
    removed.remove();
    if (removed === current) touch(trackBoxes()[0]);
    appearancePanel?.refreshOptions();
    syncChannels();
    keepDraft();
  });
  function addTrackFromRail() {
    if (trackBoxes().length >= 16) return $("song-status").textContent = words.song_track_limit;
    const box=addTrackBox({});touch(box);   // the new tab is current, never an implicit change to checked input routes
    box.scrollIntoView({block: "nearest", inline: "nearest"});   // ↔️ on a phone the tracks stand sideways
    keepDraft();
    $("song-status").textContent = words.song_track_added;
  }
  // 🧾 The song as an original: what song_toon writes (appearance only where one is set) and the 📝 draft keeps.
  // A track's 🎛 pad is kept by the draft; an original keeps it only where the pad holds a 🎙 recording (``recorded``).
  const scoreDocument = recorded => ({
    key: $("song-key").value, bpm: Number($("song-bpm").value), order: $("song-order").value, lyrics: $("song-lyrics").value,
    appearance: keptAppearance(songAppearance),
    tracks: tracks().map(({id, name, voice, octave_shift, chords, loop, notes, parts, pad}) =>
      ({id, name, voice, octave_shift, chords, loop, ...(parts ? {parts} : {notes}), ...(pad === "" || (recorded && !padSamples.has(Number(pad))) ? {} : {pad: Number(pad)}),
        appearance: keptAppearance(trackAppearances.get(id))})),
  });
  // 📝 One draft for the whole song, in this browser (PySaiyanWeBoo's keeper), not one per field: it comes back on the next
  // visit, and the manuscript's song is what a cleared browser opens with.
  const [readDraft, writeDraft] = keeper("portfolio-song");
  let older = false;   // 📥 a draft only Python can read is waiting (openOlder): nothing is written over it
  const saveDraft = () => {
    if (older) return;
    const score = scoreDocument();
    tracks().forEach(({solo, mute}, index) => Object.assign(score.tracks[index], {solo, mute,
      input_target: trackBoxes()[index].querySelector("[data-track-input]").checked}));
    return writeDraft(JSON.stringify(score));
  };
  let drafting;
  const flushDraft = () => { clearTimeout(drafting); drafting = undefined; return saveDraft(); };
  const keepDraft = () => { clearTimeout(drafting); drafting = setTimeout(flushDraft, 300); };
  document.addEventListener("pswb-before-backup", event => {
    if (drafting !== undefined && editor.isConnected && event.detail?.scope === "myon-portfolio"
        && event.detail.keys.includes("portfolio-song") && flushDraft() === false) event.preventDefault();
  });
  const resetNow = () => { for (const el of editor.querySelectorAll("[data-track-now]")) el.textContent = ""; };
  // 🐍 One track, planned by song_toon's track_plan: its parts in the song's order (a 🔁 track ``times`` over), its rows
  // given pitch and time by SSIS; ``moved`` adds the track's octave.
  const planned = async (track, moved, parameters, times = 1) => {
    try {
      const {notes, parts, octave_shift, chords} = track;
      return await python("song_toon", "track_plan", {octave_shift, chords, ...(parts ? {parts} : {notes})},
        ...parameters, track.kit, moved, times);
    } catch (error) { throw error.room ? error : Object.assign(new Error(track.name + ": " + told(error)), {cause: error}); }
  };
  // 🎼 The song: every track that has notes, planned; a 🔁 track then again, as many times as reach the end of the
  // longest track that does not loop (a track's last entry, note or rest, is where it ends).
  const song = async (moved, current=()=>true) => {
    const parameters = [$("song-key").value, Number($("song-bpm").value), $("song-order").value];
    const rows = [], end = row => row.notes.at(-1).start_us + row.notes.at(-1).duration_us;
    const pending = tracks().filter(track => track.sounding).map(track => ({
      ...track, ...(track.parts ? {parts: structuredClone(track.parts)} : {notes: structuredClone(track.notes)}),
    }));
    for (const track of pending){
      if(!current())return null;
      const drawn=await planned(track,moved,parameters);if(!current())return null;
      rows.push({...track,kept:track,...drawn});   // the plan's notes take the place of the rows: ``kept`` has them
    }
    const length = Math.max(0, ...rows.filter(row => !row.loop).map(end));
    for (const row of rows.filter(row => row.loop && end(row) < length)){
      if(!current())return null;
      const drawn=await planned(row.kept,moved,parameters,Math.min(64, Math.ceil(length / end(row))));if(!current())return null;
      Object.assign(row,drawn);
    }
    return rows;
  };
  const fields = () => [$("song-bpm"), ...editor.querySelectorAll("[data-track-octave]")].every(field => field.reportValidity());
  const songSections = $("song-sections");
  const selectedRows = allRows => allRows.some(row => row.solo)
    ? allRows.filter(row => row.solo && !row.mute) : allRows.filter(row => !row.mute);
  const timelineDetail = played => ({
    tracks: played.map(({id, name, voice, notes, appearance}) => ({id, name, appearance,
      notes: notes.map(note => ({...note, track: id, voice: voice || undefined}))})),
    sections: played.find(track => track.sections)?.sections,
  });
  const showSongSections = sections => songSections.replaceChildren(...(sections?.labels ?? []).map(
    name => Object.assign(document.createElement("li"), {textContent: name})));
  // One TOON song/SSIS plan and selected arrangement for both preview and playback. A
  // silent preview neither dispatches studio-audio-play nor starts audio or adds a draft.
  // Both operations must discard an answer if the edited score changes while Python works.
  const arrangementSnapshot = () => JSON.stringify([scoreDocument(), tracks().map(({solo, mute}) => [solo, mute])]);
  const arrangeSong = async (silent) => {
    $("song-stop").click();
    if (!fields()) return;
    const mine = turn, snapshot = arrangementSnapshot(), report = text => { $("song-status").textContent = text; };
    if (silent) {
      timeline?.clear();
      if (timelineStatus) timelineStatus.hidden = true;
      showSongSections(null);
    }
    try {
      report("⏳ 🐍");
      const allRows = await song(true,()=>mine===turn&&songHomeActive());
      if (!allRows||mine !== turn||!songHomeActive()) return;
      if (snapshot !== arrangementSnapshot()) return report(words.studio_stopped);
      if (!allRows.length) return report(words.song_empty);
      const played = selectedRows(allRows);
      if (!played.length) return report(words.song_all_muted);
      const detail = timelineDetail(played), {sections} = detail;
      showSongSections(sections);
      if (silent) {
        setCurrentItem(songSections, null);
        if (renderSongTimeline(detail)) {
          timeline.position(null); // shared timeline initially marks time 0; a silent preview has no playing item
          report(words.song_timeline);
        }
        return;
      }
      document.dispatchEvent(new CustomEvent("studio-audio-play", { detail: {
        ...detail, report,
        position: positionUs => {
          if (sections) setCurrentItem(songSections, positionUs === null ? null : sections.starts_us.findLastIndex(start => start <= positionUs));
          if (positionUs === null) return resetNow();
          for (const row of played) {
            if (!row.now) continue;
            const sounding = row.notes.filter(note => note.note != null && note.start_us <= positionUs && positionUs < note.start_us + note.duration_us);
            row.now.textContent = sounding.length ? [...new Set(sounding.map(note => shownNote(note.note)))].join("+") : "";
          }
        },
      } }));
    } catch (error) { if (mine === turn&&songHomeActive()) report(snapshot === arrangementSnapshot() ? say(error, words.song_check_input) : words.studio_stopped); }
  };
  $("song-preview").onclick = () => arrangeSong(true);
  $("song-preview").disabled = false;
  $("song-play").onclick = () => arrangeSong(false);
  $("song-play").disabled = false;
  $("song-stop").onclick = () => {
    turn++;                               // an answer Python is still working on is no longer wanted
    document.dispatchEvent(new Event("studio-audio-stop"));
    setCurrentItem(songSections, null);
    resetNow();
    $("song-status").textContent = words.studio_stopped;
  };
  // 🎹 Keys & 👂 Cochlea: play the note immediately with Web Audio API, feed the 16-band ERB cochlear analyzer, and when
  // ✍️ 入力 is checked, stamp its pitch (or degree / rest) at the end of the track last touched; ⌫ takes that track's last token off.
  const COCHLEA_BANDS = """ + json.dumps(cochlea_bands()) + r""";   // 👂 SSIS's bands, the ones 🐍 answers with
  let keyCtx = null, cochleaAnalyser = null, cochleaBins = null, cochleaTimer = 0, cochleaHoldUntil = 0, micStream = null, micSource = null;
  let keyTone = null, toneAnalyser = null, toneBins = null, activeAnalyser = null, activeSampleRate = 48000;
  const toneSynths = new Map();
  const releaseTrackSynth = trackId => {
    const key = "track:" + trackId;
    toneSynths.get(key)?.synth.dispose?.();
    toneSynths.delete(key);
  };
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
        ? word("song_peak", {channel: peakIdx + 1, hz: Math.round(COCHLEA_BANDS[peakIdx].hz), share: Math.round(peakVal * 100)})
        : words.song_silent;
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
  let filterNode = null, sampledBuffer = null, sampledBaseMidi = 60;
  let micRequest = null, sampleRequest = null, stopSample = null;
  // 🎙 The recording's own note: SSIS's pitch of it; a take too quiet to hold one is played from C4.
  const baseMidiOf = async buffer => {
    const data = buffer.getChannelData(0);
    if (Math.sqrt(data.reduce((sum, value) => sum + value * value, 0) / data.length) < 0.01) return 60;
    const hz = await invokePython("ssislib.signal", "fundamental_frequency", {
      args: [[Array.from(data, value => Math.round(value * 1e4) / 1e4)]], kwargs: {rate: buffer.sampleRate, frames: 8192}});
    return hz ? (await python("ssislib.signal", "pitch", hz)).midi : 60;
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
  let stopOutputTest = () => {};
  const stopSampleRec = () => {
    sampleRequest = null;
    stopSample?.();
    stopSample = null;
  };
  const stopMic = () => {
    micRequest = null;
    micSource?.disconnect();
    micSource = null;
    micStream?.getTracks().forEach(t => t.stop());
    micStream = null;
    if (cochleaTimer && !micStream) { clearInterval(cochleaTimer); cochleaTimer = 0; }
    const btn = $("song-cochlea-mic");
    if (btn) { btn.textContent = words.song_mic; btn.setAttribute("aria-pressed", "false"); }
  };
  const stopAllAudio = () => { stopMic(); stopSampleRec(); stopOutputTest(); };
  document.addEventListener("studio-audio-stop", stopAllAudio);
  window.addEventListener("pagehide", stopAllAudio);
  const startMic = async () => {
    if (micRequest) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      $("song-cochlea-status").textContent = words.song_no_mic;
      return;
    }
    const request = micRequest = {};
    try {
      const ctx = ensureAudio();
      if (!ctx) { micRequest = null; return; }
      const stream = await navigator.mediaDevices.getUserMedia({audio: true});
      if (micRequest !== request || !home.isConnected) {
        stream.getTracks().forEach(t => t.stop());
        if (micRequest === request) micRequest = null;
        return;
      }
      micStream = stream;
      micSource = ctx.createMediaStreamSource(micStream);
      micSource.connect(cochleaAnalyser);
      activeAnalyser = cochleaAnalyser;
      activeSampleRate = ctx.sampleRate;
      const btn = $("song-cochlea-mic");
      if (btn) { btn.textContent = words.song_mic_stop; btn.setAttribute("aria-pressed", "true"); }
      startCochleaLoop(1e9);
    } catch (error) {
      if (micRequest !== request) return;
      stopMic();
      $("song-cochlea-status").textContent = words.song_mic_failed + (error?.message ?? error);
    }
  };
  if ($("song-cochlea-mic")) $("song-cochlea-mic").onclick = () => (micRequest ? stopMic() : startMic());
  if ($("song-cochlea-python")) $("song-cochlea-python").onclick = async () => {
    const status = $("song-cochlea-status");
    try {
      status.textContent = words.song_cochlea_busy;
      const rate = 8000, hz = 440 * 2 ** (Number($("song-octave").value) - 4);
      const samples = [Array.from({length: 1200}, (_, i) => 0.5 * Math.sin(2 * Math.PI * hz * i / rate))];
      const resp = await invokePython("ssislib.signal", "cochlear_response", {
        args: [samples], kwargs: {rate, channels: 16, low_hz: 100, high_hz: 3800},
      });
      drawCochlea(resp.channels.map(ch => ch.firing), false);
      const peak = resp.channels[resp.peak_channel ?? 0];
      status.textContent = word("song_cochlea_peak", {octave: $("song-octave").value, hz: Math.round(hz), channel: peak.channel + 1,
                                                center: Math.round(peak.center_hz), q: peak.q.toFixed(1), share: Math.round(peak.firing * 100)});
    } catch (error) { status.textContent = say(error, words.song_cannot_analyse); }
  };
  if ($("song-sample-rec")) $("song-sample-rec").onclick = async () => {
    const btn = $("song-sample-rec"), status = $("song-sample-status");
    if (sampleRequest) {
      if (sampleRequest.rec?.state === "recording") sampleRequest.rec.stop();
      else if (!sampleRequest.rec) sampleRequest = null;
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      status.textContent = words.song_no_sampler;
      return;
    }
    const request = sampleRequest = {};
    try {
      const ctx = ensureAudio();
      if (!ctx) { sampleRequest = null; return; }
      const stream = await navigator.mediaDevices.getUserMedia({audio: true});
      if (sampleRequest !== request || !home.isConnected) {
        stream.getTracks().forEach(t => t.stop());
        if (sampleRequest === request) sampleRequest = null;
        return;
      }
      let timer;
      const release = () => {
        clearTimeout(timer);
        stream.getTracks().forEach(t => t.stop());
        btn.textContent = words.song_record;
        btn.setAttribute("aria-pressed", "false");
      };
      stopSample = () => {
        const rec = request.rec;
        if (rec && rec.state !== "inactive") { try { rec.stop(); } catch {} }
        release();
      };
      const chunks = [];
      const rec = request.rec = new MediaRecorder(stream);
      rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      rec.onerror = event => {
        if (sampleRequest !== request) return;
        release();
        stopSample = null;
        sampleRequest = null;
        status.textContent = words.song_cannot_record + (event?.error?.message ?? event?.message ?? "");
      };
      rec.onstop = async () => {
        if (sampleRequest !== request) return;
        release();
        stopSample = null;
        try {
          if (!chunks.length) throw new Error("empty recording");
          const blob = new Blob(chunks, rec.mimeType ? {type: rec.mimeType} : undefined);
          const buf = await ctx.decodeAudioData(await blob.arrayBuffer());
          if (sampleRequest !== request) return;
          status.textContent = words.song_finding_note;
          let base = 60, trouble = "";                                   // 🐍 no Python: the take still plays, from C4
          try { base = await baseMidiOf(buf); } catch (error) { trouble = " " + say(error, words.song_cannot_analyse); }
          if (sampleRequest !== request) return;
          [sampledBuffer, sampledBaseMidi] = [buf, base];
          const name = noteOfMidi(sampledBaseMidi);
          if ($("song-sample-use")) { $("song-sample-use").disabled = false; $("song-sample-use").checked = true; }
          if ($("song-sample-track")) $("song-sample-track").disabled = false;
          status.textContent = word("song_recorded", {seconds: buf.duration.toFixed(2), name}) + trouble;
        } catch (error) {
          if (sampleRequest === request) status.textContent = words.song_cannot_convert + (error?.message ?? error);
        } finally {
          if (sampleRequest === request) sampleRequest = null;
        }
      };
      rec.start();
      btn.textContent = words.song_record_stop;
      btn.setAttribute("aria-pressed", "true");
      status.textContent = words.song_recording;
      timer = setTimeout(() => { if (rec.state === "recording") rec.stop(); }, 2000);
    } catch (error) {
      if (sampleRequest !== request) return;
      sampleRequest = null;
      stopSample?.();
      stopSample = null;
      status.textContent = words.song_cannot_record + (error?.message ?? error);
    }
  };
  const playWaveKey = (midi, wave, useTrackSample = true) => {
    const ctx = ensureAudio();
    if (!ctx) return;
    const now = ctx.currentTime, gain = ctx.createGain();
    gain.connect(filterNode || ctx.destination);
    const cleanup = node => () => {
      node.onended = null;
      try { node.disconnect(); } catch {}
      try { gain.disconnect(); } catch {}
    };
    if (useTrackSample && $("song-sample-use")?.checked && sampledBuffer) {
      const src = ctx.createBufferSource();
      src.buffer = sampledBuffer;
      src.playbackRate.setValueAtTime(2 ** ((midi - sampledBaseMidi) / 12), now);
      gain.gain.setValueAtTime(0.9, now);
      gain.gain.exponentialRampToValueAtTime(0.01, now + Math.min(1.2, sampledBuffer.duration));
      src.connect(gain);
      src.onended = cleanup(src);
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
      osc.onended = cleanup(osc);
      osc.start(now);
      osc.stop(now + 0.36);
    }
    activeAnalyser = cochleaAnalyser;
    activeSampleRate = ctx.sampleRate;
    if ($("song-cochlea-canvas")?.closest("details")?.open) startCochleaLoop(450);
  };
  const playKey = async (note, octave, transpose = 0, voice = "triangle", useTrackSample = true, trackId = current?.dataset.trackId) => {
    const semi = FLAT_NAMES.indexOf(note);
    if (semi < 0) return;
    const midi = Math.max(0, Math.min(127, 12 * (octave + 1) + semi + (Number.isFinite(transpose) ? Math.trunc(transpose) : 0)));
    const held = useTrackSample ? sampleForTrack(trackId) : null;
    if (held) { try{await playPadSample(midi,held,0,0.35,()=>sampleForTrack(trackId)===held)}catch(error){$("song-pad-status").textContent=error?.message===words.song_vocal_decode_budget?words.song_vocal_decode_budget:words.song_vocal_invalid}return; }
    if (useTrackSample && $("song-sample-use")?.checked && sampledBuffer) { playWaveKey(midi, "triangle", useTrackSample); return; }
    if (WAVE_VOICES.has(voice) || !voice) { playWaveKey(midi, voice || "triangle", useTrackSample); return; }
    try {
      keyTone ??= await import("../vendor/tone-studio.min.js");
      await keyTone.start();
      // Different selected tracks can use the same monophonic preset. Keep
      // separate instances so one track cannot steal the other track's note.
      const trackKey = useTrackSample && trackId != null;
      if (trackKey && !trackBoxes().some(box => box.dataset.trackId === trackId)) return;
      const synthKey = trackKey ? "track:" + trackId : "voice:" + voice;
      let entry = toneSynths.get(synthKey);
      if (entry && entry.voice !== voice) {
        entry.synth.dispose?.();
        toneSynths.delete(synthKey);
        entry = undefined;
      }
      let synth = entry?.synth;
      if (!synth) {
        const preset = Object.hasOwn(keyTone.voices ?? {}, voice) ? keyTone.voices[voice] : null;
        const Make = preset && keyTone[preset.instrument];
        if (typeof Make !== "function") { playWaveKey(midi, "triangle", useTrackSample); return; }
        synth = new Make({...preset.options, volume: -18}).toDestination();
        if (!toneAnalyser) {
          const raw = keyTone.getContext().rawContext;
          toneAnalyser = raw.createAnalyser();
          toneAnalyser.fftSize = 2048;
          toneAnalyser.smoothingTimeConstant = 0.65;
          toneBins = new Float32Array(toneAnalyser.frequencyBinCount);
        }
        synth.connect(toneAnalyser);
        toneSynths.set(synthKey, {voice, synth});
      }
      if (keyTone.loaded) await keyTone.loaded();
      if (toneSynths.get(synthKey)?.synth !== synth) return;
      const noteName = noteOfMidi(midi).replace("♭", "b");
      activeAnalyser = toneAnalyser;
      activeSampleRate = keyTone.getContext().rawContext.sampleRate;
      synth.triggerAttackRelease(noteName, 0.35);
      if ($("song-cochlea-canvas")?.closest("details")?.open) startCochleaLoop(550);
    } catch { playWaveKey(midi, "triangle", useTrackSample); }
  };
  const selectedPad = () => soundPads.find(pad => String(pad.index) === $("song-pad")?.value) ?? null;
  const selectedChannel = () => trackBoxes().find(box => box.dataset.trackId === $("song-channel")?.value) ?? trackBoxes()[0];
  syncChannels();
  $("song-channel")?.addEventListener("change", () => {
    const box = selectedChannel();
    box?.scrollIntoView({block: "nearest"});
    if (box) touch(box);
    fillPadSelect(box?.dataset.trackPad ?? "");
  });
  $("song-pad-preview")?.addEventListener("click", async () => {
    const pad = selectedPad();
    if (!pad) return $("song-pad-status").textContent = words.song_pad_empty;
    const held = padSamples.get(pad.index);
    if (held) {try{await playPadSample(pad.midi,held,0,0.35,()=>padSamples.get(pad.index)===held)}catch(error){return $("song-pad-status").textContent=error?.message===words.song_vocal_decode_budget?words.song_vocal_decode_budget:words.song_vocal_invalid}}
    // A pad audition uses its own registered sample or its own voice, never the last focused track or live sampler.
    else playKey(FLAT_NAMES[pad.midi % 12], Math.floor(pad.midi / 12) - 1, 0, pad.voice, false);
    $("song-pad-status").textContent = padSamples.has(pad.index) ? `${pad.label} · ${held?.vocal?words.song_vocal_sample:words.song_pad_sample}` : pad.label;
  });
  $("song-vocal-import")?.addEventListener("change",async event=>{
    const input=event.target,file=input.files?.[0],pad=selectedPad();input.value="";
    if(!file||vocalBusy)return;
    if(!pad)return $("song-pad-status").textContent=words.song_pad_empty;
    if(!/\.wav$/i.test(file.name)||file.size>VOCAL_SOURCE_LIMIT)return $("song-pad-status").textContent=words.song_vocal_invalid;
    vocalBusy=true;input.disabled=true;syncVocalControls();
    $("song-pad-status").textContent=words.song_vocal_preparing;
    try{
      await padsRestored;
      const row=await packVocal(new Uint8Array(await file.arrayBuffer()),pad.midi,pad.index);
      await writePadSample(pad.index,row);padSamples.set(pad.index,row);fillPadSelect(String(pad.index));
      $("song-pad-status").textContent=word("song_vocal_saved",{pad:pad.label,bytes:row.storedBytes,source:row.sourceBytes});
    }catch(error){$("song-pad-status").textContent=error?.message===words.song_vocal_budget?words.song_vocal_budget:words.song_vocal_invalid}
    finally{vocalBusy=false;input.disabled=false;syncVocalControls()}
  });
  $("song-vocal-pitch")?.addEventListener("change",async event=>{
    const pad=selectedPad(),row=pad&&padSamples.get(pad.index);
    if(!row?.vocal||vocalBusy)return syncVocalControls();
    const next={...row,pitch:event.target.checked};vocalBusy=true;event.target.disabled=true;
    try{await writePadSample(pad.index,next);padSamples.set(pad.index,next)}
    catch{$("song-pad-status").textContent=words.song_vocal_invalid}
    finally{vocalBusy=false;syncVocalControls()}
  });
  $("song-pad-register")?.addEventListener("click", async () => {
    if(vocalBusy)return;
    const pad = selectedPad();
    if (!pad) return $("song-pad-status").textContent = words.song_pad_empty;
    if (!sampledBuffer) return $("song-pad-status").textContent = words.song_pad_need_sample;
    const sample = {buffer: sampledBuffer, baseMidi: sampledBaseMidi};
    padSamples.set(pad.index, sample);
    let persisted = true;
    try { await rememberPadSample(pad.index, sample); } catch { persisted = false; }
    fillPadSelect();
    $("song-pad").value = String(pad.index);
    $("song-pad-status").textContent = word("song_pad_registered", {pad: pad.label}) + (persisted ? "" : " ⚠️");
  });
  // 🎙 The recording as a track of its own: it goes on a free pad of a pitched voice (as "register" does) and a new track
  // plays that pad, so its degrees play the key's scale from the recording's own note. The recording stays in this browser.
  $("song-sample-track")?.addEventListener("click", async () => {
    if(vocalBusy)return;
    const status = $("song-pad-status");
    if (!sampledBuffer) return status.textContent = words.song_pad_need_sample;
    if (trackBoxes().length >= 16) return status.textContent = words.song_track_limit;
    const pad = soundPads.findLast(pad => pad.kind !== "drum" && pad.kind !== "sfx" && !padSamples.has(pad.index));
    if (!pad) return status.textContent = words.song_pad_empty;
    const sample = {buffer: sampledBuffer, baseMidi: sampledBaseMidi};
    padSamples.set(pad.index, sample);
    let persisted = true;
    try { await rememberPadSample(pad.index, sample); } catch { persisted = false; }
    const name = word("song_sample_name", {n: trackBoxes().length + 1});
    const box = addTrackBox({name, voice: pad.voice, pad: pad.index});
    touch(box);
    fillPadSelect();
    keepDraft();
    status.textContent = word("song_sample_added", {name, pad: pad.label}) + (persisted ? "" : " ⚠️");
  });
  $("song-pad-assign")?.addEventListener("click", () => {
    const pad = selectedPad(), box = selectedChannel();
    const voice = box?.querySelector("[data-track-voice]");
    if (!pad || !voice) return $("song-pad-status").textContent = words.song_pad_empty;
    voice.dataset.trackVoice = pad.voice;
    if ([...voice.options].some(option => option.value === pad.voice)) voice.value = pad.voice;
    box.dataset.trackPad = String(pad.index);
    voice.dispatchEvent(new Event("change", {bubbles: true}));
    keepDraft();
    const channel = box.querySelector("[data-track-name]")?.value?.trim() || box.dataset.songTrack;
    $("song-pad-status").textContent = word("song_pad_assigned", {channel, pad: pad.label});
  });
  editor.querySelector("[data-song-tracks]")?.addEventListener("change", ({target}) => {
    if (!target.matches("[data-track-voice]")) return;
    const box = target.closest("[data-song-track]");
    if (box?.dataset.trackPad !== undefined && soundPads[Number(box.dataset.trackPad)]?.voice !== target.value)
      delete box.dataset.trackPad;
  });
  const xyPad = $("song-xy-pad");
  if (xyPad) {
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
      const step = Math.min(13, Math.floor(nx * 14));
      const box = current;
      const transpose = 12 * octaveOf(box);
      const voice = box?.querySelector("[data-track-voice]")?.value || "triangle";
      const semi = NUMBER_ROW[$("song-key").value][0][step % 7];   // 🎼 from C, the ⌨️ row's scale: 12 and more is the next octave's note, in the sound and in what is shown
      const octave = Number($("song-octave").value) + Math.floor(step / 7) + Math.floor(semi / 12);
      const note = FLAT_NAMES[semi % 12];
      const yCut = 400 * (15 ** ny);
      if (filterNode && ctx) filterNode.frequency.setTargetAtTime(yCut, ctx.currentTime, 0.02);
      if (step !== lastStep) {
        lastStep = step;
        playKey(note, octave, transpose, voice);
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
    const meter = $("song-mic-meter");
    if (meter) { meter.textContent = ""; meter.hidden = true; }
    const btn = $("song-test-mic");
    if (btn) { btn.textContent = words.song_mic_level; btn.setAttribute("aria-pressed", "false"); }
  };
  document.addEventListener("studio-audio-stop", stopTestMic);
  window.addEventListener("pagehide", stopTestMic);
  const playOutputTest = (pan, sweep) => {
    stopOutputTest();
    const ctx = ensureAudio();
    if (!ctx) return;
    const now = ctx.currentTime, osc = ctx.createOscillator(), gain = ctx.createGain();
    let panner = null, released = false;
    const dur = sweep ? 1.5 : 0.45;
    const release = () => {
      if (released) return;
      released = true;
      osc.onended = null;
      try { osc.stop(); } catch {}
      try { osc.disconnect(); } catch {}
      try { gain.disconnect(); } catch {}
      try { panner?.disconnect(); } catch {}
      if (stopOutputTest === release) stopOutputTest = () => {};
    };
    stopOutputTest = release;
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
      panner = ctx.createStereoPanner();
      panner.pan.setValueAtTime(pan, now);
      gain.connect(panner);
      panner.connect(ctx.destination);
    } else {
      gain.connect(ctx.destination);
    }
    if (cochleaAnalyser) gain.connect(cochleaAnalyser);
    activeAnalyser = cochleaAnalyser;
    activeSampleRate = ctx.sampleRate;
    osc.onended = release;
    osc.start(now);
    osc.stop(now + dur + 0.02);
    if ($("song-cochlea-canvas")?.closest("details")?.open) startCochleaLoop((dur + 0.1) * 1000);
    $("song-soundtest-status").textContent = sweep
      ? words.song_sweeping
      : word("song_tone_playing", {side: pan < 0 ? words.song_left : words.song_right});
  };
  if ($("song-test-left")) $("song-test-left").onclick = () => playOutputTest(-1, false);
  if ($("song-test-right")) $("song-test-right").onclick = () => playOutputTest(1, false);
  if ($("song-test-sweep")) $("song-test-sweep").onclick = () => playOutputTest(0, true);
  if ($("song-test-mic")) $("song-test-mic").onclick = async () => {
    const btn = $("song-test-mic"), status = $("song-soundtest-status"), meter = $("song-mic-meter");
    if (micLevelTimer) { stopTestMic(); stopMic(); status.textContent = words.song_mic_test_stopped; return; }
    if (!micStream) await startMic();
    if (!micStream || !cochleaAnalyser) return;
    btn.textContent = words.song_level_stop;
    btn.setAttribute("aria-pressed", "true");
    status.textContent = words.song_mic_level;
    if (meter) meter.hidden = false;
    let clipped = false;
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
      const clipping = peak >= 0.98;
      if (clipping && !clipped) status.textContent = "⚠️ CLIP!";
      clipped = clipping;
      const target = meter || status;
      target.textContent = `🎙 RMS ${rmsDb} dBFS / Peak ${peakDb} dBFS${clipping ? " ⚠️ CLIP!" : ""}`;
    }, 100);
  };
  // ⌨️ The number row is the song key's scale (Python's number_row: SSIS reads the degrees): 1–7 its degrees, 1 the key's own
  // note, 8 9 the first two an octave up, 0 a rest; ⇧ makes a degree ♭. ⇧ ← → moves the key round the circle of fifths, ⇧ ↑ ↓
  // the octave. Ctrl / ⌘ / Alt are left to the browser (tabs, back and forward), so nothing here takes them.
  const NUMBER_ROW = """ + json.dumps(number_row(), ensure_ascii=False) + r""";
  // 🎼 What a track keeps is a degree of the key and an octave, never a note name: a key's twelve semitones as degrees
  // (Python's degree_names, from SSIS); octave 4 is where SSIS puts the degree (middle C, C4, upward).
  const DEGREES = """ + json.dumps(degree_names(), ensure_ascii=False) + r""";
  // 🎚 Transposing moves the key: each key's neighbours a semitone [down, up] (Python's semitone_keys, from SSIS).
  const KEY_STEPS = """ + json.dumps(semitone_keys(), ensure_ascii=False) + r""";
  const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII"];
  const keyOf = box => kitOf(voiceOf(box)) ? "C" : $("song-key").value;       // 💿 one recording reads its degrees in C
  // 🎹 A MIDI number as the row a track keeps: a degree of the key and its octave; on a kit, which of its sounds (or null).
  const rowOf = (midi, box) => {
    const kit = kitOf(voiceOf(box));
    if (kit?.length) return kit.includes(midi) && DRUMS[midi] ? {sound: DRUMS[midi]} : null;
    const above = midi - 60 - NUMBER_ROW[keyOf(box)][0][0];
    const degree = DEGREES[keyOf(box)][((above % 12) + 12) % 12];
    return {degree, octave: 4 + Math.floor(above / 12) + (degree === "♭I" ? 1 : 0)};   // a minor key's raised seventh: ♭ of the I above
  };
  // 👀 What a row sounds in this key, shown as its chip's title and never kept: a note name, a chord name, a kit's sound.
  const heard = (note, box) => {
    const voice = voiceOf(box), key = keyOf(box), scale = NUMBER_ROW[key]?.[0];
    if ("sound" in note) return note.sound === null ? words.song_rest : `${words.song_kit} ${note.sound}: ${kitNames(voice)[(kitOf(voice) ?? []).findIndex(midi => DRUMS[midi] === note.sound)] ?? "?"}`;
    if (note.degree == null) return words.song_rest;
    const above = (mark, roman) => scale && ROMAN.includes(roman.toUpperCase())
      ? scale[ROMAN.indexOf(roman.toUpperCase())] - (mark ? 1 : 0) : null;
    const pitch = semitones => FLAT_NAMES[((semitones % 12) + 12) % 12];
    const match = /^(♭?)([IViv]+)(.*)$/u.exec(note.degree), at = match && above(match[1], match[2]);
    if (at == null) return note.degree;
    const moved = (note.octave ?? 4) - 4 + octaveOf(box), octave = 4 + Math.floor(at / 12) + moved;   // a chord says only how many octaves it was moved
    if (!box.querySelector("[data-track-chords]").checked) return pitch(at) + octave;
    const minor = match[2] === match[2].toLowerCase() && ["", "6", "7", "add9", "add11"].includes(match[3]);   // SSIS: a lower-case degree is minor where the ending leaves the third open
    const bass = /^(♭?)([IViv]+)$/u.exec(note.on ?? ""), under = bass && above(bass[1], bass[2]);
    return pitch(at) + (minor ? "m" : "") + match[3] + (under == null ? "" : "/" + pitch(under)) + (moved ? ` (${moved > 0 ? "+" : "−"}${Math.abs(moved)})` : "");
  };
  // 🎼 A track's notes as chips, drawn from its rows: the degree (a kit: 🥁 and which sound; a rest: ⏸), its octave as a
  // small number when it is not 4, and the note value as its mark. A chip chosen (aria-pressed) is the one ⌫ takes.
  // 🏷 A chip's words are song_toon's row_label, said here so a chip is drawn before Python is there (a test holds the two together).
  const MARKS = """ + json.dumps({str(row["value"]): row["mark"] for row in DATA["notes"]}, ensure_ascii=False) + r""";
  const labelOf = note => {
    const name = "sound" in note ? note.sound : note.degree;
    const small = note.octave == null || note.octave === 4 ? "" : String(note.octave).replace("-", "₋").replace(/\d/g, digit => "₀₁₂₃₄₅₆₇₈₉"[digit]);
    return (name == null ? "⏸" : ("sound" in note ? "🥁" : "") + name + small + (note.on ? " on " + note.on : ""))
      + (MARKS[note.note_value] ?? "") + "·".repeat(note.dots ?? 0);
  };
  const drawNotes = box => {
    const state = scoreOf(box), part = state.parts[state.at = Math.min(state.at, state.parts.length - 1)];
    const select = box.querySelector("[data-track-part]");
    select.replaceChildren(...state.parts.map((each, index) => new Option(each.name || "—", String(index))));
    select.value = String(state.at);
    select.hidden = state.parts.length < 2;
    box.querySelector("[data-part-name]").value = part.name;
    box.querySelector("[data-track-octave]").disabled = Boolean(kitOf(voiceOf(box))?.length);   // 🥁 a kit has no octaves
    if (state.picked !== null && state.picked >= part.notes.length) state.picked = null;
    box.querySelector("[data-track-notes]").replaceChildren(...part.notes.map((note, index) => {
      const chip = Object.assign(document.createElement("button"), {type: "button", className: "listen-note", title: heard(note, box)});
      chip.dataset.noteIndex = index;
      chip.setAttribute("aria-pressed", String(state.picked === index));
      chip.append(labelOf(note));
      return chip;
    }));
  };
  const drawAll = () => trackBoxes().forEach(drawNotes);
  onVoices = drawAll;
  const edited = box => { drawNotes(box); keepDraft(); };
  // ✍️ Input appends to the selected tracks' own current parts. Destructive
  // erase remains scoped to the focused track and its own selected chip.
  const add = (row, box) => {
    const state = scoreOf(box), notes = state.parts[state.at].notes;
    if (notes.length >= 256) return $("song-status").textContent = words.song_notes_full;
    notes.push({...row, note_value: Number($("song-unit").selectedOptions[0].dataset.value)});
    state.picked = null;
    drawNotes(box);
  };
  const erase = () => {
    const state = scoreOf(current), notes = state.parts[state.at].notes;
    notes.splice(state.picked ?? notes.length - 1, 1);
    state.picked = null;
    edited(current);
  };
  const rest = box => add(kitOf(voiceOf(box))?.length ? {sound: null} : {degree: null, octave: null}, box);
  // 🎹 A chord track takes the chosen ending and its own bass field.
  const chord = (degree, box) => !box.querySelector("[data-track-chords]").checked ? {degree}
    : {degree: degree + $("song-ending").value, ...($("song-on").value ? {on: $("song-on").value} : {})};
  const canStamp = boxes => {
    if (boxes.some(box => { const state = scoreOf(box); return state.parts[state.at].notes.length >= 256; })) {
      $("song-status").textContent = words.song_notes_full;
      return false;
    }
    return true;
  };
  const enter = (midi, box, stamp) => {
    const row = rowOf(midi, box);
    if (row === null) { $("song-status").textContent = words.song_kit_none; return null; }
    playKey(FLAT_NAMES[midi % 12], Math.floor(midi / 12) - 1, 12 * octaveOf(box),
      voiceOf(box) || "triangle", true, box.dataset.trackId);
    if (stamp) add("degree" in row ? {...row, ...chord(row.degree, box)} : row, box);
    return row;
  };
  const press = key => {
    const octave = Number($("song-octave").value), token = key.dataset.token;
    if (!key.dataset.note && !token) return erase();
    const boxes = inputTracks(), recording = !key.dataset.note || $("song-key-stamp").checked;
    const stamp = recording && canStamp(boxes);
    if (!key.dataset.note && !stamp) return;
    for (const box of boxes) {
      const kit = kitOf(voiceOf(box));
      if (key.dataset.note) enter(12 * (octave + 1) + FLAT_NAMES.indexOf(key.dataset.note), box, stamp);
      else if (token === "null") rest(box);
      else if (kit?.length) {
        const sound = DRUMS[kit[ROMAN.indexOf(token.toUpperCase())]];
        if (sound !== undefined) add({sound}, box);
        else $("song-status").textContent = words.song_kit_none;
      } else add({...(box.querySelector("[data-track-chords]").checked ? chord(token, box) : {degree: token.toUpperCase()}), octave}, box);
    }
    if (stamp) keepDraft();
  };
  $("song-keys").addEventListener("click", ({target}) => {
    const key = target.closest("button");
    if (key) press(key);
  });
  // 🗂️ The keypad is folded away until notes are being entered: ✍️ 入力 opens it (and folds it again), as its summary does.
  $("song-key-stamp").addEventListener("change", ({target}) => { $("song-keys-fold").open = target.checked; });
  // 🎼 A track's chips and parts: a chip tapped is chosen (again: let go); a part is shown, named, added, taken away.
  const partName = box => {                                    // a name the song's order uses and this track has not, else the next number
    const used = new Set(scoreOf(box).parts.map(part => part.name));
    const free = $("song-order").value.split(/[\s()*0-9]+/).find(name => name && !used.has(name));
    for (let n = used.size + 1; ; n++) if (free || !used.has("P" + n)) return free ?? "P" + n;
  };
  editor.querySelector("[data-song-tracks]").addEventListener("click", ({target}) => {
    const box = target.closest("[data-song-track]"), chip = target.closest("[data-note-index]");
    if (!box) return;
    const state = scoreOf(box);
    if (chip) {
      state.picked = state.picked === Number(chip.dataset.noteIndex) ? null : Number(chip.dataset.noteIndex);
      drawNotes(box);
    } else if (target.closest("[data-part-add]")) {
      if (!state.parts[state.at].name) state.parts[state.at].name = partName(box);   // the notes so far become the first part
      state.at = state.parts.push({name: partName(box), notes: []}) - 1;
      state.picked = null;
      edited(box);
    } else if (target.closest("[data-part-remove]")) {
      state.parts.splice(state.at, 1);
      if (!state.parts.length) state.parts.push({name: "", notes: []});
      state.at = Math.max(0, state.at - 1);
      state.picked = null;
      edited(box);
    }
  });
  editor.querySelector("[data-song-tracks]").addEventListener("change", ({target}) => {
    const box = target.closest("[data-song-track]"), state = box && scoreOf(box);
    if (target.matches("[data-track-part]")) {
      state.at = Number(target.value);
      state.picked = null;
      drawNotes(box);
    } else if (target.matches("[data-part-name]")) {
      const name = target.value.replace(/[\s=()]+/g, "");
      if ((!name && state.parts.length > 1) || state.parts.some((part, index) => index !== state.at && part.name === name))
        $("song-status").textContent = words.song_part_taken;
      else state.parts[state.at].name = name;
      edited(box);
    } else if (target.matches("[data-track-voice]")) {
      // 🥁 a kit keeps which sound, a pitched voice a degree: on a change between them the rows are read the other way
      // (degree n ↔ the n-th sound); what has no counterpart is left out, and said
      const kit = kitOf(target.value), order = Object.values(DRUMS), sounds = (kit ?? []).map(midi => DRUMS[midi]);
      let lost = 0;
      for (const part of state.parts) part.notes = part.notes.flatMap(note => {
        const {note_value, dots = 0} = note, counted = "sound" in note;
        if (Boolean(kit?.length) === counted) return !counted || note.sound === null || sounds.includes(note.sound) ? [note] : (lost++, []);
        const nth = order.indexOf(note.sound);
        if (counted) return [note.sound === null ? {degree: null, octave: null, note_value, dots}
          : {degree: ROMAN[nth % 7], octave: 4 + Math.floor(nth / 7), note_value, dots}];
        const sound = note.degree === null ? null : ROMAN.includes(note.degree) ? sounds[ROMAN.indexOf(note.degree) + 7 * (note.octave - 4)] : undefined;
        return sound === undefined ? (lost++, []) : [{sound, note_value, dots}];
      });
      if (lost) $("song-status").textContent = word("song_notes_lost", {count: lost});
      edited(box);
    }
  });
  // 🎚 A semitone down or up: the key's neighbour of the same kind (C → D♭). The rows stay; what they sound follows the key.
  for (const [id, way] of [["song-key-down", 0], ["song-key-up", 1]]) $(id).addEventListener("click", () => {
    const select = $("song-key"), next = KEY_STEPS[select.value]?.[way];
    if (!next) return;
    select.value = next;
    for (const type of ["input", "change"]) select.dispatchEvent(new Event(type, {bubbles: true}));
    $("song-status").textContent = word("song_key_now", {key: next});
  });
  // ⌨️ A digit of the number row as a MIDI number: the key's scale from the chosen octave (⇧ a semitone lower); on a kit,
  // the kit's sounds in order, whatever the key and the octave.
  const digitOf = (code, flat, box) => {
    const digit = /^(?:Digit|Numpad)([0-9])$/.exec(code)?.[1];
    if (!digit) return undefined;
    if (digit === "0") return {token: "null"};
    const kit = kitOf(voiceOf(box));
    const above = NUMBER_ROW[keyOf(box)]?.[flat ? 1 : 0][digit - 1];
    const midi = kit?.length ? (flat ? undefined : kit[digit - 1]) : above === undefined ? undefined : (Number($("song-octave").value) + 1) * 12 + above;
    return midi === undefined ? undefined : {midi, label: (flat ? "♭" : "") + digit,
      sound: kit?.length ? kitNames(voiceOf(box))[digit - 1] : noteOfMidi(midi)};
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
  const markHeld = (code, buttons) => {
    const distinct = new Set(buttons);
    for (const btn of distinct) btn.classList.add("is-active");
    held.set(code, distinct);
  };
  const releaseHeld = code => {
    const buttons = held.get(code);
    held.delete(code);
    for (const btn of buttons ?? [])
      if (![...held.values()].some(other => other.has(btn))) btn.classList.remove("is-active");
  };
  window.addEventListener("blur", () => { for (const code of [...held.keys()]) releaseHeld(code); });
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
    if (bindMode) $("song-keys-fold").open = true;             // 🎹 the key to bind is chosen on the keypad
    $("song-pc-bind").setAttribute("aria-pressed", String(bindMode));
    $("song-status").textContent = bindMode
      ? words.song_bind_start
      : words.song_bind_end;
  };
  $("song-keys")?.addEventListener("click", event => {
    if (!bindMode) return;
    const {target} = event;
    const btn = target.closest("button[data-note]");
    if (!btn) return;
    event.stopImmediatePropagation();
    bindingNote = btn.dataset.note;
    $("song-status").textContent = word("song_bind_ask", {note: bindingNote});
  }, true);
  document.addEventListener("keydown", event => {
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
    if (!editor.isConnected || editor.closest("[data-ui-view]")?.hidden) return;   // ♻️ out of the page while another view shows
    if (bindMode && bindingNote) {
      event.preventDefault();
      if (event.code === "Escape") { bindingNote = null; $("song-status").textContent = words.song_bind_cancel; return; }
      // Several physical keys can address the same virtual key. Rebinding
      // one physical key only changes that key.
      keyMap[event.code] = bindingNote;
      try { localStorage.setItem(KEY_MAP_STORAGE, JSON.stringify(keyMap)); } catch {}
      if ($("song-pc-keys")) $("song-pc-keys").checked = true;
      $("song-status").textContent = word("song_bound", {code: event.code, note: bindingNote});
      bindingNote = null;
      return;
    }
    if (!$("song-pc-keys")?.checked) return;
    const tag = event.target?.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || event.target?.isContentEditable) return;
    const mapped = keyMap[event.code];          // 🎛 a key bound by hand comes first
    if (FLAT_NAMES.includes(mapped)) {
      const btn = $("song-keys")?.querySelector(`[data-note="${mapped}"]`);
      if (!btn) return;
      event.preventDefault();
      markHeld(event.code, [btn]);
      press(btn);
      return;
    }
    const arrow = event.shiftKey && {ArrowLeft: [$("song-key"), -1, true], ArrowRight: [$("song-key"), 1, true],
      ArrowDown: [$("song-octave"), -1, false], ArrowUp: [$("song-octave"), 1, false]}[event.code];
    if (arrow) {
      event.preventDefault();
      if (step(...arrow)) $("song-status").textContent = arrow[2] ? word("song_key_now", {key: $("song-key").value}) : word("song_octave_now", {octave: $("song-octave").value});
      return;
    }
    if (event.code === "Backspace" || event.code === "Delete") { event.preventDefault(); erase(); return; }   // ⌫ the chosen chip, else the last
    const deliveries = inputTracks().map(box => ({box, digit: digitOf(event.code, event.shiftKey, box)}))
      .filter(({digit}) => digit !== undefined);
    if (!deliveries.length) return;
    event.preventDefault();
    const buttons = deliveries.map(({digit}) => $("song-keys")?.querySelector(
      digit.token ? `[data-token="${digit.token}"]` : `[data-note="${FLAT_NAMES[digit.midi % 12]}"]`)).filter(Boolean);
    markHeld(event.code, buttons);
    const first = deliveries[0].digit;
    if (first.token) {
      if (!canStamp(deliveries.map(({box}) => box))) return;
      for (const {box} of deliveries) rest(box);
      keepDraft();
      $("song-status").textContent = "⏸ 0 → null";
      return;
    }
    const recording = $("song-key-stamp").checked, stamp = recording && canStamp(deliveries.map(({box}) => box));
    let label = "";
    for (const {box, digit} of deliveries) {
      const row = enter(digit.midi, box, stamp);
      if (row !== null && !label) label = `🎵 ${digit.label} → ${"sound" in row ? "🥁" + row.sound : row.degree + (row.octave === 4 ? "" : " " + row.octave)}（${digit.sound}）`;
    }
    if (stamp) keepDraft();
    if (label && (!recording || stamp)) $("song-status").textContent = label;
  });
  document.addEventListener("keyup", event => releaseHeld(event.code));
  // 💾 📂 The song as MusicXML (Ironmate): a part per track, its notes as the plan names them in this key (its octave beside
  // them as a transposition) and its text, in degrees, kept beside them. A file opens through song_toon's degrees.
  $("song-save").onclick = async () => {
    $("song-stop").click();
    if (!fields()) return;
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      const written = await song(false);
      const parts = tracks().map(({id, name, voice, octave_shift, chords, loop}) => {   // its rows travel as TOON beside the notes
        const {notes = [], text = ""} = written.find(row => row.id === id) ?? {};
        return {name, voice, chords, loop, transpose: 12 * octave_shift, notes, text};
      });
      const text = await python("ironlib.music_xml", "write_score", {key: $("song-key").value, bpm: Number($("song-bpm").value),
        order: $("song-order").value, lyrics: $("song-lyrics").value, tracks: parts});
      if (mine !== turn) return;
      downloadText("song.musicxml", text, "application/vnd.recordare.musicxml+xml;charset=utf-8");
      report("💾 song.musicxml");
    } catch (error) { if (mine === turn) report(say(error, words.song_cannot_save)); }
  };
  $("song-open").onchange = async ({target}) => {
    const [file] = target.files;
    target.value = "";                    // the same file can be opened again
    if (!file) return;
    $("song-stop").click();
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      const read = await python("ironlib.music_xml", "read_score", await file.text());
      await voicesLoaded;
      const score = await python("song_toon", "degrees", read, kits());   // its rows if the file keeps them, else its notes, as degrees
      if (mine !== turn) return;
      applyScore(score, {looks: false});
      keepDraft();
      report(word("song_opened", {name: file.name, shown: score.tracks.length, count: score.tracks.length}));
    } catch (error) { if (mine === turn) report(say(error, words.song_cannot_open)); }
  };
  $("song-save-toon").onclick = async () => {
    $("song-stop").click();
    if (!fields()) return;
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      const text = await python("song_toon", "write_document", scoreDocument(true), kits());
      if (mine !== turn) return;
      downloadText("song.toon", text, "text/plain;charset=utf-8");
      report(words.song_saved_toon);
    } catch (error) { if (mine === turn) report(say(error, words.song_cannot_save)); }
  };
  $("song-open-toon").onchange = async ({target}) => {
    const [file] = target.files;
    target.value = "";
    if (!file) return;
    $("song-stop").click();
    const report = text => { $("song-status").textContent = text; }, mine = turn;
    try {
      report("⏳ 🐍");
      await voicesLoaded;
      const score = await python("song_toon", "read_document", await file.text(), kits());
      if (mine !== turn) return;
      applyScore(score);
      keepDraft();
      await padsRestored;
      // 🎙 a recording stays in the browser that made it: elsewhere its track plays the pad's own voice, and says so
      const lost = score.tracks.filter(track => track.pad != null && !padSamples.has(track.pad));
      report(word("song_opened_toon", {name: file.name, count: score.tracks.length})
        + lost.map(track => " " + word("song_sample_missing", {name: track.name, voice: track.voice})).join(""));
    } catch (error) { if (mine === turn) report(say(error, words.song_cannot_open)); }
  };
  trackBoxes().forEach((box, index) => setScore(box, SONG.tracks[index]));   // 🎚 the manuscript's song, as rows
  // 📥 A draft from before 2026-12-27 (text, a transposition, "value", a sharp) is read by song_toon's degrees, as a 📂 file is.
  const openOlder = async draft => {
    const report = text => { $("song-status").textContent = text; };
    editor.inert = true;
    report("⏳ 🐍");
    try {
      await voicesLoaded;
      const score = await python("song_toon", "degrees", draft, kits()).finally(() => { editor.inert = false; });
      if (!older) return;                  // 📂 a file opened meanwhile took its place
      applyScore(score);
      keepDraft();
      report("");
    } catch (error) {
      if (!older) return;
      older = Boolean(error.room);         // a song Python refuses is let go with the next edit, as a broken draft is
      report(older ? words.song_older_waits + " " + error.message : say(error, words.song_cannot_open));
    }
  };
  // 📝 Last visit's draft, if this browser kept one (a broken one is let go); then every edit keeps the song again.
  try {
    const kept = readDraft() ?? "null", draft = JSON.parse(kept);
    if (draft && Array.isArray(draft.tracks) && draft.tracks.length) {
      older = /"(text|transpose|value)":|"(degree|on|key)":"[^"]*[♯#]/.test(kept);
      if (older) openOlder(draft); else applyScore(draft, {draft: true});
    }
  } catch { /* Leave unreadable draft bytes in place until the user edits. */ }
  syncAllTrackChrome();
  appearancePanel?.refreshOptions();
  syncChannels();
  fillPadSelect();
  drawAll();
  for (const kind of ["input", "change"]) editor.addEventListener(kind, ({target}) => {
    if (target.closest("[data-song-tracks]") || ["song-key", "song-bpm", "song-order", "song-lyrics"].includes(target.id)) keepDraft();
    if (target.id === "song-key" || target.matches("[data-track-octave], [data-track-chords]")) drawAll();   // 👀 the chips' titles follow the key
  });
}
""").replace("PYODIDE", json.dumps(pyodide)).replace("SOURCES", json.dumps(list(sources))).replace("SONG_TRACK_COLORS", json.dumps(TRACK_COLORS)
       ).replace("SONG_DEFAULT", json.dumps(song(), ensure_ascii=False)
       ).replace("SONG_WORDS", json.dumps({name: text for name, text in WORDS.items() if name.startswith(("song_", "studio_"))}))


def publish(site):
    """Check the staged music view has the player it loads; ⏸ False when the composer is not mounted (no listen panel)."""
    shell = site / "tools/index.html"
    if 'data-music-editor data-ui-records>' not in (shell.read_text(encoding="utf-8") if shell.is_file() else ""):
        print("⏸ 🎵 the composer is not staged (no listen panel in this build)")
        return False
    required = (PLAYER, "tools/vendor/pswb/js/element-appearance.js", "tools/vendor/pswb/js/studio-audio.js", "tools/vendor/pswb/js/media-timeline.js", "tools/vendor/pswb/js/sfx.js",
                "tools/vendor/pswb/js/artifact-tabs.js", "tools/vendor/pswb/js/pager.js", "tools/listen/python.json",
                "tools/audio/python.json", "tools/python/cache.json", "tools/python/cli.json",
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
