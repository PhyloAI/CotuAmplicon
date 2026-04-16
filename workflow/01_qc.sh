#!/usr/bin/env bash
set -euo pipefail
usage() { echo "Usage: bash workflow/01_qc.sh --r1 R1.fastq.gz --r2 R2.fastq.gz --outdir qc_dir"; }
R1=""; R2=""; OUTDIR=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --r1) R1="$2"; shift 2 ;;
    --r2) R2="$2"; shift 2 ;;
    --outdir) OUTDIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1"; usage; exit 1 ;;
  esac
done
[[ -z "$R1" || -z "$R2" || -z "$OUTDIR" ]] && { usage; exit 1; }
mkdir -p "$OUTDIR"
fastqc -o "$OUTDIR" "$R1" "$R2" || { echo "[ERROR] fastqc failed"; exit 1; }
if command -v multiqc >/dev/null 2>&1; then multiqc -o "$OUTDIR" "$OUTDIR" || true; fi
echo "[INFO] QC finished: $OUTDIR"
