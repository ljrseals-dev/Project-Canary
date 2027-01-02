import json
import subprocess

import agentos


def test_catalog_endpoint_reports_missing_isolated_runtime(tmp_path, monkeypatch):
    monkeypatch.setattr(agentos, "DATA", str(tmp_path))
    result = agentos.shortcut_catalog()
    assert result == {
        "enabled": False,
        "status": "ISOLATED_CATALOG_RUNTIME_NOT_INSTALLED",
        "entries": [],
    }
    assert (tmp_path / "shortcuts").is_dir()


def test_catalog_endpoint_rejects_symlink_catalog_directory(tmp_path, monkeypatch):
    real = tmp_path / "real"
    real.mkdir()
    data = tmp_path / "data"
    data.mkdir()
    (data / "shortcuts").symlink_to(real, target_is_directory=True)
    monkeypatch.setattr(agentos, "DATA", str(data))
    result = agentos.shortcut_catalog()
    assert result["enabled"] is False
    assert result["status"] == "CATALOG_DIRECTORY_REJECTED"
    assert result["entries"] == []


def test_catalog_endpoint_uses_only_isolated_runtime_and_bounds_output(tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "shortcut-venv" / "bin").mkdir(parents=True)
    (data / "shortcut-venv" / "bin" / "python").write_text("#!/bin/sh\\n")
    monkeypatch.setattr(agentos, "DATA", str(data))
    monkeypatch.setattr(agentos, "HERE", str(tmp_path))
    seen = {}

    def fake_run(command, **kwargs):
        seen["command"] = command
        seen.update(kwargs)
        return subprocess.CompletedProcess(command, 0, stdout='[]', stderr='')

    monkeypatch.setattr(agentos.subprocess, "run", fake_run)
    result = agentos.shortcut_catalog()
    assert result == {"enabled": True, "status": "UNTRUSTED_METADATA_ONLY", "entries": []}
    assert seen["command"][0] == str(data / "shortcut-venv" / "bin" / "python")
    assert seen["command"][1] == str(tmp_path / "shortcut_catalog.py")
    assert seen["timeout"] == 8
    assert seen["env"]["PYTHONPATH"] == str(tmp_path)


def test_catalog_endpoint_rejects_oversized_subprocess_output(tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "shortcut-venv" / "bin").mkdir(parents=True)
    (data / "shortcut-venv" / "bin" / "python").write_text("#!/bin/sh\\n")
    monkeypatch.setattr(agentos, "DATA", str(data))

    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout="x" * 262145, stderr="")

    monkeypatch.setattr(agentos.subprocess, "run", fake_run)
    result = agentos.shortcut_catalog()
    assert result["enabled"] is False
    assert result["status"] == "CATALOG_READ_FAILED"
    assert "output limit" in result["error"]
