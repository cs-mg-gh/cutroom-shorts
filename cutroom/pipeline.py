"""Single-worker business logic for ingestion, transcription and rendering."""
import logging

from .media import extract_audio, import_youtube, inspect_media
from .rendering import framing, render_export, render_preview
from .selection import rank_candidates, select
from .storage import persist

LOG = logging.getLogger(__name__)


def finish(root, project, lock):
    # A DELETE or edit cannot see done=True before final persistence finishes.
    with lock:
        project["done"] = True
        try:
            persist(root, project)
        except OSError:
            project.update(stage="Save failed", error="Could not save project metadata. Check disk space.")
            LOG.exception("Could not persist final project state")


def rerender(root, project, clip, lock):
    try:
        with lock:
            project["stage"] = f"Exporting clip {clip['n']}"
        exported = render_export(root / project["id"], project, clip, clip["edit"])
        with lock:
            project["exports"].insert(0, exported)
            project["stage"] = "Ready"
    except Exception as exc:
        with lock:
            project.update(error=str(exc), stage="Export failed")
        LOG.exception("Export failed")
    finally:
        finish(root, project, lock)


def transcribe(model, audio, duration, report_stage):
    segments, _ = model.transcribe(audio, word_timestamps=True, vad_filter=True)
    words, probabilities = [], {}
    for segment in segments:
        for word in segment.words or []:
            probabilities[word.start] = float(word.probability)
            if word.word.strip():
                words.append((word.start, word.end, word.word.strip()))
        report_stage(f"Transcribing • {min(100, int(100 * segment.end / duration))}%")
    if not words:
        raise ValueError("No speech detected. Try a recording with clear dialogue.")
    return words, probabilities


def process_project(root, project, source, link, length, count, mode, color, width,
                    get_model, lock):
    key = project["id"]
    folder = root / key

    def report_stage(stage):
        with lock:
            project["stage"] = stage

    try:
        if link:
            report_stage("Importing from YouTube")
            source = import_youtube(folder, link, report_stage)
        report_stage("Checking video and audio")
        duration, source_width, source_height = inspect_media(folder, source)
        height = width * 16 // 9
        ratio = (min if mode == "fit" else max)(width / source_width, height / source_height)
        with lock:
            project["quality"] = (
                f"{source_width} × {source_height} → {width} × {height}"
                + (" · Upscaled" if ratio > 1.001 else "")
            )
        report_stage("Loading Whisper • first run downloads the model")
        model = get_model()
        report_stage("Transcribing speech")
        audio = extract_audio(folder, source)
        words, probabilities = transcribe(model, audio, duration, report_stage)
        candidates = select(words, length, count, duration)
        ranked = rank_candidates(candidates, probabilities)
        with lock:
            project.update(src=source, duration=duration)

        for number, (score, start, end, part, confidence) in enumerate(ranked, 1):
            report_stage(f"Preparing preview {number} of {len(ranked)}")
            video_filter = framing(folder, source, start, end, mode, width)
            preview_name = render_preview(folder, source, start, end, video_filter, width, number)
            clip_duration = round(float(end - start), 3)
            timed_words = [
                [round(max(0, float(word_start - start)), 3),
                 round(min(clip_duration, float(word_end - start)), 3), text]
                for word_start, word_end, text in part
                if word_end > word_start and word_start < end and word_end > start
            ]
            edit = dict(a=0, b=clip_duration, words=timed_words, style=project["style"], color=color)
            clip = dict(
                n=number, start=float(start), duration=clip_duration, score=score,
                confidence=round(confidence * 100), preview=f"/media/{key}/{preview_name}",
                filter=video_filter, edit=edit, original=edit,
            )
            with lock:
                project["clips"].append(clip)
                project["stage"] = f"Rendering clip {number} of {len(ranked)}"
                persist(root, project)
            exported = render_export(folder, project, clip, edit)
            with lock:
                project["exports"].insert(0, exported)
        report_stage("Ready")
    except Exception as exc:
        LOG.exception("Processing failed")
        with lock:
            project.update(error=str(exc) or "Processing failed. Check the terminal.",
                           stage="Processing failed")
    finally:
        finish(root, project, lock)
