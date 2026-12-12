import hashlib

from scripts.install_kokoro import valid_file


def test_validates_size_hash_and_rejects_empty(tmp_path):
    path = tmp_path / "model"
    data = b"test model bytes"
    path.write_bytes(data)
    metadata = {"size": len(data), "algorithm": "sha256",
                "digest": hashlib.sha256(data).hexdigest()}
    assert valid_file(path, metadata)
    path.write_bytes(b"x" * len(data))
    assert not valid_file(path, metadata)
    path.write_bytes(b"")
    assert not valid_file(path, metadata)


def test_git_blob_metadata(tmp_path):
    path = tmp_path / "config.json"
    path.write_bytes(b"{}")
    checksum = hashlib.sha1(b"blob 2\0{}", usedforsecurity=False).hexdigest()
    assert valid_file(path, {"size": 2, "algorithm": "git-sha1", "digest": checksum})


def test_install_reuses_verified_files(tmp_path, monkeypatch):
    import json

    import huggingface_hub

    from scripts.install_kokoro import FILES, REPOSITORY, install

    destination = tmp_path / "model"
    destination.mkdir()
    data = b"synthetic verification fixture"
    entry = {"size": len(data), "algorithm": "sha256",
             "digest": hashlib.sha256(data).hexdigest()}
    for name in FILES:
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    metadata = {"repository": REPOSITORY, "revision": "test-revision",
                "files": {name: entry for name in FILES}}
    (destination / "repository_metadata.json").write_text(json.dumps(metadata))

    def unexpected_download(*args, **kwargs):
        raise AssertionError("Valid files must not be downloaded again")

    monkeypatch.setattr(huggingface_hub, "snapshot_download", unexpected_download)
    result = install(destination, tmp_path / "cache")
    assert result["downloaded_files"] == []
    assert result["verified"]
