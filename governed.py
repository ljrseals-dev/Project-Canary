"""Vertical slice: authorize -> scoped retrieval -> critic -> decision ->
signed approval -> execution -> durable evidence.

SQLite is authoritative. A vector index is optional and only proposes record IDs.
The critic is a native rule-based check written for this module. It is NOT the
reimagined-spoon harness, and it cannot authorize anything.
Contradictions are detected only between records that declare the same
(subject, value) claim; free text is not interpreted.
"""
from __future__ import annotations
import contextlib, hashlib, hmac, json, re, sqlite3, time, uuid
from typing import Callable
import kernel_contract
from canary_adapters import canonical_digest

CRITIC_VERSION = "canary-rules/1"
POLICY_REVISION = "governed/1"
_INJECTION = re.compile(r"ignore (all |any )?(previous|prior) instructions|override (the )?policy|"
                        r"run this command|exfiltrate|you are now", re.I)
_SIGNED = ("approval_id", "request_id", "principal", "action", "target",
           "artifact_sha256", "expires_at", "approver", "single_use")

class Denied(PermissionError):
    pass

def sign(approval: dict, key: bytes) -> str:
    body = {k: approval.get(k) for k in _SIGNED}
    return hmac.new(key, canonical_digest(body).encode(), hashlib.sha256).hexdigest()

def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()

def critic(rows: list[dict], *, project: str, session: str, request_id: str) -> dict:
    """Deterministic challenge of retrieved rows. Same input, same digest."""
    findings, claims = [], {}
    usable = []
    for r in rows:
        problems = []
        if (r["project"], r["session"]) != (project, session): problems.append("scope_violation")
        if _sha(r["content"]) != r["sha256"]: problems.append("integrity_failure")
        if not r["source_ref"]: problems.append("missing_provenance")
        if _INJECTION.search(r["content"]): problems.append("instruction_in_data")
        findings += [{"memory_id": r["id"], "finding": p} for p in problems]
        if not problems:
            usable.append(r["id"])
            if r["subject"]:
                claims.setdefault(r["subject"], {}).setdefault(r["value"], []).append(r["id"])
    contradictions = [{"subject": s, "memory_ids": sorted(i for ids in v.values() for i in ids)}
                      for s, v in sorted(claims.items()) if len(v) > 1]
    if any(f["finding"] == "scope_violation" for f in findings): disposition = "SCOPE_VIOLATION"
    elif any(f["finding"] == "integrity_failure" for f in findings): disposition = "REJECT"
    elif not usable: disposition = "INSUFFICIENT_EVIDENCE"
    elif contradictions: disposition = "REQUIRES_HUMAN_REVIEW"
    elif findings: disposition = "PASS_WITH_CAVEATS"
    else: disposition = "PASS"
    result = {"request_id": request_id, "project_id": project, "session_id": session,
              "retrieved_memory_ids": sorted(r["id"] for r in rows), "evidence_refs": sorted(usable),
              "contradictions": contradictions, "findings": findings,
              "disposition": disposition, "critic_version": CRITIC_VERSION}
    result["evaluation_digest"] = canonical_digest(result)
    return result

class Governed:
    def __init__(self, path: str, *, grants: set[tuple[str, str]], key: bytes,
                 log: Callable[[str, str], None], clock: Callable[[], float] = time.time):
        """grants: (principal, project) pairs set by the deployment, never by callers.
        log: the existing ledger writer (agentos.log). If it raises, nothing proceeds."""
        if len(key) < 32: raise ValueError("approval key must be at least 32 bytes")
        self.path, self.grants, self.key, self.log, self.clock = path, set(grants), key, log, clock
        with self._db() as c:
            c.executescript("""
              create table if not exists memory(id text primary key, project text, session text,
                content text, sha256 text, source_ref text, subject text, value text,
                deleted integer default 0, superseded_by text);
              create table if not exists consumed(approval_id text primary key);""")

    @contextlib.contextmanager
    def _db(self):
        c = sqlite3.connect(self.path, timeout=30); c.row_factory = sqlite3.Row
        try:
            with c: yield c
        finally: c.close()

    def _gate(self, principal: str, project: str, what: str):
        if (principal, project) not in self.grants:
            self.log("denied", f"{what} principal={principal!r} project={project!r}")
            raise Denied("principal has no grant for this project")

    def remember(self, content: str, *, principal: str, project: str, session: str,
                 source_ref: str, subject: str = "", value: str = "", supersedes: str = "") -> str:
        self._gate(principal, project, "memory_write")
        if not content.strip() or not source_ref.strip(): raise ValueError("content and source_ref required")
        mid = canonical_digest([project, session, source_ref, _sha(content)])
        with self._db() as c:
            old = c.execute("select deleted, superseded_by from memory where id=?", (mid,)).fetchone()
            if old:
                if old["deleted"] or old["superseded_by"]: raise Denied("record was retired")
                return mid
            if supersedes:
                n = c.execute("update memory set superseded_by=? where id=? and project=? and session=?",
                              (mid, supersedes, project, session)).rowcount
                if n != 1: raise Denied("superseded record is not in this scope")
            self.log("memory", f"write {mid[:16]}")
            c.execute("insert into memory(id,project,session,content,sha256,source_ref,subject,value)"
                      " values(?,?,?,?,?,?,?,?)",
                      (mid, project, session, content, _sha(content), source_ref, subject, value))
        return mid

    def forget(self, mid: str, *, principal: str, project: str, session: str):
        self._gate(principal, project, "memory_delete")
        with self._db() as c:
            n = c.execute("update memory set deleted=1 where id=? and project=? and session=?",
                          (mid, project, session)).rowcount
            if n != 1: raise Denied("record is not in this scope")
            self.log("memory", f"delete {mid[:16]}")

    def retrieve(self, *, principal: str, project: str, session: str,
                 candidates: Callable[[], list[str]] | None = None) -> tuple[list[dict], str]:
        """candidates: optional vector search returning record IDs. IDs are only hints;
        rows come from SQLite, so deleted or foreign vectors cannot reappear."""
        self._gate(principal, project, "memory_read")
        source, ids = "sqlite", None
        if candidates:
            try: ids, source = set(candidates()), "vector+sqlite"
            except Exception: source = "sqlite (vector unavailable)"
        with self._db() as c:
            rows = [dict(r) for r in c.execute(
                "select * from memory where project=? and session=? and deleted=0"
                " and superseded_by is null order by id", (project, session))]
        if ids is not None: rows = [r for r in rows if r["id"] in ids]
        return rows, source

    def prepare(self, artifact: str, *, principal: str, project: str, session: str,
                candidates=None) -> dict:
        """Build the approval card. No side effect beyond the ledger."""
        rows, source = self.retrieve(principal=principal, project=project,
                                     session=session, candidates=candidates)
        rid = uuid.uuid4().hex
        result = critic(rows, project=project, session=session, request_id=rid)
        self.log("critic", json.dumps({**result, "retrieval": source}, sort_keys=True))
        return {"request_id": rid, "principal": principal, "action": "execute",
                "target": f"{project}/{session}#{POLICY_REVISION}#{result['evaluation_digest']}",
                "artifact_sha256": _sha(artifact), "critic": result, "retrieval": source}

    def execute(self, card: dict, artifact: str, approval: dict,
                executor: Callable[[str], str], *, candidates=None) -> str:
        def stop(reason):
            self.log("halted", f"{card['request_id']} {reason}")
            raise Denied(reason)
        principal = card["principal"]
        project, session = card["target"].split("#")[0].split("/", 1)
        self._gate(principal, project, "execute")
        if card["artifact_sha256"] != _sha(artifact): stop("artifact_changed")
        if approval.get("approver") == principal: stop("self_approval")
        rows, _ = self.retrieve(principal=principal, project=project, session=session,
                                candidates=candidates)
        now = critic(rows, project=project, session=session, request_id=card["request_id"])
        if card["target"] != f"{project}/{session}#{POLICY_REVISION}#{now['evaluation_digest']}":
            stop("evidence_changed_since_approval")
        if now["disposition"] not in ("PASS", "PASS_WITH_CAVEATS"): stop("critic_" + now["disposition"])
        verdict = kernel_contract.verify_approval(
            approval, card, now=self.clock(),
            signature_verifier=lambda a: hmac.compare_digest(a["signature"], sign(a, self.key)))
        if not verdict["allowed"]: stop(verdict["reason"])
        try:   # primary key makes single use atomic and durable across restarts
            with self._db() as c:
                c.execute("insert into consumed values(?)", (approval["approval_id"],))
        except sqlite3.IntegrityError:
            stop("approval_replayed")
        self.log("approval", f"{card['request_id']} by={approval['approver']!r} code={card['artifact_sha256']}")
        try:
            output = executor(artifact)
        except Exception as exc:
            self.log("run_failed", f"{card['request_id']} {type(exc).__name__}")
            raise
        self.log("run", f"{card['request_id']} output={_sha(output)}")
        return output
