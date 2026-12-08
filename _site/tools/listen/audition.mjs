import {setCurrentItem} from "../vendor/pswb/js/current-item.js";
import "../vendor/pswb/js/records.js";
import {arrangeSong, audioPlan, planSong} from "../vendor/ironmate/music_plan.mjs";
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

if (document.querySelector("[data-music-editor]")) {
  const $ = id => document.getElementById(id);
  $("song-melody").onclick = () => {
    stop();
    if (!$("song-bpm").reportValidity()) return;
    const report = text => { $("song-status").textContent = text; };
    try {
      const notes = audioPlan($("song-notes").value, Number($("song-bpm").value), Number($("song-unit").value));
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
      const {notes, starts_us} = planSong(parts, key, bpm);
      document.dispatchEvent(new CustomEvent("studio-audio-play", { detail: {
        notes,
        sections: {labels: parts.map(part => part.name), starts_us},
        report: text => { $("song-status").textContent = text; },
        position: positionUs => setCurrentItem(songSections, positionUs === null ? null : starts_us.findLastIndex(start => start <= positionUs)),
      } }));
    } catch (err) { $("song-status").textContent = err.message; }
  };
}
