# Troubleshooting

Organized by where a problem shows up. Each entry: what you see → what it means → what to do. "Problems" whose entry says *by design* are the workflow working correctly — protecting your data or your interpretation.

## 1. Installation / environment

**`conda: command not found`** — Miniforge isn't installed or isn't active in this shell. Source it (`source "$HOME/miniforge3/etc/profile.d/conda.sh"`) or open a fresh terminal after install. [01_installation_rocky96.md](01_installation_rocky96.md) §1.

**Solver conflicts / unexpected package versions** — the environment requires **strict** channel priority: create with `conda create -y --strict-channel-priority -f envs/cotu_amplicon_rocky96.yml -n cotu_amplicon_v1`. Without `strict`, conda can mix channels into untested combinations. Behind a corporate mirror/proxy, set your site mirror but keep channel order conda-forge → bioconda.

**Installer checksum mismatch** (`sha256sum -c` fails) — do **not** install the file. Re-download installer + `.sha256` together from the same release; a persistent mismatch means the download is corrupted or intercepted — report it, don't proceed.

**`ModuleNotFoundError` (regex, Bio, yaml) or `[ERROR] python module ... is not importable`** — you're running with a python outside `cotu_amplicon_v1`. `conda activate cotu_amplicon_v1` first; verify with `bash workflow/00_check_env.sh`.

**`00_check_env.sh` ends with `[ERROR] Environment check FAILED`** — every missing required item is listed, with the exact fix command printed. Missing *optional* tools are only `[WARN]`: multiqc (report aggregation skipped), mafft (not used by the automated pipeline), blastn/makeblastdb (manual downstream steps only). Warnings are safe to ignore for the main run.

**`verify_versions.sh` prints `[FAIL] <tool>: parsed '…' != expected exact '…'`** — the version installed in the active environment is not the pinned one (solve drift or a different environment). The comparison is exact-string on purpose: `2.28.10` is not `2.28.1`. Re-activate `cotu_amplicon_v1` and re-check; on the reference machine treat any `vsearch` other than 2.28.1 as a scientific-anchor deviation requiring PI notification (LOCK procedure). A `[FAIL] … could not parse a version token … (FAIL CLOSED)` line means the tool answered something unexpected — the check refuses to guess. A `flash2: not found — runtime merger fallback 'flash' detected` line means merges can still run via `flash`, but the `flash2=2.2.00` pin is not satisfied and exact verification correctly exits non-zero.

## 2. Starting a run (refusals — all zero-change, nothing was created)

**`Unknown argument: …` / usage printed** — typo, or a value consumed twice. Every flag takes its value as a separate word: `--outdir results`, `--lane L1:R1.fq:R2.fq`. `--help` lists the full grammar.

**`malformed --lane '…' (expected NAME:R1:R2)`** — the spec must have exactly three colon-separated fields. Paths containing `:` (e.g. Windows drive letters) break this format — on the Linux reference environment use POSIX paths.

**`--r1/--r2 cannot be combined with --lane mode`** — pick one mode; each lane carries its own reads.

**`input not found or unreadable: <path>`** — path typo, permissions, or the file was moved. Fix the path; the run refuses before creating any output.

**`this --outdir holds a COMPLETED run`** / **`holds an INTERRUPTED run record`** / **`already exists and is NOT empty`** — by design. Every pipeline invocation requires a new (or completely empty) output directory; the existing directory was refused untouched, nothing was created, modified, or removed. An interrupted run is preserved as an immutable execution record. To repeat the analysis, use a new output directory. The previous run directory must not be reused or automatically cleaned. To redo only the division step of a layout with the standalone tool: run `scripts/divide_amplicons.py … --force` (previous generation goes to `.divide-quarantine/`, nothing deleted).

**Pipeline stopped mid-run (interrupted)** — the run record under `<outdir>/run_record/` stays exactly as it was; it is an immutable execution record of that invocation (metadata and stage logs belong to the same run). Do not resume into it and do not edit it: re-run with a new `--outdir`. (The former `.retry` same-directory appendage behavior was removed by design in the R1 correction; every record directory belongs to exactly one invocation.)

## 3. During the run: reading failures

Every stage failure prints:

```
[ERROR] stage '<name>' failed (exit N). Full log: <outdir>/run_record/<name>.log ; pipeline stopped.
```

`N` is the failing tool's own exit code. Workflow: open `<name>.log` (that stage's full output) → cross-read `run_record/stage_status.tsv` (which stages already succeeded). The stage names and what they run: [04_full_workflow.md](04_full_workflow.md) §2.

**Merge stage: `[ERROR]` about empty merge output** — FLASH2 exited without producing merged reads: read lengths don't overlap, or the tables/files are wrong. Check FastQC reports in `qc/` (read lengths/quality), confirm R1/R2 pairing, confirm you want merged-pair analysis for your insert size.

**Consensus stage fails** — first check the input actually contains FASTQs: `divided/BARCODE-GENE/` (single mode) or `pooled/BARCODE-GENE/` (lane mode). Empty directories mean upstream classification sent everything elsewhere — go to §4. The log also shows the exact `vsearch` command lines (the run record's `[CMD]` trace), so a tool-level failure can be reproduced by hand.

**Curation stage fails** — no `*.top.fasta` in `consensus/`; fix the consensus stage first.

## 4. The run "succeeded" but the numbers look wrong

Interpretation guide (funnel reading, per-symptom tables): [05_output_interpretation.md](05_output_interpretation.md). The three most common first-run symptoms:

**Low `primer_pass`** — wrong primer sequences, wrong `divide.adapter` length, or non-target reads. Inspect `wrong/primer_wrong.fastq`, re-measure your read structure (barcode + linker + primer) against the config table in [03](03_input_preparation.md) §4.

**`barcode_valid = 0` while primer passes** — near-always a structure/table mismatch: try the other `barcode_mode` (`5*2` vs `10*1`); check the barcode table is this library's; remember with `5*2` the table key is the full repeated 10-mer (`AGACCAGACC`, not `AGACC`). Inspect `barcode_sequence_info.tsv` — it shows the barcode prefixes actually seen. Not a script bug; the pipeline keeps those reads in `BARCODE-MISSING-GENE/` precisely so you can diagnose this.

**Consensus missing for expected sample×gene** — read counts under `cluster.minsize`, or the reads were classified elsewhere. `divide_summary.tsv` + `consensus_summary.tsv` tell you which. Lowering `minsize` is a scientific decision — make it deliberately and record it.

**Many `short` / `too_many_N` flags** — triage table per flag in [05](05_output_interpretation.md) §4. Usually a trimming/quality question, not a curation bug.

## 5. File-system and directory issues

**`Permission denied`** — output path on a read-only or not-owned location. Run under a writable path you own (HPC: your project scratch, not a shared root).

**`.divide-quarantine/` / `.pool-quarantine/` growing** — expected with repeated `--force` / re-pooling: superseded generations are archived, never deleted. Removing them is an explicit human decision.

**Disk space** — `qc/` (ZIPs, HTMLs) and per-stage FASTQs dominate. The record folder itself is small. Old quarantines + old `--outdir`s are the usual reclaimable space.

## 6. Reporting a problem

Collect, in one archive if possible — this makes an issue reproducible in minutes:

1. `run_record/` (contains command, versions, stage logs, exit codes, checksums);
2. the three input tables (`barcode.csv`, `primer.csv`, config);
3. the exact command line (`run_record/command.txt`);
4. the summary tables (`divided/*.tsv`, `consensus_summary.tsv`);
5. `/etc/os-release` + `conda list -n cotu_amplicon_v1 --explicit` for environment issues.
