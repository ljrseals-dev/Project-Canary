import json
import tempfile
import unittest
from pathlib import Path

from kernel_contract import (
    assess_trust, coarsen_memory, extract_memory, traverse_memory,
    validate_process, verify_approval,
)


class KernelContractTests(unittest.TestCase):
    def test_four_artifact_manifest_is_gated_until_eval_record_passes(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "eval.py").write_text("print('eval')", encoding="utf-8")
            m = {"named_owner": "owner", "prompt_spec_id": "PROMPT@1.2.3",
                 "eval_suite": "eval.py",
                 "eval_record": {"result": "NOT_RUN", "tests_total": 0,
                                 "tests_passed": 0, "pass_rate": "UNRECORDED"}}
            self.assertEqual(assess_trust(m, d)["state"], "GATED")
            m["eval_record"] = {"result": "PASS", "tests_total": 3,
                                "tests_passed": 3, "pass_rate": 1.0,
                                "suite": "eval.py", "prompt_spec_id": "PROMPT@1.2.3",
                                "source_revision": "abc123"}
            self.assertEqual(assess_trust(m, d)["state"], "VERIFIED")

    def test_process_boundaries(self):
        self.assertFalse(validate_process("research", "mutating")["allowed"])
        self.assertFalse(validate_process("analysis", "external")["allowed"])
        self.assertTrue(validate_process("assistance", "mutating")["approval_required"])
        self.assertFalse(validate_process("mystery", "read_only")["allowed"])

    def test_approval_is_bound_expiring_and_single_use(self):
        request = {"request_id": "r1", "principal": "agent1", "action": "write",
                   "target": "repo/file", "artifact_sha256": "a" * 64}
        approval = dict(request, approval_id="ap1", expires_at=2000,
                        approver="human", single_use=True, signature="sig")
        consumed = set()
        verifier = lambda a: a["signature"] == "sig"
        self.assertTrue(verify_approval(approval, request, signature_verifier=verifier,
                                        consumed_ids=consumed, now=1000)["allowed"])
        self.assertEqual(verify_approval(approval, request, signature_verifier=verifier,
                                         consumed_ids=consumed, now=1000)["reason"],
                         "approval_replayed")
        self.assertEqual(verify_approval(approval, request, signature_verifier=verifier,
                                         now=3000)["reason"], "approval_expired")

    def test_memory_three_operators_preserve_scope_and_provenance(self):
        a = extract_memory("build fact", source_type="conversation",
                           source_id="chat-1", timestamp="2026-12-31T00:00:00Z",
                           project="p1", session="s1", created_by="extractor")
        b = extract_memory("other project", source_type="file",
                           source_id="f1", timestamp="2026-12-31T00:00:00Z",
                           project="p2", session="s1", created_by="extractor")
        records = coarsen_memory([a, a, b])
        self.assertEqual(len(records), 2)
        self.assertEqual(traverse_memory(records, project="p1", session="s1"), [a])

    def test_memory_tampering_fails_closed(self):
        record = extract_memory("original", source_type="file", source_id="f1",
                                timestamp="now", project="p", session="s",
                                created_by="extractor")
        record["content"] = "tampered"
        with self.assertRaises(ValueError):
            coarsen_memory([record])
        with self.assertRaises(ValueError):
            traverse_memory([record], project="p", session="s")


if __name__ == "__main__":
    unittest.main()
