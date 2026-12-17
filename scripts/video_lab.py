"""🎬 動画工房: speech / SFX / GIF tracks on one media timeline, preview, and optional WebM export.

Reuses PySaiyanWeBoo's relative media timeline (integer microseconds) for display. Playback and
WebM capture use standard Web APIs in the panel module (``tools/video/studio.mjs``). Sound controls
and 🔍 intermediate plan JSON sit together so a later rich-Markdown rewrite of the music studio can
share the same grouping.
"""
from __future__ import annotations

import html
import json
import re
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANUSCRIPT = "docs/tool-video.md"
# 📝 What the panel and its module say is the manuscript's (its app: video fence), read with the site's rich Markdown.
TITLE, WORDS, _ = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))["app_words"]((ROOT / MANUSCRIPT).read_text(encoding="utf-8"), "video")
SCRIPT_WORDS = ("speech", "sfx", "gif", "captions", "timeline", "no_timeline", "empty", "exporting", "playing", "no_webm", "saved_webm",
                "ended", "cannot_play", "hold_of", "start_of", "stopped", "saved_plan", "restored", "unreadable_plan",
                "story_error", "story_ready", "diagram_ready", "story_busy")   # 🎬 the module's
PANEL = "tools/#video"
PLAYER = "tools/video/studio.mjs"

CSS = """
#video-lab{min-width:0;margin:auto}
[data-video-workspace]{align-items:start}[data-video-workspace]>*{min-width:0}
#video-lab *{box-sizing:border-box}
#video-stage{position:relative;width:min(100%,22.5rem);aspect-ratio:9/16;margin:0 auto 1rem;border:1px solid var(--ui-border);border-radius:8px;background:#111;overflow:hidden}
@media(max-width:600px){#video-stage{width:min(100%,22.5rem,23.625vh)}}
#video-stage img,#video-stage canvas{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:#111}
#video-caption{position:absolute;left:0;right:0;bottom:0;margin:0;padding:.75rem 1rem;color:#fff;text-align:center;font:600 1rem/1.35 Meiryo,メイリオ,sans-serif;text-shadow:0 1px 2px #000;background:linear-gradient(transparent,rgba(0,0,0,.65))}
#video-lab fieldset{margin:.75rem 0;padding:.75rem;border:1px solid var(--ui-border);border-radius:8px}
#video-lab textarea,#video-lab input[type=text]{width:100%}
#video-lab input[type=number]{width:min(8rem,100%)}
#video-clips{list-style:none;margin:.5rem 0 0;padding:0;display:grid;gap:.35rem}
#video-clips li{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;padding:.35rem .5rem;border:1px solid var(--ui-border);border-radius:6px}
#video-clips img{width:2.5rem;height:2.5rem;object-fit:cover;border-radius:4px;background:#222}
#video-layer-view{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%;max-height:24rem;overflow:auto;padding:12px;border:1px solid var(--ui-border);border-radius:8px}
#video-timeline:empty,#video-archify:not([hidden]) ~ :is(#video-timeline,[data-video-workspace],#video-layer-view){display:none}
#video-stage:has(>img[hidden]):has(>canvas[hidden]){width:100%;aspect-ratio:auto;min-height:5rem;display:grid;align-items:center}
#video-stage:has(>img[hidden]):has(>canvas[hidden]) #video-caption{position:relative;background:none}
"""

EDITOR_HTML = """
<section id="video-lab" class="ui-panel" data-video-editor data-ui-records data-words="{words}">
  <h1>{title}</h1>
  <div class="ui-studio-row" id="video-transport">
    <button class="ui-button" type="button" id="video-play">{play}</button>
    <button class="ui-button" type="button" id="video-stop">{stop}</button>
    <button class="ui-button" type="button" id="video-export" data-chrome-io="{export_io}" title="{export_tip}">{export}</button>
    <button class="ui-button" type="button" id="video-save-plan" data-chrome-io="{save_plan_io}" title="{save_plan_tip}">{save_plan}</button>
    <label class="ui-button" title="{open_plan_io}">{open_plan}<input type="file" id="video-open-plan" accept="application/json,.json" hidden data-chrome-io="{open_plan_io}"></label>
  </div>
  <p class="ui-status" id="video-status" role="status">{ready}</p>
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
  <div class="ui-grid" data-video-workspace>
    <section data-video-preview aria-label="{preview}">
  <div id="video-stage" aria-label="{stage}">
    <img id="video-frame" alt="" decoding="async" hidden>
    <canvas id="video-canvas" width="720" height="1280" hidden></canvas>
    <p id="video-caption" hidden></p>
  </div>
  <label class="ui-field"><span>{layers}</span>
    <select class="ui-input" id="video-layer">
      <option value="">{layer_done}</option>
      <option value="plan">{layer_plan}</option>
      <option value="tracks">{layer_tracks}</option>
    </select>
  </label>
  <pre id="video-layer-view" tabindex="0" data-chrome-copy="{layers}" hidden></pre>
    </section>
    <section data-video-tracks aria-label="{tracks}">
  <details class="ui-panel" open data-video-sound>
    <summary>{sound}</summary>
    <fieldset class="ui-field" data-video-track="speech">
      <legend>{speech}</legend>
      <p class="ui-muted">{speech_note}</p>
      <textarea class="ui-input" id="video-speech" data-ui-draft="portfolio-video-speech" rows="5" autocomplete="off" autocapitalize="sentences" placeholder="{speech_example}">{speech_example}</textarea>
    </fieldset>
    <fieldset class="ui-field" data-video-track="sfx">
      <legend>{sfx}</legend>
      <p class="ui-muted">{sfx_note}</p>
      <div class="ui-studio-row">
        <label class="ui-button">{sfx_open}<input type="file" id="video-sfx-files" accept="audio/*" multiple hidden data-chrome-io="{sfx_io}"></label>
      </div>
      <ul id="video-sfx-list" class="ui-current-items" aria-label="{sfx_list}"></ul>
    </fieldset>
  </details>
  <details class="ui-panel" open data-video-visual>
    <summary>{visual}</summary>
    <fieldset class="ui-field" data-video-track="gif">
      <legend>{gif}</legend>
      <p class="ui-muted">{gif_note}</p>
      <div class="ui-studio-row">
        <label class="ui-button">{gif_open}<input type="file" id="video-gif-files" accept="image/*,.gif" multiple hidden data-chrome-io="{gif_io}"></label>
        <label>{hold} <input class="ui-input" type="number" id="video-hold-ms" data-ui-draft="portfolio-video-hold-ms" value="1000" min="40" max="20000" step="10" required> ms</label>
      </div>
      <ul id="video-clips" aria-label="{clips}"></ul>
    </fieldset>
  </details>
    </section>
  </div>
</section>
"""


def studio_js() -> str:
    """Browser module: one observed clock for speech, SFX, GIF holds, timeline, and optional WebM."""
    return r"""import {createMediaTimeline, mediaDurationUs, mediaSpanTrack, secondsToMediaUs} from "../vendor/pswb/js/media-timeline.js";
import "../vendor/pswb/js/records.js";

const $ = id => document.getElementById(id);
const editor = document.querySelector("[data-video-editor]");
if (!editor) throw new Error("video editor missing");
const words = JSON.parse(editor.dataset.words);   // 📝 docs/tool-video.md

const status = $("video-status");
const say = text => { status.textContent = text; };
const timelineHost = $("video-timeline");
const timeline = timelineHost && createMediaTimeline(timelineHost);
const frame = $("video-frame");
const canvas = $("video-canvas");
const caption = $("video-caption");
const layerView = $("video-layer-view");
const ctx = canvas.getContext("2d", {alpha: false});

const state = {visuals: [], sfx: [], playing: null, source: null, story: null, job: null};

const estimateSpeechMs = text => Math.min(20000, Math.max(700, Math.round([...text].length * 90)));

const speechLines = () => $("video-speech").value.split(/\r?\n/).map(line => line.trim()).filter(Boolean).map(line => {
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

const speechPlan = () => {
  let start = 0;
  return speechLines().map((row, index) => {
    const clip = {id: "speech-" + index, label: row.text.slice(0, 24) || ("phrase-" + (index + 1)), text: row.text, start_us: start * 1000, duration_us: row.duration_ms * 1000};
    start += row.duration_ms;
    return clip;
  });
};

const sfxPlan = () => state.sfx.map((item, index) => {
  const start_s = Math.max(0, Number(item.start?.value) || 0);
  const duration_ms = Math.max(40, Math.round((item.duration || 0.5) * 1000));
  return {id: "sfx-" + index, label: item.name || ("sfx-" + (index + 1)), start_us: Math.round(start_s * 1e6), duration_us: duration_ms * 1000, url: item.url, file: item.file};
});

const buildPlan = () => {
  const speech = speechPlan();
  const visuals = visualPlan();
  const sfx = sfxPlan();
  const tracks = [];
  if (speech.length) tracks.push({id: "speech", label: words.speech, clips: speech.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us}))});
  if (sfx.length) tracks.push({id: "sfx", label: words.sfx, clips: sfx.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us}))});
  if (visuals.length) tracks.push({id: "gif", label: words.gif, clips: visuals.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us}))});
  const duration_us = Math.max(mediaDurationUs(tracks), ...[...speech, ...sfx, ...visuals].map(c => c.start_us + c.duration_us), 0);
  return {schema: "portfolio-video-plan/1", duration_us, speech, sfx: sfx.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us})), visuals: visuals.map(({id, label, start_us, duration_us}) => ({id, label, start_us, duration_us})), tracks};
};

const keep = (name, blob) => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};

const showLayer = () => {
  const kind = $("video-layer").value;
  if (!kind) { layerView.hidden = true; layerView.textContent = ""; return; }
  const plan = buildPlan();
  layerView.hidden = false;
  layerView.textContent = kind === "tracks"
    ? plan.tracks.map(track => `${track.label}: ${track.clips.length} clips`).join("\n") + `\nduration_us=${plan.duration_us}`
    : JSON.stringify(plan, null, 2);
};

const activeClip = (clips, position_us) => clips.find(c => c.start_us <= position_us && position_us < c.start_us + c.duration_us) || null;
const heldClip = (clips, position_us) => activeClip(clips, position_us) || (clips.length && position_us >= clips.at(-1).start_us ? clips.at(-1) : null);

const paint = async (plan, position_us, {toCanvas = false} = {}) => {
  const visual = heldClip(plan.visuals, position_us);
  const spoken = activeClip(plan.speech, position_us);
  caption.hidden = !spoken;
  caption.textContent = spoken?.text || "";
  if (!visual) {
    frame.hidden = true;
    canvas.hidden = !toCanvas;
    if (toCanvas) {
      ctx.fillStyle = "#111";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      if (spoken) {
        ctx.fillStyle = "#fff";
        ctx.font = "600 36px Meiryo,メイリオ,sans-serif";
        ctx.textAlign = "center";
        wrapText(spoken.text, canvas.width / 2, canvas.height - 80, canvas.width - 80, 44);
      }
    }
    return;
  }
  if (!toCanvas) {
    canvas.hidden = true;
    frame.hidden = false;
    if (frame.src !== visual.url) frame.src = visual.url;
    return;
  }
  frame.hidden = true;
  canvas.hidden = false;
  ctx.fillStyle = "#111";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  const image = visual.image?.complete ? visual.image : null;
  if (image && image.naturalWidth) {
    const scale = Math.min(canvas.width / image.naturalWidth, canvas.height / image.naturalHeight);
    const w = image.naturalWidth * scale, h = image.naturalHeight * scale;
    ctx.drawImage(image, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
  }
  if (spoken) {
    ctx.fillStyle = "rgba(0,0,0,.55)";
    ctx.fillRect(0, canvas.height - 160, canvas.width, 160);
    ctx.fillStyle = "#fff";
    ctx.font = "600 36px Meiryo,メイリオ,sans-serif";
    ctx.textAlign = "center";
    wrapText(spoken.text, canvas.width / 2, canvas.height - 90, canvas.width - 80, 44);
  }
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
};

const stopPlayback = (position_us = null) => {
  if (state.playing?.raf) cancelAnimationFrame(state.playing.raf);
  for (const audio of state.playing?.audios || []) { try { audio.pause(); } catch {} }
  try { speechSynthesis.cancel(); } catch {}
  state.playing = null;
  timeline?.position(position_us);
};

const renderTimeline = plan => {
  if (!timeline) return;
  try {
    timelineHost.hidden = !plan.tracks.length;
    if (!plan.tracks.length) { timeline.clear(); return; }
    const tracks = [...plan.tracks];
    if (plan.speech.length) {
      tracks.unshift(mediaSpanTrack(plan.speech.map(c => c.label), plan.speech.map(c => c.start_us), plan.duration_us, {id: "captions", label: words.captions}));
    }
    timeline.render(tracks, plan.duration_us, {label: words.timeline});
  } catch (error) {
    timeline.clear();
    say(words.no_timeline + error.message);
  }
};

// Keep the displayed plan live while idle; during playback its immutable snapshot drives all lanes.
const refreshPreview = () => {
  showLayer();
  if (state.playing) return;
  const plan = buildPlan();
  renderTimeline(plan);
  paint(plan, 0);
};

const playPlan = async ({record = false} = {}) => {
  stopPlayback();
  const plan = buildPlan();
  showLayer();
  if (!plan.duration_us) return say(words.empty);
  renderTimeline(plan);
  const started = performance.now();
  const audios = [];
  const spoken = new Set();
  const sounded = new Set();
  let stream, recorder, chunks = [];
  if (record) {
    canvas.hidden = false;
    frame.hidden = true;
    await paint(plan, 0, {toCanvas: true});
    const fps = 30;
    stream = canvas.captureStream(fps);
    let audioCtx, dest;
    if (plan.sfx.length) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      audioCtx = new AudioCtx();
      if (audioCtx.state === "suspended") await audioCtx.resume();
      dest = audioCtx.createMediaStreamDestination();
      for (const clip of plan.sfx) {
        try {
          const buffer = await audioCtx.decodeAudioData(await (await fetch(clip.url)).arrayBuffer());
          clip._buffer = buffer;
        } catch {}
      }
      const audioTrack = dest.stream.getAudioTracks()[0];
      if (audioTrack) stream.addTrack(audioTrack);
    }
    const mime = (plan.sfx.length
      ? ["video/webm;codecs=vp8,opus", "video/webm;codecs=vp9,opus", "video/webm"]
      : ["video/webm;codecs=vp8", "video/webm;codecs=vp9", "video/webm"])
      .find(type => MediaRecorder.isTypeSupported(type)) || "";
    recorder = mime ? new MediaRecorder(stream, {mimeType: mime, videoBitsPerSecond: 2_500_000})
      : new MediaRecorder(stream, {videoBitsPerSecond: 2_500_000});
    recorder.ondataavailable = event => { if (event.data?.size) chunks.push(event.data); };
    const done = new Promise(resolve => { recorder.onstop = () => resolve(new Blob(chunks, {type: recorder.mimeType || "video/webm"})); });
    recorder.start(50);
    state.playing = {raf: 0, audios, recorder, audioCtx, dest, done, record: true, plan};
    say(words.exporting);
  } else {
    state.playing = {raf: 0, audios, record: false, plan};
    say(words.playing);
  }

  const tick = async now => {
    if (!state.playing || state.playing.busy) return;
    state.playing.busy = true;
    try {
      const elapsed = now - started;
      const position_us = secondsToMediaUs(elapsed / 1000);
      if (position_us >= plan.duration_us) {
        timeline?.position(plan.duration_us);
        await paint(plan, Math.max(0, plan.duration_us - 1), {toCanvas: record});
        if (record && recorder?.state === "recording") {
          try { recorder.requestData(); } catch {}
          await new Promise(resolve => setTimeout(resolve, 120));
          recorder.stop();
          const blob = await state.playing.done;
          try { state.playing.audioCtx.close(); } catch {}
          if (!blob.size) say(words.no_webm);
          else { keep("video-kobo.webm", blob); say(words.saved_webm); }
        } else say(words.ended);
        stopPlayback(plan.duration_us);
        return;
      }
      timeline?.position(position_us);
      await paint(plan, position_us, {toCanvas: record});
      for (const clip of plan.speech) {
        if (spoken.has(clip.id) || position_us < clip.start_us || position_us >= clip.start_us + clip.duration_us) continue;
        spoken.add(clip.id);
        if (!record && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window) {
          try {
            const utter = new SpeechSynthesisUtterance(clip.text);
            utter.lang = /[ぁ-んァ-ン一-龯]/.test(clip.text) ? "ja-JP" : "en-US";
            speechSynthesis.speak(utter);
          } catch {}  // optional platform TTS must not stop the shared visual clock
        }
      }
      for (const clip of plan.sfx) {
        if (sounded.has(clip.id) || position_us < clip.start_us) continue;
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
      if (state.playing) state.playing.raf = requestAnimationFrame(tick);
    } catch (error) {
      stopPlayback();
      say(words.cannot_play + (error?.message || error));
    } finally {
      if (state.playing) state.playing.busy = false;
    }
  };
  state.playing.raf = requestAnimationFrame(tick);
};

const addVisuals = files => {
  const hold = $("video-hold-ms");
  for (const file of files) {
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
    ms.value = hold.value || "1000";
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
    li.append(thumb, name, ms, remove);
    $("video-clips").append(li);
    state.visuals.push(item);
  }
  refreshPreview();
};

const addSfx = async files => {
  for (const file of files) {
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
    const item = {name: file.name, file, url, start, duration, row: li};
    remove.onclick = () => {
      URL.revokeObjectURL(url);
      state.sfx = state.sfx.filter(row => row !== item);
      li.remove();
      refreshPreview();
    };
    start.addEventListener("input", refreshPreview);
    li.append(name, start, remove);
    $("video-sfx-list").append(li);
    state.sfx.push(item);
  }
  refreshPreview();
};

$("video-gif-files").addEventListener("change", event => {
  addVisuals([...event.target.files || []]);
  event.target.value = "";
});
$("video-sfx-files").addEventListener("change", event => {
  addSfx([...event.target.files || []]);
  event.target.value = "";
});
$("video-speech").addEventListener("input", refreshPreview);
$("video-hold-ms").addEventListener("input", refreshPreview);
$("video-layer").addEventListener("change", showLayer);
const panel = $("video-archify"), host = $("video-document");
const archify = () => import("../vendor/archify-viewer.mjs");
const controls = () => {
  for (const id of ["video-play", "video-save-plan"]) $(id).hidden = !!state.source;
  $("video-play").disabled = !!state.job;
  $("video-export").disabled = !!state.job || (!!state.source && !state.story);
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
    say(job.signal.aborted ? words.stopped : words.story_error + " " + error.message);
  } finally { state.job = null; controls(); }
};
$("video-diagram").onclick = () => showDiagram(state.source, false);
$("video-story").onclick = () => showDiagram(state.source, true);
$("video-return").onclick = () => { returnToTimeline(); say(words.stopped); };
$("video-play").onclick = () => playPlan();
$("video-stop").onclick = () => {
  if (state.job) state.job.abort();
  else if (state.source) returnToTimeline();
  else { stopPlayback(); refreshPreview(); }
  say(words.stopped);
};
$("video-export").onclick = async () => {
  if (state.job) return;
  if (!state.source) return playPlan({record:true});
  if (!state.story) return;
  const job = state.job = new AbortController();
  controls();
  say(words.exporting);
  try {
    const {exportWebM} = await archify();
    const blob = await exportWebM(state.story, {signal:job.signal,
      onProgress:fraction=>say(words.exporting + " " + Math.round(100*fraction) + "%")});
    job.signal.throwIfAborted();
    keep("archify-story.webm", blob);
    say(words.saved_webm);
  } catch (error) {
    say(job.signal.aborted ? words.stopped : words.no_webm + " " + error.message);
  } finally { state.job = null; controls(); }
};
$("video-save-plan").onclick = () => {
  const plan = buildPlan();
  keep("video-plan.json", new Blob([JSON.stringify(plan, null, 2)], {type: "application/json"}));
  say(words.saved_plan);
};
$("video-open-plan").addEventListener("change", async event => {
  const file = event.target.files?.[0];
  event.target.value = "";
  if (!file) return;
  try {
    const plan = JSON.parse(await file.text());
    if (state.job || state.playing?.record) return say(words.story_busy);
    if (plan?.diagram_type || plan?.diagram?.diagram_type)
      return showDiagram(plan.diagram_type ? {diagram:plan} : plan, false);
    if (plan?.schema !== "portfolio-video-plan/1") throw new Error("schema");
    if (state.source) returnToTimeline();
    $("video-speech").value = (plan.speech || []).map(c => `${c.text}|${Math.round(c.duration_us / 1000)}`).join("\n");
    refreshPreview();
    say(words.restored);
  } catch {
    say(words.unreadable_plan);
  }
});

refreshPreview();
"""


def editor_html() -> str:
    """EDITOR_HTML in the manuscript's words (escaped; a `code` span in a note stays code, a line break in a placeholder stays one)."""
    text = {name: html.escape(value, quote=True).replace("\n", "&#10;") for name, value in WORDS.items()}
    for name in ("speech_note", "sfx_note", "gif_note"):
        text[name] = re.sub(r"`([^`]+)`", r'<code translate="no">\1</code>', text[name])
    said = {name: WORDS[name] for name in SCRIPT_WORDS}
    return EDITOR_HTML.format_map(dict(text, title=html.escape(TITLE, quote=False), words=html.escape(json.dumps(said, ensure_ascii=False), quote=True)))


def video_document(ui) -> str:
    """Panel HTML with the studio module beside the card folder."""
    body = (
        f'<main class="ui-page">{editor_html()}<noscript><p>{html.escape(WORDS["noscript"], quote=False)}</p></noscript></main>'
        f'<script type="module" src="/{PLAYER}"></script>'
    )
    return ui.render_document(title=TITLE, trusted_html=body, css=ui.bundled_css() + CSS)


def video_panel(ui) -> dict[str, str]:
    """🧰 Tools maker: the #video panel and its studio module."""
    return {PANEL: video_document(ui), PLAYER: studio_js()}
