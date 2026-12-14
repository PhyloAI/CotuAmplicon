# CotuAmplicon V1.0.0 — Release Notes

Branch `release-v1.0.0-final-closure` · Baseline `1bf6441` (accepted R1-BC01-BR01
chain) → RELEASE-01 commits `93f6087 · d45ef81 · 97e78a1 · 47a26ad · ebe1d6a ·
b55a708 · 61e882d` → FINAL-CLOSURE commits `0887ab5 · 4096767 · 69ce016 · f3af763`
→ this tree · Prepared: 2026-12-13 · Published: 2026-12-14
Status: **V1.0.0 initial public release — branch `release-v1.0.0-final-closure`
published to GitHub on 2026-12-14 under explicit PI release-preparation
authorization.** The formal version tag, the GitHub Release entry and the
`master` integration are separate PI-authorized release actions; the Rocky 9.6
runtime evidence row below (§7) remains open until the PI-side runner produces
it — no result here claims that runner executed.
Public version identifier: `v1.0.0` (legacy pre-V1 tags are untouched
history; tag creation is a PI-authorized release action).

## 0. What FINAL-CLOSURE-01 changed over the RELEASE-01 candidate

- **BC02 — exact version verification**: `envs/verify_versions.sh` no longer uses
  substring containment; versions are extracted from tool banners and compared by
  exact string equality (trailing zeros significant), FAIL CLOSED on missing /
  unparseable / erroring tools; a `flash`-only merger fallback is reported as
  available but no longer passes the exact-pin check (the `flash2=2.2.00` pin is
  explicitly not satisfied — no FLASH≡FLASH2 equivalence claimed). Independent
  test driver: `tests/r1/test_bc02_version_checker.sh` (17 cases, including
  machine-checked reproduction of the pre-fix wrong acceptance).
- **D4 state-aware + new D5 row**: the suite accepts the two legitimate LOCK
  states (deferred pre-generation / validated post-generation incl. SHA sidecar)
  and ships 6 state fixtures (truncation, missing marker, residue, SHA mismatch…).
- **Docs**: publication↔implementation register entry C-3 corrected against exact
  code facts; install/troubleshooting docs describe the exact-pin semantics;
  LOCK procedure verification step 4 now names the SHA sidecar consumed by D4.
- **Rocky runtime**: remains honestly UNVERIFIED — the local execution host has
  no authorized channel to the Rocky 9.6 server. This release ships (in the
  candidate-package governance layer) a self-auditing server-side execution
  package (`FC01_ROCKY_EXEC/`) that produces install / strict-solve / LOCK +
  reconstruction / demo / A1 real-symlink / B5 evidence end-to-end for PI-side
  execution; results are to be integrated before the formal version tag and
  GitHub Release (see the final execution report).

## 1. Scientific purpose

CotuAmplicon turns **tagged Illumina paired-end amplicon reads** (Cotu-framework
barcoding architecture) into **per-sample×gene consensus sequence candidates**
plus the full review evidence: a read funnel that accounts for every read, QC
flags on every candidate, and a checksummed run record of every input byte,
parameter, tool version, and stage exit. It processes and documents; it never
decides biology. The authoritative behavior description is
`docs/CotuAmplicon_Scientific_Workflow_V1.0.md` — read it (with its registered
publication↔implementation differences, Appendix C) before citing the method.

## 2. Real-research application basis

The workflow was engineered from the production pipeline the PhyloAI team
actually used for Cotu-framework tagged-amplicon studies (Liu et al., 2021 line
of work) — the barcode/linker/primer read architecture, the keep-ambiguity-
visible philosophy, and the divide→consensus→curation chain come from that
production use, generalized and hardened for general users. Honest boundary:
the shipped defaults' relationship to the published method text (identity value;
consensus procedure lineage) is **registered and pending PI ruling** — recorded
openly in the workflow spec Appendix C, never silently reconciled.

## 3. Core capabilities

- **One command, two modes**: `bash workflow/run_pipeline.sh …` (single unit or
  repeated `--lane NAME:R1:R2` with generation-safe pooling).
- **Strict input contract with zero-change pre-flight**: malformed tables,
  identifiers, lanes, or output directories refuse loudly before anything is
  created.
- **Auditable by construction**: `run_record/` nine elements incl. SHA-256
  manifests; completed/interrupted runs are immutable; superseded generations
  are quarantined, never deleted.
- **Three-layer parameters** (CLI > config > code defaults) with per-run echo —
  and PI-protected scientific defaults (`identity 0.97`, `minsize 5`, `topn 1`,
  vsearch 2.28.1) that no engineering pass may touch.
- **Pinned environment** (Miniforge/conda, strict priority) + LOCK procedure +
  one-page dependency manifest + install/verify scripts.

## 4. Applicable data

Illumina paired-end reads from libraries with a 5′ `barcode (5*2) + fixed
linker + forward primer + insert` construct (all three geometry parameters
configurable; `10*1` barcode mode supported). Plain or gzip FASTQ; single- or
multi-lane. Constructs outside this architecture are out of contract (workflow
spec §2, §11.5).

## 5. Target environment

**Rocky Linux 9.6 x86_64 is the single reference platform.** User-level conda
install, no root. Windows/macOS/Ubuntu, containers, and CI are explicit
non-scope.

## 6. Install and usage entry points

- Install: `docs/01_installation_rocky96.md` (manual) or `bash
  envs/install_rocky96.sh` (automated, review-first) → `envs/verify_versions.sh`.
- First run: `docs/02_quick_start.md`; inputs grammar `docs/03`.
- Prove the installation end-to-end on the synthetic demo: `demo/README.md` →
  `python demo/verify_demo.py --results demo_results` (mechanical check).
- Full behavior: `docs/04`, outputs `docs/05`, failures `docs/06`, contracts:
  `docs/CotuAmplicon_Scientific_Workflow_V1.0.md` + workflow contract.

## 7. Verification status (read before reviewing)

| Layer | Status |
|---|---|
| Source: wiring, orchestration, error paths, doc-command consistency | VERIFIED in development domain (integrated suite 12/12 incl. identifier 28/28, run-record 11/11, manifest 7/7, LOCK-state D5 6/6; A1 9P/0F/3-deferred; B5 10/10; BC02 exact-version tests 17/17; demo golden funnel exact) |
| Scientific surface vs accepted baseline | ZERO-DIFF proven (all production scripts/configs/pins/demo golden values byte-identical; whole-chain diff = 11 documentation/inventory files) |
| Runtime on Rocky Linux 9.6 (env solve/LOCK, real tool behavior, symlink semantics) | **NOT VERIFIED — target-platform runner unavailable (recorded BLOCKED—INPUT, zero fabrication); all claims labeled accordingly; no Windows result is presented as a Rocky result. Final closure ships `FC01_ROCKY_EXEC/` (execution package, recovered A1/B5 drivers SHA-registered) to produce this evidence on the PI server; integration gate documented in the final execution report** |

## 8. Known limitations

Authoritative list: workflow spec §11 (nine items) + Appendix C registers.
Headlines: published-vs-implemented consensus lineage open (D-02); identity
provenance open (D-01); reverse-primer acceptance semantics open (D-03); no
chimera detection or ASV denoising; fixed construct architecture; `topn: 1`
discards intra-group diversity; **Rocky 9.6 runtime unverified**; demo
validates software behavior only; all biological interpretation is out of scope.

## 9. Migration from pre-V1 (legacy) releases

1. Create `cotu_amplicon_v1` from `envs/cotu_amplicon_rocky96.yml` (strict
   priority); the legacy `cotu_amplicon` env name/file is not the V1 path.
2. Re-run semantics are protective: any non-empty `--outdir` refuses; divide
   re-runs need `--force` under the ownership-manifest quarantine policy.
3. Documentation set is the numbered guide `docs/01`–`06` + authoritative
   references; legacy guides are history-only.
4. The GitHub wiki sync is a release-time step under PI control (not yet done).

## 10. Development direction

V1.0.0 is a starting point, not a finish line: target-platform validation and
LOCK stamping (the immediate next action, runner-gated); real-data validation
by users; the registered scientific rulings (identity, consensus lineage,
reverse-primer semantics); then iterate on real usage — **build something
useful, release it, learn from real use, improve continuously.**

## 11. What reviewers should do

1. Read `docs/CotuAmplicon_Scientific_Workflow_V1.0.md` (authoritative) and
   `docs/WORKFLOW-CONTRACT-v1.1-candidate.md` (interface boundaries).
2. Cross-check claims against the release-workstream reports and execution
   ledger in the package governance folder.
3. Treat the Rocky runtime row as explicitly open: review design validity, not
   runtime results. Open PI decisions: §8 registers + LICENSE holder wording +
   any DOI assignment.
