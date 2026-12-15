# CotuAmplicon

A Linux command-line workflow that turns tagged Illumina paired-end amplicon reads into per-sample, per-locus consensus sequences — keeping every ambiguous read visible in structured, reviewable outputs instead of silently discarding it.

Reference environment: **Rocky Linux 9.6 (x86_64)**. The V1 reference workflow, environment definition, and this documentation set target that environment exclusively.

---

## What this workflow does

One command runs the whole chain:

```
raw paired-end reads
  -> environment gate -> FastQC -> FLASH2 merge -> trimming
  -> barcode/primer division -> (optional multi-lane pooling)
  -> VSEARCH consensus -> curation flags -> run record
```

Inputs are three things: your FASTQ reads, a barcode table, a primer table. The outputs are consensus FASTA per sample×gene plus a set of diagnostic tables (`divide_summary.tsv`, `curation_flags.tsv`, …) that explain where every read went and which consensus sequences deserve review.

Real amplicon data is messy: not every read carries a valid barcode. CotuAmplicon treats this as information, not failure — reads with primer but no usable barcode are kept under `BARCODE-MISSING-GENE/` for inspection, and every run leaves a complete, checksummed record of what happened.

## What you need

| Item | File | Format |
|---|---|---|
| Reads | `sample_R1.fastq.gz` / `sample_R2.fastq.gz` (plain `.fastq`/`.fq` also work) | paired-end FASTQ |
| Barcode table | e.g. `barcode.csv` | CSV header exactly `barcode,sample` |
| Primer table | e.g. `primer.csv` | CSV header exactly `gene,forward,reverse` |
| Environment | `envs/cotu_amplicon_rocky96.yml` (in this repo) | conda env, created from file |

All four go wherever you like; you pass their paths on the command line. Full format rules: [docs/03_input_preparation.md](docs/03_input_preparation.md).

## Install

User-level install, no root: [docs/01_installation_rocky96.md](docs/01_installation_rocky96.md). In short:

```bash
conda create -y --strict-channel-priority -f envs/cotu_amplicon_rocky96.yml -n cotu_amplicon_v1
conda activate cotu_amplicon_v1
bash workflow/00_check_env.sh        # must end with "[INFO] Environment check finished"
bash envs/verify_versions.sh         # exact version pin check (see envs/DEPENDENCIES.md §5)
```

## Run

Single sequencing unit (one pair of FASTQs):

```bash
bash workflow/run_pipeline.sh \
  --r1 sample_R1.fastq.gz --r2 sample_R2.fastq.gz \
  --barcode barcode.csv --primer primer.csv \
  --outdir results
```

Multiple lanes pooled into one analysis (repeat `--lane` once per lane):

```bash
bash workflow/run_pipeline.sh \
  --lane L001:L001_R1.fastq.gz:L001_R2.fastq.gz \
  --lane L002:L002_R1.fastq.gz:L002_R2.fastq.gz \
  --barcode barcode.csv --primer primer.csv \
  --outdir results
```

Options: `--config config/config.example.yaml` (parameters; see [docs/03](docs/03_input_preparation.md)), `--flash-tool`, `--force` (divide-stage re-run only). The command refuses to touch a directory that already holds a completed run.

Each stage's exact behavior, per-stage standalone commands, and re-run/quarantine semantics: [docs/04_full_workflow.md](docs/04_full_workflow.md).

## What to look at after a run

| File | Question it answers |
|---|---|
| `results/run_record/run_summary.txt` | did every stage succeed, and with what inputs/config/versions? |
| `results/run_record/stage_status.tsv` | per-stage exit codes (the fastest failure locator) |
| `results/divided/divide_summary.tsv` (+ `barcode_info.tsv`, `primer_info.tsv`) | how many reads passed primer/barcode, and where did the rest go? |
| `results/consensus/*.top.fasta` | the final consensus sequences |
| `results/reports/curation_flags.tsv` | which consensus sequences are short / N-heavy / gapped and need review |

Reading guide: [docs/05_output_interpretation.md](docs/05_output_interpretation.md). Something failed or looks wrong: [docs/06_troubleshooting.md](docs/06_troubleshooting.md).

## The run record (reproducibility)

Every run writes `<outdir>/run_record/`: input manifest with SHA-256 checksums, config snapshot, software versions, the full command line, per-stage logs, per-stage exit codes, an output manifest with checksums (covering every regular output file except `run_record/` and the actively written `logs/pipeline.log`, which is an execution log outside the checksum scope), and a summary. Every invocation requires a NEW (or completely empty) output directory; re-using a directory that holds any content — completed or interrupted run included — is refused before anything is modified. An interrupted run is preserved as an immutable execution record. To repeat the analysis, use a new output directory. The previous run directory must not be reused or automatically cleaned. Superseded divide/pool generations (direct tool use with `--force`) are moved to `.divide-quarantine/` / `.pool-quarantine/`, never deleted.

## Repository layout

```
workflow/    run_pipeline.sh (main entry) + per-stage scripts + 00_check_env.sh
scripts/     divide_amplicons.py, consensus_pick.py, curation_flags.py, pool_union.sh, trim_reads.py
config/      config.example.yaml
demo/        synthetic demo dataset with expected outputs (see demo/README.md)
envs/        conda environment definitions (required + optional; LOCK procedure)
docs/        user guide (01..06) + authoritative references (below)
tests/       regression suite (tests/r1/run_r1_suite.py) and fixtures
```

Beyond the user guide (`docs/01`–`06`), two reference documents live in `docs/`:

- `CotuAmplicon_Scientific_Workflow_V1.0.md` — the authoritative workflow
  description: stage-by-stage behavior with code-evidence pointers, the parameter
  contract, quality-control points, and the registered publication↔implementation
  differences (read this before citing the method).
- `WORKFLOW-CONTRACT-v1.2.md` — the interface contract:
  exact input/output grammar, failure semantics, and re-run policy.

First run on a fresh install? Verify the software end-to-end with the built-in
[synthetic demo](demo/README.md) before pointing the pipeline at real data.

Advanced users can run any stage standalone — see [docs/04_full_workflow.md](docs/04_full_workflow.md).

## Where to find everything

- **Wiki** (concise guide): <https://github.com/PhyloAI/CotuAmplicon/wiki>
- **Documentation**: `docs/01`–`docs/06` (install → inputs → quick start → full workflow → outputs → troubleshooting), plus the two authoritative references above.
- **Demo**: [`demo/README.md`](demo/README.md) — synthetic dataset with expected outputs.
- **Citation**: `CITATION.cff` (please cite the repository and the associated citation entry).
- **License**: MIT (see `LICENSE`). **Releases**: GitHub Releases; change history: `CHANGELOG.md`.

## Status and scope

- V1 targets Rocky Linux 9.6 x86_64 only. Windows/macOS/Ubuntu compatibility, containers, and CI are explicitly out of scope for this release.
- The workflow was used in the associated research analysis on the team's Rocky Linux 9.6 environment. This release does not claim that a separate, formal platform-validation campaign (environment solve/LOCK, full regression suite on the target, end-to-end re-run) was executed as part of the release.
- CotuAmplicon is not an ASV denoiser: it performs no error-model denoising, no chimera detection or removal, and no taxonomic assignment, and it makes no automatic biological interpretation. Downstream identification (for example BLAST against a reference database you curate) is manual — see `docs/05_output_interpretation.md`.
- `identity: 0.97` is the shipped default; several method-lineage questions remain open with the project owner. Read `docs/CotuAmplicon_Scientific_Workflow_V1.0.md` (Appendix C) before citing method parameters.
- Biological interpretation is yours: thresholds (identity, min-size, lengths) are configuration, and the pipeline makes no automatic biological claims.
