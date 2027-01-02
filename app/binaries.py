import io
import os
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import threading
import zipfile
from pathlib import Path
from typing import Callable, Dict, Optional, Tuple

import requests

from app.config import APP_VERSION, BINARIES_DIR

IS_WINDOWS = os.name == "nt"
IS_LINUX = sys.platform.startswith("linux")
IS_MACOS = sys.platform == "darwin"

BENTO4_WIN_X64_URL = "https://www.bok.net/Bento4/binaries/Bento4-SDK-1-6-0-641.x86_64-microsoft-win32.zip"
BENTO4_LINUX_X64_URL = "https://www.bok.net/Bento4/binaries/Bento4-SDK-1-6-0-641.x86_64-unknown-linux.zip"
BENTO4_MACOS_URL = "https://www.bok.net/Bento4/binaries/Bento4-SDK-1-6-0-639.universal-apple-macosx.zip"

FFMPEG_WIN_X64_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
FFMPEG_LINUX_X64_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz"
FFMPEG_LINUX_ARM64_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linuxarm64-gpl.tar.xz"
FFMPEG_MACOS_ARM64_URL = "https://ffmpeg.martin-riedl.de/redirect/latest/macos/arm64/snapshot/ffmpeg.zip"
FFMPEG_MACOS_X64_URL = "https://ffmpeg.martin-riedl.de/redirect/latest/macos/amd64/release/ffmpeg.zip"

NM3U8_RELEASES_API = "https://api.github.com/repos/nilaoda/N_m3u8DL-RE/releases"

# Lazy on-demand binaries for Vidyapeeth / YouTube embeds (never bundled in releases)
YTDLP_WIN_X64_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
YTDLP_LINUX_X64_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux"
YTDLP_LINUX_ARM64_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux_aarch64"
YTDLP_MACOS_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_macos"

QJS_WIN_X64_URL = "https://github.com/quickjs-ng/quickjs/releases/latest/download/qjs-windows-x86_64.exe"
QJS_LINUX_X64_URL = "https://github.com/quickjs-ng/quickjs/releases/latest/download/qjs-linux-x86_64"
QJS_LINUX_ARM64_URL = "https://github.com/quickjs-ng/quickjs/releases/latest/download/qjs-linux-aarch64"
QJS_MACOS_ARM64_URL = "https://github.com/quickjs-ng/quickjs/releases/latest/download/qjs-darwin-arm64"

_PATH_CANDIDATES: Dict[str, Tuple[str, ...]] = {
    "n_m3u8dl": ("N_m3u8DL-RE", "n-m3u8dl-re"),
    "mp4decrypt": ("mp4decrypt",),
    "ffmpeg": ("ffmpeg",),
}

_MACOS_EXTRA_BIN_DIRS: Tuple[Path, ...] = (
    Path("/opt/homebrew/bin"),
    Path("/usr/local/bin"),
)

_yt_setup_lock = threading.Lock()


def _request_headers(github_api: bool = False) -> Dict[str, str]:
    headers = {"User-Agent": f"PW-Lecture-Downloader/{APP_VERSION}"}
    if github_api:
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    return headers


def _detect_arch() -> str:
    machine = platform.machine().lower()
    if machine in ("x86_64", "amd64", "x64"):
        return "x64"
    if machine in ("aarch64", "arm64"):
        return "arm64"
    return machine


def _clear_macos_quarantine(path: Path) -> None:
    if not IS_MACOS or not path.exists():
        return
    xattr = shutil.which("xattr") or "/usr/bin/xattr"
    if not Path(xattr).exists():
        return
    try:
        subprocess.run(
            [xattr, "-d", "com.apple.quarantine", str(path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        pass


def _make_executable(path: Path) -> None:
    if not IS_WINDOWS and path.exists():
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        _clear_macos_quarantine(path)


def expected_binary_names() -> Dict[str, str]:
    ext = ".exe" if IS_WINDOWS else ""
    return {
        "n_m3u8dl": f"N_m3u8DL-RE{ext}",
        "mp4decrypt": f"mp4decrypt{ext}",
        "ffmpeg": f"ffmpeg{ext}",
    }


def get_local_binary_paths() -> Dict[str, Path]:
    return {key: BINARIES_DIR / name for key, name in expected_binary_names().items()}


def get_youtube_binary_paths() -> Dict[str, Path]:
    ext = ".exe" if IS_WINDOWS else ""
    return {
        "yt_dlp": BINARIES_DIR / f"yt-dlp{ext}",
        "qjs": BINARIES_DIR / f"qjs{ext}",
    }


def _find_executable(exe_name: str) -> Optional[Path]:
    found = shutil.which(exe_name)
    if found:
        return Path(found)
    if IS_MACOS:
        for extra_dir in _MACOS_EXTRA_BIN_DIRS:
            probe = extra_dir / exe_name
            if probe.is_file() and os.access(probe, os.X_OK):
                return probe
    return None


def _find_on_path(key: str) -> Optional[Path]:
    if IS_WINDOWS:
        return None
    for candidate in _PATH_CANDIDATES.get(key, ()):
        found = _find_executable(candidate)
        if found is not None:
            return found
    return None


def _find_system_js_runtime() -> Optional[Tuple[str, Path]]:
    for runtime_name, exe_name in (("deno", "deno"), ("quickjs", "qjs"), ("node", "node")):
        found = _find_executable(exe_name)
        if found is not None:
            return runtime_name, found
    return None


def get_binary_paths() -> Dict[str, Path]:
    """Resolve each core helper binary, preferring local binaries/ then system PATH on macOS/Linux."""
    resolved: Dict[str, Path] = {}
    for key, local_path in get_local_binary_paths().items():
        if local_path.exists():
            resolved[key] = local_path
            continue
        system_path = _find_on_path(key)
        resolved[key] = system_path if system_path is not None else local_path
    return resolved


def _find_nm3u8_archive_url() -> str:
    arch = _detect_arch()
    if IS_WINDOWS:
        token = f"win-{arch}"
        suffix = ".zip"
        label = f"Windows {arch}"
    elif IS_LINUX:
        token = f"linux-{arch}"
        suffix = ".tar.gz"
        label = f"Linux {arch}"
    elif IS_MACOS:
        token = f"osx-{arch}"
        suffix = ".tar.gz"
        label = f"macOS {arch}"
    else:
        raise RuntimeError(f"Unsupported OS for automatic N_m3u8DL-RE download: {sys.platform}")

    resp = requests.get(NM3U8_RELEASES_API, headers=_request_headers(github_api=True), timeout=20)
    resp.raise_for_status()
    for release in resp.json():
        for asset in release.get("assets", []):
            name = asset.get("name", "").lower()
            if token not in name or not name.endswith(suffix):
                continue
            if IS_LINUX and ("musl" in name or "android" in name):
                continue
            return asset["browser_download_url"]
    raise RuntimeError(f"Could not locate a {label} N_m3u8DL-RE release asset.")


def _get_bento4_url() -> str:
    arch = _detect_arch()
    if IS_WINDOWS and arch == "x64":
        return BENTO4_WIN_X64_URL
    if IS_LINUX and arch == "x64":
        return BENTO4_LINUX_X64_URL
    if IS_MACOS and arch in ("arm64", "x64"):
        return BENTO4_MACOS_URL
    hint = "brew install bento4" if IS_MACOS else "your package manager"
    raise RuntimeError(
        f"No prebuilt mp4decrypt binary for {sys.platform} ({arch}). "
        f"Install Bento4/mp4decrypt via {hint} or place 'mp4decrypt' in binaries/."
    )


def _get_ffmpeg_url() -> str:
    arch = _detect_arch()
    if IS_WINDOWS and arch == "x64":
        return FFMPEG_WIN_X64_URL
    if IS_LINUX and arch == "x64":
        return FFMPEG_LINUX_X64_URL
    if IS_LINUX and arch == "arm64":
        return FFMPEG_LINUX_ARM64_URL
    if IS_MACOS and arch == "arm64":
        return FFMPEG_MACOS_ARM64_URL
    if IS_MACOS and arch == "x64":
        return FFMPEG_MACOS_X64_URL
    hint = "brew install ffmpeg" if IS_MACOS else "sudo apt install ffmpeg"
    raise RuntimeError(
        f"No prebuilt FFmpeg binary for {sys.platform} ({arch}). "
        f"Install ffmpeg via your package manager (e.g. {hint})."
    )


def _get_ytdlp_url() -> Optional[str]:
    arch = _detect_arch()
    if IS_WINDOWS and arch in ("x64", "arm64"):
        return YTDLP_WIN_X64_URL
    if IS_LINUX and arch == "x64":
        return YTDLP_LINUX_X64_URL
    if IS_LINUX and arch == "arm64":
        return YTDLP_LINUX_ARM64_URL
    if IS_MACOS and arch in ("arm64", "x64"):
        return YTDLP_MACOS_URL
    return None


def _get_qjs_url() -> Optional[str]:
    arch = _detect_arch()
    if IS_WINDOWS and arch in ("x64", "arm64"):
        return QJS_WIN_X64_URL
    if IS_LINUX and arch == "x64":
        return QJS_LINUX_X64_URL
    if IS_LINUX and arch == "arm64":
        return QJS_LINUX_ARM64_URL
    if IS_MACOS and arch == "arm64":
        return QJS_MACOS_ARM64_URL
    return None


def _download_bytes(url: str, label: str) -> bytes:
    print(f"  [Setup] Downloading {label}...")
    with requests.get(url, headers=_request_headers(), stream=True, timeout=60) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("content-length", 0))
        buf = io.BytesIO()
        downloaded = 0
        for chunk in resp.iter_content(chunk_size=131072):
            if not chunk:
                continue
            buf.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = min(100.0, downloaded * 100.0 / total)
                mb_done = downloaded / (1024 * 1024)
                mb_tot = total / (1024 * 1024)
                sys.stdout.write(f"\r          {pct:5.1f}% ({mb_done:.1f} / {mb_tot:.1f} MB)")
                sys.stdout.flush()
        if total > 0:
            print()
        return buf.getvalue()


def _download_to_file(url: str, dest_path: Path, label: str) -> None:
    print(f"\n  [Setup] Downloading {label}...", flush=True)
    tmp_path = dest_path.with_name(f".{dest_path.name}.tmp")
    try:
        with requests.get(url, headers=_request_headers(), stream=True, timeout=60) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0))
            downloaded = 0
            with open(tmp_path, "wb") as dst:
                for chunk in resp.iter_content(chunk_size=131072):
                    if not chunk:
                        continue
                    dst.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = min(100.0, downloaded * 100.0 / total)
                        mb_done = downloaded / (1024 * 1024)
                        mb_tot = total / (1024 * 1024)
                        sys.stdout.write(f"\r          {pct:5.1f}% ({mb_done:.1f} / {mb_tot:.1f} MB)")
                        sys.stdout.flush()
            if total > 0:
                print(flush=True)
        _make_executable(tmp_path)
        tmp_path.replace(dest_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _write_stream_atomic(src_stream, dest_path: Path) -> None:
    tmp_path = dest_path.with_name(f".{dest_path.name}.tmp")
    try:
        with open(tmp_path, "wb") as dst:
            shutil.copyfileobj(src_stream, dst)
        _make_executable(tmp_path)
        tmp_path.replace(dest_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _extract_binary(archive_bytes: bytes, source_url: str, target_name: str, dest_path: Path) -> None:
    target_lower = target_name.lower()
    is_zip = source_url.lower().endswith(".zip") or zipfile.is_zipfile(io.BytesIO(archive_bytes))

    if is_zip:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as zf:
            for info in zf.infolist():
                if not info.is_dir() and Path(info.filename).name.lower() == target_lower:
                    with zf.open(info) as src:
                        _write_stream_atomic(src, dest_path)
                    return
    else:
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:*") as tf:
            for member in tf.getmembers():
                if member.isfile() and Path(member.name).name.lower() == target_lower:
                    extracted = tf.extractfile(member)
                    if extracted is not None:
                        with extracted as src:
                            _write_stream_atomic(src, dest_path)
                        return

    raise RuntimeError(f"{target_name} not found inside downloaded archive.")


def ensure_binaries(force_local: bool = False) -> Dict[str, Path]:
    """
    Ensure all 3 core helper binaries are available.
    - Checks local binaries/ first (and enforces +x on macOS/Linux).
    - On macOS/Linux, reuses binaries already in system PATH unless force_local=True.
    - Downloads any remaining missing binaries into binaries/.
    """
    BINARIES_DIR.mkdir(parents=True, exist_ok=True)
    local_paths = get_local_binary_paths()
    names = expected_binary_names()

    def _needs_download(key: str) -> bool:
        if local_paths[key].exists():
            _make_executable(local_paths[key])
            return False
        if not force_local and _find_on_path(key) is not None:
            return False
        return True

    if _needs_download("n_m3u8dl"):
        url = _find_nm3u8_archive_url()
        raw = _download_bytes(url, "N_m3u8DL-RE")
        _extract_binary(raw, url, names["n_m3u8dl"], local_paths["n_m3u8dl"])

    if _needs_download("mp4decrypt"):
        url = _get_bento4_url()
        raw = _download_bytes(url, "mp4decrypt (Bento4)")
        _extract_binary(raw, url, names["mp4decrypt"], local_paths["mp4decrypt"])

    if _needs_download("ffmpeg"):
        url = _get_ffmpeg_url()
        if IS_WINDOWS:
            label = "FFmpeg (essentials)"
        elif IS_MACOS:
            label = "FFmpeg (static macOS)"
        else:
            label = "FFmpeg (static Linux)"
        raw = _download_bytes(url, label)
        _extract_binary(raw, url, names["ffmpeg"], local_paths["ffmpeg"])

    return local_paths if force_local else get_binary_paths()


def ensure_youtube_binaries(
    on_status: Optional[Callable[[str], None]] = None,
) -> Dict[str, object]:
    """
    Lazily ensure standalone yt-dlp and a JS runtime (QuickJS-NG) are available
    on first YouTube / Vidyapeeth download. Never called at startup or in CI bundles.
    """
    with _yt_setup_lock:
        BINARIES_DIR.mkdir(parents=True, exist_ok=True)
        yt_paths = get_youtube_binary_paths()

        ytdlp_path = yt_paths["yt_dlp"]
        if ytdlp_path.exists():
            _make_executable(ytdlp_path)
        else:
            url = _get_ytdlp_url()
            if url:
                if on_status:
                    on_status("Downloading yt-dlp (1st time)")
                _download_to_file(url, ytdlp_path, "yt-dlp (Vidyapeeth / YouTube helper)")
            else:
                sys_ytdlp = _find_executable("yt-dlp")
                if sys_ytdlp is None:
                    hint = "brew install yt-dlp" if IS_MACOS else "your package manager"
                    raise RuntimeError(
                        f"No prebuilt yt-dlp binary for {sys.platform} ({_detect_arch()}). "
                        f"Install yt-dlp via {hint} or place it in binaries/."
                    )
                ytdlp_path = sys_ytdlp

        js_runtime: Optional[Tuple[str, Path]] = None
        qjs_path = yt_paths["qjs"]
        if qjs_path.exists():
            _make_executable(qjs_path)
            js_runtime = ("quickjs", qjs_path)
        else:
            qjs_url = _get_qjs_url()
            if qjs_url:
                try:
                    if on_status:
                        on_status("Downloading QuickJS (1st time)")
                    _download_to_file(qjs_url, qjs_path, "QuickJS-NG (~2 MB JS runtime)")
                    js_runtime = ("quickjs", qjs_path)
                except Exception:
                    js_runtime = _find_system_js_runtime()
            else:
                js_runtime = _find_system_js_runtime()

        return {
            "yt_dlp": ytdlp_path,
            "js_runtime": js_runtime,
            "ffmpeg": get_binary_paths()["ffmpeg"],
        }


def binary_status() -> Dict[str, bool]:
    return {name: path.exists() for name, path in get_binary_paths().items()}