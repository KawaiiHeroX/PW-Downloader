const ext = typeof browser !== "undefined" ? browser : chrome;
const API_BASE = "http://127.0.0.1:45678";
const QUEUE_ALARM_NAME = "pw_queue_watch";

const refreshTabs = new Map();
const tabQueues = new Map();
let activeRefreshJobId = null;
let activePendingRefresh = null;
let queueWatchTimer = null;

function tabKey(tabId) {
  return `stream_tab_${tabId}`;
}

function withTabLock(tabId, fn) {
  const prev = tabQueues.get(tabId) || Promise.resolve();
  const next = prev.then(fn, fn);
  tabQueues.set(tabId, next);
  next.finally(() => {
    if (tabQueues.get(tabId) === next) {
      tabQueues.delete(tabId);
    }
  });
  return next;
}

function mpdPathKey(url) {
  try {
    const u = new URL(url);
    return `${u.origin}${u.pathname}`;
  } catch (_) {
    return url;
  }
}

function videoIdFromMpd(url) {
  try {
    const parts = new URL(url).pathname.split("/").filter(Boolean);
    return parts[0] || "";
  } catch (_) {
    return "";
  }
}

async function setBadge(tabId, text, color) {
  try {
    await ext.action.setBadgeText({ tabId, text });
    if (color) {
      await ext.action.setBadgeBackgroundColor({ tabId, color });
    }
  } catch (_) {}
}

async function getTabStream(tabId) {
  const key = tabKey(tabId);
  const res = await ext.storage.local.get(key);
  const raw = res[key];
  if (!raw) {
    return { streamType: "", streamUrl: "", mpdUrl: "", keys: [], updatedAt: 0 };
  }
  const streamUrl = raw.streamUrl || raw.mpdUrl || "";
  const streamType = raw.streamType || (streamUrl ? "mpd" : "");
  return {
    streamType,
    streamUrl,
    mpdUrl: streamUrl,
    keys: Array.isArray(raw.keys) ? raw.keys : [],
    updatedAt: raw.updatedAt || 0,
  };
}

async function saveTabStream(tabId, data) {
  const key = tabKey(tabId);
  const streamUrl = data.streamUrl || data.mpdUrl || "";
  const streamType = data.streamType || (streamUrl ? "mpd" : "");
  const keys = Array.isArray(data.keys) ? data.keys : [];
  const record = {
    streamType,
    streamUrl,
    mpdUrl: streamUrl,
    keys,
    updatedAt: Date.now(),
  };

  await ext.storage.local.set({ [key]: record });

  if (streamType === "youtube" && streamUrl) {
    await setBadge(tabId, "RDY", "#16a34a");
  } else if (streamUrl && keys.length > 0) {
    await setBadge(tabId, "RDY", "#16a34a");
  } else if (streamUrl) {
    await setBadge(tabId, "MPD", "#2563eb");
  } else {
    await setBadge(tabId, "", "#374151");
  }
}

async function clearTabStream(tabId) {
  await ext.storage.local.remove(tabKey(tabId));
  await setBadge(tabId, "", "#374151");
}

function cleanupRefreshTab(tabId, closeTab = true) {
  const entry = refreshTabs.get(tabId);
  if (!entry) return;
  clearTimeout(entry.timer);
  refreshTabs.delete(tabId);
  ext.storage.local.remove(tabKey(tabId)).catch(() => {});
  if (closeTab) {
    ext.tabs.remove(tabId).catch(() => {});
  }
}

async function startBackgroundRefresh(pending) {
  if (!pending || !pending.job_id || !pending.page_url) return;
  activePendingRefresh = pending;
  if (activeRefreshJobId === pending.job_id) return;

  activeRefreshJobId = pending.job_id;
  try {
    const created = await ext.tabs.create({ url: pending.page_url, active: false });
    if (!created || created.id == null) {
      activeRefreshJobId = null;
      return;
    }
    ext.tabs.update(created.id, { muted: true }).catch(() => {});

    const timer = setTimeout(() => {
      cleanupRefreshTab(created.id, true);
      if (activeRefreshJobId === pending.job_id) {
        activeRefreshJobId = null;
      }
    }, 40000);

    refreshTabs.set(created.id, {
      jobId: pending.job_id,
      videoId: pending.video_id || "",
      timer,
    });
  } catch (_) {
    activeRefreshJobId = null;
  }
}

function stopQueueWatcher() {
  if (queueWatchTimer) {
    clearInterval(queueWatchTimer);
    queueWatchTimer = null;
  }
  if (ext.alarms) {
    ext.alarms.clear(QUEUE_ALARM_NAME).catch(() => {});
  }
}

async function checkQueueRefresh() {
  try {
    // Keep MV3 service worker alive while actively watching downloads
    if (ext.runtime && ext.runtime.getPlatformInfo) {
      ext.runtime.getPlatformInfo().catch(() => {});
    }
    const resp = await fetch(`${API_BASE}/status`);
    const data = await resp.json();
    if (!data || !data.ok) return;

    if (data.pending_refresh) {
      await startBackgroundRefresh(data.pending_refresh);
    } else if (refreshTabs.size === 0) {
      activeRefreshJobId = null;
      activePendingRefresh = null;
    }

    const busy = Boolean(data.current) || (data.queue && data.queue.length > 0);
    if (!busy && refreshTabs.size === 0) {
      stopQueueWatcher();
    }
  } catch (_) {
    if (refreshTabs.size === 0) {
      stopQueueWatcher();
    }
  }
}

function ensureQueueWatcher() {
  if (!queueWatchTimer) {
    queueWatchTimer = setInterval(checkQueueRefresh, 2000);
  }
  if (ext.alarms) {
    try {
      ext.alarms.create(QUEUE_ALARM_NAME, { periodInMinutes: 0.5 });
    } catch (_) {}
  }
  checkQueueRefresh();
}

if (ext.alarms && ext.alarms.onAlarm) {
  ext.alarms.onAlarm.addListener((alarm) => {
    if (alarm && alarm.name === QUEUE_ALARM_NAME) {
      ensureQueueWatcher();
    }
  });
}

ext.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || !message.type) return;

  if (message.type === "START_QUEUE_WATCH") {
    ensureQueueWatcher();
    sendResponse({ ok: true });
    return;
  }

  if (message.type === "YOUTUBE_FOUND" && sender.tab && sender.tab.id != null) {
    const tabId = sender.tab.id;
    if (refreshTabs.has(tabId)) return;
    const newUrl = message.payload && message.payload.url;
    if (!newUrl) return;

    withTabLock(tabId, async () => {
      await saveTabStream(tabId, {
        streamType: "youtube",
        streamUrl: newUrl,
        keys: [],
      });
    });
    return;
  }

  if (message.type === "MPD_FOUND" && sender.tab && sender.tab.id != null) {
    const tabId = sender.tab.id;
    const newUrl = message.payload && message.payload.url;
    if (!newUrl) return;

    const incomingId = videoIdFromMpd(newUrl);
    const pending = refreshTabs.get(tabId);
    if (pending) {
      if (pending.videoId && incomingId && pending.videoId !== incomingId) {
        return;
      }
      cleanupRefreshTab(tabId, true);
      fetch(`${API_BASE}/refresh-job`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: pending.jobId, mpd_url: newUrl, keys: [] }),
      })
        .catch(() => {})
        .finally(() => {
          if (activeRefreshJobId === pending.jobId) {
            activeRefreshJobId = null;
            activePendingRefresh = null;
          }
        });
      return;
    }

    // Also fulfill a pending refresh if the user manually reloaded the lecture tab
    if (activePendingRefresh && activePendingRefresh.job_id) {
      const wantId = activePendingRefresh.video_id || "";
      if (!wantId || !incomingId || wantId === incomingId) {
        const jobId = activePendingRefresh.job_id;
        for (const [rtabId, entry] of refreshTabs.entries()) {
          if (entry.jobId === jobId) cleanupRefreshTab(rtabId, true);
        }
        fetch(`${API_BASE}/refresh-job`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ job_id: jobId, mpd_url: newUrl, keys: [] }),
        })
          .catch(() => {})
          .finally(() => {
            if (activeRefreshJobId === jobId) {
              activeRefreshJobId = null;
              activePendingRefresh = null;
            }
          });
      }
    }

    withTabLock(tabId, async () => {
      const current = await getTabStream(tabId);
      const isDifferentStream =
        current.streamType === "youtube" ||
        (current.streamUrl && mpdPathKey(current.streamUrl) !== mpdPathKey(newUrl));
      const nextKeys = isDifferentStream ? [] : current.keys;
      await saveTabStream(tabId, {
        streamType: "mpd",
        streamUrl: newUrl,
        keys: nextKeys,
      });
    });
    return;
  }

  if (message.type === "KEYS_FOUND" && sender.tab && sender.tab.id != null) {
    const tabId = sender.tab.id;
    if (refreshTabs.has(tabId)) return;
    const incoming = (message.payload && message.payload.keys) || [];
    if (!incoming.length) return;

    withTabLock(tabId, async () => {
      const current = await getTabStream(tabId);
      const baseUrl = current.streamType === "youtube" ? "" : current.streamUrl;
      const baseKeys = current.streamType === "youtube" ? [] : current.keys;
      const merged = Array.from(new Set([...baseKeys, ...incoming]));
      await saveTabStream(tabId, {
        streamType: baseUrl ? "mpd" : "",
        streamUrl: baseUrl,
        keys: merged,
      });
    });
    return;
  }

  if (message.type === "GET_TAB_STREAM" && message.tabId != null) {
    withTabLock(message.tabId, () => getTabStream(message.tabId)).then((data) => sendResponse(data));
    return true;
  }

  if (message.type === "CLEAR_TAB_STREAM" && message.tabId != null) {
    withTabLock(message.tabId, () => clearTabStream(message.tabId)).then(() =>
      sendResponse({ ok: true })
    );
    return true;
  }
});

ext.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (refreshTabs.has(tabId)) return;
  if (changeInfo.url && changeInfo.url.includes("pw.live")) {
    withTabLock(tabId, async () => {
      const current = await getTabStream(tabId);
      if (current.updatedAt && Date.now() - current.updatedAt < 4000) {
        return;
      }
      await clearTabStream(tabId);
    });
  }
});

ext.tabs.onRemoved.addListener((tabId) => {
  if (refreshTabs.has(tabId)) {
    const entry = refreshTabs.get(tabId);
    cleanupRefreshTab(tabId, false);
    if (entry && activeRefreshJobId === entry.jobId) {
      activeRefreshJobId = null;
    }
    return;
  }
  withTabLock(tabId, () => ext.storage.local.remove(tabKey(tabId)).catch(() => {}));
});