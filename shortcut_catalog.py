#!/usr/bin/env python3
"""Safe, metadata-only intake for Agentic Shortcut manifests.

This module deliberately does not resolve URIs, fetch network content, expand
workflows, grant capabilities, or execute targets. Schema validation is not
signature or trust validation.
"""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

from aglnk import AgentLink

MAX_MANIFEST_BYTES = 1_048_576
EXECUTABLE_KINDS = {"executable"}


def _read_bounded_regular_file(source: Path) -> bytes:
    """Open without following symlinks and read at most MAX_MANIFEST_BYTES + 1."""
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise OSError("safe manifest intake requires O_NOFOLLOW support")
    flags = os.O_RDONLY | nofollow | getattr(os, "O_CLOEXEC", 0)
    fd = os.open(source, flags)
    try:
        metadata = os.fstat(fd)
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("manifest must be a regular, non-symlink file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(MAX_MANIFEST_BYTES + 1)
    finally:
        os.close(fd)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    return raw


def load_manifest(path: str | Path) -> AgentLink:
    """Load a local .aglnk manifest as untrusted metadata only."""
    source = Path(path)
    if source.suffix != ".aglnk":
        raise ValueError("manifest must use the .aglnk extension")
    raw = json.loads(_read_bounded_regular_file(source).decode("utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("manifest root must be a JSON object")
    link = AgentLink.from_dict(raw)
    if link.kind in EXECUTABLE_KINDS:
        raise ValueError("executable .aglnk targets are not accepted by Project Canary")
    capabilities = link.capabilities
    if capabilities.required or capabilities.optional or capabilities.denied:
        raise ValueError("capability-bearing manifests are rejected by the metadata-only catalog")
    return link


def describe_manifest(path: str | Path) -> dict[str, Any]:
    """Return a safe summary; never resolve or expand the referenced target."""
    link = load_manifest(path)
    return {
        "id": str(link.id)[:256],
        "name": str(link.name)[:256],
        "kind": str(link.kind)[:64],
        "target_uri": str(link.target.uri)[:2048],
        "expansion_mode": str(link.expansion.mode)[:128],
        "required_capabilities": [],
        "status": "UNTRUSTED_METADATA_ONLY",
        "execution_enabled": False,
        "resolution_enabled": False,
        "signature_verified": False,
    }



def list_catalog(directory: str | Path) -> list[dict[str, Any]]:
    """Describe local .aglnk files from one fixed catalog directory.

    The directory itself must be a real directory, not a symlink. Each entry
    is independently bounded and opened without following symlinks. Errors
    are reported as data; no target resolution or execution occurs.
    """
    root = Path(directory)
    metadata = root.lstat()
    if not stat.S_ISDIR(metadata.st_mode):
        raise ValueError("catalog path must be a real directory")
    results: list[dict[str, Any]] = []
    for source in sorted(root.glob("*.aglnk"), key=lambda item: item.name):
        try:
            item = describe_manifest(source)
            item["filename"] = source.name
            item["intake_error"] = None
        except Exception as exc:
            item = {
                "filename": source.name,
                "status": "REJECTED_METADATA",
                "intake_error": f"{type(exc).__name__}: {exc}"[:300],
                "execution_enabled": False,
                "resolution_enabled": False,
                "signature_verified": False,
            }
        results.append(item)
        if len(results) >= 100:
            break
    return results


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="List a local Agentic Shortcut metadata catalog")
    parser.add_argument("directory")
    args = parser.parse_args()
    print(json.dumps(list_catalog(args.directory), sort_keys=True))
