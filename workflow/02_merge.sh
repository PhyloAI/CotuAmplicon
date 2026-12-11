#!/usr/bin/env bash
set -euo pipefail
usage() { echo "Usage: bash workflow/02_merge.sh --r1 R1.fastq.gz --r2 R2.fastq.gz --outdir merged_dir [--flash-tool flash2]"; }
R1=""; R2=""; OUTDIR=""; FLASH_TOOL=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --r1) R1="$2"; shift 2 ;;
    --r2) R2="$2"; shift 2 ;;
    --outdir) OUTDIR="$2"; shift 2 ;;
    --flash-tool) FLASH_TOOL="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1"; usage; exit 1 ;;
  esac
done
[[ -z "$R1" || -z "$R2" || -z "$OUTDIR" ]] && { usage; exit 1; }
mkdir -p "$OUTDIR"
if [[ -z "$FLASH_TOOL" ]]; then
  if command -v flash2 >/dev/null 2>&1; then FLASH_TOOL="flash2";
  elif command -v flash >/dev/null 2>&1; then FLASH_TOOL="flash";
  else echo "[ERROR] Neither flash2 nor flash found"; exit 1; fi
else
  # WP02: a user-supplied --flash-tool must exist before we try to run it
  command -v "$FLASH_TOOL" >/dev/null 2>&1 || { echo "[ERROR] --flash-tool '$FLASH_TOOL' not found in PATH"; exit 1; }
fi
"$FLASH_TOOL" "$R1" "$R2" -d "$OUTDIR" -o out
# WP02: FLASH can exit 0 while producing no merged reads (nothing merged).
# Fail HERE with a clear message instead of letting 03_trim hit a missing file.
if [[ ! -s "$OUTDIR/out.extendedFrags.fastq" ]]; then
  echo "[ERROR] merger exited 0 but $OUTDIR/out.extendedFrags.fastq is missing or empty —" \
       "no read pairs merged (check insert sizes / read quality / the FLASH log in $OUTDIR)."
  exit 1
fi
echo "[INFO] Merge finished: $OUTDIR/out.extendedFrags.fastq"
