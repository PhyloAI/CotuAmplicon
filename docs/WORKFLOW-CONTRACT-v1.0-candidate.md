# CotuAmplicon Workflow Contract — V1 (candidate)

Program: COTUAMP-V1-ROCKY96-WORKFLOW-01 · WP03 · Branch `v1-rocky96` @ post-`f05edae`
Reference environment: Rocky Linux 9.6 (single target; taskbook §2.1)
Contract discipline: every statement below reflects code that EXISTS and was source-verified in WP02. Anything not yet implemented is listed in §9 as "planned, not operational" (taskbook WP12: no documentation may describe an unimplemented feature as operational). WP06/WP07 changes enter via contract amendment v1.1, never silently.

## 1. Accepted inputs

| Input | Flag | Format | Validation at start |
|---|---|---|---|
| Forward reads | `--r1` | FASTQ, plain or `.gz` (gzip detected by extension) | readable check, pre-flight, zero-change refusal |
| Reverse reads | `--r2` | FASTQ, plain or `.gz` | same |
| Barcode table | `--barcode` | CSV with exact columns `barcode,sample` (extra columns ignored; rows with empty fields skipped; barcode normalized strip+upper; duplicate mapping → `[WARN]`, last row wins) | readable + column check (fatal at CSV load, named file) |
| Primer table | `--primer` | CSV with exact columns `gene,forward,reverse` (empty `reverse` allowed; empty `gene`/`forward` row skipped) | readable + column check |
| Output directory | `--outdir` | must not exist or be empty/pre-created skeleton; re-run semantics §8 | pre-flight (only `divided/` is allowed to hold a previous generation, via `--force`, §8) |
| Configuration (optional) | `--config` | YAML mapping at top level | readable + parseable, friendly fatal error |
| Flash override (optional) | `--flash-tool` | executable name/path on PATH | existence checked before use (F-MG-2) |

Single-end usage: the divide step alone also accepts one pre-merged FASTQ (`divide_amplicons.py merged.fastq …`); the main pipeline entry is paired-end.

## 2. Required metadata

- `barcode.csv`: one row per barcode→sample assignment. Barcode length/structure must match `divide.barcode_mode` (`5*2` default: 5-bp barcode repeated 2× at read start, repeats must be identical or the read is flagged `barcode_mode_wrong`).
- `primer.csv`: one row per gene/locus: forward primer required, reverse optional. Forward-primer search is windowed (§5 divide) with ≤ `divide.max_primer_mismatch` errors (fuzzy regex `e<=N`).

## 3. Configuration parameters (all three-layer: CLI > config > code default; effective values echoed per run)

| Section | Key | Default (code) | Consumer | CLI override |
|---|---|---|---|---|
| divide | adapter | 14 | divide_amplicons.py | `-a/--adapter` |
| divide | barcode_mode | "5*2" | divide_amplicons.py | `-m/--mode` |
| divide | strict_barcode | false | divide_amplicons.py (head/tail barcode consistency) | `-s/--strict` |
| divide | barcode_required | false | divide_amplicons.py (unbarcoded → `wrong/` instead of UNASSIGNED) | `--barcode-required` |
| divide | max_primer_mismatch | 4 | divide_amplicons.py | `--max-mismatch` |
| divide | search_window_extra | 8 | divide_amplicons.py (primer window padding) | `--search-window-extra` |
| trim | trim5 / trim3 | 0 / 10 | 03_trim.sh → trim_reads.py | direct flags of 03_trim.sh |
| cluster | identity / minsize / topn / strand | 0.97 / 5 / 1 / both | consensus_pick.py | `--identity --minsize --topn --strand` |
| curation | min_length / max_n_fraction | 80 / 0.05 | curation_flags.py | `--min-length --max-n-frac` |

Unknown keys in a section → `[WARN]` + ignore (divide) or inert extra (harmless for other consumers). Threshold values are PI-controlled scientific parameters (WP09 guard): this program changes none.

## 4. Stage order (main pipeline `bash workflow/run_pipeline.sh …`)

```
0a input validation (pre-flight; zero-change refusal)          [F-RP-2]
0b environment gate      workflow/00_check_env.sh  (tiers §7)   hard fail on required-missing
1  QC                  workflow/01_qc.sh       fastqc ×R1,R2; multiqc optional best-effort
2  Merge               workflow/02_merge.sh    flash2 (fallback flash); empty-merge detected
3  Trim                workflow/03_trim.sh     fixed positional trim (config trim:)
4  Divide              scripts/divide_amplicons.py   primer window + barcode assignment (§2)
5  Consensus           scripts/consensus_pick.py     vsearch cluster_size → sed ;seqs→;size →
                                                     sortbysize/minsize → sortbysize/topn
6  Curation flags      scripts/curation_flags.py     length/N/gap flagging of top consensus
7  Completion banner (run-record layer: WP07, see §9)
```
Pool step (optional multi-lane pooling, `scripts/pool_union.sh` as canonical B5 implementation) runs BETWEEN lanes' stage 4 and stage 5 and is invoked standalone today; main-command wiring = WP06 (contract amendment v1.1).

## 5. Intermediate outputs (all under `--outdir`, predictable, stage-named)

```
logs/pipeline.log                  combined stdout/stderr of the run (tee)
qc/                                fastqc HTML + zip per read file; multiqc_report.html if multiqc
merged/                            out.extendedFrags.fastq (+ FLASH's own out.* files)
trimmed/merged.trimmed.fastq       trimmed merged reads
divided/BARCODE/<sample>.fastq     reads per sample            [literal dir names, by design]
divided/GENE/<gene>.fastq          reads per gene
divided/BARCODE-GENE/<sample>-<gene>.fastq   reads per sample×gene  (consensus input)
divided/BARCODE-MISSING-GENE/UNASSIGNED-<gene>.fastq   valid primer, no/failed barcode
divided/wrong/{barcode_wrong,primer_wrong}.fastq       rejected reads
divided/logs/                      divide's internal logs (flash log when divide merges itself)
divided/divide_summary.tsv, barcode_info.tsv, barcode_sequence_info.tsv, primer_info.tsv
divided/divide_ownership_manifest.json   (A1 policy record; do not hand-edit)
consensus/<base>.cons.fasta|.cons.min.fasta|.top.fasta; consensus_summary.tsv
reports/curation_flags.tsv
```

## 6. Final outputs (what a user inspects)

1. `consensus/*.top.fasta` — final consensus sequences per sample×gene (top N by cluster size).
2. `reports/curation_flags.tsv` — per-record QC verdicts: `short`, `too_many_N`, `edge_N`, `contains_gap`, or `pass`.
3. `divided/divide_summary.tsv` + `barcode_info.tsv` + `primer_info.tsv` — funnel accounting (total reads → primer pass/fail → barcode verdicts per sample).
4. `qc/` — raw read quality evidence.
5. (from WP07) run-record directory: input manifest + checksums + config snapshot + versions + commands + stage exit codes + output manifest + summary.

## 7. Failure conditions (fail-fast points and exit behavior)

Pipeline runs `set -euo pipefail`: ANY stage failing stops the run with that stage's exit code; the log file holds the tail of what happened.

- Pre-flight: missing/unreadable input or config → `[ERROR]` per file, exit 1, nothing created.
- Environment gate: missing required (python, fastqc, vsearch, flash2|flash) or required python module (regex, Bio, yaml) → `[ERROR]` list + conda fix suggestion, exit 1 BEFORE compute. Optional (multiqc, mafft) and manual-downstream (blastn/makeblastdb) → `[WARN]`, run proceeds.
- Empty merge (merger exit 0, no extendedFrags content) → explicit `[ERROR]` + hint, exit 1.
- Divide with non-empty `divided/` without `--force` → fatal refusal listing contents, nothing touched.
- `--force` without a valid ownership manifest / any tree drift (foreign, modified, symlink, TOCTOU) → fatal refusal, zero changes; accepted tree is quarantined (moved, never deleted).
- vsearch/sed/flash failures propagate as nonzero exits mid-stage (CalledProcessError / stage exit) with the `[CMD]` trace in the log.
- Empty input dir for consensus (no *.fastq) / for curation (no *.top.fasta) → fatal FileNotFoundError naming the directory.

## 8. Re-run behavior

- Fresh `--outdir`: normal path. Existing `--outdir` with contents in qc/merged/trimmed: those stages write into the same files (stage-level overwrite by the tools themselves); the A1-protected object is **`divided/` only**, where the policy is: refuse (default) or `--force` manifest-verified quarantine-before-replacement. Pooling (standalone today) is generation-safe with quarantine as well (B5).
- `--force` NEVER deletes anything: superseded generations live under `.divide-quarantine/` / `.pool-quarantine/` until the USER cleans them explicitly.
- Nothing else in the pipeline silently removes previous results (taskbook WP07 rule; run-record uniqueness enforced in WP07).

## 9. Planned, NOT operational (must never be documented as usable until built)

- one-command optional `--lanes` pooling wiring (WP06)
- run-record directory with input/output manifests, checksums, versions, stage exit codes (WP07)
- anything Rocky-specific validated behavior (WP08) — all runtime claims in this contract are source-level until then
- the `BARCODE`-style literal directory names are contractual (renaming is a breaking change for pool_union/consensus and accepted B5 tests)

## 10. Explicit non-scope (taskbook §9)

Windows/macOS/Ubuntu behavior, multi-platform CI, containers, automatic biological interpretation, BLAST modules in the automated flow, and universal HPC compatibility are NOT part of this contract.
