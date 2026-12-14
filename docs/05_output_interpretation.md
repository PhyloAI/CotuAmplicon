# Output interpretation

What each output means and how to judge whether your run behaved sensibly. The pipeline never declares biological truth — it gives you structured evidence. These are the questions to ask, in the order they catch real problems.

## 1. Start at the funnel: `divided/divide_summary.tsv`

Every read is classified exactly once. Read the counts as a funnel:

```
total reads
  └─ primer_pass            primer found in the expected window   → assigned to a gene
  └─ primer_not_found       → wrong/primer_wrong.fastq
       (of the primer-passing reads:)
       ├─ barcode_valid     full barcode matched the table        → BARCODE-GENE (the good path)
       ├─ barcode_missing / barcode_incomplete / BARCODE-MISSING-GENE (kept for review)
       ├─ barcode_mode_wrong  structure inconsistent with barcode_mode (config)
       └─ barcode_not_in_table  valid-looking barcode, not in your CSV
```

Healthy expectations, in order of diagnostic value:

- **`primer_pass` share.** Very low → wrong primer table, wrong `adapter` length, or reads that are mostly non-target. Inspect `wrong/primer_wrong.fastq` and the FastQC reports.
- **`barcode_valid` vs the failure buckets, given `primer_pass > 0`.** This is the key diagnostic pattern. Zero valid barcodes with passing primers almost always means `barcode_mode` disagrees with your library structure, or the barcode table isn't the one used for this library — it does **not** mean the script is broken.
- **`barcode_not_in_table` dominant** → the CSV doesn't match this sequencing run, or the barcode region is error-heavy. `barcode_sequence_info.tsv` shows exactly which sequences were seen and how often — compare against your wet-lab records.

Per-slice views: `barcode_info.tsv` (reads per sample), `barcode_sequence_info.tsv` (observed barcode sequences + counts), `primer_info.tsv` (reads per gene).

## 2. The four output folders and what they're for

| Folder | Meaning | Typical use |
|---|---|---|
| `BARCODE-GENE/` | both barcode and primer resolved — consensus input | feed downstream |
| `BARCODE/<sample>.fastq`, `GENE/<gene>.fastq` | single-dimension views of the same classified reads | QC views |
| `BARCODE-MISSING-GENE/` | primer-positive but no usable barcode | review; diagnose tagging failure. With `barcode_required: true` these are treated as failures instead of kept |
| `wrong/` | `primer_wrong.fastq`, `barcode_wrong.fastq` | diagnose structure/parameter mismatches |

Real datasets legitimately have untagged or partly-tagged products; the pipeline's job is to keep them visible, not hide them.

## 3. Consensus: `consensus/`

For each `<sample>-<gene>` pile (or the pooled pile in lane mode):

- `*.cons.fasta` — all cluster representatives; headers carry VSEARCH annotations, `;size=N` = how many reads joined the cluster (largest first).
- `*.cons.min.fasta` — after the `cluster.minsize` filter (drops singleton/tiny clusters).
- `*.top.fasta` — the top `cluster.topn` picks per pile: **this is the deliverable.**
- `consensus_summary.tsv` — per-pile read counts, cluster counts, picks.

Interpretation:

- A pile that produced nothing usually has fewer reads than `minsize` — look at the read count in `divide_summary.tsv` for that sample×gene; this is biology/depth, not software failure.
- Very large `size=` with low diversity = a dominant true amplicon; many competing mid-size clusters can indicate chimeras or mixed templates — a review question for you, not an automatic verdict.

## 4. Curation: `reports/curation_flags.tsv`

Columns: `file`, `record_id`, `length`, `n_frac`, `flags`. One row per top-consensus record; `flags` is one of:

| Flag | Meaning | Usual action |
|---|---|---|
| `pass` | within `min_length`, N below threshold, no gaps | likely usable — your judgment stands |
| `short` | shorter than `curation.min_length` | check trimming/merge product lengths |
| `too_many_N` | N fraction above `curation.max_n_fraction` | weak sequencing signal; consider depth/quality upstream |
| `edge_N` | N at read/consensus ends | usually low-quality ends; trimming policy |
| `contains_gap` | gap characters present | inspect alignment/cluster behavior |

The table is a triage list — it points at what to look at; it does not decide which sequences you keep.

## 5. In lane mode: `pooled/` and the pooling manifest

`pooled/BARCODE-GENE/` holds, per `<sample>-<gene>`, the union of that file's records from every lane. `pooling_manifest.tsv` (inside the pool) records per file: total bytes, contributing lane count, and per-lane byte sizes; `pooling_manifest.json` names the lanes and policy. Consensus in lane mode clusters these pooled piles — if you are comparing single vs pooled runs, the difference starts here.

## 6. The run record as evidence

`run_record/run_summary.txt` stitches the whole run together (mode, lanes, stage table with exit codes, per-lane funnels, pooled file counts). `input_manifest.tsv` + `output_manifest.tsv` (SHA-256 per file) let you re-verify later that the files you're publishing are byte-for-byte the ones this analysis produced. The output manifest covers every regular output file except the `run_record/` itself and the actively written `logs/pipeline.log` — the latter is an execution log that keeps growing while the pipeline finishes, so it is deliberately outside the immutable checksum scope; verify it as a log, not as a checksummed deliverable. `software_versions.txt` pins the toolchain for the reviewers of your methods section.

## 7. Honest limits

- The pipeline reports what it saw; it does not know your biology. Low primer pass can be contamination, wrong tables, or an unexpected insert — the tables discriminate, you decide.
- Consensus is a size-ranked cluster representative, not a validated sequence. Flagged records deserve individual review before any downstream claim.
- Thresholds (`identity`, `minsize`, `min_length`, `max_n_fraction`, …) are review parameters under your control ([03_input_preparation.md](03_input_preparation.md) §4). Changing them changes the funnel; document any change against the defaults.
