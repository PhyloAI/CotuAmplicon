# Changelog

All notable changes to CotuAmplicon should be documented in this file.

The format is intentionally simple at this stage and can be expanded later.

---

## v1.0.0-R1 CANDIDATE - 2026-12-11 (branch `v1-rocky96-r1-bounded-correction`; not released — bounded correction on top of the V1.0.0 candidate, pending independent review and PI acceptance)

**R1 is a bounded safety and governance correction pass, NOT a new scientific algorithm or sequencing method.** No barcode/primer rule, threshold, trimming parameter, clustering or consensus behavior, or biological interpretation was added or changed; accepted record-level outputs are unchanged and `scripts/pool_union.sh` is byte-identical to the V1.0.0 parent. The scope was exactly the five corrections below (evidence: per-file before/after SHA-256 in `R1-CORRECTION-REGISTER.tsv` and the WP reports in the R1 project directory).

### Fixed
- **Identifier / path safety (R1-WP01, P1):** sample, gene and lane identifiers are validated by a single-source policy module (`scripts/validate_identifier.py`) before any output is created; path-traversal, absolute-path, separator, control-character, oversized and `.`/`..` identifiers are rejected with per-rule diagnostics (file, field, line) — invalid input is refused, never sanitized. Lane specs and composite `<sample>-<gene>` output-name collisions are checked by the same module, shared by Bash and Python so the rule is stated exactly once.
- **Run-record integrity (R1-WP02, P1):** one invocation = one new output directory (an existing completed or interrupted run directory is refused unchanged); interrupted runs are immutable execution records — no in-place resume; the `.retry` stage-log appendage was removed (every stage log belongs to exactly one invocation); run-record metadata files are written atomically (temp file + single rename).
- **Output manifest (R1-WP03, P2):** `run_record/output_manifest.tsv` now covers every regular output file except `run_record/*` and the actively written `logs/pipeline.log`, eliminating the hash race on the last-appended log line; TSV columns unchanged.

### Changed
- **Conda lock procedure (R1-WP04, P2):** lock generation and reconstruction documentation unified onto the standard Miniforge + `conda` toolchain (`conda list --name … --explicit` exported via temp file with context header, single atomic rename into place; `conda create -y --name … --file` for exact no-solve reconstruction), syntax verified against the current conda CLI documentation; `micromamba` removed from every supported-path document. Environment pins, channels and the vsearch 2.28.1 anchor are untouched; actual lock generation and clean-reconstruction testing remain WP08 (Rocky 9.6 runner required).
- **Repository metadata synchronization (R1-WP05, P2):** `FILE_LIST.txt` regenerated from the actual repository tree (deterministic sort, hidden files included, self-excluded, total count recorded, machine-verifiable); `CITATION.cff` version raised 0.1.0 → 1.0.0 with the obsolete 0.1.0 release date removed and no replacement date until PI authorizes publication; a full cross-document consistency sweep aligned README, Workflow Contract and user docs with the corrected code.

---

## v1.0.0 CANDIDATE - 2026-12-11 (branch `v1-rocky96`; not released — pending independent review and PI acceptance)

Reference environment: Rocky Linux 9.6 (x86_64), single target. Runtime claims for that environment are WP08-pending; everything below is implemented and source/development-domain verified.

### Added
- `envs/cotu_amplicon_rocky96.yml` + `envs/cotu_amplicon_optional_rocky96.yml`: exact-pinned environments (required vs optional split, strict channel priority; every pin existence-verified per channel), `envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md` (reproducible `--explicit` lock + drift policy).
- `scripts/pool_union.sh`: generation-safe multi-lane BARCODE-GENE pooling (staging → byte-sum verification → quarantine-before-activation; never deletes).
- `run_pipeline.sh` multi-lane mode `--lane NAME:R1:R2` (repeatable) with zero-change pooling wiring.
- Run records: `<outdir>/run_record/` — input manifest + SHA-256, config snapshot, software versions, full command, per-stage logs (the `.retry` policy stated here was superseded in R1 — see the R1 section above), `stage_status.tsv` exit codes, output manifest, summary, `RUN_COMPLETED` marker; completed runs are never silently overwritten.
- `demo/`: self-owned synthetic demo with input checksums, example tables/config, expected divide outputs captured from real runs, expected structure; explicit demo-vs-real-data validation statement.
- User documentation rebuilt (first-time-user perspective): `docs/01_installation_rocky96.md`, `02_quick_start.md`, `03_input_preparation.md`, `04_full_workflow.md`, `05_output_interpretation.md`, `06_troubleshooting.md`; `docs/WORKFLOW-CONTRACT-v1.1-candidate.md`.

### Changed
- `run_pipeline.sh`: CWD-independent (repo self-locating), pre-flight input validation with zero-change refusal, fail-fast per stage with preserved exit codes.
- Hard input validation and error paths in `02_merge.sh` (empty-merge detection, tool existence), `03_trim.sh` (self-locating, hardened config parsing), `consensus_pick.py` (shell-free subprocess lists, friendly config errors), `curation_flags.py`, `trim_reads.py`.
- `00_check_env.sh`: failure hint now names the V1 environment files/name.
- `config/config.example.yaml`: documents the `trim:` section.

### Fixed / preserved
- Generation-safe divide (`--force` A1 ownership-manifest quarantine; verified by the accepted A1-R1.1 suite re-run 9/9 win-domain, 3 symlink scenarios platform-deferred) and pooling (B5-R1.1 suite re-run 10/10) — accepted Phase I/II behavior byte-identical on this branch.
- No biological threshold or interpretation was changed.

### Known limitations (candidate state)
- Runtime end-to-end validation on Rocky 9.6 with real project data is pending (WP08, awaiting environment access + project data); environment-lock joint solvability is produced and stamped only there.
- GitHub wiki still carries v0.1.0-era instructions; wiki sync is a release-time step under PI control.

---

## v0.1.0 - 2026-04-16

### Added
- Initial public repository structure for CotuAmplicon
- Linux-first workflow skeleton for tagged Illumina paired-end amplicon data
- Core workflow shell scripts:
  - `workflow/run_pipeline.sh`
  - `workflow/00_check_env.sh`
  - `workflow/01_qc.sh`
  - `workflow/02_merge.sh`
  - `workflow/03_trim.sh`
- Core Python scripts:
  - `scripts/divide_amplicons.py`
  - `scripts/trim_reads.py`
  - `scripts/consensus_pick.py`
  - `scripts/curation_flags.py`
- Example environment file:
  - `envs/cotu_amplicon.yml`
- Example configuration file:
  - `config/config.example.yaml`
- Repository documentation pages:
  - `docs/01_installation.md`
  - `docs/02_quick_start.md`
  - `docs/03_input_format.md`
  - `docs/04_step_by_step.md`
  - `docs/05_troubleshooting.md`
- Initial Wiki framework and user-manual structure
- Troubleshooting, decision-tree, parameter-reference, barcode/linker, consensus/curation, BLAST, reference-database, case-study, and limitations pages in the Wiki draft

### Notes
- This is the first public draft release.
- The project is intended as a community-facing workflow draft rather than a finalized production release.
- Users should read the Wiki together with the repository docs.

### Known limitations
- The workflow is primarily designed for tagged Illumina paired-end amplicon data.
- Barcode logic, adapter assumptions, and consensus interpretation remain dataset-dependent.
- Biological interpretation still requires expert review.
