# Changelog

All notable changes to CotuAmplicon are documented in this file.
This project aims to keep a human-readable, concise public changelog.

## v1.0.0 (2026-12-15) — initial public release

First public release of CotuAmplicon, a Linux command-line workflow that
processes tagged Illumina paired-end amplicon reads into per-sample, per-locus
consensus sequences with review-oriented, fully accounted outputs.

**Capabilities**

- End-to-end pipeline (one command): environment gate → FastQC → FLASH2 merge →
  positional trim → barcode/primer division → optional multi-lane pooling →
  VSEARCH consensus → curation flags → run record.
- Barcode/primer-aware division with six-class read accounting (per-sample,
  per-gene, per sample×gene, `BARCODE-MISSING-GENE/`, `wrong/`, UNASSIGNED) —
  ambiguous reads are kept visible, never silently discarded.
- Multi-lane processing with generation-safe pooling: superseded pool and divide
  generations are quarantined (moved), never silently overwritten or deleted.
- Consensus picking on VSEARCH 2.28.1 (shipped defaults: identity 0.97,
  minsize 5, topn 1) with per-record curation flags
  (`short`, `too_many_N`, `edge_N`, `contains_gap`, `pass`).
- Reproducibility by construction: every run writes a complete `run_record/`
  (checksummed input and output manifests, config snapshot, software versions,
  full command line, per-stage logs and exit codes, completion marker) and
  requires a fresh output directory.
- Exact-version environment pins (`envs/`), environment presence gate, and
  `verify_versions.sh`; a self-verifying synthetic demo (`demo/`).
- Regression suite (`tests/r1/run_r1_suite.py`) covering identifier/path safety,
  run-record integrity, output manifest, lock-procedure and metadata checks.

**Platform**

- Target platform: Rocky Linux 9.6 x86_64. The workflow was used in the
  associated research analysis on the team's Rocky Linux 9.6 environment;
  this release does not claim a separate, formal platform-validation campaign.

**Known limitations**

- Fixed library-construct model (barcode/linker architecture, forward-primer
  window); other construct layouts are out of contract.
- `identity 0.97` is the shipped default; provenance against the associated
  method narrative is an open, owner-pending item
  (`docs/CotuAmplicon_Scientific_Workflow_V1.0.md`, Appendix C).
- Not an ASV denoiser; no chimera detection/removal, no taxonomic assignment,
  no automatic biological interpretation. Downstream identification is manual.
- The synthetic demo demonstrates software behavior; it is not biological
  validation.
