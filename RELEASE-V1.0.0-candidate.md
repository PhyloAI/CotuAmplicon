# CotuAmplicon V1.0.0 — Release Notes (CANDIDATE)

Branch: `v1-rocky96` (commits `252bf29` → this commit) · Prepared: 2026-12-11
Status: **V1.0.0 release candidate for independent review.** Not merged to master, not tagged, not published — per program rules this requires explicit PI approval.

## What V1.0.0 is

The Rocky Linux 9.6 (x86_64) reference workflow for CotuAmplicon: one reproducible command from tagged Illumina paired-end amplicon reads to per-sample×gene consensus sequences and review tables — with pooling, run records, and documentation built to survive audit.

## Highlights

- **One command, two modes.** `bash workflow/run_pipeline.sh …` runs the full chain; repeat `--lane NAME:R1:R2` for multi-lane projects with generation-safe pooling (the accepted `pool_union.sh`, zero reimplementation).
- **Every run is evidence.** `run_record/`: checksummed input manifest, config snapshot, software versions, full command, per-stage logs, per-stage exit codes, output manifest, summary, completion marker. Completed runs are never silently overwritten; superseded generations are quarantined, never deleted.
- **Pinned, reproducible environment.** Human-readable YAMLs (required/optional split, strict priority) + LOCK procedure; every pin existence-verified per channel (WP04 API evidence retained).
- **Docs rebuilt for first-time users** (README + 01–06), a workflow contract (v1.1 candidate), and a synthetic **demo** with checksummed inputs and real-run-derived expected values.

## Verification status (read before reviewing)

| Layer | Status |
|---|---|
| Source: syntax, wiring, orchestration, error paths | VERIFIED in development domain (WP02/06/07/09/11/12 logs in the candidate package) |
| Accepted safety invariants (divide A1 / pooling B5) | RE-VERIFIED byte-identical on this branch (WP09: 9+3-deferred / 10 PASS) |
| Demo deterministic expectations | EXECUTED & EXACT (divide/trim, pure Python) |
| Runtime on Rocky 9.6 (env solve/LOCK, real FLASH2/VSEARCH behavior, real data, symlink tests) | **NOT YET VERIFIED — WP08**, blocked on PI-provided runner access + project data. No runtime claim in any document is asserted beyond this. |

## Migration from v0.1.0 (breaking changes)

1. Environment: create `cotu_amplicon_v1` from `envs/cotu_amplicon_rocky96.yml` (strict priority). The old `envs/cotu_amplicon.yml`/`cotu_amplicon` name is no longer the V1 path.
2. Documentation numbering changed to 01–06 (see `docs/`); the v0.1.0 guides are removed from the branch (history in git).
3. Re-run semantics are now protective: completed `--outdir`s refuse reuse; divide re-runs need `--force` under the ownership-manifest quarantine policy.
4. The GitHub wiki has **not** been updated yet (v0.1.0-era content); wiki sync is a release-time step under PI control.

## Scope exclusions (as approved)

Windows/macOS/Ubuntu support, containers, multi-platform CI, automatic biological interpretation, and BLAST automation are out of V1 scope. The workflow remains Linux-first; only Rocky 9.6 is the reference environment.

## Contents of the candidate package

Full branch tree (exported `git archive`), including: development branch commits, environment files + LOCK procedure, scripts, documentation set + contract, demo with checksums, this file, and `CHANGELOG.md`. Test logs, WP reports, the WP12 final QA report, governance ledger, and the SHA-256 manifest accompany the package as recorded in the program governance folder (`COTUAMP-V1-ROCKY96-WORKFLOW-01/`).

## What reviewers should do

1. Read `docs/WORKFLOW-CONTRACT-v1.1-candidate.md` first — it defines behavior boundaries.
2. Cross-check claims against WP02/06/07/09/11/12 reports and the execution ledger.
3. Treat WP08 as explicitly open: review design validity, not runtime results.
