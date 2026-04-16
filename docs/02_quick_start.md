# Quick start

This document provides the shortest path for running CotuAmplicon.

If you want the full explanation, read:

- `docs/03_input_format.md`
- `docs/04_step_by_step.md`

If you want to get started quickly, follow the commands below.

---

## 1. Activate the environment

```bash
conda activate cotu_amplicon
```

---

## 2. Check the environment

```bash
bash workflow/00_check_env.sh
```

---

## 3. Prepare the required files

You need:

- paired-end reads
- a barcode table
- a primer table
- a config file

Example:

```text
TEST_1.fq
TEST_2.fq
TEST-barcode.csv
TEST-primer.csv
config/config.example.yaml
```

---

## 4. Run the full main workflow

```bash
bash workflow/run_pipeline.sh   --r1 TEST_1.fq   --r2 TEST_2.fq   --barcode TEST-barcode.csv   --primer TEST-primer.csv   --outdir results   --config config/config.example.yaml
```

This command will run:

1. environment check
2. read QC
3. paired-end merge
4. trimming
5. barcode/primer division
6. consensus extraction
7. sequence flagging

---

## 5. Main result folders

After the run, you should see folders such as:

- `results/qc`
- `results/merged`
- `results/trimmed`
- `results/divided`
- `results/consensus`
- `results/reports`

---

## 6. Most important summary files

The first files to inspect are:

- `results/divided/divide_summary.tsv`
- `results/divided/barcode_info.tsv`
- `results/divided/primer_info.tsv`
- `results/consensus/consensus_summary.tsv`
- `results/reports/curation_flags.tsv`

---

## 7. If the full workflow is too much, test the core step first

You can test only the division step:

```bash
python scripts/divide_amplicons.py   results/trimmed/merged.trimmed.fastq   -b TEST-barcode.csv   -p TEST-primer.csv   -o results/divided   -a 14   -m 5*2
```

This is often the most informative first check for real amplicon datasets.

---

## 8. Typical first questions to ask

After the first run, check:

- Did the merge step work?
- Did primer assignment work?
- Did barcode assignment work?
- Were many reads assigned to `BARCODE-MISSING-GENE/`?
- Are consensus files being produced?

---

## 9. What next

After quick start, continue to:

- `docs/03_input_format.md`
- `docs/04_step_by_step.md`
- `docs/05_troubleshooting.md`
