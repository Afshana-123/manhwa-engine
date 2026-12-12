# TTS download diagnosis

**Status — BLOCKED. Genuine auditions and the narrated demo remain ungenerated.**

## Detected failure

The machine had 219,700,490,240 bytes free on C during inspection.
Hugging Face DNS resolved normally through the configured resolver. The initial
sandbox DNS probe was denied, so the network checks were repeated with approved
external access.

huggingface.co completed verified TLS 1.3 and returned HTTP 200. Its official repository
API and the 2,351-byte Kokoro config.json were accessible.

TCP connections to all twelve DNS-returned us.aws.cdn.hf.co addresses timed out.
cas-server.xethub.hf.co, transfer.xethub.hf.co, cas-bridge.xethub.hf.co and github.com
also timed out before TLS establishment. This localizes the failure to connecting
to model-storage hosts. The available evidence cannot identify which network device
or upstream rule causes the timeout. No TLS certificate validation was disabled.

## Official Kokoro snapshot

Repository — hexgrad/Kokoro-82M.

Pinned revision inspected — f3ff3571791e39611d31c381e3a41a3af07b4987.

Expected checkpoint — kokoro-v1_0.pth, 327,212,226 bytes.

Expected SHA-256 — 496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4.

The supported snapshot_download client was tested with a dedicated
cache/huggingface cache and models/kokoro-official destination. HTTP transport
was selected through HF_HUB_DISABLE_XET=1 to isolate the earlier Xet failure.
The official config downloaded, but the checkpoint remained at zero bytes.
The stalled attempt was interrupted.

The official repository distributes PyTorch weights and individual voice tensors.
Those files are different from the third-party ONNX bundle expected by the existing
adapter. Runtime adaptation and genuine synthesis must be verified once the official
weights are available. No checkpoint has been misrepresented as an ONNX model.

## Download implementation changes

scripts/install_kokoro.py now uses only the official repository and the supported
Hugging Face snapshot API. It persists the resolved repository revision and metadata,
selects only the checkpoint, configuration and eight audition voices, and validates
positive file size plus repository SHA-256 for LFS files or Git blob SHA-1 for ordinary
repository files.

Valid local files are excluded from downloads. Normal cache reuse is attempted first.
Only files that still fail validation receive a forced repair download. A verified
model manifest is written only after every required file passes.

Both HTTP and Xet transport selections remain available. Neither transport changes
TLS verification. The official downloader and runtime dependencies are recorded in
the optional official-tts dependency group and lockfile.

The installed Torch build reports 2.15.0+cpu with CUDA build None.
Runtime installation alone does not establish working model inference.

## Official fallback investigation

Piper's official voice repository is rhasspy/piper-voices. The
en_US-lessac-medium.onnx metadata reports 63,201,294 bytes and SHA-256
5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f.
A supported snapshot attempt also remained at zero model bytes and was interrupted.
Its local ONNX design makes it a reasonable CPU fallback candidate, but CPU speed
and speech quality were not benchmarked without weights.

Chatterbox's official distribution is ResembleAI/chatterbox, accessed through its
published pretrained loader. Metadata for ve.pt was reachable and reported
5,698,626 bytes. That file alone is not the complete speech model. The documented
0.5B model is substantially larger than Kokoro and was not installed while storage
connectivity remained broken. CPU feasibility on this host remains unbenchmarked.

Sources are the [official Kokoro repository](https://huggingface.co/hexgrad/Kokoro-82M),
[official Piper voice repository](https://huggingface.co/rhasspy/piper-voices),
[Piper engine](https://github.com/OHF-Voice/piper1-gpl) and
[official Chatterbox repository](https://huggingface.co/ResembleAI/chatterbox).

No unverified mirrors were used during this diagnosis.

## Verification

The full regression suite passed 57 tests in 18.23 seconds.
The subsequently expanded downloader test file passed all three tests, covering
size/hash validation, Git blob verification and reuse without a network download.
Ruff passed for the downloader and its tests.

No successful TTS claim, silent WAV placeholder, audition manifest or narrated MP4
was produced. The remaining pipeline issues documented in the implementation report
are separate from this storage-connectivity blocker.

## Required external change

This machine needs working HTTPS connections to the official model-storage endpoints,
or access to an already downloaded official snapshot whose files can be verified
against the repository metadata. Existing network permission has already been used.
Once files are available, the remaining work is to adapt the official checkpoint runtime,
verify intelligible speech, generate the requested auditions and rerun production.

The saved downloader can be retried from the repository root:

    $env:PYTHONPATH = "$PWD"
    .\.venv312\Scripts\python.exe scripts/install_kokoro.py --transport http

**TTS: INCOMPLETE. NARRATED DEMO: BLOCKED.**
