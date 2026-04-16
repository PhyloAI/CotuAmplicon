# CotuAmplicon

A Linux-first workflow for processing tagged Illumina paired-end amplicon data under the Cotu framework, from raw reads to curated consensus sequences.

## Overview

CotuAmplicon is a command-line workflow designed for dense-sampling amplicon projects in plant systematics and related biodiversity studies. It focuses on a practical problem space where sample number, fixed-locus comparability, and cost-sensitive scaling matter more than maximal genomic breadth.

## Recommended use cases
- dense within-genus or within-clade sampling
- species membership mapping
- hotspot/species-complex screening
- barcode-library building
- targeted re-sequencing of fixed marker panels across many samples
- real-world tagged datasets in which some reads may lack valid barcodes

## Design principles
- **Linux-first**: all core steps are designed to run from the command line.
- **Transparent**: wrong-barcode and wrong-primer reads are retained for inspection instead of silently discarded.
- **Real-dataset aware**: the workflow distinguishes valid-barcode reads, barcode-missing reads, and structurally abnormal reads.
- **Community-friendly**: the workflow is meant to be readable and modifiable by users with limited bioinformatics experience.
- **Cotu-oriented**: consensus extraction is treated as a core step, not an afterthought.

## Main outputs

- `BARCODE/`
- `GENE/`
- `BARCODE-GENE/`
- `BARCODE-MISSING-GENE/`
- `wrong/barcode_wrong.fastq`
- `wrong/primer_wrong.fastq`
- `divide_summary.tsv`

## Key parameters

### `--strict`
If enabled, require consistency between 5' and 3' barcode signals.

### `--barcode-required`
If enabled, reads lacking a valid barcode are treated as failures.
If not enabled, primer-positive reads without valid barcodes are retained in `BARCODE-MISSING-GENE/`.

# README-Wiki cross-link suggestion

Add a section like this to the repository README:

## Documentation

Repository docs:
- `docs/01_installation.md`
- `docs/02_quick_start.md`
- `docs/03_input_format.md`
- `docs/04_step_by_step.md`
- `docs/05_troubleshooting.md`

Full Wiki manual:
- `Wiki/Home`

For first-time users, the recommended order is:
1. Installation
2. Input files
3. Quick start
4. Full step-by-step workflow
5. Troubleshooting
6. Decision trees

