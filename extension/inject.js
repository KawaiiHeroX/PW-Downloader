(function () {
  "use strict";
  if (window.__PW_ARCHIVER_HOOKED__) return;
  window.__PW_ARCHIVER_HOOKED__ = true;

  const MAIN_SOURCE = "pw-archiver-main";
  const CONTENT_SOURCE = "pw-archiver-content";

  let lastMpdUrl = "";
  let lastMpdPath = "";
  let lastKeys = [];
  let resetAt = 0;

  function emit(type, payload) {
    window.postMessage({ source: MAIN_SOURCE, type, payload }, "*");
  }

  function mpdPathKey(url) {
    try {
      const u = new URL(url);
      return `${u.origin}${u.pathname}`;
    } catch (_) {
      return url;
    }
  }

  function b64UrlToHex(b64url) {
    let b64 = String(b64url).replace(/-/g, "+").replace(/_/g, "/");
    while (b64.length % 4 !== 0) {
      b64 += "=";
    }
    const raw = atob(b64);
    let hex = "";
    for (let i = 0; i < raw.length; i++) {
      hex += raw.charCodeAt(i).toString(16).padStart(2, "0");
    }
    return hex.toLowerCase();
  }

  function recordMpd(candidate, forceEmit = false) {
    if (!candidate) return;
    const raw = typeof candidate === "string" ? candidate : String(candidate);
    if (!/\.mpd(\?|$|#)/i.test(raw)) return;
    try {
      const absUrl = new URL(raw, window.location.href).href;
      const pathKey = mpdPathKey(absUrl);
      if (lastMpdPath && lastMpdPath !== pathKey) {
        lastKeys = [];
      }
      const changed = absUrl !== lastMpdUrl;
      lastMpdUrl = absUrl;
      lastMpdPath = pathKey;
      if (changed || forceEmit) {
        emit("MPD_FOUND", { url: absUrl });
      }
    } catch (_) {}
  }

  function scanPerformanceResources() {
    try {
      const entries = performance.getEntriesByType("resource") || [];
      let newest = null;
      for (let i = entries.length - 1; i >= 0; i--) {
        const entry = entries[i];
        if (!entry || typeof entry.name !== "string") continue;
        if (entry.startTime < resetAt) continue;
        if (/\.mpd(\?|$|#)/i.test(entry.name)) {
          newest = entry.name;
          break;
        }
      }
      if (newest) {
        recordMpd(newest, true);
      }
    } catch (_) {}
  }


  const origFetch = window.fetch;
  if (typeof origFetch === "function") {
    window.fetch = function (input, init) {
      try {
        const url =
          typeof input === "string"
            ? input
            : input instanceof URL
              ? input.href
              : input && input.url;
        recordMpd(url);
      } catch (_) {}
      return origFetch.apply(this, arguments);
    };
  }

  const origOpen = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (method, url) {
    try {
      recordMpd(url instanceof URL ? url.href : url);
    } catch (_) {}
    return origOpen.apply(this, arguments);
  };


  if (typeof PerformanceObserver !== "undefined") {
    try {
      const obs = new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          if (entry && entry.startTime >= resetAt && typeof entry.name === "string") {
            recordMpd(entry.name);
          }
        }
      });
      obs.observe({ type: "resource", buffered: true });
    } catch (_) {}
  }


  if (typeof MediaKeySession !== "undefined" && MediaKeySession.prototype) {
    const origUpdate = MediaKeySession.prototype.update;
    MediaKeySession.prototype.update = function (response) {
      try {
        let bytes = null;
        if (response instanceof ArrayBuffer) {
          bytes = new Uint8Array(response);
        } else if (ArrayBuffer.isView(response)) {
          bytes = new Uint8Array(response.buffer, response.byteOffset, response.byteLength);
        }

        if (bytes && bytes.byteLength > 0) {
          const text = new TextDecoder().decode(bytes);
          const parsed = JSON.parse(text);
          if (parsed && Array.isArray(parsed.keys) && parsed.keys.length > 0) {
            const keys = [];
            for (const entry of parsed.keys) {
              if (entry && entry.k) {
                const kHex = b64UrlToHex(entry.k);
                const kidHex = entry.kid ? b64UrlToHex(entry.kid) : "";
                keys.push(kidHex ? `${kidHex}:${kHex}` : kHex);
              }
            }
            if (keys.length > 0) {
              lastKeys = Array.from(new Set([...lastKeys, ...keys]));
              emit("KEYS_FOUND", { keys: lastKeys });
            
              if (!lastMpdUrl) {
                scanPerformanceResources();
              }
            }
          }
        }
      } catch (_) {
        
      }
      return origUpdate.apply(this, arguments);
    };
  }

  // 5. Respond to rescan / reset commands from content.js
  window.addEventListener("message", (event) => {
    if (event.source !== window || !event.data) return;
    if (event.data.source !== CONTENT_SOURCE) return;

    if (event.data.type === "CLEAR_CACHE") {
      lastMpdUrl = "";
      lastMpdPath = "";
      lastKeys = [];
      resetAt = performance.now();
      return;
    }

    if (event.data.type === "RESCAN") {
      scanPerformanceResources();
      if (lastMpdUrl) {
        emit("MPD_FOUND", { url: lastMpdUrl });
      }
      if (lastKeys.length > 0) {
        emit("KEYS_FOUND", { keys: lastKeys });
      }
    }
  });
})();