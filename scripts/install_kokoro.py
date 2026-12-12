"""Download and verify a pinned snapshot from the official Kokoro repository."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from app.core.config import ROOT

REPOSITORY = "hexgrad/Kokoro-82M"
VOICES = ("bm_fable", "bm_george", "bm_lewis", "am_michael", "am_adam",
          "af_bella", "af_nicole", "af_sarah")
FILES = ("config.json", "kokoro-v1_0.pth", *(f"voices/{voice}.pt" for voice in VOICES))


def valid_file(path: Path, metadata: dict) -> bool:
    if not path.is_file() or path.stat().st_size != metadata["size"] or metadata["size"] <= 0:
        return False
    with path.open("rb") as source:
        if metadata["algorithm"] == "sha256":
            actual = hashlib.file_digest(source, "sha256").hexdigest()
        else:
            checksum = hashlib.sha1(usedforsecurity=False)
            checksum.update(f"blob {metadata['size']}\0".encode())
            while chunk := source.read(1024 * 1024):
                checksum.update(chunk)
            actual = checksum.hexdigest()
    return actual == metadata["digest"]


def install(destination: Path, cache: Path, transport: str = "http") -> dict:
    os.environ["HF_HOME"] = str(cache.resolve())
    os.environ["HF_HUB_DISABLE_XET"] = "1" if transport == "http" else "0"
    os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "20"
    # Set cache/transport before importing the client, whose constants read the environment.
    from huggingface_hub import HfApi, snapshot_download

    destination.mkdir(parents=True, exist_ok=True)
    lockfile = destination / "repository_metadata.json"
    if lockfile.exists():
        metadata = json.loads(lockfile.read_text(encoding="utf-8"))
        if metadata["repository"] != REPOSITORY or set(metadata["files"]) != set(FILES):
            raise ValueError("Existing repository metadata does not match the official download")
    else:
        info = HfApi().model_info(REPOSITORY, files_metadata=True)
        files = {}
        for item in info.siblings:
            if item.rfilename in FILES:
                files[item.rfilename] = {
                    "size": item.size, "algorithm": "sha256" if item.lfs else "git-sha1",
                    "digest": item.lfs.sha256 if item.lfs else item.blob_id,
                }
        if set(files) != set(FILES):
            raise ValueError("Official repository is missing required files")
        metadata = {"repository": REPOSITORY, "revision": info.sha, "files": files}
        lockfile.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    missing = [name for name, entry in metadata["files"].items()
               if not valid_file(destination / name, entry)]
    if missing:
        # Reuse complete cached blobs and resume partial downloads where the client supports it.
        snapshot_download(
            REPOSITORY, revision=metadata["revision"], allow_patterns=missing,
            local_dir=destination, cache_dir=cache / "hub", max_workers=1,
            force_download=False,
        )
    invalid = [name for name, entry in metadata["files"].items()
               if not valid_file(destination / name, entry)]
    if invalid:
        snapshot_download(
            REPOSITORY, revision=metadata["revision"], allow_patterns=invalid,
            local_dir=destination, cache_dir=cache / "hub", max_workers=1,
            force_download=True,
        )
        invalid = [name for name in invalid
                   if not valid_file(destination / name, metadata["files"][name])]
    if invalid:
        raise ValueError(f"Model verification failed for {invalid}")
    result = {**metadata, "verified": True, "downloaded_files": missing,
              "transport": transport, "cache_directory": str(cache.resolve())}
    (destination / "model_manifest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=("http", "xet"), default="http")
    parser.add_argument("--destination", type=Path, default=ROOT / "models/kokoro-official")
    parser.add_argument("--cache", type=Path, default=ROOT / "cache/huggingface")
    args = parser.parse_args()
    print(json.dumps(install(args.destination, args.cache, args.transport), indent=2))


if __name__ == "__main__":
    main()
