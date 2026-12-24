"use strict";

const $ = selector => document.querySelector(selector);
const main = $("main"), list = $("#list"), query = $("#query"), sort = $("#sort");
const player = $("#player"), transcript = $("#transcript"), tracks = $("#tracks");
const timeline = $("#timeline"), follow = $("#follow"), help = $("dialog");
const mobile = matchMedia("(max-width: 820px)");
let videos = new Map(), video, cues = [], current = -1, position = 0;
let saved = false, phrase = false, listVersion = 0, trackVersion = 0;
let notification, debounce;

function element(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href", "#" + name);
  svg.setAttribute("aria-hidden", "true");
  svg.append(use);
  return svg;
}

function notify(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(notification);
  notification = setTimeout(() => toast.hidden = true, 3500);
}

async function api(route, params = {}, post = false) {
  const response = await fetch(route + "?" + new URLSearchParams(params), {
    method: post ? "POST" : "GET",
    headers: {"X-SceneJump": "1"}
  }).catch(() => { throw new Error("Connection lost. Check that scenejump ui is running."); });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

function time(ms) {
  const seconds = Math.floor(ms / 1000);
  const pad = n => String(n).padStart(2, "0");
  const hours = Math.floor(seconds / 3600);
  return (hours ? hours + ":" : "") + pad(Math.floor(seconds / 60) % 60) + ":" + pad(seconds % 60);
}

function title(item) {
  return item.name.replace(/\.[^.]+$/, "");
}

function libraryEntry(item) {
  const entry = element("button", "entry");
  entry.dataset.video = item.digest;
  entry.title = [item.folder, item.name].filter(Boolean).join("/");
  const thumb = element("span", "thumb");
  const img = element("img");
  img.alt = "";
  img.loading = "lazy";
  img.onerror = () => img.remove();
  img.src = "thumbnail?video=" + item.digest;
  thumb.append(icon("films"), img);
  if (item.duration_ms) thumb.append(element("time", "", time(item.duration_ms)));
  const details = element("span", "details");
  details.append(element("strong", "", title(item)));
  const info = element("small", "", item.name.split(".").pop().toUpperCase() + " · " + item.width + "×" + item.height);
  const source = element("small");
  if (item.tracks.length) source.append(icon("cc"), item.tracks[0].kind === "speech" ? "Speech" : "Subtitles");
  else source.textContent = "No dialogue";
  details.append(info, source);
  entry.append(thumb, details);
  entry.onclick = () => selectVideo(item);
  return entry;
}

// Keep every bit of catalog text out of HTML, including matched words.
function highlight(node, text, terms) {
  for (const word of text.split(/([\p{L}\p{N}]+)/u)) {
    if (word) node.append(terms.has(fold(word)) ? element("mark", "", word) : word);
  }
}

function fold(word) {
  return word.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
}

function sceneEntry(scene, terms) {
  const entry = element("button", "entry match");
  entry.dataset.cue = scene.id;
  const details = element("span", "details");
  const quote = element("p");
  highlight(quote, scene.text, terms);
  const item = videos.get(scene.digest);
  details.append(quote, element("strong", "", item ? item.name : "Refresh the index"));
  entry.append(element("time", "", time(scene.start_ms)), details);
  entry.onclick = () => item ? selectVideo(item, scene) : loadLibrary();
  return entry;
}

function selectEntry() {
  list.querySelector(".chosen")?.classList.remove("chosen");
  const key = saved || query.value.trim() ? "cue" : "video";
  const id = key === "video" ? video?.digest : cues[current]?.id;
  if (id) list.querySelector('[data-' + key + '="' + CSS.escape(String(id)) + '"]')?.classList.add("chosen");
}

async function renderList(offset = 0) {
  const version = ++listVersion;
  const q = query.value.trim();
  const browsing = !q && !saved;
  sort.parentElement.hidden = !browsing;
  $("#library").setAttribute("aria-pressed", !saved);
  $("#saved").setAttribute("aria-pressed", saved);
  $("#summary").textContent = q ? "Search results" : "Saved scenes";
  if (!offset) list.replaceChildren();
  if (browsing) {
    const items = Array.from(videos.values());
    $("#summary").textContent = items.length + (items.length === 1 ? " video" : " videos");
    items.sort((a, b) => sort.value === "duration" ? b.duration_ms - a.duration_ms :
      a[sort.value].localeCompare(b[sort.value], undefined, {numeric: true}));
    list.append(...items.map(libraryEntry));
  } else {
    try {
      const page = await api("scenes", {q, phrase: Number(phrase), offset});
      if (version !== listVersion) return;
      list.querySelector(".more")?.remove();
      const terms = new Set(fold(q).match(/[\p{L}\p{N}]+/gu));
      list.append(...page.items.map(scene => sceneEntry(scene, terms)));
      if (page.more) {
        const more = element("button", "more", "Show more");
        more.onclick = () => renderList(offset + page.items.length);
        list.append(more);
      }
      if (!list.children.length) list.append(element("p", "notice", q ?
        "No matches. Try fewer words or turn off exact phrase." :
        "Use the bookmark beside a transcript line to save a scene here."));
    } catch (error) {
      if (version === listVersion) notify(error.message);
    }
  }
  selectEntry();
}

function switchList(showSaved) {
  clearTimeout(debounce);
  query.value = "";
  saved = showSaved;
  $("#clear").hidden = true;
  $("#hint").hidden = false;
  main.classList.remove("viewing");
  renderList();
}

query.oninput = () => {
  saved = false;
  ++listVersion;
  if (mobile.matches) player.pause();
  main.classList.remove("viewing");
  $("#clear").hidden = !query.value;
  $("#hint").hidden = !!query.value;
  clearTimeout(debounce);
  debounce = setTimeout(renderList, 160);
};
$("#clear").onclick = $("#library").onclick = () => switchList(false);
$("#saved").onclick = () => switchList(true);
sort.onchange = () => renderList();
$("#phrase").onclick = () => {
  phrase = !phrase;
  $("#phrase").setAttribute("aria-pressed", phrase);
  if (query.value.trim()) query.oninput();
};

function updateBookmark(button, cue) {
  button.setAttribute("aria-pressed", Boolean(cue.saved));
  button.title = cue.saved ? "Remove from saved" : "Save scene";
  button.setAttribute("aria-label", button.title + " at " + time(cue.start_ms));
}

async function toggleBookmark(cue, button) {
  if (button.disabled) return;
  button.disabled = true;
  try {
    await api(cue.saved ? "remove" : "save", {video: video.digest, cue: cue.id}, true);
    cue.saved = !cue.saved;
    updateBookmark(button, cue);
    if (saved) renderList();
    notify(cue.saved ? "Scene saved" : "Scene removed");
    drawTimeline();
  } catch (error) {
    notify(error.message);
  } finally {
    button.disabled = false;
  }
}

function cueRow(cue, index) {
  const row = element("div", "cue");
  const jump = element("button");
  jump.append(element("time", "", time(cue.start_ms)), element("span", "", cue.text));
  jump.onclick = () => seek(cue.start_ms, index);
  const button = element("button", "save");
  button.append(icon("bookmark"));
  updateBookmark(button, cue);
  button.onclick = () => toggleBookmark(cue, button);
  row.append(jump, button);
  return row;
}

function centerLine() {
  const row = transcript.children[current];
  if (row) transcript.scrollTop = row.offsetTop - (transcript.clientHeight - row.offsetHeight) / 2;
}

function sync(ms, force = false, selected = -1) {
  position = ms;
  // Find the most recent line, retaining it through the gap before the next one.
  let left = 0, right = cues.length;
  while (left < right) {
    const mid = Math.floor((left + right) / 2);
    if (cues[mid].start_ms <= ms) left = mid + 1;
    else right = mid;
  }
  // Two speakers can have the same timestamp. Respect an explicit selection.
  const next = selected >= 0 ? selected :
    (cues[current]?.start_ms === cues[left - 1]?.start_ms ? current : left - 1);
  if (next !== current || force) {
    transcript.children[current]?.classList.remove("active");
    current = next;
    transcript.children[current]?.classList.add("active");
    if (follow.checked || force) centerLine();
    selectEntry();
  }
  drawTimeline();
}

function seek(ms, selected = -1) {
  ms = Math.max(0, Math.min(ms, duration() || ms));
  if (!player.error) player.currentTime = ms / 1000;
  sync(ms, true, selected);
  if (player.error) previewFrame();
}

function duration() {
  return video?.duration_ms || (Number.isFinite(player.duration) && player.duration * 1000) || cues.at(-1)?.end_ms || 0;
}

// Each column measures dialogue characters per second within that time bin.
let density = [];
function measureTimeline() {
  const width = timeline.clientWidth;
  const bins = Math.max(1, Math.floor(width / 5));
  const step = duration() / bins;
  density = new Array(bins).fill(0);
  if (step) {
    for (const cue of cues) {
      const rate = cue.text.length / (cue.end_ms - cue.start_ms);
      for (let i = Math.floor(cue.start_ms / step); i < bins && i * step < cue.end_ms; i++) {
        const overlap = Math.min(cue.end_ms, (i + 1) * step) - Math.max(cue.start_ms, i * step);
        density[i] += rate * overlap * 1000 / step;
      }
    }
  }
  timeline.width = width * devicePixelRatio;
  timeline.height = timeline.clientHeight * devicePixelRatio;
  timeline.getContext("2d").scale(devicePixelRatio, devicePixelRatio);
  timeline.setAttribute("aria-valuemax", duration());
  drawTimeline();
}

function drawTimeline() {
  const ctx = timeline.getContext("2d");
  const w = timeline.clientWidth, h = timeline.clientHeight, total = duration() || 1;
  ctx.clearRect(0, 0, w, h);
  const head = position / total * w;
  density.forEach((value, i) => {
    const x = i * w / density.length;
    const height = 3 + Math.min(value / 24, 1) * (h - 10);
    ctx.fillStyle = x < head ? "#c1f771" : "#585d65";
    ctx.fillRect(x, (h - height) / 2, 3, height);
  });
  ctx.fillStyle = "#c1f771";
  for (const cue of cues) {
    if (cue.saved) ctx.fillRect(cue.start_ms / total * w, 0, 4, 5);
  }
  ctx.fillRect(Math.min(w - 2, head), 0, 2, h);
  timeline.setAttribute("aria-valuenow", Math.round(position));
  timeline.setAttribute("aria-valuetext", time(position));
}

new ResizeObserver(measureTimeline).observe(timeline);
timeline.onclick = e => seek(duration() * e.offsetX / timeline.clientWidth);
timeline.onmousemove = e => timeline.title = "Dialogue density · " + time(duration() * e.offsetX / timeline.clientWidth);
player.ontimeupdate = () => {
  if (player.readyState && !player.error) sync(Math.round(player.currentTime * 1000));
};
player.onloadedmetadata = measureTimeline;
function previewFrame() {
  const still = $("#still");
  $("#unsupported").hidden = false;
  still.hidden = true;
  still.onload = () => still.hidden = false;
  still.src = "frame?" + new URLSearchParams({video: video.digest, ms: Math.round(position)});
  $("#unsupported span").textContent = time(position) + " · Open in mpv for playback";
  still.onerror = () => $("#unsupported span").textContent = "Preview unavailable. Re-index or try mpv.";
}
player.onerror = previewFrame;
follow.onchange = () => { if (follow.checked) centerLine(); };

async function loadTrack(scene) {
  const version = ++trackVersion;
  cues = [];
  current = -1;
  transcript.replaceChildren();
  $("#count").textContent = "";
  try {
    if (tracks.value) {
      const lines = await api("transcript", {video: video.digest, track: tracks.value});
      if (version !== trackVersion) return;
      cues = lines;
    }
    $("#count").textContent = cues.length.toLocaleString();
    transcript.classList.toggle("long", duration() >= 3600000);
    const rows = document.createDocumentFragment();
    cues.forEach((cue, index) => rows.append(cueRow(cue, index)));
    transcript.append(rows);
    if (!cues.length) transcript.append(element("p", "notice", "No dialogue indexed. Add an SRT or VTT file, or re-index with --transcribe."));
    measureTimeline();
    if (scene) seek(scene.start_ms, cues.findIndex(cue => cue.id === scene.id));
    else sync(position, true);
  } catch (error) {
    if (version === trackVersion) notify(error.message);
  }
}

function selectVideo(item, scene) {
  main.classList.add("viewing");
  if (video === item && (!scene || String(scene.track) === tracks.value)) {
    if (scene) seek(scene.start_ms, cues.findIndex(cue => cue.id === scene.id));
    else centerLine();
    return;
  }
  if (video !== item) {
    video = item;
    position = 0;
    $("#unsupported").hidden = true;
    player.src = "video?video=" + video.digest;
    $("h1").textContent = title(video);
    $("h1").title = video.name;
    tracks.replaceChildren();
    for (const track of video.tracks) tracks.add(new Option(track.label, track.id));
    tracks.parentElement.hidden = !video.tracks.length;
  }
  if (scene) tracks.value = scene.track;
  loadTrack(scene);
}

tracks.onchange = () => loadTrack();
$("#backToList").onclick = () => {
  player.pause();
  main.classList.remove("viewing");
};
$("#external").onclick = async () => {
  player.pause();
  try {
    await api("play", {video: video.digest, ms: Math.round(position)}, true);
    notify("Opening in mpv");
  } catch (error) {
    notify(error.message);
  }
};

async function loadLibrary() {
  try {
    const items = await api("library");
    videos = new Map(items.map(item => [item.digest, item]));
    main.hidden = !items.length;
    query.disabled = $("#phrase").disabled = !items.length;
    $("#empty").hidden = !!items.length;
    if (items.length) {
      renderList();
      selectVideo(videos.get(video?.digest) || listFirst(items));
      main.classList.remove("viewing");
    } else {
      player.pause();
    }
  } catch (error) {
    notify(error.message);
  }
}

function listFirst(items) {
  return videos.get(list.firstElementChild?.dataset.video) || items[0];
}

$("#refreshLibrary").onclick = $("#reload").onclick = loadLibrary;
$("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("#copy code").textContent);
    notify("Command copied");
  } catch {
    notify("Select the command to copy it manually.");
  }
};
$("#shortcuts").onclick = () => help.showModal();
document.addEventListener("keydown", event => {
  if (help.open || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "Escape") {
    if (query.value) switchList(false);
    query.blur();
    return;
  }
  if (event.target.matches("input,select")) return;
  if (event.key === "/") {
    event.preventDefault();
    query.focus();
    return;
  }
  if (event.key === "?") help.showModal();
  if (!video || (mobile.matches && !main.classList.contains("viewing"))) return;
  if (event.target === player) return;
  if (event.key === " " && !event.target.matches("button")) {
    event.preventDefault();
    if (player.paused) player.play().catch(() => notify("Try opening this video in mpv."));
    else player.pause();
  }
  if (["ArrowRight", "ArrowLeft"].includes(event.key)) {
    event.preventDefault();
    seek(position + (event.key === "ArrowRight" ? 5000 : -5000));
  }
  if (event.key.toLowerCase() === "b" && !event.repeat) transcript.children[current]?.querySelector(".save")?.click();
});
loadLibrary();
