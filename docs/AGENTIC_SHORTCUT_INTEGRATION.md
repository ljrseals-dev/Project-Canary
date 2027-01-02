# Agentic Shortcut integration boundary

## Pinned upstream

Project Canary references `ljrseals-dev/Agentic-shortcut` at commit
`7298ed04bd41d7a5e5742f673d8305fe7a577e3c` through
`requirements-agentic-shortcut.txt`. Install into an isolated environment rather
than the system Python:

```sh
python3 -m venv .venv-agentic-shortcut
. .venv-agentic-shortcut/bin/activate
python -m pip install -r requirements-agentic-shortcut.txt
```

The dependency is not installed automatically by `install.sh`; this avoids
silently changing the existing desktop installer or system Python environment.

## Current integration level: catalog only

`shortcut_catalog.py` accepts local `.aglnk` files and validates their schema.
Intake opens files without following symlinks, requires a regular file, and reads
at most 1 MiB plus one detection byte. It does not resolve targets, fetch URLs,
expand child links, grant capabilities, run tools, or execute workflows. Its
output explicitly reports `UNTRUSTED_METADATA_ONLY`; schema validation is not
signature verification. Executable targets and manifests declaring any required,
optional, or denied capabilities are rejected.

Do not connect this adapter to `agentos.py`'s `generate`, `approve`, `act`, or
`sandbox` paths. Do not treat a manifest's self-declared `signed_fields`, hashes,
labels, or metadata as a trust root.

## Upstream security blockers

The upstream README records these unresolved issues:

- `integrity` is not necessarily covered by the signature.
- The verifier trusts the manifest's own `signed_fields` list.
- HTTP redirects are not checked against `allowed_hosts`.
- Content is read before the size limit is enforced.

The repository also documents that its three-test patch is optional and not
applied by default. Project Canary must not apply `fixes.patch` blindly or claim
upstream tests pass without running them against the pinned commit.

## Required gates before runtime integration

1. Pin a reviewed upstream commit and record its source hash.
2. Fix and test signature coverage using a locally configured, immutable trust
   policy; do not let a manifest choose its own trust policy.
3. Enforce redirect host policy on every hop and bound reads while streaming.
4. Verify manifest identity and all integrity fields before target use.
5. Add adversarial tests for malformed manifests, cycles, budget exhaustion,
   denied capabilities, redirects, oversized responses, and signature tampering.
6. Integrate only non-executable prompt/resource/workflow data first. Any action
   still requires Project Canary's existing human approval and sandbox gate.
7. Keep network resolution disabled by default; use local registries and explicit
   allowlists only after review.

## Validation status

This change remains a source-level integration scaffold. A dedicated isolated
adapter-test step is now configured in GitHub Actions, but it has not yet produced
a run for the updated head. Dependency installation and adapter tests are
therefore **NOT VERIFIED**. The last observed full verification run failed in the
pre-existing `mymodular` `for_clauses.myc` compiler test; the same failure is
present on the `main` base commit before this integration. No runtime integration,
signature verification, sandbox strengthening, or security certification is
claimed.


## Local catalog surface

The desktop dashboard exposes a read-only `GET /shortcuts` view. It reads only
`$AGENTOS_DATA/shortcuts/` (default: `~/.seals-agentos/shortcuts/`) through
the dedicated `$AGENTOS_DATA/shortcut-venv/` Python environment. Install that
environment explicitly with:

```sh
./install-shortcut-catalog.sh
```

Copy local `.aglnk` files into the catalog directory and refresh the Shortcuts
view. The listing is capped at 100 entries; each manifest is subject to the
adapter's 1 MiB bound and no-follow regular-file check. Invalid entries are
shown as rejected metadata. If the isolated environment is absent, the
dashboard reports that the catalog runtime is not installed. The endpoint
never resolves a target, performs network access, expands a workflow, verifies
a signature, grants capabilities, or executes a shortcut.

This is a local metadata browser, not an importer with trust semantics. Do not
place sensitive files in the catalog directory.
