from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = ROOT / "extension"
OUT_DIR = ROOT / "releases"

SKIP_FILES = {"manifest.chrome.json", "manifest.firefox.json", "manifest.json"}
REQUIRED_ICONS = ("icons/icon16.png", "icons/icon32.png", "icons/icon128.png")


def _verify_icons() -> None:
    missing = [rel for rel in REQUIRED_ICONS if not (EXT_DIR / rel).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing required extension icons inside extension/: {', '.join(missing)}"
        )


def pack_target(manifest_name: str, out_zip_name: str) -> Path:
    manifest_src = EXT_DIR / manifest_name
    if not manifest_src.exists():
        raise FileNotFoundError(f"Missing manifest: {manifest_src}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / out_zip_name

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest_src, arcname="manifest.json")
        for path in sorted(EXT_DIR.rglob("*")):
            if path.is_dir():
                continue
            rel = path.relative_to(EXT_DIR)
            if rel.name in SKIP_FILES or rel.name.startswith("."):
                continue
            zf.write(path, arcname=rel.as_posix())

    print(f"  [OK] Packed {out_path.relative_to(ROOT)}")
    return out_path


def main() -> None:
    _verify_icons()
    pack_target("manifest.chrome.json", "pw-extension-chrome.zip")
    pack_target("manifest.firefox.json", "pw-extension-firefox-unsigned.zip")


if __name__ == "__main__":
    main()