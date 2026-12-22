<div align="center">

<img src="extension/icons/icon128.png" alt="PW Lecture Downloader Logo" width="96" height="96" />

# 🎓 PW Lecture Downloader

**Personal Offline Lecture Archiver for Students with Unreliable Internet**

[![Latest Release](https://img.shields.io/github/v/release/KawaiiHeroX/pw-downloader?style=for-the-badge&logo=github&color=2563eb)](https://github.com/KawaiiHeroX/pw-downloader/releases/latest) [![Platform: Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#-guide-1-for-users-pre-built-exe--1-click-install) [![Firefox Add-on](https://img.shields.io/badge/Firefox-Signed%20.XPI-FF7139?style=for-the-badge&logo=firefox-browser&logoColor=white)](#-for-firefox-1-click-signed-add-on) [![Chrome / Edge](https://img.shields.io/badge/Chrome%20%2F%20Edge-MV3%20Extension-4285F4?style=for-the-badge&logo=googlechrome&logoColor=white)](#-for-chrome--edge--brave-unpacked) [![License: MIT](https://img.shields.io/badge/License-MIT-16a34a?style=for-the-badge)](LICENSE)

[⚠️ Disclaimer](#%EF%B8%8F-important-disclaimer) • [✨ Features](#-features) • [🚀 User Guide](#-guide-1-for-users-pre-built-exe--1-click-install) • [🛠️ Build Yourself](#%EF%B8%8F-guide-2-for-developers-run-from-source--build-exe) • [❓ FAQ](#-troubleshooting--faq) • [🔒 Privacy](PRIVACY.md)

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
| 🖱️ **Instant Lecture Detection** | Automatically detects playable lectures on `pw.live` as soon as playback begins — no manual URL copying or page reloads required. |
| 🎞️ **Clean MP4 Output** | Pick **Best**, **1080p**, **720p**, **480p**, or **360p** and save clean, phone-ready `.mp4` files with zero leftover temporary files. |
| 📋 **1-at-a-Time Queue** | Queue multiple lectures in a row. Downloads run sequentially so your bandwidth isn't split across simultaneous streams. |
| 🔄 **Automatic Session Refresh** | Keeps queued and long-running downloads active on slow connections without needing manual intervention. |
| 💾 **Remembers Your Settings** | Native Windows folder picker with persistent memory for both your download directory and preferred quality across restarts. |
| 📊 **Live Progress Everywhere** | Real-time percentage, download speed (`MB/s`), and status updates displayed in both the extension popup and companion app. |
| 🔒 **100% Local & Open Source** | Runs strictly on your local machine with zero analytics or tracking, plus transparent GitHub Actions builds with `SHA256SUMS.txt`. |

---

## 🚀 Guide 1: For Users (Pre-Built `.exe` & 1-Click Install)

No Python or coding knowledge needed. Head to the **[Latest Release Page](https://github.com/KawaiiHeroX/pw-downloader/releases/latest)** and follow these 3 quick steps.

### Step 1 — Install the Browser Extension

#### 🦊 For Firefox (1-Click Signed Add-on)

![Firefox](https://img.shields.io/badge/Firefox-Mozilla%20AMO%20Signed-FF7139?style=flat-square&logo=firefox-browser&logoColor=white)

1. Go to **[Releases](https://github.com/KawaiiHeroX/pw-downloader/releases/latest)** and download **`pw-extension-firefox.xpi`**.
2. **Drag and drop** the `.xpi` file directly onto any open Firefox window.
   * *(Alternative: Open `about:addons` → click the ⚙️ gear icon → **Install Add-on From File...** → select `pw-extension-firefox.xpi`.)*
3. Click **Add** when prompted. The extension is officially signed via Mozilla AMO and stays installed permanently.

#### 🌐 For Chrome / Edge / Brave (Unpacked)

![Chrome](https://img.shields.io/badge/Chrome-Load%20Unpacked-4285F4?style=flat-square&logo=googlechrome&logoColor=white) ![Edge](https://img.shields.io/badge/Edge-Load%20Unpacked-0078D7?style=flat-square&logo=microsoftedge&logoColor=white) ![Brave](https://img.shields.io/badge/Brave-Load%20Unpacked-FB542B?style=flat-square&logo=brave&logoColor=white)

1. Go to **[Releases](https://github.com/KawaiiHeroX/pw-downloader/releases/latest)** and download **`pw-extension-chrome.zip`**.
2. Extract the `.zip` to a permanent folder on your PC *(do not delete this folder later)*.
3. Open `chrome://extensions` (or `edge://extensions` / `brave://extensions`).
4. Toggle **Developer mode** ON in the top-right corner.
5. Click **Load unpacked** and select the extracted folder, then pin **Lecture Offline Archiver** to your toolbar.

---

### Step 2 — Download & Run `pw-downloader.exe`

From the same **[Releases Page](https://github.com/KawaiiHeroX/pw-downloader/releases/latest)**, download **one** of the following:

| Download Option | Best For | What's Inside |
| :--- | :--- | :--- |
| 📦 **`pw-downloader-portable.zip`** *(Recommended)* | Beginners / Instant Start | `pw-downloader.exe` + pre-bundled `N_m3u8DL-RE`, `mp4decrypt`, and `ffmpeg`. Just unzip and double-click. |
| ⚡ **`pw-downloader-lite.exe`** | Smallest Download (\~15 MB) | Standalone `.exe` that automatically downloads the 3 helper binaries into `binaries/` on first launch. |

1. Double-click **`pw-downloader.exe`**.
2. Keep the console window open — once you see **`Listening to the Extension`**, you are ready to download.

> **Windows SmartScreen Notice:** Because this is an unsigned open-source `.exe`, Windows may show *"Windows protected your PC"* on first launch. Click **More info → Run anyway**. Every release binary is compiled directly from this public repository via GitHub Actions and includes `SHA256SUMS.txt` for verification.

---

### Step 3 — Download Your Lectures

1. Open any lecture you have authorized access to on `pw.live` and let it play for **1–2 seconds** until the extension badge turns **`RDY`**.
2. Click the **Lecture Offline Archiver** icon in your browser toolbar:
   * Edit the **Lecture Title** if desired.
   * Select your preferred **Quality** (`Best`, `1080p`, `720p`, `480p`, or `360p`).
   * Click **Browse** to pick your **Download Folder** *(remembered automatically for next time)*.
3. Click **Download Lecture (MP4)** — the download starts immediately with live progress in both the popup and console.
4. **Want to queue multiple lectures?** Open the next lecture tab and click **Download Lecture (MP4)** again. Keep your browser open while queued lectures finish.

---

## 🛠️ Guide 2: For Developers (Run From Source & Build `.exe`)

Prefer running directly from Python source or compiling your own executable?

### Prerequisites

* **Windows 10 / 11**
* **Python 3.10+** added to `PATH`
* **Git**

### 1. Clone & Run From Source

```cmd
git clone https://github.com/KawaiiHeroX/pw-downloader.git
cd pw-downloader
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

On first launch, the app automatically downloads the required helper binaries (`N_m3u8DL-RE`, `mp4decrypt`, and `ffmpeg`) from their official releases into `binaries/`.

### 2. Build Your Own `pw-downloader.exe`

Run the included build script (it automatically creates `.venv` if missing, installs PyInstaller, and embeds `assets\app.ico`):

```cmd
scripts\build_exe.bat
```

* **Output:** `dist\pw-downloader.exe`

### 3. Pack the Browser Extensions

```cmd
python scripts\pack_extensions.py
```

* **Chrome / Edge / Brave:** `releases\pw-extension-chrome.zip`
* **Firefox (unsigned):** `releases\pw-extension-firefox-unsigned.zip`

---

## 📂 Project Structure

```text
pw-downloader/
├── app/                     # Local Python companion app
├── assets/                  # Application icons & resources
├── extension/               # Shared Chrome/Edge & Firefox browser extension
├── scripts/                 # Local build & extension packaging scripts
├── .github/workflows/       # Automated GitHub Actions release pipeline
├── PRIVACY.md               # Local-only zero-telemetry privacy policy
├── requirements.txt
├── run.py
└── LICENSE
```

---

## ❓ Troubleshooting & FAQ

<details> <summary><strong>🔴 Popup says "App Offline"</strong></summary>

Make sure `pw-downloader.exe` (or `python run.py`) is currently running and shows the ready status in the console. If the app fails to start, close any duplicate `pw-downloader.exe` process in Task Manager and relaunch it. </details>

<details> <summary><strong>🟡 Badge does not turn "RDY"</strong></summary>

Make sure the video player on `pw.live` has started playing for at least 1–2 seconds. If it still doesn't activate, click **Reset** in the popup and reload the lecture tab once. </details>

<details> <summary><strong>🔄 Why does a muted tab briefly open and close while downloading?</strong></summary>

This is normal behavior. For queued or slower downloads, the extension occasionally opens the lecture in a muted background tab for a few seconds to keep your session active, then closes it automatically. </details>

<details> <summary><strong>📁 The extension popup closes when I click "Browse"</strong></summary>

This is normal browser behavior whenever a native Windows folder dialog takes focus. Simply pick your folder and click **OK** — your new path is saved automatically and will appear the next time you open the popup. </details>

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