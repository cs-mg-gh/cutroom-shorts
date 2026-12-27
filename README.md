# Cutroom

AI-assisted video processing for short-form content.

Cutroom is a local-first video processing application that transforms
long-form videos into ranked, captioned vertical clips for YouTube Shorts.
It combines speech recognition, computer vision, heuristic highlight
detection, and automated video rendering.

## Features

- Video upload and YouTube URL import
- Automated transcription with word-level timestamps
- Highlight detection and ranking
- Intelligent vertical reframing using face detection
- Customizable captions with live preview
- Adjustable clip boundaries
- 1080p, 1440p, and 4K vertical video exports
- Persistent project management and export history
- Local processing and storage

## Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend and processing pipeline |
| Faster-Whisper | Speech recognition |
| OpenCV | Computer vision and face detection |
| FFmpeg | Video processing and rendering |
| HTML, CSS, JavaScript | User interface |
| JSON | Project persistence |
| unittest | Automated regression testing |
| Flask | Backend web framework and HTTP API |
| PyAV | Media inspection and validation |
| GitHub Actions | Continuous integration |

## Architecture

```text
Video Input
    |
    v
Media Processing
    |
    v
Speech Recognition
    |
    v
Highlight Detection & Ranking
    |
    v
Clip Selection & Reframing
    |
    v
Caption Timeline
    |
    v
Preview & Export
```

## Getting Started

### macOS (Intel)

Clone the repository:

```bash
git clone https://github.com/cs-mg-gh/cutroom-shorts.git
cd cutroom-shorts
```

Launch the application:

```bash
bash Start.command
```

The launcher configures the Python environment and checks required
dependencies. Internet access is required for initial setup and
speech recognition model downloads.

### Manual Setup

Requirements:

- Python 3.12
- FFmpeg with H.264, AAC, and libass subtitle support

```bash
python -m venv .venv
```

Activate the virtual environment:

**macOS / Linux**

```bash
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies and start the application:

```bash
python -m pip install --only-binary=:all: -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5055` in your browser.

## Testing

Run the regression test suite:

```bash
python -m unittest discover -v
```

Run synthetic performance benchmarks:

```bash
python -m benchmarks.run --runs 3
```

Benchmark with your own video:

```bash
python -m benchmarks.run --source /path/to/video.mp4 --runs 3
```

Synthetic benchmarks use simulated transcription and actual video
rendering.

## Documentation

- [Architecture and API](docs/ARCHITECTURE.md)
- [Engineering changes](docs/CHANGES.md)
- [Testing](docs/TESTING.md)
- [Performance benchmarks](docs/BENCHMARKS.md)
- [Dependency and licensing notes](docs/THIRD-PARTY.md)

## Platform Support

Cutroom was developed for Intel macOS. Manual installation is
available for other platforms, but native Apple Silicon, Windows,
and full cross-platform compatibility have not yet been validated.

## Privacy

Video processing and project storage occur locally. Only import
media you own or have permission to edit.

## Version

2.1.1

## License

Pending license selection.
