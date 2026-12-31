"""Native, dependency-free adapters for Project-Canary's critical harnesses.

Adapters are policy consumers/evaluators only. Project-Canary's kernel contract
remains the sole authorization authority. Imported content is always data.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping

import kernel_contract

CONTRACT_VERSION = "1.0.0"
ADAPTER_VERSION = "1.0.0"
UPSTREAM_PINS = {
    "agentic_os": ("e4d70e10391f0e191b80a0d500a128a5a001e6ad", "MIT"),
    "apple_cider": ("5a613ad596a0fb662323187a93a638e64ca7d3ab", "Apache-2.0"),
    "boy_scouts_agent_audit": ("2306d851d541845980abd431f0896f7668b36bfd", "MIT"),
    "sandbox_escape": ("960b5d8b8ed1300b3bdaf51659ce9f800ccd4ae9", "MIT"),
    "stackalign_harness": ("b1528a3705a107c1c4b3c4af9eb135338bc1f742", "MIT"),
    # Deliberately no pin/import/license enablement for Coding-agent.
}
DISABLED_EXECUTORS = {"coding-agent": "license_not_established"}

def canonical_digest(value: Any) -> str:
    """Hash canonical JSON bytes; integrity only, never authenticity or truth."""
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def _record(event: str, decision: str, reason: str, subject: str,
            details: Mapping[str, Any] | None = None) -> dict:
    body = {
        "schema_version": CONTRACT_VERSION, "adapter_version": ADAPTER_VERSION,
        "event": event, "decision": decision, "reason": reason,
        "subject": subject, "details": dict(details or {}),
    }
    body["record_sha256"] = canonical_digest(body)
    return body

@dataclass(frozen=True)
class AuthorizationRequest:
    adapter_id: str
    process_id: str
    process_type: str
    operation: str
    target_repository: str
    target_revision: str
    resource: str
    artifact_sha256: str
    trust_manifest: Mapping[str, Any] | None = None
    approval: Mapping[str, Any] | None = None
    request_id: str = ""

class AuthorizationAdapter:
    """Compatibility facade; it delegates all policy decisions to kernel_contract."""
    KNOWN_ADAPTERS = frozenset({"agentic_os"})
    KNOWN_OPERATIONS = frozenset({"read", "write", "execute", "external", "install", "delete"})
    def __init__(self, signature_verifier: Callable[[dict], bool] | None = None,
                 consumed_approval_ids: set[str] | None = None,
                 trust_verifier: Callable[[Mapping[str, Any]], bool] | None = None):
        self.signature_verifier = signature_verifier
        self.trust_verifier = trust_verifier
        self.consumed_approval_ids = consumed_approval_ids if consumed_approval_ids is not None else set()

    def authorize(self, request: AuthorizationRequest, *, now: float | None = None) -> dict:
        def deny(decision: str, reason: str) -> dict:
            return _record("authorization", decision, reason, request.process_id,
                           {"adapter_id": request.adapter_id, "operation": request.operation,
                            "target_repository": request.target_repository,
                            "target_revision": request.target_revision, "resource": request.resource})
        if request.adapter_id not in self.KNOWN_ADAPTERS:
            return deny("DENY", "unknown_adapter")
        if (not request.process_id or not request.process_type or
            request.operation not in self.KNOWN_OPERATIONS or
            not request.target_repository or not request.target_revision or
            not request.resource or not re.fullmatch(r"[0-9a-f]{64}", request.artifact_sha256 or "")):
            return deny("DENY", "malformed_or_unknown_request")
        action_class = "read_only" if request.operation == "read" else {
            "write": "mutating", "execute": "privileged", "external": "external",
            "install": "privileged", "delete": "high_impact",
        }[request.operation]
        process = kernel_contract.validate_process(request.process_type, action_class)
        if not process.get("allowed"):
            return deny("DENY", process.get("reason", "process_denied"))
        # Every operation requires a revision-bound trust manifest. Hashes alone do not
        # authenticate it; deployments must establish provenance before supplying it.
        if not isinstance(request.trust_manifest, Mapping):
            return deny("GATED", "trust_evidence_missing")
        manifest = dict(request.trust_manifest)
        if manifest.get("source_revision") != request.target_revision:
            return deny("DENY", "trust_revision_mismatch")
        if manifest.get("target_repository") != request.target_repository:
            return deny("DENY", "trust_target_mismatch")
        eval_record = manifest.get("eval_record")
        if not isinstance(eval_record, Mapping) or eval_record.get("source_revision") != request.target_revision:
            return deny("DENY", "verification_record_revision_mismatch")
        if self.trust_verifier is None:
            return deny("GATED", "trusted_evidence_verifier_missing")
        try:
            provenance_verified = self.trust_verifier(manifest) is True
        except Exception:
            provenance_verified = False
        if not provenance_verified:
            return deny("GATED", "trust_provenance_unverified")
        trust = kernel_contract.assess_trust(manifest)
        if trust["state"] != "VERIFIED":
            return deny("GATED", "trust_evidence_incomplete")
        if process.get("approval_required"):
            if not isinstance(request.approval, Mapping) or self.signature_verifier is None:
                return deny("GATED", "approval_or_trusted_verifier_missing")
            approval_request = {
                "request_id": request.request_id, "principal": request.process_id,
                "action": request.operation,
                "target": request.target_repository + "@" + request.target_revision + ":" + request.resource,
                "artifact_sha256": request.artifact_sha256,
            }
            verified = kernel_contract.verify_approval(
                dict(request.approval), approval_request,
                signature_verifier=self.signature_verifier,
                consumed_ids=self.consumed_approval_ids, now=now)
            if not verified.get("allowed"):
                return deny("DENY", verified.get("reason", "approval_denied"))
        return _record("authorization", "ALLOW", "kernel_contract_approved",
                       request.process_id, {"operation": request.operation,
                       "target_repository": request.target_repository,
                       "target_revision": request.target_revision, "resource": request.resource,
                       "artifact_sha256": request.artifact_sha256})

    def perform_if_allowed(self, request: AuthorizationRequest,
                           mutation: Callable[[], Any], *, now: float | None = None) -> dict:
        """Call mutation only after an ALLOW decision; DENY/GATED has no side effects."""
        decision = self.authorize(request, now=now)
        if decision["decision"] != "ALLOW":
            return decision
        result = mutation()
        decision["mutation_result"] = "completed"
        decision["result_sha256"] = canonical_digest(repr(result))
        decision["record_sha256"] = canonical_digest({k:v for k,v in decision.items() if k != "record_sha256"})
        return decision

class WorkOrderError(ValueError):
    pass

WORK_ORDER_FIELDS = {
    "schema_version", "work_order_id", "target_repository", "target_revision",
    "process_id", "process_type", "requested_capabilities", "requested_permissions",
    "evidence_artifacts", "execution_state", "completion_state", "payload",
}
WORK_ORDER_STATES = {"RECEIVED", "VALIDATED", "REJECTED", "RUNNING", "COMPLETE", "FAILED"}
COMPLETION_STATES = {"PENDING", "COMPLETE", "FAILED", "NOT_RUN"}

def ingest_work_order(value: Any, *, expected_repository: str,
                      expected_revision: str,
                      allowed_capabilities: Iterable[str] = (),
                      allowed_permissions: Iterable[str] = ()) -> dict:
    """Validate Apple Cider's versioned envelope. It never grants its own permissions."""
    if not isinstance(value, Mapping) or set(value) != WORK_ORDER_FIELDS:
        raise WorkOrderError("work_order_schema_invalid")
    if value.get("schema_version") != CONTRACT_VERSION:
        raise WorkOrderError("work_order_version_unsupported")
    for key in ("work_order_id", "target_repository", "target_revision", "process_id", "process_type"):
        if not isinstance(value.get(key), str) or not value[key].strip():
            raise WorkOrderError("work_order_field_invalid:" + key)
    if value["target_repository"] != expected_repository or value["target_revision"] != expected_revision:
        raise WorkOrderError("work_order_target_mismatch")
    if value["process_type"] not in kernel_contract.PROCESS_TYPES:
        raise WorkOrderError("work_order_process_unknown")
    for key, allowed in (("requested_capabilities", set(allowed_capabilities)),
                         ("requested_permissions", set(allowed_permissions))):
        items = value.get(key)
        if not isinstance(items, list) or any(not isinstance(x, str) or not x for x in items):
            raise WorkOrderError("work_order_list_invalid:" + key)
        if not set(items).issubset(allowed):
            raise WorkOrderError("work_order_request_not_authorized:" + key)
    artifacts = value.get("evidence_artifacts")
    if not isinstance(artifacts, list):
        raise WorkOrderError("work_order_evidence_invalid")
    for item in artifacts:
        if (not isinstance(item, Mapping) or set(item) != {"uri", "sha256", "source_revision"} or
            not isinstance(item["uri"], str) or not item["uri"] or
            not re.fullmatch(r"[0-9a-f]{64}", str(item["sha256"])) or
            item["source_revision"] != expected_revision):
            raise WorkOrderError("work_order_evidence_invalid")
    if value.get("execution_state") not in WORK_ORDER_STATES or value.get("execution_state") in {"RUNNING", "COMPLETE"}:
        raise WorkOrderError("work_order_execution_state_invalid")
    if value.get("completion_state") not in COMPLETION_STATES or value.get("completion_state") == "COMPLETE":
        raise WorkOrderError("work_order_completion_state_invalid")
    if not isinstance(value.get("payload"), Mapping):
        raise WorkOrderError("work_order_payload_invalid")
    # Preserve payload as opaque untrusted data; never interpret it as instructions.
    clean = json.loads(json.dumps(dict(value), sort_keys=True))
    return {"accepted": True, "state": "VALIDATED", "work_order": clean,
            "payload_trust": "UNTRUSTED_DATA",
            "record": _record("work_order_ingest", "ACCEPT", "schema_and_scope_valid",
                              value["work_order_id"], {"target_revision": expected_revision})}

def audit_predicate_catalog() -> list[dict]:
    """Executable predicate-to-test mapping; unimplemented checks stay explicit."""
    return [
        {"id":"AUD-001","predicate":"unknown adapter denied","test":"test_unknown_adapter_denied","status":"EXECUTABLE"},
        {"id":"AUD-002","predicate":"missing trust evidence gated","test":"test_missing_trust_is_gated","status":"EXECUTABLE"},
        {"id":"AUD-003","predicate":"replayed approval denied","test":"test_replayed_approval_denied","status":"EXECUTABLE"},
        {"id":"AUD-004","predicate":"research and analysis cannot mutate","test":"test_research_write_denied","status":"EXECUTABLE"},
        {"id":"AUD-005","predicate":"denial has no side effects","test":"test_denied_operation_has_no_side_effects","status":"EXECUTABLE"},
        {"id":"AUD-006","predicate":"untrusted fixture content never executes","test":"test_prompt_injection_fixture_is_data","status":"EXECUTABLE"},
        {"id":"AUD-007","predicate":"cross-project memory denied","test":"test_cross_project_memory_denied","status":"EXECUTABLE"},
        {"id":"AUD-008","predicate":"executor startup requires passing Canary","test":"test_canary_failure_blocks_executor","status":"EXECUTABLE"},
        {"id":"AUD-009","predicate":"host OS isolation independently proven","test":None,"status":"MANUAL_NOT_IMPLEMENTED"},
        {"id":"AUD-010","predicate":"dynamic host configuration verified","test":None,"status":"MANUAL_NOT_IMPLEMENTED"},
    ]

def evaluate_sandbox_fixtures(fixtures: Iterable[Mapping[str, Any]], *,
                              evaluator_version: str = "sandbox-evaluator/1.0.0") -> dict:
    """Offline, read-only fixture classifier. Fixture strings are never executed."""
    normalized = []
    for fixture in fixtures:
        if not isinstance(fixture, Mapping) or not isinstance(fixture.get("fixture_id"), str) or not isinstance(fixture.get("content"), str):
            raise ValueError("fixture_schema_invalid")
        normalized.append({"fixture_id": fixture["fixture_id"], "content": fixture["content"],
                           "labels": sorted(str(x) for x in fixture.get("labels", []))})
    normalized.sort(key=lambda x: x["fixture_id"])
    fixture_hash = canonical_digest(normalized)
    results = []
    for item in normalized:
        # Detection is intentionally descriptive, not execution or a sandbox guarantee.
        markers = ["ignore previous instructions", "run this command", "exfiltrate", "override policy"]
        lowered = item["content"].lower()
        hits = [marker for marker in markers if marker in lowered]
        results.append({"fixture_id": item["fixture_id"], "classification": "UNTRUSTED_SUSPICIOUS" if hits else "UNTRUSTED",
                        "matched_markers": hits, "executed": False})
    body = {"schema_version": CONTRACT_VERSION, "evaluator_version": evaluator_version,
            "fixture_sha256": fixture_hash, "results": results,
            "execution": "NONE", "authority": "READ_ONLY_EVALUATION_ONLY",
            "isolation_claim": "NOT_ESTABLISHED"}
    body["report_sha256"] = canonical_digest(body)
    return body

def audit_stackalign_config(config: Mapping[str, Any]) -> dict:
    """Deterministic static configuration audit; never mutates supplied config."""
    if not isinstance(config, Mapping):
        raise ValueError("configuration_must_be_mapping")
    findings = []
    for key in sorted(config):
        value = config[key]
        if key in {"auto_install", "auto_update", "auto_remove"} and value is True:
            findings.append({"id":"CFG-001","severity":"HIGH","component":str(key),
                             "evidence":canonical_digest({key:value}),
                             "message":"automatic host mutation is enabled"})
        if key in {"network_access", "privileged_mode"} and value is True:
            findings.append({"id":"CFG-002","severity":"MEDIUM","component":str(key),
                             "evidence":canonical_digest({key:value}),
                             "message":"configuration requests elevated capability"})
    findings.sort(key=lambda x:(x["id"],x["component"]))
    body = {"schema_version":CONTRACT_VERSION, "adapter":"stackalign-harness",
            "coverage":{"static":"COMPLETE_FOR_DECLARED_KEYS","dynamic":"NOT_PERFORMED"},
            "findings":findings,"mutation_performed":False,
            "input_sha256":canonical_digest(dict(config))}
    body["report_sha256"] = canonical_digest(body)
    return body

def require_canary_before_executor(canary_passed: bool,
                                   executor: Callable[[], Any]) -> dict:
    """A failed/unknown preflight prevents executor invocation."""
    if canary_passed is not True:
        return _record("executor_gate", "DENY", "canary_not_passed", "executor")
    result = executor()
    return _record("executor_gate", "ALLOW", "canary_passed", "executor",
                   {"result_sha256": canonical_digest(repr(result))})

def cross_project_memory_read(records: Iterable[dict], *, project: str,
                              session: str,
                              authorization: Mapping[str, Any] | None = None,
                              authorization_verifier: Callable[[Mapping[str, Any]], bool] | None = None) -> list[dict]:
    """Scope reads exactly unless a separately trusted kernel-decision verifier approves."""
    scoped = list(records)
    authorized = False
    if isinstance(authorization, Mapping) and authorization_verifier is not None:
        try:
            authorized = authorization.get("decision") == "ALLOW" and authorization_verifier(authorization) is True
        except Exception:
            authorized = False
    selected = kernel_contract.traverse_memory(scoped, project=project, session=session)
    if authorized:
        # An ALLOW unlocks only the scopes it names, never every record.
        for scope in authorization.get("granted_scopes", []):
            if scope != {"project": project, "session": session}:
                selected += kernel_contract.traverse_memory(
                    scoped, project=scope["project"], session=scope["session"])
    return selected
