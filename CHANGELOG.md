# Changelog

All notable changes to CotuAmplicon should be documented in this file.

The format is intentionally simple at this stage and can be expanded later.

---

## v1.0.0 CANDIDATE - 2026-12-11 (branch `v1-rocky96`; not released — pending independent review and PI acceptance)

Reference environment: Rocky Linux 9.6 (x86_64), single target. Runtime claims for that environment are WP08-pending; everything below is implemented and source/development-domain verified.

### Added
- `envs/cotu_amplicon_rocky96.yml` + `envs/cotu_amplicon_optional_rocky96.yml`: exact-pinned environments (required vs optional split, strict channel priority; every pin existence-verified per channel), `envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md` (reproducible `--explicit` lock + drift policy).
- `scripts/pool_union.sh`: generation-safe multi-lane BARCODE-GENE pooling (staging → byte-sum verification → quarantine-before-activation; never deletes).
- `run_pipeline.sh` multi-lane mode `--lane NAME:R1:R2` (repeatable) with zero-change pooling wiring.
- Run records: `<outdir>/run_record/` — input manifest + SHA-256, config snapshot, software versions, full command, per-stage logs (`.retry` policy), `stage_status.tsv` exit codes, output manifest, summary, `RUN_COMPLETED` marker; completed runs are never silently overwritten.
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
