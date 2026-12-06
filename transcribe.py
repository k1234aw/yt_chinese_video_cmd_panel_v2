from subtitle_tools import Cue, write_srt

def transcribe_to_srt(media_path, output_srt, model_name="small.en", compute_type="int8"):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("faster-whisper is not installed.") from exc

    print("\nNo usable English subtitle found.")
    print("Using local Whisper transcription. This is free and runs on your PC.\n")
    model = WhisperModel(model_name, device="cpu", compute_type=compute_type)
    segments, _ = model.transcribe(str(media_path), language="en", vad_filter=True, beam_size=5)
    cues = []
    for seg in segments:
        text = seg.text.strip()
        if text:
            cues.append(Cue(float(seg.start), float(seg.end), text))
    write_srt(cues, output_srt)
