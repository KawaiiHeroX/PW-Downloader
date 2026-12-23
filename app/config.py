import json
import sys
from pathlib import Path
from typing import Dict

APP_NAME = "PW Lecture Downloader"
APP_VERSION = "1.1.0"
HOST = "127.0.0.1"
PORT = 45678

VALID_QUALITIES = ("best", "1080p", "720p", "480p", "360p")


def get_base_dir() -> Path:
    """Resolve app root cleanly for both source execution and PyInstaller executable."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = get_base_dir()
BINARIES_DIR = BASE_DIR / "binaries"
LOGS_DIR = BASE_DIR / "logs"
CONFIG_FILE = BASE_DIR / "config.json"
DEFAULT_DOWNLOAD_DIR = Path.home() / "Downloads" / "PW-Lectures"


def load_settings() -> Dict[str, str]:
    defaults = {
        "download_dir": str(DEFAULT_DOWNLOAD_DIR),
        "quality": "720p",
    }
    if CONFIG_FILE.exists():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                if saved.get("download_dir"):
                    defaults["download_dir"] = str(Path(str(saved["download_dir"])).expanduser())
                if saved.get("quality") in VALID_QUALITIES:
                    defaults["quality"] = saved["quality"]
        except (OSError, json.JSONDecodeError):
            pass

    Path(defaults["download_dir"]).expanduser().mkdir(parents=True, exist_ok=True)
    return defaults


def save_settings(download_dir: str = "", quality: str = "") -> Dict[str, str]:
    current = load_settings()
    if download_dir.strip():
        target = Path(download_dir.strip()).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        current["download_dir"] = str(target)
    if quality in VALID_QUALITIES:
        current["quality"] = quality

    CONFIG_FILE.write_text(json.dumps(current, indent=2), encoding="utf-8")
    return current