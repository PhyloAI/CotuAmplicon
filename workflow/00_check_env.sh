#!/usr/bin/env bash
set -euo pipefail
echo "[INFO] Checking required executables"
TOOLS=(python fastqc flash2 flash vsearch mafft blastn makeblastdb)
for tool in "${TOOLS[@]}"; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "[OK] $tool -> $(command -v "$tool")"
  else
    echo "[WARN] $tool not found"
  fi
done
echo "[INFO] Environment check finished"
