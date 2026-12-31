"""Deterministic contracts for the Agentic OS kernel foundation.

This module is deliberately dependency-free. It provides policy primitives;
it does not claim to authenticate a human approver unless a trusted signature
verifier is supplied by the deployment.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Callable, Iterable

TRUST_STATES = {"UNREGISTERED", "UNTRUSTED", "GATED", "VERIFIED", "REVOKED"}
TRUST_LEVELS = {"A": 0, "T": 1, "U": 2}
PROCESS_TYPES = {"research", "analysis", "assistance"}
PRIVILEGED_CLASSES = {"mutating", "external", "privileged", "high_impact"}


def assess_trust(manifest: dict, root: str | Path = ".") -> dict:
    """Assess the four-artifact trust test; missing/stale evidence never passes."""
    root = Path(root)
    owner = manifest.get("named_owner")
    prompt = manifest.get("prompt_spec_id")
    suite = manifest.get("eval_suite")
    record = manifest.get("eval_record")
    failures = []
    if not isinstance(owner, str) or not owner.strip() or owner == "UNASSIGNED":
        failures.append("named_owner_missing")
    if not isinstance(prompt, str) or not re.search(r"@\\d+\\.\\d+\\.\\d+$", prompt):
        failures.append("versioned_prompt_missing")
    if not isinstance(suite, str) or not suite.strip() or not (root / suite).is_file():
        failures.append("runnable_eval_suite_missing")
    if not isinstance(record, dict) or record.get("result") != "PASS":
        failures.append("passing_eval_record_missing")
    else:
        total = record.get("tests_total")
        passed = record.get("tests_passed")
        rate = record.get("pass_rate")
        if (not isinstance(total, int) or total <= 0 or
                not isinstance(passed, int) or passed != total or
                not isinstance(rate, (int, float)) or rate != 1.0 or
                record.get("prompt_spec_id") != prompt or
                record.get("suite") != suite or
                not record.get("source_revision")):
            failures.append("eval_record_stale_or_incomplete")
    return {"state": "VERIFIED" if not failures else "GATED",
            "failures": failures}


def validate_process(process_type: str, action_class: str) -> dict:
    """Classify operations; research and analysis are always read-only."""
    if process_type not in PROCESS_TYPES:
        return {"allowed": False, "reason": "unknown_process_type"}
    if process_type in {"research", "analysis"} and action_class != "read_only":
        return {"allowed": False, "reason": "non_assistance_mutation"}
    if process_type == "assistance" and action_class not in (
            {"read_only"} | PRIVILEGED_CLASSES):
        return {"allowed": False, "reason": "unknown_action_class"}
    return {"allowed": True,
            "approval_required": process_type == "assistance" and
            action_class in PRIVILEGED_CLASSES}


def verify_approval(approval: dict, request: dict, *,
                    signature_verifier: Callable[[dict], bool],
                    consumed_ids: set[str] | None = None,
                    now: float | None = None) -> dict:
    """Verify an approval bound to one exact request; fail closed by default."""
    consumed_ids = consumed_ids if consumed_ids is not None else set()
    now = time.time() if now is None else now
    required = ("approval_id", "request_id", "principal", "action", "target",
                "artifact_sha256", "expires_at", "approver", "signature")
    if any(not approval.get(k) for k in required):
        return {"allowed": False, "reason": "approval_incomplete"}
    if approval["approval_id"] in consumed_ids:
        return {"allowed": False, "reason": "approval_replayed"}
    for key in ("request_id", "principal", "action", "target", "artifact_sha256"):
        if approval.get(key) != request.get(key):
            return {"allowed": False, "reason": "approval_binding_mismatch"}
    if not isinstance(approval.get("expires_at"), (int, float)) or approval["expires_at"] <= now:
        return {"allowed": False, "reason": "approval_expired"}
    if approval.get("single_use") is not True:
        return {"allowed": False, "reason": "approval_not_single_use"}
    try:
        if not signature_verifier(approval):
            return {"allowed": False, "reason": "approval_signature_invalid"}
    except Exception:
        return {"allowed": False, "reason": "approval_signature_unverifiable"}
    consumed_ids.add(approval["approval_id"])
    return {"allowed": True, "reason": "approved"}


def _memory_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def extract_memory(content: str, *, source_type: str, source_id: str,
                   timestamp: str, project: str, session: str,
                   created_by: str) -> dict:
    """Operator 1: extract source-bound candidates; always trust level A."""
    if not all(isinstance(x, str) and x.strip() for x in
               (content, source_type, source_id, timestamp, project, session, created_by)):
        raise ValueError("memory content and provenance fields are required")
    return {"content": content, "trust_level": "A",
            "provenance": {"source_type": source_type, "source_id": source_id,
                           "timestamp": timestamp, "created_by": created_by},
            "scope": {"project": project, "session": session},
            "content_sha256": _memory_hash(content), "verification": "pending"}


def coarsen_memory(records: Iterable[dict]) -> list[dict]:
    """Operator 2: validate integrity and deduplicate without trust promotion."""
    result = []
    seen = set()
    for record in records:
        content = record.get("content")
        if not isinstance(content, str) or record.get("content_sha256") != _memory_hash(content):
            raise ValueError("memory integrity check failed")
        if record.get("trust_level") not in TRUST_LEVELS:
            raise ValueError("unknown memory trust level")
        if not record.get("provenance") or not record.get("scope"):
            raise ValueError("memory provenance or scope missing")
        key = (record["content_sha256"], json.dumps(record["scope"], sort_keys=True))
        if key not in seen:
            result.append(dict(record))
            seen.add(key)
    return result


def traverse_memory(records: Iterable[dict], *, project: str, session: str,
                    minimum_trust: str = "A") -> list[dict]:
    """Operator 3: retrieve only intact records in the exact requested scope."""
    if minimum_trust not in TRUST_LEVELS:
        raise ValueError("unknown minimum trust level")
    selected = []
    for record in records:
        content = record.get("content")
        if record.get("content_sha256") != _memory_hash(content if isinstance(content, str) else ""):
            raise ValueError("memory integrity check failed")
        if record.get("scope") != {"project": project, "session": session}:
            continue
        level = record.get("trust_level")
        if level not in TRUST_LEVELS:
            raise ValueError("unknown memory trust level")
        if TRUST_LEVELS[level] >= TRUST_LEVELS[minimum_trust]:
            selected.append(dict(record))
    return selected
