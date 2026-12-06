import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import core
import panel


SRT = "1\n00:00:00,000 --> 00:00:02,000\nHello world.\n"
URL = "https://www.youtube.com/watch?v=test_video"


class DownloadFlowTests(unittest.TestCase):
    def run_job(self, subtitle_result):
        # Leave test artifacts in a temporary directory; no recursive cleanup.
        jobs = Path(tempfile.mkdtemp(prefix="video-panel-test-"))
        meta = {"id": "test_video", "title": "Test video", "description": "Description",
                "automatic_captions": {"en": [{}], "en-orig": [{}]}}
        commands = []

        def fake_run(cmd, **kwargs):
            commands.append(cmd)
            source = jobs / "test_video" / "source"
            if "--skip-download" not in cmd:
                (source / "video.mp4").write_bytes(b"test video")
            else:
                subtitle = source / "video.en-orig.srt"
                subtitle.write_text(SRT if subtitle_result == "valid" else "", encoding="utf-8")
                if subtitle_result == "429":
                    # Even a stale, parseable subtitle must not be used on failure.
                    subtitle.write_text(SRT, encoding="utf-8")
                    raise subprocess.CalledProcessError(1, cmd, stderr="HTTP Error 429")
            return subprocess.CompletedProcess(cmd, 0)

        def fake_transcribe(video, out, model, compute_type):
            out.write_text(SRT, encoding="utf-8")

        with patch.object(core, "JOBS_DIR", jobs), \
                patch.object(core, "yt_dlp_json", return_value=meta), \
                patch.object(core, "ffmpeg_location", return_value="C:/ffmpeg/bin"), \
                patch.object(core, "run", side_effect=fake_run), \
                patch.object(core, "transcribe_to_srt", side_effect=fake_transcribe) as whisper, \
                redirect_stdout(io.StringIO()):
            job = core.create_job(URL)
            info = core.job_info(job)
        self.assertEqual(len(commands), 2)
        self.assertIn("--no-write-subs", commands[0])
        self.assertIn("--skip-download", commands[1])
        self.assertEqual(commands[1][commands[1].index("--sub-langs") + 1], "en\\-orig")
        self.assertEqual(info["clean_cues"], 1)
        self.assertTrue((job / "source" / "video.mp4").exists())
        self.assertTrue((job / "translate" / "title_en.txt").exists())
        return info, whisper

    def test_subtitle_429_completes_job_using_whisper(self):
        info, whisper = self.run_job("429")
        self.assertEqual(info["subtitle_source"], "Local Whisper transcription")
        whisper.assert_called_once()

    def test_empty_subtitle_uses_whisper(self):
        info, whisper = self.run_job("empty")
        self.assertEqual(info["subtitle_source"], "Local Whisper transcription")
        whisper.assert_called_once()

    def test_valid_original_subtitle_skips_whisper(self):
        info, whisper = self.run_job("valid")
        self.assertEqual(info["subtitle_source"], "YouTube English subtitle")
        whisper.assert_not_called()

    def test_prefers_manual_english_and_original_auto_captions(self):
        self.assertEqual(core.english_subtitle_language({
            "subtitles": {"en-US": [{}], "en": [{}]},
            "automatic_captions": {"en-orig": [{}]}}), "en")
        self.assertEqual(core.english_subtitle_language({
            "automatic_captions": {"en": [{}], "en-orig": [{}]}}), "en-orig")
        self.assertIsNone(core.english_subtitle_language({"subtitles": {"fr": [{}]}}))

    def test_no_english_track_does_not_request_subtitles(self):
        with patch.object(core, "run") as run:
            self.assertIsNone(core.download_english_subtitle(URL, {}, Path("unused")))
        run.assert_not_called()

    def test_video_failure_is_not_swallowed(self):
        jobs = Path(tempfile.mkdtemp(prefix="video-panel-test-"))
        error = subprocess.CalledProcessError(1, ["yt_dlp"])
        with patch.object(core, "JOBS_DIR", jobs), \
                patch.object(core, "yt_dlp_json", return_value={"id": "test_video"}), \
                patch.object(core, "run", side_effect=error), \
                patch.object(core, "transcribe_to_srt") as whisper:
            with self.assertRaises(subprocess.CalledProcessError):
                core.create_job(URL)
        whisper.assert_not_called()

    def test_updates_use_running_python_and_fresh_version(self):
        for nightly in (False, True):
            with self.subTest(nightly=nightly), patch.object(core, "run") as run:
                run.return_value.stdout = "new-version\n"
                self.assertEqual(core.update_yt_dlp(nightly), "new-version")
                update_cmd = run.call_args_list[0].args[0]
                self.assertEqual(update_cmd[:5], [sys.executable, "-m", "pip", "install", "--upgrade"])
                self.assertEqual("--pre" in update_cmd, nightly)
                self.assertEqual("--force-reinstall" in update_cmd, not nightly)
                self.assertIn("yt-dlp[default,curl-cffi]", update_cmd)
                self.assertEqual(run.call_args_list[1].args[0],
                                 [sys.executable, "-m", "yt_dlp", "--version"])

    def test_update_failure_returns_to_update_menu(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["1", "0"]), \
                patch.object(panel, "clear"), patch.object(panel, "pause"), \
                patch.object(core, "yt_dlp_version", return_value="old-version"), \
                patch.object(core, "update_yt_dlp", side_effect=subprocess.CalledProcessError(1, ["pip"])), \
                redirect_stdout(output):
            panel.update_downloader()
        self.assertIn("UPDATE FAILED", output.getvalue())

    def test_main_menu_dispatches_update_option(self):
        with patch("builtins.input", side_effect=["5", "0"]), \
                patch.object(panel, "clear"), patch.object(panel, "update_downloader") as update, \
                redirect_stdout(io.StringIO()):
            panel.main()
        update.assert_called_once()


if __name__ == "__main__":
    unittest.main()
