# Changelog

All notable changes to CotuAmplicon should be documented in this file.

The format is intentionally simple at this stage and can be expanded later.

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
