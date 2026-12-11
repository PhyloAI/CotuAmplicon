# Quick start

Shortest path from a finished install to inspectable results. If you have not installed yet, start at [01_installation_rocky96.md](01_installation_rocky96.md).

## 1. Activate the environment and check it

```bash
conda activate cotu_amplicon_v1
bash workflow/00_check_env.sh
```

The check must end with `[INFO] Environment check finished`. Any `[ERROR]` line names the missing piece and the fix; `[WARN]` lines are optional tools only and are safe to ignore.

## 2. Prepare your files

You need four paths (any location; the pipeline is run from the repository root):

```
your_reads_R1.fastq.gz   paired-end reads (forward)
your_reads_R2.fastq.gz   paired-end reads (reverse)
barcode.csv              header exactly:  barcode,sample
primer.csv               header exactly:  gene,forward,reverse
```

Format rules and worked examples: [03_input_preparation.md](03_input_preparation.md).

## 3. Run the whole analysis with one command

**One sequencing unit:**

```bash
bash workflow/run_pipeline.sh \
  --r1 your_reads_R1.fastq.gz --r2 your_reads_R2.fastq.gz \
  --barcode barcode.csv --primer primer.csv \
  --outdir results
```

**Several lanes, pooled automatically before consensus** (repeat `--lane` per lane, `NAME:R1:R2`; `NAME` must not contain spaces or colons):

```bash
bash workflow/run_pipeline.sh \
  --lane L001:L001_R1.fastq.gz:L001_R2.fastq.gz \
  --lane L002:L002_R1.fastq.gz:L002_R2.fastq.gz \
  --barcode barcode.csv --primer primer.csv \
  --outdir results
```

Optional flags: `--config config/config.example.yaml` (or your own YAML), `--flash-tool <name-or-path>`, `--force` (documented in [04_full_workflow.md](04_full_workflow.md); affects the divide stage only).

The run prints each stage as it starts and stops at the first failure with `[ERROR] stage '<name>' failed (exit N)` — `N` is that stage's own exit code, and its full log is named in the same line. A successful run ends with:

```
[INFO] Pipeline completed successfully (record: results/run_record)
```

## 4. First files to open

1. `results/run_record/run_summary.txt` — mode, stage table, read funnel at a glance.
2. `results/divided/divide_summary.tsv` — how many reads passed primer detection and barcode assignment; where the failures went.
3. `results/divided/barcode_info.tsv` and `primer_info.tsv` — per sample / per gene read counts.
4. `results/consensus/*.top.fasta` — final sequences, one file per sample×gene.
5. `results/reports/curation_flags.tsv` — which of those sequences look short / N-heavy / gapped and deserve your eyes.

What normal looks like and how to judge the numbers: [05_output_interpretation.md](05_output_interpretation.md).

## 5. Good questions after your first run

- Did merge work? (`merged/out.extendedFrags.fastq` much larger than empty; no merge `[ERROR]`)
- Did primer assignment work? (`primer_pass` share in `divide_summary.tsv`)
- Did barcode assignment work, or are reads piling into `BARCODE-MISSING-GENE/`?
- Are `*.top.fasta` files being produced for the samples×genes you expect?
- Anything flagged in `curation_flags.tsv`?

Answers and next actions per symptom: [06_troubleshooting.md](06_troubleshooting.md).

## 6. Re-running

- Re-using `--outdir` after a completed run is refused on purpose. Use a new `--outdir`.
- Re-running only the division on the same output tree: `python scripts/divide_amplicons.py … --force` moves the previous generation to `.divide-quarantine/` — nothing is deleted (see [04](04_full_workflow.md)).
