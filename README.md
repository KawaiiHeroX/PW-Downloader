<div align="center">

<img src="extension/icons/icon128.png" alt="PW Lecture Downloader Logo" width="96" height="96" />

# 🎓 PW Lecture Downloader

**Personal Offline Lecture Archiver for Students with Unreliable Internet**

[![Latest Release](https://img.shields.io/github/v/release/KawaiiHeroX/PW-Downloader?style=for-the-badge&logo=github&color=2563eb)](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest) [![Platform: Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#-for-windows) [![Platform: macOS](https://img.shields.io/badge/macOS-Apple%20Silicon%20%2F%20Intel-000000?style=for-the-badge&logo=apple&logoColor=white)](#-for-macos-apple-silicon--intel) [![Platform: Linux](https://img.shields.io/badge/Linux-x64%20%2F%20Source-FCC624?style=for-the-badge&logo=linux&logoColor=black)](#-for-linux-x64) [![Firefox Add-on](https://img.shields.io/badge/Firefox-Signed%20.XPI-FF7139?style=for-the-badge&logo=firefox-browser&logoColor=white)](#-for-firefox-1-click-signed-add-on) [![Chrome / Edge](https://img.shields.io/badge/Chrome%20%2F%20Edge-MV3%20Extension-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white)](#-for-chrome--edge--brave-unpacked) [![License: MIT](https://img.shields.io/badge/License-MIT-16a34a?style=for-the-badge)](LICENSE)

[⚠️ Disclaimer](#%EF%B8%8F-important-disclaimer) • [✨ Features](#-features) • [🚀 User Guide](#-guide-1-for-users-pre-built-apps--1-click-install) • [🛠️ Build Yourself](#%EF%B8%8F-guide-2-for-developers-run-from-source--build) • [❓ FAQ](#-troubleshooting--faq) • [🔒 Privacy](PRIVACY.md)

</div>

---

## ⚠️ Important Disclaimer

> **Active Subscription Required.**
>
> This project is built strictly as a **personal offline lecture archiver** for students who **already own an active PW subscription** and deal with poor indoor signal, limited mobile data, or travel to low-connectivity areas.
>
> * ❌ This tool does **not** bypass paywalls, crack authentication, or grant access to any content your account cannot already play in your browser.
> * ❌ Do **not** redistribute, re-upload, or share downloaded lectures. All rights to course material belong exclusively to their respective creators and platform owners.

---

## ✨ Features

| Feature | What It Does |
| :--- | :--- |
| 🖱️ **Instant Lecture Detection** | Automatically detects playable standard PW lectures and Vidyapeeth (embedded YouTube) lectures on `pw.live` — no manual URL copying required. |
| 🎞️ **Clean MP4 Output** | Pick **Best**, **1080p**, **720p**, **480p**, or **360p** and save clean, phone-ready `.mp4` files with zero leftover temporary files. |
| 📋 **1-at-a-Time Queue** | Queue multiple lectures in a row. Downloads run sequentially so your bandwidth isn't split across simultaneous streams. |
| 🔄 **Automatic Session Refresh & Resume** | Keeps queued and long-running downloads active on slow connections and preserves cached segments if a download needs to retry. |
| 💾 **Remembers Your Settings** | Native OS folder picker (Windows, macOS & Linux) with persistent memory for both your download directory and preferred quality across restarts. |
| 📊 **Live Progress Everywhere** | Real-time percentage, download speed (`MB/s`), and status updates displayed in both the extension popup and companion app. |
| 🔒 **100% Local & Open Source** | Runs strictly on your local machine with zero analytics or tracking, plus transparent GitHub Actions builds with `SHA256SUMS.txt`. |

---

## 🚀 Guide 1: For Users (Pre-Built Apps & 1-Click Install)

No Python or coding knowledge needed. Head to the **[Latest Release Page](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest)** and follow these 3 quick steps.

### Step 1 — Install the Browser Extension

*(Works identically on Windows, macOS, and Linux.)*

#### 🦊 For Firefox (1-Click Signed Add-on)

![Firefox](https://img.shields.io/badge/Firefox-Mozilla%20AMO%20Signed-FF7139?style=flat-square&logo=firefox-browser&logoColor=white)

1. Go to **[Releases](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest)** and download **`pw-extension-firefox.xpi`**.
2. **Drag and drop** the `.xpi` file directly onto any open Firefox window.
   * *(Alternative: Open `about:addons` → click the ⚙️ gear icon → **Install Add-on From File...** → select `pw-extension-firefox.xpi`.)*
3. Click **Add** when prompted. The extension is officially signed via Mozilla AMO and stays installed permanently.

#### 🌐 For Chrome / Edge / Brave (Unpacked)

![Chrome](https://img.shields.io/badge/Chrome-Load%20Unpacked-4285F4?style=flat-square&logo=googlechrome&logoColor=white) ![Edge](https://img.shields.io/badge/Edge-Load%20Unpacked-0078D7?style=flat-square&logo=microsoftedge&logoColor=white) ![Brave](https://img.shields.io/badge/Brave-Load%20Unpacked-FB542B?style=flat-square&logo=brave&logoColor=white)

1. Go to **[Releases](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest)** and download **`pw-extension-chrome.zip`**.
2. Extract the `.zip` to a permanent folder on your PC *(do not delete this folder later)*.
3. Open `chrome://extensions` (or `edge://extensions` / `brave://extensions`).
4. Toggle **Developer mode** ON in the top-right corner.
5. Click **Load unpacked** and select the extracted folder, then pin **Lecture Offline Archiver** to your toolbar.

---

### Step 2 — Download & Run the Companion App

*(Vidyapeeth / YouTube lectures automatically download `yt-dlp` and `QuickJS-NG` on first use into `binaries/` — they are never bundled into release archives so downloads stay slim.)*

#### 🪟 For Windows

From the **[Releases Page](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest)**, download **one** of the following:

| Download Option | Best For | What's Inside |
| :--- | :--- | :--- |
| 📦 **`pw-downloader-portable.zip`** *(Recommended)* | Beginners / Instant Start | `pw-downloader.exe` + pre-bundled `N_m3u8DL-RE`, `mp4decrypt`, and `ffmpeg`. Just unzip and double-click. |
| ⚡ **`pw-downloader-lite.exe`** | Smallest Download (~15 MB) | Standalone `.exe` that automatically downloads the 3 helper binaries into `binaries/` on first launch. |

1. Unzip `pw-downloader-portable.zip` (if using Portable) and double-click **`pw-downloader.exe`**.
2. Keep the console window open — once you see **`Listening to the Extension`**, you are ready to download.

> **Windows SmartScreen Notice:** Because this is an unsigned open-source `.exe`, Windows may show *"Windows protected your PC"* on first launch. Click **More info → Run anyway**. Every release binary is compiled directly from this public repository via GitHub Actions and includes `SHA256SUMS.txt` for verification.

#### 🍎 For macOS (Apple Silicon & Intel)

From the **[Releases Page](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest)**, pick the build for your Mac (`arm64` for Apple Silicon M1/M2/M3/M4+, or `x64` for Intel):

| Download Option | Best For | What's Inside |
| :--- | :--- | :--- |
| 📦 **`pw-downloader-macos-<arch>-portable.tar.gz`** *(Recommended)* | Instant Start | `pw-downloader` + pre-bundled macOS `N_m3u8DL-RE`, `mp4decrypt`, and `ffmpeg`. |
| ⚡ **`pw-downloader-macos-<arch>-lite`** | Smallest Download (~15 MB) | Standalone binary that reuses Homebrew/`PATH` binaries or auto-downloads any missing ones into `binaries/` on first launch. |

```bash
# If using the portable bundle (replace arm64 with x64 on Intel Macs):
tar -xzf pw-downloader-macos-arm64-portable.tar.gz
cd pw-downloader-macos-arm64
xattr -cr .
./pw-downloader
```

*(If using Lite: `chmod +x pw-downloader-macos-arm64-lite && xattr -d com.apple.quarantine pw-downloader-macos-arm64-lite && ./pw-downloader-macos-arm64-lite`.)*

> **macOS Gatekeeper Notice:** Because this is an unsigned open-source binary, macOS may block it until you remove the quarantine attribute with `xattr -cr .` (or approve it in **System Settings → Privacy & Security**). Native Finder folder picking (`osascript`) and opening (`open`) work out of the box.

#### 🐧 For Linux (x64)

From the **[Releases Page](https://github.com/KawaiiHeroX/PW-Downloader/releases/latest)**, download **one** of the following:

| Download Option | Best For | What's Inside |
| :--- | :--- | :--- |
| 📦 **`pw-downloader-linux-x64-portable.tar.gz`** *(Recommended)* | Instant Start | `pw-downloader` + pre-bundled Linux `N_m3u8DL-RE`, `mp4decrypt`, and `ffmpeg`. |
| ⚡ **`pw-downloader-linux-x64-lite`** | Smallest Download (~15 MB) | Standalone binary that reuses system `PATH` binaries or auto-downloads any missing ones into `binaries/` on first launch. |

```bash
# If using the portable bundle:
tar -xzf pw-downloader-linux-x64-portable.tar.gz
cd pw-downloader-linux-x64
./pw-downloader
```

*(If using Lite: `chmod +x pw-downloader-linux-x64-lite && ./pw-downloader-linux-x64-lite`.)*

> **Optional Desktop Utilities:** For the popup's **Browse** and **Open** folder buttons on Linux, make sure `zenity` (GTK/GNOME/Xfce) or `kdialog` (KDE) and `xdg-utils` are installed (most desktop distros include these by default; on Debian/Ubuntu/Kali: `sudo apt install zenity xdg-utils`).

---

### Step 3 — Download Your Lectures

1. Open any lecture you have authorized access to on `pw.live` (standard or Vidyapeeth) and let it play for **1–2 seconds** until the extension badge turns **`RDY`**.
2. Click the **Lecture Offline Archiver** icon in your browser toolbar:
   * Edit the **Lecture Title** if desired.
   * Select your preferred **Quality** (`Best`, `1080p`, `720p`, `480p`, or `360p`).
   * Click **Browse** to pick your **Download Folder** *(remembered automatically for next time)*.
3. Click **Download Lecture (MP4)** — the download starts immediately with live progress in both the popup and console.
4. **Want to queue multiple lectures?** Open the next lecture tab and click **Download Lecture (MP4)** again. Keep your browser open while queued lectures finish.

---

## 🛠️ Guide 2: For Developers (Run From Source & Build)

Prefer running directly from Python source or compiling your own executable?

### Prerequisites

* **Windows 10 / 11**, **macOS** (Apple Silicon or Intel), or **Linux** (Ubuntu / Debian / Kali / Arch / Fedora)
* **Python 3.10+** added to `PATH`
* **Git**
* *(Linux only, optional)* `python3-venv`, `zenity` (or `kdialog`), and `xdg-utils`

### 1. Clone & Run From Source

#### 🪟 Windows (CMD / PowerShell)

```cmd
git clone https://github.com/KawaiiHeroX/PW-Downloader.git
cd PW-Downloader
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

#### 🍎 macOS / 🐧 Linux

```bash
git clone https://github.com/KawaiiHeroX/PW-Downloader.git
cd PW-Downloader
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 run.py
```

On first launch, the app automatically downloads any missing core helper binaries (`N_m3u8DL-RE`, `mp4decrypt`, and `ffmpeg`) from their official releases into `binaries/`. On macOS and Linux, any helper already installed on your system `PATH` (or Homebrew `/opt/homebrew/bin` & `/usr/local/bin` on macOS, e.g. `brew install ffmpeg bento4`) is reused automatically. On your first Vidyapeeth/YouTube lecture, `yt-dlp` and `QuickJS-NG` are downloaded lazily into `binaries/`.

### 2. Build Your Own Executable

#### 🪟 Windows (`pw-downloader.exe`)

Run the included build script (it automatically creates `.venv` if missing, installs PyInstaller, and embeds `assets\app.ico`):

```cmd
scripts\build_exe.bat
```

* **Output:** `dist\pw-downloader.exe`

#### 🍎 macOS (`pw-downloader`)

```bash
chmod +x scripts/build_macos.sh
./scripts/build_macos.sh
```

* **Output:** `dist/pw-downloader`

#### 🐧 Linux (`pw-downloader`)

```bash
chmod +x scripts/build_linux.sh
./scripts/build_linux.sh
```

* **Output:** `dist/pw-downloader`

### 3. Pack the Browser Extensions

```bash
python scripts/pack_extensions.py
```

*(Use `python3` on Linux if `python` is not aliased.)*

* **Chrome / Edge / Brave:** `releases/pw-extension-chrome.zip`
* **Firefox (unsigned):** `releases/pw-extension-firefox-unsigned.zip`

---

## 📂 Project Structure

```text
pw-downloader/
├── app/                     # Cross-platform Python companion app (Windows, macOS & Linux)
├── assets/                  # Application icons & resources
├── extension/               # Shared Chrome/Edge & Firefox browser extension
├── scripts/                 # Build scripts (build_exe.bat, build_macos.sh, build_linux.sh, pack_extensions.py)
├── .github/workflows/       # Automated Windows + macOS + Linux GitHub Actions release pipeline
├── PRIVACY.md               # Local-only zero-telemetry privacy policy
├── requirements.txt
├── run.py
└── LICENSE
```

---

## ❓ Troubleshooting & FAQ

<details> <summary><strong>🔴 Popup says "App Offline"</strong></summary>

Make sure `pw-downloader.exe` (Windows), `./pw-downloader` (macOS / Linux), or `python3 run.py` is currently running and shows the ready status in the console. If the app fails to start, close any duplicate `pw-downloader` process and relaunch it. </details>

<details> <summary><strong>🟡 Badge does not turn "RDY"</strong></summary>

Make sure the video player on `pw.live` has started playing for at least 1–2 seconds. If it still doesn't activate, click **Reset** in the popup and reload the lecture tab once. </details>

<details> <summary><strong>🔄 Why does a muted tab briefly open and close while downloading?</strong></summary>

This is normal behavior. For queued or slower standard lectures, the extension occasionally opens the lecture in a muted background tab for a few seconds to keep your session active, then closes it automatically. </details>

<details> <summary><strong>📁 The extension popup closes when I click "Browse"</strong></summary>

This is normal browser behavior whenever a native OS folder dialog takes focus. Simply pick your folder and click **OK** — your new path is saved automatically and will appear the next time you open the popup. On Linux, if no dialog opens, install `zenity` (`sudo apt install zenity`) or type the folder path directly. </details>

---

## 🔒 Privacy & Security

* **Zero Telemetry:** No analytics, tracking, accounts, or external servers.
* **Localhost Only:** The companion app runs strictly locally on your PC and rejects requests from unauthorized origins.
* **No Credentials Stored:** The extension never touches your password, phone number, OTP, or login cookies.

Read the full [Privacy Policy](PRIVACY.md).

---

## 📄 License & Credits

Released under the [MIT License](LICENSE).

Third-party helper tools are fetched directly from their official releases and remain subject to their own licenses:

* [N_m3u8DL-RE](https://github.com/nilaoda/N_m3u8DL-RE)
* [Bento4 (`mp4decrypt`)](https://www.bento4.com/)
* [FFmpeg](https://ffmpeg.org/)
* [yt-dlp](https://github.com/yt-dlp/yt-dlp)
* [QuickJS-NG](https://github.com/quickjs-ng/quickjs)