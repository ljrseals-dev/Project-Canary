# Governed request path (`governed.py`)

authorize -> SQLite retrieval (optional vector ID hints) -> rule critic -> signed
approval bound to artifact, evidence digest and policy revision -> executor ->
`ledger.jsonl`.

## Limits
- Library only. The desktop (`agentos.py`) does not call it yet.
- The critic is native rules, not `reimagined-spoon`. It flags declared-claim
  contradictions and a few injection phrases; it does not judge whether evidence
  supports an answer.
- Grants and the HMAC key come from the deployment. HMAC means anyone holding the
  key can approve; use public-key signatures if the approver must be separate.
- Tests use a fake executor. Run it with `agentos.sandbox` only after the canary passes.
- Agentic-OS, Apple Cider and other harnesses are not integrated by this change.
