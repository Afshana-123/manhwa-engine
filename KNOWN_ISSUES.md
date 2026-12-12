# Known issues

- Ollama was absent from PATH and its standard per-user installation directory. The sandbox denied the initial loopback API probe. Diagnostics tolerate an unavailable service. On a Windows machine that needs local inference, install the optional CLI with `winget install --exact --id Ollama.Ollama` and run `ollama serve` if the service is inactive. Phase 0 requires no model download.
- GitHub or another remote is unnecessary for the local foundation. Commit status is recorded in the implementation report.
- OCR language packs, cloud provider implementations, final voice selection and production engines belong to later phases.
- Starlette warns that HTTPX as the TestClient transport is deprecated. All endpoint assertions passed.
