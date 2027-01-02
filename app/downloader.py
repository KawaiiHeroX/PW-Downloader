import base64
import codecs
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from app.binaries import ensure_youtube_binaries, get_binary_paths
from app.config import LOGS_DIR

ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")
INVALID_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')

# Splits N_m3u8DL-RE's concatenated stdout into individual log & progress lines
BOUNDARY_RE = re.compile(
    r"(?=\d{2}:\d{2}:\d{2}\.\d{3}\s+(?:INFO|WARN|ERROR|EXTRA)\s*:)"
    r"|(?=(?:Vid|Aud)\s+[^\r\n]{1,60}?[-━]{5,})"
)

PROGRESS_ROW_RE = re.compile(
    r"^(Vid|Aud)\s+.{1,60}?[-━]{5,}\s*(\d+)/(\d+)\s+(\d{1,3}(?:\.\d+)?)%"
    r"(?:\s*([\d.]+(?:KB|MB|GB|B))(?:/([\d.]+(?:KB|MB|GB|B)))?\s*([\d.]+(?:KB|MB|GB|B)ps)?)?"
)

SIZE_RE = re.compile(r"^([\d.]+)\s*(GB|MB|KB|B)", re.IGNORECASE)
PCT_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)")

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


def is_youtube_url(url: str) -> bool:
    try:
        host = (urlparse((url or "").strip()).hostname or "").lower()
    except Exception:
        return False
    return host in YOUTUBE_HOSTS or host.endswith(".youtube.com")


def sanitize_filename(name: str, fallback: str = "PW_Lecture") -> str:
    cleaned = INVALID_CHARS_RE.sub(" ", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned[:120] or fallback


def unique_base_name(download_dir: Path, base_name: str, ext: str = ".mp4") -> str:
    candidate = base_name
    idx = 2
    while (download_dir / f"{candidate}{ext}").exists():
        candidate = f"{base_name} ({idx})"
        idx += 1
    return candidate


def get_cloudfront_remaining_seconds(url: str) -> Optional[float]:
    """Decode CloudFront Policy AWS:EpochTime and return seconds remaining, or None."""
    try:
        policy = parse_qs(urlparse(url).query).get("Policy", [None])[0]
        if not policy:
            return None
        b64 = policy.replace("-", "+").replace("_", "=").replace("~", "/")
        while len(b64) % 4 != 0:
            b64 += "="
        data = json.loads(base64.b64decode(b64).decode("utf-8"))
        epoch = data["Statement"][0]["Condition"]["DateLessThan"]["AWS:EpochTime"]
        if isinstance(epoch, (int, float)):
            return float(epoch) - time.time()
    except Exception:
        return None
    return None


def _parse_bytes(token: Optional[str]) -> float:
    if not token:
        return 0.0
    m = SIZE_RE.match(token.strip())
    if not m:
        return 0.0
    val = float(m.group(1))
    unit = m.group(2).upper()
    mult = {"B": 1.0, "KB": 1024.0, "MB": 1024.0 ** 2, "GB": 1024.0 ** 3}[unit]
    return val * mult


def _format_speed(bytes_per_sec: float) -> str:
    if bytes_per_sec <= 0:
        return ""
    if bytes_per_sec >= 1024 * 1024:
        return f"{bytes_per_sec / (1024 * 1024):.1f} MB/s"
    if bytes_per_sec >= 1024:
        return f"{bytes_per_sec / 1024:.0f} KB/s"
    return f"{bytes_per_sec:.0f} B/s"


def _quality_args(quality: str) -> List[str]:
    q = (quality or "best").lower()
    height_map = {"1080p": "1080", "720p": "720", "480p": "480", "360p": "360"}
    if q in height_map:
        h = height_map[q]
        return ["-sv", f'res=".*x{h}":for=best', "-sa", "best"]
    return ["-sv", "best", "-sa", "best"]


def _build_command(
    mpd_url: str,
    stage_dir: Path,
    work_dir: Path,
    save_name: str,
    keys: List[str],
    quality: str,
) -> List[str]:
    bins = get_binary_paths()
    cmd = [
        str(bins["n_m3u8dl"]),
        mpd_url,
        "--save-dir", str(stage_dir),
        "--tmp-dir", str(work_dir),
        "--save-name", save_name,
        "--decryption-binary-path", str(bins["mp4decrypt"]),
        "--ffmpeg-binary-path", str(bins["ffmpeg"]),
        "--concurrent-download",
        "--append-url-params",
        "--download-retry-count", "5",
        "--thread-count", "20",
        "--del-after-done",
        "--no-ansi-color",
        "--no-log",
        "--log-level", "INFO",
        "-M", "format=mp4",
        "--header", "user-agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "--header", "referer: https://www.pw.live/",
        "--header", "origin: https://www.pw.live",
        "--header", "accept: */*",
    ]
    cmd.extend(_quality_args(quality))
    for k in keys:
        clean_k = (k or "").strip()
        if clean_k:
            cmd.extend(["--key", clean_k])
    return cmd


def _is_403_line(lower: str) -> bool:
    return (
        "403 (forbidden)" in lower
        or "403 forbidden" in lower
        or "status code: 403" in lower
    )


def _run_process(
    cmd: List[str],
    log_path: Path,
    cancel_event: threading.Event,
    on_progress: Callable[[float, str, str], None],
    require_video: bool = False,
) -> tuple[int, str, bool, bool]:
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        creationflags=creationflags,
    )

    stop_watch = threading.Event()

    def _watch_cancel() -> None:
        while not stop_watch.wait(0.3):
            if cancel_event.is_set() and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                return

    watcher = threading.Thread(target=_watch_cancel, daemon=True)
    watcher.start()

    state = {
        "vid_pct": 0.0,
        "aud_pct": 0.0,
        "vid_total_b": 0.0,
        "aud_total_b": 0.0,
        "vid_speed_bps": 0.0,
        "aud_speed_bps": 0.0,
        "has_audio": False,
        "pct": 0.0,
        "speed": "",
        "stage": "Downloading",
    }
    last_lines: List[str] = []
    saw_403 = False
    count_403 = 0
    aborted_for_403 = False
    in_selected = False
    saw_selected_video = False
    aborted_no_video = False

    def _recompute_and_emit() -> None:
        if state["stage"] == "Downloading":
            if state["has_audio"]:
                vb, ab = state["vid_total_b"], state["aud_total_b"]
                if vb > 0 and ab > 0:
                    vid_w = max(0.75, min(0.95, vb / (vb + ab)))
                else:
                    vid_w = 0.89
                combined = state["vid_pct"] * vid_w + state["aud_pct"] * (1.0 - vid_w)
            else:
                combined = state["vid_pct"]

            est = round(min(100.0, combined) * 0.96, 1)
            if est > state["pct"]:
                state["pct"] = est

            total_bps = (
                (state["vid_speed_bps"] if state["vid_pct"] < 100.0 else 0.0)
                + (state["aud_speed_bps"] if state["aud_pct"] < 100.0 else 0.0)
            )
            state["speed"] = _format_speed(total_bps)

        on_progress(state["pct"], state["speed"], state["stage"])

    def _handle_record(raw: str, log_file) -> None:
        nonlocal saw_403, count_403, aborted_for_403, in_selected, saw_selected_video, aborted_no_video
        line = raw.strip()
        if not line:
            return

        m_prog = PROGRESS_ROW_RE.match(line)
        if m_prog:
            kind = m_prog.group(1)
            pct = min(100.0, float(m_prog.group(4)))
            done_b = _parse_bytes(m_prog.group(5))
            tot_b = _parse_bytes(m_prog.group(6))
            spd_b = _parse_bytes(m_prog.group(7))
            est_tot = tot_b if tot_b > 0 else (done_b if pct >= 99.9 else 0.0)

            if kind == "Vid":
                saw_selected_video = True
                state["vid_pct"] = max(state["vid_pct"], pct)
                if est_tot > 0:
                    state["vid_total_b"] = est_tot
                state["vid_speed_bps"] = 0.0 if pct >= 100.0 else spd_b
            else:
                state["has_audio"] = True
                state["aud_pct"] = max(state["aud_pct"], pct)
                if est_tot > 0:
                    state["aud_total_b"] = est_tot
                state["aud_speed_bps"] = 0.0 if pct >= 100.0 else spd_b

            _recompute_and_emit()
            return

        # Non-progress event line -> write cleanly to log
        log_file.write(line + "\n")
        log_file.flush()
        last_lines.append(line)
        if len(last_lines) > 30:
            last_lines.pop(0)

        lower = line.lower()
        if "selected streams:" in lower:
            in_selected = True
        elif in_selected:
            if re.search(r"info\s*:\s*vid\b", lower):
                saw_selected_video = True
            elif "start downloading..." in lower or "writing meta json" in lower:
                in_selected = False
                if require_video and not saw_selected_video and not aborted_no_video and proc.poll() is None:
                    aborted_no_video = True
                    try:
                        proc.terminate()
                    except OSError:
                        pass

        if _is_403_line(lower):
            saw_403 = True
            count_403 += 1
            if count_403 >= 3 and not aborted_for_403 and proc.poll() is None:
                aborted_for_403 = True
                try:
                    proc.terminate()
                except OSError:
                    pass

        if "decrypting using" in lower and (state["vid_pct"] >= 99.0 or not state["has_audio"]):
            state["stage"] = "Decrypting"
            state["pct"] = max(state["pct"], 97.5)
            state["speed"] = ""
            _recompute_and_emit()
        elif "muxing to" in lower:
            state["stage"] = "Merging MP4"
            state["pct"] = max(state["pct"], 99.0)
            state["speed"] = ""
            _recompute_and_emit()

    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    pending = ""

    try:
        with open(log_path, "a", encoding="utf-8") as log_file:
            assert proc.stdout is not None
            fd = proc.stdout.fileno()
            while True:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                text = ANSI_ESCAPE_RE.sub("", decoder.decode(chunk))
                pending += text
                normalized = BOUNDARY_RE.sub("\n", pending)
                parts = re.split(r"[\r\n]+", normalized)
                pending = parts.pop() if parts else ""
                for part in parts:
                    _handle_record(part, log_file)

            tail = ANSI_ESCAPE_RE.sub("", pending + decoder.decode(b"", final=True))
            for part in re.split(r"[\r\n]+", BOUNDARY_RE.sub("\n", tail)):
                _handle_record(part, log_file)

            if cancel_event.is_set():
                log_file.write("\n[Cancelled by user]\n")
                log_file.flush()
            elif aborted_no_video:
                log_file.write("\n[Requested resolution unavailable — falling back to best video]\n")
                log_file.flush()
            elif aborted_for_403:
                log_file.write("\n[Paused on 403 to refresh signed URL]\n")
                log_file.flush()
    finally:
        stop_watch.set()
        watcher.join(timeout=2)

    try:
        rc = proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()

    no_video = aborted_no_video or (require_video and not saw_selected_video)
    return rc, "\n".join(last_lines[-5:]), saw_403, no_video


def _yt_format_selector(quality: str) -> str:
    q = (quality or "best").lower()
    height_map = {"1080p": "1080", "720p": "720", "480p": "480", "360p": "360"}
    if q in height_map:
        h = height_map[q]
        return f"bv*[height<={h}]+ba/b[height<={h}]/bv*+ba/b"
    return "bv*+ba/b"


def _clean_yt_speed(raw: str) -> str:
    s = (raw or "").strip()
    if not s or "n/a" in s.lower() or "unknown" in s.lower():
        return ""
    return s.replace("KiB/s", "KB/s").replace("MiB/s", "MB/s").replace("GiB/s", "GB/s")


def _build_ytdlp_command(
    yt_url: str,
    stage_dir: Path,
    save_name: str,
    quality: str,
    yt_bins: Dict[str, object],
) -> List[str]:
    ytdlp_path = Path(str(yt_bins["yt_dlp"]))
    ffmpeg_path = Path(str(yt_bins["ffmpeg"]))
    js_runtime = yt_bins.get("js_runtime")

    cmd = [
        str(ytdlp_path),
        "--no-playlist",
        "--newline",
        "--progress",
        "--no-colors",
        "--ffmpeg-location", str(ffmpeg_path),
        "--referer", "https://www.pw.live/",
        "--retries", "5",
        "--fragment-retries", "5",
        "--concurrent-fragments", "8",
        "-f", _yt_format_selector(quality),
        "-S", "res,ext:mp4:m4a",
        "--merge-output-format", "mp4",
        "--remux-video", "mp4",
        "--progress-template",
        "download:PWPROG|%(progress._percent_str)s|%(progress._speed_str)s|%(progress.status)s",
        "--progress-template",
        "postprocess:PWPOST|%(progress.status)s",
        "-o", str(stage_dir / f"{save_name}.%(ext)s"),
    ]

    if isinstance(js_runtime, tuple) and len(js_runtime) == 2:
        runtime_name, runtime_path = js_runtime
        cmd.extend(["--js-runtimes", f"{runtime_name}:{runtime_path}"])

    cmd.append(yt_url)
    return cmd


def _run_ytdlp_process(
    cmd: List[str],
    log_path: Path,
    cancel_event: threading.Event,
    on_progress: Callable[[float, str, str], None],
) -> Tuple[int, str]:
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        creationflags=creationflags,
    )

    stop_watch = threading.Event()

    def _watch_cancel() -> None:
        while not stop_watch.wait(0.3):
            if cancel_event.is_set() and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                return

    watcher = threading.Thread(target=_watch_cancel, daemon=True)
    watcher.start()

    state = {
        "stream_idx": 0,
        "pct": 0.0,
        "speed": "",
        "stage": "Downloading",
    }
    last_error = ""

    def _handle_line(raw: str, log_file) -> None:
        nonlocal last_error
        line = raw.strip()
        if not line:
            return

        if line.startswith("PWPROG|"):
            parts = line.split("|")
            pct_str = parts[1] if len(parts) > 1 else ""
            spd_str = parts[2] if len(parts) > 2 else ""
            m_pct = PCT_NUM_RE.search(pct_str)
            if m_pct:
                raw_pct = min(100.0, max(0.0, float(m_pct.group(1))))
                if state["stream_idx"] <= 1:
                    est = round(raw_pct * 0.86, 1)
                else:
                    est = round(86.0 + raw_pct * 0.10, 1)
                if est > state["pct"]:
                    state["pct"] = est
            state["speed"] = _clean_yt_speed(spd_str)
            state["stage"] = "Downloading"
            on_progress(state["pct"], state["speed"], state["stage"])
            return

        if line.startswith("PWPOST|"):
            state["stage"] = "Merging MP4"
            state["pct"] = max(state["pct"], 98.0)
            state["speed"] = ""
            on_progress(state["pct"], "", state["stage"])
            return

        log_file.write(line + "\n")
        log_file.flush()

        lower = line.lower()
        if line.startswith("[download] Destination:"):
            state["stream_idx"] += 1
        elif line.startswith("[Merger]") or line.startswith("[VideoRemuxer]"):
            state["stage"] = "Merging MP4"
            state["pct"] = max(state["pct"], 98.0)
            state["speed"] = ""
            on_progress(state["pct"], "", state["stage"])
        elif lower.startswith("error:"):
            last_error = line[6:].strip()

    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    pending = ""

    try:
        with open(log_path, "a", encoding="utf-8") as log_file:
            assert proc.stdout is not None
            fd = proc.stdout.fileno()
            while True:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                text = ANSI_ESCAPE_RE.sub("", decoder.decode(chunk))
                pending += text
                parts = re.split(r"[\r\n]+", pending)
                pending = parts.pop() if parts else ""
                for part in parts:
                    _handle_line(part, log_file)

            tail = ANSI_ESCAPE_RE.sub("", pending + decoder.decode(b"", final=True))
            for part in re.split(r"[\r\n]+", tail):
                _handle_line(part, log_file)

            if cancel_event.is_set():
                log_file.write("\n[Cancelled by user]\n")
                log_file.flush()
    finally:
        stop_watch.set()
        watcher.join(timeout=2)

    try:
        rc = proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        rc = proc.wait()

    return rc, last_error


def _find_staged_media(stage_dir: Path, resolved_title: str) -> Optional[Path]:
    exact = stage_dir / f"{resolved_title}.mp4"
    if exact.exists():
        return exact
    for ext in (".mp4", ".mkv", ".webm", ".m4v", ".mov"):
        matches = sorted(p for p in stage_dir.glob(f"*{ext}") if p.is_file())
        if matches:
            return matches[0]
    return None


def _download_youtube_lecture(
    yt_url: str,
    title: str,
    download_dir: str,
    quality: str,
    cancel_event: threading.Event,
    on_progress: Callable[[float, str, str], None],
    stage_dir: Optional[Path] = None,
    safe_title: Optional[str] = None,
) -> tuple[bool, str, Optional[str], bool]:
    save_dir = Path(download_dir).expanduser()
    save_dir.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    resolved_title = safe_title or unique_base_name(save_dir, sanitize_filename(title))
    owns_stage = stage_dir is None
    active_stage = stage_dir if stage_dir is not None else (save_dir / f".tmp_{uuid.uuid4().hex[:8]}")
    log_path = LOGS_DIR / f"{resolved_title}.log"
    active_stage.mkdir(parents=True, exist_ok=True)

    try:
        if cancel_event.is_set():
            return False, "Cancelled", None, False

        on_progress(0.0, "", "Preparing YouTube engine")
        try:
            yt_bins = ensure_youtube_binaries(
                on_status=lambda status_txt: on_progress(0.0, "", status_txt)
            )
        except Exception as exc:
            return False, f"Failed to set up yt-dlp: {exc}", None, False

        if cancel_event.is_set():
            return False, "Cancelled", None, False

        on_progress(0.0, "", "Starting")
        cmd = _build_ytdlp_command(yt_url, active_stage, resolved_title, quality, yt_bins)
        rc, last_error = _run_ytdlp_process(cmd, log_path, cancel_event, on_progress)

        if cancel_event.is_set():
            return False, "Cancelled", None, False

        staged_media = _find_staged_media(active_stage, resolved_title)
        if rc == 0 and staged_media is not None:
            ext = staged_media.suffix or ".mp4"
            final_path = save_dir / f"{unique_base_name(save_dir, resolved_title, ext=ext)}{ext}"
            staged_media.replace(final_path)
            on_progress(100.0, "", "Completed")
            return True, f"Saved to {final_path.name}", str(final_path), False

        if last_error:
            short_err = last_error[:140]
            return False, f"YouTube download failed: {short_err}", None, False
        return False, f"Download failed (exit {rc}). Check logs/{resolved_title}.log", None, False
    finally:
        if owns_stage:
            shutil.rmtree(active_stage, ignore_errors=True)


def download_lecture(
    mpd_url: str,
    title: str,
    keys: List[str],
    download_dir: str,
    quality: str,
    cancel_event: threading.Event,
    on_progress: Callable[[float, str, str], None],
    stage_dir: Optional[Path] = None,
    safe_title: Optional[str] = None,
    source_type: str = "mpd",
) -> tuple[bool, str, Optional[str], bool]:
    """
    Download a lecture using either yt-dlp (Vidyapeeth / YouTube embeds) or
    N_m3u8DL-RE (standard PW ClearKey DASH streams), returning
    (success, message, output_mp4_path, hit_403).

    For MPD jobs where stage_dir is supplied by QueueManager, partial segments
    in stage_dir/work are preserved so a refreshed signed URL can resume in place.
    """
    resolved_source = (source_type or "").strip().lower()
    if resolved_source == "youtube" or is_youtube_url(mpd_url):
        return _download_youtube_lecture(
            yt_url=mpd_url,
            title=title,
            download_dir=download_dir,
            quality=quality,
            cancel_event=cancel_event,
            on_progress=on_progress,
            stage_dir=stage_dir,
            safe_title=safe_title,
        )

    save_dir = Path(download_dir).expanduser()
    save_dir.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    resolved_title = safe_title or unique_base_name(save_dir, sanitize_filename(title))
    owns_stage = stage_dir is None
    active_stage = stage_dir if stage_dir is not None else (save_dir / f".tmp_{uuid.uuid4().hex[:8]}")
    work_dir = active_stage / "work"
    log_path = LOGS_DIR / f"{resolved_title}.log"
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        on_progress(0.0, "", "Starting")
        cmd = _build_command(mpd_url, active_stage, work_dir, resolved_title, keys, quality)
        rc, _tail, saw_403, no_video = _run_process(
            cmd, log_path, cancel_event, on_progress, require_video=(quality != "best")
        )

        if cancel_event.is_set():
            return False, "Cancelled", None, False

        staged_mp4 = active_stage / f"{resolved_title}.mp4"
        if (rc != 0 or no_video or not staged_mp4.exists()) and quality != "best" and not saw_403:
            if staged_mp4.exists():
                try:
                    staged_mp4.unlink()
                except OSError:
                    pass
            on_progress(0.0, "", f"{quality} unavailable, retrying Best")
            fallback_cmd = _build_command(mpd_url, active_stage, work_dir, resolved_title, keys, "best")
            rc, _tail, saw_403, _no_video = _run_process(
                fallback_cmd, log_path, cancel_event, on_progress, require_video=False
            )
            if cancel_event.is_set():
                return False, "Cancelled", None, False

        if rc == 0 and staged_mp4.exists():
            final_mp4 = save_dir / f"{unique_base_name(save_dir, resolved_title)}.mp4"
            staged_mp4.replace(final_mp4)
            on_progress(100.0, "", "Completed")
            return True, f"Saved to {final_mp4.name}", str(final_mp4), False

        if saw_403:
            return False, "Signed stream link expired (403). Reload the lecture page and retry.", None, True

        return False, f"Download failed (exit {rc}). Check logs/{resolved_title}.log", None, False
    finally:
        if owns_stage:
            shutil.rmtree(active_stage, ignore_errors=True)