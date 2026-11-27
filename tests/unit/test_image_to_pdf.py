from pathlib import Path

import fitz
from PIL import Image

from image_to_pdf import convert


def test_convert_valid_image_to_pdf(tmp_path: Path):
    source = tmp_path / "scan.jpg"
    output = tmp_path / "scan.pdf"
    Image.new("RGB", (4, 6), "white").save(source, "JPEG")

    result = convert([str(source)], str(output))

    assert result["pages"] == 1
    assert result["warnings"] == []
    with fitz.open(output) as document:
        assert document.page_count == 1


def test_convert_corrupt_image_returns_error_without_partial_pdf(tmp_path: Path):
    source = tmp_path / "broken.jpg"
    source.write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01broken")
    output = tmp_path / "broken.pdf"

    result = convert([str(source)], str(output))

    assert "error" in result
    assert result["warnings"]
    assert not output.exists()
    assert list(tmp_path.glob("*.tmp")) == []


def test_convert_batch_keeps_valid_pages_and_preserves_existing_output_on_total_failure(tmp_path: Path):
    valid = tmp_path / "valid.png"
    broken = tmp_path / "broken.jpg"
    Image.new("RGB", (3, 3), "white").save(valid, "PNG")
    broken.write_bytes(b"not-an-image")
    output = tmp_path / "batch.pdf"

    partial = convert([str(broken), str(valid)], str(output))
    assert partial["pages"] == 1
    assert len(partial["warnings"]) == 1
    assert output.is_file()

    previous = output.read_bytes()
    failed = convert([str(broken)], str(output))
    assert "error" in failed
    assert output.read_bytes() == previous
