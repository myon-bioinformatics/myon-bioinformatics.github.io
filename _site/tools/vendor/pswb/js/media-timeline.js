const MAX_US = 86400000000, MAX_CLIPS = 512;
const TEMPLATE = "<figure class=\"ui-media-timeline\" data-ui-media-timeline data-duration-us=\"1\" data-position-us=\"0\" style=\"--ui-media-position:0.000000000000%\"><figcaption>\u30bf\u30a4\u30e0\u30e9\u30a4\u30f3</figcaption><div class=\"ui-media-axis\"><span>0 s</span><span>0.000001 s</span></div><div class=\"ui-media-track\" data-track=\"track\"><span class=\"ui-media-label\">track</span><ol class=\"ui-media-lane\" aria-label=\"track\"><li class=\"ui-media-clip\" data-clip=\"clip\" data-start-us=\"0\" data-duration-us=\"1\" style=\"left:0.000000000000%;width:100.000000000000%\" title=\"clip: 0\u20130.000001 s\" aria-label=\"clip: 0\u20130.000001 s\">clip</li></ol></div></figure>";

// The DOM template comes from media_timeline_html; this module only binds observed time and changing clip data.
export function secondsToMediaUs(seconds) {
  const us = Math.round(seconds * 1e6);
  if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0 || !Number.isSafeInteger(us))
    throw new RangeError("invalid media seconds");
  return us;
}
const integer = (value, min, max) => {
  if (!Number.isSafeInteger(value) || value < min || value > max) throw new RangeError("invalid media time");
  return value;
};
const identifier = value => {
  if (typeof value !== "string" || value.length > 80 || !/^[A-Za-z][A-Za-z0-9_-]*(?![\s\S])/.test(value))
    throw new Error("invalid media id");
  return value;
};
const labelText = value => {
  if (typeof value !== "string" || !value.trim() || [...value].length > 120 || /[\x00-\x08\x0b-\x1f]/.test(value) ||
      [...value].some(c => c.length === 1 && c.charCodeAt(0) >= 0xd800 && c.charCodeAt(0) <= 0xdfff))
    throw new Error("invalid media label");
  return value;
};
const fields = (value, keys) => value && typeof value === "object" && Object.keys(value).sort().join(",") === keys;
export function mediaTimelineSpec(tracks, duration_us) {
  integer(duration_us, 1, MAX_US);
  if (!Array.isArray(tracks) || tracks.length < 1 || tracks.length > 16) throw new Error("timeline needs 1..16 tracks");
  const ids = new Set();
  let count = 0;
  return {duration_us, tracks: tracks.map(track => {
    if (!fields(track, "clips,id,label")) throw new Error("track needs id, label, clips");
    const id = identifier(track.id), label = labelText(track.label), clipIds = new Set();
    if (ids.has(id)) throw new Error("duplicate media track");
    ids.add(id);
    if (!Array.isArray(track.clips) || (count += track.clips.length) > MAX_CLIPS) throw new Error("timeline clip limit");
    const clips = track.clips.map(clip => {
      if (!fields(clip, "duration_us,id,label,start_us")) throw new Error("clip needs id, label, start_us, duration_us");
      const id = identifier(clip.id), label = labelText(clip.label), start_us = integer(clip.start_us, 0, duration_us - 1);
      if (clipIds.has(id)) throw new Error("duplicate media clip");
      clipIds.add(id);
      return {id, label, start_us, duration_us: integer(clip.duration_us, 1, duration_us - start_us)};
    }).sort((a, b) => a.start_us - b.start_us);
    let end = 0;
    for (const clip of clips) {
      if (clip.start_us < end) throw new Error("overlapping clips need separate tracks");
      end = clip.start_us + clip.duration_us;
    }
    return {id, label, clips};
  })};
}
export function mediaAudioTrack(plan, {id = "audio", label = "音符"} = {}) {
  if (!Array.isArray(plan) || plan.length > MAX_CLIPS) throw new Error("invalid note plan");
  const clips = plan.map((note, i) => ({id: `note-${i}`,
    label: typeof note.note === "number" && Number.isFinite(note.note) && note.note > 0
      ? `${Number(note.note.toFixed(3))} Hz` : note.note,
    start_us: note.start_us, duration_us: note.duration_us}));
  return mediaTimelineSpec([{id, label, clips}], MAX_US).tracks[0];
}
export function mediaDurationUs(tracks) {
  return tracks.reduce((end, track) => track.clips.reduce((last, clip) => Math.max(last, clip.start_us + clip.duration_us), end), 0);
}
export function mediaSpanTrack(labels, starts, duration_us, {id = "sections", label = "区間"} = {}) {
  integer(duration_us, 1, MAX_US);
  if (!Array.isArray(labels) || !Array.isArray(starts) || labels.length !== starts.length || labels.length > MAX_CLIPS)
    throw new Error("invalid media spans");
  const points = starts.map(value => integer(value, 0, duration_us - 1));
  const clips = labels.map((name, i) => ({id: `span-${i}`, label: name, start_us: points[i],
    duration_us: (points[i + 1] ?? duration_us) - points[i]}));
  return mediaTimelineSpec([{id, label, clips}], duration_us).tracks[0];
}
export function createMediaTimeline(host) {
  const template = host.ownerDocument.createElement("template");
  template.innerHTML = TEMPLATE; // trusted, escaped PSWB-generated HTML; never interpolate caller text here
  const prototype = template.content.firstElementChild;
  let figure = null, duration = 0;
  const pct = (value, total) => `${value * 100 / total}%`;
  const sec = value => String(value / 1e6);
  return {
    render(tracks, duration_us, {label = "タイムライン"} = {}) {
      const spec = mediaTimelineSpec(tracks, duration_us);
      const next = prototype.cloneNode(true);
      next.querySelector("figcaption").textContent = labelText(label);
      next.dataset.durationUs = String(spec.duration_us);
      next.querySelector(".ui-media-axis span:last-child").textContent = `${sec(spec.duration_us)} s`;
      const trackTemplate = next.querySelector(".ui-media-track");
      const clipTemplate = trackTemplate.querySelector(".ui-media-clip").cloneNode(true);
      trackTemplate.remove();
      for (const track of spec.tracks) {
        const row = trackTemplate.cloneNode(true), lane = row.querySelector(".ui-media-lane");
        row.dataset.track = track.id;
        row.querySelector(".ui-media-label").textContent = track.label;
        lane.setAttribute("aria-label", track.label);
        lane.replaceChildren(...track.clips.map(clip => {
          const item = clipTemplate.cloneNode(true);
          const description = `${clip.label}: ${sec(clip.start_us)}–${sec(clip.start_us + clip.duration_us)} s`;
          item.dataset.clip = clip.id;
          item.dataset.startUs = String(clip.start_us);
          item.dataset.durationUs = String(clip.duration_us);
          item.textContent = clip.label;
          item.title = description;
          item.setAttribute("aria-label", description);
          item.style.left = pct(clip.start_us, spec.duration_us);
          item.style.width = pct(clip.duration_us, spec.duration_us);
          return item;
        }));
        next.append(row);
      }
      host.replaceChildren(next);
      figure = next;
      duration = spec.duration_us;
      host.hidden = false;
    },
    position(position_us) {
      if (!figure) return;
      const value = position_us === null ? 0 : Math.min(integer(position_us, 0, Number.MAX_SAFE_INTEGER), duration);
      figure.dataset.positionUs = String(value);
      figure.style.setProperty("--ui-media-position", pct(value, duration));
    },
    clear() {
      host.replaceChildren();
      host.hidden = true;
      figure = null;
      duration = 0;
    },
  };
}
