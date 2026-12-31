# Critical Harness Adapters

Work order: `CANARY-CRITICAL-HARNESS-ADAPTERS-001`

## Contract and trust boundary

The adapters in `canary_adapters.py` are native, dependency-free Project-Canary
interfaces. Project-Canary's existing `kernel_contract.py` remains the sole
authorization authority. No upstream repository code is imported.

Pinned review references (commit pins and license observations are not a
security endorsement): Agentic-OS `e4d70e10391f0e191b80a0d500a128a5a001e6ad`
(MIT); Apple Cider `5a613ad596a0fb662323187a93a638e64ca7d3ab` (Apache-2.0);
Boy Scouts Agent Audit `2306d851d541845980abd431f0896f7668b36bfd` (MIT);
Sandbox-Escape `960b5d8b8ed1300b3bdaf51659ce9f800ccd4ae9` (MIT);
StackAlign-Harness `b1528a3705a107c1c4b3c4af9eb135338bc1f742` (MIT).

Coding-agent remains disabled: no code is imported, redistributed, or enabled
because its license has not been established. A Git worktree is not OS isolation.

## Adapters

- **Agentic-OS compatibility:** typed process/operation/target/revision/resource/
  digest requests; unknown adapters and operations deny; trust must be revision-
  and repository-bound; privileged operations require an injected trusted
  signature verifier and single-use approval. Decision records are hash-chained
  only at the individual-record level; hashes do not establish authenticity.
- **Apple Cider:** strict versioned work-order envelope with target binding,
  capability/permission allowlists, evidence references and state validation.
  Payload is preserved as untrusted data. The work order cannot authorize itself.
- **Boy Scouts audit:** `audit_predicate_catalog()` maps executable predicates
  to tests and labels host-isolation and dynamic checks as manual/unimplemented.
- **Sandbox-Escape:** deterministic offline fixture classification; content is
  never executed; reports include evaluator version, fixture digest and an
  explicit statement that isolation is not established.
- **StackAlign-Harness:** deterministic static configuration inspection only;
  no host mutation; dynamic coverage is explicitly NOT_PERFORMED.

## Verification

Run:

```sh
python3 -m unittest discover -s tests -p 'test_harness_adapters.py'
python3 -m unittest discover -s tests -p 'test_kernel_contract.py'
REQUIRE_ALL=1 sh verify.sh
```

The adapter tests are dependency-free. The complete verification script also
requires the repository's compiler, QEMU, OVMF, mtools, OpenSSL and bubblewrap
toolchain. Record unavailable checks as NOT RUN; never convert missing evidence
to PASS.

## Known limitations

- The trust-provenance verifier, signature verifier and approval replay store
  are injected deployment responsibilities. Missing or failing trust
  verification remains GATED. The default in-memory replay set is process-local
  and is not durable across restarts; production use must supply durable atomic
  single-use storage and separately trusted verifiers. Cross-scope
  memory reads require a separately trusted verifier for a kernel ALLOW decision.
- The adapter trust manifest calls the existing kernel trust assessor. That
  assessor's current contract checks a nonempty source revision; this adapter
  binds that value to the requested revision but cannot authenticate the
  manifest's origin.
- This is not an OS sandbox, independent monitor, or proof of host isolation.
- StackAlign coverage is static and limited to declared keys.
- No live host evaluation or upstream candidate execution occurs.
