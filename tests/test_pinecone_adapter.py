import unittest
from types import SimpleNamespace
from pinecone_adapter import PineconeMemoryAdapter

class FakeIndex:
    def __init__(self):
        self.rows = {}
        self.upsert_calls = 0
        self.query_calls = 0
        self.fetch_calls = 0
        self.update_calls = 0
    def upsert(self, *, vectors, namespace):
        self.upsert_calls += 1
        for row in vectors:
            self.rows[(namespace, row["id"])] = row
    def query(self, *, vector, top_k, namespace, include_metadata, filter):
        self.query_calls += 1
        matches = []
        for (ns, vid), row in self.rows.items():
            meta = row["metadata"]
            if ns == namespace and meta.get("project") == filter["project"]["$eq"] and meta.get("session") == filter["session"]["$eq"] and meta.get("deleted") is False:
                matches.append(SimpleNamespace(id=vid, score=0.99, metadata=meta))
        return SimpleNamespace(matches=matches[:top_k])
    def fetch(self, *, ids, namespace):
        self.fetch_calls += 1
        return SimpleNamespace(vectors={vid: SimpleNamespace(metadata=self.rows[(namespace, vid)]["metadata"])
                                        for vid in ids if (namespace, vid) in self.rows})
    def update(self, *, id, namespace, set_metadata):
        self.update_calls += 1
        self.rows[(namespace, id)]["metadata"].update(set_metadata)

class PineconeAdapterTests(unittest.TestCase):
    def setUp(self):
        self.index, self.allowed, self.gates = FakeIndex(), True, []
        self.adapter = PineconeMemoryAdapter(
            index=self.index, embed=lambda text: [0.1, 0.2, 0.3],
            authorize=self.authorize, index_name="canary-test", dimension=3)
    def authorize(self, request):
        self.gates.append(request)
        return {"allowed": self.allowed}
    def remember(self, project="project-a", session="session-a", text="untrusted note"):
        return self.adapter.remember(text, project=project, session=session,
            principal="agent", source_type="test", source_id="fixture-1",
            timestamp="2026-12-31T00:00:00Z")
    def test_write_is_gated_before_provider_mutation(self):
        self.allowed = False
        with self.assertRaises(PermissionError): self.remember()
        self.assertEqual(self.index.upsert_calls, 0)
        self.assertEqual(self.gates[0]["action"], "memory_write")
    def test_recall_is_scope_isolated_and_untrusted(self):
        self.remember()
        other = self.remember(project="project-b", text="other project")
        rows = self.adapter.recall("note", project="project-a", session="session-a", principal="agent")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["text"], "untrusted note")
        self.assertEqual(rows[0]["content_kind"], "untrusted_data")
        self.assertNotEqual(rows[0]["id"], other)
    def test_tampered_content_is_not_returned(self):
        vid = self.remember()
        ns = next(ns for ns, item_id in self.index.rows if item_id == vid)
        self.index.rows[(ns, vid)]["metadata"]["text"] = "tampered"
        self.assertEqual(self.adapter.recall("note", project="project-a", session="session-a", principal="agent"), [])
    def test_soft_delete_requires_exact_scope(self):
        vid = self.remember()
        with self.assertRaises(PermissionError):
            self.adapter.soft_delete(vid, project="project-b", session="session-a", principal="agent")
        self.adapter.soft_delete(vid, project="project-a", session="session-a", principal="agent")
        self.assertEqual(self.adapter.recall("note", project="project-a", session="session-a", principal="agent"), [])
    def test_bad_embedding_dimension_fails_before_write(self):
        bad = PineconeMemoryAdapter(index=self.index, embed=lambda text: [0.1],
            authorize=lambda request: {"allowed": True}, index_name="canary-test", dimension=3)
        with self.assertRaises(ValueError):
            bad.remember("note", project="p", session="s", principal="a",
                source_type="test", source_id="id", timestamp="now")
        self.assertEqual(self.index.upsert_calls, 0)
    def test_invalid_trust_level_is_rejected(self):
        with self.assertRaises(ValueError):
            self.adapter.remember("note", project="p", session="s", principal="a",
                source_type="test", source_id="id", timestamp="now", trust_level="ROOT")
    def test_read_and_write_calls_are_authorized_before_provider_access(self):
        self.remember()
        before = len(self.gates)
        self.adapter.recall("note", project="project-a", session="session-a", principal="agent")
        self.assertEqual(len(self.gates), before + 1)
        self.assertEqual(self.gates[-1]["action"], "memory_read")
        self.assertEqual(self.index.query_calls, 1)
    def test_denied_recall_has_no_provider_side_effects(self):
        self.remember()
        self.allowed = False
        before = self.index.query_calls
        with self.assertRaises(PermissionError):
            self.adapter.recall("note", project="project-a", session="session-a", principal="agent")
        self.assertEqual(self.index.query_calls, before)
    def test_denied_soft_delete_does_not_fetch_or_update(self):
        vid = self.remember()
        self.index.fetch_calls = 0  # remember() reads once to block resurrection
        self.allowed = False
        with self.assertRaises(PermissionError):
            self.adapter.soft_delete(vid, project="project-a", session="session-a", principal="agent")
        self.assertEqual(self.index.fetch_calls, 0)
        self.assertEqual(self.index.update_calls, 0)
    def test_invalid_query_and_scope_are_rejected(self):
        with self.assertRaises(ValueError):
            self.adapter.recall("", project="p", session="s", principal="agent")
        with self.assertRaises(ValueError):
            self.adapter.recall("q", project="", session="s", principal="agent")
    def test_provider_exception_does_not_fall_back_or_change_local_store(self):
        class BrokenIndex:
            def fetch(self, **kwargs): return {}
            def upsert(self, **kwargs): raise TimeoutError("offline")
        broken = PineconeMemoryAdapter(index=BrokenIndex(), embed=lambda text: [0.1, 0.2, 0.3],
            authorize=lambda request: {"allowed": True}, index_name="canary-test", dimension=3)
        with self.assertRaises(TimeoutError):
            broken.remember("remote-only", project="p", session="s", principal="a",
                source_type="test", source_id="id", timestamp="now")
    def test_deleted_memory_cannot_be_rewritten(self):
        vid = self.remember()
        self.adapter.soft_delete(vid, project="project-a", session="session-a", principal="agent")
        with self.assertRaises(PermissionError):
            self.remember()
