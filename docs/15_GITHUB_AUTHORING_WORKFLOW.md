# 15 — GitHub read synchronization versus qualified publication

Two distinct operations exist:

**Read-surface sync** projects a validated derived set of local files under `kristals/<slug>/`, produced **only** by Local Kit `read-surface` and orchestrated by Manager. It is neither a complete workspace mirror nor a semantic build.

**Immutable v10 publication** requires independently qualified State Snapshot/bundle evidence, controlled authorization, an exact verified repository revision and an explicit release/activation lifecycle owned by C1/C2/C3 and Bootstrap.

## Recommended gates

```text
Local Kit: check → build-v9 → build-ai → check-ai → read-surface --require-ready
Manager: inspect → validate exact manifest and state → verify owner authorization
C1: qualify exact candidate revision independently
C2: approve exact disclosure scope, collection, paths, operation, expiry
Manager: authorized sync (public or private, checked before any write)
C3: verify collection index and sync manifests → qualified publication workflow
Activation: separate, explicit operator decision
```

**Important:** “sync is not publication” does *not* mean it is private. Sync into a **public repository** already discloses bytes. A public upload must be protected *before staging, commit and push*, with exact-revision qualification and owner authorization. A passing Local Kit `check` or `read-surface` can never replace those gates.

The Kit's `export-hosted`, `github-status`, `github-qualify` and `github-publish` commands remain **advanced legacy compatibility paths**, not the recommended owner workflow. Their presence is not authorization to use them.

## Publication-surface continuity preflight

Before a normal read-surface update, compare the actual candidate with the
**last observed hosted sync manifest**, not just the workspace's requested
`portable_ai.enabled` flag or the number of local files:

```powershell
python tools/kristal.py check-publication-continuity C:/mycode/Kristal/locals/example --previous-manifest C:/mycode/observations/example-sync-manifest.json --repository owner/repository
```

Supply the prior manifest as an exact metadata export from the independently
observed hosted Git commit. If its `materialization_object_count` is nonzero,
also supply `--previous-ai-index` referencing the **exact previously hosted**
`ai/INDEX.json` file: Local Kit checks its byte count/hash against the manifest
and reconstructs the prior surface digest. The command does not fetch anything,
read arbitrary locators, change profile settings, rebuild, stage, commit, push,
qualify, authorize or activate. Run the normal local build/check gates first.

The output is a prospective `kristal.github-publication-continuity/1.0`
observation with compared inventories (paths, roles, sizes, SHA-256), profiles,
surface digests and observed state Logical Commitments. Both Git commit fields
are null because Local Kit does not independently verify a hosted Git object;
optional repository context is unverified. The supplied prior manifest is
checked internally against its inventory/digest, but export provenance and
actual hosted bytes remain Manager's responsibility.

- **UNCHANGED**, exit 0: same compared profile, inventory, surface digest and
  state commitment.
- **CONTINUITY_OK**, exit 0: additions/modifications only, with the same
  read-surface profile and identity. It is not authorization to disclose or
  publish anything.
- **REVIEW_REQUIRED**, exit 3: any file retirement or any change of profile
  (including an upgrade). Stop the normal update. An intentionally reduced or
  expanded surface requires a separate reviewed migration at the owner/Manager
  boundary; there is no Local Kit override.
- **Unavailable**, exit 2 (diagnostic to stderr, no success record): candidate
  not ready, missing/invalid previous evidence, identity drift, malformed
  inventory or digest mismatch. Repair evidence or request owner review.

All observations explicitly set `qualification_established` and
`publication_authorized` to false. The
`requires_independent_authorization` field identifies **continuity
exceptions** only; an ordinary successful comparison still requires the
existing independent publication/release authorization workflow. A profile
migration is not a semantic write and must never be performed implicitly to
make an update pass.
