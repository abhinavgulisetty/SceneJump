"use strict";

const $ = selector => document.querySelector(selector);
const main = $("main"), list = $("#list"), query = $("#query"), sort = $("#sort");
const player = $("#player"), transcript = $("#transcript"), tracks = $("#tracks");
const timeline = $("#timeline"), follow = $("#follow"), help = $("dialog");
const mobile = matchMedia("(max-width: 820px)");
let videos = new Map(), video, cues = [], current = -1, position = 0, multipleFolders = false;
let listVersion = 0, trackVersion = 0;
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
    headers: {"X-SceneJump": "1"},
    keepalive: route === "progress"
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

// Only public view preferences belong in the address bar.
const filter = $("#filter"), panel = $("#panel"), queue = $("#queue");
const params = new URLSearchParams(location.search);
let view = ["watchlist", "saved"].includes(params.get("view")) ? params.get("view") : "library";
let phrase = params.get("phrase") === "1";
for (const select of [sort, filter]) {
  select.value = params.get(select.id);
  if (!select.value) select.selectedIndex = 0;
}
$("#phrase").setAttribute("aria-pressed", phrase);

function rememberView() {
  for (const [key, value] of Object.entries({view, filter: filter.value, sort: sort.value, phrase: Number(phrase)})) {
    params.set(key, value);
  }
  history.replaceState(null, "", "?" + params);
}

function showProgress(entry, item) {
  const progress = entry.querySelector("progress");
  const info = entry.querySelector("small");
  progress.hidden = !item.position_ms || !item.duration_ms;
  progress.max = item.duration_ms || 1;
  progress.value = item.position_ms;
  info.textContent = item.position_ms ? "Resume at " + time(item.position_ms) : item.folder;
  info.hidden = !item.position_ms && !multipleFolders;
}

function libraryEntry(item) {
  const entry = element("button", "entry");
  entry.dataset.video = item.digest;
  const path = [item.folder, item.name].filter(Boolean).join("/");
  entry.title = [path, item.width + "×" + item.height, ...item.tracks.map(track => track.label)].join("\n");
  const thumb = element("span", "thumb");
  const img = element("img");
  img.alt = "";
  img.loading = "lazy";
  img.onerror = () => img.remove();
  img.src = "thumbnail?video=" + item.digest;
  thumb.append(icon("films"), img);
  if (item.duration_ms) thumb.append(element("time", "", time(item.duration_ms)));
  const details = element("span", "details");
  const progress = element("progress");
  progress.setAttribute("aria-label", "Playback progress");
  details.append(element("strong", "", title(item)), element("small"), progress);
  entry.append(thumb, details);
  showProgress(entry, item);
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
  const cue = cues[current]?.id ?? selectedCue;
  const match = cue && list.querySelector('[data-cue="' + cue + '"]');
  const entry = match || (video && list.querySelector('[data-video="' + CSS.escape(video.digest) + '"]'));
  entry?.classList.add("chosen");
}

function orderedVideos(q = "") {
  let items = Array.from(videos.values());
  if (view === "watchlist") {
    return items.filter(item => item.queued_at).sort((a, b) => a.queued_at - b.queued_at);
  }
  if (q) {
    const terms = phrase ? [fold(q)] : fold(q).split(/\s+/);
    items = items.filter(item => {
      const name = fold(item.name);
      return terms.every(term => name.includes(term));
    });
  } else if (filter.value === "unfinished") {
    items = items.filter(item => item.position_ms > 0);
  }
  return items.sort((a, b) => {
    if (sort.value === "duration") return b.duration_ms - a.duration_ms;
    if (sort.value === "recent" && a.played_at !== b.played_at) return b.played_at - a.played_at;
    const key = sort.value === "folder" ? "folder" : "name";
    return a[key].localeCompare(b[key], undefined, {numeric: true});
  });
}

function appendVideos(items) {
  const more = element("button", "more", "Show more videos");
  let offset = 0;
  function append() {
    const rows = items.slice(offset, offset + 12).map(libraryEntry);
    offset += rows.length;
    more.before(...rows);
    more.hidden = offset >= items.length;
    selectEntry();
  }
  if (items.length) {
    list.append(more);
    more.onclick = append;
    append();
  }
}

async function renderList(offset = 0) {
  const version = ++listVersion;
  const q = query.value.trim();
  const browsing = !q && view === "library";
  sort.parentElement.hidden = filter.parentElement.hidden = !browsing;
  for (const button of document.querySelectorAll("nav [aria-pressed]")) {
    button.setAttribute("aria-pressed", button.id === view);
  }
  $("#summary").hidden = browsing || view === "watchlist";
  $("#summary").textContent = q ? "Search results" : "Saved scenes";
  const items = !offset && view !== "saved" ? orderedVideos(q) : [];
  const canAdvance = view === "watchlist" && items.length > 1;
  $("#autoplay").parentElement.hidden = !canAdvance;
  if (!canAdvance) $("#autoplay").checked = false;
  $(".bar").hidden = view === "watchlist" && !canAdvance;
  if (!offset) {
    list.removeAttribute("aria-busy");
    list.replaceChildren();
    list.scrollTop = 0;
    appendVideos(items);
  }
  if (!q && view !== "saved") {
    if (!list.children.length) list.append(element("p", "notice", view === "watchlist" ?
      "Choose Watch later on a video to add it here." : "Play a video in your browser to resume it here."));
    return;
  }
  list.setAttribute("aria-busy", "true");
  try {
    const page = await api("scenes", {q, phrase: Number(phrase), offset});
    if (version !== listVersion) return;
    list.querySelector(".moreScenes")?.remove();
    const terms = new Set(fold(q).match(/[\p{L}\p{N}]+/gu));
    list.append(...page.items.map(scene => sceneEntry(scene, terms)));
    if (page.more) {
      const more = element("button", "more moreScenes", "Show more scenes");
      more.onclick = () => renderList(offset + page.items.length);
      list.append(more);
    }
    if (!list.children.length) list.append(element("p", "notice", q ?
      (phrase ? "No matches. Try fewer words or turn off exact phrase." : "No matches. Try fewer words.") :
      "Use the bookmark beside a transcript line to save a scene here."));
  } catch (error) {
    if (version === listVersion) notify(error.message);
  } finally {
    if (version === listVersion) list.removeAttribute("aria-busy");
  }
  selectEntry();
}

function switchList(nextView) {
  clearTimeout(debounce);
  if (mobile.matches) player.pause();
  query.value = "";
  view = nextView;
  $("#clear").hidden = true;
  $("#hint").hidden = false;
  main.classList.remove("viewing");
  rememberView();
  renderList();
}

query.oninput = () => {
  if (view !== "library") {
    view = "library";
    rememberView();
  }
  ++listVersion;
  if (mobile.matches) player.pause();
  main.classList.remove("viewing");
  $("#clear").hidden = !query.value;
  $("#hint").hidden = !!query.value;
  clearTimeout(debounce);
  debounce = setTimeout(renderList, 160);
};
$("#clear").onclick = $("#library").onclick = () => switchList("library");
$("#watchlist").onclick = () => switchList("watchlist");
$("#saved").onclick = () => switchList("saved");
sort.onchange = filter.onchange = () => {
  rememberView();
  renderList();
};
$("#phrase").onclick = () => {
  phrase = !phrase;
  $("#phrase").setAttribute("aria-pressed", phrase);
  rememberView();
  if (query.value.trim()) query.oninput();
};

function updateQueue() {
  const queued = Boolean(video.queued_at);
  queue.setAttribute("aria-pressed", queued);
  queue.querySelector("use").setAttribute("href", queued ? "#check" : "#plus");
  queue.querySelector("span").textContent = queued ? "In watchlist" : "Watch later";
  queue.title = queued ? "Remove from watchlist" : "Add to watchlist";
}

queue.onclick = async () => {
  const item = video;
  queue.disabled = true;
  try {
    const result = await api(item.queued_at ? "unqueue" : "queue", {video: item.digest}, true);
    item.queued_at = result.queued_at;
    updateQueue();
    if (view === "watchlist") renderList();
  } catch (error) {
    notify(error.message);
  } finally {
    queue.disabled = false;
  }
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
    if (view === "saved") renderList();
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
  if (panel.hidden) return;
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
  if (panel.hidden || timeline.hidden) return;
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
  if (panel.hidden || timeline.hidden) return;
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
timeline.onmousemove = e => timeline.title = time(duration() * e.offsetX / timeline.clientWidth);
// Browsing a search result or moving the scrubber while paused is a preview.
let playing = false, lastWrite = 0;
let pending = Promise.resolve();

function savePosition(ms) {
  const item = video;
  if (!item || ms === item.position_ms) return;
  lastWrite = performance.now();
  const firstPlay = !item.position_ms;
  item.position_ms = ms;
  $("#restart").hidden = !ms;
  const entry = list.querySelector('[data-video="' + CSS.escape(item.digest) + '"]');
  if (entry) showProgress(entry, item);
  if ((firstPlay || !ms) && filter.value === "unfinished" && view === "library" && !query.value.trim()) renderList();

  // Preserve order if a pause or reset follows a periodic checkpoint.
  pending = pending.then(async () => {
    const result = await api("progress", {video: item.digest, ms}, true);
    item.played_at = result.played_at;
  }).catch(error => notify(error.message));
}

function checkpoint() {
  if (!playing) return;
  let ms = Math.round(player.currentTime * 1000);
  if (player.ended || (video.duration_ms && ms >= video.duration_ms)) ms = 0;
  savePosition(ms);
}

function stopTracking() {
  checkpoint();
  playing = false;
}

player.onplaying = () => {
  playing = true;
  lastWrite = performance.now();
};
player.onpause = stopTracking;
player.onended = async () => {
  if (!player.ended) return;
  savePosition(0);
  if (view !== "watchlist" || !$("#autoplay").checked) return;
  const items = orderedVideos();
  const index = items.indexOf(video);
  if (index < 0 || index + 1 >= items.length) return;
  selectVideo(items[index + 1]);
  try {
    await player.play();
  } catch {
    notify("Could not play the next video. Try mpv.");
  }
};
window.addEventListener("pagehide", checkpoint);
document.addEventListener("visibilitychange", () => { if (document.hidden) checkpoint(); });
$("#restart").onclick = () => {
  seek(0);
  savePosition(0);
};
player.ontimeupdate = () => {
  if (player.readyState && !player.error) sync(Math.round(player.currentTime * 1000));
  if (performance.now() - lastWrite >= 5000) checkpoint();
};
player.onloadedmetadata = measureTimeline;
function previewFrame() {
  if (!video) return;
  const still = $("#still");
  $("#unsupported").hidden = false;
  still.hidden = true;
  still.onload = () => still.hidden = false;
  still.src = "frame?" + new URLSearchParams({video: video.digest, ms: Math.round(position)});
  $("#unsupported time").textContent = time(position);
  $("#unsupported span span").textContent = "Open in mpv for playback";
  still.onerror = () => $("#unsupported span span").textContent = "Preview unavailable. Re-index or try mpv.";
}
player.onerror = previewFrame;
follow.onchange = () => { if (follow.checked) centerLine(); };

// Fetch the transcript only when requested. Search hits already include a timestamp.
let loadedTrack = "", selectedCue;
async function loadTrack() {
  const version = ++trackVersion;
  const track = tracks.value;
  transcript.replaceChildren();
  transcript.setAttribute("aria-busy", "true");
  try {
    const lines = track ? await api("transcript", {video: video.digest, track}) : [];
    if (version !== trackVersion) return;
    loadedTrack = track;
    cues = lines;
    transcript.classList.toggle("long", duration() >= 3600000);
    const rows = document.createDocumentFragment();
    cues.forEach((cue, index) => rows.append(cueRow(cue, index)));
    transcript.append(rows);
    if (!cues.length) transcript.append(element("p", "notice", "No dialogue indexed. Add an SRT or VTT file, or re-index with --transcribe."));
    measureTimeline();
    const index = cues.findIndex(cue => cue.id === selectedCue && cue.start_ms === position);
    sync(position, true, index);
  } catch (error) {
    if (version === trackVersion) notify(error.message);
  } finally {
    if (version === trackVersion) transcript.removeAttribute("aria-busy");
  }
}

function resetTrack() {
  ++trackVersion;
  loadedTrack = "";
  current = -1;
  cues = [];
  selectedCue = null;
  transcript.replaceChildren();
  transcript.removeAttribute("aria-busy");
  $(".transcriptHead").hidden = timeline.hidden = !tracks.value;
}

$("#toggleTranscript").onclick = () => {
  panel.hidden = !panel.hidden;
  $("#toggleTranscript").setAttribute("aria-expanded", !panel.hidden);
  if (!panel.hidden) {
    if (!loadedTrack || loadedTrack !== tracks.value) loadTrack();
    else {
      measureTimeline();
      centerLine();
    }
  }
};

function selectVideo(item, scene) {
  main.classList.add("viewing");
  const changing = video !== item;
  if (changing) {
    stopTracking();
    player.pause();
    video = item;
    $("#unsupported").hidden = true;
    player.src = "video?video=" + video.digest;
    $("#viewer h1").textContent = title(video);
    $("#viewer h1").title = video.name;
    tracks.replaceChildren();
    for (const track of video.tracks) tracks.add(new Option(track.label, track.id));
    updateQueue();
    $("#restart").hidden = !video.position_ms;
  }
  const changingTrack = changing || (scene && String(scene.track) !== tracks.value);
  if (scene) tracks.value = scene.track;
  if (changingTrack) resetTrack();
  if (scene) {
    selectedCue = scene.id;
    seek(scene.start_ms, cues.findIndex(cue => cue.id === scene.id));
  } else if (changing || player.paused) {
    selectedCue = null;
    seek(video.position_ms);
  } else centerLine();
  if (!panel.hidden && changingTrack) loadTrack();
  selectEntry();
}

tracks.onchange = () => {
  resetTrack();
  loadTrack();
};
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

const emptyTitle = $("#empty h1").textContent;
const emptyMessage = $("#empty p").textContent;
async function loadLibrary() {
  try {
    if (video) {
      player.pause();
      stopTracking();
      await pending;
    }
    const items = await api("library");
    videos = new Map(items.map(item => [item.digest, item]));
    multipleFolders = items.some(item => item.folder !== items[0].folder);
    $("#loading").hidden = true;
    main.hidden = !items.length;
    query.disabled = $("#phrase").disabled = !items.length;
    $("#empty").hidden = !!items.length;
    if (items.length) {
      renderList();
      selectVideo(videos.get(video?.digest) || orderedVideos()[0] || items[0]);
      main.classList.remove("viewing");
    } else {
      video = null;
      player.removeAttribute("src");
      $("#empty h1").textContent = emptyTitle;
      $("#empty p").textContent = emptyMessage;
      $("#copy").hidden = false;
      resetTrack();
    }
  } catch (error) {
    $("#loading").hidden = true;
    if (!video) {
      $("#empty").hidden = false;
      $("#empty h1").textContent = "Could not load the library";
      $("#empty p").textContent = error.message;
      $("#copy").hidden = true;
    } else notify(error.message);
  }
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
document.addEventListener("keydown", async event => {
  if (help.open || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "Escape") {
    if (query.value) switchList("library");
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
  if (event.key.toLowerCase() === "t" && !event.repeat) $("#toggleTranscript").click();
  if (event.key.toLowerCase() === "b" && !event.repeat) {
    const item = video;
    if (loadedTrack !== tracks.value) await loadTrack();
    if (item !== video) return;
    const button = transcript.children[current]?.querySelector(".save");
    if (button) button.click();
    else notify("No dialogue line at this time.");
  }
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
});
loadLibrary();
