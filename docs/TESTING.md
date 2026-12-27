# Testing and Validation

`python -m unittest discover -v` exercises:
- Import URL normalization and disallowed sources.
- Candidate selection bounds, overlap tolerance, and empty transcripts.
- ASS timestamp and caption generation.
- API project/read routes, unauthorized requests, invalid edit requests, and busy conflicts.
- Project submission and background queue scheduling (mocked scheduling).
- JSON persistence and atomic file replacement.
- Actual synthetic media processing, FFmpeg preview and subtitle export, PyAV validation of 1080×1920 video/audio, rerendering, and version history persistence. Whisper inference alone is mocked in this integration test.

Fixtures use temporary folders; no real video or model download is needed. No production datasets are required. GitHub Actions runs these tests alongside Python, JavaScript, and Bash syntax checks on Linux.

Not covered: real Whisper inference and accuracy, YouTube network import, face detection on human footage, browser runtime, 4K encoding, native Mac installation or memory pressure, Windows, native ARM, race-condition stress testing, and formal security auditing.

## Verified Run

22 automated unit and integration tests passed with the original pinned dependencies on Linux x86_64, Python 3.12.16, and FFmpeg 7.1.6.

Twelve original regression scenarios were retained; ten additional scenarios test deletion, synchronization, local request validation, symlink rejection, orphan cleanup, and preview/export caption parity.

A separate seeded comparison agreed with the original selection algorithm across all 100 generated test transcripts.

Python, JavaScript, and Bash syntax checks passed. The GitHub Actions CI workflow also completed successfully.

## Browser Testing

The optional Chromium smoke test can be run after installing Playwright separately:

`CHROMIUM_PATH=/path/to/chromium python -m tests.browser_smoke`

The initial smoke test could not complete because the configured Chromium executable was unavailable. Browser interactions and playback remain unverified.

Synthetic fixture rendering is real; Whisper inference is mocked. Native macOS and cross-platform runtime validation remain pending.
