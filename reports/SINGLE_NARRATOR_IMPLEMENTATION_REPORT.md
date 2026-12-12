# Single-narrator implementation and demonstration report

Updated 12 December 2026. **Real narrated demonstration generated and verified; awaiting user review.** This verifies the requested single-narrator demonstration, not completion of every Phase 2–10 feature.

## Outputs

- `exports/single_narrator_demo/final_video.mp4`: real 63.943555-second synthetic comic video.
- `exports/single_narrator_demo/narration.wav`: narration decoded from the final MP4.
- `assets/narrator_auditions/windows/index.html`: local audition player.
- `assets/narrator_auditions/windows/voice_audition_manifest.json`: nine genuine WAV records.
- `exports/single_narrator_demo/final_script.json` and `.txt`: reviewed third-person script.
- Export directory also contains subtitles, timeline, audio manifest, production report, FFprobe metadata, CPU evidence, speech-recognition results and editorial source corrections.

All paths are relative to the repository. Original project assets and failed-run evidence were retained. Production project 4 / job 2 completed, and a subsequent cached resume succeeded without regenerating speech or video.

## Speech verification

Microsoft Windows System.Speech generated real local speech. The demo uses **Microsoft David Desktop** throughout: one narrator, one voice ID, 16 script segments and 19 sentence WAVs. No placeholder waveform or silent narration was used. Initial David speech was independently recognized by local Windows dictation. Recognition of audio extracted from the final MP4 recovered “Before sunrise three friends reached the river” (confidence 0.838) and “friends would have to find another way” (0.910). Names and some words were misrecognized; this is automatic intelligibility evidence, not a claim of human listening or perfect pronunciation.

The decoded full narration has peak 0.62799 and RMS 0.06688. The second audition voice, Zira, also yielded recognizable speech; its recognition confidence was lower. All nine audition WAVs are nonempty, finite and audible by waveform checks. The reproducible audition command validates and reuses matching existing files.

## Narrator auditions

Three profiles use **two installed voices**, not three distinct voice models: David calm (speed 0.9), David standard (1.0), and Zira calm (0.9). Each has neutral, suspenseful and emotional text, for nine WAVs. Profiles were generated before the demo voice was provisionally selected. Final voice selection remains subject to user listening.

There is no native emotion control claim. Delivery uses supported speaking-rate changes, punctuation and pauses. Windows SAPI is a functional CPU fallback, not a claim of neural narrator quality. Kokoro remains the configured default; its official checkpoint storage connectivity blocker is unresolved. No unverified mirror or TLS bypass was used.

## Script and architecture

The active pipeline retains a configurable narrator and reusable provider interfaces. Character identities remain source metadata; they do not receive character voices. Story analysis, slideshow style and FFmpeg architecture are unchanged.

The real local model returned first-/second-person speech and failed validation, including after three bounded correction attempts. That failure was not presented as successful automatic recap generation. A new optional `--reviewed-narration` input supplies editorial third-person adaptations to the same integrated pipeline. Each edit must match the exact original event text, identify an existing event and explain the edit; direct speech and invalid emotion labels are rejected. Its content participates in the scripting cache key. Unit tests cover stale source rejection and prevention of dialogue removal.

Visual source review confirmed page 7's JON: label was misread as :Nor. The reviewed input excludes only that label and identifies the following passage as Jon's acknowledgement of Eli. The original OCR and its uncertainty remain preserved. All meaningful dialogue is represented. The reviewed script is in `reports/single_narrator_reviewed_narration.json`; it is editorial content, not mocked TTS or simulated pipeline output.

## MP4 verification

FFprobe: H.264, 1920×1080, 30/1 fps, yuv420p; AAC stereo, 48000 Hz. Container duration 63.943555 seconds; audio duration 63.931604; video duration 63.922201. Full-file FFmpeg decode completed with exit code 0. The speech-derived timeline is 63.828481 seconds, within the renderer's tolerance. The original CLI target of 2m is advisory; this is a 64-second source-length demo, not a two-minute output.

## CPU compatibility

The executed pipeline used CPU OCR, Windows SAPI synthesis and software libx264 encoding. Runtime evidence records PyTorch 2.15.0+cpu, `torch.cuda.is_available() == False`, and ONNX providers Azure/CPU with no CUDA provider. The attempted local Ollama adaptation used `num_gpu: 0`; the successful final run used reviewed narration and required no LLM generation. This establishes CPU source-to-video operation with editorial narration, not reliable fully automatic script adaptation.

Successful stage times: processing 50.37 s (reused on resume), story analysis 0.15 s, reviewed scripting 0.13 s, real speech generation 19.32 s, composition 13.30 s, subtitle assembly 0.09 s, rendering 32.95 s. Failed model-adaptation time is excluded from these successful-stage figures.

## Regression and reproducibility

- Full pytest: **64 passed in 36.98 seconds**, including API tests.
- Ruff: all checks passed. `git diff --check` passed (Windows line-ending notices only).
- Real production, full media decode, FFprobe and local speech recognition were run separately from unit-test fixtures.
- Cached resume completed successfully; previous work was preserved.

From the repository with the existing environment:

```powershell
.venv312/Scripts/python.exe -m scripts.windows_narrator_auditions
.venv312/Scripts/python.exe main.py resume --project 4 --reviewed-narration reports/single_narrator_reviewed_narration.json
```

## Remaining limitations and review

Kokoro/Piper model-download availability, reliable automatic third-person adaptation, pronunciation and expressive quality remain open. No new music/effects or visual changes were made. Recovery beyond the verified resume, broader production QA and other unfinished phases remain outside this demonstration. The former approval-capacity blocker no longer prevented this run. Work stops here for review of the real MP4 and narrator auditions.
