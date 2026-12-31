# Continuous engineering cycle

## Entry points
- Local: `./scripts/verify.sh`
- Mandatory CI mode: `REQUIRE_ALL=1 ./scripts/verify.sh`
- Machine-readable evidence: `artifacts/verification/evidence.json`
- Human-readable evidence: `artifacts/verification/evidence.md`
- Captured output: `artifacts/verification/iteration-1.log`

The entry point delegates to the existing root `verify.sh`; it does not replace the established checks. Checks run in the order declared there. A check returning 77 is recorded as NOT RUN. In mandatory mode, any NOT RUN check makes the invocation fail.

## Safety and loop controls
Each invocation runs one bounded verification pass and records its source SHA when CI supplies it, toolchain, commands, check outcomes, run ID, and artifact hashes. The CLI accepts a maximum-iteration setting capped at five for forward-compatible orchestration, but intentionally does not repeat an unchanged failure or edit source code. There is no configured formatter or linter in the repository baseline, and silently applying guessed fixes would be unsafe. Human-reviewed changes are followed by a fresh invocation. Authorization, trust, signature, approval, protected-memory, migration, and credential changes are never auto-corrected.

No production credentials are loaded. The Pinecone adapter contract tests use a fake in-memory index and do not contact Pinecone. Live integration remains a separate, explicitly manual activity and is not enabled by these workflows.

## CI authority
GitHub Actions runs the mandatory local verifier on pull requests and main pushes, and on a weekly schedule. CI artifacts are retained for review. The repository's separate manual real-model workflow is not invoked by pull requests. A successful workflow is necessary evidence, not a security or production-readiness certification.

## Known limits
- This workflow cannot configure branch protection; repository settings must require the `verify` status check and human review.
- The current GitHub connection cannot read branch protection settings.
- Dependency version ranges in `requirements-pinecone.txt` are optional and not installed in ordinary CI. Live SDK compatibility and license review remain gated until an approved lock/pinning decision is made.
- The verifier does not mutate code or automatically merge a pull request.
