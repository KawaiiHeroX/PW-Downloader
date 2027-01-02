const ext = typeof browser !== "undefined" ? browser : chrome;
const API_BASE = "http://127.0.0.1:45678";

const els = {
  connBadge: document.getElementById("connBadge"),
  offlineBanner: document.getElementById("offlineBanner"),
  mpdPill: document.getElementById("mpdPill"),
  keyPill: document.getElementById("keyPill"),
  resetStreamBtn: document.getElementById("resetStreamBtn"),
  titleInput: document.getElementById("titleInput"),
  qualitySelect: document.getElementById("qualitySelect"),
  folderInput: document.getElementById("folderInput"),
  browseBtn: document.getElementById("browseBtn"),
  openFolderBtn: document.getElementById("openFolderBtn"),
  downloadBtn: document.getElementById("downloadBtn"),
  actionMsg: document.getElementById("actionMsg"),
  queueCount: document.getElementById("queueCount"),
  activeBox: document.getElementById("activeBox"),
  queueList: document.getElementById("queueList"),
  historyList: document.getElementById("historyList"),
  clearHistoryBtn: document.getElementById("clearHistoryBtn"),
};

let activeTabId = null;
let activeTabUrl = "";
let currentStream = { streamType: "", streamUrl: "", mpdUrl: "", keys: [] };
let appOnline = false;
let pollTimer = null;

function setActionMessage(text, isError = false) {
  els.actionMsg.textContent = text;
  els.actionMsg.classList.toggle("err", isError);
}

function getStreamUrl(stream) {
  return (stream && (stream.streamUrl || stream.mpdUrl)) || "";
}

function isYoutubeStream(stream) {
  if (!stream) return false;
  if (stream.streamType === "youtube") return true;
  return /(?:youtube\.com|youtu\.be)/i.test(getStreamUrl(stream));
}

function getCloudFrontExpirySeconds(url) {
  try {
    const u = new URL(url);
    const policy = u.searchParams.get("Policy");
    if (!policy) return null;
    let stdB64 = policy.replace(/-/g, "+").replace(/_/g, "=").replace(/~/g, "/");
    while (stdB64.length % 4 !== 0) stdB64 += "=";
    const parsed = JSON.parse(atob(stdB64));
    const epoch = parsed?.Statement?.[0]?.Condition?.DateLessThan?.["AWS:EpochTime"];
    if (typeof epoch === "number") {
      return Math.floor(epoch - Date.now() / 1000);
    }
  } catch (_) {}
  return null;
}

function updateDownloadButton() {
  const url = getStreamUrl(currentStream);
  const isYt = isYoutubeStream(currentStream);
  const remaining = !isYt && url ? getCloudFrontExpirySeconds(url) : null;
  const expired = remaining !== null && remaining <= 15;
  const ready = appOnline && Boolean(url) && !expired;

  els.downloadBtn.disabled = !ready;
  if (!appOnline) {
    els.downloadBtn.textContent = "Companion App Offline";
  } else if (!url) {
    els.downloadBtn.textContent = "Play Lecture to Detect Stream";
  } else if (expired) {
    els.downloadBtn.textContent = "Link Expired — Reload Lecture Page";
  } else {
    els.downloadBtn.textContent = "Download Lecture (MP4)";
  }
}

function renderStreamState(stream) {
  currentStream = stream || { streamType: "", streamUrl: "", mpdUrl: "", keys: [] };
  const url = getStreamUrl(currentStream);
  const isYt = isYoutubeStream(currentStream);
  const keyCount = (currentStream.keys || []).length;

  if (!url) {
    els.mpdPill.textContent = "Stream: Waiting";
    els.mpdPill.className = "pill warn";
    els.keyPill.textContent = "Keys: 0";
    els.keyPill.className = "pill warn";
    updateDownloadButton();
    return;
  }

  if (isYt) {
    els.mpdPill.textContent = "Source: YouTube";
    els.mpdPill.className = "pill ok";
    els.keyPill.textContent = "DRM: None";
    els.keyPill.className = "pill ok";
    updateDownloadButton();
    return;
  }

  const remaining = getCloudFrontExpirySeconds(url);
  if (remaining !== null && remaining <= 15) {
    els.mpdPill.textContent = "MPD: Expired";
    els.mpdPill.className = "pill err";
  } else if (remaining !== null && remaining < 180) {
    const mins = Math.max(1, Math.ceil(remaining / 60));
    els.mpdPill.textContent = `MPD: ~${mins}m left`;
    els.mpdPill.className = "pill warn";
  } else {
    els.mpdPill.textContent = "MPD: Ready";
    els.mpdPill.className = "pill ok";
  }

  els.keyPill.textContent = `Keys: ${keyCount}`;
  els.keyPill.className = `pill ${keyCount > 0 ? "ok" : "warn"}`;
  updateDownloadButton();
}

function setConnectionState(online) {
  appOnline = online;
  els.connBadge.textContent = online ? "Connected" : "App Offline";
  els.connBadge.className = `badge ${online ? "online" : "offline"}`;
  els.offlineBanner.classList.toggle("hidden", online);
  els.browseBtn.disabled = !online;
  els.openFolderBtn.disabled = !online;
  updateDownloadButton();
}

async function apiRequest(path, method = "GET", body = null) {
  const opts = { method, headers: {} };
  if (body !== null) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(`${API_BASE}${path}`, opts);
  return resp.json();
}

function makeJobCard(job, opts = {}) {
  const card = document.createElement("div");
  card.className = "job-card";

  const top = document.createElement("div");
  top.className = "job-top";

  const title = document.createElement("span");
  title.className = "job-title";
  title.textContent = job.title;
  title.title = job.title;
  top.appendChild(title);

  if (opts.onCancel) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `btn small ${opts.cancelStyle || "secondary"}`;
    btn.textContent = opts.cancelLabel || "Cancel";
    btn.addEventListener("click", () => opts.onCancel(job.id));
    top.appendChild(btn);
  }
  card.appendChild(top);

  const meta = document.createElement("div");
  meta.className = "job-meta";

  const left = document.createElement("span");
  left.className = `status-${job.status}`;
  left.textContent = opts.isHistory
    ? `${job.stage}${job.message ? " — " + job.message : ""}`
    : `${job.stage} (${job.quality})`;

  const right = document.createElement("span");
  right.textContent = opts.isActive
    ? `${job.progress}%${job.speed ? " • " + job.speed : ""}`
    : job.quality;

  meta.appendChild(left);
  meta.appendChild(right);
  card.appendChild(meta);

  if (opts.isActive) {
    const track = document.createElement("div");
    track.className = "progress-track";
    const fill = document.createElement("div");
    fill.className = "progress-fill";
    fill.style.width = `${Math.max(0, Math.min(100, job.progress || 0))}%`;
    track.appendChild(fill);
    card.appendChild(track);
  }

  return card;
}

function renderStatus(state) {
  if (state.settings) {
    if (state.settings.download_dir) {
      els.folderInput.value = state.settings.download_dir;
    }
    ext.storage.local.set({
      savedQuality: state.settings.quality,
      savedFolder: state.settings.download_dir,
    }).catch(() => {});
  }

  if (state.current || (state.queue && state.queue.length > 0)) {
    ext.runtime.sendMessage({ type: "START_QUEUE_WATCH" }).catch(() => {});
  }

  els.activeBox.replaceChildren();
  if (state.current) {
    els.activeBox.appendChild(
      makeJobCard(state.current, {
        isActive: true,
        cancelLabel: "Cancel",
        cancelStyle: "danger",
        onCancel: cancelJob,
      })
    );
  } else {
    const empty = document.createElement("div");
    empty.className = "empty-msg";
    empty.textContent = "No active download.";
    els.activeBox.appendChild(empty);
  }

  const queue = state.queue || [];
  els.queueCount.textContent = `${queue.length} queued`;
  els.queueList.replaceChildren();
  for (const item of queue) {
    els.queueList.appendChild(
      makeJobCard(item, {
        cancelLabel: "Remove",
        cancelStyle: "secondary",
        onCancel: cancelJob,
      })
    );
  }

  const history = state.history || [];
  els.historyList.replaceChildren();
  if (!history.length) {
    const empty = document.createElement("div");
    empty.className = "empty-msg";
    empty.textContent = "No completed downloads yet.";
    els.historyList.appendChild(empty);
  } else {
    for (const item of history.slice(0, 6)) {
      els.historyList.appendChild(makeJobCard(item, { isHistory: true }));
    }
  }
}

async function pollStatus() {
  if (activeTabId != null) {
    const fresh = await ext.runtime
      .sendMessage({ type: "GET_TAB_STREAM", tabId: activeTabId })
      .catch(() => null);
    if (fresh) currentStream = fresh;
  }
  renderStreamState(currentStream);
  try {
    const data = await apiRequest("/status");
    if (data && data.ok) {
      setConnectionState(true);
      renderStatus(data);
      return;
    }
  } catch (_) {}
  setConnectionState(false);
}

async function cancelJob(jobId) {
  try {
    await apiRequest("/cancel", "POST", { job_id: jobId });
    await pollStatus();
  } catch (_) {
    setActionMessage("Failed to cancel job.", true);
  }
}

async function init() {
  const stored = await ext.storage.local.get(["savedQuality", "savedFolder"]);
  if (stored.savedQuality) els.qualitySelect.value = stored.savedQuality;
  if (stored.savedFolder) els.folderInput.value = stored.savedFolder;

  const tabs = await ext.tabs.query({ active: true, currentWindow: true });
  const tab = tabs && tabs[0];
  if (tab && tab.id != null) {
    activeTabId = tab.id;
    activeTabUrl = tab.url || "";

    ext.tabs.sendMessage(activeTabId, { type: "RESCAN_STREAM" }).catch(() => {});

    const stream = await ext.runtime.sendMessage({ type: "GET_TAB_STREAM", tabId: activeTabId });
    renderStreamState(stream);

    try {
      const titleResp = await ext.tabs.sendMessage(activeTabId, { type: "GET_PAGE_TITLE" });
      if (titleResp && titleResp.title) {
        els.titleInput.value = titleResp.title;
      }
    } catch (_) {
      if (tab.title) {
        els.titleInput.value = tab.title
          .replace(/\s*[\|\-–]\s*(Physics\s*Wallah|PW\s*Live|PW).*$/i, "")
          .trim();
      }
    }
  }

  try {
    const health = await apiRequest("/health");
    if (health && health.ok) {
      setConnectionState(true);
      if (health.settings) {
        if (!stored.savedQuality && health.settings.quality) {
          els.qualitySelect.value = health.settings.quality;
        }
        if (health.settings.download_dir) {
          els.folderInput.value = health.settings.download_dir;
        }
      }
    }
  } catch (_) {
    setConnectionState(false);
  }

  await pollStatus();
  pollTimer = setInterval(pollStatus, 1200);
}

els.qualitySelect.addEventListener("change", async () => {
  const quality = els.qualitySelect.value;
  await ext.storage.local.set({ savedQuality: quality });
  if (appOnline) {
    apiRequest("/settings", "POST", { quality }).catch(() => {});
  }
});

els.folderInput.addEventListener("change", async () => {
  const download_dir = els.folderInput.value.trim();
  if (!download_dir || !appOnline) return;
  try {
    const data = await apiRequest("/settings", "POST", { download_dir });
    if (data.ok && data.settings) {
      els.folderInput.value = data.settings.download_dir;
      await ext.storage.local.set({ savedFolder: data.settings.download_dir });
      setActionMessage("Download folder saved.");
    } else {
      setActionMessage(data.error || "Invalid folder path.", true);
    }
  } catch (_) {}
});

els.browseBtn.addEventListener("click", async () => {
  setActionMessage("Select a folder in the dialog window...");
  try {
    const data = await apiRequest("/browse", "POST", {});
    if (data.ok && data.settings && data.settings.download_dir) {
      els.folderInput.value = data.settings.download_dir;
      await ext.storage.local.set({ savedFolder: data.settings.download_dir });
      setActionMessage(data.cancelled ? "Folder unchanged." : "Download folder saved.");
    } else {
      setActionMessage(data.error || "Could not pick folder.", true);
    }
  } catch (_) {
    setActionMessage("Companion app not reachable.", true);
  }
});

els.openFolderBtn.addEventListener("click", () => {
  apiRequest("/open-folder", "POST", {}).catch(() => {
    setActionMessage("Could not open folder.", true);
  });
});

els.downloadBtn.addEventListener("click", async () => {
  if (activeTabId != null) {
    const fresh = await ext.runtime
      .sendMessage({ type: "GET_TAB_STREAM", tabId: activeTabId })
      .catch(() => null);
    if (fresh && getStreamUrl(fresh)) {
      currentStream = fresh;
      renderStreamState(currentStream);
    }
  }

  const streamUrl = getStreamUrl(currentStream);
  if (!streamUrl) return;

  const isYt = isYoutubeStream(currentStream);
  const title = els.titleInput.value.trim() || "PW_Lecture";
  const quality = els.qualitySelect.value;
  const download_dir = els.folderInput.value.trim();

  els.downloadBtn.disabled = true;
  setActionMessage("Sending to companion app...");
  try {
    const data = await apiRequest("/download", "POST", {
      mpd_url: streamUrl,
      source_type: isYt ? "youtube" : "mpd",
      keys: isYt ? [] : (currentStream.keys || []),
      title,
      quality,
      download_dir,
      page_url: activeTabUrl,
    });
    if (data.ok) {
      ext.runtime.sendMessage({ type: "START_QUEUE_WATCH" }).catch(() => {});
      setActionMessage(
        data.position > 1
          ? `Added to queue (#${data.position}).`
          : "Download started!"
      );
      await pollStatus();
    } else {
      setActionMessage(data.error || "Failed to queue download.", true);
    }
  } catch (_) {
    setActionMessage("Companion app offline.", true);
  } finally {
    updateDownloadButton();
  }
});

els.resetStreamBtn.addEventListener("click", async () => {
  if (activeTabId == null) return;
  ext.tabs.sendMessage(activeTabId, { type: "CLEAR_STREAM_CACHE" }).catch(() => {});
  await ext.runtime.sendMessage({ type: "CLEAR_TAB_STREAM", tabId: activeTabId });
  renderStreamState({ streamType: "", streamUrl: "", mpdUrl: "", keys: [] });
  setActionMessage("Cleared. Reload or play the lecture to detect again.");
});

els.clearHistoryBtn.addEventListener("click", async () => {
  if (!appOnline) return;
  await apiRequest("/clear-history", "POST", {}).catch(() => {});
  await pollStatus();
});

ext.storage.onChanged.addListener((changes) => {
  if (activeTabId != null) {
    const key = `stream_tab_${activeTabId}`;
    if (changes[key]) {
      renderStreamState(changes[key].newValue);
    }
  }
});

window.addEventListener("unload", () => {
  if (pollTimer) clearInterval(pollTimer);
});

init();