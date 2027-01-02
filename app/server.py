import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Dict, Optional

from flask import Flask, jsonify, request

from app.binaries import binary_status
from app.config import APP_NAME, APP_VERSION, VALID_QUALITIES, load_settings, save_settings
from app.downloader import is_youtube_url
from app.queue_manager import QueueManager

app = Flask(__name__)
queue_mgr = QueueManager()
_browse_lock = threading.Lock()
_browse_state: Optional[Dict] = None


def _is_allowed_origin(origin: str) -> bool:
    if not origin:
        return True
    return origin.startswith((
        "chrome-extension://",
        "moz-extension://",
        "http://127.0.0.1",
        "http://localhost",
    ))


def _start_windows_picker(initial_dir: str) -> subprocess.Popen:
    ps_script = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "Add-Type -AssemblyName System.Windows.Forms; "
        "[System.Windows.Forms.Application]::EnableVisualStyles(); "
        "$owner = New-Object System.Windows.Forms.Form; "
        "$owner.TopMost = $true; "
        "$owner.StartPosition = 'CenterScreen'; "
        "$owner.FormBorderStyle = 'None'; "
        "$owner.Width = 1; "
        "$owner.Height = 1; "
        "$owner.Opacity = 0; "
        "$owner.ShowInTaskbar = $true; "
        "$owner.Text = 'Select Lecture Download Folder'; "
        "$owner.Show(); "
        "$owner.Activate(); "
        "$dialog = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$dialog.Description = 'Select Lecture Download Folder'; "
        "$dialog.ShowNewFolderButton = $true; "
        "if ($env:PW_BROWSE_INITIAL_DIR -and (Test-Path -LiteralPath $env:PW_BROWSE_INITIAL_DIR)) { "
        "$dialog.SelectedPath = $env:PW_BROWSE_INITIAL_DIR }; "
        "$res = $dialog.ShowDialog($owner); "
        "$owner.Close(); "
        "$owner.Dispose(); "
        "if ($res -eq [System.Windows.Forms.DialogResult]::OK) { Write-Output $dialog.SelectedPath }"
    )
    env = os.environ.copy()
    env["PW_BROWSE_INITIAL_DIR"] = initial_dir

    return subprocess.Popen(
        ["powershell", "-NoProfile", "-NonInteractive", "-STA", "-Command", ps_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def _start_linux_picker(initial_dir: str) -> Optional[subprocess.Popen]:
    """Launch native Linux folder dialog (zenity for GTK/GNOME/Xfce, kdialog for KDE)."""
    zenity = shutil.which("zenity")
    if zenity:
        init_arg = initial_dir.rstrip("/") + "/"
        return subprocess.Popen(
            [
                zenity,
                "--file-selection",
                "--directory",
                "--title=Select Lecture Download Folder",
                f"--filename={init_arg}",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    kdialog = shutil.which("kdialog")
    if kdialog:
        return subprocess.Popen(
            [
                kdialog,
                "--getexistingdirectory",
                initial_dir,
                "--title",
                "Select Lecture Download Folder",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    return None


def _start_macos_picker(initial_dir: str) -> Optional[subprocess.Popen]:
    """Launch native macOS folder dialog via osascript."""
    osascript = shutil.which("osascript") or "/usr/bin/osascript"
    if not Path(osascript).exists():
        return None

    applescript = (
        "on run argv\n"
        "  set initDir to item 1 of argv\n"
        "  set hasLoc to false\n"
        "  try\n"
        "    set defaultLoc to POSIX file initDir as alias\n"
        "    set hasLoc to true\n"
        "  end try\n"
        "  activate\n"
        "  if hasLoc then\n"
        "    set chosen to choose folder with prompt \"Select Lecture Download Folder\" default location defaultLoc\n"
        "  else\n"
        "    set chosen to choose folder with prompt \"Select Lecture Download Folder\"\n"
        "  end if\n"
        "  return POSIX path of chosen\n"
        "end run\n"
    )
    return subprocess.Popen(
        [osascript, "-e", applescript, "--", initial_dir],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _pick_folder_tkinter(initial_dir: str) -> Optional[str]:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as exc:
        if sys.platform.startswith("linux"):
            hint = "Install 'zenity' (e.g. sudo apt install zenity) or type the folder path directly."
        else:
            hint = "Type the folder path directly."
        raise RuntimeError(f"No native folder picker found. {hint}") from exc

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    selected = filedialog.askdirectory(title="Select Lecture Download Folder", initialdir=initial_dir)
    root.destroy()
    return selected or None


@app.before_request
def _guard_origin():
    origin = request.headers.get("Origin", "")
    if origin and not _is_allowed_origin(origin):
        return jsonify({"ok": False, "error": "Origin not allowed."}), 403
    if request.method == "OPTIONS":
        return "", 204
    return None


@app.after_request
def _add_cors(resp):
    origin = request.headers.get("Origin", "")
    if origin and _is_allowed_origin(origin):
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "ok": True,
        "app": APP_NAME,
        "version": APP_VERSION,
        "binaries": binary_status(),
        "settings": load_settings(),
    })


@app.route("/settings", methods=["GET", "POST"])
def settings_route():
    if request.method == "GET":
        return jsonify({"ok": True, "settings": load_settings()})

    data = request.get_json(silent=True) or {}
    download_dir = str(data.get("download_dir", "")).strip()
    quality = str(data.get("quality", "")).strip().lower()

    if quality and quality not in VALID_QUALITIES:
        return jsonify({"ok": False, "error": f"Quality must be one of {VALID_QUALITIES}"}), 400

    try:
        updated = save_settings(download_dir=download_dir, quality=quality)
    except OSError as exc:
        return jsonify({"ok": False, "error": f"Invalid download folder: {exc}"}), 400

    return jsonify({"ok": True, "settings": updated})


@app.route("/browse", methods=["POST"])
def browse_folder():
    """Open a native folder dialog and persist the chosen directory."""
    global _browse_state
    current = load_settings()["download_dir"]

    # Close any stale picker process before opening a fresh one (Windows, macOS & Linux)
    with _browse_lock:
        if _browse_state is not None:
            _browse_state["superseded"] = True
            old_proc = _browse_state["proc"]
            if old_proc.poll() is None:
                try:
                    old_proc.terminate()
                except OSError:
                    pass

        proc: Optional[subprocess.Popen] = None
        if os.name == "nt":
            proc = _start_windows_picker(current)
        elif sys.platform == "darwin":
            proc = _start_macos_picker(current)
        elif sys.platform.startswith("linux"):
            proc = _start_linux_picker(current)

        my_state: Optional[Dict] = None
        if proc is not None:
            my_state = {"proc": proc, "superseded": False}
            _browse_state = my_state

    if proc is None:
        try:
            selected = _pick_folder_tkinter(current)
            if not selected:
                return jsonify({"ok": True, "cancelled": True, "settings": load_settings()})
            updated = save_settings(download_dir=selected)
            return jsonify({"ok": True, "cancelled": False, "settings": updated})
        except Exception as exc:
            return jsonify({"ok": False, "error": f"Could not open folder picker: {exc}"}), 500

    try:
        stdout, stderr = proc.communicate(timeout=300)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return jsonify({"ok": True, "cancelled": True, "settings": load_settings()})
    finally:
        with _browse_lock:
            if _browse_state is my_state:
                _browse_state = None

    if my_state is not None and my_state["superseded"]:
        return jsonify({"ok": True, "cancelled": True, "settings": load_settings()})

    if proc.returncode != 0:
        if os.name != "nt" and proc.returncode in (1, 5):
            return jsonify({"ok": True, "cancelled": True, "settings": load_settings()})
        err = (stderr or "").strip()
        if not err:
            return jsonify({"ok": True, "cancelled": True, "settings": load_settings()})
        return jsonify({"ok": False, "error": f"Could not open folder picker: {err}"}), 500

    selected = (stdout or "").strip()
    if not selected:
        return jsonify({"ok": True, "cancelled": True, "settings": load_settings()})

    try:
        updated = save_settings(download_dir=selected)
        return jsonify({"ok": True, "cancelled": False, "settings": updated})
    except OSError as exc:
        return jsonify({"ok": False, "error": f"Invalid download folder: {exc}"}), 400


@app.route("/open-folder", methods=["POST"])
def open_folder():
    folder = Path(load_settings()["download_dir"]).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    try:
        if os.name == "nt":
            os.startfile(str(folder))
        elif sys.platform == "darwin":
            opener = shutil.which("open") or "/usr/bin/open"
            subprocess.Popen(
                [opener, str(folder)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        elif sys.platform.startswith("linux"):
            opener = shutil.which("xdg-open")
            if not opener:
                return jsonify({"ok": False, "error": "xdg-open not found. Install 'xdg-utils'."}), 500
            subprocess.Popen(
                [opener, str(folder)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        else:
            return jsonify({"ok": False, "error": f"Opening folders is not supported on {sys.platform}."}), 501
        return jsonify({"ok": True, "path": str(folder)})
    except OSError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500


@app.route("/download", methods=["POST"])
def enqueue_download():
    data = request.get_json(silent=True) or {}
    mpd_url = str(data.get("mpd_url") or data.get("stream_url") or "").strip()
    if not mpd_url.startswith(("http://", "https://")):
        return jsonify({"ok": False, "error": "Missing or invalid stream URL."}), 400

    raw_source = str(data.get("source_type", "")).strip().lower()
    source_type = "youtube" if (raw_source == "youtube" or is_youtube_url(mpd_url)) else "mpd"

    title = str(data.get("title", "")).strip() or "PW_Lecture"
    raw_keys = data.get("keys")
    if source_type == "youtube":
        keys = []
    elif isinstance(raw_keys, list):
        keys = [str(k).strip() for k in raw_keys if str(k).strip()]
    elif isinstance(raw_keys, str) and raw_keys.strip():
        keys = [raw_keys.strip()]
    else:
        single = str(data.get("key", "")).strip()
        keys = [single] if single else []

    saved = load_settings()
    quality = str(data.get("quality", saved["quality"])).strip().lower()
    if quality not in VALID_QUALITIES:
        quality = saved["quality"]

    download_dir = str(data.get("download_dir", saved["download_dir"])).strip() or saved["download_dir"]
    updated_settings = save_settings(download_dir=download_dir, quality=quality)

    page_url = str(data.get("page_url", "")).strip()
    if page_url and not page_url.startswith(("http://", "https://")):
        page_url = ""

    job, pos = queue_mgr.enqueue(
        mpd_url=mpd_url,
        title=title,
        keys=keys,
        download_dir=updated_settings["download_dir"],
        quality=updated_settings["quality"],
        page_url=page_url,
        source_type=source_type,
    )
    return jsonify({"ok": True, "job": job, "position": pos, "settings": updated_settings}), 202


@app.route("/refresh-job", methods=["POST"])
def refresh_job():
    data = request.get_json(silent=True) or {}
    job_id = str(data.get("job_id", "")).strip()
    mpd_url = str(data.get("mpd_url", "")).strip()
    if not job_id or not mpd_url.startswith(("http://", "https://")):
        return jsonify({"ok": False, "error": "Missing job_id or invalid mpd_url."}), 400

    raw_keys = data.get("keys")
    keys = [str(k).strip() for k in raw_keys if str(k).strip()] if isinstance(raw_keys, list) else []
    ok, msg = queue_mgr.complete_refresh(job_id, mpd_url, keys)
    return jsonify({"ok": ok, "message": msg}), (200 if ok else 409)


@app.route("/status", methods=["GET"])
def status():
    state = queue_mgr.get_state()
    state["ok"] = True
    state["settings"] = load_settings()
    return jsonify(state)


@app.route("/cancel", methods=["POST"])
def cancel_job():
    data = request.get_json(silent=True) or {}
    job_id = str(data.get("job_id", "")).strip()
    if not job_id:
        return jsonify({"ok": False, "error": "Missing job_id."}), 400
    ok, msg = queue_mgr.cancel(job_id)
    return jsonify({"ok": ok, "message": msg}), (200 if ok else 404)


@app.route("/clear-history", methods=["POST"])
def clear_history():
    queue_mgr.clear_history()
    return jsonify({"ok": True})