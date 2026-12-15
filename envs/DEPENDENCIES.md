# CotuAmplicon — environment dependency manifest (Rocky Linux 9.6)

Authoritative single-page dependency list for the V1.0.0 workflow. Every line is a
verified fact: what is **declared** (environment files), what is **imported** (AST-
verified Python import set), what is **invoked** (executed by the automated
pipeline), and what is **declared-but-not-invoked**. Nothing is listed as required
that the code does not use; nothing used by the code is missing here.

Companion scripts: `envs/install_rocky96.sh` (create the environment),
`envs/verify_versions.sh` (check installed versions against this manifest),
`workflow/00_check_env.sh` (presence gate run by the pipeline itself).
Procedure for the exact resolved set: `envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md`
(lock generation remains a target-platform step; joint solvability has not been independently re-verified by a separate platform-validation campaign as part of this release).

## 1. Interpreter and Python packages (required)

Source of truth: `envs/cotu_amplicon_rocky96.yml` (existence of every pin on the
channel linux-64/noarch indexes was verified 2026-12-11 via api.anaconda.org; the
RESOLVED set is what the strict solve records in the LOCK).

| Package | Pinned version | Imported by (AST-verified import set) |
|---|---|---|
| python | 3.11.13 | runs all pipeline scripts (`python`) |
| biopython | 1.85 | `Bio` — divide/consensus/curation FASTQ/FASTA handling |
| regex | 2025.11.3 | `regex` — fuzzy primer pattern matching in divide |
| pyyaml | 6.0.3 | `yaml` — `--config` parsing (three-layer parameters) |

## 2. External executables (required — invoked by the automated pipeline)

| Tool | Pinned version | Invoked by | Note |
|---|---|---|---|
| fastqc | 0.12.1 | `workflow/01_qc.sh` | per-read QC reports |
| flash2 | 2.2.00 | `workflow/02_merge.sh` | primary merger; `flash` is the accepted fallback (env file ships flash2) |
| vsearch | **2.28.1 (hard scientific anchor)** | `scripts/consensus_pick.py` | clustering/consensus/abundance filter; any version deviation requires PI notification (LOCK procedure §) |
| sed | base platform | `scripts/consensus_pick.py` (`sed -i 's/;seqs=/;size=/'`) | GNU sed of the base OS; NOT a conda package and not separately checked by the gate — see workflow spec §3 |
| python | 3.11.13 | orchestrator + all `scripts/*` | must be the environment's python (gate checks importability) |

## 3. System-level base-OS dependencies (Rocky 9.6 base install provides all)

Not conda-managed; listed because the pipeline genuinely executes them:

| Provided by | Used for |
|---|---|
| bash | every `workflow/*.sh` / `scripts/pool_union.sh` (`set -euo pipefail`, arrays) |
| GNU coreutils (sha256sum, mkdir, mv, tee, date, sort, wc, …) | run record checksums, atomic moves, manifests |
| gzip | transparent `.gz` FASTQ input (`gzip` module + tool-level handling in fastqc/FLASH) |
| sed | consensus label correction (§2 last row) |
| curl | INSTALL STAGE ONLY (Miniforge download in `docs/01` §1 / install script) — not used at run time |
| tar / gzip or git | obtaining the repository (archive download or clone) — not used at run time |

## 4. Declared but NOT invoked by the automated pipeline (WARN tier only)

Source of truth: `envs/cotu_amplicon_optional_rocky96.yml`. The pipeline runs
without any of these; `00_check_env.sh` reports them as `[WARN]`, never `[ERROR]`.

| Tool | Pinned version | Status |
|---|---|---|
| multiqc | 1.32 | optional best-effort QC aggregation (`01_qc.sh` runs it when present) |
| mafft | 7.525 | declared by the project's MAFFT decision; **invoked by nothing** |
| blast | 2.16.0 | provides `blastn`/`makeblastdb` for documented MANUAL downstream steps only |

Over-declared packages removed from the legacy environment file during the
verification workstream (zero repo usage): pandas, seqkit, pigz, csvkit, rich.

## 5. Verification

```bash
bash envs/install_rocky96.sh          # create the environment from the pinned files
bash envs/verify_versions.sh          # EXACT-PIN check (§1–§2 versions, exact string equality)
bash workflow/00_check_env.sh         # the pipeline's presence gate (presence only, no versions)
```

Two different checks, deliberately separate: `00_check_env.sh` answers "is the
software present and callable"; `verify_versions.sh` answers "is every pinned
exact version installed". Exact-pin semantics (BC02): the version token is
extracted from the tool banner and compared by exact string equality —
trailing zeros are significant (`2.2.00`), and near-misses like `2.28.10` or
`2.2.001` are rejected; missing, unparseable, or erroring tools fail closed.
The `flash` merger fallback lets `workflow/02_merge.sh` run but does NOT
satisfy the `flash2=2.2.00` pin — with `flash` only, exact verification exits
non-zero (no FLASH≡FLASH2 equivalence is claimed).

Expected-version drift (including a vsearch other than 2.28.1) is a solve-drift
signal: report it, do not silently accept it (LOCK procedure, verification item 3).
