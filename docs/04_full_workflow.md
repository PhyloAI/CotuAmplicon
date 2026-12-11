# Full workflow

The complete behavior of `workflow/run_pipeline.sh`: every stage, what it consumes and produces, how failures stop the run, and how re-runs are protected. For just-in-time usage, see [02_quick_start.md](02_quick_start.md).

## 1. One command, two modes

```bash
# single unit
bash workflow/run_pipeline.sh --r1 R1.fastq.gz --r2 R2.fastq.gz \
  --barcode barcode.csv --primer primer.csv --outdir results [--config cfg.yaml]

# multi-lane (repeatable --lane; pooled before consensus)
bash workflow/run_pipeline.sh --lane L001:R1a.fq.gz:R2a.fq.gz --lane L002:R1b.fq.gz:R2b.fq.gz \
  --barcode barcode.csv --primer primer.csv --outdir results [--config cfg.yaml]
```

The two modes are mutually exclusive (`--r1/--r2` with `--lane` is refused). Optional flags: `--flash-tool <name-or-path>`, `--force` (§6), `--help`.

## 2. Stage table (names as they appear in `run_record/stage_status.tsv`)

| Stage | What runs | Produces (under `--outdir`) |
|---|---|---|
| `00_check_env` | `workflow/00_check_env.sh` — tiers: required executables (python, fastqc, vsearch, flash2/flash), required python modules (regex, Bio, yaml), optional (multiqc, mafft), manual-downstream (blastn, makeblastdb) | nothing; hard-fails before compute if a required item is missing |
| `01_qc` (per lane: `01_qc.<NAME>`) | FastQC on R1+R2; MultiQC if installed | `qc/` (HTML, ZIP, optional `multiqc_report.html`) |
| `02_merge` (per lane) | FLASH2 (fallback FLASH); an "exit 0 but nothing merged" result is detected and reported | `merged/out.extendedFrags.fastq` + FLASH's own files |
| `03_trim` (per lane) | positional trim per config `trim:` (default trim5=0, trim3=10) | `trimmed/merged.trimmed.fastq` |
| `04_divide` (per lane) | `scripts/divide_amplicons.py` — primer window search + barcode assignment | `divided/` tree (§3); in lane mode: `lanes/<NAME>/divided/` |
| `05_pool` (lane mode only) | `scripts/pool_union.sh` — generation-safe union of every lane's `divided/BARCODE-GENE` | `pooled/BARCODE-GENE/<sample>-<gene>.fastq` + `pooling_manifest.tsv/.json` |
| `06_consensus` | `scripts/consensus_pick.py` — VSEARCH cluster (identity from config) → rename `;seqs=`→`;size=` → minsize filter → top-N picks | `consensus/*.cons.fasta`, `*.cons.min.fasta`, `*.top.fasta`, `consensus_summary.tsv` |
| `07_curation` | `scripts/curation_flags.py` — length / N / gap flagging of top consensus | `reports/curation_flags.tsv` |
| completion | writes `run_record/output_manifest.tsv`, `run_summary.txt`, then the `RUN_COMPLETED` marker | `run_record/` (§5) |

Consensus input differs by mode: single mode clusters `divided/BARCODE-GENE`; lane mode clusters `pooled/BARCODE-GENE`. The directory names `BARCODE`, `GENE`, `BARCODE-GENE`, `BARCODE-MISSING-GENE` are literal, contractual output-structure names — do not rename them; the pooling and consensus stages (and the accepted safety tests) depend on them.

## 3. What `04_divide` produces

```
divided/BARCODE/<sample>.fastq                    valid barcode → per sample
divided/GENE/<gene>.fastq                         primer hit → per gene
divided/BARCODE-GENE/<sample>-<gene>.fastq        both → the consensus input
divided/BARCODE-MISSING-GENE/UNASSIGNED-<gene>.fastq   primer OK, barcode absent/failed
divided/wrong/primer_wrong.fastq                  no primer in the search window
divided/wrong/barcode_wrong.fastq                 malformed barcode structure
divided/divide_summary.tsv                        funnel counts for the whole run
divided/barcode_info.tsv / barcode_sequence_info.tsv / primer_info.tsv
divided/divide_ownership_manifest.json            A1 ownership record — do not hand-edit
divided/logs/
```

`barcode_required: true` in config (or `--barcode-required`) reroutes unbarcoded reads from `BARCODE-MISSING-GENE/` into the failure bucket instead.

## 4. Failure behavior

- The run pre-validates inputs (readable files, well-formed `--lane` specs, config readable) **before creating anything** — a refused start leaves no directory tree at all.
- `set -euo pipefail` plus a per-stage runner: the first failing stage ends the run; the message is `[ERROR] stage '<name>' failed (exit N). Full log: <outdir>/run_record/<name>.log` and the pipeline exits with that same code `N`. Exit codes are never masked.
- The environment gate never lets a known-missing tool fail mid-stage; it fails first with the exact fix command.

## 5. The run record (`<outdir>/run_record/`)

Written every run; this is the audit trail for the analysis:

```
input_manifest.tsv     every input path, bytes, SHA-256
config_snapshot.yaml   copy of --config (or an explicit "no config" note)
software_versions.txt  platform / python / modules / tools, captured at run start
command.txt            the complete original command line
<stage>.log            stdout+stderr per stage
stage_status.tsv       stage, start_utc, end_utc, exit_code
output_manifest.tsv    every regular output path, bytes, SHA-256 — except run_record/* and the actively written logs/pipeline.log (execution log, outside the checksum scope by design)
run_summary.txt        mode, lanes, stage table, divide funnel, pool counts
RUN_COMPLETED          timestamp marker, written only on success
```

## 6. Re-runs, `--force`, and quarantine

- **One invocation = one output directory.** `--outdir` must be new (non-existing) or completely empty. Any directory that already holds files or subdirectories is refused untouched — this includes completed runs (`RUN_COMPLETED` present) AND interrupted runs (record without the marker). This is a deliberate protection, not a bug.
- **Interrupted run**: an interrupted run is preserved as an immutable execution record. To repeat the analysis, use a new output directory. The previous run directory must not be reused or automatically cleaned. (V1 deliberately provides no in-place resume and no automatic cleanup; stage logs always belong to exactly one invocation.)
- **`--force`** affects only the divide TOOL when invoked standalone (§7), and only under the A1 ownership-manifest policy: with a valid `divide_ownership_manifest.json` and no tree drift, the previous `divided/` generation is **moved** (never deleted) to `.divide-quarantine/` and replaced. Any foreign/modified/symlinked file → fatal refusal, nothing touched.
- **Pooling** is generation-safe by the same design: each new pool activates only after byte-level verification; a previous pool generation is moved to `.pool-quarantine/`. Quarantined history is kept until you delete it yourself.

## 7. Running stages standalone (advanced)

Every stage script is usable on its own — same tools, same outputs:

```bash
bash workflow/00_check_env.sh
bash workflow/01_qc.sh  --r1 R1.fq --r2 R2.fq --outdir results/qc
bash workflow/02_merge.sh --r1 R1.fq --r2 R2.fq --outdir results/merged
bash workflow/03_trim.sh --input results/merged/out.extendedFrags.fastq --outdir results/trimmed --config cfg.yaml
python scripts/divide_amplicons.py results/trimmed/merged.trimmed.fastq -b barcode.csv -p primer.csv -o results/divided [--config cfg.yaml]
bash scripts/pool_union.sh <lanes_parent_dir> "<lane1 lane2 …>" <pool_out_dir>
python scripts/consensus_pick.py --input-dir results/divided/BARCODE-GENE --outdir results/consensus [--config cfg.yaml]
python scripts/curation_flags.py --input-dir results/consensus --outdir results/reports [--config cfg.yaml]
```

Standalone runs do not create a `run_record/`; they are for debugging and pipeline surgery, not for final analyses.
