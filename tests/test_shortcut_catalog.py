import json
from pathlib import Path

import pytest

from shortcut_catalog import describe_manifest, load_manifest


def minimal_manifest(kind="resource"):
    return {
        "aglnk": "2.0",
        "id": "sha256:unverified-fixture",
        "name": "test.fixture",
        "kind": kind,
        "target": {"uri": "inline:", "resolver": "inline", "data": {"text": "hello"}},
    }


def test_metadata_only_summary(tmp_path: Path):
    path = tmp_path / "fixture.aglnk"
    path.write_text(json.dumps(minimal_manifest()), encoding="utf-8")
    result = describe_manifest(path)
    assert result["status"] == "UNTRUSTED_METADATA_ONLY"
    assert result["execution_enabled"] is False
    assert result["resolution_enabled"] is False
    assert result["signature_verified"] is False


def test_executable_kind_rejected(tmp_path: Path):
    path = tmp_path / "exec.aglnk"
    path.write_text(json.dumps(minimal_manifest("executable")), encoding="utf-8")
    with pytest.raises(ValueError, match="executable"):
        load_manifest(path)


def test_wrong_extension_rejected(tmp_path: Path):
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps(minimal_manifest()), encoding="utf-8")
    with pytest.raises(ValueError, match="extension"):
        load_manifest(path)


def test_capability_bearing_manifest_rejected(tmp_path: Path):
    data = minimal_manifest()
    data["capabilities"] = {"required": ["fs.read:/"], "optional": [], "denied": []}
    path = tmp_path / "caps.aglnk"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="capability"):
        load_manifest(path)
