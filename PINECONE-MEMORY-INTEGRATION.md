# Optional Pinecone Memory Adapter

## Status
Optional and disabled by default. This does not replace Project-Canary's
SQLite datastore, kernel memory operators, or approval ledger. Importing the
adapter makes no network connection and creates no index.

## Installation
For deployments that have approved a Pinecone account and index:

    python3 -m pip install -r requirements-pinecone.txt

The deployment injects an existing Pinecone index object, an embedding
callable, and an authorization callback. The adapter does not select a model,
load credentials, create indexes, or send data until an authorized method is
explicitly invoked.

## Security contract
The authorization callback must delegate every operation to Project-Canary's
kernel authorization path. It must return a dictionary with allowed=true only
after authorizing the exact principal, operation, project, session, target,
and resource. Missing, malformed, exceptional, or denied decisions fail
closed. The callback input is not itself an approval artifact or signature.

Each project/session pair maps to an opaque deterministic namespace. Every
vector also stores project/session metadata; recall validates both namespace
and metadata. Retrieved content is labeled untrusted_data and must never be
used as system or developer instructions.

Writes require provenance and a known Project-Canary trust level. Hashes detect
content/metadata mismatch but do not establish authenticity or truth.
Soft-delete is metadata-based, not physical erasure or a retention guarantee.

## Limitations
- Pinecone is remote; this adapter is not offline-capable.
- Data residency, retention, billing, and network controls depend on the
  deployment and Pinecone account.
- The adapter does not create indexes, configure backups, or authenticate the
  surrounding application.
- It is not yet wired into agentos.py or datastore.py. Existing local memory
  remains authoritative until a separately tested call site is approved.
- SDK installation and live-service verification are NOT RUN in this change.

## Tests
Run dependency-free contract tests with:

    python3 -m unittest tests.test_pinecone_adapter

Tests use a fake in-memory index. They do not prove live Pinecone compatibility
or deployment authorization.
