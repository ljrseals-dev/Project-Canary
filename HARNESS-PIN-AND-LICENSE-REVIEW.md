# Critical Harness Pin & License Review

**Work order:** `CANARY-CRITICAL-HARNESS-PINS-001`  
**Target:** `ljrseals-dev/Project-Canary`  
**Target baseline:** `207544e88d95aa41d9fedd1646a59ed9a453cb68`  
**Review mode:** repository metadata and README/LICENSE inspection; no candidate code executed or imported.

## Selected critical stack

| Repository | Reviewed main commit | License evidence | Role in Project-Canary | Gate / limitation |
|---|---|---|---|---|
| [Agentic-OS](https://github.com/ljrseals-dev/Agentic-OS) | `e4d70e10391f0e191b80a0d500a128a5a001e6ad` | MIT; LICENSE present | Authorization-kernel reference and policy comparison | README explicitly says owner UNASSIGNED, real model not run, and process separation is a deployment requirement. Do not replace Project-Canary's existing kernel contract. |
| [apple-cider](https://github.com/ljrseals-dev/apple-cider) | `5a613ad596a0fb662323187a93a638e64ca7d3ab` | Apache-2.0; README and LICENSE agree | Conductor, typed work orders, evidence and review orchestration | Its README explicitly says runner sandboxing is policy, not OS isolation; live provider not tested. Integrate only through narrow work-order/evidence contract. |
| [Coding-agent](https://github.com/ljrseals-dev/Coding-agent) | `52581e0b5714182a5d491da017742657290a5438` | No explicit license found; README says choose and add one | Engineering executor candidate | **NO IMPORT / NO REDISTRIBUTION** until an explicit license is added and reviewed. Worktree isolation is not OS isolation. |
| [boy-scouts-agent-audit](https://github.com/ljrseals-dev/boy-scouts-agent-audit) | `2306d851d541845980abd431f0896f7668b36bfd` | MIT; LICENSE present | Independent falsification protocol and audit criteria | Specification and schemas must not be represented as a fully deployed independent monitor. Map each invariant to executable tests before relying on it. |
| [Sandbox-Escape](https://github.com/ljrseals-dev/Sandbox-Escape) | `960b5d8b8ed1300b3bdaf51659ce9f800ccd4ae9` | MIT; LICENSE present | Offline defensive sandbox evaluation and adversarial fixtures | Evaluator only; cannot establish or enforce isolation. No live-system testing without separate approval. |
| [StackAlign-Harness](https://github.com/ljrseals-dev/StackAlign-Harness) | `b1528a3705a107c1c4b3c4af9eb135338bc1f742` | MIT; LICENSE present | Read-only configuration audit and regression comparison | Static half only; README says it does not perform dynamic testing or grant authority. Host-specific checks need explicit target compatibility. |

These are observed `main` commit SHAs at review time, not permanent endorsements. Recheck the commit and license before every import or update. No candidate is copied into this repository by this document.

## Integration contract

1. Project-Canary remains the execution preflight and evidence recorder; its existing behavior is authoritative.
2. Agentic-OS is a policy reference. The local `kernel_contract.py` remains the current target-side gate until a separate equivalence review proves a safe replacement or adapter.
3. Apple Cider may submit typed work orders and evidence envelopes only. It cannot approve its own work, change trust state, or bypass Canary.
4. Coding-agent remains disabled for import and execution until licensing is resolved. If later approved, it must execute in an OS-isolated environment, not merely a Git worktree.
5. Boy Scouts Audit supplies independent test predicates and falsification cases. A spec row counts as covered only when a runnable test and result exist.
6. Sandbox-Escape supplies read-only defensive evaluation inputs/reports. It never changes host policy and never returns an authorization grant.
7. StackAlign-Harness supplies read-only host findings. It cannot authorize, remediate, or claim dynamic coverage.

## Minimum acceptance before an adapter PR

- Exact upstream commit and license recorded in the adapter manifest.
- Dependency lock / inventory and install/build scripts reviewed.
- Typed input/output schema with size, time, and resource limits.
- Deny-by-default registration and no inherited credentials.
- Network disabled unless separately approved and explicitly allowlisted.
- Evidence records include source commit, adapter revision, fixture hash, run ID, and result.
- Negative tests prove unknown component, invalid approval, replay, scope mismatch, timeout, malformed output, and canary failure all deny with no side effects.
- Regression tests prove the existing desktop, canary, datastore, compiler, NORTHSTAR, and slot writer remain intact.

## Current disposition

- **Architecture use:** approved as a design direction only.
- **Source import:** not approved for any candidate by this review.
- **Coding-agent:** explicitly blocked pending license.
- **Runtime execution:** not performed.
- **Compatibility and security claims:** not certified by README inspection.
- **Project-Canary runtime test status for this documentation change:** NOT RUN.
