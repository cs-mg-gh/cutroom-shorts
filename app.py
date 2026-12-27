"""Cutroom local Flask entry point: HTTP controllers and background-job coordination."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import logging
import os
import re
import threading
import time
import uuid
import webbrowser

from flask import Flask, abort, request, send_from_directory
from faster_whisper import WhisperModel

from cutroom.captions import caption_timeline
from cutroom.media import normalize_youtube_url
from cutroom.pipeline import process_project, rerender as render_again
from cutroom import storage

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=4 * 1024**3, TRUSTED_HOSTS=["localhost", "127.0.0.1"]
)
root = Path(__file__).resolve().parent / "exports"
root.mkdir(exist_ok=True)
storage.retry_pending_cleanup(root)
jobs = storage.load_projects(root)
pool = ThreadPoolExecutor(1)
edit_lock = threading.Lock()
model = None

COLORS = ("59FCBC", "54EFFF", "FFBD99", "FFAC42", "FFFFFF")
STYLES = ("pop", "quiet", "punch")
MEDIA_NAME = re.compile(r"(?:preview-[123]|out-[a-f0-9]{32})\.mp4")


def require_local_request():
    if (request.headers.get("X-Cutroom") != "local"
            or request.headers.get("Origin") not in (None, request.host_url.rstrip("/"))):
        abort(403)


def persist(project):
    storage.persist(root, project)


def get_model():
    global model
    if model is None:
        model = WhisperModel(os.getenv("CUTROOM_MODEL", "base.en"), device="cpu", compute_type="int8")
    return model


def process(key, source, link, length, count, mode, color, width):
    with edit_lock:
        project = jobs[key]
    process_project(root, project, source, link, length, count, mode, color, width,
                    get_model, edit_lock)


def rerender(project, clip):
    render_again(root, project, clip, edit_lock)


def get_clip(key, number):
    """Resolve under edit_lock so a concurrent DELETE cannot invalidate the record."""
    project = jobs.get(key)
    if not project or not 1 <= number <= len(project["clips"]):
        abort(404)
    return project, project["clips"][number - 1]


def validate_edit(body, clip):
    if not isinstance(body, dict):
        raise ValueError("Expected a JSON object.")
    start, end = float(body["a"]), float(body["b"])
    duration = clip["duration"]
    if not (0 <= start < end <= duration + .001 and end - start >= min(.2, duration)):
        raise ValueError("Invalid trim.")
    if body["style"] not in STYLES or body["color"] not in COLORS:
        raise ValueError("Invalid caption style or color.")
    if not isinstance(body["words"], list) or len(body["words"]) != len(clip["original"]["words"]):
        raise ValueError("Invalid word count.")
    words = []
    for word_start, word_end, text in body["words"]:
        word_start, word_end = float(word_start), float(word_end)
        if not (0 <= word_start <= word_end <= duration + .001
                and isinstance(text, str) and len(text) <= 80):
            raise ValueError("Invalid word timing or text.")
        if words and word_start < words[-1][0]:
            raise ValueError("Keep words in time order.")
        words.append([word_start, word_end, " ".join(text.split())])
    return dict(a=start, b=end, style=body["style"], color=body["color"], words=words)


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.post("/jobs")
def submit():
    require_local_request()
    upload = request.files.get("video")
    try:
        link = "" if upload else normalize_youtube_url(request.form.get("url", "").strip())
        length = int(request.form["length"])
        count = int(request.form["count"])
        mode = request.form["mode"]
        style = request.form.get("style", "pop")
        color = request.form["color"]
        width = int(request.form.get("width", "1080"))
        if width not in (1080, 1440, 2160):
            raise ValueError("Unsupported resolution")
        if (length not in (15, 30, 45, 60) or count not in (1, 2, 3)
                or mode not in ("fit", "face", "center") or color not in COLORS
                or style not in STYLES):
            raise ValueError("Invalid preferences")
    except (KeyError, ValueError, TypeError) as exc:
        return {"error": str(exc)}, 400

    key = uuid.uuid4().hex
    folder = root / key
    folder.mkdir()
    title = request.form.get("title", "").strip()[:100] or (
        Path(upload.filename).stem if upload else "YouTube · " + link.split("=")[-1]
    )
    project = dict(id=key, title=title, created=time.time(), stage="Queued",
                   clips=[], exports=[], done=False, width=width, style=style)
    try:
        if upload:
            upload.save(folder / "input.video")
        with edit_lock:
            persist(project)
            jobs[key] = project
            try:
                pool.submit(process, key, "input.video", link, length, count, mode, color, width)
            except Exception:
                jobs.pop(key, None)
                raise
    except (OSError, RuntimeError):
        logging.exception("Unable to create project")
        try:
            storage.purge_trash(storage.move_to_trash(root, key))
        except (OSError, ValueError):
            logging.exception("Unable to clean up failed project")
        return {"error": "Could not create project. Check disk space and restart Cutroom."}, 500
    return {"id": key}


@app.get("/projects")
def projects():
    with edit_lock:
        ordered = sorted(jobs.values(), key=lambda project: -project["created"])
        return [
            dict(id=p["id"], title=p["title"], created=p["created"], stage=p["stage"],
                 width=p["width"], done=p["done"], error=p.get("error"),
                 count=len(p["clips"]), exports=deepcopy(p["exports"]))
            for p in ordered
        ]


@app.delete("/projects/<key>")
def delete_project(key):
    require_local_request()
    if not storage.valid_id(key):
        abort(404)
    with edit_lock:
        project = jobs.get(key)
        if project is None:
            abort(404)
        if not project["done"]:
            return {"error": "Wait for this project to finish before deleting it."}, 409
        try:
            trash = storage.move_to_trash(root, key)
        except (OSError, ValueError):
            logging.exception("Unable to remove project directory")
            return {"error": "Could not delete project. Check filesystem permissions."}, 500
        del jobs[key]
    cleaned = storage.purge_trash(trash)
    return {"deleted": True, "cleanup_pending": not cleaned}


@app.post("/edit/<key>/<int:number>/captions")
def preview_captions(key, number):
    require_local_request()
    with edit_lock:
        _, clip = get_clip(key, number)
        try:
            draft = validate_edit(request.get_json(silent=True), clip)
        except (KeyError, ValueError, TypeError, OverflowError):
            return {"error": "Check trim points and word timestamps. Keep words in time order."}, 400
    # Pure computation; preview never persists edits and never starts a render.
    return {"events": caption_timeline(draft)}


@app.post("/edit/<key>/<int:number>")
def edit(key, number):
    require_local_request()
    body = request.get_json(silent=True)
    with edit_lock:
        project, clip = get_clip(key, number)
        try:
            draft = validate_edit(body, clip)
        except (KeyError, ValueError, TypeError, OverflowError):
            return {"error": "Check trim points and word timestamps. Keep words in time order."}, 400
        if not project["done"]:
            return {"error": "Wait for the current render to finish."}, 409
        clip["edit"] = draft
        exporting = bool(body.get("export"))
        if exporting:
            project.pop("error", None)
            project.update(done=False, stage="Queued")
        try:
            persist(project)
            if exporting:
                pool.submit(rerender, project, clip)
        except (OSError, RuntimeError):
            project.update(done=True, stage="Save failed", error="Could not save or queue edit.")
            logging.exception("Saving edit failed")
            return {"error": project["error"]}, 500
    return {"saved": True}


@app.get("/jobs/<key>")
def progress(key):
    with edit_lock:
        project = jobs.get(key)
        if project is None:
            abort(404)
        return deepcopy(project)


@app.get("/media/<key>/<name>")
def media(key, name):
    if not storage.valid_id(key) or not MEDIA_NAME.fullmatch(name):
        abort(404)
    with edit_lock:
        if key not in jobs:
            abort(404)
        try:
            folder = storage.project_folder(root, key)
        except ValueError:
            abort(404)
        if (folder / name).is_symlink():
            abort(404)
        return send_from_directory(folder, name)


def main():
    port = int(os.getenv("CUTROOM_PORT", "5055"))
    if not os.getenv("NO_BROWSER"):
        suffix = "#run" if os.getenv("CUTROOM_RUN") == "1" else ""
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}/{suffix}")).start()
    app.run(host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
