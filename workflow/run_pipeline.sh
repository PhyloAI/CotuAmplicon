#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<EOF
Usage:
  bash workflow/run_pipeline.sh \
    --r1 sample_R1.fastq.gz \
    --r2 sample_R2.fastq.gz \
    --barcode config/barcode.csv \
    --primer config/primer.csv \
    --outdir results \
    [--config config/config.example.yaml] \
    [--force]

  --config  YAML file; divide/cluster/curation sections are honored
            (precedence: explicit CLI flags > config > code defaults).
  --force   Re-run into an existing --outdir: replaces ONLY the previous divide
            output tree inside <outdir>/divided (the divide step still aborts,
            listing files, if that directory holds anything else). Nothing is
            ever deleted silently.
EOF
}

R1=""
R2=""
BARCODE=""
PRIMER=""
OUTDIR=""
CONFIG=""
FLASH_TOOL=""
FORCE=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --r1) R1="$2"; shift 2 ;;
    --r2) R2="$2"; shift 2 ;;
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

if [[ -z "$R1" || -z "$R2" || -z "$BARCODE" || -z "$PRIMER" || -z "$OUTDIR" ]]; then
  usage
  exit 1
fi

mkdir -p "$OUTDIR"/{logs,qc,merged,trimmed,divided,consensus,reports,tmp}
LOG="$OUTDIR/logs/pipeline.log"
exec > >(tee -a "$LOG") 2>&1

echo "[INFO] Starting CotuAmplicon pipeline"
date

bash workflow/00_check_env.sh

bash workflow/01_qc.sh --r1 "$R1" --r2 "$R2" --outdir "$OUTDIR/qc"

bash workflow/02_merge.sh --r1 "$R1" --r2 "$R2" --outdir "$OUTDIR/merged" ${FLASH_TOOL:+--flash-tool "$FLASH_TOOL"}

bash workflow/03_trim.sh --input "$OUTDIR/merged/out.extendedFrags.fastq" --outdir "$OUTDIR/trimmed" ${CONFIG:+--config "$CONFIG"}

python scripts/divide_amplicons.py "$OUTDIR/trimmed/merged.trimmed.fastq" -b "$BARCODE" -p "$PRIMER" -o "$OUTDIR/divided" ${CONFIG:+--config "$CONFIG"} ${FORCE:+--force}

python scripts/consensus_pick.py --input-dir "$OUTDIR/divided/BARCODE-GENE" --outdir "$OUTDIR/consensus" ${CONFIG:+--config "$CONFIG"}

python scripts/curation_flags.py --input-dir "$OUTDIR/consensus" --outdir "$OUTDIR/reports" ${CONFIG:+--config "$CONFIG"}

echo "[INFO] Pipeline completed successfully"
date
