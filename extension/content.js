(function () {
  "use strict";
  const ext = typeof browser !== "undefined" ? browser : chrome;
  const MAIN_SOURCE = "pw-archiver-main";
  const CONTENT_SOURCE = "pw-archiver-content";

  window.addEventListener("message", (event) => {
    if (event.source !== window || !event.data) return;
    if (event.data.source !== MAIN_SOURCE) return;

    const { type, payload } = event.data;
    if (type === "MPD_FOUND" || type === "KEYS_FOUND") {
      ext.runtime.sendMessage({ type, payload }).catch(() => {});
    }
  });

  function extractLectureTitle() {
    const generic = /^(pw\s*video\s*player|physics\s*wallah|pw\s*live|video\s*player)$/i;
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
      return;
    }

    if (msg.type === "CLEAR_STREAM_CACHE") {
      window.postMessage({ source: CONTENT_SOURCE, type: "CLEAR_CACHE" }, "*");
      return;
    }

    if (msg.type === "GET_PAGE_TITLE" && window === window.top) {
      sendResponse({ title: extractLectureTitle() });
    }
  });


  window.postMessage({ source: CONTENT_SOURCE, type: "RESCAN" }, "*");
})();