import shutil
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

from app.downloader import (
    download_lecture,
    get_cloudfront_remaining_seconds,
    is_youtube_url,
    sanitize_filename,
    unique_base_name,
)

REFRESH_THRESHOLD_SEC = 90.0
REFRESH_TIMEOUT_SEC = 45.0
MAX_MID_REFRESHES = 10


def _video_id_from_mpd(url: str) -> str:
    try:
        parts = [p for p in urlparse(url).path.split("/") if p]
        return parts[0] if parts else ""
    except Exception:
        return ""


def _clear_staged_outputs(stage_dir: Path) -> None:
    """Remove stray top-level track files in stage_dir while preserving stage_dir/work."""
    if not stage_dir.exists():
        return
    for entry in stage_dir.iterdir():
        if entry.is_file():
            try:
                entry.unlink()
            except OSError:
                pass


class QueueManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._has_work = threading.Condition(self._lock)
        self._queue: deque[Dict] = deque()
        self._current: Optional[Dict] = None
        self._history: deque[Dict] = deque(maxlen=15)
        self._cancel_event = threading.Event()
        self._refresh_event = threading.Event()
        self._pending_refresh: Optional[Dict] = None
        self._worker: Optional[threading.Thread] = None
        self._bar_active = False
        self._last_bar_len = 0
        self._last_bar_draw = 0.0
        self._last_bar_stage = ""
        use_utf = "utf" in (sys.stdout.encoding or "").lower()
        self._fill_ch = "█" if use_utf else "#"
        self._empty_ch = "░" if use_utf else "-"

    def _clear_bar_locked(self) -> None:
        if self._bar_active:
            sys.stdout.write("\r" + (" " * self._last_bar_len) + "\r")
            sys.stdout.flush()
            self._bar_active = False
            self._last_bar_len = 0

    def _draw_bar_locked(self, job: Dict, force: bool = False) -> None:
        now = time.monotonic()
        stage = job["stage"]
        if not force and stage == self._last_bar_stage and (now - self._last_bar_draw) < 0.25:
            return
        self._last_bar_draw = now
        self._last_bar_stage = stage

        pct = max(0.0, min(100.0, float(job["progress"])))
        bar_width = 18
        filled = int(round((pct / 100.0) * bar_width))
        bar = (self._fill_ch * filled) + (self._empty_ch * (bar_width - filled))

        speed_part = f" | {job['speed']}" if job["speed"] else ""
        suffix = f" [{bar}] {pct:5.1f}%{speed_part} | Q:{len(self._queue)}"
        prefix = f"  [{stage}] "

        term_w = max(56, shutil.get_terminal_size((88, 24)).columns - 1)
        max_title = max(8, term_w - len(prefix) - len(suffix))
        title = job["title"]
        if len(title) > max_title:
            title = title[: max_title - 3] + "..."

        line = f"{prefix}{title}{suffix}"
        pad = max(0, self._last_bar_len - len(line))
        sys.stdout.write("\r" + line + (" " * pad))
        sys.stdout.flush()
        self._bar_active = True
        self._last_bar_len = len(line)

    def start(self) -> None:
        with self._lock:
            if self._worker and self._worker.is_alive():
                return
            self._worker = threading.Thread(target=self._run_loop, daemon=True)
            self._worker.start()

    def enqueue(
        self,
        mpd_url: str,
        title: str,
        keys: List[str],
        download_dir: str,
        quality: str,
        page_url: str = "",
        source_type: str = "mpd",
    ) -> tuple[Dict, int]:
        clean_url = mpd_url.strip()
        resolved_source = (
            "youtube"
            if (source_type or "").strip().lower() == "youtube" or is_youtube_url(clean_url)
            else "mpd"
        )
        job = {
            "id": uuid.uuid4().hex[:10],
            "title": title.strip() or "PW_Lecture",
            "mpd_url": clean_url,
            "source_type": resolved_source,
            "page_url": page_url.strip(),
            "keys": [] if resolved_source == "youtube" else [k.strip() for k in keys if (k or "").strip()],
            "download_dir": download_dir,
            "quality": quality,
            "status": "queued",
            "progress": 0.0,
            "speed": "",
            "stage": "Queued",
            "message": "",
            "output_path": None,
            "created_at": time.time(),
        }
        with self._has_work:
            self._queue.append(job)
            position = len(self._queue) + (1 if self._current else 0)
            self._has_work.notify()
            self._clear_bar_locked()
            tag = "YT" if resolved_source == "youtube" else "MPD"
            print(
                f"  [Queue] Added '{job['title']}' ({quality}, {tag}) -> position #{position}",
                flush=True,
            )
            if self._current:
                self._draw_bar_locked(self._current, force=True)
        return self._public_view(job), position

    def complete_refresh(self, job_id: str, mpd_url: str, keys: List[str]) -> tuple[bool, str]:
        with self._lock:
            if not self._current or self._current["id"] != job_id:
                return False, "No active job awaiting refresh with this ID."
            if not self._pending_refresh or self._pending_refresh["job_id"] != job_id:
                return False, "Job is not currently waiting for a refresh."

            self._current["mpd_url"] = mpd_url.strip()
            clean_keys = [k.strip() for k in keys if (k or "").strip()]
            if clean_keys:
                self._current["keys"] = clean_keys
            self._pending_refresh = None
            self._refresh_event.set()
            return True, "Signed stream link refreshed."

    def cancel(self, job_id: str) -> tuple[bool, str]:
        with self._lock:
            if self._current and self._current["id"] == job_id:
                self._cancel_event.set()
                self._pending_refresh = None
                self._refresh_event.set()
                self._current["stage"] = "Cancelling"
                self._draw_bar_locked(self._current, force=True)
                return True, "Cancelling current download."

            for idx, item in enumerate(self._queue):
                if item["id"] == job_id:
                    removed = self._queue[idx]
                    del self._queue[idx]
                    removed["status"] = "cancelled"
                    removed["stage"] = "Removed from queue"
                    self._history.appendleft(removed)
                    self._clear_bar_locked()
                    print(f"  [Queue] Removed queued item: {removed['title']}", flush=True)
                    if self._current:
                        self._draw_bar_locked(self._current, force=True)
                    return True, "Removed from queue."

        return False, "Job ID not found."

    def clear_history(self) -> None:
        with self._lock:
            self._history.clear()

    def get_state(self) -> Dict:
        with self._lock:
            return {
                "current": self._public_view(self._current) if self._current else None,
                "queue": [self._public_view(j) for j in self._queue],
                "history": [self._public_view(j) for j in self._history],
                "pending_refresh": dict(self._pending_refresh) if self._pending_refresh else None,
            }

    @staticmethod
    def _public_view(job: Dict) -> Dict:
        # Never expose raw decryption keys back over status polling
        return {
            "id": job["id"],
            "title": job["title"],
            "source_type": job.get("source_type", "mpd"),
            "quality": job["quality"],
            "download_dir": job["download_dir"],
            "status": job["status"],
            "progress": round(job["progress"], 1),
            "speed": job["speed"],
            "stage": job["stage"],
            "message": job["message"],
            "output_path": job["output_path"],
        }

    def _maybe_refresh_url(self, job: Dict, force: bool = False, attempt: int = 0) -> tuple[bool, str]:
        """Request a fresh signed MPD from the extension before start (<90s) or on mid-download 403."""
        if job.get("source_type") == "youtube":
            return True, ""

        remaining = get_cloudfront_remaining_seconds(job["mpd_url"])
        if not force and (remaining is None or remaining >= REFRESH_THRESHOLD_SEC):
            return True, ""

        page_url = job.get("page_url", "")
        if not page_url:
            if force:
                return False, "Signed link expired mid-download (no page URL saved to auto-refresh)."
            if remaining is not None and remaining <= 20:
                return False, "Signed link expired while queued. Reload the lecture page and retry."
            return True, ""

        old_mpd = job["mpd_url"]
        with self._lock:
            job["stage"] = "Refreshing link"
            job["speed"] = ""
            self._refresh_event.clear()
            self._pending_refresh = {
                "job_id": job["id"],
                "page_url": page_url,
                "video_id": _video_id_from_mpd(job["mpd_url"]),
            }
            self._clear_bar_locked()
            if force:
                print(
                    f"  [Refresh] Mid-download 403 on '{job['title']}' "
                    f"— refreshing link to resume ({attempt}/{MAX_MID_REFRESHES})...",
                    flush=True,
                )
            else:
                left_txt = f"{max(0, int(remaining))}s left" if remaining is not None else "expiring"
                print(
                    f"  [Refresh] '{job['title']}' link has {left_txt} "
                    f"— refreshing via extension...",
                    flush=True,
                )
            self._draw_bar_locked(job, force=True)

        deadline = time.monotonic() + REFRESH_TIMEOUT_SEC
        while time.monotonic() < deadline:
            if self._cancel_event.is_set() or self._refresh_event.is_set():
                break
            self._refresh_event.wait(timeout=0.3)

        refreshed = self._refresh_event.is_set()
        with self._lock:
            self._pending_refresh = None

        if self._cancel_event.is_set():
            return False, "Cancelled"

        new_remaining = get_cloudfront_remaining_seconds(job["mpd_url"])
        if force and (not refreshed or job["mpd_url"] == old_mpd):
            return (
                False,
                "Signed link expired mid-download and auto-refresh timed out. Keep browser open and retry.",
            )

        if not refreshed and new_remaining is not None and new_remaining <= 20:
            return (
                False,
                "Signed link expired and auto-refresh timed out. Keep browser open and retry.",
            )

        if refreshed and new_remaining is not None:
            with self._lock:
                self._clear_bar_locked()
                action = "resuming download" if force else "starting download"
                print(f"  [Refresh] Fresh link ready ({int(new_remaining)}s valid) — {action}.", flush=True)
                self._draw_bar_locked(job, force=True)

        return True, ""

    def _run_loop(self) -> None:
        while True:
            with self._has_work:
                while not self._queue:
                    self._has_work.wait()
                job = self._queue.popleft()
                job["status"] = "downloading"
                job["stage"] = "Starting"
                self._current = job
                self._cancel_event.clear()
                self._clear_bar_locked()
                print(f"\n  [Start] {job['title']} ({job['quality']}) -> {job['download_dir']}", flush=True)
                self._draw_bar_locked(job, force=True)

            save_dir = Path(job["download_dir"]).expanduser()
            save_dir.mkdir(parents=True, exist_ok=True)
            safe_title = unique_base_name(save_dir, sanitize_filename(job["title"]))
            is_yt = job.get("source_type") == "youtube"
            vid_id = "" if is_yt else sanitize_filename(_video_id_from_mpd(job["mpd_url"]), fallback="")
            if vid_id:
                stage_dir = save_dir / f".tmp_resume_{vid_id}_{job['quality']}"
                _clear_staged_outputs(stage_dir)
            else:
                stage_dir = save_dir / f".tmp_{uuid.uuid4().hex[:8]}"

            def on_progress(pct: float, speed: str, stage: str) -> None:
                with self._lock:
                    if self._current and self._current["id"] == job["id"]:
                        if stage == "Starting" and self._current["progress"] > 0:
                            stage = "Resuming"
                        self._current["progress"] = max(self._current["progress"], pct)
                        self._current["speed"] = speed
                        self._current["stage"] = stage
                        self._draw_bar_locked(self._current)

            ok = False
            msg = ""
            out_path: Optional[str] = None
            mid_refreshes = 0
            stalled_403 = 0

            try:
                ready, refresh_err = self._maybe_refresh_url(job, force=False)
                if not ready:
                    msg = refresh_err
                else:
                    while True:
                        prev_pct = job["progress"]
                        ok, msg, out_path, hit_403 = download_lecture(
                            mpd_url=job["mpd_url"],
                            title=job["title"],
                            keys=job["keys"],
                            download_dir=job["download_dir"],
                            quality=job["quality"],
                            cancel_event=self._cancel_event,
                            on_progress=on_progress,
                            stage_dir=stage_dir,
                            safe_title=safe_title,
                            source_type=job.get("source_type", "mpd"),
                        )

                        if self._cancel_event.is_set() or ok or not hit_403:
                            break

                        if job["progress"] > prev_pct + 0.1:
                            stalled_403 = 0
                        else:
                            stalled_403 += 1

                        if stalled_403 >= 2:
                            msg = "Stream returned 403 repeatedly with no progress after refresh."
                            break

                        mid_refreshes += 1
                        if mid_refreshes > MAX_MID_REFRESHES:
                            msg = "Signed link kept expiring after maximum auto-refreshes."
                            break

                        ready, refresh_err = self._maybe_refresh_url(job, force=True, attempt=mid_refreshes)
                        if not ready:
                            msg = refresh_err
                            break

                        # Keep stage_dir/work (cached segments), clear stray top-level track files
                        _clear_staged_outputs(stage_dir)
            finally:
                # Preserve cached segments on failure/timeout for MPD jobs so retrying resumes instead of restarting at 0%
                if ok or self._cancel_event.is_set() or not vid_id:
                    shutil.rmtree(stage_dir, ignore_errors=True)

            with self._lock:
                self._clear_bar_locked()
                if self._cancel_event.is_set():
                    job["status"] = "cancelled"
                    job["stage"] = "Cancelled"
                    job["message"] = "Cancelled by user."
                    print(f"  [Cancelled] {job['title']}", flush=True)
                elif ok:
                    job["status"] = "completed"
                    job["progress"] = 100.0
                    job["stage"] = "Completed"
                    job["message"] = msg
                    job["output_path"] = out_path
                    print(f"  [Done] {job['title']} -> {out_path}", flush=True)
                else:
                    job["status"] = "failed"
                    job["stage"] = "Failed"
                    job["message"] = msg
                    print(f"  [Failed] {job['title']}: {msg}", flush=True)

                self._history.appendleft(job)
                self._current = None