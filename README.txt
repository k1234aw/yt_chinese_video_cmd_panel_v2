YOUTUBE -> CHINESE VIDEO MAKER | CMD PANEL V2
================================================

START THE PANEL
---------------
Windows: run INSTALL.bat for first-time setup, then double-click START.bat.

Linux: install Python 3.10+ with venv and pip, FFmpeg, and the
Noto Sans SC SemiBold subtitle font. In a terminal in this project folder, run:

  bash INSTALL.sh
  bash START.sh

Setup creates .venv-linux. You can also run bash START.sh first and accept
its setup prompt. For subsequent launches, run bash START.sh.
Select [3] SYSTEM CHECK to verify Python packages, FFmpeg, and FFprobe.
Opening folders or videos from the menu on Linux uses xdg-open.

HOW TO USE
----------
1. Start the panel using the instructions above.
2. Choose [1] NEW VIDEO.
3. Paste the YouTube link.
4. The program downloads:
   - video
   - English thumbnail
   - English title
   - English description
   - English subtitle
5. It fixes stacked/overlapping YouTube subtitle timing and merges fragments.
6. Open the translation folder from the panel.
7. Translate manually into Simplified Chinese.
8. Use panel options to add:
   - Chinese thumbnail
   - Chinese SRT
   - Chinese title
   - Chinese description
9. Make a 15-second subtitle preview.
10. Adjust subtitle vertical position/font size/background if needed.
11. Render FINAL subtitled MP4.

NO USABLE ENGLISH SUBTITLE
-------------------------
Local faster-whisper is used automatically when English subtitles are missing,
empty, or cannot be downloaded (including YouTube HTTP 429 errors).
Video download runs separately so subtitle errors can fall back to Whisper.
One English track is requested, preferring manual subtitles or original captions.
It is free to run locally and has no per-minute API fee.

UPDATE YT-DLP
-------------
Restart the panel if it is already open, then choose [5] UPDATE YT-DLP.
Choose [1] for the latest stable release, or [2] for nightly if stable still fails.
The update uses the panel's Python environment and includes curl-cffi browser
impersonation support. SYSTEM CHECK also shows the installed yt-dlp version.
After updating, choose [1] NEW VIDEO and paste the same link to retry.
HTTP 429 means YouTube is limiting requests; updating may not resolve it.

SUBTITLE STYLE
--------------
Based on your DaVinci Resolve screenshot:
- Noto Sans SC SemiBold
- white
- 48 @ 1080p
- bottom-center
- vertical margin 110
- black translucent background box ~25%
- subtle black shadow
- no white stroke

The red in your example is the VIDEO background, not subtitle color.

Position:
- lower number = lower subtitle
- higher number = higher subtitle

FFMPEG
------
Install FFmpeg and FFprobe on PATH, or put both binaries in tools/ffmpeg/bin.
Use ffmpeg.exe and ffprobe.exe on Windows, or ffmpeg and ffprobe on Linux.

FINAL VIDEO
-----------
jobs\VIDEO_ID\output\final_subtitled.mp4
