"""The page shown in the Motor Music tab: a piano roll limited to what the printer can play."""

PAGE_HTML = r"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
:root { --surface: color-mix(in srgb, var(--orca-fg) 5%, var(--orca-bg));
  --surface-2: color-mix(in srgb, var(--orca-fg) 10%, var(--orca-bg));
  --line: color-mix(in srgb, var(--orca-border) 75%, transparent); --warn: #d9822b; --err: #e5484d;
  --lane0: var(--orca-accent); --lane1: #d9822b; --lane2: #6c8cff; }
* { box-sizing: border-box; }
html, body { height: 100%; margin: 0; }
body { background: var(--orca-bg); color: var(--orca-fg); font: 13px/1.45 var(--orca-font); }
.app { height: 100vh; display: grid; gap: 12px; padding: 12px; grid-template-columns: 300px minmax(0, 1fr); }
.side { display: flex; flex-direction: column; gap: 10px; overflow-y: auto; min-height: 0; }
.main { display: flex; flex-direction: column; gap: 10px; min-height: 0; min-width: 0; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 12px; }
h1 { font-size: 18px; margin: 0; } h2 { font-size: 13px; margin: 0 0 8px; }
summary { cursor: pointer; font-weight: 600; }
.muted { opacity: .72; font-size: 12px; } .row { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.stack { display: flex; flex-direction: column; gap: 8px; }
button, .button { background: var(--surface-2); color: inherit; border: 1px solid var(--line); border-radius: 6px;
  height: 28px; padding: 0 10px; font: inherit; cursor: pointer; display: inline-flex; align-items: center;
  justify-content: center; white-space: nowrap; flex: none; }
button.primary { background: var(--orca-accent); border-color: var(--orca-accent); color: #fff; }
#lanes button { border-color: currentColor; }
#lanes button.on { background: currentColor; outline: none; }
#lanes button.on span { color: #fff; }
button:disabled { opacity: .45; cursor: default; }
select, input[type=number], input[type=text] { background: var(--surface-2); color: inherit; border: 1px solid var(--line);
  border-radius: 6px; height: 28px; padding: 0 8px; font: inherit; min-width: 0; }
input[type=text] { flex: 1; }
#file { position: absolute; width: 1px; height: 1px; opacity: 0; }
.lane0 { color: var(--lane0); } .lane1 { color: var(--lane1); } .lane2 { color: var(--lane2); }
.toolbar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.toolbar .grow { flex: 1; }
.rollcard { flex: 1; min-height: 220px; display: grid; grid-template-columns: 52px minmax(0, 1fr); padding: 0; overflow: hidden; }
#keys { display: block; }
.rollwrap { overflow: auto; position: relative; }
#roll { display: block; cursor: crosshair; }
.warn { color: var(--warn); } .err { color: var(--err); }
#path { word-break: break-all; }
ol { margin: 0; padding-left: 18px; } li { margin-bottom: 3px; }
@media (max-width: 860px) { .app { grid-template-columns: 1fr; height: auto; } .rollcard { height: 360px; flex: none; } }
</style>
</head>
<body>
<div class="app">
  <div class="side">
    <div>
      <h1>Motor Music</h1>
      <div id="printer" class="muted">Checking the printer.</div>
    </div>
    <div class="card stack">
      <h2>Printer</h2>
      <div id="printerName" class="muted">Reading the printer preset.</div>
      <label class="stack" style="gap:4px">Structure
        <select id="structure" aria-label="Printer structure"></select>
      </label>
      <div id="printerInfo" class="muted"></div>
      <label class="stack" style="gap:4px">Sound
        <select id="soundMode" aria-label="Sound mode">
          <option value="motion">Motion: the head moves at each note's speed</option>
          <option value="native">Built-in tones: Bambu M1006, the head stays still</option>
        </select>
      </label>
      <div id="soundHint" class="muted"></div>
      <div id="printerWarn" class="warn" hidden>Not tested on this printer yet. Start with the tuning file, watch the first run and keep a hand near the stop button.</div>
    </div>
    <div class="card stack">
      <h2>Song</h2>
      <div class="row"><input id="songName" type="text" value="My song" maxlength="40" aria-label="Song name"><button id="save">Save</button></div>
      <div class="row">
        <button id="newSong">New</button>
        <label class="button" id="fileLabel">Import MIDI<input id="file" type="file" accept=".mid,.midi"></label>
        <button id="builtinSong">Test song</button>
      </div>
      <div class="row"><select id="saved" style="flex:1" aria-label="Saved songs"></select><button id="openSaved">Open</button></div>
    </div>
    <div class="card stack">
      <h2>Write</h2>
      <div class="row" id="lanes">
        <button data-lane="0" class="lane0 on"><span>Melody</span></button>
        <button data-lane="1" class="lane1"><span>Middle</span></button>
        <button data-lane="2" class="lane2"><span>Bass</span></button>
      </div>
      <div id="laneHint" class="muted"></div>
      <div class="row">
        <label>BPM <input id="bpm" type="number" min="40" max="240" step="1" value="120" style="width:70px"></label>
        <label>Grid <select id="grid"><option value="4">1/4</option><option value="8" selected>1/8</option><option value="16">1/16</option></select></label>
      </div>
      <label class="row">Volume <input id="volume" type="range" min="0" max="100" step="5" value="50" style="flex:1" aria-label="Volume"><b id="volumeValue">50</b></label>
      <div class="muted">50 is the tested setting. Higher moves the song up and runs faster, up to the printer's own speed and acceleration limits at 100. Lower is gentler.</div>
      <div class="muted">Click to add a note, drag to move it, drag its right edge to lengthen it, right-click to delete it. Gray rows are out of the printer's range for this lane.</div>
    </div>
    <details class="card">
      <summary>Tune to your printer</summary>
      <div class="stack" style="margin-top:8px">
        <div class="muted">Print the tuning file, read the note with a phone tuner (about 440 Hz) and enter what it shows.</div>
        <button id="makeTuning">Make tuning file</button>
        <div class="row"><input id="hz" type="number" min="100" max="2000" step="0.1" placeholder="Tuner reading, Hz" style="flex:1"><button id="applyTuning">Apply</button></div>
        <div class="row"><div class="muted" style="flex:1">Steps per mm: <b id="steps">-</b></div><button id="resetTuning">Reset</button></div>
        <h2 style="margin-top:8px">Z motor (bass lane)</h2>
        <div class="muted">The bed moves and the nozzle touches the bed once. Read the tone and enter it.</div>
        <button id="makeZTuning">Make Z tuning file</button>
        <div class="row"><input id="zHz" type="number" min="40" max="2000" step="0.1" placeholder="Tuner reading, Hz" style="flex:1"><button id="applyZTuning">Apply</button></div>
        <div class="row"><div class="muted" style="flex:1">Z steps per mm: <b id="zSteps">not tuned</b></div><button id="resetZTuning">Reset</button></div>
      </div>
    </details>
    <div id="msg" class="muted" role="status"></div>
  </div>
  <div class="main">
    <div class="card toolbar">
      <button id="play" class="primary">Play</button>
      <span id="clock" class="muted">0:00</span>
      <span class="grow"></span>
      <span id="problems" class="muted">No problems</span>
      <button id="zoomOut" aria-label="Zoom out">-</button><button id="zoomIn" aria-label="Zoom in">+</button>
    </div>
    <div class="card rollcard">
      <canvas id="keys"></canvas>
      <div class="rollwrap" id="rollwrap"><canvas id="roll"></canvas></div>
    </div>
    <div class="card stack">
      <div class="row"><h2 style="margin:0;flex:1">Play it on the printer</h2><button id="build" class="primary" disabled>Make printer file</button></div>
      <div class="row"><input id="path" type="text" readonly placeholder="The file appears here."><button id="openInOrca" class="primary" disabled>Open for Print plate</button><button id="copy" disabled>Copy path</button></div>
      <ol class="muted">
        <li>Empty the bed. The bed lowers 30 mm and the head moves across it. With bass notes the nozzle touches the bed once and the bed moves during the music. Heaters stay off and no filament moves.</li>
        <li>Press Open for Print plate. OrcaSlicer closes the current project (it asks to save it) and shows an empty preview. If that does not work, choose File &gt; Open and paste the path.</li>
        <li>Press Print plate, turn the calibrations and timelapse off, and send.</li>
      </ol>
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
var LANE_NAMES = ["Melody", "Middle", "Bass"];
var LANE_HINTS = {
  corexy: ["Motor A plays this lane.", "Motor B plays this lane.", "The Z motor plays this lane, so the bed moves."],
  cartesian: ["The X motor plays this lane.", "The Y motor plays this lane, so the bed moves.", "The Z motor plays this lane."],
  corexz: ["Both X motors play this lane.", "The Y motor plays this lane, so the bed moves.", "CoreXZ moves Z with the X motors, so this lane is off."]
};
var TONE_HINTS = ["The X motor sings this lane in place.", "The Y motor sings this lane in place.", "The Z motor sings this lane in place."];
var SOUND_HINTS = {
  motion: "Works on every printer. Notes dip briefly where the head turns around.",
  native: "Louder and steady, like Bambu's start tune. Our X1 Carbon refused these files when sent from OrcaSlicer (error 0500-4002); other Bambu models are untested.",
  unavailable: "Built-in tones exist only in Bambu Lab firmware."
};
var START_NAMES = { bambu: "tested Bambu start", generic: "portable start: home all, then lift" };
var OTHER_LANE_ALPHA = 0.35;
var PREVIEW_GAIN = 0.06, PREVIEW_LEAD_SECONDS = 0.05, PREVIEW_RELEASE = 0.01;
var NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
var BLACK_KEYS = [1, 3, 6, 8, 10];

var send = function (m) { window.orca.postMessage(m); };
var el = function (i) { return document.getElementById(i); };
var state = {
  score: { bpm: 120, notes: [] }, lane: 0, limits: null, ticksPerBeat: 480, beatWidth: DEFAULT_BEAT_WIDTH,
  problems: {}, songProblems: 0, selected: -1, drag: null, audio: null, playStart: 0, playing: false, structure: "corexy", sound: "motion"
};

function msg(text, kind) { var m = el("msg"); m.textContent = text || ""; m.className = kind || "muted"; }
function setPath(path) { el("path").value = path || ""; el("copy").disabled = !path; el("openInOrca").disabled = !path; }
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
function laneColor(lane) { return getComputedStyle(document.body).getPropertyValue("--lane" + lane).trim() || "#2f9e8f"; }

function drawRows(ctx, width) {
  for (var p = state.range.low; p <= state.range.high; p++) {
    var y = pitchToY(p);
    ctx.fillStyle = BLACK_KEYS.indexOf(p % 12) >= 0 ? "rgba(0,0,0,.18)" : "rgba(255,255,255,.03)";
    ctx.fillRect(0, y, width, ROW_HEIGHT);
    if (!pitchAllowed(state.lane, p)) { ctx.fillStyle = "rgba(128,128,128,.32)"; ctx.fillRect(0, y, width, ROW_HEIGHT); }
  }
}
function drawGridLines(ctx, width, height) {
  var grid = gridTicks();
  for (var t = 0, i = 0; tickToX(t) <= width; t += grid, i++) {
    var bar = t % (state.ticksPerBeat * BEATS_PER_BAR) === 0, beat = t % state.ticksPerBeat === 0;
    ctx.fillStyle = bar ? "rgba(255,255,255,.28)" : beat ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.05)";
    ctx.fillRect(Math.round(tickToX(t)), 0, 1, height);
  }
}
function drawNotes(ctx) {
  state.score.notes.forEach(function (n, index) {
    var x = tickToX(n.start), w = Math.max(3, tickToX(n.length)), y = pitchToY(n.pitch);
    ctx.globalAlpha = n.lane === state.lane ? 1 : OTHER_LANE_ALPHA;
    ctx.fillStyle = laneColor(n.lane);
    ctx.fillRect(x + 1, y + 1, w - 2, ROW_HEIGHT - 2);
    ctx.globalAlpha = 1;
    if (state.problems[index]) { ctx.strokeStyle = "#e5484d"; ctx.lineWidth = 2; ctx.strokeRect(x + 1, y + 1, w - 2, ROW_HEIGHT - 2); }
    if (index === state.selected) { ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, ROW_HEIGHT - 1); }
  });
}
function drawPlayhead(ctx, height) {
  if (!state.playing) return;
  var t = (state.audio.currentTime - state.playStart) * state.score.bpm * state.ticksPerBeat / 60;
  ctx.fillStyle = "#ffffff"; ctx.fillRect(Math.round(tickToX(t)), 0, 2, height);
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
  if (!info || !info.available) msg("The bass lane needs the Z motor tuned first. Open 'Tune to your printer'.", "warn");
  else msg(noteName(pitch) + " is outside the " + LANE_NAMES[state.lane].toLowerCase() + " range (" + noteName(info.low) + " to " + noteName(info.high) + ").", "warn");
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
  state.problems = {};
  setPath("");
  el("problems").textContent = "Checking..."; el("problems").className = "muted";
  el("build").disabled = true;  // until Python has checked this exact score
  relayout();
  send({ cmd: "score_check", score: state.score });
}

function showLane() {
  Array.prototype.forEach.call(el("lanes").children, function (b) { b.classList.toggle("on", parseInt(b.dataset.lane, 10) === state.lane); });
  var info = laneInfo(state.lane);
  var range = info && info.available ? " Range " + noteName(info.low) + " to " + noteName(info.high) + "." : " Not available on this printer setup.";
  var estimate = info && info.estimated ? " Z is not tuned yet, so the bass pitch is an estimate." : "";
  var hints = state.sound === "native" ? TONE_HINTS : (LANE_HINTS[state.structure] || LANE_HINTS.corexy);
  el("laneHint").textContent = hints[state.lane] + range + (state.sound === "native" ? "" : estimate);
  state.selected = -1;
  draw();
}
function showProblems(m) {
  state.problems = {};
  state.songProblems = 0;
  m.problems.forEach(function (p) { if (p.index === null) state.songProblems++; else state.problems[p.index] = p.reason; });
  var count = m.problems.length;
  el("problems").textContent = count ? count + " problem" + (count > 1 ? "s" : "") + ": " + m.problems[0].reason : "No problems · " + seconds(m.seconds);
  el("problems").className = count ? "err" : "muted";
  el("build").disabled = count > 0 || state.score.notes.length === 0;
  draw();
}
function loadScore(m) {
  state.score = m.score;
  el("bpm").value = m.score.bpm;
  if (m.name) el("songName").value = m.name;
  stopPreview();
  scoreChanged();
  var moved = m.folded ? " " + m.folded + " notes moved by octaves to fit." : "";
  var shift = m.transpose ? " The song moved " + (m.transpose / 12) + " octave(s)." : "";
  msg("Opened " + (m.name || "song") + "." + shift + moved, "muted");
}
function showSaved(list) {
  var select = el("saved"); select.textContent = "";
  list.forEach(function (name) { var o = document.createElement("option"); o.value = name; o.textContent = name; select.appendChild(o); });
  el("openSaved").disabled = list.length === 0;
}
function showPrinter(p) {
  state.structure = p.structure;
  var select = el("structure");
  if (!select.options.length) p.structures.forEach(function (o) {
    var option = document.createElement("option"); option.value = o.value; option.textContent = o.label; select.appendChild(option);
  });
  select.value = p.structure;
  el("printer").textContent = p.label;
  el("printerName").textContent = "From the OrcaSlicer preset: " + p.label;
  el("printerInfo").textContent = "Bed " + p.bed[0] + " x " + p.bed[1] + " mm, height " + p.bed[2] + " mm. " + p.motors + " motor" + (p.motors > 1 ? "s" : "") + " play an X move. Uses the " + START_NAMES[p.start] + ".";
  el("printerWarn").hidden = p.tested;
  showLane();
}

function showZSteps(steps) { el("zSteps").textContent = steps === null ? "not tuned" : steps.toFixed(2); }

function audioAvailable() { return !!(window.AudioContext || window.webkitAudioContext); }
function stopPreview() {
  if (state.audio) { try { state.audio.close(); } catch (e) {} }
  state.audio = null; state.playing = false; el("play").textContent = "Play"; draw();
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

window.orca.onMessage(function (m) {
  if (m.type === "init") {
    showPrinter(m.printer);
    el("volume").value = m.volume; el("volumeValue").textContent = m.volume;
    state.sound = m.sound;
    el("soundMode").value = m.sound;
    el("soundMode").options[1].disabled = !m.printer.native_available;
    el("soundHint").textContent = SOUND_HINTS[m.printer.native_available ? m.sound : "unavailable"];
    showLane();
    el("steps").textContent = m.steps.toFixed(2);
    showZSteps(m.z_steps);
  } else if (m.type === "score_limits") {
    state.limits = m.lanes; state.ticksPerBeat = m.ticks_per_beat;
    el("lanes").children[2].disabled = !m.lanes[2].available;
    if (!m.lanes[state.lane].available) state.lane = 0;
    showLane(); relayout();
    if (state.score.notes.length) send({ cmd: "score_check", score: state.score });
  } else if (m.type === "score_check") {
    showProblems(m);
  } else if (m.type === "score_built") {
    setPath(m.path);
    var size = Math.abs(m.octaves), plural = size > 1 ? "s" : "";
    var raised = m.octaves ? " The volume setting moved it " + (m.octaves > 0 ? "up " : "down ") + size + " octave" + plural + "." : "";
    msg("Printer file ready. About " + seconds(m.seconds) + " on the printer, " + seconds(m.music_seconds) + " of music." + raised, "muted");
  } else if (m.type === "score_saved") {
    showSaved(m.saved); el("saved").value = m.name; msg("Saved as " + m.name + ".", "muted");
  } else if (m.type === "score_list") {
    showSaved(m.saved);
  } else if (m.type === "score_loaded") {
    loadScore(m);
  } else if (m.type === "tuning_file" || m.type === "z_tuning_file") {
    setPath(m.path);
    msg("Tuning file ready. Print it and read the note with your tuner.", "muted");
  } else if (m.type === "tuning") {
    el("steps").textContent = m.steps.toFixed(2); msg("Tuning saved for this printer.", "muted"); send({ cmd: "score_limits" });
  } else if (m.type === "z_tuning") {
    showZSteps(m.z_steps); msg("Z tuning saved for this printer.", "muted"); send({ cmd: "score_limits" });
  } else if (m.type === "opened") {
    msg(m.ok ? "Opened in OrcaSlicer. Press Print plate at the top right, turn the calibrations off and send."
             : "OrcaSlicer could not be asked to open it. Choose File > Open and paste the path.", m.ok ? "muted" : "warn");
  } else if (m.type === "error") {
    msg(m.message, "err");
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
el("volume").addEventListener("input", function () { el("volumeValue").textContent = el("volume").value; });
el("volume").addEventListener("change", function () { send({ cmd: "volume_set", value: parseInt(el("volume").value, 10) }); });
el("soundMode").addEventListener("change", function () { send({ cmd: "sound_set", mode: el("soundMode").value }); });
el("structure").addEventListener("change", function () { send({ cmd: "machine_set", structure: el("structure").value }); });
el("bpm").addEventListener("change", function () {
  var bpm = Math.round(parseFloat(el("bpm").value));
  if (!(bpm >= 40 && bpm <= 240)) { el("bpm").value = state.score.bpm; msg("BPM must be 40 to 240.", "warn"); return; }
  state.score.bpm = bpm; scoreChanged();
});
el("grid").addEventListener("change", draw);
el("zoomIn").addEventListener("click", function () { state.beatWidth = Math.min(MAX_BEAT_WIDTH, state.beatWidth * ZOOM_STEP); relayout(); });
el("zoomOut").addEventListener("click", function () { state.beatWidth = Math.max(MIN_BEAT_WIDTH, state.beatWidth / ZOOM_STEP); relayout(); });
el("play").addEventListener("click", function () { if (state.playing) stopPreview(); else if (state.score.notes.length) startPreview(); });
el("newSong").addEventListener("click", function () { stopPreview(); state.score = { bpm: state.score.bpm, notes: [] }; el("songName").value = "My song"; scoreChanged(); });
el("builtinSong").addEventListener("click", function () { send({ cmd: "score_import", builtin: true }); });
el("save").addEventListener("click", function () { send({ cmd: "score_save", name: el("songName").value, score: state.score }); });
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
el("makeZTuning").addEventListener("click", function () { send({ cmd: "z_tuning_file" }); });
el("applyZTuning").addEventListener("click", function () {
  var hz = parseFloat(el("zHz").value);
  if (isNaN(hz)) { msg("Enter the frequency your tuner shows.", "err"); return; }
  send({ cmd: "z_tuning_apply", hz: hz });
});
el("resetZTuning").addEventListener("click", function () { send({ cmd: "z_tuning_reset" }); });
el("openInOrca").addEventListener("click", function () { if (el("path").value) send({ cmd: "open_file", path: el("path").value }); });
el("copy").addEventListener("click", function () { el("path").select(); document.execCommand("copy"); msg("Path copied.", "muted"); });
window.addEventListener("resize", relayout);

if (!audioAvailable()) { el("play").disabled = true; el("play").title = "This page cannot play sound."; }
relayout();
send({ cmd: "init" });
send({ cmd: "score_limits" });
send({ cmd: "score_list" });
</script>
</body>
</html>
"""
