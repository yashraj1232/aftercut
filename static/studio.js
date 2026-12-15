"use strict";

const get = id => document.getElementById(id);
const state = {
  file: null, project: null, clip: null, working: false, rendering: false,
  demoAvailable: false, maxBytes: 8 * 1024 ** 3,
};
const resultPlayer = get("player");
const clipList = get("clip-list");
const editFields = ["trim-start", "trim-end", "reframe-mode", "pan", "quality", "caption-srt", "burn"];
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const media = file => `/media/${state.project.id}/${file}`;

async function api(url, body) {
  const response = await fetch(url, body === undefined ? {cache: "no-store", headers: {"ngrok-skip-browser-warning":"1"}} : {
    method: "POST", headers: {"Content-Type": "application/json", "X-Aftercut-Request":"1","ngrok-skip-browser-warning":"1"}, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "Aftercut could not complete the request.");
  return data;
}

function fail(element, message) {
  element.hidden = !message;
  element.textContent = message || "";
}

function setWorking(value) {
  state.working = value;
  get("analyze-button").disabled = value || !state.file;
  get("demo-button").disabled = value || !state.demoAvailable;
  for (const id of ["dropzone", "hero-import", "profile", "clip-length", "clip-count", "history-open", "youtube-url", "youtube-button"]) {
    get(id).disabled = value;
  }
  get("auto-captions").disabled = value || get("auto-captions").dataset.available !== "true";
}

function prettySize(size) {
  if (size >= 1024 ** 3) return `${(size / 1024 ** 3).toFixed(2)} GB`;
  if (size >= 1024 ** 2) return `${(size / 1024 ** 2).toFixed(1)} MB`;
  return `${Math.ceil(size / 1024)} KB`;
}

function timecode(seconds, decimals = false) {
  const total = Math.round(seconds * 10);
  const secs = Math.floor(total / 10) % 60;
  const minutes = Math.floor(total / 600) % 60;
  const hours = Math.floor(total / 36000);
  const clock = `${hours ? `${hours}:` : ""}${hours ? String(minutes).padStart(2, "0") : minutes}:${String(secs).padStart(2, "0")}`;
  return decimals ? `${clock}.${total % 10}` : clock;
}

function selectedFile(file) {
  if (!file || state.working) return;
  if (!/\.(mp4|mov|mkv|webm|m4v)$/i.test(file.name)) {
    fail(get("upload-error"), "Choose an MP4, MOV, MKV, WebM, or M4V recording.");
    return;
  }
  if (!file.size || file.size > state.maxBytes) {
    fail(get("upload-error"), "Choose a non-empty recording up to 8 GB.");
    return;
  }
  fail(get("upload-error"), "");
  state.file = file;
  get("dropzone").classList.add("selected");
  get("drop-title").textContent = file.name;
  get("drop-tip").textContent = `${prettySize(file.size)} · Ready to analyze`;
  get("drop-types").textContent = "Click to replace recording";
  setWorking(false);
  get("workspace").scrollIntoView({block: "start"});
}

function currentOptions() {
  return {
    profile: get("profile").value, length: Number(get("clip-length").value),
    count: Number(get("clip-count").value), captions: get("auto-captions").checked,
  };
}

function status(progress, message) {
  get("operation").hidden = false;
  get("operation-progress").value = progress;
  get("operation-label").textContent = message;
  get("operation-percent").textContent = `${progress}%`;
}

function uploadFile() {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");
    xhr.responseType = "json";
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.setRequestHeader("X-Aftercut-Request", "1"); xhr.setRequestHeader("ngrok-skip-browser-warning", "1");
    xhr.setRequestHeader("X-Filename", encodeURIComponent(state.file.name));
    xhr.setRequestHeader("X-Analysis", JSON.stringify(currentOptions()));
    xhr.upload.onprogress = event => {
      if (event.lengthComputable) status(Math.min(100, Math.round(event.loaded / event.total * 100)), "Copying recording to local workspace");
    };
    xhr.onerror = () => reject(new Error("The connection to the local studio was interrupted."));
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300 && xhr.response) resolve(xhr.response);
      else reject(new Error(xhr.response?.error || "Could not import the recording."));
    };
    xhr.send(state.file);
  });
}

async function analyze(demo) {
  if (state.working || (demo ? !state.demoAvailable : !state.file)) return;
  if (state.rendering) {
    fail(get("upload-error"), "Wait for the current clip to finish rendering.");
    return;
  }
  setWorking(true);
  fail(get("upload-error"), "");
  get("workspace").scrollIntoView({block: "start"});
  status(0, demo ? "Loading the original synthetic sample" : "Copying recording to local workspace");
  try {
    const project = await (demo ? api("/api/demo", currentOptions()) : uploadFile());
    await openProject(project);
  } catch (error) {
    get("operation").hidden = true;
    fail(get("upload-error"), error.message);
  } finally {
    setWorking(false);
  }
}

async function openProject(project) {
  while (["reserving","queued", "analyzing", "downloading", "exporting","settling"].includes(project.state)) {
    status(project.progress, project.message);
    await delay(1500);
    project = await api(`/api/projects/${project.id}`);
  }
  if (["error","cancelled"].includes(project.state)) throw new Error(project.message);
  state.project = project;
  status(100, project.demo ? "Synthetic sample analyzed" : "Recording analyzed");
  get("preview-empty").hidden = true;
  get("player-stage").hidden = false;
  get("highlights").hidden = false;
  get("timeline").hidden = false;
  get("timeline-duration").textContent = timecode(project.sourceInfo.duration);
  get("highlight-count").textContent = `${project.clips.length} ${project.clips.length === 1 ? "CLIP" : "CLIPS"}`;
  selectClip(project.clips[0].id);
}

function tag(tagName, className, content) {
  const node = document.createElement(tagName);
  if (className) node.className = className;
  if (content) node.textContent = content;
  return node;
}

function clipCards() {
  clipList.replaceChildren(...state.project.clips.map(clip => {
    const button = tag("button", "clip-card");
    button.type = "button";
    button.dataset.clip = clip.id;
    button.setAttribute("aria-pressed", String(clip.id === state.clip.id));
    const image = tag("img");
    image.src = media(clip.poster);
    image.alt = "";
    const summary = tag("span", "clip-main");
    summary.append(tag("strong", "", clip.title),
      tag("span", "clip-time", `${timecode(clip.start, true)} – ${timecode(clip.end, true)}`),
      tag("span", "clip-reason", clip.reasons.join(" · ")));
    button.append(image, summary, tag("span", "clip-score", clip.score ? `${clip.score} pts` : "REVIEW"));
    if (clip.score) button.title = "Relative highlight signal score";
    return button;
  }));
}

function selectClip(id, focusCard = false) {
  const clip = state.project.clips.find(candidate => candidate.id === id);
  if (!clip) return;
  state.clip = clip;
  resultPlayer.poster = media(clip.poster);
  resultPlayer.src = media(clip.preview);
  get("preview-subtitle").textContent = `${clip.title} · ${timecode(clip.end - clip.start, true)}`;
  get("edit-description").textContent = state.project.name + (state.project.demo ? " · Original synthetic footage" : "");
  for (const [field, value] of [["trim-start", clip.start], ["trim-end", clip.end], ["reframe-mode", clip.mode],
    ["pan", Math.round(clip.pan * 100)], ["caption-srt", clip.srt]]) get(field).value = value;
  get("trim-start").max = state.project.sourceInfo.duration;
  get("trim-end").max = state.project.sourceInfo.duration;
  get("burn").checked = clip.burn;
  get("pan-control").hidden = clip.mode !== "manual";
  get("caption-note").textContent = clip.captionNote || "Review speech captions before export. If you trim the clip, adjust the cue times as needed.";
  clearRender();
  if (clip.export) {
    get("download-mp4").href = media(clip.export) + "?download";
    get("download-mp4").hidden = false;
    if (clip.exportSrt) {
      get("download-srt").href = media(clip.exportSrt) + "?download";
      get("download-srt").hidden = false;
    }
    get("render-status").textContent = "Your 1080p clip is ready to download.";
  }
  clipCards();
  if (focusCard) clipList.querySelector(`[data-clip="${id}"]`)?.focus({preventScroll: true});
  drawActivity();
}

function drawActivity() {
  if (!state.project || !state.clip) return;
  const canvas = get("activity-chart");
  const width = canvas.clientWidth;
  const height = 44;
  if (!width) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  canvas.style.height = `${height}px`;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  const {envelope, sourceInfo} = state.project;
  const max = Math.max(.2, ...envelope);
  const x = state.clip.start / sourceInfo.duration * width;
  const end = state.clip.end / sourceInfo.duration * width;
  ctx.fillStyle = "#e1fc691c";
  ctx.fillRect(x, 0, end - x, height);
  const stride = width / envelope.length;
  envelope.forEach((amplitude, index) => {
    const pos = index * stride;
    const bar = 3 + amplitude / max * 34;
    ctx.fillStyle = pos < end && pos + stride > x ? "#dcfa69" : "#6b548a";
    ctx.fillRect(pos + .5, (height - bar) / 2, Math.max(1, stride - 1.4), bar);
  });
}

function clearRender() {
  get("download-mp4").hidden = true;
  get("download-srt").hidden = true;
  get("render-status").textContent = "";
  fail(get("render-error"), "");
}

function setRendering(value) {
  state.rendering = value;
  get("export-button").disabled = value;
  get("refresh-preview").disabled = value;
  for (const field of editFields) get(field).disabled = value;
  for (const button of clipList.querySelectorAll("button")) button.disabled = value;
}

async function render(preview) {
  if (state.rendering || !state.clip) return;
  if (state.working) {
    fail(get("render-error"), "Wait for recording analysis to finish before rendering.");
    return;
  }
  clearRender();
  if (get("trim-start").value === "" || get("trim-end").value === "") {
    fail(get("render-error"), "Enter both the in and out points.");
    return;
  }
  const settings = {
    start: Number(get("trim-start").value), end: Number(get("trim-end").value),
    mode: get("reframe-mode").value, pan: Number(get("pan").value) / 100,
    quality: preview ? 640 : Number(get("quality").value),
    srt: get("caption-srt").value, burn: get("burn").checked,
  };
  setRendering(true);
  get("render-status").textContent = preview ? "Preparing updated preview…" : "Preparing export…";
  try {
    const clipId = state.clip.id;
    let task = await api(`/api/projects/${state.project.id}/clips/${clipId}/render`, settings);
    while (task.state === "queued" || task.state === "rendering") {
      get("render-status").textContent = task.message + "…";
      await delay(1500);
      task = await api(`/api/renders/${task.id}`);
    }
    if (task.state === "error") throw new Error(task.message);
    if (preview) {
      state.project = await api(`/api/projects/${state.project.id}`);
      selectClip(clipId);
      get("render-status").textContent = "Vertical preview updated.";
    } else {
      get("download-mp4").href = media(task.video) + "?download";
      get("download-mp4").hidden = false;
      if (task.srt) {
        get("download-srt").href = media(task.srt) + "?download";
        get("download-srt").hidden = false;
      }
      get("render-status").textContent = `Export ready · ${settings.quality} × ${settings.quality * 16 / 9} · H.264 MP4`;
    }
  } catch (error) {
    get("render-status").textContent = "";
    fail(get("render-error"), error.message);
  } finally {
    setRendering(false);
  }
}

async function showHistory() {
  if (state.working || state.rendering) return;
  const dialog = get("history-dialog");
  const list = get("history-list");
  list.textContent = "Loading recordings…";
  dialog.showModal();
  try {
    const recordings = await api("/api/projects");
    if (!recordings.length) {
      list.textContent = "Imported recordings and demo sessions will appear here.";
      return;
    }
    list.replaceChildren(...recordings.map(entry => {
      const button = tag("button");
      button.type = "button";
      button.append(tag("strong", "", entry.name), tag("small", "", entry.state));
      button.addEventListener("click", async () => {
        dialog.close();
        setWorking(true);
        fail(get("upload-error"), "");
        get("workspace").scrollIntoView({block: "start"});
        try {
          await openProject(await api(`/api/projects/${entry.id}`));
        } catch (error) {
          get("operation").hidden = true;
          fail(get("upload-error"), error.message);
        } finally {
          setWorking(false);
        }
      });
      return button;
    }));
  } catch (error) {
    list.textContent = error.message;
  }
}

async function initialize() {
  setWorking(false);
  try {
    const capabilities = await api("/api/health");
    const account = await api("/api/account");
    get("local-status").lastChild.textContent = account.account.local ? " LOCAL WORKSPACE" :
      account.account.unlimited ? " OWNER" : " " + account.account.available + " CREDITS";
    state.demoAvailable = capabilities.demo;
    state.maxBytes = capabilities.maxBytes;
    get("auto-captions").dataset.available = String(capabilities.speech);
    get("auto-captions").checked = capabilities.speech;
    if (!capabilities.speech) get("caption-capability").textContent = "Manual captions available";
  } catch {
    get("local-status").classList.add("unavailable");
    get("local-status").lastChild.textContent = " SERVER UNAVAILABLE";
    fail(get("upload-error"), "The local server is unavailable. Restart Aftercut and reload this page.");
  }
  setWorking(false);
}

function pickFile() {
  document.querySelector(".local-import").open = true;
  if (!state.working) get("video-input").click();
}

get("hero-import").addEventListener("click", () => {
  get("workspace").scrollIntoView({block: "start"});
  get("youtube-url").focus({preventScroll: true});
});
get("dropzone").addEventListener("click", pickFile);
get("video-input").addEventListener("change", event => {
  selectedFile(event.target.files[0]);
  event.target.value = "";
});
const dropzone = get("dropzone");
dropzone.addEventListener("dragover", event => {
  event.preventDefault();
  if (!state.working) dropzone.classList.add("dragging");
});
dropzone.addEventListener("dragleave", event => {
  if (!dropzone.contains(event.relatedTarget)) dropzone.classList.remove("dragging");
});
dropzone.addEventListener("drop", event => {
  event.preventDefault();
  dropzone.classList.remove("dragging");
  selectedFile(event.dataTransfer.files[0]);
});
window.addEventListener("dragover", event => {
  if (event.dataTransfer.types.includes("Files")) event.preventDefault();
});
window.addEventListener("drop", event => {
  if (event.dataTransfer.types.includes("Files")) event.preventDefault();
});
get("analyze-button").addEventListener("click", () => analyze(false));
get("demo-button").addEventListener("click", () => analyze(true));
get("history-open").addEventListener("click", showHistory);
get("history-close").addEventListener("click", () => get("history-dialog").close());
clipList.addEventListener("click", event => {
  const card = event.target.closest("[data-clip]");
  if (card && !state.rendering) selectClip(Number(card.dataset.clip), true);
});
get("reframe-mode").addEventListener("change", () => {
  get("pan-control").hidden = get("reframe-mode").value !== "manual";
});
for (const field of editFields) get(field).addEventListener("input", clearRender);
get("refresh-preview").addEventListener("click", () => render(true));
get("export-button").addEventListener("click", () => render(false));
window.addEventListener("resize", drawActivity);
resultPlayer.addEventListener("error", () => {
  if (state.clip) get("preview-subtitle").textContent = "Preview could not play. Try the MP4 export.";
});

const hero = document.querySelector(".hero");
if (matchMedia("(pointer: fine) and (prefers-reduced-motion: no-preference)").matches) {
  hero.addEventListener("pointermove", event => {
    const rect = hero.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - .5;
    const y = (event.clientY - rect.top) / rect.height - .5;
    hero.style.setProperty("--move-x", `${x * 14}px`);
    hero.style.setProperty("--move-y", `${y * 8}px`);
  });
  hero.addEventListener("pointerleave", () => {
    hero.style.removeProperty("--move-x");
    hero.style.removeProperty("--move-y");
  });
}

initialize();

const projectToOpen = new URLSearchParams(location.search).get("project");
if (projectToOpen && /^[a-f0-9]{32}$/.test(projectToOpen)) {
  setWorking(true);
  api("/api/projects/"+projectToOpen).then(openProject).catch(error =>
    fail(get("upload-error"),error.message)).finally(()=>setWorking(false));
}

get("youtube-form").addEventListener("submit", async event => {
  event.preventDefault();
  if (state.working || state.rendering) return;
  setWorking(true);
  fail(get("upload-error"), "");
  status(0, "Starting automatic clips");
  try {
    const project = await api("/api/youtube", {
      url: get("youtube-url").value.trim(), settings: currentOptions(),
    });
    await openProject(project);
    get("highlights").scrollIntoView({block: "start"});
  } catch (error) {
    get("operation").hidden = true;
    fail(get("upload-error"), error.message);
  } finally {
    setWorking(false);
  }
});
