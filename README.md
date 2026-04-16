# CotuAmplicon

A Linux-first workflow for processing tagged Illumina paired-end amplicon data under the Cotu framework, from raw reads to structured barcode/primer-aware outputs, consensus sequence candidates, and review-oriented diagnostic tables.

---

## What CotuAmplicon is

CotuAmplicon is designed for projects in which users need a reproducible, step-by-step workflow for tagged amplicon datasets, especially when the key challenge is not maximal genomic breadth, but rather:

- dense sample coverage
- marker-level comparability
- practical processing of many tagged amplicon samples
- transparent handling of real datasets in which some reads may not have ideal barcode structure

The workflow currently supports a processing chain that includes:

1. environment checking
2. read quality control
3. paired-end merging
4. trimming
5. barcode and primer division
6. consensus extraction
7. suspicious-output flagging

CotuAmplicon is intended not only as a set of scripts, but as a documentation-rich, community-facing workflow package.

---

## What this repository contains

### Core workflow files
- `workflow/run_pipeline.sh`
- `workflow/00_check_env.sh`
- `workflow/01_qc.sh`
- `workflow/02_merge.sh`
- `workflow/03_trim.sh`

### Core Python scripts
- `scripts/divide_amplicons.py`
- `scripts/trim_reads.py`
- `scripts/consensus_pick.py`
- `scripts/curation_flags.py`

### Configuration and environment
- `envs/cotu_amplicon.yml`
- `config/config.example.yaml`

### Repository documentation
- `docs/01_installation.md`
- `docs/02_quick_start.md`
- `docs/03_input_format.md`
- `docs/04_step_by_step.md`
- `docs/05_troubleshooting.md`

### Project structure guide
- `Initial-project-structure.md`

---

## Documentation

This project provides two levels of documentation.

### 1. Repository docs
These are short, repository-based guides intended to help users get started quickly.

Read in this order:
1. `docs/01_installation.md`
2. `docs/02_quick_start.md`
3. `docs/03_input_format.md`
4. `docs/04_step_by_step.md`
5. `docs/05_troubleshooting.md`

### 2. Full Wiki manual
The GitHub Wiki is the full operational manual for CotuAmplicon.

The Wiki is intended to be:
- a complete user manual
- a step-by-step workflow guide
- a troubleshooting handbook
- a parameter interpretation guide
- a decision-tree support system
- a living knowledge base for real-world workflow cases

Recommended reading order for first-time users:
1. `What CotuAmplicon is`
2. `Before you start`
3. `Installation`
4. `Input files`
5. `Quick start`
6. `Full step-by-step workflow`
7. `Understanding the outputs`
8. `Troubleshooting`
9. `Decision trees`
10. `Known limitations`

If you are using the workflow for the first time, the Wiki should be treated as the main manual.

---

## Quick start

After creating and activating the Conda environment:

```bash
conda env create -f envs/cotu_amplicon.yml
conda activate cotu_amplicon
```

a standard run looks like:

```bash
bash workflow/run_pipeline.sh \
  --r1 sample_R1.fastq.gz \
  --r2 sample_R2.fastq.gz \
  --barcode barcode.csv \
  --primer primer.csv \
  --outdir results \
  --config config/config.example.yaml
```

This runs:
- environment checking
- QC
- paired-end merging
- trimming
- barcode and primer division
- consensus extraction
- curation flagging

For a more detailed explanation, see:
- `docs/04_step_by_step.md`
- the GitHub Wiki

---

## Input expectations

CotuAmplicon is primarily designed for:

- tagged Illumina paired-end amplicon reads
- Linux command-line use
- datasets with barcode and primer tables
- workflows where barcode and primer logic are part of the intended read structure

Supported read file types include:
- `.fq`
- `.fastq`
- `.fq.gz`
- `.fastq.gz`

The workflow expects:
- a barcode table with `barcode,sample`
- a primer table with `gene,forward,reverse`

---

## Output philosophy

CotuAmplicon produces both:
- sequence-oriented outputs
- diagnostic outputs

Important outputs include:
- `BARCODE-GENE/`
- `BARCODE-MISSING-GENE/`
- `divide_summary.tsv`
- `barcode_info.tsv`
- `barcode_sequence_info.tsv`
- `primer_info.tsv`
- `*.top.fasta`
- `curation_flags.tsv`

This is intentional.

The workflow does not assume that all reads are ideal. Instead, it preserves barcode-related and sequence-related diagnostic patterns so that users can inspect them explicitly.

---

## Known limitations

CotuAmplicon is a workflow for structured processing and interpretation support.

It does **not** guarantee:
- perfect barcode assignment in all datasets
- automatic biological truth
- universal support for all sequencing platforms
- automatic resolution of all problematic outputs

The workflow is strongest when used within its intended scope and read together with the Wiki documentation.

For a full statement of limits, see the Wiki page:
- `Known limitations`

---

## Citation

If you use CotuAmplicon, please cite:

1. the CotuAmplicon repository
2. the associated method/application papers relevant to your use case

This repository includes:
- `CITATION.cff`

If a formal release is available, cite the release version used.

---

## License

This repository includes:
- `LICENSE`

The current draft uses the MIT License.

Please read the license file before reuse or redistribution.

---

## Release and versioning

This repository includes:
- `CHANGELOG.md`

For public releases, release notes should be recorded through GitHub Releases.

The initial release draft text is prepared in:
- `RELEASE-v0.1.0.md`

Users should always try to match:
- the repository version
- the workflow scripts
- the docs
- the Wiki pages

when interpreting results.

---

## Recommended repository navigation

If you are new to the project, use this order:

### Fastest route
1. `docs/01_installation.md`
2. `docs/02_quick_start.md`
3. `docs/04_step_by_step.md`

### Full route
1. README
2. repository docs
3. GitHub Wiki
4. changelog and release notes

### Troubleshooting route
1. `docs/05_troubleshooting.md`
2. Wiki `Troubleshooting`
3. Wiki `Error index`
4. Wiki `Decision trees`

---

## Current project status

CotuAmplicon is currently in a documentation-rich public draft stage.

The project already includes:
- workflow skeleton
- script structure
- docs
- wiki framework
- troubleshooting support
- parameter reference
- barcode/linker logic explanation
- consensus/curation explanation
- limitations statement
- case-study pages

This means the repository is already intended to be reusable by new users, not only by the original development team.

---

## Future directions

Recommended next priorities include:

- adding example demo data
- adding example outputs
- expanding BLAST support
- expanding reference-database support
- adding more case studies
- continuing to refine versioned releases

---

## Contact and project use

For reproducibility and long-term maintainability, users are encouraged to rely first on:
- the repository docs
- the GitHub Wiki
- the release notes
- the changelog

If a recurring question appears, it should be added back into the documentation so that the workflow becomes more self-sufficient over time.
