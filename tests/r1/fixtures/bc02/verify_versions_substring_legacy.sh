#!/usr/bin/env bash
# ============================================================================
# TEST FIXTURE — BC02 LEGACY (DEFECTIVE) SUBSTRING VERSION CHECKER
# Archived verbatim (minus this banner) from commit 61e882d envs/verify_
# versions.sh, solely to reproduce the wrong-acceptance defect inside
# tests/r1/test_bc02_version_checker.sh (T-LEG cases). This fixture MUST NOT
# be used as an environment check; the production checker is envs/
# verify_versions.sh (exact-pin). Do not edit the body below.
# ============================================================================
# CotuAmplicon — verify installed versions against the pinned manifest
# ----------------------------------------------------------------------------
# Checks the tools/modules the automated pipeline actually invokes (see
# envs/DEPENDENCIES.md §1–§2) against the versions pinned in
# envs/cotu_amplicon_rocky96.yml. Run inside the activated environment:
#
#     conda activate cotu_amplicon_v1
#     bash envs/verify_versions.sh
#
# Exit codes: 0 all expected versions matched · 1 at least one mismatch/missing
# (SOLVE DRIFT or wrong environment — report it, do not silently accept it;
# vsearch != 2.28.1 is a scientific-anchor deviation and requires PI
# notification per the LOCK procedure).
#
# Keep the expectations below in sync with envs/cotu_amplicon_rocky96.yml;
# changing a pin means changing BOTH (change-register entry required).
set -u

EXPECTED_PYTHON="3.11.13"
EXPECTED_VSEARCH="2.28.1"        # hard scientific anchor — exact, no tolerance
EXPECTED_FASTQC="0.12.1"
EXPECTED_FLASH2="2.2.00"

FAIL=0
report() { # report <name> <expected> <actual-or-MISSING> [full-line]
  local name="$1" exp="$2" act="$3"
  if [[ "$act" == MISSING ]]; then
    echo "[FAIL] $name: not found in PATH (environment not activated?)"; FAIL=1; return
  fi
  if [[ "$act" == *"$exp"* ]]; then
    echo "[OK]   $name: $act (expected '$exp')"
  else
    echo "[FAIL] $name: got '$act', expected to contain '$exp' — solve drift?"
    FAIL=1
  fi
}

# --- interpreter ------------------------------------------------------------
if command -v python >/dev/null 2>&1; then
  PYVER="$(python --version 2>&1 | awk '{print $2}')"
  report "python" "$EXPECTED_PYTHON" "$PYVER"
else
  report "python" "$EXPECTED_PYTHON" MISSING
fi

# --- required executables -----------------------------------------------------
if command -v vsearch >/dev/null 2>&1; then
  VV="$(vsearch --version 2>&1 | head -1)"
  report "vsearch" "$EXPECTED_VSEARCH" "$VV"
else
  report "vsearch" "$EXPECTED_VSEARCH" MISSING
fi

if command -v fastqc >/dev/null 2>&1; then
  FQ="$(fastqc --version 2>&1 | head -1)"
  report "fastqc" "$EXPECTED_FASTQC" "$FQ"
else
  report "fastqc" "$EXPECTED_FASTQC" MISSING
fi

if command -v flash2 >/dev/null 2>&1; then
  FL="$(flash2 --version 2>&1 | head -1)"
  report "flash2" "$EXPECTED_FLASH2" "$FL"
elif command -v flash >/dev/null 2>&1; then
  FL="$(flash --version 2>&1 | head -1)"
  echo "[WARN] flash (v1 fallback) found instead of flash2 — accepted merger"
  echo "       fallback, but the pinned environment ships flash2: $FL"
else
  report "flash2" "$EXPECTED_FLASH2" MISSING
fi

# --- python modules (AST-verified import set: Bio, regex, yaml) --------------
if python -c "import Bio, regex, yaml" 2>/dev/null; then
  echo "[OK]   python modules: Bio, regex, yaml importable"
else
  echo "[FAIL] python modules: import Bio/regex/yaml failed — wrong environment?"
  FAIL=1
fi

echo ""
if [[ "$FAIL" -eq 0 ]]; then
  echo "[INFO] Version verification PASSED (all required components match the pinned manifest)."
else
  echo "[ERROR] Version verification FAILED — see [FAIL] lines above. On the reference"
  echo "        machine, re-check the strict solve (docs/01 §2) and the LOCK procedure's"
  echo "        drift policy (envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md)."
fi
exit "$FAIL"
