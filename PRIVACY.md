# Privacy Policy — Lecture Offline Archiver

**Last updated:** December 2026

Lecture Offline Archiver (`pw-downloader`) is a local, open-source companion tool designed strictly for personal offline archiving of authorized streams you already have access to view in your browser.

## Data Collection
- **Zero telemetry or analytics:** This extension and companion application do not collect, log, sell, or transmit any personal data, browsing history, credentials, or usage metrics to any developer or third-party server.
- **No external accounts:** The tool never asks for your login credentials, phone number, OTP, or account tokens.

## Local-Only Communication
- The browser extension communicates exclusively with your own local companion application running on `http://127.0.0.1:45678` (loopback interface only — unreachable from external networks).
- Stream metadata detected on active `pw.live` tabs is kept only in browser local storage (`storage.local`) for the lifetime of the tab and cleared automatically when you navigate away or close the tab.
- Your preferred video quality and chosen download folder are stored locally on your machine (`storage.local` and `config.json`) solely to remember your settings between sessions.

## Contact
Questions or privacy concerns can be opened on the [GitHub Issues page](https://github.com/KawaiiHeroX/pw-downloader/issues).