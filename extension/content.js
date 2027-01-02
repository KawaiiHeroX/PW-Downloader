(function () {
  "use strict";
  const ext = typeof browser !== "undefined" ? browser : chrome;
  const MAIN_SOURCE = "pw-archiver-main";
  const CONTENT_SOURCE = "pw-archiver-content";
  const YT_EMBED_RE =
    /(?:youtube\.com|youtube-nocookie\.com)\/embed\/([a-zA-Z0-9_-]{11})(?:[/?#]|$)/i;

  let lastYoutubeId = "";

  window.addEventListener("message", (event) => {
    if (event.source !== window || !event.data) return;
    if (event.data.source !== MAIN_SOURCE) return;

    const { type, payload } = event.data;
    if (type === "MPD_FOUND" || type === "KEYS_FOUND") {
      ext.runtime.sendMessage({ type, payload }).catch(() => {});
    }
  });

  function findYoutubeEmbed() {
    if (window !== window.top) return null;
    const iframes = document.querySelectorAll("iframe[src]");
    for (const frame of iframes) {
      const src = frame.getAttribute("src") || frame.src || "";
      const m = src.match(YT_EMBED_RE);
      if (m && m[1]) {
        return {
          videoId: m[1],
          url: `https://www.youtube.com/watch?v=${m[1]}`,
          frameTitle: (frame.getAttribute("title") || "").trim(),
        };
      }
    }
    return null;
  }

  function scanYoutubeIframes(forceEmit = false) {
    if (window !== window.top) return;
    const found = findYoutubeEmbed();
    if (!found) {
      lastYoutubeId = "";
      return;
    }
    if (forceEmit || found.videoId !== lastYoutubeId) {
      lastYoutubeId = found.videoId;
      ext.runtime
        .sendMessage({
          type: "YOUTUBE_FOUND",
          payload: { url: found.url, videoId: found.videoId },
        })
        .catch(() => {});
    }
  }

  function extractLectureTitle() {
    const generic =
      /^(pw\s*video\s*player|physics\s*wallah|pw\s*live|video\s*player|youtube\s*video\s*player)$/i;
    const selectors = [
      "[class*='video-title']",
      "[class*='lecture-title']",
      "[class*='LectureTitle']",
      "[class*='topic-name']",
      "main h1",
      "h1",
      "main h2",
      "h2",
    ];
    for (const sel of selectors) {
      const el = document.querySelector(sel);
      if (el) {
        const txt = (el.textContent || "").replace(/\s+/g, " ").trim();
        if (txt.length >= 4 && txt.length <= 150 && !generic.test(txt)) {
          return txt;
        }
      }
    }
    const yt = findYoutubeEmbed();
    if (yt && yt.frameTitle.length >= 4 && yt.frameTitle.length <= 150 && !generic.test(yt.frameTitle)) {
      return yt.frameTitle;
    }
    const cleanDoc = (document.title || "")
      .replace(/\s*[\|\-–]\s*(Physics\s*Wallah|PW\s*Live|PW).*$/i, "")
      .replace(/\s+/g, " ")
      .trim();
    return cleanDoc && !generic.test(cleanDoc) ? cleanDoc : "PW_Lecture";
  }

  ext.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (!msg || !msg.type) return;

    if (msg.type === "RESCAN_STREAM") {
      window.postMessage({ source: CONTENT_SOURCE, type: "RESCAN" }, "*");
      scanYoutubeIframes(true);
      return;
    }

    if (msg.type === "CLEAR_STREAM_CACHE") {
      lastYoutubeId = "";
      window.postMessage({ source: CONTENT_SOURCE, type: "CLEAR_CACHE" }, "*");
      return;
    }

    if (msg.type === "GET_PAGE_TITLE" && window === window.top) {
      sendResponse({ title: extractLectureTitle() });
    }
  });

  if (window === window.top) {
    let scanQueued = false;
    const scheduleScan = () => {
      if (scanQueued) return;
      scanQueued = true;
      setTimeout(() => {
        scanQueued = false;
        scanYoutubeIframes(false);
      }, 250);
    };

    const observer = new MutationObserver(scheduleScan);
    if (document.documentElement) {
      observer.observe(document.documentElement, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ["src"],
      });
    }
    scheduleScan();
  }

  window.postMessage({ source: CONTENT_SOURCE, type: "RESCAN" }, "*");
})();