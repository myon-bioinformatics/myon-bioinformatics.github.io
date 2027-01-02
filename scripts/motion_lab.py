"""🎬 動画・GIF工房: a rich-Markdown manuscript drawn into scenes, speech / SFX / picture tracks on one media timeline,
preview, optional WebM export, and PySaiyanWeBoo's GIF maker fed the same frames.

📝 The manuscript (Markdown＋TOON) is split at ``---`` by tools/rich_markdown.py ``motion``: each heading a caption, each
picture its figures draw (DRAgoWing's SVG charts, its gif-series / gif-chain GIFs) a frame. The page's own example is drawn at
build; anything typed is drawn in MAKIMONO's Pyodide room that 📝 Better than Word already ships (``rich-markdown/python.json``).

Reuses PySaiyanWeBoo's relative media timeline (integer microseconds) for display. Playback and
WebM capture use standard Web APIs in the panel module (``tools/motion/studio.mjs``). Sound controls
and 🔍 intermediate plan JSON sit together so a later rich-Markdown rewrite of the music studio can
share the same grouping.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = "docs/site.md#motion"
# 📝 What the panel and its module say is the manuscript's (its app: motion fence), read with the site's rich Markdown.
from scripts.cli_support import rich_markdown as _RM   # 📝 the site's rich Markdown, one per process (#622)
TITLE, WORDS, _ = _RM.app_words(_RM.read(MANUSCRIPT), "motion")
# 🎨 What both studios say (▶ ■, a track's look) is written once, on 🎵's page: its ``studio_`` words.
WORDS |= {name: text for name, text in _RM.app_words(_RM.read("docs/site.md#listen-compose"), "listen-compose")[1].items()
          if name.startswith("studio_")}


def examples(text):
    """📚 The page's ````markdown examples under ``## 📝 原稿の例``, each ``(name, manuscript)``: named by the ``### `` line above it,
    else by its first heading. The 📚 pull-down at the top of the panel offers them (the first is the 📝 原稿 it opens with);
    the section itself is not shown below the panel (``rich_markdown.around_app``)."""
    section = re.search(r"^## 📝 原稿の例\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    found = []
    for fence in re.finditer(r"^````markdown\n(.*?)\n````$", section[1] if section else "", re.S | re.M):
        named = re.findall(r"^### (.+)$", section[1][:fence.start()], re.M)
        heading = re.search(r"^# ([^|\n]+)", fence[1], re.M)
        found.append(((named or [heading[1] if heading else str(len(found) + 1)])[-1].strip(), fence[1]))
    return found


EXAMPLES = examples(_RM.read(MANUSCRIPT))
EXAMPLE = EXAMPLES[0][1] if EXAMPLES else ""   # 📶 none when the page is cut
from pswlib.element_appearance import TRACK_COLORS, explicit_appearance   # 🎨 PSWB's canonical track palette and size rules


def video_track_defaults(rows):
    """Resolve the manuscript's three built-in track defaults through the shared appearance provider."""
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("motion trackDefaults must name speech, sfx, gif")
    colors, sizes = {}, {}
    for expected, row in zip(("speech", "sfx", "gif"), rows, strict=True):
        if (not isinstance(row, dict) or set(row) != {"id", "palette", "size"} or row["id"] != expected
                or type(row["palette"]) is not int or not 0 <= row["palette"] < len(TRACK_COLORS)):
            raise ValueError("motion trackDefaults must name speech, sfx, gif with palette indices")
        colors[expected] = TRACK_COLORS[row["palette"]]
        if row["size"] is not None:
            sizes[expected] = explicit_appearance({"size": row["size"]})["size"]
    return colors, sizes


VIDEO_TRACK_COLORS, VIDEO_TRACK_SIZES = video_track_defaults(_RM.app_data(_RM.read(MANUSCRIPT), "motion").get("trackDefaults"))

PANEL = "tools/#motion"
PLAYER = "tools/motion/studio.mjs"

CSS = """
#video-lab{min-width:0;margin:auto}
[data-video-workspace]{align-items:start;gap:var(--ui-motion-gap)}[data-video-workspace]>*{min-width:0}
@media(min-width:901px){[data-ui-design-scope=motion][data-ui-design=editing] [data-video-workspace]{grid-template-columns:minmax(0,1fr) minmax(0,var(--ui-motion-tracks))}}
#video-lab *{box-sizing:border-box}
#video-stage{position:relative;width:min(100%,22.5rem);aspect-ratio:9/16;margin:0 auto 1rem;border:1px solid var(--ui-border);border-radius:8px;background:#111;overflow:hidden}
@media(max-width:600px){#video-stage{width:min(100%,22.5rem,23.625vh)}}
#video-stage img,#video-stage canvas{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#111}
#video-caption{position:absolute;left:0;right:0;bottom:0;margin:0;padding:8px 16px;color:#fff;text-align:center;font:600 1rem/1.35 var(--ui-font);text-shadow:0 1px 2px #000;background:linear-gradient(transparent,rgba(0,0,0,.65))}
#video-overlays{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;gap:8px;padding:8px;overflow:hidden;pointer-events:none}
#video-annotations{position:absolute;inset:0;pointer-events:none}
#video-annotations svg{display:block;width:100%;height:100%}
#video-lab [data-annotation-fields]{display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));align-items:end;gap:8px 16px}
[data-annotation-fields] label{display:grid;min-width:0}
#video-lab [data-annotation-fields] .ui-input{width:100%}
#video-idle{display:none;margin:0;padding:16px;text-align:center;overflow-wrap:anywhere;color:var(--ui-muted)}
#video-stage:has(>img[hidden]):has(>canvas[hidden]):not(:has(#video-overlays>*)):not(:has(#video-annotations svg)) #video-idle{display:block}
#video-overlays:not(:has(*)){display:none}
#video-overlays>span{max-width:100%;overflow-wrap:anywhere;background:#111d;padding:.15em .4em;text-align:center}
#video-lab fieldset{min-inline-size:0;margin:16px 0;padding:16px;border:1px solid var(--ui-border);border-left:4px solid var(--studio-track-color,var(--ui-border));border-radius:8px}
.ui-studio-track-appearance{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;margin:8px 0}
.ui-studio-track-appearance label{display:flex;align-items:center;gap:8px;white-space:nowrap;max-width:100%}
#video-lab :is(.ui-studio-row,.ui-studio-track-appearance) :is(.ui-button,select,input:not([type=checkbox],[type=color],[type=file])){block-size:48px;padding-block:0;box-sizing:border-box}
#video-lab :is(.ui-studio-row,.ui-studio-track-appearance) .ui-button{display:inline-flex;align-items:center}
#video-lab .ui-studio-track-appearance select{padding:8px}
#video-lab [data-video-voice]{max-inline-size:100%;min-inline-size:0}
#video-lab .ui-studio-track-appearance input[type=number]{width:8ch;min-width:0}
#video-lab .ui-studio-track-appearance input[type=text]{width:16ch}
#video-lab input[type=color]{flex:none;inline-size:48px;block-size:48px;padding:0}
#video-lab textarea,#video-lab input[type=text]{width:100%}
#motion-script{font-family:var(--ui-font-mono,monospace)}
#video-lab input[type=number]{width:min(8rem,100%)}
#video-clips{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:8px}
#video-clips li{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:8px;border:1px solid var(--ui-border);border-radius:6px}
#video-lab #video-clips input{width:88px}
#video-clips img{width:40px;height:40px;object-fit:cover;border-radius:4px;background:#222}
#video-timeline:empty,#video-archify:not([hidden]) ~ :is(#video-timeline,[data-video-workspace]){display:none}
#video-stage:has(>img[hidden]):has(>canvas[hidden]):not(:has(#video-annotations svg)){width:100%;aspect-ratio:auto;min-height:5rem;display:grid;align-items:center}
#video-stage:has(>img[hidden]):has(>canvas[hidden]){background:var(--ui-panel)}
#video-stage:has(>img[hidden]):has(>canvas[hidden]) #video-caption{position:relative;background:none;color:var(--ui-fg);text-shadow:none;overflow-wrap:anywhere}
/* 🎞 the GIF maker's settings: a label stays on one line beside its field, in as many columns as fit */
[data-motion-gif] .ui-studio-row{gap:8px 16px}
[data-motion-gif] .ui-studio-row label{display:inline-flex;align-items:center;gap:8px;white-space:nowrap}
#video-lab .ui-studio-row label:has(#video-hold-ms){white-space:nowrap}
#video-lab [data-ui-artifact-tabs]{margin-block:0 8px}
#video-lab [data-video-page]:is([hidden],[inert]){display:none!important}
@media(min-width:800px){[data-video-preview]{position:sticky;top:8px;max-block-size:calc(100vh - 16px);overflow:auto}}
"""

EDITOR_HTML = """
<section id="video-lab" class="ui-panel" data-video-editor data-ui-records data-words="{words}">
  <h1>{title}</h1>{picker}
  <div class="ui-studio-row" id="video-transport">
    <button class="ui-button" type="button" id="video-play"{studio_play_attrs}>{studio_play}</button>
    <button class="ui-button" type="button" id="video-stop"{studio_stop_attrs}>{studio_stop}</button>
    <button class="ui-button" type="button" id="video-export" data-ui-operation="動画・GIF工房：書き出し" data-ui-operation-en="Video and GIF workshop: export" data-chrome-io="{export_io}" title="{export_tip}">{export}</button>
    <button class="ui-button" type="button" id="video-export-mp4" data-ui-operation="動画・GIF工房：MP4書き出し" data-ui-operation-en="Video and GIF workshop: MP4 export" data-chrome-io="{mp4_export}" hidden>{mp4_export}</button>
    <button class="ui-button" type="button" id="video-save-plan" data-chrome-io="{save_plan_io}" title="{save_plan_tip}">{save_plan}</button>
    <label class="ui-button" title="{open_plan_io}">{open_plan}<input type="file" id="video-open-plan" accept=".toon,application/json,.json" hidden data-chrome-io="{open_plan_io}"></label>
    <label class="ui-button">{sfx_open}<input type="file" id="video-sfx-files" accept="audio/*" multiple hidden data-chrome-io="{sfx_io}"></label>
    <label class="ui-button">{gif_open}<input type="file" id="video-gif-files" accept="image/*,.gif" multiple hidden data-chrome-io="{gif_io}"></label>
    <button type="button" class="ui-button" id="video-annotation-gif" data-ui-operation="動画・GIF工房：注釈GIF書き出し" data-ui-operation-en="Video and GIF workshop: annotation GIF export" data-chrome-io="{annotation_gif}" hidden>{annotation_gif}</button>
  </div>
  <div class="ui-studio-row"><p class="ui-status" id="video-status" role="status">{ready}</p> <small class="ui-muted" id="video-export-note">{export_note}</small></div>
  <section id="video-archify" hidden>
    <div class="ui-studio-row">
      <button class="ui-button" type="button" id="video-diagram">{drawing}</button>
      <button class="ui-button" type="button" id="video-story">{story}</button>
      <button class="ui-button" type="button" id="video-return">{back}</button>
    </div>
    <p class="ui-muted">{story_help}</p>
    <div id="video-document"></div>
  </section>
  <div id="video-timeline" hidden></div>
  <template id="video-hand-template">{handwriting_panel}</template>
  <div class="ui-grid" data-video-workspace data-ui-design-workspace>
    <section data-video-preview data-ui-design-region="preview" data-ui-design-live aria-label="{preview}">
  <div id="video-stage" role="group" aria-label="{stage}">
    <img id="video-frame" alt="" decoding="async" hidden>
    <canvas id="video-canvas" width="720" height="1280" hidden></canvas>
    <p id="video-caption" hidden></p>
    <p id="video-idle">{preview_idle}</p>
    <div id="video-overlays"></div>
    <div id="video-annotations" aria-hidden="true"></div>
  </div>
    </section>
    <section data-video-tracks data-ui-design-region="tracks" data-ui-design-live aria-label="{studio_track_choose}">
  {track_tabs}
  <section data-video-page="script" data-motion-script aria-label="{script}">
    <p class="ui-muted">{script_note}</p>
    <textarea class="ui-input" id="motion-script" data-ui-draft="myon-portable-motion-script" rows="12" spellcheck="false" autocomplete="off" autocapitalize="off" aria-label="{script}" placeholder="# 見出し|1500&#10;&#10;---" data-room="{room}" data-scenes="{scenes}" data-look="{look}" data-examples="{examples}">{example}</textarea>
    <div class="ui-studio-row"><button class="ui-button" type="button" id="motion-draw"{draw_attrs}>{draw}</button></div>
  </section>
  <section data-video-page="sound" data-video-sound aria-label="{sound}" hidden>
    <fieldset class="ui-field" data-video-track="speech" style="--studio-track-color:{speech_color}">
      <legend>{speech}</legend>
      <p class="ui-muted">{speech_note}</p>
      <label class="ui-studio-row">{speech_voice}<select class="ui-input" data-video-voice aria-label="{speech_voice}"></select></label>
      <textarea class="ui-input" id="video-speech" aria-label="{speech}" data-ui-draft="portfolio-video-speech" rows="5" autocomplete="off" autocapitalize="sentences" placeholder="{speech_example}">{speech_example}</textarea>
    </fieldset>
    <fieldset class="ui-field" data-video-track="sfx" style="--studio-track-color:{sfx_color}">
      <legend>{sfx}</legend>
      <p class="ui-muted" data-texts='{sfx_note_texts}'>{sfx_note}</p>
      <ul id="video-sfx-list" class="ui-current-items" aria-label="{sfx_list}"></ul>
    </fieldset>
  </section>
  <section data-video-page="visual" data-video-visual aria-label="{visual}" hidden>
    <fieldset class="ui-field" data-video-track="gif" style="--studio-track-color:{gif_color}">
      <legend>{gif}</legend>
      <p class="ui-muted">{gif_note}</p>
      <div class="ui-studio-row">
        <label>⏱ {hold} <input class="ui-input" type="number" id="video-hold-ms" data-ui-draft="portfolio-video-hold-ms" value="1000" min="40" max="20000" step="10" required> ms</label>
      </div>
      <ul id="video-clips" aria-label="{clips}"></ul>
    </fieldset>
  </section>
  <section data-video-page="look" data-video-look aria-label="{track_look}" hidden>
    <div data-video-appearance-host role="group" aria-label="{studio_track_appearance}"></div>
  </section>
  <section data-video-page="add" aria-label="{add_tracks}" hidden>
    <p class="ui-muted">{extra_tracks_note}</p>
    <div class="ui-studio-row">
      <button type="button" class="ui-button" id="video-add-display">{add_display}</button>
      <button type="button" class="ui-button" id="video-add-speech">{add_speech}</button>
      <button type="button" class="ui-button" id="video-add-annotation">{add_annotation}</button>
    </div>
  </section>
  {gif_maker}
  <div id="video-extra-speech"></div>
  <div id="video-extra-display"></div>
  <div id="video-extra-annotation"></div>
    </section>
  </div>
</section>
"""


def studio_js() -> str:
    """Browser module: one observed clock for speech, SFX, GIF holds, timeline, and optional WebM."""
    return r"""import {createMediaTimeline, mediaDurationUs, mediaSpanTrack, secondsToMediaUs} from "../vendor/pswb/js/media-timeline.js";
import {downloadText} from "../vendor/pswb/js/records.js";
import {bindArtifactTabs} from "../vendor/pswb/js/artifact-tabs.js";
import {bindStudioTrackAppearance, explicitAppearance, keptAppearance, resolveAppearance, defaultAppearance, applyTrackChrome, paintTimelineAppearances, appearanceFontCss} from "../vendor/pswb/js/element-appearance.js";
import {waveformCodec} from "../vendor/pswb/js/sfx.js";
import {voiceRecipe, voiceAssetKey, createSpeechAssets, speechPcmBuffer} from "./speech.mjs";

const editor = document.querySelector("[data-video-editor]");
if (!editor) throw new Error("video editor missing");
const home = editor.closest("main") ?? document;   // ♻️ the view's own nodes, in the page or held out of it while another view shows
const $ = id => home.querySelector("#" + id);
const words = JSON.parse(editor.dataset.words);   // 📝 docs/site.md#motion
const status = $("video-status");
let statusRevision = 0;
const say = text => { ++statusRevision; status.textContent = text; };
const timelineHost = $("video-timeline");
const timeline = timelineHost && createMediaTimeline(timelineHost);
const frame = $("video-frame");
const canvas = $("video-canvas");
const caption = $("video-caption");
const ctx = canvas.getContext("2d", {alpha: false});

const state = {visuals: [], sfx: [], playing: null, turn: null, source: null, story: null, job: null};
let sfxImportEpoch=0;

const estimateSpeechMs = text => Math.min(20000, Math.max(700, Math.round([...text].length * 90)));

const textLines = value => value.split(/\r?\n/).map(line => line.trim()).filter(Boolean).map(line => {
  const cut = line.lastIndexOf("|");
  if (cut > 0 && /^\d+(\.\d+)?$/.test(line.slice(cut + 1).trim())) {
    return {text: line.slice(0, cut).trim(), duration_ms: Math.max(40, Number(line.slice(cut + 1)))};
  }
  return {text: line, duration_ms: estimateSpeechMs(line)};
}).filter(row => row.text);

const visualPlan = () => {
  let start = 0;
  return state.visuals.map((item, index) => {
    const duration_ms = Math.max(40, Number(item.hold?.value) || Number($("video-hold-ms").value) || 1000);
    const clip = {id: "frame-" + index, label: item.name || ("Frame " + (index + 1)), start_us: start * 1000, duration_us: duration_ms * 1000, url: item.url, image: item.image, file: item.file};
    start += duration_ms;
    return clip;
  });
};

const textPlan = (value, id) => {
  let start = 0;
  return textLines(value).map((row, index) => {
    const clip = {id: id + "-" + index, label: row.text.slice(0, 24) || ("phrase-" + (index + 1)), text: row.text, start_us: start * 1000, duration_us: row.duration_ms * 1000};
    start += row.duration_ms;
    return clip;
  });
};

const speechPlan = () => textPlan($("video-speech").value, "speech");
const defaultSpeechVoice=Object.freeze({id:"openjtalk:mei_normal",engine:"openjtalk",voice:"mei_normal",label:"Mei",languages:["ja"],speech:true,wav:true,singing:false,pitch:false,license_file:"speech/LICENSE.mei_normal.htsvoice"});
let speechVoices=[defaultSpeechVoice], speechVoiceReady=null;
const voiceById=id=>speechVoices.find(row=>row.id===id);
const voiceLabel=row=>row.label+" · "+(row.languages.length===1&&row.languages[0]==="en" ? words.speech_voice_en_only :
  row.languages.includes("ja")&&row.languages.includes("en") ? words.speech_voice_bilingual : words.speech_voice_ja);
const fillVoiceSelect=(select, selected=select.value||defaultSpeechVoice.id)=>{
  select.replaceChildren(...speechVoices.map(row=>new Option(voiceLabel(row),row.id)));
  select.value=voiceById(selected)?selected:defaultSpeechVoice.id;
};
const ensureSpeechVoices=()=>speechVoiceReady??=import("../vendor/voice.mjs").then(({voiceCatalogue})=>{
  const rows=voiceCatalogue();
  if(!Array.isArray(rows)||rows.some(row=>!row.speech||!row.wav||row.singing||row.pitch||
      row.id!==row.engine+":"+row.voice||row.engine!=="mame"||!Array.isArray(row.languages))||
      new Set(rows.map(row=>row.id)).size!==rows.length)throw Error("voice catalogue");
  speechVoices=[defaultSpeechVoice,...rows];editor.querySelectorAll("[data-video-voice]").forEach(select=>fillVoiceSelect(select));
  return speechVoices;
}).catch(error=>{speechVoiceReady=null;throw error;});
// A lazy catalogue notice belongs only to the still-current explicit tab action.
const openVoiceCatalogue=announce=>{
  const revision=statusRevision, selection=videoSelectionRevision;
  return ensureSpeechVoices().catch(()=>{
    if(announce&&revision===statusRevision&&selection===videoSelectionRevision&&planViewActive())
      say(words.speech_voice_unavailable);
  });
};
const mainVoice=editor.querySelector('[data-video-track="speech"] [data-video-voice]');
fillVoiceSelect(mainVoice); mainVoice.addEventListener("change",()=>refreshPreview());
const chosenVoice=id=>editor.querySelector('[data-video-track="'+id+'"] [data-video-voice]')?.value||defaultSpeechVoice.id;
const ownVoice=id=>{const choice=chosenVoice(id);return choice===defaultSpeechVoice.id?{}:{voice:choice};};
const voiceForPlan=(plan,id)=>{const choice=plan.tracks.find(row=>row.id===id)?.voice??defaultSpeechVoice.id;
  const voice=voiceById(choice);if(!voice)throw Error("unknown narration voice");return voice;};

// 🗣️ How long each line's voice is, known once ▶ or 💾 has made it. A written or guessed length is the shortest a line lasts.
const narrationOf = plan => {
  const project=(clips,id)=>clips.map(clip=>({...clip,recipe:voiceRecipe(voiceForPlan(plan,id),clip.text)}));
  return [...project(plan.speech,"speech"),...(plan.text_tracks??[]).filter(row=>extraKind(row.id)==="narration").flatMap(row=>project(row.clips,row.id))];
};
// The plan as it is heard: a line shorter than its voice is stretched to it, and the pictures, texts and marks over that line
// with it; a 💿 keeps its own length. 🧾 keeps the lengths as written.
const voicedPlan = plan => {
  const lines = narrationOf(plan), ends = clip => clip.start_us + clip.duration_us;
  const points = [...new Set([0, ...lines.flatMap(clip => [clip.start_us, ends(clip)])])].sort((a, b) => a - b);
  const spans = points.slice(1).map((point, index) => point - points[index]);
  for (const clip of lines) {
    const from = points.indexOf(clip.start_us), to = points.indexOf(ends(clip));
    const grow = narrationAssets.durationOf(clip.recipe) / spans.slice(from, to).reduce((sum, span) => sum + span, 0);
    if (grow > 1) for (let index = from; index < to; index++) spans[index] *= grow;
  }
  const at = us => {
    let heard = 0, index = 0;
    for (; index < spans.length && us >= points[index + 1]; index++) heard += spans[index];
    const rest = us - points[index];
    return Math.round(heard + (index < spans.length ? rest * spans[index] / (points[index + 1] - points[index]) : rest));
  };
  const cued = clips => clips.map(clip => ({...clip, start_us: at(clip.start_us)}));
  const held = clips => clips.map(clip => ({...clip, start_us: at(clip.start_us), duration_us: at(ends(clip)) - at(clip.start_us)}));
  const tracks = plan.tracks.map(track => ({...track, clips: (track.id === "sfx" ? cued : held)(track.clips)}));
  return {...plan, tracks, duration_us: mediaDurationUs(tracks), speech: held(plan.speech), visuals: held(plan.visuals), sfx: cued(plan.sfx),
    ...(plan.text_tracks ? {text_tracks: plan.text_tracks.map(row => ({...row, clips: held(row.clips)}))} : {})};
};

const sfxPlan = () => state.sfx.map((item, index) => {
  const start_s = Math.max(0, Number(item.start?.value) || 0);
  const duration_ms = Math.max(40, Math.round((item.duration || 0.5) * 1000));
  return {id: "sfx-" + index, label: item.name || ("sfx-" + (index + 1)), start_us: Math.round(start_s * 1e6), duration_us: duration_ms * 1000,
    ...(item.packed?{packed:item.packed}:{url:item.url,file:item.file})};
});

// 🎨 One appearance per track (🗣️ 💿 🎞), its own fields over the plan's (🌐) over the defaults: the manuscript's ``video:``
// TOON writes them, 🎨 below changes them, 🧾 keeps only what was set.
const VIDEO_TRACK_COLORS = VIDEO_DEFAULT_COLORS, VIDEO_TRACK_SIZES = VIDEO_DEFAULT_SIZES;
const look = {parent: {}, own: new Map()};
const extraTracks = new Map();
let nextTrack = 0;
const extraKind = id => /^(display|narration|annotation)-[1-9][0-9]{0,8}$/.exec(id)?.[1];
const trackLabel = id => videoTrackLabels[id]?.() ??
  `${extraKind(id) === "display" ? words.captions : extraKind(id) === "annotation" ? words.annotation : words.speech} ${id.split("-").at(-1)}`;
// The shared rail projects existing track identities and fixed workshop views; it never changes playback state.
const fixedVideoPages = [...editor.querySelectorAll("[data-video-page]")].map(panel=>[panel.dataset.videoPage,panel.getAttribute("aria-label")]);
let activeVideoPage = "script", videoTrackRevision = 0, videoSelectionRevision = 0;
const videoRail = $("video-track-tabs").closest("[data-ui-artifact-tabs]");
const selectVideoPage = (id, announceVoice = true) => {
  if (!fixedVideoPages.some(([key]) => key === id) && !extraTracks.has(id)) return;
  if (id !== activeVideoPage) closeVideoHandwriting();
  ++videoSelectionRevision;
  activeVideoPage = id;
  for (const panel of editor.querySelectorAll("[data-video-page]")) {
    const inactive=panel.dataset.videoPage!==id;
    // The GIF maker owns its input and save sources inside its provider root; the explicit global
    // header proxies remain usable when its editor is inert and visually absent. Other IO sources
    // belong to the always-present transport, so ordinary inactive editors can be hidden normally.
    if(panel.hasAttribute("data-motion-gif"))panel.inert=inactive;
    else panel.hidden=inactive;
  }
  if (id === "sound" || extraKind(id) === "narration") openVoiceCatalogue(announceVoice);
};
const moveVideoTrack = (from, to) => {
  // Fixed controls and built-in lanes keep their documented order. Only the existing extra-track map is reordered.
  if (!extraTracks.has(from) || !extraTracks.has(to) || from === to) return;
  const entries = [...extraTracks], start = entries.findIndex(([id]) => id === from), finish = entries.findIndex(([id]) => id === to);
  entries.splice(finish,0,entries.splice(start,1)[0]);
  extraTracks.clear(); for (const [id,row] of entries) extraTracks.set(id,row);
  ++videoTrackRevision; appearancePicker?.refreshOptions(); refreshPreview();
};
const videoTabs = bindArtifactTabs(videoRail, {
  read: () => ({items:[...fixedVideoPages.map(([id,label])=>({id,label})),
    ...[...extraTracks.keys()].map(id=>({id,label:trackLabel(id)}))],selected:activeVideoPage,
    canAdd:extraTracks.size<100&&nextTrack<999999999,revision:videoTrackRevision}),
  select:selectVideoPage, add:()=>{selectVideoPage("add");$("video-add-display").focus()}, move:moveVideoTrack,
});
// The common rail has a whole-rail drag capability, not per-item drag flags. Reject fixed navigation drags before its handler.
videoRail.addEventListener("dragstart", event => {
  const tab=event.target.closest("[data-ui-artifact-tab]");
  if(tab&&!extraTracks.has(tab.dataset.uiArtifactTab)){event.preventDefault();event.stopImmediatePropagation()}
}, true);
// One active text field; changing/removing a track closes the pending ink session.
let handTicket = 0, handEdit = null;
function closeVideoHandwriting(row = null) {
  if (row && handEdit?.row !== row) return;
  ++handTicket;
  handEdit?.binding?.dispose();
  handEdit?.panel?.remove();
  handEdit = null;
}
function openVideoHandwriting(row, id) {
  closeVideoHandwriting();
  const ticket = handTicket;
  handEdit = {row, panel:null, binding:null};
  const current = () => ticket === handTicket && handEdit?.row === row && extraTracks.get(id) === row &&
    row.entry.isConnected && !row.entry.hidden && !row.box.hidden && !editor.closest("[hidden],[inert]") &&
    (row.kind === "display" || (row.kind === "annotation" && row.mark?.value === "text"));
  import("../handwriting-text.mjs").then(({bindJapaneseHandwriting}) => {
    if (!current()) {if(ticket===handTicket)closeVideoHandwriting();return}
    const panel = $("video-hand-template").content.firstElementChild.cloneNode(true);
    row.handButton.after(panel);
    handEdit.panel = panel;
    handEdit.binding = bindJapaneseHandwriting(panel,row.entry,{isCurrent:current});
    panel.querySelector("[data-hand-close]").onclick = () => {row.entry.focus();closeVideoHandwriting(row)};
  }).catch(() => {if(ticket===handTicket){closeVideoHandwriting();say("手書き入力を準備できませんでした")}});
}
function openVideoHashTarget() {
  let target; try {target=document.getElementById(decodeURIComponent(location.hash.slice(1)))} catch {return}
  const panel=target?.closest("[data-video-page]");
  if(!panel||!editor.contains(panel))return;
  selectVideoPage(panel.dataset.videoPage); videoTabs.render();
  target.scrollIntoView({block:"nearest"});
}
window.addEventListener("hashchange", () => {closeVideoHandwriting();openVideoHashTarget()});
window.addEventListener("pagehide", () => closeVideoHandwriting());

const MARKS = ["text", "box", "arrow"];
const markFields = {x:[0,100,12,"annotation_x"], y:[0,100,33,"annotation_y"], size:[1,100,28,"annotation_size"],
  turn:[-180,180,0,"annotation_turn"], at:[0,1200,0,"annotation_at"], duration:[.04,1200,2,"annotation_for"]};
const markSettings = value => {
  if (!value || !MARKS.includes(value.mark)) return null;
  for (const [key, [low, high]] of Object.entries(markFields))
    if (!Number.isFinite(value[key]) || value[key] < low || value[key] > high) return null;
  return {mark:value.mark, ...Object.fromEntries(Object.keys(markFields).map(key => [key, value[key]]))};
};
const addMarkFields = (row, saved) => {
  const fields = document.createElement("div");
  fields.dataset.annotationFields = "";
  const field = (el, wordsKey) => {
    const label = document.createElement("label");
    label.textContent = words[wordsKey];
    el.className = "ui-input";
    label.append(el);
    fields.append(label);
    el.addEventListener("input", refreshPreview);
    return el;
  };
  row.mark = field(document.createElement("select"), "annotation");
  for (const value of MARKS) row.mark.add(new Option(words["annotation_" + value], value));
  row.mark.value = saved?.mark ?? "text";
  const syncMark = () => {
    row.entry.hidden = row.mark.value !== "text";
    if (row.handButton) row.handButton.hidden = row.entry.hidden;
    if (row.entry.hidden) closeVideoHandwriting(row);
  };
  row.mark.addEventListener("input", syncMark);
  syncMark();
  row.fields = Object.fromEntries(Object.entries(markFields).map(([name,[min,max,initial,label]]) => {
    const el = document.createElement("input");
    Object.assign(el,{type:"number",min:String(min),max:String(max),step:"any",value:String(saved?.[name] ?? initial)});
    el.dataset.annotationField = name;
    return [name,field(el,label)];
  }));
  row.box.append(fields);
};
const addTextTrack = (kind, saved = null) => {
  if (!saved && (extraTracks.size >= 100 || nextTrack >= 999999999)) return;
  const id = saved?.id ?? `${kind}-${++nextTrack}`;
  nextTrack = Math.max(nextTrack, Number(id.split("-").at(-1)));
  const box = document.createElement("fieldset");
  box.className = "ui-field";
  box.dataset.videoTrack = id;
  box.dataset.videoPage = id;
  box.hidden = true;
  const legend = document.createElement("legend");
  legend.textContent = trackLabel(id);
  const entry = document.createElement("textarea");
  entry.className = "ui-input";
  entry.rows = 3;
  entry.setAttribute("aria-label", legend.textContent);
  entry.value = saved?.text ?? "";
  entry.addEventListener("input", refreshPreview);
  const row = {box, entry, kind};
  box.append(legend, entry);
  if(kind==="narration"){
    const label=document.createElement("label"),select=document.createElement("select");
    label.className="ui-studio-row";label.textContent=words.speech_voice;
    select.className="ui-input";select.dataset.videoVoice="";select.setAttribute("aria-label",legend.textContent+" "+words.speech_voice);
    fillVoiceSelect(select,saved?.voice??defaultSpeechVoice.id);select.addEventListener("change",refreshPreview);
    label.append(select);box.insertBefore(label,entry);
  }
  if (kind === "display" || kind === "annotation") {
    row.handButton = document.createElement("button");
    row.handButton.type = "button";
    row.handButton.className = "ui-button";
    row.handButton.dataset.videoHandOpen = "";
    row.handButton.textContent = "✍️ 手書き";
    row.handButton.onclick = () => openVideoHandwriting(row,id);
    box.append(row.handButton);
  }
  if (kind === "annotation") { entry.maxLength = 256; addMarkFields(row, saved?.annotation); }
  const target = kind === "narration" ? "speech" : kind;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "ui-button";
  remove.textContent = words.remove_track;
  remove.onclick = () => {
    closeVideoHandwriting(row);
    extraTracks.delete(id);
    look.own.delete(id);
    box.remove();
    appearancePicker?.refreshOptions();
    ++videoTrackRevision; selectVideoPage("add"); videoTabs.render();
    $("video-add-" + target).focus();
    refreshPreview();
  };
  box.append(remove);
  $("video-extra-" + target).append(box);
  extraTracks.set(id, row);
  ++videoTrackRevision;
  if (!saved) selectVideoPage(id);   // the new track's own tab, ready to type
  videoTabs.render();
  syncVideoTrackChrome();
  appearancePicker?.refreshOptions();
  refreshPreview();
  if (!saved) entry.focus();
};
const baseOf = id => {
  const basis = defaultAppearance(0, VIDEO_TRACK_COLORS, extraKind(id) ? "speech" : (id || "speech"), VIDEO_TRACK_SIZES);
  return ["display","annotation"].includes(extraKind(id)) ? {...basis, color: "#ffffff"} : basis;
};
const readVideoAppearance = id => resolveAppearance(look.own.get(id), look.parent, baseOf(id));
const hydrateVideoAppearances = ({appearance, tracks} = {}) => {
  look.parent = explicitAppearance(appearance);
  look.own.clear();
  for (const row of Array.isArray(tracks) ? tracks : [])
    if (row && (Object.hasOwn(VIDEO_TRACK_COLORS, row.id) || extraTracks.has(row.id)) && !look.own.has(row.id)) look.own.set(row.id, explicitAppearance(row.appearance));
};
const videoTrackBoxes = () => [...editor.querySelectorAll("[data-video-track]:not([data-video-page])"),
  ...[...extraTracks.values()].map(row=>row.box)];
const syncVideoTrackChrome = () => videoTrackBoxes().forEach(box =>
  applyTrackChrome(box, readVideoAppearance(box.dataset.videoTrack)));
const videoTrackLabels = {speech: () => words.speech, sfx: () => words.sfx, gif: () => words.gif};
const appearanceHost = editor.querySelector("[data-video-appearance-host]");
const appearancePicker = appearanceHost
  ? bindStudioTrackAppearance({
    words, host: appearanceHost,
    listTracks: () => videoTrackBoxes().map(box => ({
      id: box.dataset.videoTrack,
      label: trackLabel(box.dataset.videoTrack),
    })),
    readOwn: id => look.own.get(id), writeOwn: (id, record) => look.own.set(id, record),
    readParent: () => look.parent, writeParent: record => { look.parent = record; },
    baseOf, onChange: () => { syncVideoTrackChrome(); refreshPreview(); },
  }) : null;
const buildPlan = ({assets = false} = {}) => {
  const speech = speechPlan();
  const visuals = visualPlan();
  const sfx = sfxPlan();
  const tracks = [];
  const text_tracks = [...extraTracks].map(([id, row]) => {
    const text = row.entry.value;
    if (row.kind !== "annotation") return {id,text,clips:textPlan(text,id)};
    const vals = {mark:row.mark.value, ...Object.fromEntries(Object.entries(row.fields).map(([key,field]) => [key,field.valueAsNumber]))};
    const annotation = markSettings(vals);
    const clips = annotation && (annotation.mark !== "text" || text.trim()) ? [{id:id+"-cue",
      label: annotation.mark === "text" ? text.slice(0,24) : words["annotation_" + annotation.mark],
      start_us:secondsToMediaUs(annotation.at), duration_us:secondsToMediaUs(annotation.duration)}] : [];
    // Retain the last valid values when an editor input is temporarily blank.
    if (annotation) row.lastAnnotation = annotation;
    return {id,text, annotation:annotation ?? row.lastAnnotation ?? markSettings({mark:row.mark.value,...Object.fromEntries(
      Object.entries(markFields).map(([key,field]) => [key,field[2]]))}), clips};
  });
  // A track's appearance in the plan is only what was set (its own); the preview reads the resolved one (readVideoAppearance).
  const lane = (id, clips) => ({id, label: trackLabel(id), appearance: keptAppearance(look.own.get(id)),
    ...(id==="speech"||extraKind(id)==="narration"?ownVoice(id):{}),
    clips: clips.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us}))});
  if (speech.length) tracks.push(lane("speech", speech));
  if (sfx.length) tracks.push(lane("sfx", sfx));
  if (visuals.length) tracks.push(lane("gif", visuals));
  for (const row of text_tracks) tracks.push(lane(row.id, row.clips));
  const duration_us = Math.max(mediaDurationUs(tracks), ...[...speech, ...sfx, ...visuals].map(c => c.start_us + c.duration_us), 0);
  return {schema: "portfolio-video-plan/1", duration_us, appearance: keptAppearance(look.parent), ...(text_tracks.length ? {text_tracks} : {}), speech, sfx: assets ? sfx : sfx.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us})), visuals: assets ? visuals : visuals.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us})), tracks};
};

const keep = (name, blob) => downloadText(name, blob, blob.type);
const exported = (name, blob, control = activeExportControl) => { keep(name, blob); exportStatus("done", null, control); say(words.saved.replace("{name}", name)); };

const activeClip = (clips, position_us) => clips.find(c => c.start_us <= position_us && position_us < c.start_us + c.duration_us) || null;
const heldClip = (clips, position_us) => activeClip(clips, position_us) || (clips.length && position_us >= clips.at(-1).start_us ? clips.at(-1) : null);

const paintOverlays = (plan, position_us, toCanvas) => {
  const overlays = $("video-overlays");
  const visible = (plan.text_tracks ?? []).filter(row => extraKind(row.id) === "display")
    .flatMap(row => { const clip = activeClip(row.clips, position_us); return clip ? [[row.id, clip]] : []; });
  if (!toCanvas) {
    overlays.replaceChildren(...visible.map(([id, clip]) => {
      const span = document.createElement("span");
      const style = readVideoAppearance(id);
      span.style.color = style.color;
      span.style.font = appearanceFontCss(style, {weight: "600"});
      span.textContent = clip.text;
      return span;
    }));
    return;
  }
  overlays.replaceChildren();
  let y = 32;
  for (const [id, clip] of visible) {
    const style = readVideoAppearance(id);
    const lineHeight = style.size * 1.3;
    ctx.fillStyle = "#111d";
    ctx.fillRect(0, y - 10, canvas.width, lineHeight + 20);
    ctx.fillStyle = style.color;
    ctx.font = appearanceFontCss(style, {weight: "600"});
    ctx.textAlign = "center";
    y = wrapText(clip.text, canvas.width / 2, y + lineHeight, canvas.width - 80, lineHeight) + 20;
  }
};

const annotationHost = $("video-annotations");
let overlayTurn = 0, lastPreview = "", lastSvg = "", lastRaster, annotationModule;
const annotationRenderer = () => annotationModule ??= import("../vendor/pswb/js/imagestudio.js").then(module => {
  module.useCanvasMetrics(true);
  return module;
});
const paintAnnotations = async (plan, position_us, toCanvas) => {
  const turn = ++overlayTurn;
  const visible = (plan.text_tracks ?? []).filter(row => row.annotation && activeClip(row.clips, position_us));
  if (!visible.length) { annotationHost.replaceChildren(); return; }
  const {layerSVG, baseLayer} = await annotationRenderer();
  const svgParts = [], css = [];
  for (const {id, text, annotation:a} of visible) {
    const style = resolveAppearance(plan.tracks.find(track => track.id === id)?.appearance,plan.appearance,baseOf(id));
    const w = canvas.width * a.size / 100, size = style.size;
    const kind = a.mark === "box" ? "rect" : a.mark;
    const layer = {...baseLayer(kind,id,canvas.width*a.x/100,canvas.height*a.y/100,w,
      kind === "rect" ? w*.55 : kind === "arrow" ? Math.min(w,40) : size*2), rotation:a.turn,
      stroke:style.color, strokeWidth:4, fill:kind==="rect" ? "none" : style.color,
      text, font:"sans", fontSize:size, bold:true, wrap:true, mono:false, headSize:28,headPlacement:"tip",headStyle:"triangle"};
    svgParts.push(layerSVG(layer));
    css.push(`[data-layer="${id}"] text {font: ${appearanceFontCss(style,{weight:"700"})};}`);
  }
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${canvas.width}" height="${canvas.height}" viewBox="0 0 ${canvas.width} ${canvas.height}"><style>${css.join("")}</style>${svgParts.join("")}</svg>`;
  if (turn !== overlayTurn) return;
  if (!toCanvas) {
    if (lastPreview !== svg || !annotationHost.firstChild) {
      const parsed = new DOMParser().parseFromString(svg,"image/svg+xml");
      annotationHost.replaceChildren(document.importNode(parsed.documentElement,true));
      lastPreview = svg;
    }
    return;
  }
  annotationHost.replaceChildren();
  if (lastSvg !== svg) {
    lastSvg = svg;
    const url = URL.createObjectURL(new Blob([svg],{type:"image/svg+xml"}));
    const image = new Image();
    image.src = url;
    lastRaster = image.decode().then(() => image).finally(() => URL.revokeObjectURL(url));
  }
  const raster = await lastRaster;
  if (turn === overlayTurn) ctx.drawImage(raster,0,0);
};
const paint = async (plan, position_us, {toCanvas = false} = {}) => {
  const visual = heldClip(plan.visuals, position_us);
  const spoken = activeClip(plan.speech, position_us);
  caption.hidden = !spoken;
  caption.textContent = spoken?.text || "";
  if (!toCanvas) {   // 👀 the preview: the picture in #video-frame, the caption and overlays as HTML
    paintOverlays(plan, position_us, false);
    canvas.hidden = true;
    frame.hidden = !visual;
    if (visual && frame.src !== visual.url) frame.src = visual.url;
    return paintAnnotations(plan, position_us, false);
  }
  // 🎞 the recorded frame: one canvas, the picture fitted on black, the spoken line at the bottom (on a band over a picture)
  frame.hidden = true;
  canvas.hidden = false;
  ctx.fillStyle = "#111";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  const image = visual?.image?.complete ? visual.image : null;
  if (image && image.naturalWidth) {
    const scale = Math.min(canvas.width / image.naturalWidth, canvas.height / image.naturalHeight);
    const w = image.naturalWidth * scale, h = image.naturalHeight * scale;
    ctx.drawImage(image, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
  }
  if (spoken) {
    if (visual) {
      ctx.fillStyle = "rgba(0,0,0,.55)";
      ctx.fillRect(0, canvas.height - 160, canvas.width, 160);
    }
    ctx.fillStyle = "#fff";
    ctx.font = appearanceFontCss(readVideoAppearance("speech"), {weight: "600"});
    ctx.textAlign = "center";
    wrapText(spoken.text, canvas.width / 2, canvas.height - (visual ? 90 : 80), canvas.width - 80, 44);
  }
  paintOverlays(plan, position_us, true);
  await paintAnnotations(plan, position_us, true);
};

const wrapText = (text, x, y, maxWidth, lineHeight) => {
  const chars = [...text];
  let line = "", drawY = y;
  for (const ch of chars) {
    const next = line + ch;
    if (ctx.measureText(next).width > maxWidth && line) {
      ctx.fillText(line, x, drawY);
      line = ch;
      drawY += lineHeight;
    } else line = next;
  }
  if (line) ctx.fillText(line, x, drawY);
  return drawY;
};

// 🔔 Only reflect actual export steps; playback itself is not an export.
let activeExportControl = $("video-export");
const exportStatus = (status, progress = null, control = activeExportControl) => {
  const target = control || $("video-export");
  activeExportControl = target;
  if (target.dataset.uiOperationState === status && (target.dataset.uiOperationProgress ?? null) === progress) return;
  target.dataset.uiOperationState = status;
  if (progress === null) delete target.dataset.uiOperationProgress;
  else target.dataset.uiOperationProgress = progress;
  document.dispatchEvent(new CustomEvent("ui-operation", {detail:target}));
};
const stopPlayback = (position_us = null) => {
  const pending=state.turn?.audioCtx;
  state.turn = null;
  if (state.playing?.raf) cancelAnimationFrame(state.playing.raf);
  for (const audio of state.playing?.audios || []) { try { audio.pause(); } catch {} }
  const capture = state.playing;
  for (const source of capture?.sources || []) { source.onended=null;try { source.stop(); } catch {}try { source.disconnect(); } catch {} }
  if(capture?.sources)capture.sources.length=0;
  if (capture?.record) {
    const target = capture.exportControl || activeExportControl;
    if (target.dataset.uiOperationState === "doing") exportStatus("cancelled", null, target);
    if (capture.recorder.state !== "inactive") capture.recorder.stop();
    capture.stream.getTracks().forEach(track => track.stop());
    capture.audioCtx?.close().catch(() => {});
  } else capture?.audioCtx?.close().catch(() => {});
  if(pending&&pending!==capture?.audioCtx)pending.close().catch(()=>{});
  state.playing = null;
  timeline?.position(position_us);
};
// A preview is local to this workshop. Deliberate recording retains its existing background
// operation until completion/explicit stop, but an actual page departure cancels it as well.
for(const name of ["ui-view-loading","ui-chrome-view"])document.addEventListener(name,event=>{
  if(event.detail?.name!=="motion"){sfxImportEpoch++;if(state.turn&&!state.turn.record){stopPlayback();say(words.studio_stopped);}}
});
window.addEventListener("pagehide",()=>{sfxImportEpoch++;stopPlayback();});

const renderTimeline = plan => {
  if (!timeline) return;
  try {
    timelineHost.hidden = !plan.tracks.length;
    if (!plan.tracks.length) { timeline.clear(); return; }
    // PSWB timeline tracks accept only id, label, clips; appearance stays on the plan.
    const tracks = plan.tracks.map(({id, label, clips}) => ({id, label, clips}));
    if (plan.speech.length) {
      tracks.unshift(mediaSpanTrack(plan.speech.map(c => c.label), plan.speech.map(c => c.start_us), plan.duration_us, {id: "captions", label: words.captions}));
    }
    timeline.render(tracks, plan.duration_us, {label: words.timeline});
    paintTimelineAppearances(timelineHost, plan.tracks.map(({id}) => ({id, appearance: readVideoAppearance(id)})));
    const speechAppearance = readVideoAppearance("speech");
    caption.style.outline = `3px solid ${speechAppearance.color}`;
    caption.style.font = appearanceFontCss(speechAppearance, {weight: "600"});
  } catch (error) {
    timeline.clear();
    say(words.studio_no_timeline + error.message);
  }
};

// Keep the displayed plan live while idle; during playback its immutable snapshot drives all lanes.
// A plan with sound clips and no visual, caption, or extra text clips needs
// no canvas track. Keep the established WebM command and the same clock.
const soundOnly = plan => plan.sfx.length > 0 && !plan.visuals.length && !plan.speech.length
  && !(plan.text_tracks ?? []).some(row => row.clips.length);
const nativeMp4Type = "video/mp4;codecs=avc1.42001f";
const nativeMp4AudioType = "video/mp4;codecs=avc1.42001f,opus";
const hasNarration = plan => plan.speech.length > 0
  || (plan.text_tracks ?? []).some(row => extraKind(row.id) === "narration" && row.clips.length);
const mp4Offered = plan => !state.source && !plan.sfx.length && !!plan.duration_us
  && Boolean(globalThis.MediaRecorder?.isTypeSupported?.(hasNarration(plan) ? nativeMp4AudioType : nativeMp4Type));
const updateMp4Option = plan => {
  const control = $("video-export-mp4");
  control.hidden = !mp4Offered(plan);
  control.disabled = Boolean(state.job || state.playing?.record);
};
const refreshPreview = () => {
  if (state.playing) return;
  const plan = voicedPlan(buildPlan({assets:true}));
  renderTimeline(plan);
  updateMp4Option(plan);
  $("video-annotation-gif").hidden = !plan.text_tracks?.some(row => row.annotation && row.clips.length);
  paint(plan, 0).catch(error => say(words.cannot_play + error.message));
};

const playPlan = async ({record = false, format = "webm"} = {}) => {
  stopPlayback();
  const turn = state.turn = {record,audioCtx:null};
  const written = buildPlan({assets:true});
  let plan = voicedPlan(written);
  if (!plan.duration_us) return say(words.empty);
  const mp4 = record && format === "mp4";
  const exportControl = mp4 ? $("video-export-mp4") : $("video-export");
  const audioOnly = record && !mp4 && soundOnly(plan);
  if (mp4 && !mp4Offered(plan)) return say(words.mp4_unavailable);
  renderTimeline(plan);
  const audios = [];
  let narration = narrationOf(plan);
  const sounded = new Set();
  const sources = [];
  let stream, recorder, chunks = [], audioCtx = null;
  const horizon=2_000_000, initialVoices=[];let cursor=0,scheduled=[];
  const pending=()=>state.turn===turn;
  // The receipt is held only in the existing clip. Decode the original WAV on the same audio clock as narration.
  const bufferBytes=buffer=>buffer.length*buffer.numberOfChannels*4;
  const restoreScheduled=async(clip,active,already=0)=>{
    if(clip.packed){
      const used=sources.reduce((total,source)=>total+(source.buffer?bufferBytes(source.buffer):0),already);
      const estimate=Math.ceil(clip.packed.meta.frames*audioCtx.sampleRate/clip.packed.meta.sample_rate)*clip.packed.meta.channels*4;
      if(!Number.isSafeInteger(estimate)||estimate+used>SFX_DECODE_LIMIT)throw Error(words.speech_voice_budget);
      const buffer=await restoreImportedWav(clip.packed,audioCtx,active);
      if(bufferBytes(buffer)+used>SFX_DECODE_LIMIT)throw Error(words.speech_voice_budget);
      return buffer;
    }
    const pcm=await narrationAssets.restore(clip._asset,{active});
    if(!active())throw new DOMException("Speech playback stopped","AbortError");
    return speechPcmBuffer(audioCtx,pcm,clip._asset.sampleRate,clip._asset.sampleFormat);
  };
  if (narration.length || plan.sfx.some(clip=>clip.packed)) {
    say(words.preparing_speech);
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      audioCtx = turn.audioCtx = new AudioCtx();
      if (audioCtx.state === "suspended") await audioCtx.resume();
      const assets = new Map(); let activeStoredBytes=0;
      for (const {recipe} of narration) {
        const key=voiceAssetKey(recipe);
        if(assets.has(key))continue;
        const asset=await narrationAssets.prepare(recipe,()=>state.turn===turn);
        activeStoredBytes+=asset.storedBytes;
        if(activeStoredBytes>narrationAssets.limit)throw Error(words.speech_voice_budget);
        assets.set(key,asset);
      }
      if (state.turn !== turn) return await audioCtx.close();
      plan = voicedPlan(written);
      narration = narrationOf(plan).map(clip => ({...clip, _asset: assets.get(voiceAssetKey(clip.recipe))}));
      scheduled=[...narration,...plan.sfx.filter(clip=>clip.packed)].sort((a,b)=>a.start_us-b.start_us);
      renderTimeline(plan);
      // Prepare only the initial horizon before recording starts, so no decode delay enters the export.
      while(cursor<scheduled.length&&scheduled[cursor].start_us<=horizon){
        const clip=scheduled[cursor++];
        const buffer=await restoreScheduled(clip,pending,initialVoices.reduce((n,row)=>n+bufferBytes(row.buffer),0));
        if(!pending())return;
        initialVoices.push({clip,buffer});
      }
    } catch (error) {
      try { await audioCtx?.close(); } catch {}
      if(state.turn===turn)return say(words.cannot_play + (error?.message || error));
      return;
    }
  }
  if(state.turn!==turn){try{await audioCtx?.close();}catch{}return;}
  if (record) {
    let dest;
    try {
      if (!audioOnly) {
        canvas.hidden = false;
        frame.hidden = true;
        await paint(plan, 0, {toCanvas: true});
        stream = canvas.captureStream(30);
      }
      if (plan.sfx.length || narration.length) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!audioCtx) audioCtx = turn.audioCtx = new AudioCtx();
        if (audioCtx.state === "suspended") await audioCtx.resume();
        dest = audioCtx.createMediaStreamDestination();
        for (const clip of plan.sfx) {
          if(clip.packed)continue;
          try {
            clip._buffer = await audioCtx.decodeAudioData(await (await fetch(clip.url)).arrayBuffer());
          } catch (error) {
            if (audioOnly) throw error; // an undecodable-only source is not a silent recording
          }
        }
        if (audioOnly) {
          // Keep the already-present audio track clocked through its planned
          // silent gaps; Chromium may otherwise start packets at the first clip.
          const silence = audioCtx.createConstantSource();
          silence.offset.value = 0;
          silence.connect(dest);
          silence.start();
          stream = dest.stream;
        } else for (const track of dest.stream.getAudioTracks()) stream.addTrack(track);
      }
      const heard = plan.sfx.length > 0 || narration.length > 0;
      const types = audioOnly ? ["audio/webm;codecs=opus", "audio/webm"] : heard
        ? ["video/webm;codecs=vp8,opus", "video/webm;codecs=vp9,opus", "video/webm"]
        : ["video/webm;codecs=vp8", "video/webm;codecs=vp9", "video/webm"];
      const mime = mp4 ? (narration.length ? nativeMp4AudioType : nativeMp4Type) : types.find(type => MediaRecorder.isTypeSupported(type)) || "";
      if (audioOnly && !mime) throw new Error(words.no_webm);
      const options = audioOnly ? {} : {videoBitsPerSecond: 2_500_000};
      recorder = new MediaRecorder(stream, mime ? {...options, mimeType:mime} : options);
    } catch (error) {
      stream?.getTracks().forEach(track => track.stop());
      dest?.stream.getTracks().forEach(track => track.stop());
      try { await audioCtx?.close(); } catch {}
      throw error;
    }
    if(state.turn!==turn){
      stream.getTracks().forEach(track=>track.stop());try{await audioCtx?.close();}catch{}return;
    }
    const fallbackMime = mp4 ? (narration.length ? nativeMp4AudioType : nativeMp4Type) : audioOnly ? "audio/webm" : "video/webm";
    recorder.ondataavailable = event => { if (event.data?.size) chunks.push(event.data); };
    const done = new Promise((resolve, reject) => {
      recorder.onstop = () => resolve(new Blob(chunks, {type: recorder.mimeType || fallbackMime}));
      recorder.onerror = event => reject(event?.error || new Error("MediaRecorder error"));
    });
    try { recorder.start(50); }
    catch (error) {
      stream.getTracks().forEach(track => track.stop());
      try { await audioCtx?.close(); } catch {}
      throw error;
    }
    state.playing = {raf: 0, audios, sources, recorder, audioCtx, dest, done, record: true, plan, stream, exportControl};
    exportStatus("doing", "0%", exportControl);
    updateMp4Option(plan);
    say(mp4 ? words.mp4_exporting : audioOnly ? words.audio_exporting : words.exporting);
  } else {
    state.playing = {raf: 0, audios, sources, audioCtx, record: false, plan};
    say(words.playing);
  }

  const active = state.playing;
  // Restore only upcoming phrases and imported WAV clips, on the existing audio clock. No independent playback timer.
  let sounds=null,started=null;
  const isActive=()=>state.playing===active&&state.turn===turn;
  const queueVoice=async(position,initial=false)=>{
    const ready=initial?initialVoices.splice(0):[];
    while(!initial&&cursor<scheduled.length&&scheduled[cursor].start_us<=position+horizon){
      const clip=scheduled[cursor++];
      const buffer=await restoreScheduled(clip,isActive,ready.reduce((n,row)=>n+bufferBytes(row.buffer),0));
      if(!isActive())throw new DOMException("Speech playback stopped","AbortError");
      ready.push({clip,buffer});
    }
    if(initial){started=performance.now();sounds=audioCtx?.currentTime;}
    for(const {clip,buffer} of ready){
      const when=sounds+clip.start_us/1e6;
      // A missed clock deadline is an explicit failure, never a silently shifted sentence/export.
      if(!initial&&when<audioCtx.currentTime)throw Error(words.speech_voice_late);
      const source=audioCtx.createBufferSource();source.buffer=buffer;source.playbackRate.value=1;
      source.connect(active.dest??audioCtx.destination);sources.push(source);
      source.onended=()=>{source.onended=null;try{source.disconnect();}catch{}const index=sources.indexOf(source);if(index>=0)sources.splice(index,1);};
      source.start(when);
    }
  };
  try{await queueVoice(0,true);}catch(error){if(isActive()){if(record)exportStatus("failed",null,exportControl);stopPlayback();say(words.cannot_play+(error?.message||error));}return;}
  // No narration: use the same visual timeline clock as before.
  const tick = async now => {
    if (state.playing !== active || active.busy) return;
    state.playing.busy = true;
    try {
      const elapsed = Math.max(0, now - started);  // The first frame timestamp can precede the click timestamp.
      const position_us = secondsToMediaUs(elapsed / 1000);
      if(cursor<scheduled.length){await queueVoice(secondsToMediaUs(Math.max(0,audioCtx.currentTime-sounds)));if(!isActive())return;}
      if (record) exportStatus("doing", Math.min(100, Math.floor(position_us / plan.duration_us * 100)) + "%", exportControl);
      if (position_us >= plan.duration_us) {
        timeline?.position(plan.duration_us);
        if (!audioOnly) await paint(plan, Math.max(0, plan.duration_us - 1), {toCanvas: record});
        if (state.playing !== active) return;
        if (record && recorder?.state === "recording") {
          try { recorder.requestData(); } catch {}
          await new Promise(resolve => setTimeout(resolve, 120));
          if (state.playing !== active) return;
          recorder.stop();
          const blob = await active.done;
          if (state.playing !== active) return;
          if (mp4) {
            const header = new Uint8Array(await blob.slice(0,12).arrayBuffer());
            if (state.playing !== active) return;
            // MediaRecorder can advertise support without yielding a file. Never rename WebM to MP4.
            if (!/^video\/mp4(?:;|$)/i.test(blob.type) || header.length < 12 ||
                String.fromCharCode(...header.slice(4,8)) !== "ftyp") { exportStatus("failed", null, exportControl); say(words.mp4_unavailable); }
            else exported("video-kobo.mp4", blob, exportControl);
          } else if (audioOnly) {
            if (!blob.size || !blob.type.startsWith("audio/webm")) { exportStatus("failed", null, exportControl); say(words.no_webm); }
            else exported("audio-kobo.webm", blob, exportControl);
          } else if (!blob.size || !blob.type.startsWith("video/webm")) { exportStatus("failed", null, exportControl); say(words.no_webm); }
          else exported("video-kobo.webm", blob, exportControl);
        } else say(words.ended);
        stopPlayback(plan.duration_us);
        updateMp4Option(buildPlan());
        return;
      }
      timeline?.position(position_us);
      if (!audioOnly) await paint(plan, position_us, {toCanvas: record});
      if (state.playing !== active) return;
      for (const clip of plan.sfx) {
        if (clip.packed || sounded.has(clip.id) || position_us < clip.start_us) continue;
        sounded.add(clip.id);
        if (record && state.playing.audioCtx && clip._buffer) {
          const source = state.playing.audioCtx.createBufferSource();
          source.buffer = clip._buffer;
          source.connect(state.playing.dest);
          source.start();
        } else if (!record) {
          const audio = new Audio(clip.url);
          audios.push(audio);
          audio.play().catch(() => {});
        }
      }
      if (state.playing === active) active.raf = requestAnimationFrame(tick);
    } catch (error) {
      if (state.playing === active) { if (record) exportStatus("failed", null, exportControl); stopPlayback(); say(words.cannot_play + (error?.message || error)); }
    } finally {
      active.busy = false;
    }
  };
  state.playing.raf = requestAnimationFrame(tick);
};

const addVisuals = (files, holds = []) => {
  const hold = $("video-hold-ms");
  for (const [index, file] of files.entries()) {
    if (!file.type.startsWith("image/")) continue;
    const url = URL.createObjectURL(file);
    const li = document.createElement("li");
    const thumb = document.createElement("img");
    thumb.decoding = "async";
    thumb.src = url;
    thumb.alt = "";
    const name = document.createElement("span");
    name.textContent = file.name;
    const ms = document.createElement("input");
    ms.className = "ui-input";
    ms.type = "number";
    ms.min = "40";
    ms.max = "20000";
    ms.step = "10";
    ms.value = holds[index] || hold.value || "1000";
    ms.setAttribute("aria-label", words.hold_of.replace("{name}", file.name));
    const remove = document.createElement("button");
    remove.className = "ui-button";
    remove.type = "button";
    remove.textContent = "⌫";
    const item = {name: file.name, file, url, image: thumb, hold: ms, row: li};
    remove.onclick = () => {
      URL.revokeObjectURL(url);
      state.visuals = state.visuals.filter(row => row !== item);
      li.remove();
      refreshPreview();
    };
    ms.addEventListener("input", refreshPreview);
    li.append(thumb, name, ms, "ms", remove);
    $("video-clips").append(li);
    state.visuals.push(item);
  }
  refreshPreview();
};

const addSfx = async files => {
  const mine=sfxImportEpoch,current=()=>mine===sfxImportEpoch&&home.isConnected&&!home.closest?.("[data-ui-view]")?.hidden;
  for (const file of files) {
    if(!current())break;
    if (!file.type.startsWith("audio/")) continue;
    const url = URL.createObjectURL(file);
    let duration = 0.5;
    try {
      duration = await new Promise((resolve, reject) => {
        const audio = new Audio();
        audio.preload = "metadata";
        audio.onloadedmetadata = () => resolve(Number.isFinite(audio.duration) ? audio.duration : 0.5);
        audio.onerror = () => reject(new Error("meta"));
        audio.src = url;
      });
    } catch { duration = 0.5; }
    if(!current()){URL.revokeObjectURL(url);break;}
    let packed=await packImportedWav(file,duration,current);
    if(!current()){URL.revokeObjectURL(url);break;}
    if(packed&&state.sfx.reduce((n,item)=>n+(item.packed?.storedBytes??0),0)+packed.storedBytes>SFX_STORE_LIMIT)packed=null;
    const li = document.createElement("li");
    const name = document.createElement("span");
    name.textContent = file.name;
    const start = document.createElement("input");
    start.className = "ui-input";
    start.type = "number";
    start.min = "0";
    start.step = "0.1";
    start.value = "0";
    start.setAttribute("aria-label", words.start_of.replace("{name}", file.name));
    const remove = document.createElement("button");
    remove.className = "ui-button";
    remove.type = "button";
    remove.textContent = "⌫";
    const item = {name: file.name, start, duration, row: li,...(packed?{packed}:{file,url})};
    if(packed)URL.revokeObjectURL(url); // the compressed item no longer keeps the original File or its URL
    remove.onclick = () => {
      if(item.url)URL.revokeObjectURL(item.url);
      if(item.packed&&state.turn&&!state.turn.record)stopPlayback();
      state.sfx = state.sfx.filter(row => row !== item);
      li.remove();
      refreshPreview();
    };
    start.addEventListener("input", refreshPreview);
    li.append(name, start, "s", remove);
    $("video-sfx-list").append(li);
    state.sfx.push(item);
  }
  refreshPreview();
};

// A file picked in the header opens its existing tab; drawing the GIF maker leaves the manuscript selected.
editor.addEventListener("change", ({target}) => {
  if(target.type!=="file"||$("motion-draw").disabled)return;
  const page=({"video-sfx-files":"sound","video-gif-files":"visual"})[target.id]??target.closest("[data-video-page]")?.dataset.videoPage;
  if(page){selectVideoPage(page);videoTabs.render()}
});
$("video-gif-files").addEventListener("change", event => {
  addVisuals([...event.target.files || []]);
  event.target.value = "";
});
$("video-sfx-files").addEventListener("change", event => {
  addSfx([...event.target.files || []]);
  event.target.value = "";
});
$("video-speech").addEventListener("input", refreshPreview);
$("video-add-annotation").addEventListener("click", () => addTextTrack("annotation"));
$("video-add-display").onclick = () => addTextTrack("display");
$("video-add-speech").onclick = () => addTextTrack("narration");
// 📝 原稿 → 🎨: each scene's heading is a 🗣️ line, its pictures 🎞 clips sharing its time, and all of them the 🎞 GIF's frames
// (named by the heading, which the GIF's 🏷 writes under each frame). The page's example was drawn at build; what is typed is
// drawn by tools/rich_markdown.py's motion in MAKIMONO's Pyodide room, booted on the first 🎨.
const script = $("motion-script"), example = script.value, room = JSON.parse(script.dataset.room);
const examples = JSON.parse(script.dataset.examples), libraryPicker = $("motion-case");
const currentSample = () => examples.indexOf(script.value);
const syncSample = () => { if (libraryPicker) libraryPicker.selectedIndex = currentSample(); };
script.addEventListener("input", syncSample);
syncSample();
let python = null;
const inRoom = async ([module, name], ...args) => {
  python ??= import("../vendor/pswb/js/async-task.js").then(async ({pythonRoom}) => {
    const booted = pythonRoom({runtime: room.pyodide, sources: room.sources, module: "makimono_pyodide"});
    await booted.boot();
    return booted;
  });
  return JSON.parse(await (await python).call("invoke_json", [module, name, JSON.stringify({args})]));
};
// Byte transfer stays at the shared provider boundary. Cache the encoded binary bodies, not their base64 expansion.
const voiceMeta=meta=>({frames:meta.frames,sampleRate:meta.sample_rate,channels:meta.channels,sampleWidth:meta.sample_width,signed:meta.signed,sampleFormat:"pcm16"});
const floatMeta=source=>({frames:source.frames,sampleRate:source.sampleRate,channels:source.channels,sampleWidth:4,signed:null,sampleFormat:"float32-scaled"});
const voiceCodec=waveformCodec(inRoom);
// Selected integer WAV only, with the same bounded typed TalkCompress receipt as vocals.
// Unsupported, over-budget or not actually smaller files keep the existing raw clip path.
const SFX_SOURCE_LIMIT=8*1024*1024,SFX_DECODE_LIMIT=32*1024*1024,SFX_STORE_LIMIT=32*1024*1024;
const sfxWavMeta=meta=>meta?.format==="wav"&&[1,2].includes(meta.channels)&&[1,2,3,4].includes(meta.sample_width)&&
  Number.isSafeInteger(meta.frames)&&meta.frames>0&&Number.isSafeInteger(meta.sample_rate)&&meta.sample_rate>=8000&&meta.sample_rate<=192000&&
  Math.ceil(meta.frames*192000/meta.sample_rate)*meta.channels*4<=SFX_DECODE_LIMIT&&typeof meta.signed==="boolean"&&meta.period_frames===null;
async function packImportedWav(file,duration,current){
  // Even the three mandatory receipt SHA strings exceed 128 bytes; tiny clips cannot win.
  if(!/\.wav$/i.test(file.name)||file.size<=128||file.size>SFX_SOURCE_LIMIT||!current())return null;
  try{
    const header=new Uint8Array(await file.slice(0,12).arrayBuffer());
    if(!current()||String.fromCharCode(...header.slice(0,4))!=="RIFF"||String.fromCharCode(...header.slice(8,12))!=="WAVE")return null;
    const raw=new Uint8Array(await file.arrayBuffer());
    if(!current()||raw.byteLength!==file.size)return null;
    const packed=await voiceCodec.pack(raw);
    if(!current()||!sfxWavMeta(packed.meta)||!packed.sourceSha256Verified||packed.sourceBytes!==raw.byteLength||
      !/^[0-9a-f]{64}$/.test(packed.sourceSha256)||!Number.isSafeInteger(packed.storedBytes)||packed.storedBytes<=0||packed.storedBytes>=file.size||
      Math.abs(duration-packed.meta.frames/packed.meta.sample_rate)>1/packed.meta.sample_rate)return null;
    return {storage:packed.storage,sourceSha256:packed.sourceSha256,sourceBytes:packed.sourceBytes,storedBytes:packed.storedBytes,meta:packed.meta};
  }catch{return null;}
}
async function restoreImportedWav(asset,context,active){
  if(!active())throw new DOMException("Audio playback stopped","AbortError");
  const restored=await voiceCodec.restore(asset.storage,{expected_source_sha256:asset.sourceSha256});
  if(!active())throw new DOMException("Audio playback stopped","AbortError");
  if(restored.source_sha256_verified!==true||restored.encoded_sha256_verified!==true||restored.source_sha256!==asset.sourceSha256||
    restored.raw.byteLength!==asset.sourceBytes||!sfxWavMeta(restored.meta)||
    !["frames","channels","sample_rate","sample_width","signed"].every(key=>restored.meta[key]===asset.meta[key]))throw Error("invalid WAV receipt");
  const raw=restored.raw,original=raw.byteOffset===0&&raw.byteLength===raw.buffer.byteLength?raw.buffer:
    raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength);
  // Browser decoding uses original WAV bytes, not a re-encoded AudioBuffer.
  const buffer=await context.decodeAudioData(original);
  if(!active())throw new DOMException("Audio playback stopped","AbortError");
  if(buffer.numberOfChannels!==asset.meta.channels||!Number.isFinite(buffer.duration)||
    Math.abs(buffer.duration-asset.meta.frames/asset.meta.sample_rate)>1/context.sampleRate+1/asset.meta.sample_rate)throw Error("invalid WAV duration");
  return buffer;
}
const narrationAssets=createSpeechAssets({
  async pack(source){
    const options=source.format==="pcm"?{sample_width:source.sampleWidth,channels:source.channels,sample_rate:source.sampleRate,signed:source.signed}:{};
    const packed=await voiceCodec.pack(source.raw,options);
    if(source.format==="opaque"&&packed.meta.format!=="opaque")throw Error("unexpected floating speech format");
    if(source.format!=="opaque"&&packed.meta.format!==source.format)throw Error("unexpected speech format");
    return {...packed,...(source.format==="opaque"?floatMeta(source):voiceMeta(packed.meta))};
  },
  async restore(storage,request){
    const {start,stop,sourceSha256,sampleFormat}=request;
    if(sampleFormat==="float32-scaled"){
      // Canonical opaque restore verifies the complete phrase. It makes no range or WAV claim.
      const decoded=await voiceCodec.restore(storage,{expected_source_sha256:sourceSha256});
      if(decoded.meta.format!=="opaque")throw Error("unexpected floating speech format");
      return {...floatMeta(request),pcm:decoded.raw,start,stop,sourceSha256:decoded.source_sha256,
        sliceSha256Verified:decoded.source_sha256_verified,encodedSha256Verified:decoded.encoded_sha256_verified,
        sourceSha256Verified:decoded.source_sha256_verified};
    }
    const decoded=await voiceCodec.restore(storage,{start,stop,expected_source_sha256:sourceSha256});
    return {...voiceMeta(decoded),pcm:decoded.pcm,start:decoded.start,stop:decoded.stop,
      sourceSha256:decoded.source_sha256,sliceSha256Verified:decoded.sliceSha256Verified,
      encodedSha256Verified:decoded.encoded_sha256_verified,sourceSha256Verified:decoded.source_sha256_verified};
  }
});
const scenesOf = async text => text === example ? JSON.parse(script.dataset.scenes) : inRoom(["rich_markdown", "motion"], text);
// 🎨 The manuscript's ``video:`` TOON block is the tracks' appearance (one set per track, 🌐 for all of them).
const lookOf = async text => text === example ? JSON.parse(script.dataset.look) : inRoom(["rich_markdown", "motion_look"], text);
const bytesOf = url => Uint8Array.from(atob(url.slice(url.indexOf(",") + 1)), ch => ch.charCodeAt(0));
const png = (canvas, name) => new Promise((done, fail) =>
  canvas.toBlob(blob => blob ? done(new File([blob], name, {type: "image/png"})) : fail(new Error("PNG")), "image/png"));
const sheet = (width, height, fill) => {
  const canvas = document.createElement("canvas");
  canvas.width = width; canvas.height = height;
  const pen = canvas.getContext("2d");
  pen.fillStyle = fill; pen.fillRect(0, 0, width, height);
  return [canvas, pen];
};
// 🖼 A GIF stays a GIF (it moves); an SVG becomes a PNG, which every image decoder (the GIF maker's included) reads.
const picture = (url, name) => {
  const type = url.slice(5, url.search(/[;,]/));   // data:image/gif;base64,… or DRAgoWing's data:image/svg+xml,…
  if (type !== "image/svg+xml") return Promise.resolve(new File([bytesOf(url)], name, {type}));
  return new Promise((done, fail) => {
    const image = new Image();
    image.onload = () => {
      const [canvas, pen] = sheet(image.naturalWidth || 640, image.naturalHeight || 360, "#fff");
      pen.drawImage(image, 0, 0, canvas.width, canvas.height);
      png(canvas, name).then(done, fail);
    };
    image.onerror = () => fail(new Error("SVG"));
    image.src = url;
  });
};
// 🖼 A ui-mock is HTML. The workshop paints that figure into a PNG frame; ascii_artist still owns the mock itself.
const mockPicture = async (markup, name) => {
  const host = document.createElement("div");
  host.style.cssText = "position:fixed;left:-10000px;top:0;width:30rem;background:#111;color:#eee";
  const parsed = new DOMParser().parseFromString(markup, "text/html");
  host.replaceChildren(...parsed.body.childNodes);
  document.body.append(host);
  try {
    const figure = host.querySelector("figure");
    const box = figure.getBoundingClientRect();
    const width = Math.max(1, Math.ceil(box.width)), height = Math.max(1, Math.ceil(box.height));
    const xml = new XMLSerializer().serializeToString(figure);
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}"><foreignObject width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml" style="background:#111;color:#eee;color-scheme:dark">${xml}</div></foreignObject></svg>`;
    const image = new Image();
    image.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    await image.decode();
    const [canvas, pen] = sheet(width * 2, height * 2, "#111");
    pen.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await png(canvas, name);
  } finally {
    host.remove();
  }
};
const drawScenes = async () => {
  $("motion-draw").disabled = true;
  if (libraryPicker) libraryPicker.disabled = true;
  say(words.drawing_scenes);
  try {
    const scenes = await scenesOf(script.value), files = [], holds = [], lines = [];
    const authored = await lookOf(script.value);
    const extras = [...look.own].filter(([id]) => extraTracks.has(id)).map(([id, appearance]) => ({id, appearance}));
    hydrateVideoAppearances({...authored, tracks: [...(authored?.tracks ?? []), ...extras]});
    syncVideoTrackChrome();
    appearancePicker?.syncFields();
    for (const [index, scene] of scenes.entries()) {
      const name = scene.caption || "#" + (index + 1), ms = scene.ms || estimateSpeechMs(name);
      const pictures = await Promise.all((scene.frames || []).map(url => picture(url, name)));
      const mocks = await Promise.all((scene.mocks || []).map((markup, index) => mockPicture(markup, name + "-" + (index + 1))));
      const made = pictures.length || mocks.length ? [...pictures, ...mocks]
        : [await png(sheet(640, 360, "#111")[0], name)];   // ⬛ a scene of words alone is its caption on black
      lines.push(`${name}|${ms}`);
      for (const file of made) { files.push(file); holds.push(Math.max(40, Math.round(ms / made.length))); }
    }
    for (const item of state.visuals) URL.revokeObjectURL(item.url);
    state.visuals = [];
    $("video-clips").replaceChildren();
    $("video-speech").value = lines.join("\n");
    addVisuals(files, holds);
    const frames = new DataTransfer(), gif = $("gif-files");
    for (const file of files) frames.items.add(file);
    gif.files = frames.files;
    $("gif-names").checked = true;
    gif.dispatchEvent(new Event("change"));
    say(words.drawn.replace("{n}", scenes.length));
  } catch (error) {
    python = null;
    say(words.undrawable + (error?.message || error));
  } finally {
    $("motion-draw").disabled = false;
    if (libraryPicker) libraryPicker.disabled = false;
  }
};
$("motion-draw").addEventListener("click", drawScenes);
libraryPicker?.addEventListener("change", event => {   // 📚 an example picked at the top becomes the 📝 原稿, drawn at once
  const index = event.target.selectedIndex;
  if (index < 0 || (currentSample() < 0 && !window.confirm(words.replace_sample))) {
    syncSample();
    return;
  }
  script.value = examples[index];
  script.dispatchEvent(new Event("input", {bubbles: true}));
  drawScenes();
});
$("video-hold-ms").addEventListener("input", refreshPreview);
const panel = $("video-archify"), host = $("video-document");
const archify = () => import("../vendor/archify-viewer.mjs");
const controls = () => {
  for (const id of ["video-play", "video-save-plan"]) $(id).hidden = !!state.source;
  $("video-play").disabled = !!state.job;
  $("video-export").disabled = !!state.job || (!!state.source && !state.story);
  updateMp4Option(buildPlan());
  $("video-diagram").disabled = !!state.job || !state.story;
  $("video-story").disabled = !!state.job || !!state.story;
  $("video-return").disabled = !!state.job;
};
const returnToTimeline = () => {
  host.replaceChildren();
  panel.hidden = true;
  state.source = state.story = null;
  controls();
  refreshPreview();
};
const showDiagram = async (source, story) => {
  if (state.job || state.playing?.record) return say(words.story_busy);
  stopPlayback();
  const job = state.job = new AbortController();
  controls();
  try {
    const {renderViewer, renderStory} = await archify();
    job.signal.throwIfAborted();
    const {diagram} = source;
    if (story) {
      const title = diagram.meta.title;
      const plan = source.story ?? {version:1, title, eyebrow:"Archify", phases:[],
        shots:speechPlan().map(clip => ({preset:"resolve", phase:-1, headline:title,
          caption:clip.text, duration:clip.duration_us / 1e6, nodes:[], edges:[], annotations:[]}))};
      if (!source.story && !plan.shots.length) return say(words.empty);
      state.story = await renderStory(host, diagram, plan);
      if (job.signal.aborted) returnToTimeline();
      job.signal.throwIfAborted();
    } else {
      renderViewer(host, diagram);
      state.story = null;
    }
    state.source = source;
    panel.hidden = false;
    say(story ? words.story_ready : words.diagram_ready);
  } catch (error) {
    say(job.signal.aborted ? words.studio_stopped : words.story_error + " " + error.message);
  } finally { state.job = null; controls(); }
};
$("video-diagram").onclick = () => showDiagram(state.source, false);
$("video-story").onclick = () => showDiagram(state.source, true);
$("video-return").onclick = () => { returnToTimeline(); say(words.studio_stopped); };
$("video-play").onclick = () => playPlan();
$("video-stop").onclick = () => {
  if (state.job) state.job.abort();
  else if (state.source) returnToTimeline();
  else { stopPlayback(); refreshPreview(); }
  say(words.studio_stopped);
};
$("video-export-mp4").onclick = async () => {
  if (state.job || state.playing?.record) return;
  try { await playPlan({record:true,format:"mp4"}); }
  catch { exportStatus("failed", null, $("video-export-mp4")); say(words.mp4_unavailable); refreshPreview(); }
};
$("video-export").onclick = async () => {
  if (state.job || state.playing?.record) return;
  const control = $("video-export");
  if (!state.source) return playPlan({record:true}).catch(error => { exportStatus("failed", null, control); say(words.no_webm + " " + error.message); });
  if (!state.story) return;
  const job = state.job = new AbortController();
  controls();
  exportStatus("doing", "0%", control); say(words.exporting);
  try {
    const {exportWebM} = await archify();
    const blob = await exportWebM(state.story, {signal:job.signal,
      onProgress:fraction=>{ if (state.job !== job || job.signal.aborted) return; const percent = Math.round(100*fraction) + "%"; exportStatus("doing", percent, control); say(words.exporting + " " + percent); }});
    job.signal.throwIfAborted();
    exported("archify-story.webm", blob, control);
  } catch (error) {
    exportStatus(job.signal.aborted ? "cancelled" : "failed", null, control); say(job.signal.aborted ? words.studio_stopped : words.no_webm + " " + error.message);
  } finally { state.job = null; controls(); }
};
$("video-annotation-gif").onclick = async () => {
  if (state.job || state.source || state.playing?.record) return;
  const control = $("video-annotation-gif");
  stopPlayback();
  const plan = voicedPlan(buildPlan({assets:true}));
  // The existing GIF maker still owns animated GIF input. Never silently flatten it here.
  if (plan.visuals.some(({file}) => file.type==="image/gif" || /[.]gif$/i.test(file.name))) return say(words.annotation_gif_animated);
  const cuts = [...new Set([0, plan.duration_us, ...plan.tracks.flatMap(track => track.id === "sfx" || extraKind(track.id)==="narration" ? [] :
    track.clips.flatMap(clip => [clip.start_us,clip.start_us+clip.duration_us]))])].sort((a,b)=>a-b);
  const small = document.createElement("canvas");
  small.width = canvas.width / 2; small.height = canvas.height / 2;
  if (cuts.length < 2 || (cuts.length-1)*small.width*small.height > 32000000 || plan.duration_us > 120000000)
    return say(words.annotation_gif_limit);
  const job = state.job = new AbortController();
  controls();
  control.disabled = true;
  exportStatus("doing", "0 / " + (cuts.length-1), control);
  try {
    const output = small.getContext("2d");
    const encoder = new globalThis.UiGif.Encoder({width:small.width,height:small.height});
    await Promise.all(state.visuals.map(({image}) => image.decode()));
    for (let i=1;i<cuts.length;i++) {
      job.signal.throwIfAborted();
      await paint(plan,cuts[i-1],{toCanvas:true});
      output.drawImage(canvas,0,0,small.width,small.height);
      encoder.add(output.getImageData(0,0,small.width,small.height),(cuts[i]-cuts[i-1])/1000);
      exportStatus("doing", i + " / " + (cuts.length-1), control);
      await new Promise(resolve => setTimeout(resolve,0));
    }
    job.signal.throwIfAborted();
    keep("motion-annotations.gif",new Blob([encoder.encode().bytes],{type:"image/gif"}));
    exportStatus("done", null, control); say(words.annotation_gif_done);
  } catch (error) {
    exportStatus(job.signal.aborted ? "cancelled" : "failed", null, control); say(job.signal.aborted ? words.studio_stopped : words.cannot_play + error.message);
  } finally {
    state.job = null;
    control.disabled = false;
    controls();
    refreshPreview();
  }
};
// 🧾 The plan is kept as a TOON original, written by Ironmate's dump_toon in the same room; JSON if the room cannot start.
$("video-save-plan").onclick = async () => {
  const btn = $("video-save-plan");
  if (btn.disabled) return;
  btn.disabled = true;
  try {
    const plan = JSON.parse(JSON.stringify(buildPlan()));   // 🧾 an unset appearance leaves no key
    // An empty lane still keeps an appearance someone set, but needs no preview track.
    for (const [id, record] of look.own) {
      if (keptAppearance(record) && !plan.tracks.some(track => track.id === id))
        plan.tracks.push({id, label: trackLabel(id), appearance: keptAppearance(record), clips: []});
    }
    if(chosenVoice("speech")!==defaultSpeechVoice.id){
      // An empty lane with its own appearance may already exist. Keep both properties on the same lane.
      const lane=plan.tracks.find(row=>row.id==="speech");
      if(lane)Object.assign(lane,ownVoice("speech"));
      else plan.tracks.push({id:"speech",label:trackLabel("speech"),...ownVoice("speech"),clips:[]});
    }
    try {
      keep("video-plan.toon", new Blob([await inRoom(["ironlib.json_structure", "dump_toon"], plan)], {type: "text/plain;charset=utf-8"}));
      say(words.saved_plan);
    } catch {
      keep("video-plan.json", new Blob([JSON.stringify(plan, null, 2)], {type: "application/json;charset=utf-8"}));
      say(words.saved_plan_json);
    }
  } finally {
    btn.disabled = false;
  }
};
const planInput=$("video-open-plan");
const planViewActive=()=>home.isConnected&&!home.closest?.("[data-ui-view]")?.hidden;
const openVideoPlan=async input=>{
  const file = input.files?.[0];
  input.value = "";
  if (!file||!planViewActive()) return;
  try {
    const text = await file.text();
    const plan = /^[{[]/.test(text.trimStart()) ? JSON.parse(text) : await inRoom(["ironlib.json_structure", "parse_toon"], text);
    if(!planViewActive())return;
    if (state.job || state.playing?.record) return say(words.story_busy);
    if (plan?.diagram_type || plan?.diagram?.diagram_type)
      return showDiagram(plan.diagram_type ? {diagram:plan} : plan, false);
    if (plan?.schema !== "portfolio-video-plan/1") throw new Error("schema");
    const savedTracks = plan.text_tracks ?? [];
    if (!Array.isArray(savedTracks) || savedTracks.length > 100) throw new Error("tracks");
    const ids = new Set();
    for (const row of savedTracks) {
      if (!row || typeof row.id !== "string" || !extraKind(row.id) || ids.has(row.id)
          || typeof row.text !== "string") throw new Error("track");
      ids.add(row.id);
    }
    for (const row of savedTracks)
      if (extraKind(row.id) === "annotation" && (!markSettings(row.annotation) || row.text.length > 256))
        throw new Error("annotation");
    // Resolve all saved voice choices before mutating any existing manuscript or UI.
    const voices=new Map();
    if(Array.isArray(plan.tracks)&&plan.tracks.some(row=>row?.voice!==undefined)){
      await ensureSpeechVoices();
      if(!planViewActive())return;
      for(const row of plan.tracks.filter(row=>row?.voice!==undefined)){
        if((row.id!=="speech"&&(!ids.has(row.id)||extraKind(row.id)!=="narration"))||
           voices.has(row.id)||!voiceById(row.voice))throw Error("voice");
        voices.set(row.id,row.voice);
      }
    }
    const speech = (plan.speech || []).map(c => `${c.text}|${Math.round(c.duration_us / 1000)}`).join("\n");
    stopPlayback();
    if (state.source) returnToTimeline();
    $("video-speech").value = speech;
    fillVoiceSelect(mainVoice,voices.get("speech")??defaultSpeechVoice.id);
    closeVideoHandwriting();
    for (const row of extraTracks.values()) row.box.remove();
    const priorPage = activeVideoPage;
    extraTracks.clear();
    ++videoTrackRevision;
    if (!fixedVideoPages.some(([id]) => id === activeVideoPage)) selectVideoPage("script");
    nextTrack = 0;
    for (const row of savedTracks) addTextTrack(extraKind(row.id), {...row,voice:voices.get(row.id)});
    if (extraTracks.has(priorPage)) selectVideoPage(priorPage, false);
    videoTabs.render();
    hydrateVideoAppearances(plan);
    syncVideoTrackChrome();
    appearancePicker?.refreshOptions();
    refreshPreview();
    say(words.restored);
  } catch {
    if(planViewActive())say(words.unreadable_plan);
  }
};
planInput.addEventListener("change",event=>openVideoPlan(event.target));

videoTabs.render();
openVideoHashTarget();
hydrateVideoAppearances(JSON.parse(script.dataset.look));
syncVideoTrackChrome();
appearancePicker?.syncFields();
refreshPreview();
// A native file picker can finish before this deferred module is bound.
// The input already owns that file; consume it exactly once through the same handler.
if(planInput.files?.length)openVideoPlan(planInput);
""".replace("VIDEO_DEFAULT_COLORS", json.dumps(VIDEO_TRACK_COLORS)).replace("VIDEO_DEFAULT_SIZES", json.dumps(VIDEO_TRACK_SIZES))


def editor_html(gif_maker: str = "", picker: str = "") -> str:
    """EDITOR_HTML in the manuscript's words (escaped; a `code` span in a note stays code, a line break in a placeholder stays one),
    with ``gif_maker`` (trusted HTML) as its own tab beside the preview."""
    from pswlib import theme as psw_theme
    from pswlib.forms import handwriting_panel_html
    from pswlib.controls import artifact_tabs_html
    text = {name: html.escape(value, quote=True).replace("\n", "&#10;") for name, value in WORDS.items()}
    for name in ("script_note", "speech_note", "sfx_note", "gif_note"):
        text[name] = re.sub(r"`([^`]+)`", r'<code translate="no">\1</code>', text[name])
    for name in ("studio_play", "studio_stop", "draw"):
        text[name+"_attrs"] = psw_theme.design_label_attrs(WORDS[name])
    scenes = _RM.motion(EXAMPLE, draw=lambda body: _RM.render_fragment(body, build_time={}))
    room = {"pyodide": _RM._module("motion_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"], "sources": [*_RM.room_addresses(), "audio/python.json"]}
    attribute = lambda value: html.escape(json.dumps(value, ensure_ascii=False, separators=(",", ":")), quote=True)
    colors = VIDEO_TRACK_COLORS
    return EDITOR_HTML.format_map(dict(text, title=html.escape(TITLE, quote=False), words=attribute(WORDS), room=attribute(room),
                                       scenes=attribute(scenes), look=attribute(_RM.motion_look(EXAMPLE)),
                                       example=html.escape(EXAMPLE, quote=False), gif_maker=gif_maker, picker=picker,
                                       track_tabs=artifact_tabs_html(label=WORDS["studio_track_choose"], rail_id="video-track-tabs", add=("video-track-add", WORDS["add_tracks"])),
                                       handwriting_panel=handwriting_panel_html(mode="text"),
                                       examples=attribute([text for _, text in EXAMPLES]),
                                       speech_color=colors["speech"], sfx_color=colors["sfx"], gif_color=colors["gif"],
                                       sfx_note_texts=attribute({"ja": WORDS["sfx_note"], "en": WORDS["sfx_note_en"]})))


def motion_document(ui) -> str:
    """Panel HTML: the studio with PySaiyanWeBoo's 🎞 GIF maker (gif.js) that 🎨 fills beside its preview, its ⏱ the clips'
    default length, with the studio module beside the card folder."""
    from pswlib import shared as _psw_shared
    from pswlib import gif as psw_gif
    from pswlib import sources as psw_sources
    from pswlib import chrome as psw_chrome, page as psw_page
    manuscript = _RM.read(MANUSCRIPT)
    layout = _RM.app_layout(manuscript, "motion", "workspace")
    if layout["workspace"] != ["preview", "tracks"]:
        raise ValueError("motion preview and tracks stay in their fixed reading order")
    design = _RM.app_design(ui, manuscript, "motion", layout["workspace"], movable=(),
                               variables=("--ui-motion-gap","--ui-motion-tracks"))
    gif = psw_gif.gif_maker_html(id="gif", filename="motion.gif", delay=1000, text_labels=True)
    # 📚 the examples, as 📄 PDF工房's pull-down at the top of the page
    library = _RM.app_data(manuscript, "motion").get("library")   # 🔰 the first row is the example the 📝 原稿 opens with
    if library and str(library[0]["case"]) != "0":
        raise ValueError("🎬 the opened example is the first, the one drawn at build")
    picker = _RM.library_picker(ui, [(str(index), name) for index, (name, _) in enumerate(EXAMPLES)], id="motion-case",
                                library=library) if EXAMPLES else ""
    maker = (f'<section data-video-page="gif-maker" data-motion-gif aria-label="{html.escape(WORDS["gif_maker"], quote=True)}" inert>'
             f'{gif}</section>')
    body = (
        f'<main class="ui-page" id="motion-design-panel"{design["root"]}>{editor_html(maker, picker + design["chooser"])}<noscript><p>{html.escape(WORDS["noscript"], quote=False)}</p></noscript></main>'
        + psw_chrome.chrome_rows_script({"settings": design["settings"]})
        + _psw_shared.classic_script(psw_sources.js_source("gif.js")) + _psw_shared.module_script(_RM.document_design_js(design, "motion-design-panel"))
        + f'<script type="module" src="/{PLAYER}"></script>'
    )
    return psw_page.render_document(title=TITLE, trusted_html=body, css=psw_sources.bundled_css() + psw_sources.css_source("artifact-tabs.css") + CSS + design["css"] + _RM.LIBRARY_PICKER_CSS)


SPEECH_FILES = (
    "openjtalk-wasm.wasm", "open_jtalk_dic_utf_8-1.11.tar.gz", "mei_normal.htsvoice",
    "LICENSE.openjtalkjs", "LICENSE.hts_engine", "LICENSE.mei_normal.htsvoice", "COPYING.open_jtalk_dic", "NOTICE",
)
# 🗣️ Written out as tools/motion/speech.mjs when the site is staged. The repository keeps no .mjs of its own.
SPEECH_MJS = r"""// 🗣️ Workshop narration as samples. Open JTalk (WASM) reads the published dictionary and the Mei voice.
const BASE = new URL("../vendor/speech/", import.meta.url);
const DIC = ["sys.dic", "matrix.bin", "char.bin", "unk.dic", "left-id.def", "right-id.def", "pos-id.def", "rewrite.def"];
let ready;

const gunzip = async buffer => {
  const stream = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
};

const untar = bytes => {
  const files = new Map();
  const decoder = new TextDecoder();
  const field = (header, start, length) => decoder.decode(header.subarray(start, start + length)).replace(/\0.*$/, "");
  for (let offset = 0; offset + 512 <= bytes.length; ) {
    const header = bytes.subarray(offset, offset + 512);
    if (header.every(byte => byte === 0)) break;
    const name = field(header, 0, 100);
    const prefix = field(header, 345, 155);
    const path = prefix ? prefix + "/" + name : name;
    const size = Number.parseInt(field(header, 124, 12).trim(), 8) || 0;
    const type = header[156];
    offset += 512;
    if (type === 0 || type === 48) files.set(path.split("/").pop(), bytes.subarray(offset, offset + size));
    offset += Math.ceil(size / 512) * 512;
  }
  return files;
};

const fetchBytes = async name => {
  const response = await fetch(new URL(name, BASE));
  if (!response.ok) throw new Error(name);
  return new Uint8Array(await response.arrayBuffer());
};

const start = async () => {
  const [{createOpenJTalkModule}, packed, voice] = await Promise.all([
    import(new URL("openjtalk-wasm-wrapper.js", BASE)),
    fetchBytes("open_jtalk_dic_utf_8-1.11.tar.gz"),
    fetchBytes("mei_normal.htsvoice"),
  ]);
  const archive = untar(await gunzip(packed));
  const files = {};
  for (const name of DIC) {
    const data = archive.get(name);
    if (!data) throw new Error(name);
    files[name] = data;
  }
  const engine = await createOpenJTalkModule({locateFile: file => new URL(file, BASE).href});
  engine.configureMemory(files, voice);
  return async text => {
    const result = engine.synthesize(text, "{}");
    if (!result?.pcm?.length || !result.sampleRate) throw new Error(text);
    // The caller owns the sample's lifetime. Do not keep a second uncompressed voice cache here.
    return {pcm: Float32Array.from(result.pcm), sampleRate: result.sampleRate};
  };
};

export const loadSpeech = () => ready ??= start();

/** The exact selected voice, text and settings identify one asset; no implicit pitch change. */
export function voiceRecipe(voice, text, speed = 1) {
  if (!voice || typeof text !== "string" || !text.trim() ||
      typeof voice.engine !== "string" || typeof voice.voice !== "string" ||
      voice.id !== voice.engine + ":" + voice.voice ||
      !Number.isFinite(speed) || speed < .25 || speed > 4 ||
      (voice.engine === "openjtalk" && (voice.voice !== "mei_normal" || speed !== 1)) ||
      !["openjtalk","mame"].includes(voice.engine)) throw new TypeError("invalid narration recipe");
  return Object.freeze({engine:voice.engine,voice:voice.voice,text,speed,pitch:false});
}
export const voiceAssetKey = recipe => JSON.stringify([recipe.engine,recipe.voice,recipe.text,recipe.speed,recipe.pitch]);

/** An explicit synthesis produces an original byte object. The shared codec, not this player, owns its storage. */
export async function synthVoiceAsset(recipe) {
  if (recipe.engine === "openjtalk" && recipe.voice === "mei_normal" && recipe.speed === 1) {
    const {pcm,sampleRate} = await (await loadSpeech())(recipe.text);
    // Open JTalk returns scaled FLOAT32 values, not integer PCM. Preserve every original bit
    // as the provider's opaque exact bytes; the existing playback normalization is unchanged.
    const raw=new Uint8Array(pcm.length*4),view=new DataView(raw.buffer);
    for(let i=0;i<pcm.length;i++){
      if(!Number.isFinite(pcm[i]))throw Error("invalid speech sample");
      view.setFloat32(4*i,pcm[i],true);
    }
    return {raw,format:"opaque",sampleFormat:"float32-scaled",frames:pcm.length,sampleRate,channels:1,sampleWidth:4,signed:null};
  }
  if (recipe.engine === "mame") {
    const {speak,voiceCatalogue} = await import("../vendor/voice.mjs");
    if(!voiceCatalogue().some(row=>row.engine===recipe.engine&&row.voice===recipe.voice&&row.wav))throw Error("voice unavailable");
    const result=await speak([[[recipe.text,null]]],{engine:recipe.engine,voice:recipe.voice,speed:recipe.speed});
    if(!result.wav?.length||!Number.isFinite(result.seconds)||result.seconds<=0)throw Error(result.refused||"speech unavailable");
    return {raw:result.wav,format:"wav",sampleFormat:"pcm16",frames:Math.round(result.seconds*24000),sampleRate:24000,channels:1,sampleWidth:2,signed:true};
  }
  throw Error("voice unavailable");
}

const checkedAsset = source => {
  const isFloat=source.format==="opaque"&&source.sampleFormat==="float32-scaled";
  const isInt=["pcm","wav"].includes(source.format)&&source.sampleFormat==="pcm16";
  if(!(source.raw instanceof Uint8Array)||!source.raw.length||!(isFloat||isInt)||
     !Number.isSafeInteger(source.frames)||source.frames<=0||!Number.isSafeInteger(source.sampleRate)||source.sampleRate<=0||
     source.channels!==1||source.sampleWidth!==(isFloat?4:2)||source.signed!==(isFloat?null:true)||
     (source.format!=="wav"&&source.raw.byteLength!==source.frames*source.sampleWidth))throw Error("invalid speech source");
  return Object.freeze({frames:source.frames,sampleRate:source.sampleRate,channels:1,
    sampleWidth:source.sampleWidth,signed:source.signed,sampleFormat:source.sampleFormat});
};

/** Session-local asset view. Only the provider-encoded object is retained between plays.
 * The provider contract is injected: no local substitute codecs, resynthesis, or playback clocks.
 * Entries are bounded by the provider's complete encoded size, including its receipt. */
export function createSpeechAssets({synthesize=synthVoiceAsset,pack,restore,maxStoredBytes=16*1024*1024}={}) {
  if(typeof synthesize!=="function"||typeof pack!=="function"||typeof restore!=="function"||
     !Number.isSafeInteger(maxStoredBytes)||maxStoredBytes<1)throw TypeError("speech asset codec required");
  const entries=new Map();let storedBytes=0;
  const checkActive=active=>{if(!active())throw new DOMException("Speech preparation stopped","AbortError")};
  const touch=(key,entry)=>{entries.delete(key);entries.set(key,entry);};
  return {
    async prepare(recipe, active=()=>true){
      checkActive(active);
      const checked=voiceRecipe({engine:recipe.engine,voice:recipe.voice,id:recipe.engine+":"+recipe.voice},recipe.text,recipe.speed);
      if(recipe.pitch!==false)throw TypeError("narration pitch is off");
      const key=voiceAssetKey(checked), old=entries.get(key);
      if(old){touch(key,old);return old;}
      let source=await synthesize(checked);checkActive(active);
      const metadata=checkedAsset(source), sourceBytes=source.raw.byteLength;
      const encoded=await pack(source);
      source=null;checkActive(active);
      if(!encoded||encoded.storage==null||!Number.isSafeInteger(encoded.storedBytes)||encoded.storedBytes<1||
         encoded.sourceBytes!==sourceBytes||encoded.sourceSha256Verified!==true||
         typeof encoded.sourceSha256!=="string"||!/^[0-9a-f]{64}$/.test(encoded.sourceSha256)||
         !Number.isSafeInteger(encoded.transportBytes)||encoded.transportBytes<encoded.storedBytes||
         !Number.isSafeInteger(encoded.identityTransportBytes)||encoded.identityTransportBytes<encoded.transportBytes||
         !Object.keys(metadata).every(name=>metadata[name]===encoded[name]))throw Error("invalid encoded speech receipt");
      if(encoded.storedBytes>maxStoredBytes)throw Error("encoded narration exceeds local cache capacity");
      // Do not retain raw, decoded PCM, AudioBuffer, or unmeasured candidate objects.
      const entry=Object.freeze({key,storage:encoded.storage,storedBytes:encoded.storedBytes,
        sourceBytes,transportBytes:encoded.transportBytes,identityTransportBytes:encoded.identityTransportBytes,sourceSha256:encoded.sourceSha256,
        ...metadata,durationUs:Math.ceil(metadata.frames*1e6/metadata.sampleRate)});
      while(storedBytes+entry.storedBytes>maxStoredBytes&&entries.size){
        const first=entries.keys().next().value;storedBytes-=entries.get(first).storedBytes;entries.delete(first);
      }
      // If overlapping explicit jobs prepared the same recipe, the latest verified bytes replace its one entry.
      if(entries.has(key)){storedBytes-=entries.get(key).storedBytes;entries.delete(key);}
      entries.set(key,entry);storedBytes+=entry.storedBytes;return entry;
    },
    async restore(entry,{start=0,stop=entry.frames,active=()=>true}={}){
      checkActive(active);
      if(!Number.isSafeInteger(start)||!Number.isSafeInteger(stop)||start<0||stop<start||stop>entry.frames)throw RangeError("speech frames");
      if(entry.sampleFormat==="float32-scaled"&&(start!==0||stop!==entry.frames))throw RangeError("opaque speech requires a whole phrase");
      const decoded=await restore(entry.storage,{start,stop,sourceSha256:entry.sourceSha256,
        frames:entry.frames,sampleRate:entry.sampleRate,channels:entry.channels,sampleWidth:entry.sampleWidth,
        signed:entry.signed,sampleFormat:entry.sampleFormat});checkActive(active);
      if(!decoded||!(decoded.pcm instanceof Uint8Array)||decoded.pcm.byteLength!==(stop-start)*entry.sampleWidth||
         decoded.start!==start||decoded.stop!==stop||decoded.sourceSha256!==entry.sourceSha256||
         decoded.encodedSha256Verified!==true||typeof decoded.sourceSha256Verified!=="boolean"||
         (start===0&&stop===entry.frames&&!decoded.sourceSha256Verified)||
         !["frames","sampleRate","channels","sampleWidth","signed","sampleFormat"].every(name=>decoded[name]===entry[name])||
         decoded.sliceSha256Verified!==true)throw Error("invalid restored speech receipt");
      checkActive(active);return decoded.pcm;
    },
    clear(){entries.clear();storedBytes=0;},
    durationOf(recipe){return entries.get(voiceAssetKey(recipe))?.durationUs??0;},
    get limit(){return maxStoredBytes;},get size(){return entries.size;},get storedBytes(){return storedBytes;}
  };
}

/** Existing AudioContext conversion, only when playback requests this exact sample span. */
export function speechPcmBuffer(context,pcm,sampleRate,sampleFormat="pcm16") {
  const isFloat=sampleFormat==="float32-scaled",width=isFloat?4:2;
  if(!(pcm instanceof Uint8Array)||!pcm.byteLength||pcm.byteLength%width||(!isFloat&&sampleFormat!=="pcm16"))throw Error("invalid speech samples");
  const buffer=context.createBuffer(1,pcm.byteLength/width,sampleRate),channel=buffer.getChannelData(0),
        view=new DataView(pcm.buffer,pcm.byteOffset,pcm.byteLength);
  for(let i=0;i<channel.length;i++){
    const value=isFloat?view.getFloat32(i*4,true):view.getInt16(i*2,true);
    if(!Number.isFinite(value))throw Error("invalid speech sample");
    channel[i]=Math.max(-1,Math.min(1,value/32768));
  }
  return buffer;
}
"""




def motion_panel(ui) -> dict[str, str | bytes]:
    """🧰 Tools maker: the #motion panel, its studio module, and the narration voice it publishes."""
    speech = ROOT / "vendor/speech"
    made: dict[str, str | bytes] = {
        PANEL: motion_document(ui), PLAYER: studio_js(), "tools/motion/speech.mjs": SPEECH_MJS,
        "tools/audio/python.json": _RM.waveform_room_bundle(),
        # The pinned wrapper is written out as .js at stage; the checkout keeps it under another suffix.
        "tools/vendor/speech/openjtalk-wasm-wrapper.js": (speech / "openjtalk-wasm-wrapper.source").read_bytes(),
    }
    for name in SPEECH_FILES:
        made["tools/vendor/speech/" + name] = (speech / name).read_bytes()
    return made
