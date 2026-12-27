# Performance benchmark

Run from repository root with Python 3.12, application dependencies and FFmpeg (libx264 and libass) available.

```bash
python -m benchmarks.run --runs 3
```

Synthetic mode generates a deterministic 640×360, 15 fps test pattern and tone (12 seconds by default) in a temporary directory. It supplies deterministic timed words instead of Whisper inference. The actual PyAV input checks, FFmpeg audio extraction, selection, preview, captions and MP4 export run. The default width is 1080, aspect 9:16, center crop, maximum clip length 15s, one clip. Fixture generation and source copying are excluded from timing.

Each repetition starts an independent Python process. Wall time measures process() only; Python imports are excluded. Peak resident memory values are measured using POSIX getrusage: Python process peak and largest child peak are reported separately (not aggregate memory usage; includes setup before timing). Raw seconds, output bytes, video dimensions, source hash, app hash, OS, CPU, Python and package versions are written as JSON. A synthetic fixture need not have the same hash across FFmpeg builds.

## Your Intel Mac: run the real test

After the original launcher has provisioned its environment:

```bash
BASE="$HOME/Library/Application Support/Cutroom/Intel-2.1"
export PATH="$BASE/bin:$PATH"
"$BASE/env/bin/python" -m benchmarks.run --runs 3
"$BASE/env/bin/python" -m benchmarks.run --source "$HOME/Desktop/your-video.mp4" --clip-length 45 --mode face --runs 3 --output benchmark-results/mac-real.json
```

Real-mode uses the actual Whisper model (default base.en) and your local authorized footage, never a cloud inference service. Pre-download the model via a regular app job if measuring warm-cache execution. Each run still loads the model into a fresh process. Keep hardware, source, model, resolution, clip length and framing identical when comparing versions. Close other heavy applications, use AC power and record macOS version/available RAM separately. Compare medians plus raw repetitions, not fabricated improvements. The Linux results do not establish Intel Mac performance, real speech accuracy, or 4K speed. Review any private-source hashes before publishing reports.

## Recorded original 2.1 baseline (Linux, mocked speech)

| Repetition | Wall time |
| --- | ---: |
| 1 | 4.025 s |
| 2 | 4.130 s |
| 3 | 5.888 s |
| Median | 4.130 s |

Source 12.0 s; exported clip 11.66 s at 1080×1920. Maximum observed Python RSS 97.53 MiB; maximum observed individual child RSS 346.83 MiB. These are separate peaks, not total system memory, and exclude real Whisper inference. See [raw baseline JSON](benchmark-baseline-linux.json) for all measurements and versions. The benchmark ran using original pinned Python dependencies, Linux FFmpeg 7.1.6 and an Intel Xeon Platinum 8573C environment reporting nine logical CPUs. Shared compute may vary between runs.

## Refactor run (same synthetic workload)

| Run | Seconds |
| --- | ---: |
| 1 | 6.472 |
| 2 | 6.579 |
| 3 | 6.421 |
| Median | 6.472 |

See [refactored raw JSON](benchmark-linux.json). The measured median was higher than the earlier 2.1 run (4.130 s vs 6.472 s), so no performance improvement is claimed. Both measurements used shared Linux compute, only three repetitions, and mocked transcription; this is not enough to establish a causal performance regression. Re-run paired benchmarks on your Intel Mac before drawing conclusions.
