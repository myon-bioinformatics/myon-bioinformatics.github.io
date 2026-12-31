"""🎵 The composer in the listen panel (listen_lab.py listen_document): its editor, its player and its song model."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts.cli_support import load_module

music = load_module("portfolio_publish_composition", "scripts/publish_composition.py")



def listen_page():
    """The listen panel's page from its <main> on (its CSS names the same things), with no clip made or played."""
    import pysaiyanweboo as ui
    from scripts import listen_lab
    page = listen_lab.listen_document(ui, {"rate": 8000, "clips": []}).encode()
    return page[page.index(b"<main"):]


class CompositionMountTests(unittest.TestCase):
    def test_publish_cli_does_not_import_the_composer_provider(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-S", "scripts/publish_composition.py", directory],
                cwd=root, check=True, capture_output=True, text=True,
            )
        self.assertIn("the composer is not staged", result.stdout)

    def test_the_music_view_keeps_one_composer_and_player(self):
        doc = listen_page()
        self.assertEqual(doc.count(b'data-music-editor'), 1)
        self.assertLess(doc.index(b'data-music-editor'), doc.index(b'listen-preview'))
        self.assertLess(doc.index(b'/' + music.PLAYER.encode()), doc.index(b'</body>'))
        self.assertNotIn(b'workbench-shell', doc)                               # nothing of the Slide Studio is read
        self.assertNotIn(b'model.js', doc)
        self.assertEqual(doc.count(b'id="song-timeline"'), 1)
        self.assertIn(b'id="song-timeline" hidden', doc)
        self.assertIn('pswb/js/media-timeline.js', music.audition_js('https://runtime.example/pyodide/'))
        self.assertEqual(music.audition_js('https://runtime.example/pyodide/').count('createAudioPlayer('), 1)
        player = music.audition_js('https://runtime.example/pyodide/')
        self.assertIn("appearanceFontCss", player)
        self.assertIn("node.style.fontFamily = family", player)
        self.assertIn('node.style.removeProperty("font-weight")', player)
        self.assertNotIn("node.style.font = font", player)
        self.assertIn("[data-track-name], [data-track-notes], .ui-media-label, .ui-media-clip", player)
        self.assertNotIn('requestAnimationFrame(', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('detail.notes.map(', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('note.start_us / 1e6', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('note.pitch ?? note.hz', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('return await python("song_toon", "track_plan", ', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn(b"<textarea class=\"ui-input\" data-track", doc)   # 🎼 notes are rows, entered with keys and shown as chips: no text to type
        self.assertEqual(doc.count(b" data-track-notes "), len(music.song()['tracks']))
        self.assertIn(b'id="song-key-down"', doc)                              # 🎚 a semitone down or up moves the key
        self.assertIn(b'id="song-key-up"', doc)
        self.assertLess(doc.index(b'id="song-key"'), doc.index(b'id="song-key-down"'))
        self.assertLess(doc.index(b'id="song-key-up"'), doc.index(b'id="song-bpm"'))
        self.assertNotIn('chord_plan', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('starts.map(secondsToMediaUs)', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn('secondsToMediaUs(note.', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'class="listen-piano"', doc)
        self.assertEqual(doc.count(b'class="listen-piano-white"'), 7)
        self.assertEqual(doc.count(b'class="listen-piano-black"'), 5)
        self.assertIn(b'id="song-key-stamp"', doc)
        self.assertIn(b'data-cochlea-panel', doc)
        self.assertIn(b'id="song-cochlea-canvas"', doc)
        self.assertIn(b'id="song-cochlea-mic"', doc)
        self.assertIn(b'id="song-cochlea-python"', doc)
        self.assertIn('const playKey = ', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('AudioContext', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('invokePython("ssislib.signal", "cochlear_response"', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('args: [samples], kwargs: {rate, channels: 16, low_hz: 100, high_hz: 3800}', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('box?.querySelector("[data-track-octave]")', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('box?.querySelector("[data-track-voice]")', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('toneSynths.get(synthKey)', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'data-xy-panel', doc)
        self.assertIn(b'id="song-sample-rec"', doc)
        self.assertIn(b'id="song-sample-use"', doc)
        self.assertIn(b'id="song-xy-pad"', doc)
        self.assertIn(b'id="song-xy-mode"', doc)
        self.assertIn('MediaRecorder', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('createBiquadFilter', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn(b'data-soundtest-panel', doc)
        self.assertIn(b'id="song-test-left"', doc)
        self.assertIn(b'id="song-test-right"', doc)
        self.assertIn(b'id="song-test-sweep"', doc)
        self.assertIn(b'id="song-test-mic"', doc)
        self.assertIn('createStereoPanner', music.audition_js('https://runtime.example/pyodide/'))
        self.assertNotIn(b'song-transpose-apply', doc)                         # 🎼 a song moves by its key; a track by whole octaves
        self.assertNotIn('transpose_text', music.audition_js('https://runtime.example/pyodide/'))
        self.assertRegex(doc, rb'data-track-octave [^>]*value="0" min="-2" max="2"')
        self.assertIn(b'id="song-sample-track" disabled', doc)                 # 🎙 nothing to add until something is recorded
        self.assertIn(b'id="song-pc-keys"', doc)
        self.assertIn(b'id="song-pc-bind"', doc)
        self.assertIn(b'id="song-pc-keys" checked', doc)                       # ⌨️ the number row plays from the start
        self.assertIn(b'<input type="checkbox" switch id="song-key-stamp">', doc)   # ✍️ off to start with: the keypad is folded
        self.assertEqual(doc.count(b'<dt><kbd>'), len(music.PC_KEYS))
        self.assertNotIn('KeyA', music.audition_js('https://runtime.example/pyodide/'))
        self.assertIn('KEY_MAP_STORAGE', music.audition_js('https://runtime.example/pyodide/'))
        self.assertRegex(doc, rb'<textarea [^>]*id="song-lyrics"[^>]*placeholder="[^"]+"')
        for status_id in ("song-status", "song-cochlea-status", "song-sample-status",
                          "song-xy-status", "song-soundtest-status"):
            self.assertIn(f'id="{status_id}" role="status"'.encode(), doc)
        self.assertEqual(doc.count(b'data-track-input'), len(music.song()['tracks']))
        self.assertEqual(doc.count(b'data-track-solo'), len(music.song()['tracks']))
        self.assertEqual(doc.count(b'data-track-mute'), len(music.song()['tracks']))
        self.assertEqual(doc.count(b'data-track-now'), len(music.song()['tracks']))
        for marker, emoji, label in (
            (b'data-track-chords', '🎹', music.WORDS['song_chords_label']),
            (b'data-track-loop', '🔁', music.WORDS['song_loop_label']),
            (b'data-track-solo', '🎧', music.WORDS['song_solo_label']),
            (b'data-track-mute', '🔇', music.WORDS['song_mute_label']),
        ):
            self.assertEqual(
                len(re.findall(marker + rb'[^>]*> ' + f'{emoji} {label}</label>'.encode(), doc)),
                len(music.song()['tracks']),
            )
        self.assertIn(f'> 🔁 {music.WORDS["song_repeat_label"]}</label>'.encode(), doc)
        js = music.audition_js('https://runtime.example/pyodide/')
        self.assertIn('allRows.some(row => row.solo)', js)
        self.assertIn('words.song_all_muted', js)
        self.assertIn('resetNow()', js)
        self.assertIn(b'id="song-channel"', doc)
        self.assertIn(b'id="song-pad"', doc)
        self.assertIn(b'id="song-pad-family"', doc)
        self.assertIn(b'id="song-pad-assign"', doc)
        self.assertIn('const PAD_SLOTS = 1024;', js)
        self.assertIn('buildSoundPads(receipt.voices)', js)
        self.assertIn(b'id="song-pad-register"', doc)
        self.assertIn(b'data-song-pad-sampler', doc)
        self.assertLess(doc.index(b'id="song-pad-register"'), doc.index(b'data-xy-panel'))
        # 🗂️ the core stays in sight (basics, tracks, the ✍️ ⌨️ switches); 🎹 the keypad, 🎛 pads, 🎨 look and 📝 lyrics fold after it, closed, each with its controls inside
        folds = re.findall(rb'<details class="ui-panel listen-fold" id="([a-z-]+)"(?: name="listen-tools")? data-[a-z]+-panel>(.*?)</details>', doc, re.S)
        self.assertEqual([name for name, _ in folds], [b"song-keys-fold", b"song-pads", b"song-look", b"song-lyrics-fold"])
        for (_, body), inside in zip(folds, ((b'id="song-keys"', b'class="listen-piano"', b'data-token="vii"', b'id="song-octave"', b'id="song-unit"', b'id="song-ending"'),
                                             (b'id="song-channel"', b'id="song-pad"', b'id="song-pad-assign"', b'id="song-sample-rec"', b'id="song-pad-register"', b'id="song-sample-track"', b'id="song-pad-status"'),
                                             (b"data-song-appearance-host",), (b'id="song-lyrics"', b'id="song-lyrics-note"'))):
            for mark in inside:
                self.assertIn(mark, body)
        for outside in (b'id="song-key-stamp"', b'id="song-pc-keys"', b'id="song-pc-bind"'):   # reachable with the keypad folded
            self.assertLess(doc.index(outside), doc.index(b'id="song-keys-fold"'))
        # 🗂️ all of them stand side by side as buttons; one is open at a time, 🎹 beside any of them (👂 shows what it plays)
        tabs = doc[doc.index(b'<div class="fold-tabs" data-song-folds>'):doc.index(b"</section>")]
        self.assertEqual(re.findall(rb'<details [^>]*?(?:id="([a-z-]+)" )?(?:name="(listen-tools)" )?data-[a-z]+-panel', tabs),
                         [(b"song-keys-fold", b""), *((name, b"listen-tools") for name in (b"song-pads", b"song-look", b"song-lyrics-fold", b"", b"", b"", b""))])
        self.assertIn('$("song-keys-fold").open = target.checked', js)
        self.assertLess(doc.index(b'id="song-pc-bind"'), doc.index(b'id="song-pads"'))
        self.assertLess(doc.index(b'id="song-lyrics"'), doc.index(b'data-xy-panel'))
        self.assertIn(b'aria-labelledby="song-lyrics-label"', doc)
        # 👂 the cochlea panel is one piece (cochlea_html), after the other folds
        self.assertEqual(doc.count(music.cochlea_html().encode()), 1)
        self.assertLess(doc.index(b'data-soundtest-panel'), doc.index(b'data-cochlea-panel'))
        self.assertIn('rememberPadSample(pad.index, sample)', js)
        self.assertIn('voice.dataset.trackVoice = track.voice', js)
        self.assertIn('const kept = voice.dataset.trackVoice || voice.value', js)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_silent_timeline_preview_is_shared_and_drops_stale_result(self):
        """Both generated handlers share a plan, but preview never dispatches playback."""
        js = music.audition_js("https://runtime.example/pyodide/")
        helpers = js[js.index("const songRoute="):js.index("const leaveSong=")] + js[js.index("const renderSongTimeline ="):js.index('document.addEventListener("studio-audio-play", async')]
        actions = js[js.index("  const selectedRows ="):js.index('  $("song-stop").onclick =')]
        harness = r"""
const assert = require("node:assert/strict");
let renders = [], positions = [], playEvents = [], turn = 0, change = 0, held = null;
const els = new Map(); const $ = id => els.get(id) || els.set(id, {}).get(id);
$("song-stop").click = () => { turn++; };
const timelineStatus = {}, timelineHost = {querySelector:()=>null};
const timeline = {clear:()=>{},render:(tracks,duration)=>renders.push({tracks,duration}),position:at=>positions.push(at)};
const words={song_order:"order",song_timeline:"timeline",studio_stopped:"stopped",song_check_input:"check",
  song_empty:"empty",song_all_muted:"muted",studio_no_timeline:"no timeline"};
const mediaAudioTrack=(notes, metadata)=>({...metadata,notes});
const mediaDurationUs=tracks=>Math.max(0,...tracks.flatMap(t=>t.notes.map(n=>n.start_us+n.duration_us)));
const mediaSpanTrack=(labels, starts, duration, metadata)=>({labels,starts,duration,...metadata});
const shownNote=n=>n, paintTimelineAppearances=()=>{}, paintTrackFont=()=>{}, CSS={escape:x=>x};
const songSections={replaceChildren:(...items)=>songSections.items=items};
let viewHidden=false;const home={isConnected:true,closest:()=>({get hidden(){return viewHidden}})};
const document={documentElement:{dataset:{}},createElement:()=>({}),dispatchEvent:event=>{playEvents.push(event);}};
const setCurrentItem=()=>{}, resetNow=()=>{}, fields=()=>true, say=e=>e.message;
const scoreDocument=()=>({key:"C",bpm:120,change}), tracks=()=>rows;
const isolated={note:"C4",start_us:0,duration_us:500000};
const rest={note:null,start_us:500000,duration_us:250000};
let rows=[{id:"one",name:"one",voice:"sine",notes:[isolated,rest],sections:{labels:["A"],starts_us:[0]},solo:true,mute:false},
 {id:"two",name:"two",voice:"sine",notes:[isolated],solo:false,mute:false}];
const song=()=>held ? new Promise(resolve=>held=()=>{held=null;resolve(rows);}) : Promise.resolve(rows);
"""
        checks = r"""
(async()=>{
  await $("song-preview").onclick();
  assert.equal(renders.length,1);
  assert.equal(renders[0].duration,750000);
  assert.deepEqual(positions,[null]);
  assert.deepEqual(renders[0].tracks[0].labels,["A"]);
  assert.deepEqual(renders[0].tracks[1].notes.map(n=>n.note),["C4"]);
  assert.equal(renders[0].tracks.length,2);
  assert.equal(playEvents.length,0);
  await $("song-play").onclick();
  assert.equal(playEvents.length,1);
  assert.equal(playEvents[0].type,"studio-audio-play");
  const play = playEvents[0].detail;
  assert.deepEqual(play.sections.labels, renders[0].tracks[0].labels);
  assert.deepEqual(play.tracks[0].notes.filter(n=>n.note!=null), renders[0].tracks[1].notes);
  assert.equal(play.tracks[0].notes.at(-1).start_us+play.tracks[0].notes.at(-1).duration_us, renders[0].duration);
  for(const action of ["song-preview","song-play"]){
    rows[0].mute=true; await $(action).onclick();
    assert.equal($("song-status").textContent,"muted");
    rows[0].mute=false;
    held=true; const pending=$(action).onclick(); change++; held(); await pending;
    assert.equal($("song-status").textContent,"stopped");
    held=true; const cancelled=$(action).onclick(); turn++; held(); await cancelled;
    held=true; const departed=$(action).onclick(); viewHidden=true; held(); await departed;viewHidden=false;
  }
  assert.equal(renders.length,1); assert.equal(playEvents.length,1);
  console.log("preview and playback: identical arrangement, rest, mute, stale and cancellation passed");
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
        result = subprocess.run(["node", "-e", harness + helpers + actions + checks],
                                capture_output=True, text=True, check=True)
        self.assertIn("preview and playback: identical arrangement, rest, mute, stale and cancellation passed", result.stdout)
        self.assertEqual(js.count("renderSongTimeline(detail)"), 2)
        self.assertEqual(actions.count("await song(true,()=>mine===turn&&songHomeActive())"), 1)
        self.assertEqual(js.count("createAudioPlayer("), 1)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_selected_tracks_receive_one_input_with_own_pitch_and_voice(self):
        """Run the generated routing handlers without sounding music."""
        js = music.audition_js("https://runtime.example/pyodide/")
        constants = "".join(re.search(r"const " + name + r" = .+?;\n", js)[0]
                            for name in ("FLAT_NAMES", "NUMBER_ROW", "DEGREES", "DRUMS"))
        helpers = js[js.index("  const inputTracks ="):js.index('  for (const kind of ["pointerdown", "focusin"])')]
        helpers += js[js.index("  const ROMAN = "):js.index("  // 🎼 A track's notes as chips")]
        helpers += js[js.index("  const add = (row, box)"):js.index("  // 🗂️ The keypad is folded")]
        helpers += js[js.index("  const digitOf ="):js.index("  // 💾 📂 The song as MusicXML")]
        harness = r"""
const assert = require("node:assert/strict");
const els = new Map(), events = {}, presses = [], keys = new Map(), memory = new Map();
const makeKey = note => {
  const active = new Set();
  return {dataset:{note}, classList:{add:x=>active.add(x),remove:x=>active.delete(x),contains:x=>active.has(x)},
    closest:()=>keys.get(note)};
};
for (const note of ["C","D","E","F","G","A","B"]) keys.set(note,makeKey(note));
const restButton = makeKey(""); restButton.dataset={token:"null"};
const $ = id => els.get(id) || els.set(id, {}).get(id);
Object.assign($("song-keys"),{querySelector:s=>s.includes('data-token') ? restButton : keys.get(s.split('"')[1]),
  addEventListener:(type,fn,capture)=>events[capture?"bindClick":"click"]=fn});
const document={addEventListener:(type,fn)=>events[type]=fn};
const window={addEventListener:(type,fn)=>events[type]=fn};
const localStorage={getItem:key=>memory.get(key),setItem:(key,value)=>memory.set(key,value)};
const editor={isConnected:true,closest:()=>null};
const words={song_kit_none:"invalid",song_notes_full:"full",song_bind_start:"bind",song_bind_end:"end"};
const word=(name,info)=>name;
const makeBox=(id,voice,octave,chords=false)=>{
  const box={dataset:{trackId:id},voice,octave,chords,input:{checked:false},state:{parts:[{notes:[]}],at:0,picked:null}};
  box.querySelector=s=>s==="[data-track-input]"?box.input:{checked:box.chords};return box;
};
let boxes=[makeBox("one","sine",0),makeBox("two","triangle",1,true),makeBox("three","sine",-1),makeBox("drum","drum",0)];
let current=boxes[0];
const trackBoxes=()=>boxes, voiceOf=b=>b.voice, octaveOf=b=>b.octave, kitOf=v=>v==="drum"?[36,38]:null, kitNames=()=>["kick","snare"],
  scoreOf=b=>b.state, edited=()=>{}, drawNotes=()=>{}, keepDraft=()=>{}, noteOfMidi=m=>FLAT_NAMES[m%12]+(Math.floor(m/12)-1);
const playKey=(...args)=>presses.push(args);
$("song-key").value="C";$("song-octave").value=4;$("song-unit").selectedOptions=[{dataset:{value:8}}];
$("song-ending").value="7";$("song-on").value="III";$("song-key-stamp").checked=true;$("song-pc-keys").checked=true;
$("song-pc-bind").setAttribute=()=>{};
const notes=b=>b.state.parts[0].notes;
const down=code=>events.keydown({code,target:{tagName:"BODY"},preventDefault:()=>{}});
const up=code=>events.keyup({code});
"""
        checks = r"""
press(keys.get("C"));
assert.deepEqual(presses,[["C",4,0,"sine",true,"one"]]);
boxes[0].input.checked=boxes[1].input.checked=true;
current=boxes[2]; // focus does not override selected inputs
press(keys.get("C"));
assert.deepEqual(presses.slice(-2),[["C",4,0,"sine",true,"one"],["C",4,12,"triangle",true,"two"]]);
assert.deepEqual(notes(boxes[1]),[{degree:"I7",octave:4,on:"III",note_value:8}]);
assert.equal(notes(boxes[2]).length,0);
down("Digit1"); up("Digit1");
assert.deepEqual(presses.slice(-2),[["C",4,0,"sine",true,"one"],["C",4,12,"triangle",true,"two"]]);
$("song-key-stamp").checked=false;
press(keys.get("C"));
assert.equal(notes(boxes[0]).length,3); assert.equal(notes(boxes[1]).length,2);
$("song-key-stamp").checked=true;
boxes[3].input.checked=true;
down("Digit1");up("Digit1");
assert.deepEqual(presses.at(-1),["C",2,0,"drum",true,"drum"]);
assert.equal(notes(boxes[3])[0].sound,"kick");
press(keys.get("C")); // pitch not in drum kit: no bogus percussion row
assert.equal(notes(boxes[3]).length,1);
boxes[1].state.parts[0].notes=Array(256).fill({degree:"I",octave:4,note_value:8});
const before=notes(boxes[0]).length;
down("Digit1");up("Digit1");
assert.equal(notes(boxes[0]).length,before);assert.equal($("song-status").textContent,"full");
boxes[1].input.checked=boxes[3].input.checked=false;
$("song-pc-bind").onclick();
for(const code of ["KeyQ","KeyZ"]) {
 let stopped=false; events.bindClick({target:keys.get("C"),stopImmediatePropagation:()=>{stopped=true;}});
 assert.equal(stopped,true);down(code);
}
$("song-pc-bind").onclick();
assert.deepEqual(JSON.parse(memory.get("portfolio-song-pc-keys")),{KeyQ:"C",KeyZ:"C"});
down("KeyQ");down("KeyZ");
assert(keys.get("C").classList.contains("is-active"));
up("KeyQ"); assert(keys.get("C").classList.contains("is-active"));
up("KeyZ"); assert(!keys.get("C").classList.contains("is-active"));
boxes[0].input.checked=false;
press(keys.get("C"));assert.equal(presses.at(-1)[5],"three");
console.log("multi input, per-track rows, limits, and shared physical aliases passed");
"""
        result = subprocess.run(["node", "-e", harness+constants+helpers+checks],
                                check=True, capture_output=True, text=True)
        self.assertIn("shared physical aliases passed", result.stdout)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_selected_track_auditions_keep_samples_and_monophonic_voices_separate(self):
        js = music.audition_js("https://runtime.example/pyodide/")
        functions = js[js.index("  const toneSynths = "):js.index("  const drawCochlea =")]
        functions += js[js.index("  const playKey = "):js.index("  const selectedPad =")]
        harness = r"""
const assert=require("node:assert/strict");
const FLAT_NAMES="C D♭ D E♭ E F G♭ G A♭ A B♭ B".split(" ");
const WAVE_VOICES=new Set(["sine","triangle","square","sawtooth"]);
const boxes=["a","b","c"].map(trackId=>({dataset:{trackId}}));let current=boxes[2];
const trackBoxes=()=>boxes, pitches=[], samples=[], waves=[], voices=[], disposed=[];
const sampleForTrack=id=>id==="c"?"sample-c":null;
const playPadSample=(midi,sample)=>samples.push([midi,sample]);
const playWaveKey=(midi,voice)=>waves.push([midi,voice]);
const $=()=>null, sampledBuffer=null;
const noteOfMidi=midi=>FLAT_NAMES[midi%12]+(Math.floor(midi/12)-1);
let toneAnalyser=null,toneBins=null,activeAnalyser=null,activeSampleRate=0;
class Synth {
  constructor(){this.id=voices.length;voices.push(this);}
  toDestination(){return this;} connect(){} dispose(){disposed.push(this.id);}
  triggerAttackRelease(note,duration){pitches.push([this.id,note,duration]);}
}
let keyTone={start:async()=>{},voices:{piano:{instrument:"Synth",options:{}},organ:{instrument:"Synth",options:{}}},
  Synth,getContext:()=>({rawContext:{sampleRate:48000,createAnalyser:()=>({})}})};
"""
        checks = r"""
(async()=>{
  await Promise.all([playKey("C",4,0,"piano",true,"a"),playKey("C",4,12,"piano",true,"b")]);
  assert.equal(voices.length,2);assert.deepEqual(pitches,[[0,"C4",0.35],[1,"C5",0.35]]);
  await playKey("C",4,0,"piano",true,"a"); assert.equal(voices.length,2);assert.equal(pitches.at(-1)[0],0);
  await playKey("C",4,0,"piano",true,"c");assert.deepEqual(samples,[[60,"sample-c"]]);
  await playKey("C",4,-12,"triangle",true,"a");assert.deepEqual(waves,[[48,"triangle"]]);
  await playKey("C",4,0,"organ",true,"a");assert.deepEqual(disposed,[0]);assert.equal(voices.length,3);
  releaseTrackSynth("b");assert.deepEqual(disposed,[0,1]);assert(!toneSynths.has("track:b"));
  console.log("independent track samples and synth instances passed");
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
        # The provider object is a silent fake; the real generated handler,
        # cache and sample dispatch are executed unchanged.
        result = subprocess.run(["node", "-e", harness+functions+checks],
                                check=True,capture_output=True,text=True)
        self.assertIn("independent track samples and synth instances passed",result.stdout)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_sound_bank_fills_1024_pads_from_registered_voices(self):
        """🎛 The page's own buildSoundPads, in Node: a pad per voice first, then pitches, one pad a (voice, pitch)."""
        voices = {}
        for name in ("sine", "triangle", "square", "sawtooth"):
            voices[name] = {"icon": "", "instrument": "Synth", "options": {}}
        for name in ("guitar", "piano", "harmonium", "organ", "harp", "violin", "contrabass",
                     "flute", "bassoon", "trumpet", "french-horn", "trombone", "tuba", "xylophone"):
            voices[name] = {"icon": "", "instrument": "Sampler", "options": {"urls": {"C4": "a.mp3", "E4": "b.mp3"}}}
        voices["drums"] = {"icon": "", "instrument": "Sampler",
                           "options": {"urls": {key: "a.flac" for key in
                                                ("C2", "D2", "F#2", "A2", "A#2", "B2", "C#3", "D3", "G#3")}}}
        for name in ("scratch", "backspin", "dog", "rooster", "crow", "bell", "door", "swoosh", "snap"):
            voices[name] = {"icon": "", "instrument": "Sampler", "options": {"urls": {"C4": "a.flac"}}}
        js = music.audition_js("https://runtime.example/pyodide/")
        script = js[js.index("const PAD_SLOTS = 1024;"):js.index("// 🥁 A voice the key does not move")]
        bank, none = json.loads(subprocess.run(["node", "-e", script + f"console.log(JSON.stringify([{json.dumps(voices)}, {{}}].map(buildSoundPads)))"],
                                               capture_output=True, text=True, check=True).stdout)
        self.assertEqual((len(bank), none), (1024, []))
        self.assertEqual([pad["index"] for pad in bank], list(range(1024)))
        self.assertEqual([pad["voice"] for pad in bank[:len(voices)]], list(voices))
        self.assertEqual({pad["kind"] for pad in bank}, {"wave", "instrument", "drum", "sfx"})
        self.assertEqual({pad["midi"] for pad in bank if pad["voice"] == "drums"}, {36, 38, 42, 45, 46, 47, 49, 50, 56})
        self.assertEqual(len({(pad["voice"], pad["midi"]) for pad in bank}), 1024)
        toon = music._beside("song_toon")
        self.assertEqual([pad["note"] for pad in bank], [toon.flat_name(pad["midi"], "♭") for pad in bank])   # ♭ as Python names a pitch

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_an_older_draft_is_never_written_over_before_python_has_read_it(self):
        """📥 In Node, on the page's own code: which drafts Python must read, and what an edit made meanwhile does to the kept one."""
        js = music.audition_js("https://runtime.example/pyodide/")
        code = (js[js.index("  let older = false;"):js.index("  let drafting;")] + js[js.index("  const openOlder = "):js.index("  // 📝 Last visit's draft")]
                + js[js.index("      older = /"):js.index("  } catch { /* Leave unreadable")].rstrip().removesuffix("}"))
        row = {"degree": "V", "octave": 4, "note_value": 8}
        song = lambda key="C", **track: {"key": key, "bpm": 90, "tracks": [{"id": "m", "voice": "piano", **track}]}   # noqa: E731
        today = song(octave_shift=0, name='"text": ♯', notes=[row])
        drafts = [today, song(transpose=12, text="C4"), song(octave=1, notes=[{"degree": "I", "octave": 0, "value": 8}]),
                  song(octave_shift=0, notes=[{**row, "degree": "♯IV"}]), song("F♯m", octave_shift=0, notes=[row])]
        script = """const run = async (draft, ends, during) => {
          const kept = JSON.stringify(draft), status = {textContent: ""}, editor = {}, writes = [], shown = [], words = {song_older_waits: "waits", song_cannot_open: "cannot "};
          const $ = () => status, voicesLoaded = Promise.resolve(), kits = () => ({}), tracks = () => [], scoreDocument = () => ({tracks: []}), writeDraft = text => writes.push(text);
          const say = (error, hint) => hint + error.message, keepDraft = () => saveDraft();
          const applyScore = score => { shown.push(score); older = false; };
          let answer; const python = (...asked) => new Promise((done, fail) => { answer = () => ends === "read" ? done("read") : fail(Object.assign(new Error(ends), {room: ends === "room"})); });
          """ + code + """
          const waited = older, shut = editor.inert === true;
          if (during) applyScore("file");
          saveDraft();
          const early = writes.length;
          await new Promise(done => setTimeout(done)); answer?.(); await new Promise(done => setTimeout(done));
          saveDraft();
          return [waited, shut, early, shown, writes.length - early, editor.inert ?? false, status.textContent];
        };
        Promise.all(""" + json.dumps([[draft, "read"] for draft in drafts] + [[drafts[1], "room"], [drafts[1], "bad"], [drafts[1], "read", True]], ensure_ascii=False) + """.map(each => run(...each))).then(all => console.log(JSON.stringify(all)))"""
        got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got[0], [False, False, 1, [today], 1, False, ""])                      # today's rows: shown at once, no Python
        self.assertEqual(got[1:5], [[True, True, 0, ["read"], 2, False, ""]] * 4)               # shut and unwritten until Python has read it
        self.assertEqual(got[5], [True, True, 0, [], 0, False, "waits room"])                   # no Python: the kept draft stays, whatever is edited
        self.assertEqual(got[6], [True, True, 0, [], 1, False, "cannot bad"])                   # not a song: the next edit is kept
        self.assertEqual(got[7][:4], [True, True, 1, ["file"]])                                 # 📂 a file opened meanwhile is the song

    def test_live_music_design_mount_preserves_fixed_regions(self):
        import pysaiyanweboo as ui
        from scripts import listen_lab
        from html.parser import HTMLParser
        from unittest.mock import patch

        doc = listen_page()
        class Regions(HTMLParser):
            def __init__(self):
                super().__init__()
                self.regions, self.labels, self.spec = [], {}, None
            def handle_starttag(self, tag, attrs):
                row = dict(attrs)
                if row.get("data-ui-design-scope") == "listen-compose":
                    self.spec = True
                if "data-ui-design-region" in row:
                    self.regions.append((row["data-ui-design-region"], "data-ui-design-live" in row))
                if "data-ui-design-iconic" in row:
                    self.labels[row.get("id", tag)] = (row["data-ui-design-iconic"], row["data-ui-design-words"])
        result = Regions()
        result.feed(doc.decode())
        self.assertTrue(result.spec)
        panel, spec, key = json.loads(re.search(r'\}\)\(\.\.\.(\["listen-lab".+?\]), null\);', doc.decode())[1])   # 🎨 bound by document_design_js, as the other tools' are
        self.assertEqual((panel, key), ("listen-lab", "listen-compose-design"))
        self.assertEqual(result.regions, [("composer", True), ("listening", True)])
        self.assertEqual(spec["regions"], ["composer", "listening"])
        self.assertEqual(spec["movable"], [])
        self.assertEqual(spec["default"], "standard")
        self.assertEqual([p["labels"] for p in spec["presets"]], ["iconic", "words"])
        self.assertEqual(result.labels["song-play"], ("▶ 再生", "再生"))
        self.assertEqual(result.labels["song-stop"], ("■ 停止", "停止"))
        self.assertEqual(result.labels["summary"], ("🎧 試聴する", "試聴する"))
        self.assertNotIn("song-sample-rec", result.labels)
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertEqual(js.count("createAudioPlayer("), 1)
        with patch.object(listen_lab._rm, "app_layout", return_value={"workspace": ["listening", "composer"]}):
            with self.assertRaisesRegex(ValueError, "retain their order"):
                listen_lab.listen_document(ui, {"rate": 8000, "clips": []})


class EffectsTests(unittest.TestCase):
    """💥 The manuscript's ``sfx`` rows are PySaiyanWeBoo's sfx.js cards in the composer: ▶ from a press, 🎛 values, 💾 WAV."""

    def test_every_declared_effect_is_one_card_with_its_values(self):
        doc = listen_page().decode()
        editor = doc[doc.index("data-music-editor"):doc.index("listen-preview")]
        self.assertGreater(len(music.SFX), 0)
        self.assertEqual(editor.count("data-sfx-panel"), 1)                     # one 💥 disclosure, inside the composer
        self.assertIn('name="listen-tools" data-sfx-panel', editor)
        self.assertEqual(editor.count("data-sfx-effect="), len(music.SFX))
        self.assertEqual(editor.count('from "./vendor/pswb/js/sfx.js";'), len(music.SFX))
        self.assertNotIn("autoplay", editor)
        for row in music.SFX:
            card = editor[editor.index(f'id="song-sfx-{row["id"]}"'):]
            card = card[:card.index("</script>")]
            self.assertIn(f'data-sfx-effect="{row["effect"]}"', card)
            self.assertIn(f'"{row["id"]}.wav"', card)                             # 💾 <id>.wav, for 🎬 the video studio's 💿 too
            for name, value in row.items():
                if name not in ("id", "title", "effect"):
                    self.assertTrue(f'name="{name}" value="{value}"' in card or f"<option selected>{value}</option>" in card, (row["id"], name))

    def test_a_declaration_the_effects_do_not_know_stops_the_build(self):
        for row in ({"id": "x", "title": "x", "effect": "motif"}, {"id": "x", "title": "x", "effect": "tone", "base": 1},
                    {"id": "x", "title": "x", "effect": "tone", "type": "pulse"}, {"id": "a b", "title": "x", "effect": "tone"}):
            with self.assertRaises(ValueError, msg=row):
                music.effects_html([row])
        self.assertEqual(music.effects_html([]), "")


class NumberRowTests(unittest.TestCase):
    """⌨️ 1–9 are the song key's scale (1 its own note), as SSIS reads the degrees; ⇧ is the only modifier taken."""

    def test_every_key_starts_on_its_own_note(self):
        row = music.number_row()
        keys = [key for _, names in music.KEYS for key in names.split()]
        self.assertEqual(sorted(row), sorted(keys))
        self.assertEqual(len(keys), 24)
        for key, (naturals, flats) in row.items():
            tonic = key.removesuffix("m").replace("♯", "#")
            self.assertEqual(music.OCTAVE[naturals[0] % 12].replace("♭", "b"),
                             {"F#": "Gb", "C#": "Db", "G#": "Ab"}.get(tonic, tonic).replace("♭", "b"), key)
            self.assertEqual(naturals[7:], [naturals[0] + 12, naturals[1] + 12], key)     # 8 9: 1 2 an octave up
            self.assertEqual(flats, [n - 1 for n in naturals], key)
            steps = [b - a for a, b in zip(naturals, naturals[1:8])]
            self.assertEqual(steps, [2, 1, 2, 2, 1, 2, 2] if key.endswith("m") else [2, 2, 1, 2, 2, 2, 1], key)

    def test_c_and_a_minor(self):
        row = music.number_row()
        self.assertEqual(row["C"][0], [0, 2, 4, 5, 7, 9, 11, 12, 14])
        self.assertEqual(row["Am"][0], [9, 11, 12, 14, 16, 17, 19, 21, 23])

    def test_ctrl_command_and_alt_stay_the_browsers(self):
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn("event.ctrlKey || event.metaKey || event.altKey) return;", js)
        self.assertEqual(js.count("event.shiftKey"), 2)
        self.assertFalse(any(word in keys for keys, _ in music.PC_KEYS for word in ("Ctrl", "Alt", "⌘", "Cmd")))
        self.assertIn('"Am": [[9, 11, 12', js)


class CompositionWordsTests(unittest.TestCase):
    def test_manuscript_code_markup_is_confined_to_syntax_prose(self):
        """A manuscript edit must not introduce HTML markup or quotes into control attributes."""
        from html import escape
        from unittest.mock import patch

        text = '`C4 & "note"` <tag>'
        with patch.dict(music.WORDS, {"song_voice_of": "{name}: " + text, "song_syntax_notes": text}):
            self.assertEqual(music._said("song_voice_of", name='Piano'), escape('Piano: ' + text, quote=True))
            self.assertEqual(music._said("song_syntax_notes", inline_code=True),
                             '<code translate="no">C4 &amp; &quot;note&quot;</code> &lt;tag&gt;')



class DegreeSongTests(unittest.TestCase):
    """🎼 A song keeps its key and its notes as rows (scripts/song_toon.py): a degree, an octave and a note value, no note name
    and no notation of our own; older text is turned into rows where a song is opened; some voices a key does not move."""
    toon = music._beside("song_toon")
    KEYS = [key for _, names in music.KEYS for key in names.split()]
    KIT = sorted(map(music._signal().note_number, ("C2", "D2", "F#2", "A2", "A#2", "B2", "C#3", "D3", "G#3")))

    @staticmethod
    def rows(*notes, value=8):
        return [{"degree": degree, "octave": octave, "note_value": value} for degree, octave in notes]

    def midis(self, notes, **options):
        return [note["midi"] for note in self.toon.note_plan(notes, **options)]

    def flat(self, plan):
        """♭ SSIS's plan with each note under its one, flat name (SSIS spells with sharps; a song's plan does not)."""
        return [{**note, "note": None if note["midi"] is None else self.toon.flat_name(note["midi"])} for note in plan]

    def test_a_rows_octave_moves_its_degree_by_octaves_in_every_kind_of_key(self):
        notes = self.rows(("I", 4), ("III", 4), ("V", 4), ("I", 5), ("V", 3), ("♭VII", 2), ("♭V", 6), (None, 0))
        for key, tonic, third in (("C", 60, 4), ("G", 67, 4), ("B♭", 70, 4), ("E♭", 63, 4), ("Am", 69, 3), ("F♯m", 66, 3)):
            self.assertEqual(self.midis(notes, key=key), [tonic, tonic + third, tonic + 7, tonic + 12, tonic - 5,
                                                          tonic + (10 if third == 4 else 9) - 24, tonic + 6 + 24, None], key)
        plan = self.toon.note_plan([{"degree": "I", "octave": 5, "note_value": 4}, {"degree": "V", "octave": 3, "note_value": 8},
                                    {"degree": "II", "octave": 4, "note_value": 4, "dots": 1}], key="G", bpm=120)
        self.assertEqual([(note["note"], note["start_us"], note["duration_us"]) for note in plan],
                         [("G5", 0, 500000), ("D4", 500000, 250000), ("A4", 750000, 750000)])   # ♩ ♪ and a dotted ♩
        self.assertEqual(self.midis(self.rows(("I", 4)), key="C", transpose=-12), [48])       # 🎚 a track's octave, as semitones
        parts = self.toon.note_plan([self.rows(("I", 4), ("V", 3)), self.rows(("I", 5))], key="C")
        self.assertEqual([(note["midi"], note["part"]) for note in parts], [(60, 0), (55, 0), (72, 1)])   # a song's parts, in order

    def test_chords_are_ssis_s_own_and_take_a_row_s_octave_whole(self):
        signal = music._signal()
        for text in ("I V vi IV", "I7 ii7 I/III Vsus4", "I/♭III IV"):
            for key in ("C", "Am", "B♭"):
                rows = self.rows(*((degree, 4) for degree in text.split()))
                self.assertEqual(self.toon.note_plan(rows, key=key, chords=True), self.flat(signal.note_plan(text, key=key, chords=True)))
                raised = self.toon.note_plan([{**row, "octave": 5} for row in rows], key=key, chords=True)
                self.assertEqual([note["midi"] for note in raised], [note["midi"] + 12 for note in signal.note_plan(text, key=key, chords=True)])

    def test_a_chords_bass_is_its_own_field(self):
        """🎹 ``I on III``: the chord in ``degree``, the degree it stands on in ``on``; SSIS reads the two joined, as it reads ``I/III``."""
        signal = music._signal()
        for key in ("C", "G", "B♭", "Am", "G♭m"):
            for chord, bass in (("I", "III"), ("V7", "VII"), ("ii", "♭III"), ("IVmaj7", "I")):
                rows = [{"degree": chord, "on": bass, "octave": 4, "note_value": 4}, {"degree": "I", "octave": 4, "note_value": 8}]
                self.assertEqual(self.toon.note_plan(rows, key=key, chords=True), self.flat(signal.note_plan(f"{chord}/{bass}♩ I", key=key, chords=True)), (key, chord))
                self.assertEqual(self.toon.note_plan(rows, key=key, chords=True), self.flat(signal.note_plan(f"{chord} on {bass}♩ I", key=key, chords=True)))
        self.assertEqual(self.toon.row_token({"degree": "I7", "on": "III", "note_value": 4, "dots": 1}, chords=True), "I7/III♩♪")
        # 📥 older spellings come in as the two fields: typed text, and a row that kept the bass inside its degree
        for text in ("I/III V on VII C/E", "I on III, V/VII, C on E"):
            self.assertEqual([(row["degree"], row.get("on")) for row in self.toon.text_rows(text, "C", chords=True)], [("I", "III"), ("V", "VII"), ("I", "III")])
        song = {"key": "C", "bpm": 120, "tracks": [{"id": "c", "name": "c", "voice": "guitar", "chords": True,
                                                    "notes": [{"degree": "I/III", "octave": 4, "note_value": 8}, {"degree": "V", "octave": 4, "note_value": 8}, {"degree": None, "octave": 4, "note_value": 8}]},
                                                   {"id": "p", "name": "p", "voice": "guitar", "chords": True, "notes": [{"degree": "I", "octave": 4, "note_value": 8}]}]}
        opened = self.toon.read_song(song)
        self.assertEqual([(row["degree"], row["on"]) for row in opened["tracks"][0]["notes"]], [("I", "III"), ("V", None), (None, None)])
        text = self.toon.write_document(song)
        self.assertIn("      notes[3]{degree,octave,note_value,on}:\n        I,4,8,III\n        V,4,8,null\n        null,null,8,null\n", text)
        self.assertIn("      notes[1]{degree,octave,note_value}:\n        I,4,8\n", text)          # the column only where a chord has a bass
        self.assertEqual(self.toon.read_document(text), opened)
        for row, said in (({"degree": "I", "on": "III", "note_value": 8}, "on must be"), ):
            with self.assertRaisesRegex(ValueError, said):
                self.toon.note_plan([row])                                                  # a single note stands on nothing
        with self.assertRaisesRegex(ValueError, "on must be"):
            self.toon.note_plan([{"degree": "I", "on": "E", "note_value": 8}], chords=True)

    def test_a_row_is_labelled_and_a_pitch_placed_without_the_page(self):
        """♻️ The row helpers stand alone: a label for any reader, and a MIDI number as the row that keeps it."""
        label = self.toon.row_label
        self.assertEqual([label(row) for row in ({"degree": "I", "octave": 5, "note_value": 4}, {"degree": "♭III", "octave": 2, "note_value": 8, "dots": 1},
                                                  {"degree": "I7", "on": "III", "octave": 4, "note_value": 2}, {"degree": None, "note_value": 1},
                                                  {"sound": "snare", "note_value": 16}, {"sound": None, "note_value": 8})],
                         ["I₅♩", "♭III₂♪·", "I7 on III🎵", "⏸🎶", "🥁snare♬", "⏸♪"])
        self.assertEqual(self.toon.midi_row(60, "C"), {"degree": "I", "octave": 4})
        self.assertEqual(self.toon.midi_row(60, "G"), {"degree": "IV", "octave": 3})
        self.assertEqual((self.toon.midi_row(42, "G", self.KIT), self.toon.midi_row(40, "G", self.KIT), self.toon.midi_row(64, "G", [])),
                         ({"sound": "closed_hat"}, None, {"degree": "III", "octave": 4}))

    def test_what_a_row_cannot_be_is_refused(self):
        for row, said in (({"degree": "C4"}, "degree must be I to VII"), ({"degree": "♯IV"}, "degree must be I to VII"), ({"degree": "#IV"}, "degree must be I to VII"), ({"degree": "I7"}, "degree must be I to VII"),
                          ({"degree": "I", "octave": "1"}, "octave must be"), ({"degree": "I", "note_value": 3}, "value must be"),
                          ({"degree": "I", "note_value": 16, "dots": 1}, "dots must be"), ({"sound": 1}, "degree must be"),
                          ({"degree": "VIII"}, "degree must be I to VII"), ({"degree": "IIII"}, "degree must be I to VII"), ({"degree": "iV"}, "degree must be I to VII"), ({"degree": "VII", "octave": 9}, "outside MIDI"), ({"degree": "I", "value": 4}, "a note has degree"), ("I", "row of named fields")):
            with self.assertRaisesRegex(ValueError, said):
                self.toon.note_plan([{"note_value": 8, **row} if isinstance(row, dict) else row])
        with self.assertRaisesRegex(ValueError, "note_value must be"):
            self.toon.note_plan([{"degree": "I", "octave": 4}])                             # how long is always said
        with self.assertRaisesRegex(ValueError, "a chord on I to VII"):
            self.toon.note_plan([{"degree": "C", "note_value": 8}], chords=True)
        with self.assertRaisesRegex(ValueError, "1..256"):
            self.toon.note_plan([])

    def test_note_names_become_rows_that_plan_the_same_notes_in_all_24_keys(self):
        signal = music._signal()
        run = " ".join(signal.pitch(signal.note_frequency(midi))["note"] for midi in range(48, 85))   # C3 … C6, every semitone
        self.assertEqual(len(self.KEYS), 24)
        for key in self.KEYS:
            [track] = self.toon.degrees({"key": key, "tracks": [{"voice": "piano", "text": run}]})["tracks"]
            self.assertNotIn("text", track)
            self.assertTrue(all(set(row) == {"degree", "octave", "note_value", "dots"} and re.fullmatch("♭?[IV]+", row["degree"]) for row in track["notes"]), key)
            self.assertEqual(self.toon.note_plan(track["notes"], key=key), self.flat(signal.note_plan(run, key=key)), key)
            self.assertEqual(self.toon.degrees({"key": key, "tracks": [track]})["tracks"], [track], key)   # read again, it stays
            self.assertEqual(len(set(self.toon.degree_names(key))), 12, key)
        # 🎹 a chord track's names and degrees, its transposition written in: the same tones, where SSIS put them (a row's octave keeps the chord's place)
        for chords in ("C Am7/C G7 I on E", "F♯m B♭/D E♭dim vii° ♭III7"):
            for key in ("C", "A", "E♭m"):
                for moved in (0, 2, -5):
                    [track] = self.toon.degrees({"key": key, "tracks": [{"voice": "guitar", "chords": True, "transpose": moved, "text": chords}]})["tracks"]
                    self.assertEqual(track["octave_shift"], 0)
                    self.assertEqual([note["midi"] for note in self.toon.note_plan(track["notes"], key=key, chords=True)],
                                     [note["midi"] for note in signal.note_plan(chords, key=key, chords=True, transpose=moved)], (chords, key, moved))

    def test_every_pitch_has_one_flat_spelling_and_a_sharp_folds_to_it(self):
        """♭ Twelve pitch classes × 24 keys: one row each, no ♯ in a row, a label, a name or a key; what comes with a sharp (a
        degree, a bass, a note name, a key name) is folded where it is opened, and plans the same notes."""
        signal, toon = music._signal(), self.toon
        self.assertFalse([key for key in self.KEYS if "♯" in key or "#" in key])
        self.assertEqual(self.KEYS[12:], "Am Em Bm G♭m D♭m A♭m E♭m B♭m Fm Cm Gm Dm".split())
        for sharp, flat in (("F♯m", "G♭m"), ("C#m", "D♭m"), ("G♯m", "A♭m"), ("C♯", "D♭"), ("F#", "G♭"), ("A♯m", "B♭m"), ("Bb", "B♭"), ("C", "C")):
            self.assertEqual(toon.flat_key(sharp), flat)
            run = "I ♭III V ♯IV VII ♯VII ii7/♯I"
            self.assertEqual([note["midi"] for note in signal.note_plan(run, key=flat, chords=True)],
                             [note["midi"] for note in signal.note_plan(run, key=sharp, chords=True)], sharp)   # SSIS reads either name alike
        self.assertEqual([toon.flat_name(midi) for midi in range(60, 72)], "C4 Db4 D4 Eb4 E4 F4 Gb4 G4 Ab4 A4 Bb4 B4".split())
        self.assertEqual(toon.flat_name(61, "♭"), "D♭4")
        for key in self.KEYS:
            names = toon.degree_names(key)
            self.assertEqual((len(set(names)), [name for name in names if "♯" in name]), (12, []), key)
            for midi in range(48, 85):
                row = toon.midi_row(midi, key)
                self.assertEqual(row["degree"], names[(midi - signal.note_plan("I", key=key)[0]["midi"]) % 12], (key, midi))
                self.assertEqual(self.midis([{**row, "note_value": 8}], key=key), [midi], (key, midi))     # the one row sounds that pitch
                self.assertNotIn("♯", toon.row_label({**row, "note_value": 8}))
            # every degree with a sharp (or a flat that is another degree) comes in as the one row of its pitch
            for mark in ("♯", "#", "♭", "b"):
                for roman in ("I", "II", "III", "IV", "V", "VI", "VII"):
                    [track] = toon.degrees({"key": key, "tracks": [{"voice": "piano", "text": mark + roman}]})["tracks"]
                    [row] = track["notes"]
                    midi = signal.note_plan(mark + roman, key=key)[0]["midi"]
                    self.assertEqual({name: row[name] for name in ("degree", "octave")}, toon.midi_row(midi, key), (key, mark + roman))
                    [again] = toon.degrees({"key": key, "tracks": [{"voice": "piano", "notes": [{"degree": mark.replace("b", "♭").replace("#", "♯") + roman, "octave": 4, "note_value": 8}]}]})["tracks"]
                    self.assertEqual(self.midis(again["notes"], key=key), [midi], (key, mark + roman))   # a row kept with a sharp, too
        self.assertEqual(toon.degrees({"key": "C", "tracks": [{"voice": "piano", "text": "♯VII ♯IV"}]})["tracks"][0]["notes"][0] | {"dots": 0},
                         {"degree": "I", "octave": 5, "note_value": 8, "dots": 0})                      # a major key's ♯VII is the I above
        self.assertEqual([(row["degree"], row["octave"]) for row in toon.degrees({"key": "Am", "tracks": [{"voice": "piano", "text": "♯VII G♯4 A4"}]})["tracks"][0]["notes"]],
                         [("♭I", 5), ("♭I", 4), ("I", 4)])                                          # a minor key's raised seventh: ♭ of the I above it
        # 🎹 a chord and its bass, a whole song in a sharp key: folded, the same tones
        old = {"key": "F♯m", "bpm": 120, "tracks": [
            {"id": "c", "name": "c", "voice": "guitar", "chords": True, "notes": [{"degree": "♯iv7", "on": "♯I", "octave": 4, "note_value": 8}, {"degree": "♯VII/♯IV", "octave": 3, "note_value": 4}]},
            {"id": "m", "name": "m", "voice": "piano", "text": "F#4 A♯4 ♯VII C#5"}]}
        song = toon.read_song(old)
        self.assertEqual(song["key"], "G♭m")
        self.assertEqual([(row["degree"], row["on"], row["octave"]) for row in song["tracks"][0]["notes"]], [("♭v7", "♭II", 4), ("♭I", "♭V", 4)])
        self.assertEqual(self.midis(song["tracks"][0]["notes"], key="G♭m", chords=True),
                         [note["midi"] for note in signal.note_plan("♯iv7/♯I", key="F♯m", chords=True)]
                         + [note["midi"] - 12 for note in signal.note_plan("♯VII/♯IV♩", key="F♯m", chords=True)])
        self.assertEqual(self.midis(song["tracks"][1]["notes"], key="G♭m"), [note["midi"] for note in signal.note_plan("F#4 A♯4 ♯VII C#5", key="F♯m")])
        text = toon.write_document(old)
        self.assertNotRegex(text, "[♯#]")                                                         # 💾 an original has no sharp
        self.assertEqual(toon.read_document(text), song)
        # 🎼 Ironmate's writer takes the flat-spelled keys as they are (it chooses the signature); opening folds its answer back
        import sys
        vendor = str(Path(__file__).resolve().parents[1] / "vendor")
        sys.path.insert(0, vendor)
        try:
            from ironlib import music_xml
        finally:
            sys.path.remove(vendor)
        one = {"name": "a", "voice": "piano", "transpose": 0, "chords": False, "loop": False, "text": "",
               "notes": [{"note": "C4", "start_us": 0, "duration_us": 500000}]}
        for key in ("G♭m", "D♭m", "A♭m", "D♭"):
            self.assertEqual(toon.flat_key(music_xml.read_score(music_xml.write_score({"key": key, "bpm": 120, "tracks": [one]}))["key"]), key)
        run = dict(one, notes=[{"note": name, "start_us": index * 250000, "duration_us": 250000} for index, name in enumerate(("Gb4", "Ab4", "Db5"))])
        sharp = music_xml.write_score({"key": "G♭m", "bpm": 120, "tracks": [run]})          # 🎼 the sheet spells with its ♯ signature …
        self.assertEqual((sharp.count("<alter>1</alter>"), sharp.count("<alter>-1</alter>"), "<fifths>3</fifths>" in sharp), (3, 0, True))
        back = toon.degrees(music_xml.read_score(sharp))                                    # … and opens as the same flat-side rows
        self.assertEqual(back["key"], "G♭m")
        self.assertEqual([note["note"] for note in toon.track_plan(back["tracks"][0], key="G♭m")["notes"]], ["Gb4", "Ab4", "Db5"])
        flat = music_xml.write_score({"key": "D♭", "bpm": 120, "tracks": [run]})
        self.assertEqual((flat.count("<alter>1</alter>"), flat.count("<alter>-1</alter>")), (0, 3))
        self.assertEqual({note["note"] for key in self.KEYS for note in toon.note_plan([toon.midi_row(midi, key) | {"note_value": 8} for midi in range(60, 72)], key=key)},
                         set("C4 Db4 D4 Eb4 E4 F4 Gb4 G4 Ab4 A4 Bb4 B4".split()))                  # a plan names a pitch one way

    def test_an_older_tracks_text_opens_as_parts_repeats_and_dotted_values(self):
        [track] = self.toon.degrees({"key": "C", "tracks": [{"voice": "piano", "text": "サビ = C4♩ (E♭4, G3,null)*2\nA = I♩♪ V🎶"}]})["tracks"]
        self.assertEqual(track["parts"], [
            {"name": "サビ", "notes": [{"degree": "I", "octave": 4, "note_value": 4, "dots": 0}] + [
                {"degree": "♭III", "octave": 4, "note_value": 8, "dots": 0}, {"degree": "V", "octave": 3, "note_value": 8, "dots": 0},
                {"degree": None, "octave": None, "note_value": 8, "dots": 0}] * 2},
            {"name": "A", "notes": [{"degree": "I", "octave": 4, "note_value": 4, "dots": 1}, {"degree": "V", "octave": 4, "note_value": 1, "dots": 0}]}])
        for text, said in (("C4♩♬", "not a note value with dots"), ("H4", "invalid note: H4"), ("(C4", "回数")):
            with self.assertRaisesRegex(ValueError, said):
                self.toon.degrees({"key": "C", "tracks": [{"voice": "piano", "text": text}]})

    def test_a_track_plays_its_parts_in_the_songs_order(self):
        track = {"octave_shift": 1, "chords": False, "parts": [{"name": "A", "notes": self.rows(("I", 4), ("II", 4))}, {"name": "B", "notes": self.rows(("V", 4))}]}
        told = self.toon.track_plan(track, "C", 120, "(B A)*2")
        self.assertEqual([note["midi"] for note in told["notes"]], [79, 72, 74] * 2)
        self.assertEqual(told["sections"], {"labels": ["B", "A", "B", "A"], "starts_us": [0, 250000, 750000, 1000000]})
        self.assertEqual(self.toon.parse_toon(told["text"]), {"parts": track["parts"]})        # what MusicXML keeps beside the notes
        self.assertEqual([note["midi"] for note in self.toon.track_plan(track, "C", 120, "A", moved=False, times=2)["notes"]], [60, 62] * 2)
        plain = self.toon.track_plan({"notes": self.rows(("I", 4))}, "D♭", 120, "whatever", times=3)
        self.assertEqual(([note["note"] for note in plain["notes"]], plain["sections"]), (["Db4"] * 3, None))
        with self.assertRaisesRegex(ValueError, "並び順の名前"):
            self.toon.track_plan(track, "C", 120, "A C")

    def test_a_key_change_leaves_a_kit_and_a_recording_as_they_were(self):
        kit, song = self.KIT, music.song()
        self.assertEqual(len(kit), 9)                                                        # 🥁 1…9 on the number row
        self.assertEqual(self.midis([{"sound": sound, "note_value": 8} for sound in self.toon.DRUMS], kit=kit), kit)   # 🥁 every sound of the kit has its name
        drums = next(track for track in song["tracks"] if track["voice"] == "drums")
        self.assertEqual([set(row) for row in drums["notes"]], [{"sound", "note_value"}] * 4)
        plans = [self.toon.note_plan(drums["notes"], key=key, kit=kit) for key in self.KEYS]
        self.assertTrue(all(plan == plans[0] for plan in plans))
        self.assertEqual([note["note"] for note in plans[0]], ["C2", "Gb2", "D2", "Gb2"])     # kick, closed hat, snare, closed hat
        triad = self.rows(("I", 4), ("III", 4), ("V", 4))
        self.assertEqual({tuple(self.midis(triad, key=key, kit=[])) for key in self.KEYS}, {(60, 64, 67)})   # 💿 one recording: read in C
        self.assertEqual(len({tuple(self.midis(triad, key=key)) for key in self.KEYS}), 24)                 # a pitched voice follows the key
        opened = self.toon.degrees({"key": "G", "tracks": [{"voice": "drums", "text": "C2♩ F♯2♩ null G#3"}, {"voice": "scratch", "text": "C4 E4"}]},
                                   {"drums": kit, "scratch": []})["tracks"]
        self.assertEqual([[row.get("sound", row.get("degree")) for row in track["notes"]] for track in opened], [["kick", "closed_hat", None, "cowbell"], ["I", "III"]])
        for row, said in (({"sound": "gong"}, "sound must be one of kick, snare"), ({"sound": 1}, "sound must be one of"), ({"degree": "I"}, "sound must be one of")):
            with self.assertRaisesRegex(ValueError, said):
                self.toon.note_plan([{"note_value": 8, **row}], kit=kit)
        with self.assertRaisesRegex(ValueError, "no such sound in this kit: E2"):
            self.toon.degrees({"key": "C", "tracks": [{"voice": "drums", "text": "E2"}]}, {"drums": kit})

    def test_a_semitone_step_moves_the_key_and_the_rows_stay(self):
        """🎚 Transposing is changing the key: C up a semitone is D♭ (as the manuscript spells its keys), and I III V sounds D♭ F A♭."""
        steps, triad = music.semitone_keys(), self.rows(("I", 4), ("III", 4), ("V", 4))
        self.assertEqual(sorted(steps), sorted(self.KEYS))
        self.assertEqual((steps["C"], steps["Am"], steps["B"], steps["G♭m"]), (["B", "D♭"], ["A♭m", "B♭m"], ["B♭", "C"], ["Fm", "Gm"]))
        self.assertFalse([key for pair in steps.values() for key in pair if "♯" in key])        # ♭ one flat-spelled cycle for major, one for minor
        self.assertEqual([note["note"] for note in self.toon.note_plan(triad, key="C")], ["C4", "E4", "G4"])
        self.assertEqual([note["note"] for note in self.toon.note_plan(triad, key=steps["C"][1])], ["Db4", "F4", "Ab4"])   # D♭ F A♭
        self.assertEqual([note["midi"] for note in self.toon.note_plan(triad, key=steps["C"][0])], [71, 75, 78])             # B D♯ F♯
        row = music.number_row()
        for start in self.KEYS:
            key, walked = start, set()
            for count in range(1, 13):
                walked.add(key)
                above = steps[key][1]
                self.assertEqual(above.endswith("m"), start.endswith("m"), start)              # major stays major, minor minor
                self.assertEqual(steps[above][0], key)                                        # down undoes up
                self.assertEqual([(now - was) % 12 for now, was in zip(row[above][0], row[key][0])], [1] * 9, (key, above))   # ⌨️ 1–9 follow the key
                self.assertEqual((self.midis(triad, key=above)[0] - self.midis(triad, key=key)[0]) % 12, 1)
                key = above
            self.assertEqual((key, len(walked)), (start, 12))                                 # twelve keys, and twelve steps come home
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn("const KEY_STEPS = " + json.dumps(steps, ensure_ascii=False) + ";", js)
        self.assertIn('KEY_STEPS[select.value]?.[way]', js)

    def test_the_manuscript_song_and_the_page_tables_are_rows_and_degrees(self):
        song = music.song()
        self.assertEqual([[(row["degree"], row["octave"], row["note_value"]) for row in song["tracks"][0]["notes"]],
                          [part["name"] for part in song["tracks"][1]["parts"]], [row["sound"] for row in song["tracks"][2]["notes"]], song["tracks"][3]["notes"]],
                         [[("I", 4, 8), ("III", 4, 8), ("V", 4, 8), ("I", 5, 8)], ["Aメロ", "サビ"], ["kick", "closed_hat", "snare", "closed_hat"], []])
        self.assertEqual([note["note"] for note in self.toon.track_plan(song["tracks"][0], song["key"])["notes"]], ["C4", "E4", "G4", "C5"])
        self.assertEqual(self.toon.track_plan(song["tracks"][1], song["key"], song["bpm"], song["order"])["sections"]["labels"], ["Aメロ", "サビ", "サビ"])
        names = music.degree_names()
        self.assertEqual(sorted(names), sorted(self.KEYS))
        self.assertEqual(names["C"], ("I", "♭II", "II", "♭III", "III", "IV", "♭V", "V", "♭VI", "VI", "♭VII", "VII"))
        self.assertEqual(names["Am"][-1], "♭I")                                              # a minor key's raised seventh: the ♭ of the I above
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn("const DEGREES = " + json.dumps(names, ensure_ascii=False) + ";", js)
        self.assertFalse([name for name in music.WORDS if name in ("song_apply", "song_text_of", "song_transposing", "song_cannot_transpose")])
        for name in ("song_syntax_notes", "song_syntax_more", "song_syntax_kit", "song_empty", "song_notes_empty"):
            self.assertNotRegex(music.WORDS[name].replace("C4 など", ""), r"[A-G][♯♭]?[0-9]", name)
        self.assertNotIn("song_text_of", js)

    def test_the_page_names_a_key_as_python_plans_it(self):
        """👀 What the page says before Python is there, against song_toon, in Node, for every key: a pressed key as the row it
        becomes (rowOf / midi_row), a chip's words (labelOf / row_label) and a chip's title (heard / the plan's note names)."""
        import shutil
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        js = music.audition_js("https://runtime.example/pyodide/")
        shown = self.rows(("I", 4), ("♭III", 4), ("V", 5), ("VII", 3), ("♭V", 6), ("II", 2), ("♭I", 5))
        labelled = [{"degree": "I", "octave": 5, "note_value": 4}, {"degree": "♭III", "octave": 2, "note_value": 8, "dots": 1}, {"degree": "I7", "on": "♭III", "octave": 4, "note_value": 2},
                    {"degree": None, "octave": 4, "note_value": 1}, {"sound": "snare", "note_value": 16}, {"sound": None, "note_value": 8, "dots": 1}]
        based = [{"degree": "I", "on": "III", "octave": 4, "note_value": 8}, {"degree": "ii7", "on": "♭VII", "octave": 4, "note_value": 8}]
        script = (re.search(r"const FLAT_NAMES = .+?;", js)[0] + re.search(r"const noteOfMidi = .+?;", js)[0]
                  + re.search(r"const NUMBER_ROW = .+?;", js)[0] + re.search(r"const DEGREES = .+?;\n", js)[0] + re.search(r"const MARKS = .+?;", js)[0]
                  + re.search(r"const DRUMS = .+?;", js)[0] + "let key, octave = 0, chords = false, kitOf = () => null; const words = {}, kitNames = () => [], voiceOf = () => 'piano', octaveOf = () => octave,"
                  " $ = () => ({value: key}), box = {querySelector: () => ({checked: chords})};"
                  + js[js.index("  const ROMAN = "):js.index("  // 🎼 A track's notes as chips")]
                  + js[js.index("  const labelOf = note => {"):js.index("  const drawNotes = box => {")]
                  + "const out = {labels: " + json.dumps(labelled, ensure_ascii=False) + ".map(row => labelOf(row))};"
                  " for (key of Object.keys(NUMBER_ROW)) { chords = false; out[key] = [Array.from({length: 37}, (_, i) => rowOf(48 + i, box)), ["
                  + ", ".join(f"(octave = {octave}, {json.dumps(shown, ensure_ascii=False)}.map(row => heard(row, box)))" for octave in (0, 1)) + "],"
                  " (octave = 0, chords = true, " + json.dumps(based, ensure_ascii=False) + ".map(row => heard(row, box)))]; }"
                  f" kitOf = () => {self.KIT}; out.drums = Array.from({{length: 24}}, (_, i) => rowOf(35 + i, box));"
                  " console.log(JSON.stringify(out))")
        got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(got["labels"], [self.toon.row_label(row) for row in labelled])          # 🏷 a chip says what row_label says
        self.assertEqual(got["drums"], [self.toon.midi_row(midi, "C", self.KIT) for midi in range(35, 59)])   # 🥁 a kit's sound by its name
        self.assertNotIn("♯", json.dumps(got, ensure_ascii=False))                              # ♭ no sharp in a row, a label or a title
        for key in self.KEYS:
            pressed, titles, chords = got[key]
            self.assertEqual(pressed, [self.toon.midi_row(midi, key) for midi in range(48, 85)], key)   # 🎹 as Python places it
            for line, transpose in zip(titles, (0, 12)):                                     # a title is the plan's name, with ♭ for a reader
                self.assertEqual([name.replace("♭", "b") for name in line], [note["note"] for note in self.toon.note_plan(shown, key=key, transpose=transpose)], key)
            for title, row in zip(chords, based):                                            # 🎹 "C/E": the chord's root, and the bass SSIS sounds first under it
                root, bass = re.fullmatch(r"([A-G]♭?)m?7?/([A-G]♭?)", title).groups()
                plan = self.toon.note_plan([row], key=key, chords=True)
                self.assertEqual((bass.replace("♭", "b"), root.replace("♭", "b")), (plan[0]["note"][:-1], plan[1]["note"][:-1]), (key, title))
        self.assertIn("const shownNote = name => typeof name === \"string\" ? name.replace(/^([A-G])b/, \"$1♭\") : name;", js)   # 👀 the timeline's names too

class AoiFormulaTests(unittest.TestCase):
    """📐 The studio's Hz and seconds against Aoi's unitcalc (vendor/unitcalc.py: exact fractions with units), not a second calculator:
    a pitch, a note value or a cochlea band the page uses that leaves its formula fails here."""

    def same(self, value, expression):
        from fractions import Fraction
        from scripts.cli_support import rich_markdown
        told = rich_markdown._equation_unitcalc().answer(expression)
        self.assertTrue(told["ok"], told)
        exact = Fraction(told["mid"])
        self.assertLessEqual(abs(Fraction(value) - exact), abs(exact) / 10 ** 12 + Fraction(told["rad"]), expression)

    def test_every_keypad_note_and_the_listening_chord_are_equal_tempered(self):
        signal, listen = music._signal(), load_module("portfolio_listen_lab", "scripts/listen_lab.py")
        for octave in range(1, 7):
            for step, name in enumerate(music.OCTAVE):
                self.same(signal.note_frequency(f"{name}{octave}"), f"440 Hz * 2^(({12 * (octave + 1) + step} - 69)/12) -> Hz")
        for hz, step in zip(listen.CHORD_HZ, (0, 4, 7), strict=True):
            self.same(hz, f"{listen.SINE_HZ} Hz * 2^({step}/12) -> Hz")

    def test_the_xy_pad_plays_and_shows_every_keys_scale(self):
        """🎼 Two octaves of each key the page offers (♯ minors too), in Node: the note is the key's own tonic + scale + 12 per 7 steps."""
        import json
        import shutil
        import subprocess
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        js = music.audition_js("https://runtime.example/pyodide/")
        body = js[js.index("      const semi = NUMBER_ROW["):js.index("      const yCut = ")]
        self.assertIn("playKey(note, octave, transpose, voice)", js)
        self.assertIn("const transpose = 12 * octaveOf(box);", js)
        self.assertIn("🎹 ${note}${octave} /", js)
        got = json.loads(subprocess.run(["node", "-e", re.search(r"const FLAT_NAMES = .+?;", js)[0] + re.search(r"const NUMBER_ROW = .+?;", js)[0]
            + "let key; const $ = id => ({value: id === 'song-key' ? key : 4}), out = {};"
            "for (key of Object.keys(NUMBER_ROW)) { out[key] = []; for (let step = 0; step < 14; step++) {" + body +
            "out[key].push(12 * (octave + 1) + FLAT_NAMES.indexOf(note));}} console.log(JSON.stringify(out))"],
            capture_output=True, text=True, check=True).stdout)
        letters, marks = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}, {"♯": 1, "♭": -1}   # the names read by hand, not by SSIS
        keys = [key for _, names in music.KEYS for key in names.split()]
        self.assertEqual(sorted(got), sorted(keys))
        for key in keys:
            tonic = letters[key[0]] + marks.get(key[1:2], 0)
            scale = (0, 2, 3, 5, 7, 8, 10) if key.endswith("m") else (0, 2, 4, 5, 7, 9, 11)
            self.assertEqual(got[key], [60 + tonic + 12 * octave + above for octave in (0, 1) for above in scale], key)

    def test_a_note_mark_lasts_its_value_at_the_songs_tempo(self):
        for row in music.DATA["notes"]:
            length = music._beside("song_toon").note_plan([{"degree": "I", "octave": 5, "note_value": row["value"]}], bpm=music.song()["bpm"])[0]["duration_us"]
            self.assertEqual(length, music._signal().note_plan("I" + row["mark"], bpm=music.song()["bpm"])[0]["duration_us"])   # the value is SSIS's mark
            self.same(length, f"60 s / {music.song()['bpm']} * 4 / {row['value']} -> us")

    def test_the_cochlea_bands_are_evenly_spaced_on_the_erb_scale(self):
        """👂 Glasberg & Moore: equal ERB-rate steps make 1 + 0.00437 f a geometric row, which unitcalc's roots can say (it has no log)."""
        count, low, high = map(int, re.search(r"(\d+) ERB 帯域: (\d+)–(\d+) Hz", music.WORDS["song_cochlea_about"]).groups())
        js = music.audition_js("https://runtime.example/pyodide/")
        self.assertIn(f"kwargs: {{rate, channels: {count}, low_hz: {low}, high_hz: {high}}}", js)          # 🐍 what the page asks SSIS for
        shown = json.loads(re.search(r"const COCHLEA_BANDS = (\[.+?\]);", js)[1])                          # 👂 the live panel's, from the same call
        self.assertEqual([row["hz"] for row in shown], [band["center_hz"] for band in music._signal().cochlear_bands(rate=8000, channels=count, low_hz=low, high_hz=high)])
        for band in music._signal().cochlear_bands(rate=8000, channels=count, low_hz=low, high_hz=high):
            part = f"{band['channel']}/{count - 1}"
            ratio = f"((1 + 0.00437*{low})^(1 - {part}) * (1 + 0.00437*{high})^({part}))"
            self.same(band["center_hz"], f"({ratio} - 1) / (0.00437/Hz) -> Hz")
            self.same(band["bandwidth_hz"], f"24.7 Hz * {ratio} -> Hz")


def test_vocal_room_uses_one_canonical_bundle_and_exact_shared_aliases():
    from scripts.cli_support import rich_markdown as rich
    root = Path(__file__).resolve().parents[1]
    rooms = rich.room_bundles(music.python_sources(root), "tools/listen/python.json")
    assert set(rooms["tools/python/cache.json"]) == {"pswlib/cacherecycle.py"}
    assert set(rooms["tools/python/cli.json"]) == {"cli_args.py"}
    source = json.loads(rich.waveform_room_bundle())
    assert source["vendor/cli_args.py"] == {"same": "cli_args.py"}
    assert source["vendor/makimonolib/_cacherecycle.py"] == {"same": "pswlib/cacherecycle.py"}
    assert "talkcompress.py" in source
    assert all("talkcompress.py" not in room for room in rooms.values())
    assert not any("pswlib/cacherecycle.py" in room for key, room in rooms.items() if key != "tools/python/cache.json")
    page = music.editor_html()
    assert page.count('id="song-vocal-import"') == 1 and page.count('id="song-vocal-pitch"') == 1
    assert re.search(r'<input[^>]*id="song-vocal-pitch"[^>]*disabled', page)
    assert not re.search(r'<input[^>]*id="song-vocal-pitch"[^>]*checked', page)
    import html
    vocal_note = re.search(r"""id="song-vocal-note" data-texts='([^']*)'""", page)
    texts = json.loads(html.unescape(vocal_note[1]))
    assert texts == {"ja": music.WORDS["song_vocal_note"], "en": music.WORDS["song_vocal_note_en"]}
    assert "利用許諾" in texts["ja"] and "音階OFF" in texts["ja"]
    assert "not embedded in TOON or MusicXML" in texts["en"]
    assert "credits separately" in texts["en"]
    assert re.search(r'<input[^>]*id="song-vocal-import"[^>]*aria-describedby="song-vocal-note"', page)



def test_vocal_decode_budget_counts_unique_samples_before_decoding():
    """The real player's local logical bound is distinct from JS process RAM."""
    if not shutil.which("node"):
        return
    js = music.audition_js("https://runtime.example/pyodide/")
    limits = js[js.index("const VOCAL_SOURCE_LIMIT"):js.index("let vocalCodec")]
    rule = js[js.index("const checkVocalDecodeBudget"):js.index("const vocalStoredBytes")]
    check = limits + rule + r"""
const words={song_vocal_decode_budget:"limit"};
const a={vocal:true,meta:{frames:4194304,channels:1}},
      b={vocal:true,meta:{frames:2097152,channels:2}},
      c={vocal:true,meta:{frames:1,channels:1}},
      legacy={buffer:{}};
const accepted=[checkVocalDecodeBudget([a,a,b,legacy]),checkVocalDecodeBudget([legacy]),
  checkVocalDecodeBudget([a],16777216)];
const rejected=[];
for(const [samples,already] of [[[a,b,c],0],[[a],16777217],[[b],33554432]]){
  try{checkVocalDecodeBudget(samples,already)}catch(error){rejected.push(error.message)}
}
console.log(JSON.stringify({accepted,rejected}));
"""
    done = subprocess.run(["node", "-e", check], check=True, capture_output=True, text=True)
    assert json.loads(done.stdout) == {
        "accepted": [33554432, 0, 16777216], "rejected": ["limit"] * 3}
