import io
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Dict

import requests

from app.config import BINARIES_DIR

BENTO4_URL = "https://www.bok.net/Bento4/binaries/Bento4-SDK-1-6-0-641.x86_64-microsoft-win32.zip"
FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
NM3U8_RELEASES_API = "https://api.github.com/repos/nilaoda/N_m3u8DL-RE/releases"

HEADERS = {"User-Agent": "PW-Lecture-Downloader/1.0"}


def get_binary_paths() -> Dict[str, Path]:
    return {
        "n_m3u8dl": BINARIES_DIR / "N_m3u8DL-RE.exe",
        "mp4decrypt": BINARIES_DIR / "mp4decrypt.exe",
        "ffmpeg": BINARIES_DIR / "ffmpeg.exe",
    }


def _find_nm3u8_zip_url() -> str:
    resp = requests.get(NM3U8_RELEASES_API, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    for release in resp.json():
        for asset in release.get("assets", []):
            name = asset.get("name", "").lower()
            if "win-x64" in name and name.endswith(".zip"):
                return asset["browser_download_url"]
    raise RuntimeError("Could not locate a Windows x64 N_m3u8DL-RE release asset.")


def _download_bytes(url: str, label: str) -> bytes:
    print(f"  [Setup] Downloading {label}...")
    with requests.get(url, headers=HEADERS, stream=True, timeout=60) as resp:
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


def _extract_single_exe(zip_bytes: bytes, target_exe_name: str, dest_path: Path) -> None:
    target_lower = target_exe_name.lower()
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for member in zf.namelist():
            if Path(member).name.lower() == target_lower and not member.endswith("/"):
                with zf.open(member) as src, open(dest_path, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                return
    raise RuntimeError(f"{target_exe_name} not found inside downloaded archive.")


def ensure_binaries() -> Dict[str, Path]:
    """Ensure all 3 helper binaries exist in binaries/, downloading any missing ones."""
    BINARIES_DIR.mkdir(parents=True, exist_ok=True)
    paths = get_binary_paths()

    if not paths["n_m3u8dl"].exists():
        url = _find_nm3u8_zip_url()
        raw = _download_bytes(url, "N_m3u8DL-RE")
        _extract_single_exe(raw, "N_m3u8DL-RE.exe", paths["n_m3u8dl"])

    if not paths["mp4decrypt"].exists():
        raw = _download_bytes(BENTO4_URL, "mp4decrypt (Bento4)")
        _extract_single_exe(raw, "mp4decrypt.exe", paths["mp4decrypt"])

    if not paths["ffmpeg"].exists():
        raw = _download_bytes(FFMPEG_URL, "FFmpeg (essentials)")
        _extract_single_exe(raw, "ffmpeg.exe", paths["ffmpeg"])

    return paths


def binary_status() -> Dict[str, bool]:
    return {name: path.exists() for name, path in get_binary_paths().items()}