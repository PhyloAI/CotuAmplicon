# CotuAmplicon Workflow Contract — V1.2 (candidate)

Document filename retained for inbound-link compatibility; content version is V1.2 candidate.

Program: COTUAMP-V1-ROCKY96-WORKFLOW-01 · WP03 (maintained) · Branch `v1-rocky96-r1-bc01` (content lineage: v1.1 `0d9679c` @ `v1-rocky96` → V1 `6c6c0bf` → R1 `2b03a78` → R1-BC01; see Revision History)
Reference environment: Rocky Linux 9.6 (single target; taskbook §2.1)
Contract discipline: every statement below reflects code that EXISTS and was source-verified (WP02 code review + WP06/WP07 stub-assisted orchestration smoke in the win development domain). Environment-level and runtime-level claims for Rocky 9.6 are NOT VERIFIED until WP08 (taskbook §2.8 three-layer separation). Supersedes `WORKFLOW-CONTRACT-v1.0-candidate.md` (branch `e6544eb`); see Revision History.

## 1. Accepted inputs

| Input | Flag | Format | Validation at start |
|---|---|---|---|
| Forward reads (single unit) | `--r1` | FASTQ, plain or `.gz` (gzip detected by extension) | readable check, pre-flight, zero-change refusal |
| Reverse reads (single unit) | `--r2` | FASTQ, plain or `.gz` | same |
| Lane spec (multi-lane, repeatable) | `--lane NAME:R1:R2` | one per sequencing lane; `NAME` filesystem-safe and must not contain `:` or spaces; `R1`/`R2` are file paths | malformed spec → `[ERROR] malformed --lane`; each R1/R2 readable, pre-flight, zero-change refusal |
| Barcode table | `--barcode` | CSV with exact columns `barcode,sample` (extra columns ignored; rows with empty fields skipped; barcode normalized strip+upper; duplicate mapping → `[WARN]`, last row wins) | readable + column check (fatal at CSV load, named file) |
| Primer table | `--primer` | CSV with exact columns `gene,forward,reverse` (empty `reverse` allowed; empty `gene`/`forward` row skipped) | readable + column check |
| Output directory | `--outdir` | must not exist, or be a completely empty directory; any existing file or subdirectory, including completed or interrupted run records, triggers explicit refusal before modification | re-run semantics §8; any existing content → explicit refusal before modification |
| Configuration (optional) | `--config` | YAML mapping at top level | readable + parseable, friendly fatal error |
| Flash override (optional) | `--flash-tool` | executable name/path on PATH | existence checked before use (F-MG-2) |

Mode exclusions (hard errors, zero-change refusal): `--lane` mode combined with `--r1`/`--r2`; single mode without both `--r1` and `--r2`.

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

Single unit (`--r1/--r2`):

```
0a input validation (pre-flight; zero-change refusal)          [F-RP-2]
0b run-record guard (§8: completed run → refusal)              [WP07]
0c environment gate      workflow/00_check_env.sh  (tiers §7)   hard fail on required-missing
1  QC                  workflow/01_qc.sh         fastqc ×R1,R2; multiqc optional best-effort
2  Merge               workflow/02_merge.sh      flash2 (fallback flash); empty-merge detected
3  Trim                workflow/03_trim.sh       fixed positional trim (config trim:)
4  Divide              scripts/divide_amplicons.py   primer window + barcode assignment (§2)
5  Consensus           scripts/consensus_pick.py input: divided/BARCODE-GENE
6  Curation flags      scripts/curation_flags.py length/N/gap flagging of top consensus
7  Output manifest + run summary + RUN_COMPLETED marker        [WP07]
```

Multi-lane (repeat `--lane NAME:R1:R2`): stages 1–4 run PER LANE (stage names are suffixed `.<NAME>` in the status table), then pooling, then consensus/curation ONCE on the pool:

```
1–4 per lane        into <outdir>/lanes/<NAME>/{qc,merged,trimmed,divided}
5  Pool             scripts/pool_union.sh <outdir>/lanes "<lane1 lane2 ...>" <outdir>/pooled/BARCODE-GENE
                    — the ACCEPTED generation-safe B5 tool, zero reimplementation;
                      its input contract <lanes_parent>/<lane>/divided/BARCODE-GENE
                      is matched exactly by the per-lane layout above.
6  Consensus        input: <outdir>/pooled/BARCODE-GENE
7  Curation flags   as single unit
8  Manifests + summary + RUN_COMPLETED
```

`--force` is forwarded to the divide step only (A1 ownership-manifest quarantine policy; §8).

## 5. Intermediate outputs (all under `--outdir`, predictable, stage-named)

```
logs/pipeline.log                  combined stdout/stderr of the run (tee)
qc/  merged/  trimmed/  divided/   single-unit stage outputs (see below and §5 base names)
lanes/<NAME>/{qc,merged,trimmed,divided}/    same layout, per lane (multi-lane mode)
pooled/BARCODE-GENE/<sample>-<gene>.fastq    union of lane BARCODE-GENE files (multi-lane)
pooled/BARCODE-GENE/pooling_manifest.tsv|.json   B5 per-file byte accounting (tool-written)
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

Run record (WP07), under `--outdir/run_record/` — written EVERY run, never silently overwritten (§8):

```
input_manifest.tsv      every input file: path, bytes, sha256
config_snapshot.yaml    copy of --config, or an explicit "no config" comment
software_versions.txt   platform, python, module versions, tool versions at run start
command.txt             FULL original command line (captured before parsing)
<stage>.log             per-stage stdout+stderr (the run record is always fresh: a new or completely empty --outdir is enforced)
stage_status.tsv        stage, start_utc, end_utc, exit_code (one row per stage)
output_manifest.tsv     every regular output file EXCEPT run_record/* and the actively written logs/pipeline.log: path, bytes, sha256 (pipeline.log is an execution log — explicitly outside the immutable checksum scope, R1-WP03)
run_summary.txt         mode, lanes, consensus input, stage table, divide funnel, pool counts
RUN_COMPLETED           completion marker with UTC timestamp (written last)
```

## 6. Final outputs (what a user inspects)

1. `consensus/*.top.fasta` — final consensus sequences per sample×gene (top N by cluster size). Multi-lane: consensus names carry the pooled `<sample>-<gene>` base.
2. `reports/curation_flags.tsv` — per-record QC verdicts: `short`, `too_many_N`, `edge_N`, `contains_gap`, or `pass`.
3. `divided/divide_summary.tsv` + `barcode_info.tsv` + `primer_info.tsv` — funnel accounting (total reads → primer pass/fail → barcode verdicts per sample); per lane in multi-lane mode; pool counts in `run_summary.txt`.
4. `qc/` — raw read quality evidence (per lane in multi-lane mode).
5. `run_record/` — the §5 run-record set: full input/config/version/command/stage/output evidence for the run.

## 7. Failure conditions (fail-fast points and exit behavior)

Pipeline runs `set -euo pipefail` and wraps every stage in a runner that captures the stage exit code, records it in `stage_status.tsv`, prints `[ERROR] stage '<name>' failed (exit N). Full log: …` and exits with the SAME code N (taskbook §2 requirement: error codes preserved, not masked).

- Pre-flight: mode exclusion violation, malformed `--lane` or lane-name policy violation or duplicate lane names (validated via `scripts/validate_identifier.py`, the single source), invalid sample/gene identifiers or composite output-filename collisions in the tables (same shared validator), missing/unreadable input or config → `[ERROR]` per problem, exit 1, NOTHING created (no `--outdir` is created at all on refusal — verified zero-change).
- New-directory guard (R1-WP02): `--outdir` containing ANY file or subdirectory — including any `run_record/`, completed OR interrupted — → explicit refusal with guidance, exit 1, zero changes. Accepted: non-existing or completely empty `--outdir`.
- Environment gate: missing required (python, fastqc, vsearch, flash2|flash) or required python module (regex, Bio, yaml) → `[ERROR]` list + conda fix suggestion, exit 1 BEFORE compute. Optional (multiqc, mafft) and manual-downstream (blastn/makeblastdb) → `[WARN]`, run proceeds.
- Empty merge (merger exit 0, no extendedFrags content) → explicit `[ERROR]` + hint, exit 1.
- Divide with non-empty `divided/` without `--force` → fatal refusal listing contents, nothing touched.
- `--force` without a valid ownership manifest / any tree drift (foreign, modified, symlink, TOCTOU) → fatal refusal, zero changes; accepted tree is quarantined (moved, never deleted).
- Pool stage: `pool_union.sh` verifies byte sums, FASTQ line counts, union completeness and foreign files before activation; any failure aborts in staging (kept for inspection), the previous pool generation is untouched.
- vsearch/sed/flash failures propagate as nonzero exits mid-stage (CalledProcessError / stage exit) with the `[CMD]` trace in the log.
- Empty input dir for consensus (no *.fastq) / for curation (no *.top.fasta) → fatal FileNotFoundError naming the directory.

## 8. Re-run behavior

- **One invocation = one output directory (R1-WP02).** Every pipeline invocation must use a NEW (or completely empty) `--outdir`. Re-using a directory that holds ANY content — a completed run, an interrupted run, or arbitrary files — is REFUSED before anything is created or modified (see §7).
- An interrupted run is preserved as an immutable execution record. To repeat the analysis, use a new output directory. The previous run directory must not be reused or automatically cleaned. (There is deliberately NO in-place resume and NO automatic cleanup in V1; the former `.retry` appendage policy is removed.)
- The A1-protected object inside a SINGLE run is **`divided/`** (refuse, or `--force` manifest-verified quarantine-before-replacement) — this applies to divide being invoked directly on that run's layout, not to pipeline re-entry. Pooling is generation-safe with quarantine (B5): a pre-existing pool generation is MOVED into `.pool-quarantine/` before the new one activates.
- `--force` NEVER deletes anything: superseded generations live under `.divide-quarantine/` / `.pool-quarantine/` until the USER cleans them explicitly.

## 9. Planned, NOT operational (must never be documented as usable until verified at the claimed layer)

- Runtime behavior on Rocky Linux 9.6 — NOT VERIFIED (WP08): all claims in this contract are source-level (and win-development-domain stub/venv orchestration subset) until the real-data end-to-end run.
- The joint solvability of the `envs/cotu_amplicon_rocky96.yml` pins (LOCK procedure output) — NOT VERIFIED until WP08 (existence of every pin per channel IS evidenced, WP04).
- Domain boundary recorded in WP02: `consensus_pick.py` executes vsearch/sed via shell-free subprocess lists; real execution of that chain requires the Linux target domain (extensionless shebang stubs are not executable via win `subprocess`); win-domain verification is the monkeypatch list-equivalence unit (4 commands verbatim).
- The `BARCODE`-style literal directory names are contractual (renaming is a breaking change for pool_union/consensus and accepted B5 tests).

## 10. Explicit non-scope (taskbook §9)

Windows/macOS/Ubuntu behavior, multi-platform CI, containers, automatic biological interpretation, BLAST modules in the automated flow, and universal HPC compatibility are NOT part of this contract.

## 11. Revision History

| Version | Basis | Changes |
|---|---|---|
| v1.0-candidate | WP03 @ branch post-`f05edae` | First contract: single-unit pipeline, 8 elements, §9 listed multi-lane wiring and run records as planned. |
| v1.1-candidate | WP06/WP07 @ `0d9679c` | `--lane NAME:R1:R2` multi-lane mode with per-lane layout + zero-change pool_union.sh wiring (input contract matched exactly, pooling NOT re-implemented); run_record structure (9 elements) incl. command.txt full-argv capture fix; completed-run refusal + interrupted-run `.retry` policy; stage-exit-code propagation wording; failure-condition updates; §9 reduced to runtime/LOCK/domain items. Source-level verification evidence: WP06/WP07 reports (project directory), stub-assisted smoke (10 lane stages + 05_pool exit 0, pooled union byte-verified; 6 governance refusal tests; single-mode regression). |
| v1.2-candidate | R1-WP01/R1-WP02 @ branch `v1-rocky96-r1-bounded-correction` | R1 bounded correction (document filename kept at v1.1-candidate to preserve inbound links; this row carries the version): §7 pre-flight extended with identifier/lane validation via the new single-source module `scripts/validate_identifier.py`; §8 REPLACED — one-invocation-one-new-output-directory policy, interrupted runs are immutable execution records (in-place resume and `.retry` appendage REMOVED, automatic cleanup explicitly out of scope); run-record metadata files written via temp-file + atomic rename; §5 output-manifest scope made precise (R1-WP03): covers every regular output file EXCEPT `run_record/*` and the actively written `logs/pipeline.log` (execution log, outside the immutable checksum scope; TSV columns unchanged). Evidence: R1-WP01 report (15/15 incl. zero-change tree proofs), R1-WP02 report (11/11 synthetic interrupted-run matrix), R1-WP03 report (before-fix pipeline.log mismatch reproduced + after-fix independent recomputation all-green on a completed win-host run); lock procedure re-unified onto the standard Miniforge+`conda` toolchain (R1-WP04: `conda list --name … --explicit` exported via temp file + single atomic rename, `conda create -y --name … --file` explicit no-solve reconstruction — syntax verified against the current conda CLI documentation; `micromamba` removed from every supported-path document; pins, channels and the vsearch 2.28.1 hard anchor untouched; actual lock generation and clean reconstruction remain WP08) — all reports live in the R1 project directory. |
| v1.2-candidate (R1-BC01) | R1-BC01 @ branch `v1-rocky96-r1-bc01` (from `2b03a78`) | Bounded documentation correction, NO behavior change: title brought into agreement with the content version the v1.2 row already carries (filename kept for inbound links; note added under title); header lineage stamp updated (was `v1-rocky96` @ `0d9679c`); §1 `--outdir` rule aligned verbatim with the implemented R1-WP02 policy (retired pre-created-skeleton wording removed); §7 pre-flight phrase rephrased away from the retired skeleton concept (same verified zero-change fact). §7/§8 already implemented the policy — unchanged; all other sections untouched. Evidence: R1-BC01 QA report + full-repo sweep for stale-policy residue. |
