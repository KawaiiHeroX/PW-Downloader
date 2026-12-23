import logging
import sys

from app.binaries import binary_status, ensure_binaries, expected_binary_names
from app.config import APP_NAME, APP_VERSION, HOST, PORT, load_settings
from app.server import app, queue_mgr


def _quiet_flask_logs() -> None:
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    cli = sys.modules.get("flask.cli")
    if cli is not None:
        cli.show_server_banner = lambda *args, **kwargs: None


def _pause_before_exit() -> None:
    try:
        input("\n  Press Enter to exit...")
    except (EOFError, KeyboardInterrupt):
        pass


def main() -> None:
    print("    Made with <3 by KawaiiHeroX | github.com/KawaiiHeroX/PW-Downloader")
    print("=" * 64)
    print(f"  {APP_NAME} v{APP_VERSION} — Personal Offline Archiver")
    print("=" * 64)

    try:
        ensure_binaries()
    except Exception as exc:
        names = ", ".join(expected_binary_names().values())
        print(f"\n  [ERROR] Failed to prepare helper binaries: {exc}")
        print(f"  Check your internet connection or place {names}")
        print("  inside the 'binaries/' folder (or install them on your PATH).")
        _pause_before_exit()
        sys.exit(1)

    settings = load_settings()
    bins = binary_status()
    bin_line = " | ".join(f"{k}: {'OK' if v else 'MISSING'}" for k, v in bins.items())

    print(f"  Status   : Listening on http://{HOST}:{PORT}")
    print(f"  Save Dir : {settings['download_dir']}")
    print(f"  Quality  : {settings['quality']} (MP4)")
    print(f"  Binaries : {bin_line}")
    print("-" * 64)
    print("  Listening to the Extension.")
    print("  Open a lecture on pw.live and click Download in the extension")
    print("  to start downloading your lecture.")
    print("  (Keep this window open while downloading. Press Ctrl+C to quit)")
    print("=" * 64)

    queue_mgr.start()
    _quiet_flask_logs()

    try:
        app.run(host=HOST, port=PORT, debug=False, threaded=True, use_reloader=False)
    except OSError as exc:
        print(f"\n  [ERROR] Could not bind to {HOST}:{PORT} ({exc}).")
        print("  Another instance of PW Lecture Downloader may already be running.")
        _pause_before_exit()
        sys.exit(1)


if __name__ == "__main__":
    main()