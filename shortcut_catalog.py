#!/usr/bin/env python3
"""Safe, metadata-only intake for Agentic Shortcut manifests.

This module deliberately does not resolve URIs, fetch network content, expand
workflows, grant capabilities, or execute targets. Schema validation is not
signature or trust validation.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from aglnk import AgentLink

MAX_MANIFEST_BYTES = 1_048_576
EXECUTABLE_KINDS = {"executable"}


def load_manifest(path: str | Path) -> AgentLink:
    """Load a local .aglnk manifest as untrusted metadata only."""
    source = Path(path)
    if source.suffix != ".aglnk":
        raise ValueError("manifest must use the .aglnk extension")
    if source.is_symlink() or not source.is_file():
        raise ValueError("manifest must be a regular, non-symlink file")
    size = source.stat().st_size
    if size > MAX_MANIFEST_BYTES:
        raise ValueError(f"manifest exceeds {MAX_MANIFEST_BYTES} bytes")
    raw: Any = json.loads(source.read_text(encoding="utf-8"))
    link = AgentLink.from_dict(raw)
    if link.kind in EXECUTABLE_KINDS:
        raise ValueError("executable .aglnk targets are not accepted by Project Canary")
    if link.capabilities.required or link.capabilities.optional:
        raise ValueError("capability-bearing manifests are catalog-only and are rejected")
    return link


def describe_manifest(path: str | Path) -> dict[str, Any]:
    """Return a safe summary; never resolve or expand the referenced target."""
    link = load_manifest(path)
    return {
        "id": link.id,
        "name": link.name,
        "kind": link.kind,
        "target_uri": link.target.uri,
        "expansion_mode": link.expansion.mode,
        "required_capabilities": [],
        "status": "UNTRUSTED_METADATA_ONLY",
        "execution_enabled": False,
        "resolution_enabled": False,
        "signature_verified": False,
    }
