# Architecture

## Overview

```mermaid
flowchart LR
    B[Browser: HTML CSS JS] -->|POST jobs / edit| F[Flask controllers]
    B -->|GET jobs / projects / media| F
    F --> J[In-memory jobs]
    F --> Q[Single worker ThreadPoolExecutor]
    Q --> P[PyAV media validation]
    P --> A[FFmpeg PCM extraction]
    A --> W[Faster-Whisper CPU INT8]
    W --> R[Heuristic candidate selection]
    R --> C[OpenCV framing + ASS captions]
    C --> E[FFmpeg H.264 AAC rendering]
    E --> S[(Local exports / project.json)]
    F --> S
```

The revised application is a modular monolith in one Python process. app.py contains Flask controllers and the single worker coordination; the cutroom package contains processing and storage services. Browser requests schedule expensive work on a single worker. The UI polls GET /jobs roughly every 1.1 seconds and fetches local media as needed. No external paid API, account database or distributed task queue.

## Job sequence

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as Flask
    participant Worker as Single worker
    participant Disk as Local files
    UI->>API: POST /jobs (multipart)
    API->>Disk: Store upload and initial metadata
    API->>Worker: Submit processing
    API-->>UI: 200 + job ID
    loop Until done
      UI->>API: GET /jobs/id
      API-->>UI: Status JSON
    end
    Worker->>Disk: Source, preview, ASS, final MP4
    Worker->>Disk: Persist project metadata
    UI->>API: GET /media/id/name
    API-->>UI: Local media
```

## HTTP interface

| Method | Path | Handler | Purpose |
| --- | --- | --- | --- |
| GET | / | index | HTML |
| POST | /jobs | submit | validate preferences, store source, schedule work |
| GET | /jobs/{key} | progress | status and detailed metadata |
| GET | /projects | projects | recent project summaries |
| POST | /edit/{key}/{n} | edit | validate/save trim and caption edits, optionally queue render |
| GET | /media/{key}/{name} | media | allowlisted preview/export files |
| POST | /edit/{key}/{number}/captions | preview_captions | validate an unsaved draft and return canonical events |
| DELETE | /projects/{key} | delete_project | permanently delete a finished project |

POST and DELETE routes require X-Cutroom: local, reject foreign Origin and validate options. Flask trusted-host and loopback binding reduce exposure but do not constitute account authentication. Errors include 400 (bad preferences or edit), 403 (request guard), 404 (unknown resource), 409 (project busy), 413 (oversized request). The backend follows REST-style conventions; jobs are action-oriented. Project deletion is supported; individual clip/export deletion is not.

## Storage model

exports/<job UUID>/ contains source footage, previews, ASS subtitle files, generated MP4s and project.json. In-memory jobs are hydrated from JSON at start; unfinished operations become interrupted, not resumed. persist() writes project.tmp then replaces project.json. Atomic replacement limits partial JSON, but does not provide database-grade transaction isolation or crash durability guarantees. The process-local lock serializes project mutations and final persistence. Deletion atomically renames an eligible project directory to an internal trash location, removes the in-memory record under the same lock, then purges the directory. Failed purges are retried on startup. Multiple app processes sharing the same directory are unsupported. Export versions are appended to history (newest first). No database.

## Algorithm

Candidate start points are sampled from dialogue boundaries, then grown up to the requested cap or a long pause. A candidate receives points for duration, words per second, sentence completion, distinct cue words, and punctuation. Sort by raw score and greedily reject substantial overlaps (0.4 s tolerance). Selected clips then receive a displayed score of round(80 × min(raw / 12, 1) + 20 × mean word confidence), sorted descending. Confidence affects final display order, not initial selection. This is a heuristic, not a calibrated virality predictor.

If n words permit candidate windows with at most w words, scan costs O(nw) worst-case plus candidate sorting O(m log m); overlap checks O(mk) with k≤3. Candidate lists can occupy O(mw). Haar cascade detects frontal faces on sampled frames; the largest face steers horizontal crop with smoothing and interpolation. No identity or speaker tracking. Lower-resolution previews reduce interactive decoding cost.

## Trade-offs and next steps

- One worker favors modest RAM and predictable workload over throughput. The original Whisper model stays cached in memory across jobs.
- Polling avoids WebSocket infrastructure; no durable job queue or retries.
- JSON and local files avoid DB provisioning, but concurrent writes, disk failure, and multi-user access remain limitations.
- Final persistence and deletion now use the same lock. This resolves the identified race within one app process; no multi-process locking or database transactions are provided.
- Source and export handling are for trusted local media. No formal penetration test.
- Future: individual clip/export deletion, evaluate SQLite/PostgreSQL only when needed, benchmark speech and rendering on target hardware.


## Module responsibilities

| File | Responsibility |
| --- | --- |
| app.py | Flask routes, validation, shared lock, model cache and scheduling |
| cutroom/media.py | URL normalization, import, media inspection and audio extraction |
| cutroom/selection.py | Candidate scoring, selection and rank ordering |
| cutroom/captions.py | Canonical trim-aware caption events, ASS subtitle generation |
| cutroom/rendering.py | Face reframing, preview and final encoding |
| cutroom/pipeline.py | Job orchestration, status, final persistence |
| cutroom/storage.py | Project lookup, atomic JSON writes, safe directory removal |

## Canonical caption timeline

```mermaid
flowchart LR
  D[Editable timed words and trim] --> C[Python caption_timeline]
  C --> A[ASS writer]
  A --> F[FFmpeg export]
  C --> J[JSON preview endpoint]
  J --> B[Browser displays active event]
```

The frontend debounces draft changes, requests the event timeline once per changed draft, aborts superseded requests and ignores stale responses. Playback consumes returned intervals locally. Preview calls do not persist data. Both targets use the same text normalization, grouping, clipping and centisecond event boundaries; CSS and libass still render fonts and effects differently.
