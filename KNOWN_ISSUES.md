# Known issues

- Ollama was absent from PATH and its standard per-user installation directory. The sandbox denied the initial loopback API probe. Diagnostics tolerate an unavailable service. On a Windows machine that needs local inference, install the optional CLI with `winget install --exact --id Ollama.Ollama` and run `ollama serve` if the service is inactive. Phase 0 requires no model download.
- GitHub or another remote is unnecessary for the local foundation. Commit status is recorded in the implementation report.
- OCR language packs, cloud provider implementations, final voice selection and production engines belong to later phases.
- Starlette warns that HTTPX as the TestClient transport is deprecated. All endpoint assertions passed.

- Phase 1 blank detection uses uniform thumbnails and can flag solid-color artwork.
- Multi-frame TIFF and animated WebP are preserved and validated frame by frame,
  with one page record per file.
- Background imports run within the API process. Forced termination can leave
  unfinished records. Start a fresh import from the original source after a crash.
- The API accepts inputs only from projects/inbox and is intended for loopback use.
- Archive entry order has no standardized reading-order marker. Natural filename
  path order is the implemented deterministic policy.

## Current production blockers

- Kokoro model downloads timed out from GitHub and Hugging Face storage. Real speech
  auditions and the two-minute production video remain unavailable.
- Tesseract installation failed with WinGet InternetOpenUrl error 0x80072efd.
- OCR confused ELI with ELl in a measured fixture. Source-faithful script assembly
  does not yet satisfy professional recap editorial requirements.
- Full pause/resume, crash recovery, music mixing and final production QA remain unverified.
- Ollama is now installed and its local service and existing small model were verified.
