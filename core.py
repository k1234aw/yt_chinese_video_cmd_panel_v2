from pathlib import Path
import json, re, shutil, subprocess, sys

from tool_paths import resolve_exe, ffmpeg_location
from subtitle_tools import read_srt, clean_and_merge, write_srt, count_overlaps, clamp_overlaps
from ass_tools import make_ass_from_srt
from transcribe import transcribe_to_srt

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
JOBS_DIR = ROOT / "jobs"

def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

def save_config(cfg):
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

def run(cmd, cwd=None, capture=False):
    print("\n> " + " ".join(f'"{x}"' if " " in str(x) else str(x) for x in cmd))
    return subprocess.run([str(x) for x in cmd], cwd=str(cwd) if cwd else None,
                          check=True, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE if capture else None,
                          encoding="utf-8", errors="replace")

def yt_dlp_json(url):
    cp = run([sys.executable, "-m", "yt_dlp", "--dump-single-json", "--skip-download", "--no-playlist", url], capture=True)
    return json.loads(cp.stdout)

def yt_dlp_version():
    # Query a new process so the version stays correct after an in-panel update.
    cp = run([sys.executable, "-m", "yt_dlp", "--version"], capture=True)
    return cp.stdout.strip()

def update_yt_dlp(nightly=False):
    cmd = [sys.executable, "-m", "pip", "install", "--upgrade"]
    if nightly:
        cmd.append("--pre")
    else:
        # Allow switching back to stable even when an installed nightly is newer.
        cmd.append("--force-reinstall")
    run(cmd + ["yt-dlp[default,curl-cffi]"])
    return yt_dlp_version()

def english_subtitle_language(meta):
    # Download one track, preferring manual subtitles, then original captions.
    for key in ("subtitles", "automatic_captions"):
        tracks = meta.get(key) or {}
        english = [lang for lang, formats in tracks.items()
                   if formats and (lang == "en" or lang.startswith("en-") or lang.startswith("en_"))]
        if english:
            preferred = "en" if key == "subtitles" else "en-orig"
            return min(english, key=lambda lang: (lang != preferred, lang != "en", lang))
    return None

def download_english_subtitle(url, meta, source, ffdir=None):
    language = english_subtitle_language(meta)
    if not language:
        return None
    cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--skip-download",
           "--write-subs", "--write-auto-subs", "--sub-langs", re.escape(language),
           "--sub-format", "srt/best", "--convert-subs", "srt", "--force-overwrites",
           "-o", str(source/"video.%(ext)s")]
    if ffdir:
        cmd += ["--ffmpeg-location", ffdir]
    try:
        run(cmd + [url])
    except subprocess.CalledProcessError:
        # Do not use a partial/stale SRT left behind by a failed request.
        print("\nYouTube subtitle download failed. Using local Whisper instead.")
        print("For HTTP 429, YouTube is limiting subtitle requests; updating may not resolve it.")
        print("You can update yt-dlp using main menu option [5].")
        return None
    subtitle = source/f"video.{language}.srt"
    if subtitle.exists() and read_srt(subtitle):
        return subtitle
    print("\nYouTube did not provide a usable English SRT. Using local Whisper instead.")
    return None

def find_video(source):
    allowed = {".mp4",".mkv",".webm",".mov"}
    items = [p for p in Path(source).glob("video.*") if p.suffix.lower() in allowed]
    if not items:
        raise FileNotFoundError("Downloaded video file was not found.")
    items.sort(key=lambda p: (p.suffix.lower() != ".mp4", -p.stat().st_size))
    return items[0]

def find_english_srt(source):
    items = [p for p in Path(source).glob("video*.srt")]
    if not items:
        return None
    scored = []
    for p in items:
        n = p.name.lower()
        score = 50
        if ".en.srt" in n: score = 0
        elif ".en-" in n or ".en_" in n or ".en." in n: score = 5
        elif "english" in n: score = 10
        scored.append((score, len(n), p))
    scored.sort()
    return scored[0][2]

def ffprobe_resolution(video):
    ffprobe = resolve_exe("ffprobe")
    if not ffprobe:
        raise RuntimeError("FFprobe not found. Install it on PATH or see SYSTEM CHECK for setup.")
    cp = run([ffprobe, "-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","json",str(video)], capture=True)
    data = json.loads(cp.stdout)
    s = data["streams"][0]
    return int(s["width"]), int(s["height"])

def create_job(url):
    cfg = load_config()
    meta = yt_dlp_json(url)
    video_id = str(meta.get("id") or "unknown")
    job = JOBS_DIR / video_id
    source, translate, output = job/"source", job/"translate", job/"output"
    for d in (source, translate, output): d.mkdir(parents=True, exist_ok=True)

    max_height = int(cfg["video"]["max_height"])
    cmd = [
        sys.executable, "-m","yt_dlp","--no-playlist",
        "--write-thumbnail","--convert-thumbnails","jpg",
        "--write-info-json","--write-description",
        "--no-write-subs","--no-write-auto-subs",
        "--merge-output-format","mp4",
        "-f", f"bv*[height<={max_height}]+ba/b[height<={max_height}]",
        "-o", str(source/"video.%(ext)s")
    ]
    ffdir = ffmpeg_location()
    if ffdir:
        cmd += ["--ffmpeg-location", ffdir]
    cmd.append(url)
    run(cmd)

    video = find_video(source)
    title, desc = str(meta.get("title") or ""), str(meta.get("description") or "")
    (translate/"title_en.txt").write_text(title, encoding="utf-8-sig")
    (translate/"description_en.txt").write_text(desc, encoding="utf-8-sig")
    thumbs = sorted(source.glob("video*.jpg"))
    if thumbs:
        shutil.copy2(thumbs[0], translate/"thumbnail_en.jpg")

    youtube_srt = download_english_subtitle(url, meta, source, ffdir)
    if youtube_srt:
        subtitle_source = "YouTube English subtitle"
        raw_srt = translate/"subtitle_en_raw.srt"
        shutil.copy2(youtube_srt, raw_srt)
    else:
        subtitle_source = "Local Whisper transcription"
        raw_srt = translate/"subtitle_en_raw.srt"
        tcfg = cfg["transcription"]
        transcribe_to_srt(video, raw_srt, tcfg.get("model","small.en"), tcfg.get("compute_type","int8"))

    ccfg = cfg["cleaner"]
    raw = read_srt(raw_srt)
    cleaned = clean_and_merge(raw, ccfg["max_chars"], ccfg["max_duration"], ccfg["hard_gap"], ccfg["wrap_width"])
    write_srt(cleaned, translate/"subtitle_en.srt")

    info = {
        "youtube_url": url, "video_id": video_id, "title_en": title,
        "subtitle_source": subtitle_source,
        "raw_cues": len(raw), "raw_overlaps": count_overlaps(raw),
        "clean_cues": len(cleaned), "clean_overlaps": count_overlaps(cleaned)
    }
    (job/"job.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return job

def job_info(job):
    p = Path(job)/"job.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

def list_jobs():
    JOBS_DIR.mkdir(exist_ok=True)
    jobs = [p for p in JOBS_DIR.iterdir() if p.is_dir()]
    jobs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return jobs

def find_translation_subtitles(job):
    """
    Detect translated SRT files inside the job's translate folder.

    Excluded source files:
      - subtitle_en.srt
      - subtitle_en_raw.srt

    Any other non-empty .srt file is treated as a translated subtitle candidate.
    """
    translate = Path(job) / "translate"
    translate.mkdir(parents=True, exist_ok=True)

    excluded = {"subtitle_en.srt", "subtitle_en_raw.srt"}
    candidates = []

    for p in translate.glob("*.srt"):
        if p.name.lower() in excluded:
            continue
        if not p.is_file() or p.stat().st_size <= 3:
            continue
        candidates.append(p)

    candidates.sort(key=lambda p: p.name.lower())
    return candidates


def validate_translation_subtitle(path):
    """
    Validate the selected translated SRT and remove accidental overlap in-place.
    Returns: (cue_count, overlap_count_before_fix)
    """
    path = Path(path)
    cues = read_srt(path)

    if not cues:
        raise RuntimeError(f"No valid SRT cues found in: {path.name}")

    before = count_overlaps(cues)
    fixed = clamp_overlaps(cues)
    write_srt(fixed, path)

    return len(fixed), before



def make_ass(job, subtitle_path):
    cfg = load_config()
    job = Path(job)
    video = find_video(job/"source")
    subtitle = Path(subtitle_path)

    if not subtitle.exists() or subtitle.stat().st_size <= 3:
        raise RuntimeError("Translated subtitle is missing.")

    validate_translation_subtitle(subtitle)

    width, height = ffprobe_resolution(video)
    ass = job/"output"/"subtitle_zh.ass"
    s = cfg["subtitle"]

    make_ass_from_srt(
        subtitle,
        ass,
        width,
        height,
        s.get("font", "Noto Sans SC SemiBold"),
        s.get("font_size", 52),
        s.get("margin_v", 110),
        s.get("box_opacity", 0.50),
        s.get("box_padding_x", 4),
        s.get("box_padding_y", 5),
        s.get("box_corner_radius", 14),
        s.get("box_width_scale", 0.85),
        s.get("shadow", 2),
    )
    return ass

def render_preview(job, subtitle_path, duration=15):
    ffmpeg = resolve_exe("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    job = Path(job)
    video = find_video(job/"source")
    subtitle = Path(subtitle_path)

    cues = read_srt(subtitle)
    if not cues:
        raise RuntimeError("Translated subtitle has no valid cues.")

    ass = make_ass(job, subtitle)
    start = max(0.0, cues[0].start - 1.5)
    out = job/"output"/"subtitle_preview.mp4"

    run([
        ffmpeg, "-y",
        "-ss", f"{start:.3f}",
        "-i", video.relative_to(job).as_posix(),
        "-t", str(duration),
        "-vf", f"subtitles={ass.relative_to(job).as_posix()}:fontsdir=tools/fonts",
        "-c:v", "libx264",
        "-crf", "20",
        "-preset", "veryfast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "160k",
        "-movflags", "+faststart",
        out.relative_to(job).as_posix()
    ], cwd=job)

    return out

def render_final(job, subtitle_path):
    ffmpeg = resolve_exe("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found.")

    job = Path(job)
    video = find_video(job/"source")
    ass = make_ass(job, subtitle_path)
    out = job/"output"/"final_subtitled.mp4"
    cfg = load_config()

    run([
        ffmpeg, "-y",
        "-i", video.relative_to(job).as_posix(),
        "-vf", f"subtitles={ass.relative_to(job).as_posix()}:fontsdir=tools/fonts",
        "-c:v", "libx264",
        "-crf", str(cfg["video"]["crf"]),
        "-preset", str(cfg["video"]["preset"]),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        out.relative_to(job).as_posix()
    ], cwd=job)

    return out
