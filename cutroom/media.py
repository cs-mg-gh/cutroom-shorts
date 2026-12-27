"""Local subprocess execution, authorized media import and source inspection."""
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import parse_qs, urlsplit

import av
import numpy as np


def run(folder, *command):
    result = subprocess.run(command, cwd=folder, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr[-550:] or "Processing failed")
    return result.stdout


def normalize_youtube_url(link):
    url = urlsplit(link)
    if url.scheme != "https" or url.hostname not in (
        "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"
    ):
        raise ValueError("Enter an HTTPS YouTube video link or upload a file.")
    video_id = (
        url.path.strip("/") if url.hostname == "youtu.be"
        else parse_qs(url.query).get("v", [""])[0]
    )
    if url.path.startswith("/shorts/"):
        video_id = url.path.split("/")[2]
    if not re.fullmatch(r"[\w-]{11}", video_id, re.ASCII):
        raise ValueError("Invalid video ID")
    return "https://www.youtube.com/watch?v=" + video_id


def import_youtube(folder, link, report_stage):
    command = [
        sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist",
        "--no-progress", "--max-filesize", "4G", "--retries", "1",
        "--extractor-retries", "0", "--socket-timeout", "30",
        "-f", "bv*[height<=3840][width<=3840]+ba/b", "--merge-output-format", "mp4",
        "--print", "after_move:filepath", "-o", "input.%(ext)s",
    ]
    # Both attempts verify TLS; neither uses cookies or bypasses access restrictions.
    for options in (["--compat-options", "no-certifi"], []):
        result = subprocess.run(
            [*command, *options, link], cwd=folder, capture_output=True, text=True
        )
        if not result.returncode:
            for line in reversed(result.stdout.splitlines()):
                path = folder / Path(line).name
                if path.stem == "input" and path.is_file() and path.stat().st_size:
                    return path.name
        error = result.stderr.lower()
        if "certificate_verify_failed" in error or "certificate verify failed" in error:
            if options:
                report_stage("Retrying with bundled trusted certificates")
                continue
            raise ValueError("TLS verification failed with both certificate stores. Check your system clock and trusted certificates, or upload the file.")
        messages = (
            (("403",), "HTTP 403: access denied during YouTube import. The network or media host refused the request. Upload a local copy to continue."),
            (("429",), "YouTube rate limit (429). Try later or upload a local copy."),
            (("max-filesize", "larger than"), "Source exceeds the 4 GB import limit."),
            (("sign in", "private video"), "This video requires account access. Use a local copy you have permission to edit."),
            (("javascript runtime",), "Install Deno and restart Cutroom, or choose Upload video."),
        )
        for terms, message in messages:
            if any(term in error for term in terms):
                raise ValueError(message)
        raise ValueError("No completed video was returned. Check the link, update yt-dlp, or upload a local copy.")


def inspect_media(folder, source):
    with av.open(str(folder / source), options={"protocol_whitelist": "file"}) as media:
        video = next(
            (stream for stream in media.streams.video
             if not (stream.disposition & stream.disposition.attached_pic)), None
        )
        if video is None or not media.streams.audio:
            raise ValueError("Choose a video with both picture and speech.")
        duration = float(media.duration or 0) / av.time_base
        if not duration and video.duration:
            duration = float(video.duration * video.time_base)
        if duration <= 0:
            raise ValueError("Cannot determine duration. Try a local MP4.")
        frame = next(media.decode(video=list(media.streams.video).index(video)), None)
        if frame is None:
            raise ValueError("No readable video frames.")
        width, height = frame.width, frame.height
        if frame.rotation % 180:
            width, height = height, width
        return duration, width, height


def extract_audio(folder, source):
    path = folder / "speech.raw"
    try:
        run(folder, "ffmpeg", "-loglevel", "error", "-protocol_whitelist", "file",
            "-i", source, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", path.name)
        return np.fromfile(path, dtype=np.float32)
    finally:
        path.unlink(missing_ok=True)
