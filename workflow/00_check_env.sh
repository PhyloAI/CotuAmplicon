#!/usr/bin/env bash
# 00_check_env.sh — tiered environment gate for the CotuAmplicon pipeline (A5).
#
# Tiers (evidence: grep of workflow/ and scripts/ at commit b7d6a77e):
#   1. REQUIRED executables      — the automated pipeline fails without them
#      (01_qc.sh L16 hard-fails on fastqc; 02_merge.sh L17-21 on flash2/flash;
#       consensus_pick.py invokes vsearch; every stage runs under python).
#      Missing => [ERROR] and exit 1 BEFORE any compute starts.
#   2. REQUIRED python modules   — regex / Biopython / PyYAML are top-level
#      imports of the four pipeline scripts (divide L14-16, trim L4,
#      consensus L5, curation L5-6); a missing module otherwise crashes
#      mid-run with a traceback (finding F-5).
#      Missing => [ERROR] and exit 1.
#   3. OPTIONAL tools (WARN)     — multiqc (01_qc.sh L17 treats it as
#      best-effort), mafft (kept in the environment spec by decision D-02;
#      not used by the automated flow). Missing => WARN, exit unchanged.
#   4. MANUAL DOWNSTREAM tools   — blastn/makeblastdb are NOT called by
#      run_pipeline.sh; they belong to documented independent downstream
#      steps. Missing => WARN with that explanation, exit unchanged.
#
# Install suggestion (printed on failure) points at the V1 environment
# definition (envs/cotu_amplicon_rocky96.yml, env name cotu_amplicon_v1).
set -uo pipefail   # NOTE: deliberately no -e: this script must count ALL
                   # missing items and report them in one pass, then exit 1.

ERRORS=0

echo "[INFO] Checking environment (tiers: required executables / required python modules / optional / manual downstream)"

# ---- Tier 1: required executables -----------------------------------------
for tool in python fastqc vsearch; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "[OK] (required) $tool -> $(command -v "$tool")"
  else
    echo "[ERROR] required tool not found: $tool"
    ERRORS=$((ERRORS + 1))
  fi
done

# flash2 or flash — either one satisfies the merger (02_merge.sh fallback logic)
if command -v flash2 >/dev/null 2>&1; then
  echo "[OK] (required) flash2 -> $(command -v flash2)"
elif command -v flash >/dev/null 2>&1; then
  echo "[OK] (required) flash2 -> not found; using flash -> $(command -v flash) (supported fallback)"
else
  echo "[ERROR] required tool not found: flash2 (flash is an accepted fallback — neither was found)"
  ERRORS=$((ERRORS + 1))
fi

# ---- Tier 2: required python modules ---------------------------------------
if command -v python >/dev/null 2>&1; then
  for pair in "regex:regex" "Bio:biopython" "yaml:pyyaml"; do
    mod="${pair%%:*}"; pkg="${pair##*:}"
    if python -c "import $mod" >/dev/null 2>&1; then
      echo "[OK] (required python module) $mod"
    else
      echo "[ERROR] python module '$mod' is not importable (package '$pkg') — the pipeline scripts import it at start-up and would abort mid-run"
      ERRORS=$((ERRORS + 1))
    fi
  done
else
  echo "[WARN] python itself is missing — python module checks skipped (already counted above)"
fi

# ---- Tier 3: optional tools (WARN only) -------------------------------------
if command -v multiqc >/dev/null 2>&1; then
  echo "[OK] (optional) multiqc -> $(command -v multiqc)"
else
  echo "[WARN] multiqc not found — optional; QC aggregation (01_qc.sh) is skipped when absent"
fi
if command -v mafft >/dev/null 2>&1; then
  echo "[OK] (optional) mafft -> $(command -v mafft)"
else
  echo "[WARN] mafft not found — not used by the automated pipeline; kept in the environment spec by project decision D-02"
fi

# ---- Tier 4: manual downstream tools (WARN only, informational) -------------
for tool in blastn makeblastdb; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "[OK] (manual downstream) $tool -> $(command -v "$tool")"
  else
    echo "[WARN] $tool not found — NOT required by run_pipeline.sh; only needed for the independent manual downstream analysis steps (see documentation)"
  fi
done

# ---- Verdict ----------------------------------------------------------------
if (( ERRORS > 0 )); then
  echo "[ERROR] Environment check FAILED: $ERRORS required item(s) missing (listed above). No pipeline stage was started."
  echo "        Recommended fix — create the project environment:"
  echo "          conda create -y --strict-channel-priority -f envs/cotu_amplicon_rocky96.yml -n cotu_amplicon_v1"
  echo "          conda activate cotu_amplicon_v1"
  echo "        Or install the required packages into the active environment:"
  echo "          conda install -y --strict-channel-priority -c conda-forge -c bioconda python=3.11 biopython regex pyyaml fastqc flash2 vsearch"
  exit 1
fi
echo "[INFO] Environment check finished (all required items present)"
