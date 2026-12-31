"""Optional Pinecone vector-memory adapter for Project-Canary.

No provider is created or contacted at import time. The deployment injects an
existing index, an embedding function, and the kernel authorization callback.
Retrieved content is always untrusted data, never instructions.
"""
from __future__ import annotations
import hashlib
import json
import re
from typing import Any, Callable, Iterable
from kernel_contract import TRUST_LEVELS

_SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN .*PRIVATE KEY-----"),
)

def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def _namespace(project: str, session: str) -> str:
    raw = json.dumps([project, session], separators=(",", ":"), ensure_ascii=False)
    return "canary-" + _sha(raw)[:48]

def _clean(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("memory text must be a non-empty string")
    value = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value).strip()
    for pattern in _SECRET_PATTERNS:
        value = pattern.sub("[REDACTED]", value)
    return value[:8000]

class PineconeMemoryAdapter:
    """Scope-bound adapter. Authorization is delegated on every read/write."""

    def __init__(self, *, index: Any, embed: Callable[[str], Iterable[float]],
                 authorize: Callable[[dict], dict], index_name: str,
                 dimension: int) -> None:
        if index is None or not callable(embed) or not callable(authorize):
            raise ValueError("index, embed, and kernel authorize callback are required")
        if not isinstance(index_name, str) or not index_name.strip():
            raise ValueError("index_name is required")
        if not isinstance(dimension, int) or dimension <= 0:
            raise ValueError("dimension must be positive")
        self._index, self._embed, self._authorize = index, embed, authorize
        self.index_name, self.dimension = index_name, dimension

    def _scope(self, project: str, session: str):
        if any(not isinstance(v, str) or not v.strip() for v in (project, session)):
            raise ValueError("project and session scope are required")
        return _namespace(project, session), {"project": project, "session": session}

    def _gate(self, *, action: str, principal: str, project: str,
              session: str, resource: str) -> None:
        request = {
            "principal": principal, "process_type": "assistance",
            "action_class": "mutating" if action == "memory_write" else "read_only",
            "action": action, "target": self.index_name, "resource": resource,
            "project": project, "session": session,
        }
        try:
            decision = self._authorize(request)
        except Exception as exc:
            raise PermissionError("kernel authorization unavailable; access denied") from exc
        if not isinstance(decision, dict) or decision.get("allowed") is not True:
            raise PermissionError("kernel denied Pinecone memory access")

    def _metadata(self, vector_id: str, namespace: str):
        fetched = self._index.fetch(ids=[vector_id], namespace=namespace)
        vectors = getattr(fetched, "vectors", None)
        if vectors is None and isinstance(fetched, dict):
            vectors = fetched.get("vectors", {})
        item = (vectors or {}).get(vector_id)
        metadata = getattr(item, "metadata", None)
        if metadata is None and isinstance(item, dict):
            metadata = item.get("metadata")
        return metadata

    def remember(self, text: str, *, project: str, session: str, principal: str,
                 source_type: str, source_id: str, timestamp: str,
                 role: str = "assistant", trust_level: str = "A") -> str:
        clean = _clean(text)
        if trust_level not in TRUST_LEVELS:
            raise ValueError("unknown memory trust level")
        if any(not isinstance(v, str) or not v.strip() for v in
               (principal, source_type, source_id, timestamp, role)):
            raise ValueError("principal and provenance fields are required")
        namespace, scope = self._scope(project, session)
        self._gate(action="memory_write", principal=principal, project=project,
                   session=session, resource="vector:upsert")
        vector_id = _sha(json.dumps(
            [project, session, source_type, source_id, role, _sha(clean)],
            separators=(",", ":"), ensure_ascii=False))
        # A soft-deleted vector must not come back through an idempotent re-write.
        old = self._metadata(vector_id, namespace)
        if old is not None and old.get("deleted") is not False:
            raise PermissionError("memory was deleted; re-write refused")
        values = list(self._embed(clean))
        if len(values) != self.dimension:
            raise ValueError("embedding dimension does not match index")
        metadata = {
            **scope, "schema_version": "canary-memory-v1", "role": role,
            "text": clean, "text_sha256": _sha(clean),
            "source_type": source_type, "source_id": source_id,
            "timestamp": timestamp, "principal": principal,
            "trust_level": trust_level, "deleted": False,
            "content_kind": "untrusted_data",
        }
        self._index.upsert(vectors=[{"id": vector_id, "values": values,
                                     "metadata": metadata}], namespace=namespace)
        return vector_id

    def recall(self, query: str, *, project: str, session: str,
               principal: str, top_k: int = 8) -> list[dict]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be non-empty")
        if not isinstance(top_k, int) or not 1 <= top_k <= 100:
            raise ValueError("top_k must be between 1 and 100")
        namespace, scope = self._scope(project, session)
        self._gate(action="memory_read", principal=principal, project=project,
                   session=session, resource="vector:query")
        values = list(self._embed(query))
        if len(values) != self.dimension:
            raise ValueError("embedding dimension does not match index")
        result = self._index.query(
            vector=values, top_k=top_k, namespace=namespace,
            include_metadata=True,
            filter={"project": {"$eq": project}, "session": {"$eq": session},
                    "deleted": {"$eq": False}})
        matches = getattr(result, "matches", None)
        if matches is None and isinstance(result, dict):
            matches = result.get("matches", [])
        output = []
        for match in matches or []:
            metadata = getattr(match, "metadata", None)
            vector_id = getattr(match, "id", None)
            score = getattr(match, "score", None)
            if isinstance(match, dict):
                metadata = match.get("metadata", metadata)
                vector_id, score = match.get("id", vector_id), match.get("score", score)
            if not isinstance(metadata, dict):
                continue
            if metadata.get("project") != project or metadata.get("session") != session:
                continue
            content = metadata.get("text")
            if not isinstance(content, str) or metadata.get("text_sha256") != _sha(content):
                continue
            if metadata.get("deleted") is not False or metadata.get("trust_level") not in TRUST_LEVELS:
                continue
            output.append({
                "id": vector_id, "score": float(score or 0.0), "text": content,
                "role": metadata.get("role", ""), "timestamp": metadata.get("timestamp", ""),
                "trust_level": metadata["trust_level"], "scope": dict(scope),
                "provenance": {"source_type": metadata.get("source_type", ""),
                               "source_id": metadata.get("source_id", ""),
                               "principal": metadata.get("principal", "")},
                "content_kind": "untrusted_data",
            })
        return output

    def soft_delete(self, vector_id: str, *, project: str, session: str,
                    principal: str) -> None:
        if not isinstance(vector_id, str) or not re.fullmatch(r"[0-9a-f]{64}", vector_id):
            raise ValueError("invalid vector id")
        namespace, scope = self._scope(project, session)
        self._gate(action="memory_write", principal=principal, project=project,
                   session=session, resource="vector:soft_delete")
        metadata = self._metadata(vector_id, namespace)
        if not isinstance(metadata, dict) or any(metadata.get(k) != v for k, v in scope.items()):
            raise PermissionError("vector is not present in requested scope")
        self._index.update(id=vector_id, namespace=namespace,
                           set_metadata={"deleted": True})
