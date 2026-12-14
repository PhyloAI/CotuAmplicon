#!/usr/bin/env bash
# run_pipeline.sh — CotuAmplicon V1 unified main pipeline (WP06) with run
# records (WP07). One command runs the whole analysis:
#
#   single unit : input validation -> QC -> merge -> trim -> divide
#                 -> consensus -> curation -> outputs + summary
#   multi-lane  : repeat --lane once per lane; each lane gets its own
#                 validation/QC/merge/trim/divide under <outdir>/lanes/<name>,
#                 then the ACCEPTED generation-safe pooling tool
#                 (scripts/pool_union.sh) pools the BARCODE-GENE union into
#                 <outdir>/pooled/BARCODE-GENE, and consensus/curation run on
#                 the pool. Pooling is never re-implemented here.
#
# Every run writes a complete run record under <outdir>/run_record/ (input
# manifest + checksums, config snapshot, software versions, commands,
# per-stage logs, stage exit codes, output manifest, summary).
# R1-WP02 policy: EVERY invocation requires a NEW (or completely empty)
# output directory. An interrupted run is preserved as an immutable
# execution record: it cannot be resumed in place and is never cleaned or
# overwritten automatically. To repeat the analysis, use a new output
# directory.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# WP07: capture the invocation BEFORE argument parsing below consumes $@ via
# shift; command.txt in the run record must show the FULL original command.
ORIG_ARGS=("$@")

usage() {
  cat <<EOF
Usage (single unit):
  bash workflow/run_pipeline.sh \
    --r1 sample_R1.fastq.gz --r2 sample_R2.fastq.gz \
    --barcode config/barcode.csv --primer config/primer.csv \
    --outdir results [--config config/config.example.yaml] \
    [--flash-tool flash2] [--force]

Usage (multi-lane, pooled):
  bash workflow/run_pipeline.sh \
    --lane L001:L001_R1.fastq.gz:L001_R2.fastq.gz \
    --lane L002:L002_R1.fastq.gz:L002_R2.fastq.gz \
    --barcode config/barcode.csv --primer config/primer.csv \
    --outdir results [--config ...] [--flash-tool ...] [--force]

  --lane NAME:R1:R2   one per lane (repeatable); NAME must satisfy the V1
                      identifier policy (scripts/validate_identifier.py).
                      Per-lane outputs: <outdir>/lanes/<NAME>/...
                      Pool:             <outdir>/pooled/BARCODE-GENE
  --config   YAML file; divide/trim/cluster/curation sections are honored
             (precedence: explicit CLI flags > config > code defaults).
  --force    Passed to the divide step only: replaces a previous divide
             generation via the A1 ownership-manifest quarantine policy
             (verified, MOVED to .divide-quarantine/, never deleted).
  Every completed run leaves a full record under <outdir>/run_record/.
  --outdir must be NEW or completely empty; an existing (interrupted or
  completed) run directory is rejected untouched — use a new --outdir.
EOF
}

R1="" ; R2="" ; BARCODE="" ; PRIMER="" ; OUTDIR="" ; CONFIG="" ; FLASH_TOOL="" ; FORCE=""
LANES=()   # entries: NAME:R1:R2

while [[ $# -gt 0 ]]; do
  case "$1" in
    --r1) R1="$2"; shift 2 ;;
    --r2) R2="$2"; shift 2 ;;
    --lane) LANES+=("$2"); shift 2 ;;
    --barcode) BARCODE="$2"; shift 2 ;;
    --primer) PRIMER="$2"; shift 2 ;;
    --outdir) OUTDIR="$2"; shift 2 ;;
    --config) CONFIG="$2"; shift 2 ;;
    --flash-tool) FLASH_TOOL="$2"; shift 2 ;;
    --force) FORCE="1"; shift 1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1"; usage; exit 1 ;;
  esac
done

MODE="single"
[[ ${#LANES[@]} -gt 0 ]] && MODE="lanes"

# ---- argument completeness --------------------------------------------------
ARGS_OK=1
if [[ "$MODE" == "single" && ( -z "$R1" || -z "$R2" ) ]]; then ARGS_OK=0; fi
if [[ "$MODE" == "lanes" && ( -n "$R1" || -n "$R2" ) ]]; then
  echo "[ERROR] --r1/--r2 cannot be combined with --lane mode (each --lane carries its own reads)."; ARGS_OK=0
fi
[[ -z "$BARCODE" || -z "$PRIMER" || -z "$OUTDIR" ]] && ARGS_OK=0
[[ "$ARGS_OK" -eq 0 ]] && { usage; exit 1; }

# ---- input validation: BEFORE anything is created (zero-change refusal) -----
INPUT_ERRORS=0
check_file() { [[ -r "$1" ]] || { echo "[ERROR] input not found or unreadable: $1"; INPUT_ERRORS=1; }; }
if [[ "$MODE" == "single" ]]; then
  check_file "$R1"; check_file "$R2"
else
  # R1-WP01: lane specification validation (three fields, lane-name policy,
  # case-sensitive duplicate rejection, readable reads) lives ONLY in
  # scripts/validate_identifier.py — the Bash side just invokes and gates.
  python "$REPO_ROOT/scripts/validate_identifier.py" lane "${LANES[@]}" || INPUT_ERRORS=1
fi
check_file "$BARCODE"; check_file "$PRIMER"
# R1-WP01: same identifier-table validation as divide_amplicons.py performs,
# run here BEFORE --outdir is created (shared single-source module, CLI mode).
if [[ -r "$BARCODE" && -r "$PRIMER" ]]; then
  python "$REPO_ROOT/scripts/validate_identifier.py" tables "$BARCODE" "$PRIMER" || INPUT_ERRORS=1
fi
if [[ -n "$CONFIG" && ! -r "$CONFIG" ]]; then
  echo "[ERROR] --config not found or unreadable: $CONFIG"; INPUT_ERRORS=1
fi
if [[ "$INPUT_ERRORS" -ne 0 ]]; then
  echo "[ERROR] input validation failed; no stage was started and no files or directories were created."
  exit 1
fi

# ---- output-directory policy (R1-WP02): one invocation, one new directory ---
# Accepted: (1) --outdir does not exist; (2) --outdir exists and is COMPLETELY
# EMPTY. Rejected (BEFORE anything is created or modified): --outdir contains
# ANY file or subdirectory — including ANY run_record/, whether the previous
# run COMPLETED or was INTERRUPTED. An interrupted run is preserved as an
# immutable execution record: no in-place resume, no .retry log appendage,
# no automatic cleanup. To repeat the analysis, use a new output directory.
RECORD="$OUTDIR/run_record"
if [[ -e "$OUTDIR" && ! -d "$OUTDIR" ]]; then
  echo "[ERROR] --outdir exists but is not a directory: $OUTDIR"
  exit 1
fi
if [[ -d "$OUTDIR" ]]; then
  if [[ -e "$RECORD" ]]; then
    if [[ -e "$RECORD/RUN_COMPLETED" ]]; then
      echo "[ERROR] this --outdir holds a COMPLETED run ($RECORD/RUN_COMPLETED)."
    else
      echo "[ERROR] this --outdir holds an INTERRUPTED run record ($RECORD)."
      echo "        An interrupted run is preserved as an immutable execution record."
    fi
    echo "        To repeat the analysis, use a NEW --outdir. This directory was"
    echo "        NOT modified and NOTHING was created or removed."
    exit 1
  fi
  if [[ -n "$(ls -A -- "$OUTDIR")" ]]; then
    echo "[ERROR] this --outdir already exists and is NOT empty: $OUTDIR"
    echo "        Every pipeline invocation must use a new (or completely empty)"
    echo "        output directory. Use a NEW --outdir. This directory was NOT"
    echo "        modified and NOTHING was created or removed."
    exit 1
  fi
fi

mkdir -p "$OUTDIR"/{logs,qc,merged,trimmed,divided,consensus,reports,tmp} "$RECORD"
LOG="$OUTDIR/logs/pipeline.log"
exec > >(tee -a "$LOG") 2>&1

echo "[INFO] CotuAmplicon pipeline run ($MODE mode)"
date

# ---- stage runner: per-stage log + exit code + status table (WP07) ----------
# R1-WP02: the run record is guaranteed fresh (new/empty --outdir enforced
# above), so stage_status.tsv is created here and NEVER appended-to across
# invocations; the old .retry log suffix behavior is removed.
STAGE_STATUS="$RECORD/stage_status.tsv"
printf 'stage\tstart_utc\tend_utc\texit_code\n' > "$STAGE_STATUS"
run_stage() {
  local name="$1"; shift
  local s e rc log="$RECORD/$name.log"
  printf '[CMD] %s\n' "$*" | tee "$log"
  s="$(date -u +%FT%TZ)"
  set +e; "$@" >> "$log" 2>&1; rc=$?; set -e
  e="$(date -u +%FT%TZ)"
  printf '%s\t%s\t%s\t%s\n' "$name" "$s" "$e" "$rc" >> "$STAGE_STATUS"
  cat "$log"
  if [[ $rc -ne 0 ]]; then
    echo "[ERROR] stage '$name' failed (exit $rc). Full log: $log ; pipeline stopped."
    exit "$rc"
  fi
}

# ---- run record: inputs, config, versions, command ---------------------------
sha_of() { sha256sum "$1" | cut -d' ' -f1; }
{ printf 'file\tbytes\tsha256\n'
  if [[ "$MODE" == "single" ]]; then
    printf '%s\t%s\t%s\n' "$R1" "$(stat -c%s "$R1")" "$(sha_of "$R1")"
    printf '%s\t%s\t%s\n' "$R2" "$(stat -c%s "$R2")" "$(sha_of "$R2")"
  else
    for spec in "${LANES[@]}"; do
      IFS=':' read -r ln lr1 lr2 <<< "$spec"
      printf '%s\t%s\t%s\n' "$lr1" "$(stat -c%s "$lr1")" "$(sha_of "$lr1")"
      printf '%s\t%s\t%s\n' "$lr2" "$(stat -c%s "$lr2")" "$(sha_of "$lr2")"
    done
  fi
  printf '%s\t%s\t%s\n' "$BARCODE" "$(stat -c%s "$BARCODE")" "$(sha_of "$BARCODE")"
  printf '%s\t%s\t%s\n' "$PRIMER" "$(stat -c%s "$PRIMER")" "$(sha_of "$PRIMER")"
  [[ -n "$CONFIG" ]] && printf '%s\t%s\t%s\n' "$CONFIG" "$(stat -c%s "$CONFIG")" "$(sha_of "$CONFIG")"
} > "$RECORD/input_manifest.tsv.tmp"
mv "$RECORD/input_manifest.tsv.tmp" "$RECORD/input_manifest.tsv"   # atomic (R1-WP02)

# R1-WP02: critical metadata is staged to .tmp and atomically renamed, so a
# crashed write can never leave a half-written record file in place.
if [[ -n "$CONFIG" ]]; then cp -p "$CONFIG" "$RECORD/config_snapshot.yaml.tmp" \
    && mv "$RECORD/config_snapshot.yaml.tmp" "$RECORD/config_snapshot.yaml"
else printf '# no --config supplied; code defaults + CLI flags apply\n' > "$RECORD/config_snapshot.yaml.tmp" \
    && mv "$RECORD/config_snapshot.yaml.tmp" "$RECORD/config_snapshot.yaml"
fi

{ echo "# software versions (recorded at run start)"
  echo "## platform"; uname -a; grep PRETTY_NAME /etc/os-release 2>/dev/null || true
  echo "## python"; python --version 2>&1
  echo "## modules"; python -c "import importlib.metadata as m; [print(p, m.version(p)) for p in ('biopython','regex','pyyaml')]" 2>&1 || echo "module version capture failed"
  echo "## vsearch"; vsearch --version 2>&1 | head -2 || true
  echo "## fastqc"; fastqc --version 2>&1 || true
  echo "## flash"; if [[ -n "$FLASH_TOOL" ]]; then echo "user-selected: $FLASH_TOOL"; elif command -v flash2 >/dev/null 2>&1; then echo "flash2 will be used (auto)"; elif command -v flash >/dev/null 2>&1; then echo "flash will be used (auto)"; else echo "none (merge stage will fail)"; fi
} > "$RECORD/software_versions.txt.tmp"
mv "$RECORD/software_versions.txt.tmp" "$RECORD/software_versions.txt"   # atomic (R1-WP02)

{ printf '%s' "$0"; for a in "${ORIG_ARGS[@]}"; do printf ' %q' "$a"; done; printf '\n'; } > "$RECORD/command.txt.tmp"
mv "$RECORD/command.txt.tmp" "$RECORD/command.txt"   # atomic (R1-WP02); full original arguments preserved

# ---- stages ------------------------------------------------------------------
run_stage 00_check_env bash "$REPO_ROOT/workflow/00_check_env.sh"

if [[ "$MODE" == "single" ]]; then
  run_stage 01_qc     bash "$REPO_ROOT/workflow/01_qc.sh" --r1 "$R1" --r2 "$R2" --outdir "$OUTDIR/qc"
  MERGE_ARGS=(--r1 "$R1" --r2 "$R2" --outdir "$OUTDIR/merged")
  [[ -n "$FLASH_TOOL" ]] && MERGE_ARGS+=(--flash-tool "$FLASH_TOOL")
  run_stage 02_merge  bash "$REPO_ROOT/workflow/02_merge.sh" "${MERGE_ARGS[@]}"
  TRIM_ARGS=(--input "$OUTDIR/merged/out.extendedFrags.fastq" --outdir "$OUTDIR/trimmed")
  [[ -n "$CONFIG" ]] && TRIM_ARGS+=(--config "$CONFIG")
  run_stage 03_trim   bash "$REPO_ROOT/workflow/03_trim.sh" "${TRIM_ARGS[@]}"
  DIV_ARGS=("$OUTDIR/trimmed/merged.trimmed.fastq" -b "$BARCODE" -p "$PRIMER" -o "$OUTDIR/divided")
  [[ -n "$CONFIG" ]] && DIV_ARGS+=(--config "$CONFIG")
  [[ -n "$FORCE" ]] && DIV_ARGS+=(--force)
  run_stage 04_divide python "$REPO_ROOT/scripts/divide_amplicons.py" "${DIV_ARGS[@]}"
  CONSENSUS_INPUT="$OUTDIR/divided/BARCODE-GENE"
else
  LANE_NAMES=()
  for spec in "${LANES[@]}"; do
    IFS=':' read -r ln lr1 lr2 <<< "$spec"
    LANE_NAMES+=("$ln")
    LOUT="$OUTDIR/lanes/$ln"
    mkdir -p "$LOUT"/{qc,merged,trimmed,divided}
    run_stage "01_qc.$ln"     bash "$REPO_ROOT/workflow/01_qc.sh" --r1 "$lr1" --r2 "$lr2" --outdir "$LOUT/qc"
    LMERGE=(--r1 "$lr1" --r2 "$lr2" --outdir "$LOUT/merged")
    [[ -n "$FLASH_TOOL" ]] && LMERGE+=(--flash-tool "$FLASH_TOOL")
    run_stage "02_merge.$ln"  bash "$REPO_ROOT/workflow/02_merge.sh" "${LMERGE[@]}"
    LTRIM=(--input "$LOUT/merged/out.extendedFrags.fastq" --outdir "$LOUT/trimmed")
    [[ -n "$CONFIG" ]] && LTRIM+=(--config "$CONFIG")
    run_stage "03_trim.$ln"   bash "$REPO_ROOT/workflow/03_trim.sh" "${LTRIM[@]}"
    LDIV=("$LOUT/trimmed/merged.trimmed.fastq" -b "$BARCODE" -p "$PRIMER" -o "$LOUT/divided")
    [[ -n "$CONFIG" ]] && LDIV+=(--config "$CONFIG")
    [[ -n "$FORCE" ]] && LDIV+=(--force)
    run_stage "04_divide.$ln" python "$REPO_ROOT/scripts/divide_amplicons.py" "${LDIV[@]}"
  done
  # pooling: the ACCEPTED generation-safe tool, zero reimplementation.
  # pool_union.sh requires the pool PARENT to pre-exist (it only creates the
  # pool directory itself via staging->activation); create it here, tool untouched.
  mkdir -p "$OUTDIR/pooled"
  run_stage 05_pool bash "$REPO_ROOT/scripts/pool_union.sh" "$OUTDIR/lanes" "${LANE_NAMES[*]}" "$OUTDIR/pooled/BARCODE-GENE"
  CONSENSUS_INPUT="$OUTDIR/pooled/BARCODE-GENE"
fi

CON_ARGS=(--input-dir "$CONSENSUS_INPUT" --outdir "$OUTDIR/consensus")
[[ -n "$CONFIG" ]] && CON_ARGS+=(--config "$CONFIG")
run_stage 06_consensus python "$REPO_ROOT/scripts/consensus_pick.py" "${CON_ARGS[@]}"

CUR_ARGS=(--input-dir "$OUTDIR/consensus" --outdir "$OUTDIR/reports")
[[ -n "$CONFIG" ]] && CUR_ARGS+=(--config "$CONFIG")
run_stage 07_curation python "$REPO_ROOT/scripts/curation_flags.py" "${CUR_ARGS[@]}"

# ---- outputs manifest + summary + completion marker (WP07; R1-WP03 policy) ---
# R1-WP03 manifest scope: EVERY regular output file EXCEPT (1) anything under
# run_record/ and (2) the actively written logs/pipeline.log. pipeline.log is
# an execution log still growing while this manifest is produced (and beyond),
# so it is explicitly outside the immutable output-manifest checksum scope.
# TSV columns are unchanged: file<TAB>bytes<TAB>sha256.
( cd "$OUTDIR" && find . -type f ! -path "./run_record/*" ! -path "./logs/pipeline.log" -printf '%p\t%s\n' \
  | while IFS=$'\t' read -r p sz; do printf '%s\t%s\t%s\n' "$p" "$sz" "$(sha256sum "$p" | cut -d" " -f1)"; done \
) > "$RECORD/output_manifest.tsv"

{ echo "# CotuAmplicon run summary"
  echo "mode: $MODE"
  [[ "$MODE" == "lanes" ]] && echo "lanes: ${LANE_NAMES[*]}"
  echo "consensus input: $CONSENSUS_INPUT"
  echo; echo "## stage status"; column -t -s $'\t' "$STAGE_STATUS" 2>/dev/null || cat "$STAGE_STATUS"
  echo; echo "## divide funnel"
  if [[ "$MODE" == "single" ]]; then
    echo "[divided]"; cat "$OUTDIR/divided/divide_summary.tsv"
  else
    for ln in "${LANE_NAMES[@]}"; do echo "[lanes/$ln]"; cat "$OUTDIR/lanes/$ln/divided/divide_summary.tsv"; echo; done
    echo "[pool] pooled files (from pooling_manifest.tsv):"
    if [[ -r "$OUTDIR/pooled/BARCODE-GENE/pooling_manifest.tsv" ]]; then
      awk 'END{print NR-1}' "$OUTDIR/pooled/BARCODE-GENE/pooling_manifest.tsv"
    else
      echo "  (pooling manifest not found — inspect 05_pool log)"
    fi
  fi
  echo; echo "## key outputs"
  echo "top consensus: $OUTDIR/consensus/*.top.fasta"
  echo "curation report: $OUTDIR/reports/curation_flags.tsv"
} > "$RECORD/run_summary.txt"

date -u +%FT%TZ > "$RECORD/RUN_COMPLETED"
echo "[INFO] Pipeline completed successfully (record: $RECORD)"
date
