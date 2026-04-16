#!/usr/bin/env bash
set -euo pipefail
usage() { echo "Usage: bash workflow/03_trim.sh --input merged.fastq --outdir trimmed_dir [--config config.yaml]"; }
INPUT=""; OUTDIR=""; CONFIG=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --input) INPUT="$2"; shift 2 ;;
    --outdir) OUTDIR="$2"; shift 2 ;;
    --config) CONFIG="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1"; usage; exit 1 ;;
  esac
done
[[ -z "$INPUT" || -z "$OUTDIR" ]] && { usage; exit 1; }
mkdir -p "$OUTDIR"
TRIM5=0; TRIM3=10
if [[ -n "$CONFIG" ]]; then
  readarray -t vals < <(python - "$CONFIG" <<'PY'
import sys, yaml
with open(sys.argv[1]) as fh:
    cfg = yaml.safe_load(fh) or {}
trim = cfg.get("trim", {})
print(trim.get("trim5", 0))
print(trim.get("trim3", 10))
PY
)
  TRIM5="${vals[0]}"; TRIM3="${vals[1]}"
fi
python scripts/trim_reads.py --input "$INPUT" --output "$OUTDIR/merged.trimmed.fastq" --trim5 "$TRIM5" --trim3 "$TRIM3"
echo "[INFO] Trim finished: $OUTDIR/merged.trimmed.fastq"
