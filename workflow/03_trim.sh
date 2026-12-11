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
[[ -r "$INPUT" ]] || { echo "[ERROR] input not found or unreadable: $INPUT"; exit 1; }
# WP02: locate scripts/ relative to THIS script, not the caller's CWD
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$OUTDIR"
TRIM5=0; TRIM3=10
if [[ -n "$CONFIG" ]]; then
  readarray -t vals < <(python - "$CONFIG" <<'PY'
import sys, yaml
try:
    with open(sys.argv[1]) as fh:
        cfg = yaml.safe_load(fh) or {}
except Exception as exc:
    raise SystemExit(f"[ERROR] cannot read --config {sys.argv[1]}: {exc}")
if not isinstance(cfg, dict):
    raise SystemExit(f"[ERROR] --config must contain a YAML mapping at top level: {sys.argv[1]}")
trim = cfg.get("trim", {}) or {}
if not isinstance(trim, dict):
    raise SystemExit("[ERROR] trim: section in config must be a mapping of key/value pairs")
print(trim.get("trim5", 0))
print(trim.get("trim3", 10))
PY
)
  # WP02: guard against an empty/failed read (set -u would otherwise surface a
  # confusing "unbound variable" instead of the config error)
  if [[ ${#vals[@]} -lt 2 ]]; then
    echo "[ERROR] failed to read trim parameters from config: $CONFIG (see parser message above)" >&2
    exit 1
  fi
  TRIM5="${vals[0]}"; TRIM3="${vals[1]}"
fi
python "$SCRIPT_DIR/../scripts/trim_reads.py" --input "$INPUT" --output "$OUTDIR/merged.trimmed.fastq" --trim5 "$TRIM5" --trim3 "$TRIM3"
echo "[INFO] Trim finished: $OUTDIR/merged.trimmed.fastq"
