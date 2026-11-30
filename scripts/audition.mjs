import {setCurrentItem} from "../vendor/web-ui/js/current-item.js";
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
