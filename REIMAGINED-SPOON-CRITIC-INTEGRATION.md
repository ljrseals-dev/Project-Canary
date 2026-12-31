# Reimagined-Spoon Critic Integration

**Work order:** `CANARY-REIMAGINED-SPOON-CRITIC-INTEGRATION-001`

## Source and scope

- Source: `ljrseals-dev/reimagined-spoon`
- Reviewed source pin: `3cfe8625ce56001f2993ffd9e303b7f5336a8ba2`
- Upstream license: MIT (see upstream `LICENSE` at the reviewed pin).
- Canary adapter: `reimagined_spoon_adapter.py`
- Adapter version: `0.1.0`

The upstream repository documents London Fog as a research scaffold for auditable sparse neural-weight edits, with ARTIFACT and London Fog not yet wired together. This integration does not claim that the upstream code already implements RAG criticism. Canary uses a separate native memory-critic contract inspired by the upstream project's falsifiable-hypothesis and evidence-governance principles.

No upstream source code or dependencies are imported. The weight-edit `run_ceremony()` is not called for memory operations.

## Contract

The adapter validates exact project/session scope, provenance, untrusted-data marking, optional content digests, deletion/supersession status, and evaluator evidence references. It emits a versioned result with request and evaluation digests and explicit dispositions.

The semantic evaluator is injected by the deployment. It must return a strict result contract. The default configuration has no evaluator and therefore returns `INSUFFICIENT_EVIDENCE`; it never fabricates semantic support.

## Trust boundaries

- Canary's `kernel_contract.py` remains the sole authorization authority.
- The critic never grants authorization or promotes memory trust.
- Pinecone similarity is not truth.
- SHA-256 detects content changes but does not establish source authenticity or truth.
- Retrieved text is always `UNTRUSTED_DATA`.
- Instruction-like text in retrieved evidence causes `REQUIRES_HUMAN_REVIEW`; it is never executed.
- Cross-project or cross-session evidence is rejected.
- Evaluator failures and malformed outputs fail closed.

## Verification

Run:

```sh
python3 -m unittest discover -s tests -p 'test_reimagined_spoon_adapter.py'
```

The tests are deterministic and dependency-free. They do not establish the correctness of an external LLM evaluator, live Pinecone connectivity, or upstream London Fog runtime behavior.

## Known limitations

1. The adapter is a contract and evidence-validation layer, not a standalone semantic reasoning model.
2. A deployment must supply and separately validate a semantic evaluator to obtain PASS results.
3. Canary's current Pinecone adapter is not yet wired into `agentos.py` or `datastore.py`; this PR does not silently change those data paths.
4. The existing main verification run `52971188418` failed in its mandatory verification step. Its downloadable artifact/logs must be inspected before assigning a root cause; the connected GitHub reader did not expose the binary artifact contents in this execution.
5. No live Pinecone credentials or model evaluator are used in the unit tests.

## Upstream attribution

The reviewed upstream MIT license is retained in the source repository. This adapter is a native independent implementation and does not copy upstream code. Preserve upstream attribution if any upstream code is later copied or redistributed.
