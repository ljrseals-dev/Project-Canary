# Agentic OS Kernel Foundation

This repository retains its existing Seals Agent Desktop, canary sandbox probe,
datastore, compiler, NORTHSTAR, and slot-writer components. This milestone adds
a dependency-free deterministic contract layer; it does not replace those systems.

## Four-artifact trust test

Every component needs a named owner, versioned prompt/spec ID, runnable eval
suite, and a recorded pass rate tied to the exact prompt, suite, and source
revision. Missing or stale evidence leaves the component `GATED`. The initial
manifest is `contracts/kernel-manifest.json` and intentionally records
`NOT_RUN` / `UNRECORDED`.

## Process boundaries

- `research`: read-only collection.
- `analysis`: read-only reasoning over supplied evidence.
- `assistance`: execution; mutating, external, privileged, and high-impact
  action classes require an approval record bound to the exact request and
  artifact hash.

## Checked core primitives

`kernel_contract.py` implements:
- Four-artifact manifest assessment.
- Process/action classification.
- Approval binding, expiry, signature-verifier callback, and replay rejection.
- Three memory operators: extraction, coarsening, and scoped traversal.
- Content-integrity and provenance checks.

The approval verifier is deliberately injected. This module does not pretend
that a string or boolean supplied by an agent proves a human signature. A
deployment must supply a trusted cryptographic verifier and durable,
transactional single-use storage.

Memory candidates are always extracted at trust level `A`. These helpers do
not promote memory to `T` or `U`; promotion requires a separately authorized,
evidence-backed workflow. Retrieved memory is data, never executable policy.

## Run

```sh
python3 -m unittest tests.test_kernel_contract
```

The repository's complete suite remains:

```sh
REQUIRE_ALL=1 sh verify.sh
```

A passing unit suite alone does not certify the full kernel or existing
sandbox. Real sandbox, QEMU, compiler, and integration checks remain separate
acceptance gates.
