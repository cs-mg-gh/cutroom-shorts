# Testing and validation

`python -m unittest discover -v` exercises:
- Import URL normalization and disallowed sources.
- Candidate selection bounds, overlap tolerance and empty transcripts.
- ASS timestamp and caption generation.
- API project/read routes, unauthorized requests, invalid edit requests and busy conflicts.
- Project submission and background queue scheduling (mocked scheduling).
- JSON save/atomic replace.
- Actual synthetic media processing, FFmpeg preview and subtitle export, PyAV validation of 1080×1920 video/audio, rerender and version history persistence. Whisper inference alone is mocked in this integration test.

Fixtures use temporary folders; no real video or model download is needed. No production datasets. CI config runs these tests plus Python/JS/shell syntax checks on Linux. Hosted CI requires publishing the repository.

Not covered: real Whisper inference and accuracy, YouTube network import, face detection on human footage, browser runtime, 4K encoding, native Mac installation or memory pressure, Windows, native ARM, race-condition stress testing, security audit. This engineering pass preserves backend code; known limitations remain.

## Verified run

22 automated unit/integration tests passed with original pinned dependencies on Linux x86_64, Python 3.12.16 and FFmpeg 7.1.6. Twelve original regression scenarios were retained; ten additional scenarios test deletion, synchronization, local request validation, symlink rejection, orphan cleanup and preview/export caption parity. A separate seeded comparison agreed with the original selection algorithm in all 100 generated test transcripts. Python/JavaScript/Bash syntax checks passed.

The optional Chromium smoke script is provided: `CHROMIUM_PATH=/path/to/chromium python -m tests.browser_smoke` after installing Playwright separately. An attempted launch here failed because the Chromium launcher pointed to a missing browser executable, so actual browser interactions and playback remain unverified. Hosted CI and native macOS runtime also remain unverified. Synthetic fixture rendering is real; Whisper is mocked.
