# Cutroom 2.1.1 | AI-assisted video processing

Cutroom is a local-first video editor designed to turn longer recordings into captioned, ranked vertical clips for YouTube Shorts. This engineering revision refactors the 2.1 processing pipeline into modules, adds permanent project deletion and shares one caption event timeline between preview and export. It also includes regression tests, performance measurements and documentation. It is not a cloud service.

## Features

- Local upload or supported YouTube URL import (only use media you have permission to edit; no access restrictions are bypassed).
- CPU-based Faster-Whisper transcription with word timestamps, heuristic highlight ranking, and up to three clips.
- Center crop, full-frame blur, or largest-face-based vertical reframing with OpenCV.
- Editable word-level captions with a single Python timeline for preview/export, trim controls, export history, and JSON persistence.
- Confirmed full-project deletion; queued/running projects cannot be deleted.
- H.264/AAC MP4 exports at 1080×1920, 1440×2560 or 2160×3840; upscaling does not create new source detail.

## Run on the original target: Intel macOS

Extract into a new folder so existing projects are untouched. In Terminal, enter that folder and run:

```bash
bash Start.command
```

The original launcher provisions Python 3.12 and pinned dependencies in your user-specific Application Support directory, verifies the uv bootstrap SHA-256 and checks FFmpeg subtitle support. First launch and first model download require internet. No Homebrew or Qwen installation is required. It opens a local browser. Stop with Control-C. Select a video or enter an authorized video URL; no demo media is bundled and there is no prefilled URL in this public-repository edition. The original Make-Shorts launcher is retained for compatibility, but no automatic submission occurs until a valid source is supplied.

On other platforms, development setup (not a certified application installer):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
# Install FFmpeg with libx264, AAC and libass subtitle support separately.
python app.py
```

Use `http://127.0.0.1:5055` unless CUTROOM_PORT is set. Do not expose this development server publicly.

## Engineering

- [Refactor and feature changes](docs/CHANGES.md)
- [Architecture and API](docs/ARCHITECTURE.md)
- [Tests, scope and known limitations](docs/TESTING.md)
- [Benchmark procedure](docs/BENCHMARKS.md) and [raw Linux result](docs/benchmark-linux.json)
- [Publication checklist](docs/PUBLISH.md)
- [Dependency and licensing notes](docs/THIRD-PARTY.md)

Run tests from the project root with Python and FFmpeg on PATH:

```bash
python -m unittest discover -v
```

Run reproducible synthetic benchmarks (mocked speech recognition, genuine media rendering):

```bash
python -m benchmarks.run --runs 3
```

Run a real local speech benchmark using your own authorized video:

```bash
python -m benchmarks.run --source /path/to/your-video.mp4 --runs 3
```

Real mode includes Whisper model initialization for each isolated run; first run may include download. Warm model files separately for meaningful comparisons. Results are saved to ignored benchmark-results/ by default. No footage is bundled or uploaded by the benchmark.

## Status

This is a separate refactor of 2.1; the original archive remains unchanged. The backend has been split into readable modules, while the original ranking and rendering settings are retained. Deletion and canonical caption event generation are covered by tests. Native Apple Silicon/Windows, multi-user deployment, actual browser UI playback, Qwen, thumbnail generation, 4K performance and real-model performance have not been verified in this engineering pass.

Project data is under exports/; do not share this directory or private footage. Use Delete in Projects or Recent Projects to permanently remove finished projects and their local source, previews, caption files and exports. Files downloaded elsewhere are not touched. A failed disk cleanup is retried on restart. Back up important media first. Use only one instance of Cutroom per project directory. To migrate finished projects, stop both applications and copy the old exports directory into the new folder (do not move it).

This repository's source license is not selected yet; see dependency notes before redistributing.
# cutroom-shorts
