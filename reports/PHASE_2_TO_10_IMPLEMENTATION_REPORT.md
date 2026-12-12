# Phases 2–10 implementation report

**IMPLEMENTATION STATUS — INCOMPLETE**

## Verified demonstration update — 12 December 2026

A real 63.94-second single-narrator MP4 and nine genuine narrator audition WAVs now exist. The CPU Windows SAPI fallback, source-reviewed third-person script and existing rendering architecture completed production project 4 / job 2. FFprobe and full decode passed; speech recognition recovered narration from the MP4. The full suite now passes 64 tests. See [the current single-narrator report](SINGLE_NARRATOR_IMPLEMENTATION_REPORT.md) for outputs, commands and evidence.

Kokoro model downloads and reliable automatic recap adaptation remain unresolved. The successful script was editorially reviewed; auditions await final user selection. The two-minute target and full acceptance of all phases remain incomplete. Earlier “no real auditions/video” statements below describe prior runs and are superseded by this update.

## Historical executive summary

CPU image processing, OCR, attributed story records, source-faithful scripts, a Kokoro
adapter, speech caching, slideshow composition, subtitles, scene rendering and persistent
production jobs have been added. Real production stopped at missing speech-model files.
The requested two-minute narrated MP4 and actual voice auditions have not been generated.

## Phase acceptance

| Phase | Verified work | Remaining work |
|---|---|---|
| 2 | Eight synthetic pages produced 16 panels and 32 OCR regions. Conservative full-page fallback and real CPU OCR tests pass. | Comparative OCR benchmarking, irregular/borderless layouts and text-role classification. |
| 3 | Source references, explicit name labels, unresolved identities, local Ollama JSON requests and invalid-reference rejection work. | Hierarchical episode synthesis, relationships and semantic hallucination evaluation. |
| 4 | Source-faithful assembly preserves dialogue and narration. Synthetic records contain a narrator and three characters. | Professional recap adaptation, hooks, continuity, pacing and editorial quality gates. |
| 5 | Kokoro adapter, CPU configuration, sentence WAV generation code, retries, normalization and cache tests exist. | Model installation, actual auditions, pronunciation dictionary, Piper/Chatterbox adapters and comparisons. |
| 6 | Landscape blurred-background compositions were generated and inspected. Timeline code uses measured speech intervals. | Real two-minute slideshow, transitions, pan/zoom and multiple-panel layouts. |
| 7 | SRT/ASS use actual sentence duration. FFmpeg ducking and limiting filters are implemented. | Real speech/music mixing, library selection, effects, waveform QA and full synchronization. |
| 8 | A real one-second diagnostic H.264/AAC encode passed FFprobe. Output protection and scene retries exist. | Two-minute production output and broader failure/recovery tests. |
| 9 | SQLite checkpoints, content/code/config keys, file locks, failure records and CLI/API entry points exist. | Full crash recovery, concurrent execution, pause/resume and cache invalidation verification. |
| 10 | 55 tests pass, including earlier regressions and real OCR/FFmpeg checks. Synthetic pages and a contact sheet exist. | Complete narrated demonstration, voice review and production performance profiling. |

## Modules and persistence

New engine modules are processing, story, script, voice, slideshow, subtitles and
rendering. Provider modules are story_llm and kokoro. Production orchestration,
CLI and API modules reuse Job and Stage tables and the checkpoint contract.

Main CLI/API entry points and dependency configuration were extended. Existing source
import code and database records were preserved. Production metadata currently resides
in referenced JSON artifacts and stage checkpoints. The full set of normalized
production metadata models and migrations remains pending.

## Environment and models

Python 3.12.10 was reused. Installed production dependencies include RapidOCR ONNX
1.4.4, Kokoro ONNX 0.6.1, ONNX Runtime 1.32.0 and SoundFile 0.14.0.
OpenCV was consolidated into opencv-python 5.1.0.95 to avoid overlapping cv2 installations.
The lockfile and requirements export were refreshed.

Ollama 0.40.21 was already installed. Its local service was started and the existing
qwen3-vl:2b-instruct model was reused for text-only CPU inference. The model reported
1.7B parameters and a size of 1,930,568,531 bytes. No new LLM weights were downloaded.

Tesseract installation through WinGet failed with InternetOpenUrl error 0x80072efd.
Kokoro's published release download failed with WinError 10060. IPv4 connectivity
checks to GitHub and Hugging Face storage timed out. The official Hugging Face client
was also attempted, remained at zero downloaded bytes, and was interrupted.
No complete Kokoro model or voice bank exists in models/kokoro.

These were network failures after approved external-access attempts, rather than
automatic approval rejections.

## OCR and LLM benchmarks

The standalone RapidOCR fixture took 7.463 seconds including initialization.
Two lines were reproduced exactly. ELI was misread as ELl in the third line.
Actual regions and confidence values are in reports/phase_2_benchmark/rapidocr.json.

The eight-page processing stage took 54.523 seconds and yielded 16 panels and 32 text
regions. No general real-world accuracy claim follows from these fixtures.

The local Ollama request returned a source-supported summary in 9.233 seconds.
Reported load time was 5.887 seconds, with 28 generated tokens in 1.928 seconds.
The response and metrics are in reports/llm_benchmark.json. Requests disable GPU
offload and bound context and output size.

## TTS and audition status

Kokoro is a candidate adapter. bm_fable is the configurable initial narrator candidate.
Actual naturalness, pronunciation, emotional suitability, memory consumption and
CPU synthesis speed are unmeasured. The adapter exposes speed and pauses and does
not claim native emotional control.

The audition script covers eight requested voices and five identical comparison
texts. It has not generated WAVs because model files are unavailable.
Chatterbox and Piper are neither installed nor benchmarked. Their adapters and
license evaluation remain open. No final voice has been approved.

Provider references include the [Kokoro project](https://github.com/hexgrad/kokoro),
[Kokoro ONNX implementation](https://github.com/thewh1teagle/kokoro-onnx),
[RapidOCR project](https://github.com/RapidAI/RapidOCR),
[Tesseract documentation](https://tesseract-ocr.github.io/tessdoc/Installation.html),
[Chatterbox](https://github.com/resemble-ai/chatterbox) and
[Piper](https://github.com/rhasspy/piper).

## Story, script and visual verification

Reanalysis of the synthetic OCR found three named characters and assembled 17 speech
segments with narrator, Mira, Jon and Eli identities. One label/text association
remained split. The evidence is in reports/phase_3_4_verification.

The contact sheet at reports/phase_10_visuals/contact_sheet.png was inspected.
Portrait and landscape artwork retains its proportions over enlarged, blurred and
darkened versions of the same artwork. The supplied reference video itself has not
been inspected, so no direct visual comparison is claimed.

SRT and ASS generation tests pass with timestamps derived from measured sentence
intervals. Final dialogue/music/subtitle synchronization remains unverified.

## Rendering and orchestration

A one-second diagnostic encode used a synthetic test tone specifically to test media
encoding. It was not a TTS demonstration. FFprobe verified H.264, AAC, 1920×1080 and
30 fps. Successful output paths are protected against replacement.

The public produce command imported eight synthetic pages, processed them, assembled
source-derived story/script artifacts and failed when opening the missing Kokoro model.
Project 3, job 1 is recorded as FAILED. Evidence is retained in
reports/production_attempt.json and SQLite.

The requested exports/phase_10_demo/final_video.mp4 and final delivery bundle do not
exist. No silent production substitute was generated.

Stage caches use upstream content, relevant settings and engine source hashes.
File locks guard execution. Checkpoint roundtrips and voice cache reuse have unit
coverage. Complete crash/resume behavior remains unverified.

Production API routes expose job creation, state, stage results, pause/resume requests
and managed artifacts. Traversal and missing-job cases pass tests. Successful full
background production remains unverified.

## Tests, performance and failures

The suite passed 55 tests in 21.28 seconds, including Phase 0 and Phase 1 regressions.
Ruff passed. Measured application coverage was 78%. The upstream Starlette HTTPX
TestClient deprecation warning persists.

A renderer test initially failed because FFmpeg resolved a concat list beneath a
Windows sandbox path containing a hash character. Using a local working directory
for concat corrected the failure.

OCR and LLM timings above are measured. TTS, complete rendering time, peak RAM,
process CPU use and end-to-end disk consumption remain unmeasured.
No real-time performance claim is made.

## Commands and remaining execution boundary

Run from the repository root in PowerShell.

    $env:UV_PROJECT_ENVIRONMENT = "$PWD/.venv312"
    uv sync --locked --all-extras
    $env:PYTHONPATH = "$PWD"
    .\.venv312\Scripts\python.exe scripts/install_kokoro.py
    .\.venv312\Scripts\python.exe scripts/voice_auditions.py
    .\.venv312\Scripts\python.exe main.py produce --source "D:\Manhwa\episode.zip" --duration 2m
    .\.venv312\Scripts\python.exe main.py status --project 3
    .\.venv312\Scripts\python.exe main.py resume --project 3
    .\.venv312\Scripts\python.exe -m pytest -q

Model installation requires working access to the external model hosts. After that
dependency becomes available, auditions and the incomplete features in the phase table
must be finished before production acceptance.

The duration option currently records a target and does not enforce final runtime.
Only exposed CLI controls are implemented. Other requested controls remain open.

No real manhwa episode was supplied or tested. Synthetic evidence establishes only
the behavior explicitly verified above. Phase 0 and Phase 1 regression tests remain
functional.

**PHASES 2–10: INCOMPLETE**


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
