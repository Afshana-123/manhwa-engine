import io
import json
import zipfile
from pathlib import Path
from unittest.mock import patch

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.core.runtime import startup
from app.database.models import Episode
from app.engines.source.importer import prepare, run_import
from app.engines.source.options import ImportOptions
from app.engines.source.safety import ImportFailure, digest, natural_key
from app.main import create_app


def image_bytes(format="PNG", color="red", size=(60, 90)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format)
    return buffer.getvalue()


@pytest.fixture
def runtime(tmp_path):
    with startup(tmp_path) as value:
        yield value


def import_file(runtime, source, **options):
    task = prepare(runtime, [source], options=ImportOptions(min_free_mb=0, **options))
    return run_import(runtime, task["episode_id"])


@pytest.mark.parametrize("extension,format", [
    ("jpg", "JPEG"), ("jpeg", "JPEG"), ("png", "PNG"), ("webp", "WEBP"),
    ("bmp", "BMP"), ("tif", "TIFF"), ("tiff", "TIFF"),
])
def test_formats(runtime, tmp_path, extension, format):
    path = tmp_path / f"image.{extension}"
    path.write_bytes(image_bytes(format))
    before = digest(path)
    result = import_file(runtime, path)
    assert result["valid_pages"] == 1
    manifest = json.loads((Path(result["output"]) / "metadata/manifest.json").read_text())
    extracted = Path(result["output"]) / manifest["pages"][0]["extracted_path"]
    assert digest(extracted) == before == digest(path)


def test_directory_duplicates_and_corruption(runtime, tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    (source / "nested").mkdir()
    for name, color in [("page10.png", "red"), ("page2.png", "blue"), ("page1.png", "red")]:
        (source / name).write_bytes(image_bytes(color=color))
    (source / "nested/bad.jpg").write_bytes(b"broken")
    (source / "empty.png").touch()
    (source / "ignore.txt").write_text("unsupported")
    result = import_file(runtime, source)
    assert result["valid_pages"] == 3
    assert result["duplicates"] == 1
    assert result["invalid_files"] == 2
    assert result["unsupported_files"] == 1
    workspace = Path(result["output"])
    assert len(list((workspace / "extracted/pages").iterdir())) == 2
    assert not (workspace / "temporary").exists()
    manifest = json.loads((workspace / "metadata/manifest.json").read_text())
    valid = [p for p in manifest["pages"] if p["validation_status"] == "valid"]
    assert [p["original_filename"] for p in valid] == ["page1.png", "page2.png", "page10.png"]
    with Session(runtime.engine) as session:
        assert session.get(Episode, result["episode_id"]).import_data["status"] == "completed_with_warnings"


@pytest.mark.parametrize("names", [
    ["page10.jpg", "page2.jpg", "page1.jpg"],
    ["010.jpg", "002.jpg", "001.jpg"],
    ["chapter_2_page_1.jpg", "chapter_1_page_2.jpg", "chapter_1_page_1.jpg"],
])
def test_natural_order(names):
    assert sorted(names, key=natural_key) == list(reversed(names))


@pytest.mark.parametrize("suffix", ["zip", "cbz"])
def test_archive(runtime, tmp_path, suffix):
    path = tmp_path / f"comic.{suffix}"
    with zipfile.ZipFile(path, "w") as archive:
        for number in (10, 2, 1):
            archive.writestr(f"chapter/page{number}.png", image_bytes(color=(number, 0, 0)))
        archive.writestr("__MACOSX/file.txt", "metadata")
    result = import_file(runtime, path)
    assert result["valid_pages"] == 3
    manifest = json.loads((Path(result["output"]) / "metadata/manifest.json").read_text())
    assert [p["source_path"] for p in manifest["pages"]] == [
        "chapter/page1.png", "chapter/page2.png", "chapter/page10.png",
    ]


@pytest.mark.parametrize("name", ["../escape.png", "/escape.png", "C:/escape.png", "a/../../bad.png"])
def test_zip_slip(runtime, tmp_path, name):
    source = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr(name, image_bytes())
    result = import_file(runtime, source)
    assert result["status"] == "failed"
    assert not (tmp_path / "escape.png").exists()
    assert not (Path(result["output"]) / "temporary").exists()


def test_archive_limits(runtime, tmp_path):
    source = tmp_path / "nested.zip"
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as archive:
        archive.writestr("page.png", image_bytes())
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("inner.zip", inner.getvalue())
    assert import_file(runtime, source, max_archive_depth=0)["status"] == "failed"
    assert import_file(runtime, source, max_files=1)["status"] == "failed"
    assert import_file(runtime, source)["valid_pages"] == 1


@pytest.mark.parametrize("suffix,content", [("zip", b"bad"), ("pdf", b"bad"), ("png", b"")])
def test_invalid_inputs(runtime, tmp_path, suffix, content):
    path = tmp_path / f"invalid.{suffix}"
    path.write_bytes(content)
    assert import_file(runtime, path)["status"] == "failed"


def test_empty_archive_and_unsupported(runtime, tmp_path):
    path = tmp_path / "empty.zip"
    with zipfile.ZipFile(path, "w"):
        pass
    assert import_file(runtime, path)["status"] == "failed"
    unsupported = tmp_path / "file.txt"
    unsupported.write_text("data")
    with pytest.raises(ImportFailure):
        prepare(runtime, [unsupported])


def test_pdf(runtime, tmp_path):
    source = tmp_path / "comic.pdf"
    with pymupdf.open() as document:
        page = document.new_page(width=60, height=90)
        page.insert_image(page.rect, stream=image_bytes())
        page = document.new_page(width=120, height=90)
        page.insert_text((10, 30), "Synthetic comic")
        document.new_page(width=60, height=90)
        document.save(source)
    result = import_file(runtime, source)
    assert result["valid_pages"] == 3
    manifest = json.loads((Path(result["output"]) / "metadata/manifest.json").read_text())
    assert [p["pdf_page"] for p in manifest["pages"]] == [1, 2, 3]
    assert manifest["pages"][0]["method"] == "pdf_embedded"
    assert manifest["pages"][1]["method"] == "pdf_render"
    assert manifest["pages"][2]["blank"]


def test_exif_and_dimensions(runtime, tmp_path):
    source = tmp_path / "oriented.jpg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (90, 60), "red").save(source, exif=exif)
    result = import_file(runtime, source)
    manifest = json.loads((Path(result["output"]) / "metadata/manifest.json").read_text())
    assert manifest["pages"][0]["orientation"] == "landscape"
    assert manifest["pages"][0]["display_orientation"] == "portrait"
    assert import_file(runtime, source, max_pixels=100)["status"] == "failed"


def test_interruption_and_existing_workspace(runtime, tmp_path):
    source = tmp_path / "page.png"
    source.write_bytes(image_bytes())
    first = import_file(runtime, source)
    with patch("app.engines.source.importer.inspect_image", side_effect=RuntimeError("interrupt")):
        second = import_file(runtime, source)
    assert second["status"] == "failed"
    assert first["output"] != second["output"]
    assert Path(first["output"], "metadata/manifest.json").is_file()
    assert not Path(second["output"], "temporary").exists()
    assert len(list(Path(second["output"], "source").iterdir())) == 1


def test_api_import_and_reprocess(tmp_path, monkeypatch):
    monkeypatch.setenv("MANHWA_LLM__PROVIDER", "disabled")
    with TestClient(create_app(tmp_path)) as client:
        inbox = tmp_path / "projects/inbox"
        inbox.mkdir()
        (inbox / "page.png").write_bytes(image_bytes())
        assert client.post("/projects/import", json={"sources": ["../outside.png"]}).status_code == 422
        response = client.post("/projects/import", json={"sources": ["page.png"]})
        assert response.status_code == 202
        ids = response.json()
        episode = ids["episode_id"]
        project = ids["project_id"]
        assert client.get(f"/episodes/{episode}").json()["status"] == "completed"
        assert client.get(f"/projects/{project}").status_code == 200
        assert len(client.get(f"/projects/{project}/episodes").json()) == 1
        assert client.get(f"/episodes/{episode}/manifest").json()["schema_version"] == "1.0"
        assert client.get(f"/episodes/{episode}/report").json()["valid_pages"] == 1
        reprocessed = client.post(f"/episodes/{episode}/reprocess").json()
        assert reprocessed["episode_id"] != episode
        assert client.get(f"/episodes/{reprocessed['episode_id']}").json()["status"] == "completed"


def test_multiple_sources_and_duplicate_policies(runtime, tmp_path):
    first = tmp_path / "a/page.png"
    second = tmp_path / "b/page.png"
    first.parent.mkdir()
    second.parent.mkdir()
    first.write_bytes(image_bytes(color="blue"))
    second.write_bytes(image_bytes(color="red"))
    task = prepare(runtime, [second, first, second], options=ImportOptions(duplicate_policy="keep"))
    result = run_import(runtime, task["episode_id"])
    assert result["valid_pages"] == 3 and result["duplicates"] == 1
    manifest = json.loads((Path(result["output"]) / "metadata/manifest.json").read_text())
    assert manifest["pages"][0]["sha256"] == digest(second)
    assert len(list(Path(result["output"], "extracted/pages").iterdir())) == 3


def test_oversized_and_special_archive_entries(runtime, tmp_path):
    source = tmp_path / "oversized.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("page.png", b"x" * (2 * 1024**2))
    assert import_file(runtime, source, max_file_size_mb=1)["status"] == "failed"
    source = tmp_path / "symlink.zip"
    with zipfile.ZipFile(source, "w") as archive:
        entry = zipfile.ZipInfo("link.png")
        entry.create_system = 3
        entry.external_attr = 0o120777 << 16
        archive.writestr(entry, "target")
    assert import_file(runtime, source)["status"] == "failed"


def test_repeated_archive_names(runtime, tmp_path):
    source = tmp_path / "repeated.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("page.png", image_bytes(color="red"))
        with pytest.warns(UserWarning):
            archive.writestr("page.png", image_bytes(color="blue"))
    result = import_file(runtime, source)
    assert result["valid_pages"] == 2 and result["duplicates"] == 0
    assert "Repeated archive filename" in result["warnings"][0]


def test_encrypted_pdf(runtime, tmp_path):
    source = tmp_path / "encrypted.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.save(source, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="secret")
    assert import_file(runtime, source)["status"] == "failed"


def test_low_disk_and_finalization_failure(runtime, tmp_path):
    source = tmp_path / "page.png"
    source.write_bytes(image_bytes())
    with patch("app.engines.source.safety.shutil.disk_usage") as usage:
        usage.return_value.free = 0
        result = import_file(runtime, source)
    assert result["status"] == "failed"
    task = prepare(runtime, [source])
    with (
        patch("app.engines.source.importer.write_json", side_effect=OSError("disk failure")),
        pytest.raises(OSError),
    ):
        run_import(runtime, task["episode_id"])
    with Session(runtime.engine) as session:
        assert session.get(Episode, task["episode_id"]).import_data["status"] == "failed"


def test_cli_import(tmp_path):
    import subprocess
    import sys

    source = tmp_path / "page.png"
    source.write_bytes(image_bytes())
    overlay = tmp_path / "config.yaml"
    overlay.write_text("paths:\n  database: " + (tmp_path / "cli.db").as_posix() + "\n")
    result = subprocess.run([
        sys.executable, "main.py", "--project-config", str(overlay), "import",
        "--source", str(source), "--output-dir", str(tmp_path / "output"),
    ], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["valid_pages"] == 1
