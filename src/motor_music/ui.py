"""The page shown in the Motor Music tab: a piano roll limited to what the printer can play."""

PAGE_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
:root { --surface: color-mix(in srgb, var(--orca-fg) 5%, var(--orca-bg));
  --surface-2: color-mix(in srgb, var(--orca-fg) 10%, var(--orca-bg));
  --line: color-mix(in srgb, var(--orca-border) 75%, transparent); --warn: color-mix(in srgb, #d06a10 75%, var(--orca-fg)); --err: #d13438;
  --lane0: var(--orca-accent); --lane1: color-mix(in srgb, #d06a10 85%, var(--orca-fg)); }
* { box-sizing: border-box; scrollbar-color: color-mix(in srgb, var(--orca-fg) 45%, transparent) transparent; }
input { accent-color: var(--orca-accent); }
#msg, #problems { flex: 1; min-width: 0; } /* their class changes with the message */
[hidden] { display: none !important; }
html, body { height: 100%; margin: 0; }
body { background: var(--orca-bg); color: var(--orca-fg); font: 13px/1.45 var(--orca-font); }
.app { height: 100vh; display: grid; gap: 12px; padding: 12px; grid-template-columns: 310px minmax(0, 1fr); }
.side { display: flex; flex-direction: column; gap: 10px; overflow-y: auto; min-height: 0; }
.side > * { flex: none; }
.main { display: flex; flex-direction: column; gap: 10px; min-height: 0; min-width: 0; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 12px; }
h1 { font-size: 18px; margin: 0; } h2 { font-size: 13px; margin: 0; }
summary { cursor: pointer; font-weight: 600; }
.muted { opacity: .75; font-size: 12px; } .row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.stack { display: flex; flex-direction: column; gap: 8px; }
.grow { flex: 1; min-width: 0; }
.app button, .app .button { background: var(--surface-2); color: inherit; border: 1px solid var(--line); border-radius: 6px;
  height: 28px; padding: 0 10px; font: inherit; cursor: pointer; display: inline-flex; align-items: center;
  justify-content: center; white-space: nowrap; flex: none; }
.app button.primary { background: var(--orca-accent); border-color: var(--orca-accent); color: var(--orca-accent-fg, #fff); }
button:focus-visible, .button:focus-within, summary:focus-visible { outline: 2px solid var(--orca-accent); outline-offset: 1px; }
.app #lanes button.lane0 { color: var(--lane0); } .app #lanes button.lane1 { color: var(--lane1); }
.app #lanes button { border-color: currentColor; }
.app #lanes button.on { background: currentColor; }
#lanes button.on span { color: #fff; }
.app button:disabled { opacity: .45; cursor: default; }
select, input[type=number], input[type=text] { background: var(--surface-2); color: inherit; border: 1px solid var(--line);
  border-radius: 6px; height: 28px; padding: 0 8px; font: inherit; min-width: 0; }
label.check { display: flex; gap: 8px; align-items: flex-start; }
label.check input { margin: 2px 0 0; flex: none; }
#file { position: absolute; width: 1px; height: 1px; opacity: 0; }
.toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
/* The row may shrink below its content: #keys has a fixed height, which would hold the grid open when the card gets smaller. */
.rollcard { flex: 1; min-height: 200px; display: grid; grid-template: minmax(0, 1fr) / 52px minmax(0, 1fr); padding: 0; overflow: hidden; }
#keys { display: block; }
.rollwrap { overflow: auto; position: relative; }
#roll { display: block; cursor: crosshair; }
.warn { color: var(--warn); } .err { color: var(--err); }
.tag { border: 1px solid var(--warn); color: var(--warn); border-radius: 4px; padding: 1px 6px; font-size: 11px; font-weight: 600; }
.note { border-left: 3px solid var(--warn); padding-left: 8px; }
.steps { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 8px 6px; align-items: start; }
.steps > b { line-height: 28px; }
.steps > div { min-height: 28px; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
@media (max-width: 860px) { .app { grid-template-columns: 1fr; height: auto; } .rollcard { height: 360px; flex: none; } }
</style>
</head>
<body>
<div class="app">
  <div class="side">
    <div>
      <div class="row"><h1>Motor Music</h1><span class="tag">Experimental</span></div>
      <div class="muted">Play a melody on the motors of a Bambu Lab X1 Carbon. Two test files have played on one. No song made with this version has played yet.</div>
    </div>
    <div class="card stack">
      <div class="row"><h2>Printer preset</h2><span id="printerName">Reading the printer preset.</span></div>
      <div id="deviceInfo" class="muted"></div>
      <div id="blocker" class="note" hidden></div>
    </div>
    <div class="card stack">
      <h2>Song</h2>
      <div class="row">
        <button id="builtinSong">First melody</button>
        <label class="button" id="fileLabel">Import MIDI<input id="file" type="file" accept=".mid,.midi"></label>
        <button id="newSong">New</button>
      </div>
      <div class="row"><input id="songName" class="grow" type="text" value="My song" maxlength="40" aria-label="Song name"><button id="save">Save</button></div>
      <div id="saveNote" class="note" role="alert" hidden></div>
      <div class="row"><select id="saved" class="grow" aria-label="Saved songs"></select><button id="openSaved">Open</button></div>
    </div>
    <div class="card stack">
      <h2>Notes</h2>
      <div class="row" id="lanes" role="group" aria-label="Lane to write in">
        <button data-lane="0" class="lane0 on"><span>Melody</span></button>
        <button data-lane="1" class="lane1"><span>Middle</span></button>
      </div>
      <div id="laneHint" class="muted"></div>
      <div class="muted">Click to add a note, drag to move it, drag its right edge to lengthen it, right-click to delete it. Gray rows are out of this lane's range.</div>
      <div class="row">
        <label>BPM <input id="bpm" type="number" min="40" max="240" step="1" value="120" style="width:70px"></label>
        <label>Grid <select id="grid"><option value="4">1/4</option><option value="8" selected>1/8</option><option value="16">1/16</option></select></label>
      </div>
    </div>
    <details class="card" id="tuneCard">
      <summary>Tune the pitch (optional)</summary>
      <div class="stack" style="margin-top:8px">
        <div class="muted">The pitch is an estimate, and nobody has measured it yet. A song may sound higher or lower than Play here.</div>
        <div class="muted">1. Make the tuning file and send it like a song. It plays one note four times.<br>2. Read the note with a tuner app on your phone. The plugin aims at 440 Hz.<br>3. Enter what the app shows.<br>The tuning file has not been played on a printer yet.</div>
        <button id="makeTuning" disabled>Make tuning file</button>
        <div class="row"><input id="hz" class="grow" type="number" min="100" max="2000" step="0.1" placeholder="Tuner reading, Hz" aria-label="Tuner reading in Hz"><button id="applyTuning">Apply</button></div>
        <div class="row"><div class="muted grow">Steps per mm: <b id="steps">-</b></div><button id="resetTuning">Reset</button></div>
      </div>
    </details>
  </div>
  <div class="main">
    <div class="card toolbar">
      <button id="play">Play here</button>
      <span id="clock" class="muted">0:00</span>
      <span id="problems" class="muted grow">No notes yet</span>
      <button id="fix" hidden>Remove notes that cannot play</button>
      <button id="zoomOut" aria-label="Zoom out">-</button><button id="zoomIn" aria-label="Zoom in">+</button>
    </div>
    <div class="card rollcard">
      <canvas id="keys"></canvas>
      <div class="rollwrap" id="rollwrap"><canvas id="roll"></canvas></div>
    </div>
    <div class="card stack">
      <h2>Play it on the printer</h2>
      <div class="steps">
        <b>1</b><div><button id="build" class="primary" disabled>Make printer file</button><span id="buildBlocked" class="warn" hidden>The note under Printer preset says why this is off.</span><span id="msg" class="muted grow" role="status"></span></div>
        <b>2</b><div><label class="check"><input id="plateReady" type="checkbox" disabled><span>The build plate is on the printer and empty, and nothing is in the way of the head or the bed.</span></label></div>
        <b>3</b><div><button id="openInOrca" class="primary" disabled>Open for Print plate</button><span class="muted grow"><b>This closes your open project: save it first.</b> If OrcaSlicer asks how to open the file, choose <b>Open as project</b>.</span></div>
        <b>4</b><div><span>In <b>Preview</b>, check that the window title starts with <b id="songFile"></b> and that <b>Print plate</b> is on. If not, this song did not open: do not print.</span></div>
        <b>5</b><div><span>Press <b>Print plate</b>. In the send window, check that the printer is your X1 Carbon with a 0.4 mm nozzle, turn every calibration and the timelapse off, then send. Stay beside the printer; its screen has Stop.</span></div>
      </div>
      <div class="note" id="resendWarning">If OrcaSlicer says "Failed to start print job", look at the printer before you send again: the job may be running.</div>
      <details id="stepNotes">
        <summary>More about steps 3 to 5</summary>
        <div class="steps muted" style="margin-top:8px">
          <b>3</b><div><span>If a model with unsaved changes is open, the tab also writes a copy. When OrcaSlicer asks how to open the file, the answer it suggests opens nothing. If it asks to save your project or presets, save them.</span></div>
          <b>4</b><div><span>The plate is empty and Slice plate is gray. If the window title shows another name, or you still see your model, this song did not open.</span></div>
          <b>5</b><div><span><b>Print plate</b> opens OrcaSlicer's send window. The song declares one PLA filament and uses none.</span></div>
        </div>
      </details>
      <div id="copyInfo" class="note stack" hidden>
        <div><b id="copyTitle"></b> <span id="copyNote"></span>To get them back after the song, choose File &gt; Open Project (Ctrl+O) in OrcaSlicer, paste this path, and save the project somewhere else.</div>
        <div class="row"><input id="copyPath" class="grow" type="text" readonly aria-label="Path of the project copy"><button id="copyCopyPath">Copy path</button></div>
      </div>
      <div class="muted">Afterwards, press <b>Prepare</b> and answer Yes, open your own project again, and check the printer, plate type and presets before your next print.</div>
      <details id="jobNotes">
        <summary>What the song does, and what comes after it</summary>
        <div class="muted stack" style="margin-top:8px">
          <div>The job asks the printer to lower the bed by up to 30 mm and to home the head. Then the head moves back and forth above the plate, at least 40 mm in from its edges. The song sends no heating and no extrusion, and never sends the nozzle to the plate.</div>
          <div>The song file carries your own presets, plate type and filament colors, so opening it should not change them. Pressing <b>Prepare</b> and answering Yes closes the song and gives you a new, empty project. If a project copy is shown above, it holds the changes you had not saved at the time in its name. Open songs from this tab, not from OrcaSlicer's recent files.</div>
        </div>
      </details>
      <details id="pathCard">
        <summary>Open the file yourself</summary>
        <div class="muted" style="margin-top:8px">Do steps 1 and 2 first. Then write the file, choose File &gt; Open Project (Ctrl+O) in OrcaSlicer right away and paste the path. The file carries your settings, and a project copy your work, as they were when you pressed the button.</div>
        <div class="row" style="margin-top:8px"><button id="writeFile" disabled>Write the file</button><input id="path" class="grow" type="text" readonly placeholder="No file written yet" aria-label="Path of the printer file"><button id="copy" disabled>Copy path</button></div>
      </details>
    </div>
  </div>
</div>
<script>
var ROW_HEIGHT = 14;
var KEYS_WIDTH = 52;
var DEFAULT_BEAT_WIDTH = 48;
var MIN_BEAT_WIDTH = 12, MAX_BEAT_WIDTH = 192, ZOOM_STEP = 1.5;
var EMPTY_BEATS = 32, TRAILING_BEATS = 8, BEATS_PER_BAR = 4;
var PITCH_MARGIN = 3;
var RESIZE_HANDLE = 6;
var CHECKING = "Checking...";
var COPY_OF_THIS_SONG = "Project copy with your unsaved changes.", COPY_OF_AN_EARLIER_SONG = "Project copy from an earlier song.";
var EARLIER_COPY_NOTE = "The last song needed no copy: no model with unsaved changes was open. This one holds the changes you had not saved at the time in its name. ";
var CORNER_INSET = 2;  /* pixels: a corner itself can belong to the element beside it */
var NO_SONG_FILE = "the name shown here after step 1";
var LANE_NAMES = ["Melody", "Middle"];
var LANE_HINTS = ["Motor A plays this lane.", "Motor B plays this lane."];
var DEVICE_TEXT = {
  x1c: "The Device tab has an X1 Carbon selected.",
  other: "The Device tab has another printer selected.",
  unknown: "OrcaSlicer does not say which printer is on the Device tab. Check it yourself in step 5."
};
var LOAD_CHECK_MS = 8000;  /* long enough for OrcaSlicer to load the file or to ask how */
var SECONDS_PER_MINUTE = 60;
var OTHER_LANE_ALPHA = 0.35;
var PREVIEW_GAIN = 0.06, PREVIEW_LEAD_SECONDS = 0.05, PREVIEW_RELEASE = 0.01;
var NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
var BLACK_KEYS = [1, 3, 6, 8, 10];

var send = function (m) { window.orca.postMessage(m); };
var el = function (i) { return document.getElementById(i); };
var state = {
  score: { bpm: 120, notes: [] }, lane: 0, limits: null, ticksPerBeat: 480, beatWidth: DEFAULT_BEAT_WIDTH,
  problems: {}, selected: -1, drag: null, audio: null, playStart: 0, playing: false,
  blocked: true, setup: "", started: false, job: null, waitingForLoad: false, imported: "",
  songNumber: 0, songRevision: 0, ownName: "", replaceAsked: ""
};

/* In a narrow or short window this line can be far from the button that was pressed, so an error brings it into view. */
function msg(text, kind) {
  var m = el("msg"); m.textContent = text || ""; m.className = kind || "muted";
  if (kind === "err") m.scrollIntoView({ block: "nearest" });
}
/* A job is one checked song. The file itself is written only when a route below is used. */
function setJob(job, file) {
  el("songFile").textContent = file || NO_SONG_FILE;
  state.job = job; state.waitingForLoad = false;
  el("plateReady").checked = false; el("plateReady").disabled = job === null;
  setPath(""); showRoutes();
}
function setPath(path) { el("path").value = path; el("copy").disabled = !path; }
function showRoutes() {
  var ready = state.job !== null && el("plateReady").checked;
  el("openInOrca").disabled = !ready; el("writeFile").disabled = !ready;
}
function clearFile() { setJob(null); }
function handOver(how) { send({ cmd: "hand_over", how: how, job: state.job, plate_empty: el("plateReady").checked }); }
function count(n, one, many) { return n + " " + (n === 1 ? one : many); }
function lengthText(s) { return s < SECONDS_PER_MINUTE ? count(Math.round(s), "second", "seconds") : seconds(s) + " minutes"; }
function noteName(p) { return NOTE_NAMES[p % 12] + (Math.floor(p / 12) - 1); }
function seconds(s) { var w = Math.round(s); return Math.floor(w / 60) + ":" + String(w % 60).padStart(2, "0"); }
function gridTicks() { return state.ticksPerBeat * 4 / parseInt(el("grid").value, 10); }
function ticksToSeconds(t) { return t * 60 / (state.score.bpm * state.ticksPerBeat); }
function compareNotes(a, b) { return a.lane - b.lane || a.pitch - b.pitch || a.start - b.start || a.length - b.length; }

function laneInfo(lane) { return state.limits ? state.limits[lane] : null; }
function pitchAllowed(lane, pitch) {
  var info = laneInfo(lane);
  return !!(info && info.available && pitch >= info.low && pitch <= info.high);
}
function minimumTicks(lane, pitch) {
  var info = laneInfo(lane), grid = gridTicks();
  var minSeconds = info && info.min_seconds[String(pitch)] || 0;
  var ticks = minSeconds * state.score.bpm * state.ticksPerBeat / 60;
  return Math.max(grid, Math.ceil(ticks / grid) * grid);
}
function displayRange() {
  var low = 127, high = 0;
  (state.limits || []).forEach(function (l) { if (l.available) { low = Math.min(low, l.low); high = Math.max(high, l.high); } });
  state.score.notes.forEach(function (n) { low = Math.min(low, n.pitch); high = Math.max(high, n.pitch); });
  if (low > high) { low = 48; high = 72; }
  return { low: Math.max(0, low - PITCH_MARGIN), high: Math.min(127, high + PITCH_MARGIN) };
}
function songEnd() { return state.score.notes.reduce(function (end, n) { return Math.max(end, n.start + n.length); }, 0); }

function sizeCanvases() {
  var range = displayRange(), rows = range.high - range.low + 1;
  var beats = Math.max(EMPTY_BEATS, Math.ceil(songEnd() / state.ticksPerBeat) + TRAILING_BEATS);
  var roll = el("roll"), keys = el("keys"), scale = window.devicePixelRatio || 1;
  var width = beats * state.beatWidth, height = rows * ROW_HEIGHT;
  roll.style.width = width + "px"; roll.style.height = height + "px";
  roll.width = Math.round(width * scale); roll.height = Math.round(height * scale);
  keys.style.width = KEYS_WIDTH + "px"; keys.style.height = el("rollwrap").clientHeight + "px";
  keys.width = Math.round(KEYS_WIDTH * scale); keys.height = Math.round(el("rollwrap").clientHeight * scale);
  state.range = range;
}
function pitchToY(p) { return (state.range.high - p) * ROW_HEIGHT; }
function yToPitch(y) { return state.range.high - Math.floor(y / ROW_HEIGHT); }
function tickToX(t) { return t / state.ticksPerBeat * state.beatWidth; }
function xToTick(x) { return x / state.beatWidth * state.ticksPerBeat; }
var OTHER_NOTE_COLOR = "#808080";  /* a song from 0.6 can hold bass notes, which this version cannot play */
function laneColor(lane) { var button = el("lanes").children[lane]; return button ? getComputedStyle(button).color : OTHER_NOTE_COLOR; }
function textColor() { return getComputedStyle(document.body).color; }

function drawRows(ctx, width) {
  for (var p = state.range.low; p <= state.range.high; p++) {
    var y = pitchToY(p);
    ctx.fillStyle = BLACK_KEYS.indexOf(p % 12) >= 0 ? "rgba(128,128,128,.14)" : "rgba(128,128,128,.03)";
    ctx.fillRect(0, y, width, ROW_HEIGHT);
    if (!pitchAllowed(state.lane, p)) { ctx.fillStyle = "rgba(128,128,128,.32)"; ctx.fillRect(0, y, width, ROW_HEIGHT); }
  }
}
function drawGridLines(ctx, width, height) {
  var grid = gridTicks();
  ctx.fillStyle = textColor();  // follows OrcaSlicer's light and dark themes
  for (var t = 0, i = 0; tickToX(t) <= width; t += grid, i++) {
    var bar = t % (state.ticksPerBeat * BEATS_PER_BAR) === 0, beat = t % state.ticksPerBeat === 0;
    ctx.globalAlpha = bar ? 0.4 : beat ? 0.2 : 0.08;
    ctx.fillRect(Math.round(tickToX(t)), 0, 1, height);
  }
  ctx.globalAlpha = 1;
}
function drawNotes(ctx) {
  var colors = [0, 1, 2].map(laneColor), outline = textColor();
  state.score.notes.forEach(function (n, index) {
    var x = tickToX(n.start), w = Math.max(3, tickToX(n.length)), y = pitchToY(n.pitch);
    ctx.globalAlpha = n.lane === state.lane ? 1 : OTHER_LANE_ALPHA;
    ctx.fillStyle = colors[n.lane];
    ctx.fillRect(x + 1, y + 1, w - 2, ROW_HEIGHT - 2);
    ctx.globalAlpha = 1;
    if (state.problems[index]) { ctx.strokeStyle = "#e5484d"; ctx.lineWidth = 2; ctx.strokeRect(x + 1, y + 1, w - 2, ROW_HEIGHT - 2); }
    if (index === state.selected) { ctx.strokeStyle = outline; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, ROW_HEIGHT - 1); }
  });
}
function drawPlayhead(ctx, height) {
  if (!state.playing) return;
  var t = (state.audio.currentTime - state.playStart) * state.score.bpm * state.ticksPerBeat / 60;
  ctx.fillStyle = textColor(); ctx.fillRect(Math.round(tickToX(t)), 0, 2, height);
}
function drawKeys() {
  var keys = el("keys"), scale = window.devicePixelRatio || 1, ctx = keys.getContext("2d"), top = el("rollwrap").scrollTop;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.clearRect(0, 0, KEYS_WIDTH, keys.height);
  ctx.font = "10px sans-serif"; ctx.textBaseline = "middle";
  for (var p = state.range.low; p <= state.range.high; p++) {
    var y = pitchToY(p) - top, black = BLACK_KEYS.indexOf(p % 12) >= 0;
    ctx.fillStyle = black ? "#333" : "#ddd"; ctx.fillRect(0, y, KEYS_WIDTH, ROW_HEIGHT - 1);
    if (!pitchAllowed(state.lane, p)) { ctx.fillStyle = "rgba(128,128,128,.55)"; ctx.fillRect(0, y, KEYS_WIDTH, ROW_HEIGHT - 1); }
    if (p % 12 === 0) { ctx.fillStyle = "#111"; ctx.fillText(noteName(p), 4, y + ROW_HEIGHT / 2); }
  }
}
function draw() {
  if (!state.range) sizeCanvases();
  var roll = el("roll"), scale = window.devicePixelRatio || 1, ctx = roll.getContext("2d");
  var width = roll.width / scale, height = roll.height / scale;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.clearRect(0, 0, width, height);
  drawRows(ctx, width); drawGridLines(ctx, width, height); drawNotes(ctx); drawPlayhead(ctx, height);
  drawKeys();
}
function relayout() { sizeCanvases(); draw(); }

function noteAt(x, y) {
  var pitch = yToPitch(y), tick = xToTick(x);
  for (var i = state.score.notes.length - 1; i >= 0; i--) {
    var n = state.score.notes[i];
    if (n.lane === state.lane && n.pitch === pitch && tick >= n.start && tick < n.start + n.length) return i;
  }
  return -1;
}
function overlapsLane(candidate, skip) {
  return state.score.notes.some(function (n, i) {
    return i !== skip && n.lane === candidate.lane && candidate.start < n.start + n.length && n.start < candidate.start + candidate.length;
  });
}
function snap(tick) { var grid = gridTicks(); return Math.max(0, Math.round(tick / grid) * grid); }
function snapDown(tick) { var grid = gridTicks(); return Math.max(0, Math.floor(tick / grid) * grid); }

function startDrag(e) {
  if (e.button !== 0) return;
  var x = e.offsetX, y = e.offsetY, index = noteAt(x, y);
  if (index >= 0) {
    var n = state.score.notes[index], edge = tickToX(n.start + n.length);
    state.selected = index;
    state.drag = { index: index, mode: edge - x <= RESIZE_HANDLE ? "resize" : "move", original: Object.assign({}, n), x: x, y: y };
  } else {
    var pitch = yToPitch(y);
    if (!pitchAllowed(state.lane, pitch)) { refuseRow(pitch); return; }
    var note = { lane: state.lane, pitch: pitch, start: snapDown(xToTick(x)), length: minimumTicks(state.lane, pitch) };
    if (overlapsLane(note, -1)) { msg("Notes in one lane cannot overlap.", "warn"); return; }
    state.score.notes.push(note);
    state.selected = state.score.notes.length - 1;
    state.drag = { index: state.selected, mode: "resize", original: Object.assign({}, note), x: x, y: y, created: true };
  }
  draw();
}
function refuseRow(pitch) {
  var info = laneInfo(state.lane);
  if (info) msg(noteName(pitch) + " is outside the " + LANE_NAMES[state.lane].toLowerCase() + " range (" + noteName(info.low) + " to " + noteName(info.high) + ").", "warn");
}
function dragTo(e) {
  var d = state.drag;
  if (!d) return;
  var n = state.score.notes[d.index], next = Object.assign({}, n);
  if (d.mode === "resize") {
    next.length = Math.max(minimumTicks(n.lane, n.pitch), snap(xToTick(e.offsetX)) - n.start);
  } else {
    next.start = snap(d.original.start + xToTick(e.offsetX - d.x));
    var pitch = d.original.pitch + Math.round((d.y - e.offsetY) / ROW_HEIGHT);
    if (pitchAllowed(n.lane, pitch)) { next.pitch = pitch; next.length = Math.max(d.original.length, minimumTicks(n.lane, pitch)); }
  }
  if (!overlapsLane(next, d.index)) { state.score.notes[d.index] = next; draw(); }
}
function endDrag() {
  if (!state.drag) return;
  state.drag = null;
  scoreChanged();
}
function deleteNote(index) {
  if (index < 0) return;
  state.score.notes.splice(index, 1);
  state.selected = -1;
  scoreChanged();
}
function scoreChanged() {
  var keep = state.score.notes[state.selected];
  state.score.notes.sort(compareNotes);  // Python sorts the same way, so problem indexes match
  state.selected = keep ? state.score.notes.indexOf(keep) : -1;
  state.problems = {}; state.songRevision += 1;
  noteAtSave(""); clearFile(); msg("");
  el("problems").textContent = CHECKING; el("problems").className = "muted";
  el("build").disabled = true;  // until Python has checked this exact score
  relayout();
  send({ cmd: "score_check", score: state.score });
}

function showLane() {
  Array.prototype.forEach.call(el("lanes").children, function (b) { b.classList.toggle("on", parseInt(b.dataset.lane, 10) === state.lane); });
  var info = laneInfo(state.lane);
  var range = info ? " Range " + noteName(info.low) + " to " + noteName(info.high) + "." : "";
  el("laneHint").textContent = LANE_HINTS[state.lane] + range;
  state.selected = -1;
  draw();
}
function showProblems(m) {
  state.problems = {};
  m.problems.forEach(function (p) { if (p.index !== null) state.problems[p.index] = p.reason; });
  var found = m.problems.length, notes = state.score.notes.length;
  el("problems").textContent = found ? count(found, "problem", "problems") + ". First: " + m.problems[0].reason + "."
    : notes ? "Notes checked \u00b7 " + lengthText(m.seconds) : "No notes yet";
  el("fix").hidden = found === 0;
  el("problems").className = found ? "err" : "muted";
  el("build").disabled = state.blocked || found > 0 || notes === 0;
  if (state.imported) {
    msg(state.imported + (found ? " Some notes cannot play: press Remove notes that cannot play." : " Press Play here to listen."), found ? "warn" : "muted");
    state.imported = "";
  }
  draw();
}
function loadScore(m) {
  state.score = m.score;
  el("bpm").value = m.score.bpm;
  if (m.name) el("songName").value = m.name;
  startSong(m.saved ? m.name : "");
  stopPreview();
  var shift = m.transpose ? " The song moved " + (m.transpose > 0 ? "up " : "down ") + count(Math.abs(m.transpose) / 12, "octave", "octaves") + "." : "";
  var moved = m.folded ? " " + count(m.folded, "note", "notes") + " moved by octaves to fit the printer." : "";
  relayout(); showFirstNotes(); scoreChanged();
  state.imported = (m.name || "Song") + " is loaded." + shift + moved;  /* shown with the answer to the check */
}
function showFirstNotes() {
  if (!state.score.notes.length) return;
  var high = state.score.notes.reduce(function (top, n) { return Math.max(top, n.pitch); }, 0);
  el("rollwrap").scrollLeft = 0; el("rollwrap").scrollTop = Math.max(0, pitchToY(high) - PITCH_MARGIN * ROW_HEIGHT);
}
/* The number and the revision tell a late answer to Save which song it is about, and in which state. */
function startSong(savedName) { state.songNumber += 1; state.ownName = savedName; }
/* The only writer of the line under Save, of the button's name and of the permission to replace a saved song, so that
   the permission lasts exactly as long as the question about that song stands at the button. */
function noteAtSave(text, replaces) {
  state.replaceAsked = replaces || "";
  el("save").textContent = replaces ? "Replace" : "Save";
  el("saveNote").textContent = text; el("saveNote").hidden = !text;
  if (text) el("saveNote").scrollIntoView({ block: "nearest" });
}
function isOnScreen(element) {
  var box = element.getBoundingClientRect(), corners = [[box.left, box.top], [box.right, box.bottom]];
  return corners.every(function (corner, last) {
    var inward = last ? -CORNER_INSET : CORNER_INSET;
    return element.contains(document.elementFromPoint(corner[0] + inward, corner[1] + inward));
  });
}
/* Save replaces the song being edited, and another one only when the question about it can be seen. A double click is too
   fast for anyone to have read it. Python knows which files are the same. */
function saveSong(event) {
  if (state.replaceAsked && event.detail > 1) return;
  if (state.replaceAsked && !isOnScreen(el("saveNote"))) { el("saveNote").scrollIntoView({ block: "nearest" }); return; }
  send({ cmd: "score_save", name: el("songName").value, score: state.score, song: { number: state.songNumber, revision: state.songRevision }, may_replace: [state.ownName, state.replaceAsked] });
}
function askToReplace(name) {
  noteAtSave("A song named " + name + " is already saved. Press Replace to put this song in its place, or change the name.", name);
}
function showSaved(list) {
  var select = el("saved"); select.textContent = "";
  list.forEach(function (name) { var o = document.createElement("option"); o.value = name; o.textContent = name; select.appendChild(o); });
  if (!list.length) select.appendChild(new Option("No saved songs", ""));
  el("openSaved").disabled = list.length === 0;
}
function showPrinter(m) {
  state.blocked = m.blocker !== "";
  el("printerName").textContent = m.printer;
  el("deviceInfo").textContent = DEVICE_TEXT[m.device];
  el("blocker").textContent = m.blocker; el("blocker").hidden = el("buildBlocked").hidden = !state.blocked;
  el("makeTuning").disabled = state.blocked;
}
/* The plate is confirmed for one opening: by the next one, a print can be on it. */
function askForPlateAgain() { el("plateReady").checked = false; showRoutes(); }
/* True when something changed. A checked song belongs to the preset and tuning it was made with, so a change clears it. */
function noteSetup(m) {
  var setup = JSON.stringify([m.setup, m.blocker, m.device, m.steps]);
  if (setup === state.setup) return false;
  if (state.job !== null) { clearFile(); msg("The settings changed. Make the printer file again.", "warn"); }
  state.setup = setup;
  return true;
}
/* A model on the plate after the song was handed over means that the song did not open. */
function noteLoad(m) {
  if (!state.waitingForLoad) return;
  if (m.model_on_plate === null) return;  /* OrcaSlicer has no plate to look at */
  if (m.model_on_plate) {
    msg("The song is not open yet: your model is still on the plate. If OrcaSlicer asks, choose Open as project. If it does not ask, repeat steps 2 and 3, or use Open the file yourself.", "warn");
    return;
  }
  state.waitingForLoad = false;
  msg("The plate in OrcaSlicer is empty. Check the name in step 4 to be sure that it is this song.", "muted");
}
function askSetup() { send({ cmd: "init" }); }

function audioAvailable() { return !!(window.AudioContext || window.webkitAudioContext); }
function stopPreview() {
  if (state.audio) { try { state.audio.close(); } catch (e) {} }
  state.audio = null; state.playing = false; el("play").textContent = "Play here"; draw();
}
function startPreview() {
  var Context = window.AudioContext || window.webkitAudioContext, ctx = new Context();
  state.audio = ctx; state.playStart = ctx.currentTime + PREVIEW_LEAD_SECONDS; state.playing = true;
  state.score.notes.forEach(function (n) {
    var start = state.playStart + ticksToSeconds(n.start), end = start + ticksToSeconds(n.length);
    var osc = ctx.createOscillator(), gain = ctx.createGain();
    osc.type = "square"; osc.frequency.value = 440 * Math.pow(2, (n.pitch - 69) / 12);
    gain.gain.setValueAtTime(0, start); gain.gain.linearRampToValueAtTime(PREVIEW_GAIN, start + PREVIEW_RELEASE);
    gain.gain.setValueAtTime(PREVIEW_GAIN, end - PREVIEW_RELEASE); gain.gain.linearRampToValueAtTime(0, end);
    osc.connect(gain); gain.connect(ctx.destination); osc.start(start); osc.stop(end + PREVIEW_RELEASE);
  });
  el("play").textContent = "Stop";
  var total = ticksToSeconds(songEnd());
  (function tick() {
    if (!state.playing) return;
    var elapsed = ctx.currentTime - state.playStart;
    el("clock").textContent = seconds(Math.max(0, elapsed));
    if (elapsed > total) { stopPreview(); return; }
    draw(); requestAnimationFrame(tick);
  })();
}

/* An earlier copy stays in view, because it can be the only one with the user's work, but under another title. */
function showCopy(path) {
  if (path) { el("copyInfo").hidden = false; el("copyPath").value = path; }
  el("copyTitle").textContent = path ? COPY_OF_THIS_SONG : COPY_OF_AN_EARLIER_SONG;
  el("copyNote").textContent = path ? "" : EARLIER_COPY_NOTE;
}
function showHandOver(m) {
  setPath(m.path); askForPlateAgain();
  showCopy(m.copy);
  if (m.asked) {
    state.waitingForLoad = true;
    msg("Handed to OrcaSlicer. Go on with step 4.", "muted");
    setTimeout(askSetup, LOAD_CHECK_MS);
    return;
  }
  el("pathCard").open = true;
  msg(m.how === "write" ? "File written. Copy its path and open it in OrcaSlicer, then go on with step 4."
                        : "OrcaSlicer could not be asked to open the file. Open it yourself with the path below.", m.how === "write" ? "muted" : "warn");
}

window.orca.onMessage(function (m) {
  if (m.type === "init") {
    noteLoad(m);
    if (!noteSetup(m)) return;
    showPrinter(m); showLane();
    el("steps").textContent = m.steps.toFixed(2);
    send({ cmd: "score_limits" });
  } else if (m.type === "score_limits") {
    state.limits = m.lanes; state.ticksPerBeat = m.ticks_per_beat;
    showLane(); relayout();
    if (state.score.notes.length) send({ cmd: "score_check", score: state.score });
    else if (!state.started) send({ cmd: "score_import", builtin: true });
    state.started = true;
  } else if (m.type === "score_check") {
    showProblems(m);
  } else if (m.type === "job_made") {
    setJob(m.job, m.file);
    msg("Song checked: about " + seconds(m.seconds) + " on the printer (an estimate), " + seconds(m.music_seconds) + " of it music. Go on with step 2.", "muted");
  } else if (m.type === "score_playable") {
    state.score = m.score; scoreChanged();
    msg(count(m.removed, "note", "notes") + " removed. Press Play here to hear what is left.", "muted");
  } else if (m.type === "score_saved") {
    noteAtSave(""); showSaved(m.saved); el("saved").value = m.name; msg("Saved as " + m.name + ".", "muted");
    if (m.song.number === state.songNumber) {
      state.ownName = m.name;
      if (el("songName").value.toLowerCase() === m.name.toLowerCase()) el("songName").value = m.name;  /* not a name typed since */
    }
  } else if (m.type === "score_exists") {
    if (m.song.number === state.songNumber && m.song.revision === state.songRevision) askToReplace(m.name);
    else noteAtSave("Not saved: a song named " + m.name + " is already there, and the song on the screen has changed since. Press Save to be asked about it.");
  } else if (m.type === "score_list") {
    showSaved(m.saved);
  } else if (m.type === "score_loaded") {
    loadScore(m);
  } else if (m.type === "tuning_file") {
    setJob(m.job, m.file);
    msg("Tuning file checked. This is the tuning file, not the song on the screen. Send it with the steps below, and read the note with your tuner.", "muted");
  } else if (m.type === "tuning") {
    el("steps").textContent = m.steps.toFixed(2); msg("Tuning saved for this printer.", "muted"); askSetup();
  } else if (m.type === "handed_over") {
    showHandOver(m);
  } else if (m.type === "error") {
    if (el("problems").textContent === CHECKING) el("problems").textContent = "Not checked";
    if (m.command === "score_save") noteAtSave("Not saved: " + m.message + ".");
    else msg(m.message, "err");
  }
});

el("roll").addEventListener("mousedown", startDrag);
el("roll").addEventListener("mousemove", dragTo);
window.addEventListener("mouseup", endDrag);
el("roll").addEventListener("contextmenu", function (e) { e.preventDefault(); deleteNote(noteAt(e.offsetX, e.offsetY)); });
document.addEventListener("keydown", function (e) {
  if ((e.key === "Delete" || e.key === "Backspace") && document.activeElement.tagName !== "INPUT") deleteNote(state.selected);
});
el("rollwrap").addEventListener("scroll", drawKeys);
Array.prototype.forEach.call(el("lanes").children, function (b) {
  b.addEventListener("click", function () { state.lane = parseInt(b.dataset.lane, 10); showLane(); });
});
el("plateReady").addEventListener("change", showRoutes);
el("fix").addEventListener("click", function () { send({ cmd: "score_playable", score: state.score }); });
el("bpm").addEventListener("change", function () {
  var bpm = Math.round(parseFloat(el("bpm").value));
  if (!(bpm >= 40 && bpm <= 240)) { el("bpm").value = state.score.bpm; msg("BPM must be 40 to 240.", "warn"); return; }
  state.score.bpm = bpm; scoreChanged();
});
el("grid").addEventListener("change", draw);
el("zoomIn").addEventListener("click", function () { state.beatWidth = Math.min(MAX_BEAT_WIDTH, state.beatWidth * ZOOM_STEP); relayout(); });
el("zoomOut").addEventListener("click", function () { state.beatWidth = Math.max(MIN_BEAT_WIDTH, state.beatWidth / ZOOM_STEP); relayout(); });
el("play").addEventListener("click", function () { if (state.playing) stopPreview(); else if (state.score.notes.length) startPreview(); });
el("newSong").addEventListener("click", function () { stopPreview(); state.score = { bpm: state.score.bpm, notes: [] }; el("songName").value = "My song"; startSong(""); scoreChanged(); });
el("builtinSong").addEventListener("click", function () { send({ cmd: "score_import", builtin: true }); });
el("save").addEventListener("click", saveSong);
el("songName").addEventListener("input", function () { noteAtSave(""); });
el("openSaved").addEventListener("click", function () { if (el("saved").value) send({ cmd: "score_load", name: el("saved").value }); });
el("build").addEventListener("click", function () { send({ cmd: "score_build", score: state.score, title: el("songName").value }); });
el("file").addEventListener("change", function (ev) {
  var file = ev.target.files[0];
  if (!file) return;
  var reader = new FileReader();
  reader.onload = function () { send({ cmd: "score_import", name: file.name.replace(/\.midi?$/i, ""), data: String(reader.result).split(",")[1] }); };
  reader.onerror = function () { msg("This file could not be read.", "err"); };
  reader.readAsDataURL(file);
  ev.target.value = "";
});
el("makeTuning").addEventListener("click", function () { send({ cmd: "tuning_file" }); });
el("applyTuning").addEventListener("click", function () {
  var hz = parseFloat(el("hz").value);
  if (isNaN(hz)) { msg("Enter the frequency your tuner shows.", "err"); return; }
  send({ cmd: "tuning_apply", hz: hz });
});
el("resetTuning").addEventListener("click", function () { send({ cmd: "tuning_reset" }); });
el("openInOrca").addEventListener("click", function () { handOver("open"); });
el("writeFile").addEventListener("click", function () { handOver("write"); });
function copyPathFrom(field) { el(field).focus(); el(field).select(); msg(document.execCommand("copy") ? "Path copied." : "Select the path and press Ctrl+C.", "muted"); }
el("copy").addEventListener("click", function () { copyPathFrom("path"); });
el("copyCopyPath").addEventListener("click", function () { copyPathFrom("copyPath"); });
/* Not only the window changes the height of the grid: a fold or a longer note below it does too. */
new ResizeObserver(relayout).observe(el("rollwrap"));
window.addEventListener("resize", relayout);
/* The printer preset can change in Prepare while this tab is in the background. */
document.documentElement.addEventListener("mouseenter", function (e) { if (!e.buttons) askSetup(); });
window.addEventListener("focus", function () { if (!state.drag) askSetup(); });
document.addEventListener("visibilitychange", function () { if (!document.hidden && !state.drag) askSetup(); });

if (!audioAvailable()) { el("play").disabled = true; el("play").title = "This page cannot play sound."; }
clearFile();
relayout();
askSetup();
send({ cmd: "score_list" });
</script>
</body>
</html>
"""
