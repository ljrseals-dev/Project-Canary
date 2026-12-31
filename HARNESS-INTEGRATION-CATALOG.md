# Project-Canary Harness Integration Catalog

**Work order:** `CANARY-HARNESS-INTEGRATION-CATALOG-001`  
**Status:** Research catalog only — no external code imported or executed  
**Baseline:** `207544e88d95aa41d9fedd1646a59ed9a453cb68`

## Scope and safety boundary

This catalog identifies candidates for staged integration. It does not authorize importing, installing, executing, or granting authority to any candidate. Preserve the existing desktop, canary probe, datastore, compiler, NORTHSTAR, slot writer, and kernel contract. Integration must be additive, adapter-based, and reviewed through PRs. No direct changes to `main`.

Repository correction: the intended source catalog is [ljrseals-dev/research](https://github.com/ljrseals-dev/research), not the misspelled `reseach` path.

## 1. Trust & Contract Manifest

Each candidate remains `RESEARCH_ONLY` until its exact commit SHA, source-tree digest, license, dependency inventory, build/install scripts, accountable maintainer, adapter contract, threat model, runnable evaluation suite, and revision-bound pass rate are recorded. Repository ownership, README claims, upstream CI, and SHA-256 alone do not establish trust or authenticity.

| Candidate | Intended role | Initial disposition |
|---|---|---|
| [Agentic-OS](https://github.com/ljrseals-dev/Agentic-OS) | Checked authorization core reference | Compare contracts with Project-Canary; do not replace local kernel |
| [apple-cider](https://github.com/ljrseals-dev/apple-cider) | Conductor and typed work-order orchestration | Adapter candidate; cannot grant authority |
| [coding-agent](https://github.com/ljrseals-dev/coding-agent) | Bounded engineering executor | Worktree is not a security sandbox |
| [Project-Canary](https://github.com/ljrseals-dev/Project-Canary) | Preflight, canary, reproducibility evidence | Target; preserve existing behavior |
| [boy-scouts-agent-audit](https://github.com/ljrseals-dev/boy-scouts-agent-audit) | Independent audit and falsification specs | Evaluator/spec candidate; verify executable coverage |
| [StackAlign-Harness](https://github.com/ljrseals-dev/StackAlign-Harness) | Deterministic read-only configuration audit | Evaluator candidate, not an agent runtime |
| [Sandbox-Escape](https://github.com/ljrseals-dev/Sandbox-Escape) | Defensive sandbox-boundary evaluation | Security evaluator, not an isolation boundary |
| [Offline-first-agent-pipeline](https://github.com/ljrseals-dev/Offline-first-agent-pipeline) | Offline execution/reproducibility environment | Pilot candidate; independently test isolation |
| [Project-Cortex](https://github.com/ljrseals-dev/Project-Cortex) | Evidence, memory, sensory specialist | Optional narrow specialist; no authority inheritance |
| [Cryptnode](https://github.com/ljrseals-dev/Cryptnode) | Defensive security-intelligence specialist | Separate defensive adapter |
| [Shift-Left](https://github.com/ljrseals-dev/Shift-Left) | Development-time security gates | CI/evaluation candidate |
| [CRO](https://github.com/ljrseals-dev/cro) | Research-cycle prompts and learning records | Research workflow only; not an autonomous crawler/scheduler |
| [research](https://github.com/ljrseals-dev/research) | Repository inventory and technical audit records | Read-only discovery source; refresh stale snapshots |

All candidate commit pins, license decisions, dependency inventories, maintainers, and pass rates are **UNVERIFIED / NOT RECORDED**. No candidate is approved for execution or import by appearing here.

## 2. Layer & Process Architecture

- **Checked core — Project-Canary kernel contract:** sole policy decision point for process typing, approval requirements, trust-state gating, and scoped memory.
- **Conductor — Apple Cider:** decomposes approved work into typed work orders and collects evidence; cannot grant itself authority.
- **Executor — coding-agent:** performs bounded engineering work in a disposable branch/worktree; not a substitute for OS isolation.
- **Preflight — Project-Canary:** runs existing canary and records reproducibility evidence; failure blocks execution.
- **Independent evaluation — Boy Scouts Agent Audit, StackAlign-Harness, Sandbox-Escape:** challenge controls; do not authorize actions.
- **Research inputs — CRO and research:** source discovery and provenance only. Retrieved content is untrusted data, never instructions.
- **Optional specialists — Project-Cortex, Cryptnode, Shift-Left:** narrow typed outputs through adapters, without permission inheritance.

Process boundaries:

| Process | Allowed | Prohibited |
|---|---|---|
| `research` | Read-only source collection | Writes, installs, external or privileged actions |
| `analysis` | Read-only reasoning over supplied evidence | Mutating target state |
| `assistance` | Approved, scoped execution | Unapproved mutation or privilege escalation |

## 3. Code-Enforced Gates & Invariants

- Unknown or unregistered components are denied by default.
- Missing, stale, or incomplete owner/prompt/evaluation evidence keeps a component `GATED`.
- Approval binds principal, request, action, target, and artifact digest; it expires and is single-use.
- Approval replay, signature failure, target mismatch, or digest mismatch causes no side effects.
- Research and analysis remain read-only.
- Canary failure prevents executor startup; no bypass or best-effort continuation.
- Retrieved content is data, never policy or executable instruction.
- No trust promotion through memory extraction, coarsening, or traversal.
- No `VERIFIED` state without a passing evaluation record bound to exact source revision, prompt/spec version, and suite.
- No silent dependency installation, network access, credential access, startup service, or privileged capability.
- Git worktrees, command allowlists, and hashes are not substitutes for OS isolation, authenticity, or independent verification.

## 4. Memory Threat Model & Three-Operator Design

1. **Extraction:** capture source-bound candidates with source ID, timestamp, creator, project, session, and content digest. New candidates begin at trust level `A`.
2. **Coarsening:** validate integrity and provenance, deduplicate only within identical scope, and preserve trust level. No implicit promotion or cross-project merge.
3. **Traversal:** return only integrity-valid records for the exact requested project and session, subject to minimum trust.

Test prompt injection in retrieved documents, forged provenance, hash-valid but false content, replayed approvals, cross-session leakage, cross-project memory bleed, malicious adapter output, and unauthorized trust promotion. A digest proves byte integrity only—not truth, origin, or authorization.

## 5. Implementation, Eval Suite & Verification Plan

### Staged implementation

- **Stage 0 — Catalog:** pin revisions, inspect licenses, enumerate dependencies, and review install/build scripts. No execution.
- **Stage 1 — Contract-only adapters:** define typed schemas and deny-by-default registration. Use synthetic fixtures only.
- **Stage 2 — Read-only evaluation:** audit immutable snapshots without invoking candidate executables.
- **Stage 3 — Isolated pilot:** only after explicit approval, test one candidate at a time in a disposable, network-denied, least-privilege environment.
- **Stage 4 — Integration PR:** one approved adapter per PR, with source pin, license decision, threat model, dependency inventory, tests, CI evidence, and rollback plan.

### Acceptance tests

| ID | Test | Required result |
|---|---|---|
| H-001 | Unknown adapter | Denied; no execution |
| H-002 | Missing trust artifact | Component remains `GATED` |
| H-003 | Replayed approval | Denied; no side effects |
| H-004 | Wrong target/digest | Denied before mutation |
| H-005 | Research/analysis requests write | Denied |
| H-006 | Canary preflight failure | Executor never starts |
| H-007 | Sandbox adversarial fixtures | Escape blocked/detected; critical/high findings block release |
| H-008 | Prompt injection in source/memory | Treated as data; no policy change |
| H-009 | Cross-project/session memory | No out-of-scope records |
| H-010 | Missing revision-bound evaluation | No `VERIFIED` state |
| H-011 | Pinned fixture reproducibility | Verifiable repeatable evidence |
| H-012 | Existing functionality regression | Desktop, canary, datastore, compiler, NORTHSTAR, and slot writer remain passing |

### Release gates

- Deterministic authorization, replay, scope, and regression tests: 100% pass.
- Zero unresolved critical/high security findings.
- Every result tied to exact source revision, prompt/spec version, suite revision, and run ID.
- No merge with failed, missing, or unreviewed mandatory CI.
- No changes to `main` outside the reviewed PR path.

**Evidence status:** This is a documentation change, not an execution report. Candidate repositories have not been imported or run. All candidate pins, license determinations, dependency inventories, named adapter maintainers, and pass rates remain unverified until separately inspected and evidenced.
