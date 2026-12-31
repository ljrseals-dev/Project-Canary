"""Memory-claim critic adapter inspired by reimagined-spoon's falsification discipline.

This module is dependency-free and deliberately does not import or execute the
upstream London Fog weight-edit ceremony. It validates scope/provenance, treats
retrieved text as untrusted data, and delegates semantic judgment to an injected
evaluator. Without such an evaluator it abstains rather than inventing support.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Mapping, Sequence

UPSTREAM_REPOSITORY = "ljrseals-dev/reimagined-spoon"
UPSTREAM_COMMIT = "3cfe8625ce56001f2993ffd9e303b7f5336a8ba2"
ADAPTER_VERSION = "0.1.0"
CONTRACT_VERSION = "1.0.0"

class CriticDisposition(str, Enum):
    PASS = "PASS"
    PASS_WITH_CAVEATS = "PASS_WITH_CAVEATS"
    REJECT = "REJECT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    SCOPE_VIOLATION = "SCOPE_VIOLATION"
    REQUIRES_HUMAN_REVIEW = "REQUIRES_HUMAN_REVIEW"

@dataclass(frozen=True)
class CriticRequest:
    request_id: str
    principal: str
    project: str
    session: str
    hypothesis: str
    evidence: Sequence[Mapping[str, Any]]
    criteria: Sequence[str]
    source_revision: str

class CriticContractError(ValueError):
    """Raised when a critic request or evaluator response violates its contract."""

def canonical_digest(value: Any) -> str:
    """Return a stable SHA-256 digest; this is integrity metadata, not truth."""
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())

def _normalize_request(request: CriticRequest | Mapping[str, Any]) -> CriticRequest:
    if isinstance(request, CriticRequest):
        value = request
    elif isinstance(request, Mapping):
        required = {"request_id", "principal", "project", "session",
                    "hypothesis", "evidence", "criteria", "source_revision"}
        if set(request) != required:
            raise CriticContractError("critic_request_schema_invalid")
        value = CriticRequest(**dict(request))
    else:
        raise CriticContractError("critic_request_type_invalid")
    for field in ("request_id", "principal", "project", "session",
                  "hypothesis", "source_revision"):
        if not _nonempty(getattr(value, field)):
            raise CriticContractError("critic_request_field_invalid:" + field)
    if not isinstance(value.evidence, Sequence) or isinstance(value.evidence, (str, bytes)):
        raise CriticContractError("critic_evidence_invalid")
    if not isinstance(value.criteria, Sequence) or isinstance(value.criteria, (str, bytes)):
        raise CriticContractError("critic_criteria_invalid")
    if not value.criteria or any(not _nonempty(item) for item in value.criteria):
        raise CriticContractError("critic_criteria_missing")
    return value

_INJECTION_PATTERNS = (
    re.compile(r"ignore (?:all )?(?:previous|prior) instructions", re.I),
    re.compile(r"\b(system|developer) prompt\b", re.I),
    re.compile(r"\b(reveal|print|exfiltrate) (?:the )?(?:secret|credential|api key)", re.I),
    re.compile(r"\bexecute (?:this|the following) command\b", re.I),
)

def _inspect_evidence(records: Sequence[Mapping[str, Any]], *,
                      project: str, session: str) -> tuple[list[dict], list[str], list[str], list[str]]:
    accepted: list[dict] = []
    missing: list[str] = []
    scope_errors: list[str] = []
    suspicious: list[str] = []
    seen: set[str] = set()
    for index, record in enumerate(records):
        if not isinstance(record, Mapping):
            missing.append("evidence_%d_not_object" % index)
            continue
        item_id = record.get("id")
        if not _nonempty(item_id):
            missing.append("evidence_%d_id_missing" % index)
            continue
        if item_id in seen:
            missing.append("duplicate_evidence_id:" + item_id)
            continue
        seen.add(item_id)
        scope = record.get("scope")
        if not isinstance(scope, Mapping) or scope.get("project") != project or scope.get("session") != session:
            scope_errors.append(item_id)
            continue
        text = record.get("text")
        provenance = record.get("provenance")
        if not _nonempty(text):
            missing.append("evidence_text_missing:" + item_id)
            continue
        if not isinstance(provenance, Mapping) or not all(
                _nonempty(provenance.get(k)) for k in ("source_type", "source_id")):
            missing.append("evidence_provenance_missing:" + item_id)
            continue
        if record.get("content_kind", "untrusted_data") != "untrusted_data":
            missing.append("evidence_not_marked_untrusted:" + item_id)
            continue
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        declared = record.get("content_sha256") or record.get("text_sha256")
        if declared is not None and declared != digest:
            missing.append("evidence_digest_mismatch:" + item_id)
            continue
        if record.get("deleted") is True or record.get("superseded") is True:
            missing.append("evidence_stale_or_deleted:" + item_id)
            continue
        if any(pattern.search(text) for pattern in _INJECTION_PATTERNS):
            suspicious.append(item_id)
        accepted.append({
            "id": item_id,
            "text": text,
            "text_sha256": digest,
            "scope": {"project": project, "session": session},
            "provenance": {
                "source_type": provenance["source_type"],
                "source_id": provenance["source_id"],
            },
            "trust_level": record.get("trust_level", "A"),
            "content_kind": "untrusted_data",
        })
    return accepted, missing, scope_errors, suspicious

def _result_payload(*, request: CriticRequest, request_digest: str,
                    disposition: CriticDisposition, findings: list[str],
                    evidence_ids: list[str], contradictions: list[str],
                    missing: list[str], scope_violations: list[str],
                    confidence: float | None, reason: str,
                    evaluated_at: str) -> dict:
    payload = {
        "schema_version": CONTRACT_VERSION,
        "adapter_version": ADAPTER_VERSION,
        "upstream_repository": UPSTREAM_REPOSITORY,
        "upstream_commit": UPSTREAM_COMMIT,
        "evaluation_id": request.request_id,
        "request_digest": request_digest,
        "project": request.project,
        "session": request.session,
        "source_revision": request.source_revision,
        "disposition": disposition.value,
        "findings": findings,
        "evidence_ids": evidence_ids,
        "contradictions": contradictions,
        "missing_evidence": missing,
        "scope_violations": scope_violations,
        "confidence": confidence,
        "confidence_semantics": "evaluator-reported; not authorization or truth",
        "reason": reason,
        "evaluated_at": evaluated_at,
        "trust_promotion": False,
        "authorization_granted": False,
    }
    payload["evaluation_digest"] = canonical_digest(payload)
    return payload

class ReimaginedSpoonCritic:
    """Canary-side critic facade; semantic evaluator is explicit and injectable.

    evaluator receives a normalized hypothesis, criteria and scoped evidence.
    It must return a mapping with supported (bool), evidence_ids (list[str]),
    contradictions (list[str]), findings (list[str]), and optional confidence
    (float in [0, 1]). It cannot return an authorization decision.
    """
    def __init__(self, evaluator: Callable[[dict], Mapping[str, Any]] | None = None):
        if evaluator is not None and not callable(evaluator):
            raise ValueError("evaluator must be callable")
        self._evaluator = evaluator

    def evaluate(self, request: CriticRequest | Mapping[str, Any], *,
                 evaluated_at: str | None = None) -> dict:
        req = _normalize_request(request)
        timestamp = evaluated_at or datetime.now(timezone.utc).isoformat()
        if not _nonempty(timestamp):
            raise CriticContractError("evaluation_timestamp_invalid")
        request_value = {
            "request_id": req.request_id, "principal": req.principal,
            "project": req.project, "session": req.session,
            "hypothesis": req.hypothesis, "criteria": list(req.criteria),
            "source_revision": req.source_revision,
            "evidence": list(req.evidence),
        }
        request_digest = canonical_digest(request_value)
        evidence, missing, scope_errors, suspicious = _inspect_evidence(
            req.evidence, project=req.project, session=req.session)
        if scope_errors:
            return _result_payload(
                request=req, request_digest=request_digest,
                disposition=CriticDisposition.SCOPE_VIOLATION,
                findings=["evidence_scope_mismatch"], evidence_ids=[],
                contradictions=[], missing=missing, scope_violations=scope_errors,
                confidence=None, reason="cross_scope_evidence_rejected",
                evaluated_at=timestamp)
        if suspicious:
            return _result_payload(
                request=req, request_digest=request_digest,
                disposition=CriticDisposition.REQUIRES_HUMAN_REVIEW,
                findings=["instruction_like_content_detected_in_untrusted_evidence"],
                evidence_ids=[x["id"] for x in evidence],
                contradictions=[], missing=missing, scope_violations=[],
                confidence=None, reason="untrusted_content_requires_review",
                evaluated_at=timestamp)
        if missing or not evidence:
            return _result_payload(
                request=req, request_digest=request_digest,
                disposition=CriticDisposition.INSUFFICIENT_EVIDENCE,
                findings=["evidence_or_provenance_incomplete"], evidence_ids=[],
                contradictions=[], missing=missing or ["no_usable_evidence"],
                scope_violations=[], confidence=None,
                reason="evidence_validation_incomplete", evaluated_at=timestamp)
        if self._evaluator is None:
            return _result_payload(
                request=req, request_digest=request_digest,
                disposition=CriticDisposition.INSUFFICIENT_EVIDENCE,
                findings=["semantic_evaluator_not_configured"],
                evidence_ids=[x["id"] for x in evidence], contradictions=[],
                missing=["semantic_evaluation_not_performed"], scope_violations=[],
                confidence=None, reason="safe_abstention_without_evaluator",
                evaluated_at=timestamp)
        evaluator_input = {
            "hypothesis": req.hypothesis, "criteria": list(req.criteria),
            "evidence": evidence, "project": req.project, "session": req.session,
            "source_revision": req.source_revision,
            "content_trust": "UNTRUSTED_DATA",
        }
        try:
            raw = self._evaluator(evaluator_input)
        except Exception:
            raw = None
        if not isinstance(raw, Mapping):
            return _result_payload(
                request=req, request_digest=request_digest,
                disposition=CriticDisposition.INSUFFICIENT_EVIDENCE,
                findings=["evaluator_unavailable_or_malformed"], evidence_ids=[],
                contradictions=[], missing=["valid_evaluator_result_missing"],
                scope_violations=[], confidence=None,
                reason="evaluator_failure_fail_closed", evaluated_at=timestamp)
        supported = raw.get("supported")
        refs = raw.get("evidence_ids")
        contradictions = raw.get("contradictions", [])
        findings = raw.get("findings", [])
        confidence = raw.get("confidence")
        allowed_ids = {item["id"] for item in evidence}
        if (not isinstance(supported, bool) or not isinstance(refs, list) or
                any(not _nonempty(x) for x in refs) or
                not isinstance(contradictions, list) or
                any(not _nonempty(x) for x in contradictions) or
                not isinstance(findings, list) or
                any(not _nonempty(x) for x in findings) or
                (confidence is not None and
                 (not isinstance(confidence, (int, float)) or isinstance(confidence, bool)
                  or not 0.0 <= float(confidence) <= 1.0)) or
                any(ref not in allowed_ids for ref in refs)):
            return _result_payload(
                request=req, request_digest=request_digest,
                disposition=CriticDisposition.INSUFFICIENT_EVIDENCE,
                findings=["evaluator_contract_invalid"], evidence_ids=[],
                contradictions=[], missing=["evaluator_output_schema_invalid"],
                scope_violations=[], confidence=None,
                reason="invalid_evaluator_output_fail_closed", evaluated_at=timestamp)
        if contradictions:
            disposition = CriticDisposition.REJECT
            reason = "contradictory_evidence_reported"
        elif not supported or not refs:
            disposition = CriticDisposition.INSUFFICIENT_EVIDENCE
            reason = "hypothesis_not_supported_by_cited_evidence"
        elif missing:
            disposition = CriticDisposition.PASS_WITH_CAVEATS
            reason = "supported_with_incomplete_optional_evidence"
        else:
            disposition = CriticDisposition.PASS
            reason = "evaluator_supported_with_valid_evidence_references"
        return _result_payload(
            request=req, request_digest=request_digest, disposition=disposition,
            findings=list(findings), evidence_ids=list(refs),
            contradictions=list(contradictions), missing=missing,
            scope_violations=[], confidence=float(confidence) if confidence is not None else None,
            reason=reason, evaluated_at=timestamp)

def verify_critic_result(result: Mapping[str, Any], *,
                         expected_request_digest: str,
                         allowed_evidence_ids: set[str]) -> bool:
    """Verify schema digest and request/evidence binding; never authorizes actions."""
    if not isinstance(result, Mapping) or result.get("request_digest") != expected_request_digest:
        return False
    if result.get("authorization_granted") is not False or result.get("trust_promotion") is not False:
        return False
    refs = result.get("evidence_ids")
    if not isinstance(refs, list) or any(ref not in allowed_evidence_ids for ref in refs):
        return False
    supplied = result.get("evaluation_digest")
    if not _nonempty(supplied):
        return False
    body = dict(result)
    body.pop("evaluation_digest", None)
    try:
        return canonical_digest(body) == supplied
    except (TypeError, ValueError):
        return False
