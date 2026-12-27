"""Face-based framing, lightweight previews and captioned H.264 exports."""
import time
import uuid

import cv2

from .captions import write_ass
from .media import run


def face_center_expression(folder, source, start, end):
    detector = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    capture = cv2.VideoCapture(str(folder / source))
    points = []
    center = .5
    try:
        capture.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
        fps = capture.get(cv2.CAP_PROP_FPS) or 30
        step = max(1, round(fps * .75))
        for frame_index in range(int((end - start) * fps)):
            if not capture.grab():
                break
            if frame_index % step:
                continue
            readable, frame = capture.retrieve()
            if not readable:
                break
            height, width = frame.shape[:2]
            scaled = cv2.resize(frame, (480, max(1, int(480 * height / width))))
            gray = cv2.cvtColor(scaled, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(gray, 1.15, 5, minSize=(24, 24))
            if len(faces):
                x, _, face_width, _ = max(faces, key=lambda face: face[2])
                target = (x + face_width / 2) / 480
                if abs(target - center) > .04:
                    center = (target if not points or abs(target - center) > .28
                              else .6 * target + .4 * center)
            points.append((frame_index / fps, center))
    finally:
        capture.release()

    if not points:
        return "0.5"
    expression = str(points[0][1])
    for (start_time, old_x), (end_time, new_x) in zip(points, points[1:]):
        if old_x != new_x:
            expression += (
                f"+({new_x-old_x:.5f})*clip((t-{start_time:.3f})/"
                f"{end_time-start_time:.3f},0,1)"
            )
    return expression


def framing(folder, source, start, end, mode, width):
    height = width * 16 // 9
    if mode == "fit":
        return (
            "split[bg][fg];[bg]scale=270:480:force_original_aspect_ratio=increase,"
            "crop=270:480,boxblur=18,eq=brightness=-0.24,"
            f"scale={width}:{height}[back];[fg]scale={width}:{height}:"
            "flags=lanczos:force_divisible_by=2:force_original_aspect_ratio=decrease"
            "[front];[back][front]overlay=(W-w)/2:(H-h)/2"
        )
    expression = (
        face_center_expression(folder, source, start, end) if mode == "face" else "0.5"
    )
    return (
        "crop=w='trunc(min(iw,ih*9/16)/2)*2':h='trunc(min(ih,iw*16/9)/2)*2':"
        f"x='iw*({expression})-ow/2':y='(ih-oh)/2',scale={width}:{height}:flags=lanczos"
    )


def render_preview(folder, source, start, end, video_filter, width, number):
    height = width * 16 // 9
    preview_filter = video_filter.replace(f"{width}:{height}", "360:640")
    name = f"preview-{number}.mp4"
    run(folder, "ffmpeg", "-loglevel", "error", "-y", "-ss", str(start),
        "-protocol_whitelist", "file", "-i", source, "-t", str(end - start),
        "-vf", preview_filter + ",setsar=1", "-c:v", "libx264", "-threads", "3",
        "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-movflags", "+faststart", name)
    return name


def render_export(folder, project, clip, edit):
    name = "out-" + uuid.uuid4().hex
    start = clip["start"] + edit["a"]
    duration = edit["b"] - edit["a"]
    write_ass(folder / (name + ".ass"), edit)
    video_filter = clip["filter"] + f",setsar=1,subtitles={name}.ass"
    run(folder, "ffmpeg", "-loglevel", "error", "-y", "-ss", str(start),
        "-protocol_whitelist", "file", "-i", project["src"], "-t", str(duration),
        "-vf", video_filter, "-c:v", "libx264", "-threads", "4", "-preset", "veryfast",
        "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", name + ".mp4")
    return {
        "url": f"/media/{project['id']}/{name}.mp4",
        "n": clip["n"], "created": time.time(), "duration": duration, "style": edit["style"],
    }
