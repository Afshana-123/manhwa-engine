# Implementation status

## Current verified result — 12 December 2026

A real **single-narrator synthetic MP4 and nine narrator audition WAVs have been generated**. Production project 4 / job 2 completed using the local Windows SAPI CPU fallback, with Microsoft David throughout. FFprobe confirms H.264 1080p/30 fps and AAC stereo, duration 63.94 seconds. Full decode passed, and speech recognition recovered narration from the final MP4. CUDA was not required. A cached resume also succeeded.

Outputs: `exports/single_narrator_demo/final_video.mp4` and `assets/narrator_auditions/windows/index.html`. See [the current implementation report](reports/SINGLE_NARRATOR_IMPLEMENTATION_REPORT.md) for all artifacts and evidence.

**64 regression tests passed; Ruff and diff whitespace checks passed.** The nine auditions represent three profiles across two installed voices. Final voice choice and listening review remain pending.

Automatic local-model dialogue adaptation failed its validation gate. The successful integrated demo uses source-checked editorial narration through the new optional `--reviewed-narration` input. One OCR speaker-label error was documented and corrected in that input; raw source evidence was preserved. Kokoro remains the primary configured provider but its official model download remains blocked. This is a 64-second demonstration, not the earlier requested two-minute target or complete Phase 2–10 acceptance. Phases 0 and 1 remain complete.

The following entries are historical snapshots; their “no auditions/video” and approval-capacity blockers are superseded by the verified result above.

# Historical implementation status

**Phases 0 and 1 remain verified. Phases 2–10 are incomplete.**

CPU panel processing and OCR, source-attributed story records, source-faithful script
assembly, a Kokoro adapter, audio caches, slideshow composition, SRT/ASS, scene rendering
and persistent job entry points have been implemented to varying levels of verification.

The complete suite passed 55 tests. Ruff passed. Real CPU OCR and a local Ollama request
were exercised. A real one-second H.264/AAC encoding test passed. Synthetic pages,
processing artifacts and a composition contact sheet exist.

The integrated production attempt stopped at missing Kokoro model files. Published
model downloads timed out, and the official host client remained at zero bytes.
Actual voice auditions and the requested two-minute narrated MP4 have not been produced.

Professional recap generation, additional TTS providers, expressive voice evaluation,
advanced transitions, music/effects selection, normalized production metadata models
and complete crash/recovery QA still require work.

See [the implementation report](reports/PHASE_2_TO_10_IMPLEMENTATION_REPORT.md)
for exact verified results, blockers and the remaining acceptance checklist.


## TTS download diagnosis update

The official Kokoro repository API and configuration are reachable. The checkpoint
download is blocked by TCP connection timeouts to model-storage hosts before TLS.
Disk space was approximately 220 GB free. DNS and verified TLS to huggingface.co work.
A supported official Piper snapshot also remained at zero model bytes.

The downloader now pins the official repository revision, validates sizes and hashes,
and reuses valid files. The full regression run passed 57 tests, and all three
downloader tests passed. Genuine auditions and the narrated demo remain blocked.

See [the diagnosis report](reports/TTS_DOWNLOAD_DIAGNOSIS.md) for network evidence,
official repository metadata, fallback evaluation and the required external change.


## Single-narrator requirement supersedes multi-speaker production

The active workflow now uses one configurable narrator. Dialogue is adapted into
third-person recap narration with original text and references retained. Character
voice registries and synthesis are excluded from the active path. Existing assets
and provider interfaces are preserved. Pacing and pauses use supported controls.

See [the single-narrator report](reports/SINGLE_NARRATOR_IMPLEMENTATION_REPORT.md).
A fresh narrated demo and narrator auditions remain pending. The last real speech
verification action was blocked by automatic approval review because the workspace
was out of credits. Approval capacity must be restored before that action can proceed.

Available regression run: 58 passed, 3 API tests deselected, in 18.31 seconds. Ruff and git diff --check passed. The three API tests were not rerun in this update.
