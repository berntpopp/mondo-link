# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.13.5] - 2026-12-28

### Data

- Pin the refreshed immutable Mondo snapshot `data-mondo-04f78501fa6f5865` (Mondo
  `releases/2026-12-01`, schema 4; 36,102 terms, 422,069 closure rows, 248,555 xrefs,
  105,182 mappings, 4,274 obsolete entries; bundle `sha256:3082fea4…62f5`), rebuilt with
  decoded OBO backslash escapes.

### Fixed

- Flag rolled-up `causal_genes` as incomplete (`causal_genes_incomplete: true`, `causal_genes_note`) and suggest GenCC/ClinGen tools in `_meta.next_commands` (#157, Fixes #140).
- Decode OBO backslash escapes in definitions and synonyms, so quoted terms read correctly and match exactly.
- Refetch a source file that is missing on disk instead of sending cached validators and accepting a `304`.
- Rebuild the database when an earlier build failed after its download, instead of serving the previous release indefinitely.

### Changed

- Align `docker/docker-compose.npm.yml` with Deploy Contract Standard v1 (C3 `${GF_IMAGE:-${MONDO_LINK_IMAGE}}`, C5 explicit `mondo-data` volume name, C6 fleet subnet `10.251.9.0/28`).
- Adopt `genefoundry-core` 0.2.1 (installed from a commit-pinned URL), refresh the locked dependencies and bump `github/codeql-action` to v4.39.6.

## [0.13.4] - 2026-12-03

### Changed

- Adopt `genefoundry-core` v0.2.0 (`ReadOnlySqlitePool` with 64 MiB `mmap_size`, build-time `finalize_readonly_db()` running `ANALYZE` + `PRAGMA optimize`, and `DataVersionHeaderMiddleware` emitting `X-GF-Data-Version`).

## [0.13.3] - 2026-12-03

### Fixed

- Add `mondo_link/data/pool.py` to `container-release.json` `data.image_allowlist` for the OCI content-policy gate.

## [0.13.2] - 2026-12-03

### Data

- Pin the refreshed immutable Mondo snapshot `data-mondo-c963eaa6a8a182dd` (Mondo
  `releases/2026-12-01`, schema 4; 36,102 terms, 422,069 closure rows, 248,555 xrefs,
  105,182 mappings, 4,274 obsolete entries), rebuilt with composite closure indexes,
  reversed xref index, and `ANALYZE`.

### Changed

- SQLite performance and hardening: 182x faster `EXISTS` non-human demotion, composite
  closure indexes, `ANALYZE`, bounded SQLite connection pool, and CI & Docker hardening.

## [0.13.1] - 2026-11-26

### Fixed

- `_meta.next_commands` no longer carries the caller's unvalidated input (GTS-CORE-TXT-04): a no-hit `search_diseases`, an unmatched `resolve_disease` and an unmatched `resolve_xref` now point to `get_server_capabilities` instead of forwarding the raw query or CURIE to another tool, and page/widen steps that repeat the caller's call are omitted when the repeated value exceeds 200 characters or contains control/format characters.

## [0.13.0] - 2026-11-26

### Added

- Every paged tool reports `_meta.pagination` with `total_count`, `has_more`, `next_cursor`
  (always `null`: paging is by offset) and `next_offset` (Response-Envelope Standard v1 §5),
  in every `response_mode`. The top-level `total`, `truncated` and `next_offset` are unchanged.

## [0.12.0] - 2026-11-26

### Changed

- **Response shape:** the payload key is `results` or `result`, as the Response-Envelope
  Standard v1 §1 requires. `get_disease_ancestors`, `get_disease_descendants`,
  `get_disease_parents`, `get_disease_children` and `resolve_xref` return their list as
  `results` (was `ancestors` / `descendants` / `parents` / `children` / `matches`);
  `map_cross_ontology` returns its grouped mappings as `result` (was `mappings`);
  `resolve_disease` and `get_disease` return their record under `result` (it was spread over
  the top level). `search_diseases` and the batch tools already used `results`; counts,
  paging and the `mondo_id` / `name` echoes stay beside the payload.
- `_meta` carries `elapsed_ms` at every `response_mode` (the standard requires it); `compact`
  and `minimal` used to drop it.

### Added

- Response-Envelope Standard v1.2 provenance in `_meta` of every successful data result, at
  every `response_mode` (#141): `source` (`mondo`), `data_version` (the Mondo release of the
  served index) and `retrieved_at` (when that release was downloaded: the pinned data
  release's download time, or the build time of a locally built index).
- Every data tool's result is validated against the published envelope schema v1.2.0 in the
  test suite; the vendored behaviour gate checks the provenance rule.

### Deprecated

- The top-level `mondo_version` echo: use `_meta.data_version`. It stays for one minor
  release.

## [0.11.3] - 2026-11-22

- An umbrella term that asserts no gene itself now lists the distinct genes asserted on its descendants in `causal_genes`, each row marked `from_descendant: <child MONDO id>` (kept at `response_mode="minimal"`), when there are at most 20 of them; a broader grouping keeps `causal_genes: []` and the `absence_note`. E.g. `resolve_disease("Congenital disorder of deglycosylation")` (MONDO:0031376) returned `[]`; it now returns MAN2C1 (MONDO:0030770) and NGLY1 (MONDO:0800044). The `resolve_disease` / `get_disease` description says so (#136).

## [0.11.2] - 2026-11-20

- `resolve_disease` / `get_disease` with `causal_genes: []` now carry `absence_note` (Mondo asserts no causal gene; not evidence that none is known) and, when Mondo maps the term to an OMIM or Orphanet id as exact/equivalent, ready-to-send `hpo_get_genes_for_disease(disease_id="OMIM:..." | "ORPHA:...")` steps in `_meta.next_commands` (at most two, OMIM first). Obsolete terms and `response_mode="minimal"` get neither. `causal_genes` itself and the tool definitions are unchanged (#134).
- `resolve_disease_batch` / `get_disease_batch` carry one top-level `absence_note` (never per row) when any row has `causal_genes: []` (#134).

## [0.11.1] - 2026-11-20

- `ONCOTREE` is a first-class xref prefix: `map_cross_ontology(prefixes=["ONCOTREE"])` is accepted (it was rejected by the closed enum). Mondo already carries ~558 OncoTree `equivalentTo` xrefs, so `resolve_disease("ONCOTREE:SKCM")` → `MONDO:0005012`; no data rebuild.

## [0.11.0] - 2026-11-19

- `response_mode` is now honoured by `get_disease_ancestors`/`_descendants`/`_parents`/`_children` and `map_cross_ontology` (standard/full add the anchor term's fenced `definition`) and by `resolve_xref` (standard/full add each match's `prefix` + `object_id`). It was advertised but ignored; compact output is unchanged (behaviour probe, router #314).

## [0.10.2] - 2026-11-19

- `causal_genes` is `[]` (not omitted) for a disease with no germline causal gene, in every response mode; it is absent only on data without the gene table (#127).

## [0.10.1] - 2026-11-19

- Re-pin the data to `data-mondo-1ed8ac77ae72f843` (Mondo releases/2026-11-03, schema 4) so `causal_genes` ships (#127).

## [0.10.0] - 2026-11-19

- `get_disease` and `resolve_disease` return `causal_genes: [{hgnc_id, symbol, source}]`:
  Mondo's `has_material_basis_in_germline_mutation_in` HGNC genes (from `relationship:` and
  `intersection_of:` lines; mostly monogenic diseases; not a validity curation, see
  GenCC/ClinGen). `_meta.next_commands` chain to `hgnc_resolve_symbol` for the gene's band (#127).
- Data schema 4 adds the `causal_gene` table. The app still serves schema-3 data and
  omits `causal_genes` there; a schema-4 data release + re-pin turns the field on.

## [0.9.1] - 2026-11-19

- Tool descriptions lead with what each tool returns (D1, Tool-Schema Documentation v1.1).

## [0.9.0] - 2026-11-19

### Changed

- `resolve_disease`: when an exact label hits several terms, the strongest match type
  wins (primary label > exact synonym > related synonym) on a single live term, instead
  of `ambiguous_query` ("Sialidosis" now resolves to MONDO:0017734). Terms tied at the
  strongest type still return `ambiguous_query` -- never a silent pick (#124).

### Added

- `ambiguous_query` candidates carry `match_type` (closed enum) and `score` (confidence
  for exact-label hits, FTS relevance for `fuzzy`), ordered strongest first (#124).

## [0.8.0] - 2026-11-19

### Added

- `resolve_disease` (and every id/label entry point) resolves a mapped source's own
  title — the SSSOM exactMatch `object_label` already in the index (OMIM, Orphanet,
  DOID, NCIT titles Mondo does not keep as synonyms) — as `match_type: "xref"`, with
  `matched_synonym_metadata.xref_id` naming the source record (#122).

### Changed

- A `not_found` whose candidates come only from the one-word relaxed search now says
  so (the candidates are probably not the intended disease; resolve an OMIM/Orphanet
  CURIE instead) and leads `_meta.next_commands` with `search_diseases` on that word,
  instead of presenting unrelated terms as close matches (#122).

## [0.7.0] - 2026-11-18

### Changed

- Upgrade FastMCP 3.4 → 4.2.2 and MCP SDK 1.x → 2.x; supports the 2026-07-28 sessionless
  protocol era alongside the legacy handshake (`server/discover`, `mcp-method`/`mcp-name`
  headers; CORS already allows all request headers).
- Not-found reflection guard Layer 3 ported to the SDK 2 low-level handler API
  (`get_request_handler`/`add_request_handler`); resource/prompt backstop errors now
  carry JSON-RPC `-32602` (`MCPError(INVALID_PARAMS)`) instead of SDK 2's code `0`.

### Security

- SDK 2 echoes an unknown JSON-RPC method name in the METHOD_NOT_FOUND error `data`
  (both eras); an outermost low-level middleware now strips it to a fixed
  `Method not found` (-32601, no `data`). Log scrub extended to `mcp.server.runner`
  (dropped-frame / unknown-notification records); `httpx2`/`httpcore2` loggers capped
  at WARNING.

## [0.6.1] - 2026-11-13

### Changed

- Release built with genefoundry-router v0.10.17 reusable workflows (recovery/attestation fixes).
- CI: re-pin the reusable container CI/release workflows to genefoundry-router v0.10.17 (`2cd86e3`), picking up the release recovery-path platform fix (v0.10.14), `validate-config` applying the evidence assembler's data predicate (v0.10.16), and recovery attestation verification, the GHCR tag race and partial-rerun evidence lookup fixes (v0.10.17).

## [0.6.0] - 2026-11-13

### Changed

- **Data mode `upstream-live` -> `external-reference`** (genefoundry-router#63 option A). The
  container no longer downloads from the Monarch PURLs at boot. A one-shot `mondo-data-init`
  service runs the new `mondo-link-data materialize-data`: it restores the pinned data release
  `data-mondo-16469cc957537704` (Mondo `releases/2026-11-03`) from this repository's GitHub
  releases, verifies the `mondo.sqlite.gz` and expanded SQLite SHA-256 and the schema, and
  atomically selects `/data/current`. The server mounts the volume read-only
  (`MONDO_LINK_DATA__DB_FILENAME=current/mondo.sqlite`).
- `/health` adds `release_identity.data_identity` (`expected` from the pin, `actual` re-proved
  from the served bytes); `container-release.json` adopts `data_identity_contract: runtime-v1`
  with the `immutable-bundle` smoke profile, so every release proves the data it serves.

### Removed

- `docker/entrypoint.sh` (boot-time `mondo-link-data refresh`) and the compose `refresh`
  service. `make data` / `make data-refresh` remain for a source checkout.

### Added

- Data-release pipeline (genefoundry-router#63 option A): `mondo-link-data build --reproducible`
  pins `build_utc` to the OBO's `Last-Modified` and omits the build duration, so the same
  release files always build to the same SQLite bytes; `mondo-link-data package` writes the
  content-addressed `data-mondo-<sha16>` assets (gzip bundle, manifest with the Mondo release
  version, owner authorization, `SHA256SUMS`). `.github/workflows/data-release.yml` downloads
  each file once per weekly run and publishes through the owner-reviewed `data-release`
  environment.
- `release/data-authorization.json`: the repository owner's 2026-11-13 redistribution decision
  for the CC BY 4.0 Mondo release, with the licence statement, attribution and change notice.

### Fixed

- The ancestor closure was emitted in set order, which varies with `PYTHONHASHSEED`, so two
  builds of the same release differed byte-for-byte; ancestors are now emitted sorted.

### Changed

- The SQLite snapshot uses a rollback journal instead of WAL so it can be served from a
  read-only mount.

## [0.5.6] - 2026-11-13

### Changed

- CI: re-pin the reusable container CI/release workflows to genefoundry-router v0.10.14 (`bda1aca`), which fixes the release re-run/recovery path (genefoundry-router #277).

## [0.5.5] - 2026-11-11

### Security

- Fleet dependency sweep: joserfc 1.8.0 (GHSA fixes for 1.7.5/1.7.6), fastmcp and
  fastmcp-slim 3.4.11 (floor raised to >=3.4.10), opentelemetry-api 1.45.2; other
  Python dependencies refreshed; Actions pins bumped (setup-python v7.1.0,
  setup-uv v10.3.3, codeql-action v4.39.1).

## [0.5.4] - 2026-10-28

### Fixed

- Re-release of 0.5.3: pin the router reusable workflows to genefoundry-router v0.10.10, whose
  refreshed control ledger lets the container release pass "Enforce fleet release controls" (0.5.3 was
  tagged but never published).

## [0.5.3] - 2026-10-28

### Security

- Authlib 1.9.1 (CVE-2026-96760 critical, CVE-2026-114615/114616 high) and dnspython 2.9.0
  (CVE-2026-114605 high); both transitive, lock-only bump.

## [0.5.2] - 2026-10-20

### Security

- certifi 2026.10.19: drops emSign root CAs whose intermediate CA keys were compromised (critical).

### Changed

- Unify on Python 3.14 (`requires-python`, ruff/mypy targets, CI single-version matrix, router reusable workflows v0.10.5); Dependabot no longer proposes Python minor jumps.

## [0.5.1] - 2026-10-20

### Security

- Upgrade `mcp` to 1.30.0 and raise its floor to `>=1.30.0` (fixes the open Dependabot medium-severity alert).

### Changed

- Dependency bumps: `ast-serialize` 0.13.1, `fastapi` 0.143.2, `librt` 0.16.0, `mypy` 2.4.0, `orjson` 3.13.0, `pydantic` 2.14.1, `pydantic-core` 2.50.1, `pydantic-settings` 2.16.1, `ruff` 0.17.1, `typer` 0.27.3, `typing-inspection` 0.4.4.
- CI action pins: `astral-sh/setup-uv` v10.3.0, `github/codeql-action` v4.38.3, `actions/upload-artifact` v7.0.2; reusable container workflows pinned to genefoundry-router v0.10.4.

## [0.5.0] - 2026-10-04

### Added

- FTS5 trigram fuzzy matching across MONDO primary labels and synonym tables (#86).
- Return matched synonym metadata (`matched_synonym`, `matched_synonym_metadata`) and numeric `match_confidence` in standard response envelopes.
- Fall back to synonym matching and rank by match quality in disease resolution and search endpoints when exact primary label matching yields no results.

## [0.4.9] - 2026-10-03

- Update FastAPI and pytest-mock to the current dependency releases.

## [0.4.8] - 2026-10-03

### Security

- Refresh targeted dependency security updates, including PyJWT, and pin reusable container workflows to the verified router v0.9.3 source.

### Changed

- Refresh the digest-pinned Python 3.14 slim base image and update pinned GitHub Actions.

## [0.4.7] - 2026-09-18

Maintenance release for consolidated Dependabot updates and workflow pins.

## [0.4.6] - 2026-09-14

Maintenance release.

## [0.4.5] - 2026-09-02

- Deploy: declare the image's numeric uid:gid in docker/docker-compose.npm.yml so the fleet
  controller can deploy the service; a guard test keeps `user` out of the release Compose files.

## [0.4.4] - 2026-08-31

- Updated fleet dependencies and immutable CI action pins, including the trusted
  router container workflows.

## [0.4.3] - 2026-08-10

Maintenance release for the consolidated Dependabot refresh. No application
behaviour changed.

### Changed

- Refreshed the locked Python dependency set, including the coordinated
  `cryptography` 50.0.0 update, and raised exercised dependency floors for
  uvicorn, Typer, FastMCP, and Ruff to match the resolved environment.
- Re-pinned the reusable container CI and release workflows to the released
  GeneFoundry router v0.7.6 standard at
  `84c6ac1fc0eb26f7dfa093cc6394eee3c44d4222`.

## [0.4.2] - 2026-07-30

Ships and tests on Python 3.14. No runtime behaviour change.

### Changed

- **Runtime interpreter is now Python 3.14.** `docker/Dockerfile` re-bases both the
  `builder` and `prepared` stages onto
  `python:3.14-slim@sha256:cea0e6040540fb2b965b6e7fb5ffa00871e632eef63719f0ea54bca189ce14a6`,
  the fleet-current digest (clingen, mgi, orphanet and 10 further siblings already run
  it). The in-image pip cleanup already used `python*` globs and needed no edit.
- **`container-release.json` `data.image_allowlist` repointed to `python3.14`.** This is
  the coupling that made Dependabot's Dockerfile-only bump unlandable: the router's OCI
  content inspector matches those paths literally against tar member names, so re-basing
  relocates the declared data-bearing files and the allowlist then matches nothing.
  Verified against the exported OCI layers of an actual local build — all four members
  (two under `home/app/web/`, two under `opt/venv/lib/python3.14/site-packages/`) match
  the declared list exactly.
- **CI now tests on the interpreter the image ships.** `ci.yml` moves `python-version`
  3.12 → 3.14. This is the substantive half of the change: before it, no gate had ever
  executed the 3.14 runtime that a bare base bump would have deployed.
- **`uvicorn[standard]` floor raised `>=0.46.0` → `>=0.52.0`.** 0.52.0 is what `uv.lock`
  has pinned since 0.4.1, so the floor now states a version this repo actually
  exercises.
- Classifiers gain `Programming Language :: Python :: 3.14`.

### Notes

- **`requires-python` stays `>=3.12`, and so do ruff `target-version` and mypy
  `python_version`.** Raising the floor to `>=3.14` was tried and reverted on CI
  evidence: the pinned reusable workflow `genefoundry-router/_container-ci.yml@86b11f7e`
  sets up only Python 3.12 and then runs `uv lock --check` in the caller repo, which
  aborts with `No interpreter found for Python >=3.14 in managed installations or search
  path`. Fixing that properly means re-pinning the reusable workflow, which is
  operator-gated and out of scope. The floor is a packaging lower bound, not a claim
  about the tested runtime; the tested runtime is 3.14 and matches the image.
  orphanet-link reached the same conclusion independently in its own 3.14 migration.

## [0.4.1] - 2026-07-30

Maintenance release. **Dependabot coverage was added to this repository for the first
time** and the drift that its absence had hidden was swept. No runtime behaviour change.

### Added

- **`.github/dependabot.yml` — this repo had never been watched.** Its standing "0 open
  Dependabot PRs" signalled a missing watcher, not health: without a config, Dependabot
  runs *security* updates only, so the single automated bump this repo ever received was
  the mcp 1.28.1 security PR (#29), and no *version* update ever ran for Python deps,
  pinned GitHub Actions or the digest-pinned Docker base. Adopts the fleet-canonical
  config (uv at `/`, github-actions at `/`, docker + docker-compose at `/docker`; weekly
  Monday Europe/Berlin, staggered 04:00/04:15/04:30/04:45, limit 5).

### Changed

- **Swept the accumulated lockfile drift** (`uv lock --upgrade`, 30 packages). Runtime:
  fastapi 0.137.1→0.141.1, uvicorn 0.49.0→0.52.0, fastmcp 3.4.4→3.4.5, mcp 1.28.1→1.29.0,
  typer 0.26.7→0.27.0, websockets 16.0→17.0, sse-starlette 3.4.4→3.4.6, certifi
  2026.5.20→2026.7.22, plus transitive bumps. Dev: ruff 0.15.17→0.16.0, mypy 2.1.0→2.3.0,
  pytest 9.1.0→9.1.1, coverage 7.14.1→7.15.2. `pyproject` floors are unchanged — this
  repo's convention is a permissive floor plus a major upper bound, and every locked
  version stays inside its declared bound.
- **Ruff rule selection is pinned with `select` instead of `extend-select`.** ruff 0.16
  grows the implicit default rule set from 59 to 413 rules, which `extend-select` would
  silently inherit. The rule list is unchanged and already supersets ruff's pre-0.16
  default (E4/E7/E9 + F), so the enforced policy is byte-identical — it is now decided
  here rather than upstream.
- **Bumped the pinned GitHub Actions** (all SHAs verified against upstream tag refs, with
  annotated tags dereferenced): `actions/checkout` v7.0.0 → v7.0.1 and, in
  `container-security.yml`, v6.0.3 → v7.0.1 so all five call sites are one version;
  `actions/setup-python` v6 → v7.0.0; `astral-sh/setup-uv` v8.2.0 → v9.0.0.
- **Bumped the digest-pinned `python:3.12-slim` base** from `sha256:423ed6ab`
  (3.12.13-slim-trixie, 2026-06-24) to `sha256:57cd7c3a` (3.12.13-slim-trixie,
  2026-07-14) — same Python, same Debian series, three weeks of OS package updates.
  Verified by a full local `docker build`.

### Fixed

- **Corrected a lying SHA-pin comment.** `github/codeql-action` was labelled `# v4`, but
  that pin is an annotated *tag object* which dereferences to v4.35.3 — the comment named
  a floating major while the pin is immutable. The comment now names the real version; the
  SHA is deliberately unchanged.

## [0.4.0] - 2026-07-15

MCP contract hardening in response to the live fleet audit (issue #25: 9 confirmed
defects, 2 high). Adopts Tool-Surface Budget Standard v1 and Tool-Schema Documentation
Standard v1, and closes the fleet-wide `isError`/`error_code` gaps against the vendored
Behaviour Conformance v1 gate (now run in CI).

### Changed

- Re-vendored the behaviour conformance gate from genefoundry-router `56db958`
  (`docs/conformance/behaviour.py` blob `c69801687`) so live MCP contract checks
  treat not-found example probes as inconclusive and keep empty auxiliary objects from hiding counted rows.

### Fixed

- **[HIGH] search_diseases no longer ranks veterinary terms above the human disease.**
  Ranking was raw BM25, whose length-normalisation sank a well-annotated human term
  (synonyms + a long definition) below a bare veterinary variant sharing the query
  tokens — so "cystic fibrosis" returned "cystic fibrosis, pig" at rank 0 and the human
  MONDO:0009061 at rank 9. Ranking now applies, IN SQL (before the limit/offset window),
  an exact primary-label boost and a human-disease prior (Mondo's non-human-animal branch
  is demoted below human terms), then BM25 within each tier. `total` is unchanged (a COUNT
  over the same MATCH), so it stays invariant under `limit`.
- **[HIGH] resolver candidates now carry names.** `resolve_disease` (ambiguous / not_found
  / obsolete `replaced_by`) returned bare MONDO ids with no labels in every response mode,
  forcing a second call to disambiguate. Each candidate/replacement now carries its trusted
  DB `name` (plus a fuzzy `score` when present). The name is RE-DERIVED from the DB by the
  grammar-validated id — never copied from the exception, whose free-text could carry
  prompt-injection prose surviving code-point stripping; when the DB cannot vouch for an id
  the candidate stays id-only. Only long free-text definitions remain fenced as untrusted.
- **Every error envelope now carries MCP `isError: true`** (Response-Envelope v1), whether
  the tool body RAISES or RETURNS the error — both routes go through the chokepoint that
  returns a `ToolResult(structured_content=…, is_error=True)` instead of a bare dict, so a
  client branching on `isError` always sees the failure with the structured envelope intact.
- **`error_code` is the closed six-value enum** (`invalid_input`, `not_found`,
  `ambiguous_query`, `upstream_unavailable`, `rate_limited`, `internal`), typed and coerced
  at the emit point so a stray legacy code can never reach the wire. The local Mondo index
  is this server's only upstream, so `data_unavailable`→`upstream_unavailable` and
  `internal_error`→`internal`; neither legacy code is emitted.
- **A malformed MONDO id is reported as `invalid_input` (field `term`), not `not_found`.**
  `get_disease("MONDO:abcxyz")` was indistinguishable from a well-formed-but-absent id;
  the two now carry different codes so the model applies the right repair.
- **map_cross_ontology `prefixes` is a declared enum, validated before stripping.** It was a
  bare `list[str]`: a bogus source matched nothing and returned `count: 0, success: true`
  (silent omission, forbidden by Response-Envelope v1.1), and `prefixes=[" "]` stripped to
  `[]` and returned EVERY source. It is now the first-class closed set (an `enum` in the
  schema, so a validating client pre-checks and pydantic rejects an unknown/blank value with
  `invalid_input` before the body); the service revalidates raw values before stripping.
- **`response_mode=minimal` narrows a record's collections, it never deletes them.** minimal
  on `get_disease` dropped `xrefs`/`parents`/`children` entirely; it now keeps every
  populated collection, narrowing each row to its stable identifier — a record's payload can
  no longer silently vanish. Likewise an unknown `fields` projection is now `invalid_input`
  (field `fields`) naming the projectable keys, not a silent anchors-only success.
- **The batch item cap (1..50) is declared in the input schema** (`minItems`/`maxItems`)
  and an over-cap call names the constraint ("must have between 1 and 50 items") instead of
  a generic message.
- **get_diagnostics no longer promises a `mapping` count it never returned**, and its
  declared `outputSchema` (which named six properties the payload never carried) is gone.

### Changed

- **Tool surface cut ~7,282t → ~4,180t** by suppressing every tool's `outputSchema`
  (`output_schema=None`; 43% of the old surface, a field no model reads and the MCP spec
  makes optional) and disabling `$ref` dereferencing. `structuredContent` is unaffected.
- **resolve_disease standard/full now return the fenced `definition`**, so `response_mode`
  meaningfully widens the payload (and a standard resolve can skip a get_disease round trip);
  the previously-declared-but-never-returned `definition` field is now real.
- **Batch rows carry `index` on every row** (success and failure) for uniform correlation;
  a failure row still omits the raw input (an unresolved value must not be echoed).
- **map_cross_ontology drops the `fields` projection parameter** (its `prefixes` filter
  covers narrowing); `get_disease`/`get_disease_batch` keep `fields`.
- Discovery surface (capabilities, reference notes, server instructions) updated to match:
  the closed error taxonomy, the new search-ranking semantics, and the field-projection scope.

### Added

- Vendored **Behaviour Conformance v1** gate (`tests/conformance/behaviour.py` +
  `test_behaviour_v1.py`, byte-identical from the router) and wired the behaviour probe into
  `conformance.yml`. The line-budget checker now exempts vendored conformance probes (derived
  from each file's own docstring marker).

## [0.3.6] - 2026-07-14

### Changed

- **The NPM deployment pulls the released image instead of building from source.**
  `docker/docker-compose.npm.yml` carried `build:`, so a deploy rebuilt the image on the
  server even though CI had already published an attested, digest-addressable image to
  GHCR. It now requires `MONDO_LINK_IMAGE` pinned to a digest and fails closed when it is
  unset. Nothing else in the overlay changed: `container_name`, the Compose project name,
  the healthcheck (including the long first-boot `start_period`), networks and volumes are
  all preserved, so the deployed topology and the persisted Mondo SQLite index are
  untouched.

## [0.3.5] - 2026-07-13

### Fixed

- Re-pin the reusable container CI and container release callers to the
  corrected GeneFoundry router release standard
  (`86b11f7ed062ed84dfddcbd309e34da88f3dae5b`), so the signed release evidence
  states the data contract this repository actually declares. The previous
  standard hardcoded a `data-independent` contract and `{"mode":"none"}` data
  requirements, which understated this `data-bound` / `upstream-live` service in
  its signed manifest and silently skipped the data-binding assertion that the
  captured data identity equals the declared artifact. Research use only.

## [0.3.4] - 2026-07-13

### Fixed

- Re-pin the reusable container CI and container release callers to the
  corrected GeneFoundry router release standard
  (`58d011d9c72efe90337244342fdec703f2b5b4b9`), which repairs seven latent
  defects in the previously pinned revision that prevented the container
  release workflow from completing. Research use only.

## [0.3.3] - 2026-07-13

### Security

- Adopt the GeneFoundry router container-release standard with SHA-pinned
  reusable CI/release callers, typed release configuration, digest-only
  production Compose, complete OCI labels, and code-only image content policy.

## [0.3.2] - 2026-07-11

### Security (defense in depth)

- Closed the last FastMCP-core not-found reflection residual. FastMCP core / the
  MCP SDK reflected the caller's own requested tool name, resource URI, or prompt
  name -- with any control/zero-width/bidi/NUL code points or injection prose --
  into log/telemetry sinks (and, for `prompts/get`, into the caller-visible error
  frame) BEFORE this repo's middleware ran. Added a Layer-3 protocol backstop that
  severs `Unknown prompt: '<name>'` (and any raw unknown-tool/resource dispatch
  error) into a fixed, input-free message, and extended the Layer-5 log-scrub
  filter from the single `fastmcp.server.server` prefix rule to a marker-based
  filter on every source logger -- root/`mcp.shared.session` (the malformed-URI
  `-32602`), `mcp.server.lowlevel.server` ("Tool cache miss"),
  `fastmcp.server.mixins.mcp_operations` ("Handler called"), the `fastmcp` parent,
  and their non-propagating Rich handlers -- at all levels (DEBUG included).
  Caller self-reflection surface (low-medium); no success schema or envelope shape
  changed. Research use only.

## [0.3.1] - 2026-07-11

### Security (defense in depth)

- Caller-visible error messages and structured fields are built from
  fixed/validated values (no exception/upstream prose) and sanitized of
  control/zero-width/bidi/NUL code points; the local DB path, decode failures,
  unknown tool names, and unknown resource URIs are no longer echoed or logged
  raw. Research use only.

## [0.3.0] - 2026-07-11

### Changed (BREAKING)

- **Upstream Mondo definitions are now fenced as Response-Envelope Standard
  v1.1 `untrusted_text` objects.** `get_disease`'s `/definition`,
  `search_diseases`'s `/results/*/definition` and `/results/*/definition_snippet`,
  and `get_disease_batch`'s `/results/*/definition` (which reuses `get_disease`)
  no longer return a bare string: each is now
  `{kind: "untrusted_text", text, provenance: {source, record_id, retrieved_at},
  raw_sha256}`. This is defense in depth against prompt injection embedded in
  upstream ontology prose -- the router already treats a `kind: untrusted_text`
  subtree as opaque. Clients reading the definition field must switch from
  `record["definition"]` to `record["definition"]["text"]`. Research use only;
  not clinical decision support.

### Added

- `mondo_link/mcp/untrusted_content.py`: the v1.1 fencing primitive
  (`fence_untrusted_text`, `UntrustedText`, `UntrustedTextProvenance`) plus an
  `enforce_untrusted_text_limits` guard (2 MiB/object, 128 objects, 8 MiB
  total per response), copied from the fleet's released PubTator reference.

### Security (defense-in-depth hardening)

- **No fence-bypass via sparse fieldset.** The `fields=` projector
  (`select_fields`) now treats a fenced `untrusted_text` object as an opaque
  leaf: `fields=["definition.text"]` returns the whole typed wrapper, never the
  bare `text` stripped of `kind`/`provenance`/`raw_sha256`.
- **Snippet digest over true raw bytes.** The compact `definition_snippet` is
  truncated from the RAW definition preserving internal tab/LF/CR (no
  whitespace collapse before fencing), so its `raw_sha256` covers the snippet's
  real pre-normalization bytes.
- **Whole-response limit enforcement in `get_disease_batch`.** Every fenced
  definition across all batch rows is aggregated into one
  `enforce_untrusted_text_limits` call; a breach surfaces as a typed
  `invalid_input` error (never a masked `internal_error`).
- **List-item schema declares the literal.** The `get_disease_batch` item
  schema now declares `definition` as the `untrusted_text` object (`kind`
  literal), not hidden behind `additionalProperties`.
- **Strict fenced-field schema.** The `untrusted_text` output schema now
  declares `kind` as `const: "untrusted_text"` and requires
  `[kind, text, provenance, raw_sha256]` (and provenance
  `[source, record_id, retrieved_at]`), so a malformed/partial object no longer
  validates under `additionalProperties`.
- **Limits enforced over the emitted response.** `get_disease` now enforces the
  v1.1 ceilings over the fenced objects actually present in the FINAL,
  post-projection payload, so `response_mode="minimal"` or a sparse fieldset
  that omits the definition never fails on a definition the caller never sees.

## [0.2.0] - 2026-07-10

### Security

- Enforce exact configurable Host and Origin allowlists across every HTTP
  route, with safe loopback defaults, wildcard rejection, explicit production
  proxy hosts, and native FastMCP protection in depth. FastMCP is upgraded to
  3.4.4 while preserving structured argument-validation error envelopes.

### Changed (BREAKING)

- Host and Origin admission is now default-deny outside the configured
  loopback values. Non-loopback and reverse-proxy deployments must list their
  exact public names in `MONDO_LINK_ALLOWED_HOSTS` and browser origins, when
  used, in `MONDO_LINK_ALLOWED_ORIGINS`.

## [0.1.4] - 2026-07-10

### Security

- Harden Mondo release acquisition with exact-host validated redirects,
  source-specific policies, configurable size and time limits, and atomic
  replacement that preserves the previous valid artifact on failure.

## [0.1.3] - 2026-07-07

### Added

- **Per-call clinical-use disclaimer (`_meta.unsafe_for_clinical_use`):** every
  MCP tool response now carries `"unsafe_for_clinical_use": true` in `_meta`,
  on both the success and error envelope paths, at every `response_mode`
  (`minimal` included, which otherwise strips `_meta` down to `{tool,
  request_id}`). Previously the research-use / not-clinical-decision-support
  notice was surfaced only once via `get_server_capabilities`
  (`research_use_only` / `research_use_notice`, still present and unchanged);
  this fleet-wide disclaimer standardization makes the notice visible on the
  response an LLM client actually reads, per call. Purely additive: no
  existing `_meta` key is renamed, removed, or restructured.

### Security

- Adopt the GeneFoundry Container & Deployment Hardening Standard v1: digest-pinned
  base image, `.dockerignore`, read-only rootfs + tmpfs scratch + writable data
  volume, `cap_drop: ALL`, `no-new-privileges`, `init`, mem/cpu/pids limits on the
  base compose, a new expose-only `docker-compose.prod.yml`, and a CI container
  scan + SBOM workflow (Trivy). Also fetch the Mondo OBO release over `https://`
  (scheme only; no checksum infra changes).
- **Inbound-boundary hardening:** the base `docker-compose.yml` now loopback-binds
  the published host port (`127.0.0.1:…`) so copying it to a server never publishes
  the unauthenticated backend on the public IP (production still fronts it via the
  prod/npm overlays, `ports: !reset []`). Credentialed CORS is disabled
  (`allow_credentials=False`) — mondo-link holds no cookies/session, so it was
  meaningless — and the app now fails closed at startup on the
  `allow_credentials=True` + wildcard-origin footgun. The unauthenticated
  diagnostics surface and the data-refresh logs now report the db **filename**
  only, never the absolute on-disk path (no filesystem-layout leak). Both compose
  and CORS guards are locked by new unit tests.

### Token-efficiency pass

- **Tiered `_meta` by `response_mode` (token tax):** the per-call `_meta` block is
  now sized to the requested verbosity instead of repeating everything on every
  call. `minimal` returns only `{tool, request_id}`; `compact` (default) keeps
  `next_commands` (workflow guidance) and `capabilities_version` (the warm-client
  cache key) but drops the `elapsed_ms` echo; `standard`/`full` add `elapsed_ms`.
  The universal `next_commands` invariant now holds for `compact` and richer;
  `minimal` is the explicit opt-out (still recorded server-side / via diagnostics).
- **Deduped `map_cross_ontology` targets:** multiple rows for the same target id
  (an OBO xref plus an SSSOM mapping, or two predicates) collapse into **one entry
  per `object_id`** carrying the strongest `predicate`/`origin` and a `predicates`
  list (only when >1) — mirroring the `resolve_xref` fix. The wasteful
  `source: null` of OBO xrefs is dropped. Fewer tokens, same information.
- **Cross-reference target labels:** cross-references now carry the target term's
  human-readable `name` when known (from the SSSOM `object_label`, persisted in a
  new `xref.object_label` column; schema v2). So `map_cross_ontology` /
  `get_disease.xrefs` answer "what *is* OMIM:182212" without a follow-up call;
  OBO-only targets simply omit `name`. The repository reads the column tolerantly,
  so an index built before v2 keeps working (label absent, no crash).
- **Value-vs-name errors disambiguated:** a wrong **type** on a known argument (e.g.
  `prefixes="OMIM"` instead of `["OMIM"]`) now reports the expected type with a
  concrete example (`expects an array, e.g. ["OMIM", "ORPHA"]`) and carries the
  shape in `allowed_values` — no longer dumping the list of valid argument *names*
  (which is reserved for genuinely unknown arguments).
- **`error_rate` noise suppressed:** `get_diagnostics.runtime.error_rate` is
  withheld (`null`) until the sample is meaningful (≥20 requests); raw
  `requests`/`errors` counts are always reported. A single early failure no longer
  reads as an alarming ratio.
- **Acronym resolution (verified + locked):** clinical acronyms that live as Mondo
  synonyms (e.g. `ADPKD`) resolve via the exact-synonym path regardless of case;
  regression coverage now guards the case-insensitive acronym path.

### Added

- **Acronym / fuzzy resolution:** `resolve_disease` now falls back to a
  conservative FTS match (`match_type: "fuzzy"`) for a near-miss or acronym-like
  label with no exact id/xref/label match. It resolves only a clear single winner
  (absolute score floor + dominance over the runner-up); a near-tie returns
  `ambiguous_query` with candidates, and anything weaker returns `not_found` with
  suggestions. `get_disease` stays strict (non-fuzzy) so record retrieval never
  silently guesses.
- **Batch tools:** `resolve_disease_batch(queries=[...])` and
  `get_disease_batch(terms=[...], fields=)` resolve/fetch up to 50 items in one
  round trip with **partial success** — each item returns its record or its own
  `ok=false`/`error_code`/`message`, and the call never fails wholesale (an
  over-cap call returns a single `invalid_input`).
- **Deploy-freshness guard:** `scripts/check_deployed_freshness.py` plus
  `make verify-deploy URL=<server>/diagnostics` fail a deploy whose live
  `build.git_sha` does not match local HEAD — the recurrence guard against
  shipping a green local tree whose fixes never reached the container.
- Regression coverage for the `ambiguous_query` path (a label shared by two
  distinct Mondo terms), end-to-end through the facade envelope.

### Fixed

- **Output-schema leak (P0):** `get_disease.xrefs` and `map_cross_ontology.mappings`
  are grouped-by-prefix objects but were declared as `array` in their
  `output_schema`, so FastMCP rejected the tool's own valid output and surfaced a
  raw `{...} is not of type 'array'` string instead of an envelope. Schemas now
  declare the grouped-object shape. A new `tests/unit/test_output_schemas.py`
  round-trips every tool's real output (all response modes + error cases) through
  its declared `output_schema`, so this class of drift fails CI.
- `resolve_xref.total` reported only the returned page size (never the full match
  count), so it could silently truncate without setting `truncated`; it now uses a
  true distinct-term count.
- **`resolve_xref` row/total mismatch:** a term reachable via several mapping rows
  for the same external id (e.g. an OBO `equivalentTo` xref plus an SSSOM
  `exactMatch`) was returned once per row, so `returned` could exceed the
  distinct-term `total` and break a client paging off `total`. The reverse lookup
  now collapses to **one row per distinct Mondo term** (keeping its strongest
  predicate), so `returned <= total` always holds and offset-paging advances by
  whole terms.
- **`get_server_capabilities` missing `_meta.next_commands`:** the discovery root
  omitted `next_commands`, contradicting both the universal `_meta` invariant and
  its own `per_call_meta` contract (which lists `next_commands` as guaranteed). It
  now chains into the canonical `resolve_disease` → record workflow plus a
  `get_diagnostics` freshness check.
- **Human-disease prior in fuzzy resolve:** a one-character typo like
  `resolve_disease("Marfan syndrom")` could surface Mondo's veterinary terms
  ("Marfan syndrome, FBN1-related, pig/cattle") above the canonical human term,
  because those names score higher in raw FTS. Fuzzy hits are now fetched in a
  larger pool and stably re-ranked so non-human-animal terms (descendants of
  `MONDO:0005583`) sink below human terms — livestock no longer leads the
  candidates, and a dominant human term resolves cleanly. Genuinely non-human-only
  queries are unaffected (demotion is a no-op when every hit is non-human).

### Changed

- **Documented batch cap:** `capabilities.limits` now advertises
  `max_batch_items` (50) alongside the search/closure/xref limits, sourced from a
  single `constants.MAX_BATCH_ITEMS` shared by the batch tools and the discovery
  surface — previously the cap was discoverable only by tripping it.

### Added

- **Forward pagination (P2):** `search_diseases`, `get_disease_ancestors`,
  `get_disease_descendants`, and `resolve_xref` accept `offset=` and return
  `offset` + `next_offset`; when truncated, `_meta.next_commands` includes a
  ready-to-call forward-page step that advances `offset` without re-sending rows
  (alongside the existing widen step).
- **`capabilities_version` (P2):** a content hash of the discovery contract is
  echoed in every `_meta` (and in `get_server_capabilities`); a warm client diffs
  it to skip re-fetching capabilities while unchanged.
- **Sparse fieldsets (P2):** `get_disease` and `map_cross_ontology` accept
  `fields=[...]` (top-level keys, or dotted into a group e.g. `xrefs.OMIM`);
  identity anchors are always returned.
- **Runtime metrics (P3):** `get_diagnostics` now returns a `runtime` block with
  request/error counts and latency percentiles (p50/p95/p99) from an in-process
  collector.

### Changed

- **Slimmer `search_diseases` (P1):** compact (default) now returns
  `mondo_id + name + score + definition_snippet` (≤140 chars); the full definition
  is reserved for `standard`/`full`, cutting tokens on the broadest-fan-out tool.
- **Answer-embedding `not_found` (P1):** a free-text label miss now attaches the
  closest search hits as `candidates` and chains `_meta.next_commands` straight to
  `get_disease` on the top hit, instead of merely routing back to the search tool.

## [0.1.2] - 2026-07-03

### Fixed

- **MCP `serverInfo.version` now advertises the package version, not FastMCP's.**
  `create_mondo_mcp()` built its `FastMCP(...)` instance without a `version=`
  argument, so the MCP `initialize` handshake reported the FastMCP framework
  version (e.g. `3.4.2`) as the server version. It now passes
  `version=__version__`, so `serverInfo.version` matches the `mondo-link`
  package version and the existing `/health` endpoint.

### Changed

- **Single-source versioning.** `mondo_link.__version__` is now derived from the
  installed package metadata (`importlib.metadata.version("mondo-link")`) instead
  of a hardcoded literal that had drifted to `0.1.0`. `pyproject.toml`
  `[project].version` is now the sole source of truth; a new guard test
  (`tests/unit/test_version_single_source.py`) asserts that the pyproject
  version, installed metadata, `__version__`, and `create_mondo_mcp().version`
  are all one value, preventing future drift.

## [0.1.0] - 2026-06-16

### Added

- Initial release of `mondo-link`, an MCP + REST server grounding disease work
  in the Mondo Disease Ontology.
- **Data plane:** conditional-GET downloader (ETag / Last-Modified) for the
  Mondo OBO + SSSOM Monarch PURLs; `fcntl` build lock; OBO + SSSOM parser with
  transitive `is_a` closure and top-grouping derivation; atomic SQLite builder
  (temp + `os.replace`) with a `meta` provenance table; `mondo-link-data`
  CLI (`build` / `refresh` / `status`).
- **Index:** terms, labels, synonyms, definitions, `is_a` closure, top
  groupings, and a merged OBO + SSSOM cross-reference table with provenance and
  mapping predicate (OMIM / Orphanet / DOID / NCIT / UMLS / MeSH / MedGen /
  SNOMED / GARD), plus deprecated / `replaced_by` handling.
- **MCP plane:** 11 read-only tools — `get_server_capabilities`,
  `get_diagnostics`, `resolve_disease`, `search_diseases`, `get_disease`,
  `get_disease_ancestors`, `get_disease_descendants`, `get_disease_parents`,
  `get_disease_children`, `resolve_xref`, `map_cross_ontology` — each with
  `output_schema`, `READ_ONLY_OPEN_WORLD` annotations, `response_mode`, and
  `_meta.next_commands`. 7-code structured error taxonomy returned via the
  envelope; `mondo://` discovery resources.
- **Server:** FastAPI + uvicorn unified server (`/health` + `/mcp`) and a stdio
  entry point (`mcp_server.py`) for Claude Desktop.
- Docs, Docker, Makefile, and a `make ci-local` gate (ruff format/lint, 500-line
  budget, mypy strict, pytest with ≥80% coverage).
