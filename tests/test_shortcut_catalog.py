import json
from pathlib import Path

import pytest

from shortcut_catalog import MAX_MANIFEST_BYTES, describe_manifest, list_catalog, load_manifest


def minimal_manifest(kind="resource"):
    return {
        "aglnk": "2.0",
        "id": "sha256:unverified-fixture",
        "name": "test.fixture",
        "kind": kind,
        "target": {"uri": "inline:", "resolver": "inline", "data": {"text": "hello"}},
    }


def write_manifest(path: Path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_metadata_only_summary(tmp_path: Path):
    path = write_manifest(tmp_path / "fixture.aglnk", minimal_manifest())
    result = describe_manifest(path)
    assert result["status"] == "UNTRUSTED_METADATA_ONLY"
    assert result["execution_enabled"] is False
    assert result["resolution_enabled"] is False
    assert result["signature_verified"] is False


def test_executable_kind_rejected(tmp_path: Path):
    path = write_manifest(tmp_path / "exec.aglnk", minimal_manifest("executable"))
    with pytest.raises(ValueError, match="executable"):
        load_manifest(path)


def test_wrong_extension_rejected(tmp_path: Path):
    path = write_manifest(tmp_path / "fixture.json", minimal_manifest())
    with pytest.raises(ValueError, match="extension"):
        load_manifest(path)


@pytest.mark.parametrize("capability_field", ["required", "optional", "denied"])
def test_any_capability_bearing_manifest_rejected(tmp_path: Path, capability_field: str):
    data = minimal_manifest()
    data["capabilities"] = {capability_field: ["fs.read:/"]}
    path = write_manifest(tmp_path / f"{capability_field}.aglnk", data)
    with pytest.raises(ValueError, match="capability-bearing"):
        load_manifest(path)


def test_oversized_manifest_rejected_before_full_read(tmp_path: Path):
    path = tmp_path / "large.aglnk"
    path.write_bytes(b" " * (MAX_MANIFEST_BYTES + 1))
    with pytest.raises(ValueError, match="exceeds"):
        load_manifest(path)


def test_symlink_manifest_rejected(tmp_path: Path):
    target = write_manifest(tmp_path / "target.aglnk", minimal_manifest())
    link = tmp_path / "link.aglnk"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable on this platform")
    with pytest.raises(OSError):
        load_manifest(link)


def test_non_object_json_rejected(tmp_path: Path):
    path = tmp_path / "array.aglnk"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="root"):
        load_manifest(path)


def test_catalog_lists_valid_and_rejected_entries_without_execution(tmp_path: Path):
    write_manifest(tmp_path / "valid.aglnk", minimal_manifest())
    (tmp_path / "invalid.aglnk").write_text("{", encoding="utf-8")
    entries = list_catalog(tmp_path)
    assert len(entries) == 2
    by_name = {entry["filename"]: entry for entry in entries}
    assert by_name["valid.aglnk"]["status"] == "UNTRUSTED_METADATA_ONLY"
    assert by_name["valid.aglnk"]["execution_enabled"] is False
    assert by_name["valid.aglnk"]["resolution_enabled"] is False
    assert by_name["invalid.aglnk"]["status"] == "REJECTED_METADATA"
    assert by_name["invalid.aglnk"]["execution_enabled"] is False


def test_catalog_rejects_symlink_directory(tmp_path: Path):
    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(real, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("directory symlinks unavailable on this platform")
    with pytest.raises(ValueError, match="real directory"):
        list_catalog(alias)
