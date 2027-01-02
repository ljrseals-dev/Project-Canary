# Seals Agent Desktop (Linux)
Needs: Linux, Python 3, bubblewrap, Chromium, and llama.cpp's llama-server with a GGUF model.
Install: `./install.sh` (adds login autostart). Run: `MODEL=model.gguf ./start.sh`; llama-server must be on PATH.
Flow: local model -> syntax check -> your approval -> bubblewrap (no network) -> SHA-256 ledger.
Limits: tested with a fake model only; the sandbox run has not been tested; the ledger is not anchored
externally; bubblewrap is weaker isolation than a virtual machine. Northstar is status only; it does not apply updates.

## Project Canary
`python3 canary.py` checks that the probe detects leaks unsandboxed, then that bubblewrap blocks them.
It runs before every approved run; failure means nothing runs. Each approved run is saved in
`~/.seals-agentos/reproduce/` (code, output, manifest). The canary does not test kernel escapes.

## Slot writer (slotwriter/)
`sh slotwriter/build.sh`, then `python3 slotwriter/slot.py stage IMAGE SIG PUBKEY` (Ed25519), `boot`, `healthy`, `fail`, `show`.
Slots are image files and markers live in the data folder. No bootloader calls this yet, so no real system
is updated. No TUF metadata, so an older signed image is accepted (no rollback-attack protection).
Keep the trusted public key somewhere the updater's user cannot change it.

## Terminal view
With `agentos.py` running: `python3 tui.py` (over SSH: `ssh -t HOST python3 /path/tui.py`).
Every run needs your approval, and only after the whole card has been on screen.

## Shared data
    python3 datastore.py add ~/my-docs
    python3 datastore.py grant seals ~/my-docs
The desktop then sends matching passages to the model. `search ntk ...` gives the same store to other tools.
Grants are a rule inside this program, not access control: any program running as your user can read data.db.
Search matches words, not meaning. Voltron reads only 64 bytes, so it gains nothing from this.

## Compiler
Start a goal with `myc:` to have the model write C-subset code, checked and run by `mymodular/`
inside the sandbox (Linux only). Build it with `make -C mymodular`. Its `1/0` and bad array indexes
give no error.


## Agentic Shortcut catalog (metadata-only)
The optional local catalog browser is installed separately so the existing desktop
installer and system Python remain unchanged:

```sh
./install-shortcut-catalog.sh
```

Copy local `.aglnk` files into `~/.seals-agentos/shortcuts/`, then open
**Shortcuts** in the desktop dashboard. The parser runs from
`~/.seals-agentos/shortcut-venv/` and only lists bounded, untrusted metadata.
It does not resolve remote targets, expand workflows, verify signatures, grant
capabilities, or execute shortcuts. See
[`docs/AGENTIC_SHORTCUT_INTEGRATION.md`](docs/AGENTIC_SHORTCUT_INTEGRATION.md)
for the trust boundary and known upstream issues.
