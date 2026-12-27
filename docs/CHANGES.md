# Cutroom 2.1.1 engineering revision

## Motivation

- Dense app.py combined HTTP routing, media import, selection, captions, rendering, and storage.
- No project deletion grew disk usage over time.
- Python and JS caption grouping independently implemented similar rules.

## Changes

- Extracted six services with descriptive names, docstrings and explicit intermediate variables; app.py is now the Flask composition layer. The original pipeline's model choice, score weights, output dimensions and FFmpeg encoding parameters were preserved.
- Project-level DELETE uses local write guard, valid UUID-format key check, symlink rejection, busy-state rejection (409) and process-local locking. Directory rename logically removes a project before irreversible purge. A failed purge reports cleanup_pending; restart retries it. No new paid API or dependency.
- Project rows use confirmation before permanent deletion, remove the library entry and reload exports. Source footage and all versions belonging to that project are deleted; copies saved elsewhere are not affected.
- Canonical Python caption events are used by ASS export and a validated unsaved-draft preview endpoint. Shared grouping, text normalization, clipped trim boundaries, active word index and centisecond timings eliminate duplicated grouping logic. CSS and libass remain distinct presentation systems.
- Temp speech.raw now removed even on extraction failure. Face capture is closed in finally. Media reads and edits check live project membership; final state and metadata persistence are synchronized.

## Compatibility and remaining gaps

Original 2.1 source and archives are unchanged. Existing valid 2.1 project JSON schema retained; copy existing finished projects only with both apps stopped. No schema migration necessary. Running two app processes against one exports directory is unsupported. The original launcher still targets Intel macOS and shares its existing private environment; no unnecessary package upgrades required. Actual Mac/browser runtime, YouTube download, real-model inference and 4K benchmark remain unverified. Browser smoke run was blocked by a missing Chromium binary here. Existing face-reframe timing after nonzero trim is not redesigned. No account system, deployment, thumbnail studio, Qwen, individual clip/export deletion or database migration in this revision.
