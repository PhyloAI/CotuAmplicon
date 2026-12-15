# CotuAmplicon Scientific Workflow — V1.0

**Authoritative workflow description.** Where this document and any other project
document disagree, this document is the workflow reference; where this document and
the code disagree, the code wins and the discrepancy is a defect to be registered
(see Appendix C for already-registered publication↔implementation differences).

This document ships with CotuAmplicon v1.0.0; all code anchors below refer to
the v1.0.0 release tree.
Reference environment: Rocky Linux 9.6 (single target platform).

Evidence discipline (applies to every statement): every workflow claim in this
document reflects code that **exists** and was source-verified in the development
domain. The workflow was used in the associated research analysis on the team's
Rocky Linux 9.6 environment; this document does not claim that a separate, formal
platform-validation campaign (end-to-end re-run, environment solve/LOCK, full
regression suite) was executed on the target platform as part of this release, and
no statement here should be cited as the result of such a campaign. Line numbers
are as of the v1.0.0 release tree.

---

## 1. Workflow objective

CotuAmplicon takes **tagged Illumina paired-end amplicon reads** and produces, per
barcode×gene combination, **consensus sequence candidates** together with the full
diagnostic and provenance record needed to review them.

Concretely, one invocation performs this chain:

```
raw paired reads → per-read QC → paired-end merge → positional trim
              → demultiplex/divide (barcode × primer assignment)
              → [multi-lane: union pooling of accepted fractions]
              → per-group consensus picking (VSEARCH centroid clustering)
              → QC flagging of consensus candidates
              → complete, checksummed run record
```

What the workflow **is**: a deterministic, auditable processing chain — every input
byte, config value, tool version, stage exit code, and output byte is recorded under
`run_record/` (§7, §9), and every failure mode refuses loudly instead of writing
silently partial results.

What the workflow is **not** (and never claims to be):

- not a taxonomic classifier or annotation tool (BLAST is a **manual downstream**
  activity; no BLAST step exists in the automated flow — Appendix B);
- not a denoiser/ASV method (consensus picking is centroid clustering with abundance
  semantics, §4 stage `06`, not error-model dereplication);
- not an automated biological interpreter (all outputs are review-oriented tables and
  FASTA candidates; interpretation belongs to the researcher);
- not validated on any specific biological dataset by this repository (the shipped
  demo is synthetic — see `demo/README.md`; real-data validation is outside V1.0.0).

## 2. Input data

| Input | Flag | Contract (enforced at pre-flight) |
|---|---|---|
| Forward reads (single unit) | `--r1` | FASTQ, plain or `.gz` (gzip detected by extension); readable |
| Reverse reads (single unit) | `--r2` | same |
| Lane spec (multi-lane, repeatable) | `--lane NAME:R1:R2` | one per sequencing lane; `NAME` filesystem-safe, no `:`/spaces, unique; each file readable |
| Barcode table | `--barcode` | CSV, exact columns `barcode,sample`; empty-field rows skipped; missing (truncated) row values rejected; barcode normalized strip+upper; duplicate barcode → `[WARN]`, last row wins |
| Primer table | `--primer` | CSV, exact columns `gene,forward,reverse` (`reverse` may be empty); empty `gene`/`forward` rows skipped; missing values rejected |
| Config (optional) | `--config` | YAML mapping (six-parameter `divide`/`trim`/`cluster`/`curation` sections; §6); readable + parseable |
| Flash override (optional) | `--flash-tool` | executable name/path; existence verified before use |

Modes: `--r1/--r2` (single unit) XOR any number of `--lane` specs — mixing them is a
hard pre-flight refusal. The main pipeline entry is paired-end only; the divide step
alone additionally accepts one pre-merged FASTQ (advanced standalone use,
`docs/04_full_workflow.md` §7 — this is not a pipeline input mode).

**Read-structure assumption (the scientific input contract).** Accepted reads carry,
5′→3′ on the merged read: a **barcode** of `divide.barcode_mode` structure
(default `5*2`: a 5-bp barcode repeated twice, 10 bp, the two repeats must be
identical), then a fixed-length **linker/adapter** (`divide.adapter`, default 14 bp),
then the **forward primer** (fuzzy match, ≤ `divide.max_primer_mismatch` errors),
then the insert. All identifier/validation rules in §2 are enforced by the single
source module `scripts/validate_identifier.py` before anything is created.

## 3. Requirements

Single target platform: **Rocky Linux 9.6** (`envs/cotu_amplicon_rocky96.yml` +
`envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md`). Windows/macOS/Ubuntu, multi-platform
CI, and containers are explicit non-scope. *Platform statement: these requirements were
applied by the team on Rocky Linux 9.6 in the associated research analysis; a
separate formal platform-validation campaign was not executed for this release
— see §11.*

The environment gate (`workflow/00_check_env.sh`) is the authoritative, machine-checked
declaration of what the pipeline needs; it checks four tiers:

| Tier | Items | Consequence |
|---|---|---|
| REQUIRED executables (L31) | `python`, `fastqc`, `vsearch`, and `flash2` **or** `flash` | hard fail before any compute, with conda fix suggestion |
| REQUIRED Python modules (L9 comment + tier code) | `regex`, `Bio` (Biopython), `yaml` (PyYAML) | hard fail |
| OPTIONAL tools (L66–74) | `multiqc` (QC aggregation, best-effort); `mafft` (**declared but invoked by nothing** — kept in the environment spec by the project's MAFFT decision; Appendix C-2) | `[WARN]`, run proceeds |
| MANUAL DOWNSTREAM (L78) | `blastn`, `makeblastdb` — **NOT called by the automated pipeline**; listed only for the user's downstream reference | `[WARN]`, run proceeds |

Additionally: `sed` is executed directly by the consensus stage (Appendix A `06`
evidence), so a working GNU-compatible `sed` is an implicit runtime requirement
recorded here because the gate does not check it separately; it is part of the base
platform and of every documented install path.

## 4. Processing stages

Stage names are exactly as recorded in `run_record/stage_status.tsv` (in multi-lane
mode stages `01`–`04` are suffixed `.<LANE>`). Orchestration: `workflow/run_pipeline.sh`
(`set -euo pipefail`, per-stage runner at L163, stage calls at L219–267).

**Pre-flight (before any stage exists).** Mode-exclusion check; per-file readable
checks (L93–94); lane and table validation via `scripts/validate_identifier.py`
(L101, L107); config readable check (L110); if any problem: `[ERROR]` per problem,
exit 1, **nothing created** (zero-change refusal, gate at L112). Then the output
directory policy: `--outdir` must be new or completely empty; any content — including
a completed run (`RUN_COMPLETED` check at L131) or an interrupted run — is refused
untouched (L117–148).

| # | Stage | Runs | Consumes → Produces | Failure semantics |
|---|---|---|---|---|
| 0 | `00_check_env` | `workflow/00_check_env.sh` | environment → nothing | required-tier gap → exit 1 before compute |
| 1 | `01_qc` | `workflow/01_qc.sh` | R1+R2 → `qc/` (FastQC HTML/ZIP per read file; `multiqc_report.html` if multiqc present, `01_qc.sh` L17 best-effort) | fastqc nonzero → hard fail (L16) |
| 2 | `02_merge` | `workflow/02_merge.sh` | R1+R2 → `merged/out.extendedFrags.fastq` (+ FLASH's own files). Merger choice: `--flash-tool` (pre-existence-checked, L23) else auto `flash2` → `flash` (L18–20) | nonzero → hard fail; **exit-0-but-nothing-merged** detected via empty/absent `out.extendedFrags.fastq` (L28–29) → explicit `[ERROR]`, exit 1 |
| 3 | `03_trim` | `workflow/03_trim.sh` → `scripts/trim_reads.py` | merged FASTQ → `trimmed/merged.trimmed.fastq`. Fixed positional trim: config `trim:` `trim5`/`trim3` (default 0/10; `03_trim.sh` L33–34, invocation L45); reads fully consumed by trimming are dropped | trimmer nonzero → hard fail |
| 4 | `04_divide` | `scripts/divide_amplicons.py` | trimmed reads + barcode/primer tables → the `divided/` tree (§7): valid reads written **three ways** (`BARCODE/`, `GENE/`, `BARCODE-GENE/`), failures bucketed (`BARCODE-MISSING-GENE/`, `wrong/`), funnel tables written. Algorithm: `assign_primer` (L652: fuzzy forward-primer regex searched in a window at expected offset `barcode_full_len + adapter_len` ± `search_window_extra`) then `assign_barcode_from_prefix` (L665: prefix barcode, `5*2` repeat validity L647/L686, table lookup; with `strict_barcode` a 3′-end reverse-complement barcode cross-check, L693–696) | any pre-existing non-empty `divided/` → fatal refusal listing contents unless `--force`; `--force` only under the A1 ownership-manifest policy (manifest-verified previous generation **moved** to `.divide-quarantine/`, never deleted) |
| 5 | `05_pool` *(lane mode only)* | `scripts/pool_union.sh` (the accepted B5 tool, zero reimplementation) | per-lane `lanes/<NAME>/divided/BARCODE-GENE/` → `pooled/BARCODE-GENE/<sample>-<gene>.fastq` + `pooling_manifest.tsv/.json`. Generation-safe: byte-sum/line-count/union-completeness/foreign-file verification before activation; superseded pool generation moved to `.pool-quarantine/` | any verification failure aborts in staging (kept for inspection); previous pool untouched |
| 6 | `06_consensus` | `scripts/consensus_pick.py` | per input FASTQ in `divided/BARCODE-GENE` (single) or `pooled/BARCODE-GENE` (lane): `vsearch --cluster_size -id <identity> --consout` → `sed -i 's/;seqs=/;size=/'` → `vsearch --sortbysize --minsize` → `vsearch --sortbysize --topn` (L60–66) → `<base>.cons.fasta`, `<base>.cons.min.fasta`, `<base>.top.fasta` + `consensus_summary.tsv` | nonzero from vsearch/sed propagates (CalledProcessError → stage fail, `[CMD]` trace in log); empty input dir → fatal `FileNotFoundError` naming the directory. The `sed` rename is a **label-semantics correction** — `--consout` writes `;seqs=` (input-record count per cluster) while downstream `--sortbysize --minsize` reads `;size=`; registered as Appendix C-4 with its verification record |
| 7 | `07_curation` | `scripts/curation_flags.py` | `consensus/*.top.fasta` → `reports/curation_flags.tsv`, one row per record with flags `short` / `too_many_N` / `edge_N` / `contains_gap` or `pass` (L50–53) | empty input (no `*.top.fasta`) → fatal `FileNotFoundError` |
| ✓ | completion | orchestrator | `run_record/output_manifest.tsv` (every regular output: path, bytes, SHA-256 — except `run_record/*` and the actively written `logs/pipeline.log`), `run_summary.txt`, then the UTC `RUN_COMPLETED` marker (L277, L301) | marker written only on success |

`run_record/` is written on **every** run: `input_manifest.tsv`, `config_snapshot.yaml`,
`software_versions.txt`, `command.txt` (full original argv), `<stage>.log` per stage,
`stage_status.tsv`, `output_manifest.tsv`, `run_summary.txt`, `RUN_COMPLETED`.

## 5. Stage dependencies

Strict linear dependency inside the pipeline; no stage runs out of order, and the
first failing stage ends the run (exit code of the stage is preserved, never masked):

```
single:  preflight → 00 → 01 → 02 → 03 → 04 ─────────────→ 06 → 07 → record
lane:    preflight → 00 → [01→02→03→04]×lanes → 05(pool) → 06 → 07 → record
```

Hard data dependencies (consumer → producer, by **literal contractual directory/file
names**):

- `02_merge` requires `01`'s inputs only indirectly (same raw reads; QC produces no
  consumed artifact — it is evidence, not input).
- `04_divide` consumes exactly `trimmed/merged.trimmed.fastq` (single) or the
  per-lane equivalent.
- `05_pool` consumes `lanes/<NAME>/divided/BARCODE-GENE/` — the B5 tool's input
  contract, matched exactly by the per-lane layout; renaming `BARCODE-GENE` is a
  breaking change for pooling and the accepted safety tests.
- `06_consensus` consumes `divided/BARCODE-GENE` (single) or `pooled/BARCODE-GENE`
  (lane) — never anything else.
- `07_curation` consumes `consensus/*.top.fasta` only.

Stages can also run standalone (`docs/04_full_workflow.md` §7) for debugging;
standalone runs create no `run_record/` and are not final analyses.

## 6. Parameters

Three-layer precedence everywhere: **CLI > config section > code default**; the
effective values are echoed per run and snapshotted in `run_record/`.

| Section | Key | Code default | Consumer | CLI |
|---|---|---|---|---|
| divide | `adapter` | 14 | divide_amplicons.py | `-a/--adapter` |
| divide | `barcode_mode` | `"5*2"` | divide_amplicons.py | `-m/--mode` |
| divide | `strict_barcode` | false | head/tail barcode cross-check | `-s/--strict` |
| divide | `barcode_required` | false | unbarcoded reads → `wrong/` instead of UNASSIGNED | `--barcode-required` |
| divide | `max_primer_mismatch` | 4 | fuzzy primer regex errors | `--max-mismatch` |
| divide | `search_window_extra` | 8 | primer window padding | `--search-window-extra` |
| trim | `trim5` / `trim3` | 0 / 10 | 03_trim.sh → trim_reads.py | stage flags |
| cluster | `identity` | **0.97** | consensus_pick.py | `--identity` |
| cluster | `minsize` | **5** | consensus_pick.py | `--minsize` |
| cluster | `topn` | **1** | consensus_pick.py | `--topn` |
| cluster | `strand` | both | consensus_pick.py | `--strand` |
| curation | `min_length` | 80 | curation_flags.py | `--min-length` |
| curation | `max_n_fraction` | 0.05 | curation_flags.py | `--max-n-frac` |

**Protected scientific values.** `cluster: identity 0.97`, `minsize 5`, `topn 1`
(`config/config.example.yaml` L22–25; code fallbacks `consensus_pick.py` L44–46) and
the **vsearch 2.28.1** environment anchor are PI-controlled scientific parameters.
No step of the V1.0.0 release changed any of them, and this
document does not propose values — see the open items in Appendix C.

`demo/input/config.yaml` deliberately sets `max_primer_mismatch: 1` (error-free
synthetic reads ⇒ deterministic funnel). **Do not copy demo parameters into
production runs** (real-data default stays 4).

## 7. Intermediate outputs

Everything lives under `--outdir`, stage-named, for a single run (lane mode nests
`01`–`04` under `lanes/<NAME>/`):

```
logs/pipeline.log                      combined tee'd log (execution log — outside the manifest checksum scope, by design)
qc/                                    fastqc HTML+ZIP per read file; multiqc_report.html (optional)
merged/out.extendedFrags.fastq         merged reads (+ FLASH's own out.* files)
trimmed/merged.trimmed.fastq           positionally trimmed merged reads
divided/BARCODE/<sample>.fastq         valid barcode → per sample
divided/GENE/<gene>.fastq              primer hit → per gene
divided/BARCODE-GENE/<sample>-<gene>.fastq   both → the consensus input
divided/BARCODE-MISSING-GENE/UNASSIGNED-<gene>.fastq   primer OK, barcode absent/failed (unless barcode_required)
divided/wrong/{primer_wrong,barcode_wrong}.fastq       rejected reads
divided/divide_summary.tsv             funnel counts (10 metrics)
divided/{barcode_info,barcode_sequence_info,primer_info}.tsv
divided/divide_ownership_manifest.json A1 record — do not hand-edit
lanes/<NAME>/{qc,merged,trimmed,divided}/    multi-lane layout
pooled/BARCODE-GENE/<sample>-<gene>.fastq    union of lane fractions (multi-lane)
pooled/BARCODE-GENE/pooling_manifest.{tsv,json}  B5 per-file byte accounting
consensus/<base>.cons.fasta            all consensus candidates (cluster centroids' consensus)
consensus/<base>.cons.min.fasta        after --minsize abundance filter
consensus/<base>.top.fasta             top-N by abundance — the review input
consensus/consensus_summary.tsv        per-file cluster/consensus accounting
reports/curation_flags.tsv             per-record QC verdicts
```

`BARCODE`, `GENE`, `BARCODE-GENE`, `BARCODE-MISSING-GENE` are literal contractual
names (renaming breaks pooling and accepted tests). Quarantine directories
(`.divide-quarantine/`, `.pool-quarantine/`) appear only after an accepted
`--force`/regeneration event and are kept until the user deletes them.

## 8. Final outputs

What a user reviews after `RUN_COMPLETED`:

1. `consensus/*.top.fasta` — final consensus sequence candidates per sample×gene
   (top N by declared abundance; N=1 default ⇒ one candidate per group).
2. `reports/curation_flags.tsv` — QC verdict per candidate: `short` / `too_many_N` /
   `edge_N` / `contains_gap` / `pass`. **Flags are review signals, not verdicts** —
   the workflow does not decide what a flagged sequence is.
3. `divided/divide_summary.tsv` + `barcode_info.tsv` + `primer_info.tsv` — funnel
   accounting: total reads → primer pass/fail → barcode verdicts → per-sample×gene
   read counts (per lane in multi-lane mode; pool counts in `run_summary.txt`).
4. `qc/` — raw-read quality evidence.
5. `run_record/` — the nine-element audit record (§4), including `output_manifest.tsv`
   SHA-256 for every output byte.

Any downstream classification/annotation (BLAST etc.) starts from (1) and is outside
this workflow (Appendix B).

## 9. Quality-control points

QC is multi-layered; each layer is an artifact, not a promise:

| Point | What it checks | Artifact |
|---|---|---|
| Pre-flight validation | input readability, lane/table identifier policy, zero-change guarantee | refusal diagnostics, exit 1, empty tree |
| `00_check_env` | required tools/modules present | `[OK]/[WARN]/[ERROR]` lines in stage log |
| FastQC (per lane) | raw read quality | `qc/*.html`/`*.zip` (+ multiqc if present) |
| Empty-merge detection | merger exit 0 but zero merged reads | explicit `[ERROR]`, failed stage |
| Divide funnel | where every read went — totals always reconcile (`total_reads` = pass + fail buckets) | `divide_summary.tsv`, `barcode_info.tsv`, `primer_info.tsv` |
| Consensus abundance filter | clusters below `cluster.minsize` removed before `topn` picks | `<base>.cons.min.fasta` vs `<base>.cons.fasta` diff is inspectable |
| Curation flags | length/N/gap QC on the final candidates | `reports/curation_flags.tsv` |
| Run record | input/config/version/command/stage/output provenance | `run_record/` nine elements incl. SHA-256 output manifest |
| Demo end-to-end | installation + wiring + classification logic (synthetic data only — software behavior, never biology) | `demo/README.md` golden funnel: 20 reads → primer 18/2 → barcode 16 valid / 2 not-in-table; `S1-g1` 6 / `S2-g1` 5 / `S3-g1` 5 |

Abundance semantics note: the size values the funnel relies on are the `;size=`
labels produced by the corrected consensus chain (Appendix C-4; behavior
verified for vsearch 2.28.1 in the development domain; the target-platform arm
awaits a separate platform-validation run).

## 10. Error handling

Design rule: **fail loudly, fail early, leave the record intact, never touch data
you did not create.**

- Pre-flight refuses with one `[ERROR]` per problem and exits 1 creating **nothing**.
- The environment gate fails before compute, with the exact fix command.
- Every stage runs under a runner that records `stage,start_utc,end_utc,exit_code`,
  prints `[ERROR] stage '<name>' failed (exit N). Full log: …` and exits with the
  same N — exit codes are preserved, never masked.
- Silent-success traps are detected explicitly (empty `extendedFrags`; vsearch/sed/
  flash failures propagate as nonzero exits with `[CMD]` traces).
- Existing data is never overwritten or deleted: non-empty `--outdir` → refusal;
  non-empty `divided/` → refusal unless `--force` under manifest-verified
  quarantine (move, never delete); pool regeneration is generation-safe with the
  same philosophy; foreign/modified/symlinked files in a managed tree → fatal refusal.
- An interrupted run directory is an **immutable execution record**: V1 deliberately
  provides no in-place resume and no automatic cleanup; re-analysis means a new
  output directory.

## 11. Scientific limitations

1. **The implemented consensus path is not the published Cotu operational
   procedure.** The code path is VSEARCH `--cluster_size` centroid clustering with
   `--consout` consensus; the published method (Liu et al., 2021, as recorded in the
   project audit) describes whole-set MAFFT alignment with majority-rule and
   end-region procedures. This is registered (Appendix C-2), unresolved pending the
   PI ruling — **do not cite this code as an implementation of the published
   procedure without that ruling**.
2. **Identity-threshold provenance is open.** The repository ships 0.97; the
   manuscript text says 95%; no controlled sensitivity study exists yet. Registered
   (Appendix C-1) with an interim documentation-reconciliation posture.
3. **Reverse-primer semantics are open.** The current code never matches a read
   against the reverse primer (the compiled pattern has no consumer; the sequence
   only widens the forward search window), and the optional strict head/tail
   cross-check concerns barcodes, not the reverse primer; whether the reverse
   primer should gate amplicon acceptance is a registered open decision
   (Appendix C-3).
4. **No chimera detection, no error-model denoising.** The consensus candidates are
   centroid-cluster consensus under abundance filtering; they are not ASVs and no
   chimera screen runs in the flow.
5. **Fixed structural input model.** Barcode/linker/primer layout assumptions (§2)
   are parameterized but narrow (`5*2` + fixed linker + forward-primer window).
   Libraries with different construct architecture are out of contract.
6. **`topn: 1` discards intra-group diversity by default** — one candidate per
   group; lower-abundance variants inside a group are invisible in `.top.fasta`
   (inspectable in `.cons.fasta` / `.cons.min.fasta`).
7. **No separate platform-validation campaign is claimed by this release.** The
   workflow was used in the associated research analysis on the team's Rocky Linux
   9.6 environment. Behavior claims here are source-level plus development-domain
   test evidence; an independent target-platform validation (end-to-end re-run,
   environment joint solvability/LOCK, demo re-stamping) was not executed as part
   of this release and must not be inferred.
8. **The shipped demo validates software behavior only** (synthetic reads;
   `demo/README.md`); it validates no biology, and a green demo run is a
   prerequisite for — never a substitute for — a real-data validation.
9. **Downstream interpretation is out of scope**: the workflow cannot and does not
   name taxa, judge library quality scientifically, or decide what flagged sequences
   mean.

---

## Appendix A — IPPO map (Input → Processing → Parameters → Output → QC), with code-existence evidence

Every row was verified against code at commit `1bf6441`. "Exists" means the step is
really executed by the pipeline — not merely documented.

| Step | Input | Processing (executed) | Parameters | Output | QC / failure gate | Code evidence |
|---|---|---|---|---|---|---|
| pre-flight | CLI, raw files, tables, config | readability + identifier validation + outdir policy | — | refusal or accepted start | zero-change refusal | `run_pipeline.sh` L93–112, L101/L107 (`validate_identifier.py`), L117–148 |
| 00_check_env | environment | presence checks, 4 tiers | — | gate pass/fail | required-missing ⇒ exit 1 | `00_check_env.sh` L31 (exe), L66–78 (optional/manual) |
| 01_qc | R1,R2 | `fastqc`; `multiqc` if present | — | `qc/` reports | fastqc exit≠0 ⇒ fail | `01_qc.sh` L16–17 |
| 02_merge | R1,R2 | FLASH2 (fallback FLASH / `--flash-tool`) | merger choice | `merged/out.extendedFrags.fastq` | empty-merge detection | `02_merge.sh` L18–23, L28–29 |
| 03_trim | merged FASTQ | positional slice | `trim.trim5/trim3` | `trimmed/merged.trimmed.fastq` | full-consumed reads dropped (documented) | `03_trim.sh` L33–34, L45 → `trim_reads.py` |
| 04_divide | trimmed FASTQ + tables | windowed fuzzy primer regex → gene; prefix barcode (mode-valid, table lookup, optional strict tail check); triple-write + buckets; A1 ownership manifest | `divide.*` six keys | `divided/` tree + funnel tables | non-empty tree refusal; quarantine policy | `divide_amplicons.py` L652 (assign_primer), L665 (assign_barcode), L647/686/693–696 (mode + strict), L207/L433/L507 (ownership), main loop L771/L782 |
| 05_pool (lane) | `lanes/*/divided/BARCODE-GENE` | B5 union, byte-verified, generation-safe | lane list | `pooled/BARCODE-GENE` + manifests | staging abort on any verification gap | `run_pipeline.sh` L256–257 (`pool_union.sh`, zero reimplementation) |
| 06_consensus | `…/BARCODE-GENE/*.fastq` | `vsearch --cluster_size -id I --consout` → `sed -i s/;seqs=/;size=/` → `vsearch --sortbysize --minsize M` → `vsearch --sortbysize --topn N` | `cluster.*` four keys | `.cons`/`.cons.min`/`.top` FASTA + summary | CalledProcessError propagates; empty input fatal | `consensus_pick.py` L60–66, defaults L44–47 |
| 07_curation | `consensus/*.top.fasta` | per-record flag computation | `curation.*` two keys | `reports/curation_flags.tsv` | flag classes L50–53; empty input fatal | `curation_flags.py` L35–36, L50–53 |
| record | whole run | manifest/summary/marker (atomic writes) | — | `run_record/` nine elements | `RUN_COMPLETED` only on success | `run_pipeline.sh` L277 (manifest), L301 (marker) |

**Not steps of the workflow** (existence-checked as *declared or manual only*,
therefore never to be documented as required): `mafft` (in env spec, invoked by
nothing — the project's MAFFT decision), `blastn`/`makeblastdb` (manual downstream, gate tier
4), `multiqc` (optional best-effort QC aggregation only).

## Appendix B — Functional tiers

| Tier | What | Meaning for users |
|---|---|---|
| **Core scientific flow** | merge → trim → divide → (pool) → consensus → curation | the analysis itself; scientific parameters are PI-protected (§6) |
| **Engineering hardening** (added by the safety workstream, output-neutral) | pre-flight validator (single source), one-invocation-one-directory policy, A1 divide ownership/quarantine, B5 generation-safe pooling, run record + output manifest, stage-runner exit-code preservation | auditability and data-safety; does not alter accepted record-level outputs |
| **Optional quality** | multiqc | adds `multiqc_report.html` when present; absence never fails a run |
| **Declared, not invoked** | mafft (MAFFT decision), blastn/makeblastdb (manual) | must not be presented as pipeline steps; see Appendix C-2 |
| **Awaiting separate platform validation** | a formal target-platform campaign (end-to-end re-run; env-file joint solvability/LOCK; consensus-chain execution on Linux under test conditions) | the workflow ran in the team's research analysis on Rocky 9.6, but this release is not an independent platform-validation campaign and must not be cited as one |

## Appendix C — Registered publication↔implementation differences

Discipline: differences are **registered, not silently fixed**; scientific parameter
values and method choices are PI decisions. Each item remains open pending the project owner's decision; this appendix
states the workflow-relevant consequence.

| ID | Manuscript / published claim | Implemented behavior (v1.0.0 code) | Status | Consequence in this document |
|---|---|---|---|---|
| C-1 | manuscript: "VSEARCH at 95% similarity" | default `identity: 0.97` (config L22 + code fallback L44) | **OPEN — pending project-owner decision** (interim posture: narrative reconciliation; no numeric ruling before the sensitivity study) | §6 states the shipped value; §11.2 states the open provenance; neither is presented as the settled method value |
| C-2 | published Cotu operational method: whole-set MAFFT alignment + majority rule + low-frequency-base removal + end-region procedures | VSEARCH `--cluster_size` centroid clustering + `--consout` consensus; `mafft` is declared in the environment and checked at the gate but **invoked by nothing** | **OPEN — pending project-owner decision** (MAFFT-fate decision open) | §11.1 warns against citing code as the published procedure; Appendix A lists mafft as not-a-step |
| C-3 | reverse primer described as part of the marker method | gene assignment uses the forward-primer window hit only; the reverse-primer fuzzy pattern is compiled (L601) and stored (L605) but has **no consumer** — no read is ever matched against it; its only functional footprint is widening the forward search window via `window_len = max(len(forward), len(reverse), 50)` (L606→L657); the optional `strict_barcode` tail check (L692–697) cross-checks the 3′-end **barcode** reverse-complement against the head barcode and involves no reverse-primer sequence (code unchanged) | **OPEN — pending project-owner decision** (amplicon-integrity semantics open) | §2/§4 describe exactly the implemented use; §11.3 flags the open question |
| C-4 | (tool-semantics, audit-verified) vsearch `--consout` labels consensus records with `;seqs=` = number of input records in the cluster (vsearch 2.28.1, source+runtime verified in the development domain) | the chain rewrites `;seqs=` → `;size=` (L62) so `--sortbysize --minsize` reads the abundance correctly | **verified at development domain for the labeled semantics** (target-platform arm awaits a separate platform-validation run); the rename itself is deterministic Python-called `sed` | §4/§9 state the abundance semantics the funnel relies on; no behavior change is implied |

No item in this appendix authorizes a code or parameter change; each remains open
until the project owner decides.

---

*Cross-references:* interface contract `docs/WORKFLOW-CONTRACT-v1.2.md`;
user-level usage `docs/02_quick_start.md`, `docs/04_full_workflow.md`;
demo golden values `demo/README.md`.
