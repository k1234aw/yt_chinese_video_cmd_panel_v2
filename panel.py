from pathlib import Path
import os, subprocess, sys, time
import core
from tool_paths import resolve_exe

def clear():
    os.system("cls" if os.name == "nt" else "clear")

def pause(msg="\nPress ENTER to continue..."):
    input(msg)

def clean_drag_path(value):
    value = value.strip()
    if value.startswith("& "): value = value[2:].strip()
    if len(value)>=2 and value[0]==value[-1] and value[0] in "\"'":
        value = value[1:-1]
    return value.strip()

def open_path(path):
    path = str(Path(path).resolve())
    try:
        if os.name == "nt": os.startfile(path)
        elif sys.platform == "darwin": subprocess.Popen(["open", path])
        else: subprocess.Popen(["xdg-open", path])
    except Exception as e:
        print("Could not open automatically:", e)
        print(path)

def open_notepad(path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists(): p.write_text("", encoding="utf-8-sig")
    if os.name == "nt": subprocess.Popen(["notepad.exe", str(p)])
    else: open_path(p)

def ok(flag): return "DONE" if flag else "MISSING"

def print_logo():
    print("="*70)
    print("             YOUTUBE -> CHINESE VIDEO MAKER  |  CMD PANEL")
    print("="*70)

def system_check(show_help=True):
    clear(); print_logo(); print("\nSYSTEM CHECK\n")
    results = []
    try:
        results.append((f"yt-dlp {core.yt_dlp_version()}", True))
    except Exception:
        results.append(("yt-dlp", False))
    try:
        import faster_whisper
        results.append(("faster-whisper", True))
    except Exception:
        results.append(("faster-whisper", False))
    ffmpeg = resolve_exe("ffmpeg")
    ffprobe = resolve_exe("ffprobe")
    results.append(("FFmpeg", bool(ffmpeg)))
    results.append(("FFprobe", bool(ffprobe)))
    for name, good in results:
        print(f" [{'OK' if good else 'MISSING':7}] {name}")
    print("\nExpected subtitle font: Noto Sans SC SemiBold")
    if not ffmpeg or not ffprobe:
        suffix = ".exe" if os.name == "nt" else ""
        print(f"\nPut ffmpeg{suffix} and ffprobe{suffix} in:")
        print(f"  {Path('tools') / 'ffmpeg' / 'bin'}")
        print("or install FFmpeg and FFprobe on PATH.")
    if show_help: pause()

def update_downloader():
    while True:
        clear(); print_logo(); print("\nUPDATE YT-DLP\n")
        try:
            print("Installed version:", core.yt_dlp_version())
        except (subprocess.CalledProcessError, OSError):
            print("Installed version: unavailable")
        print("\n [1] Update to latest stable release")
        print(" [2] Update to nightly release (try if stable still fails)")
        print(" [0] Back")
        print("\nIncludes browser impersonation support (curl-cffi).")
        print("HTTP 429 means YouTube is limiting requests; an update may not resolve it.")
        ans = input("\nChoose: ").strip()
        if ans == "0":
            return
        if ans not in ("1", "2"):
            continue
        try:
            version = core.update_yt_dlp(nightly=ans == "2")
            print("\n[OK] yt-dlp is ready. Installed version:", version)
            print("Return to NEW VIDEO and paste your link again.")
        except (subprocess.CalledProcessError, OSError) as e:
            print("\nUPDATE FAILED\n", e)
            print("Check the error above and your internet connection, then try again.")
        pause()

def choose_job():
    jobs = core.list_jobs()
    if not jobs:
        print("\nNo jobs found."); pause(); return None
    clear(); print_logo(); print("\nSELECT A VIDEO\n")
    for i, job in enumerate(jobs,1):
        info = core.job_info(job)
        name = info.get("title_en") or job.name
        if len(name)>56: name = name[:53]+"..."
        print(f" [{i}] {name}\n     ID: {job.name}")
    print("\n [0] Back")
    while True:
        ans = input("\nChoose: ").strip()
        if ans=="0": return None
        if ans.isdigit() and 1<=int(ans)<=len(jobs): return jobs[int(ans)-1]
        print("Invalid choice.")

def new_video():
    clear(); print_logo()
    print("\nSTEP 1 - NEW YOUTUBE VIDEO\n")
    print("Paste the YouTube link.")
    print("AUTO download: video, thumbnail, title, description, English subtitle.")
    print("AUTO subtitle fix: removes stacked/overlapping timing + merges fragments.")
    print("If English subtitles are missing or cannot be downloaded, local Whisper is used (free).\n")
    url = input("YouTube URL: ").strip()
    if not url: return None
    try:
        job = core.create_job(url)
    except Exception as e:
        print("\nDOWNLOAD FAILED\n", e)
        if isinstance(e, subprocess.CalledProcessError) and e.stderr:
            print(e.stderr)
        print("\nTry main menu [5] UPDATE YT-DLP, then add the video again.")
        pause(); return None
    info = core.job_info(job)
    print("\n"+"="*70+"\nDOWNLOAD FINISHED\n"+"="*70)
    print("Subtitle source :", info.get("subtitle_source","?"))
    print("Raw cues        :", info.get("raw_cues","?"))
    print("Raw overlaps    :", info.get("raw_overlaps","?"))
    print("Clean cues      :", info.get("clean_cues","?"))
    print("Clean overlaps  :", info.get("clean_overlaps","?"))
    print("\nNext: put your translated SRT into the TRANSLATE folder.")
    pause()
    return job

def choose_translation_subtitle(job):
    candidates = core.find_translation_subtitles(job)

    if not candidates:
        clear()
        print_logo()
        print("\nTRANSLATED SUBTITLE NOT FOUND\n")
        print("Put your translated .srt file inside:")
        print(f"  {job / 'translate'}")
        print("\nAny .srt filename is accepted except:")
        print("  subtitle_en.srt")
        print("  subtitle_en_raw.srt")
        print("\nThen return to the panel and try again.")
        pause()
        return None

    if len(candidates) == 1:
        subtitle = candidates[0]
        try:
            _, overlaps = core.validate_translation_subtitle(subtitle)
            if overlaps:
                print(f"\n[FIXED] {overlaps} overlapping subtitle transitions.")
            return subtitle
        except Exception as e:
            print("\nSUBTITLE ERROR")
            print(e)
            pause()
            return None

    clear()
    print_logo()
    print("\nMULTIPLE TRANSLATED SUBTITLES FOUND\n")
    print("Choose which subtitle to use:\n")

    for i, p in enumerate(candidates, 1):
        print(f" [{i}] {p.name}")

    print("\n [0] Cancel")

    while True:
        ans = input("\nChoose: ").strip()

        if ans == "0":
            return None

        if ans.isdigit() and 1 <= int(ans) <= len(candidates):
            subtitle = candidates[int(ans) - 1]
            try:
                _, overlaps = core.validate_translation_subtitle(subtitle)
                if overlaps:
                    print(f"\n[FIXED] {overlaps} overlapping subtitle transitions.")
                return subtitle
            except Exception as e:
                print("\nSUBTITLE ERROR")
                print(e)
                pause()
                return None

        print("Invalid choice.")


def subtitle_settings():
    while True:
        cfg = core.load_config()
        s = cfg["subtitle"]

        clear()
        print_logo()
        print("\nSUBTITLE STYLE SETTINGS\n")
        print("Target: Noto Sans SC SemiBold, white, rounded black box, bottom-center.\n")
        print(f" [1] Font                 : {s.get('font', 'Noto Sans SC SemiBold')}")
        print(f" [2] Font size @1080p     : {s.get('font_size', 52)}")
        print(f" [3] Vertical margin      : {s.get('margin_v', 110)}  (bigger = HIGHER)")
        print(f" [4] Background opacity   : {s.get('box_opacity', 0.50):.2f}")
        print(f" [5] Horizontal padding   : {s.get('box_padding_x', 4)}")
        print(f" [6] Vertical padding     : {s.get('box_padding_y', 5)}")
        print(f" [7] Corner radius        : {s.get('box_corner_radius', 14)}")
        print(f" [8] Box width scale      : {s.get('box_width_scale', 0.85):.2f}")
        print(f" [9] Shadow size          : {s.get('shadow', 2)}")
        print("\n [R] Reset reference defaults")
        print(" [0] Back")

        ans = input("\nChoose: ").strip().lower()
        if ans == "0":
            return

        try:
            if ans == "1":
                v = input("Font name: ").strip()
                if v:
                    s["font"] = v
            elif ans == "2":
                s["font_size"] = max(18, min(120, int(input("Font size (52): "))))
            elif ans == "3":
                s["margin_v"] = max(0, min(500, int(input("Vertical margin (110): "))))
            elif ans == "4":
                s["box_opacity"] = max(0, min(1, float(input("Opacity 0.0-1.0 (0.50): "))))
            elif ans == "5":
                s["box_padding_x"] = max(0, min(40, int(input("Horizontal padding (4): "))))
            elif ans == "6":
                s["box_padding_y"] = max(0, min(40, int(input("Vertical padding (5): "))))
            elif ans == "7":
                s["box_corner_radius"] = max(0, min(60, int(input("Corner radius (14): "))))
            elif ans == "8":
                s["box_width_scale"] = max(0.75, min(1.15, float(input("Box width scale (0.85): "))))
            elif ans == "9":
                s["shadow"] = max(0, min(20, int(input("Shadow (2): "))))
            elif ans == "r":
                cfg["subtitle"] = {
                    "font": "Noto Sans SC SemiBold",
                    "font_size": 52,
                    "margin_v": 110,
                    "box_opacity": 0.50,
                    "box_padding_x": 4,
                    "box_padding_y": 5,
                    "box_corner_radius": 14,
                    "box_width_scale": 0.85,
                    "shadow": 2
                }
                core.save_config(cfg)
                time.sleep(0.7)
                continue
            else:
                continue

            core.save_config(cfg)

        except ValueError:
            print("Invalid number.")
            time.sleep(1)

def preview(job):
    subtitle = choose_translation_subtitle(job)
    if subtitle is None:
        return

    clear()
    print_logo()
    print("\nMAKE 15-SECOND SUBTITLE PREVIEW\n")
    print(f"Using subtitle: {subtitle.name}")

    try:
        out = core.render_preview(job, subtitle, 15)
        print("\n[OK] Preview created:\n", out)
        open_path(out)
    except Exception as e:
        print("\nPREVIEW FAILED\n", e)

    pause()


def render(job):
    subtitle = choose_translation_subtitle(job)
    if subtitle is None:
        return

    clear()
    print_logo()
    print("\nRENDER FINAL VIDEO\n")
    print(f"Using subtitle: {subtitle.name}")
    print("\nFFmpeg is rendering the full video...")

    try:
        out = core.render_final(job, subtitle)
        print("\n" + "="*70)
        print("FINAL VIDEO FINISHED")
        print("="*70)
        print(out)

        if input("\nOpen it now? [Y/N]: ").strip().lower() == "y":
            open_path(out)

    except Exception as e:
        print("\nRENDER FAILED\n", e)

    pause()



def show_job(job):
    while True:
        clear()
        print_logo()

        info = core.job_info(job)
        candidates = core.find_translation_subtitles(job)
        final = job/"output"/"final_subtitled.mp4"

        print("\nCURRENT VIDEO")
        print(" ", info.get("title_en") or job.name)
        print("  Job ID:", job.name)

        print("\nWORKFLOW STATUS")
        print(" STEP 1  English download pack : DONE")

        if len(candidates) == 0:
            subtitle_status = "MISSING"
        elif len(candidates) == 1:
            subtitle_status = f"DONE ({candidates[0].name})"
        else:
            subtitle_status = f"{len(candidates)} FILES - SELECT WHEN NEEDED"

        print(f" STEP 2  Translated subtitle   : {subtitle_status}")
        print(f" STEP 3  Final subtitled video : {ok(final.exists() and final.stat().st_size > 0)}")

        print("\nACTIONS")
        print(" [1] Open translation folder")
        print(" [2] Subtitle style settings")
        print(" [3] Make 15-second subtitle preview")
        print(" [4] Render FINAL subtitled video")
        print(" [5] Open final video")
        print(" [F] Open complete job folder")
        print(" [B] Back")

        ans = input("\nChoose: ").strip().lower()

        if ans == "1":
            open_path(job/"translate")
        elif ans == "2":
            subtitle_settings()
        elif ans == "3":
            preview(job)
        elif ans == "4":
            render(job)
        elif ans == "5":
            if final.exists():
                open_path(final)
            else:
                print("\nNot rendered yet.")
                pause()
        elif ans == "f":
            open_path(job)
        elif ans == "b":
            return



def main():
    while True:
        clear(); print_logo()
        print("\nJust follow the numbered CMD steps.\n")
        print(" [1] NEW VIDEO - paste YouTube link")
        print(" [2] CONTINUE existing video")
        print(" [3] SYSTEM CHECK / setup status")
        print(" [4] Subtitle style settings")
        print(" [5] UPDATE YT-DLP")
        print(" [0] EXIT")
        ans=input("\nChoose: ").strip()
        if ans=="1":
            job=new_video()
            if job: show_job(job)
        elif ans=="2":
            job=choose_job()
            if job: show_job(job)
        elif ans=="3": system_check()
        elif ans=="4": subtitle_settings()
        elif ans=="5": update_downloader()
        elif ans=="0": return

if __name__=="__main__":
    try: main()
    except KeyboardInterrupt: print("\nStopped.")
