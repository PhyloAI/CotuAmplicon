#!/usr/bin/env bash
# CotuAmplicon — EXACT version verification against the pinned manifest (BC02)
# ----------------------------------------------------------------------------
# Checks the four executables the automated pipeline invokes (see
# envs/DEPENDENCIES.md §1–§2) against the exact versions pinned in
# envs/cotu_amplicon_rocky96.yml. Run inside the activated environment:
#
#     conda activate cotu_amplicon_v1
#     bash envs/verify_versions.sh
#
# Verification semantics (FINAL-CLOSURE-01 BC02 — replaces the old substring
# containment check, which wrongly accepted e.g. 3.11.130 vs 3.11.13):
#   * the version token is EXTRACTED from the tool's first output line with an
#     anchored per-tool pattern (real banner formats, see patterns below);
#   * the extracted token is compared to the pinned version by EXACT STRING
#     equality — trailing zeros are significant ("2.2.00"), no substring or
#     fuzzy-numeric comparison is used;
#   * FAIL CLOSED: a non-zero exit code from the --version invocation, a
#     missing executable, or an unparseable banner is a [FAIL], never a pass;
#   * vsearch 2.28.1 is a hard scientific anchor — every other version is a
#     [FAIL] and a deviation on the reference machine requires PI notification
#     (envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md, verification item 3).
#
# FLASH fallback policy (FINAL-CLOSURE-01 §4.3): the workflow accepts `flash`
# as a runtime merger fallback (workflow/02_merge.sh), but that fallback does
# NOT satisfy the reference-environment pin flash2=2.2.00. If only `flash` is
# present, this script reports the fallback as available AND exits non-zero —
# exact-pin verification is not passed, and FLASH is not claimed equivalent
# to FLASH2.
#
# Exact-pin scope: the four executables below. Python modules (Bio, regex,
# yaml) are checked for importability only — their exact versions are pinned
# by the conda environment file and the Rocky LOCK, not by this script.
#
# Exit codes: 0 all four exact pins verified + modules importable · 1 at least
# one FAIL (mismatch, missing, unparseable, command error, or flash-only
# fallback) — report it, do not silently accept it.
#
# Keep the expectations below in sync with envs/cotu_amplicon_rocky96.yml;
# changing a pin means changing BOTH (change-register entry required).
set -u

EXPECTED_PYTHON="3.11.13"
EXPECTED_VSEARCH="2.28.1"        # hard scientific anchor — exact, no tolerance
EXPECTED_FASTQC="0.12.1"
EXPECTED_FLASH2="2.2.00"

FAIL=0

# check_exact <name> <expected> <raw-output> <rc> <ERE with version in group 1>
# Anchored patterns model the real first-line banners:
#   python  "Python 3.11.13"                                  (full line)
#   vsearch "vsearch v2.28.1_Linux_x86_64, 8.3 GB RAM, ..."   (prefix + boundary)
#   fastqc  "FastQC v0.12.1"                                  (full line)
#   flash2  "FLASH2 v2.2.00"                                  (full line)
check_exact() {
  local name="$1" exp="$2" raw="$3" rc="$4" re="$5" line parsed
  if [[ "$rc" -ne 0 ]]; then
    echo "[FAIL] $name: '$name --version' exited rc=$rc (command error — FAIL CLOSED)"
    FAIL=1
    return
  fi
  line="${raw%%$'\n'*}"
  if [[ -z "$line" ]]; then
    echo "[FAIL] $name: no version output (FAIL CLOSED)"
    FAIL=1
    return
  fi
  if [[ "$line" =~ $re ]]; then
    parsed="${BASH_REMATCH[1]}"
    if [[ "$parsed" == "$exp" ]]; then
      echo "[OK]   $name: exact-pin match $parsed"
    else
      echo "[FAIL] $name: parsed '$parsed' != expected exact '$exp' — solve drift? (raw: $line)"
      FAIL=1
    fi
  else
    echo "[FAIL] $name: could not parse a version token from output (FAIL CLOSED) (raw: $line)"
    FAIL=1
  fi
}

# --- interpreter ------------------------------------------------------------
if command -v python >/dev/null 2>&1; then
  RAW="$(python --version 2>&1)"; RC=$?
  check_exact python "$EXPECTED_PYTHON" "$RAW" "$RC" '^Python ([0-9]+(\.[0-9]+)*)$'
else
  echo "[FAIL] python: not found in PATH (environment not activated?)"; FAIL=1
fi

# --- required executables -----------------------------------------------------
if command -v vsearch >/dev/null 2>&1; then
  RAW="$(vsearch --version 2>&1)"; RC=$?
  check_exact vsearch "$EXPECTED_VSEARCH" "$RAW" "$RC" '^vsearch v([0-9]+(\.[0-9]+)*)([[:space:]_]|$)'
else
  echo "[FAIL] vsearch: not found in PATH (environment not activated?)"; FAIL=1
fi

if command -v fastqc >/dev/null 2>&1; then
  RAW="$(fastqc --version 2>&1)"; RC=$?
  check_exact fastqc "$EXPECTED_FASTQC" "$RAW" "$RC" '^FastQC v?([0-9]+(\.[0-9]+)*)$'
else
  echo "[FAIL] fastqc: not found in PATH (environment not activated?)"; FAIL=1
fi

if command -v flash2 >/dev/null 2>&1; then
  RAW="$(flash2 --version 2>&1)"; RC=$?
  check_exact flash2 "$EXPECTED_FLASH2" "$RAW" "$RC" '^FLASH2 v?([0-9]+(\.[0-9]+)*)$'
elif command -v flash >/dev/null 2>&1; then
  RAWF="$(flash --version 2>&1)"; RC=$?
  echo "[FAIL] flash2: not found — runtime merger fallback 'flash' detected (raw: $RAWF)"
  echo "       flash is accepted by workflow/02_merge.sh at merge time, but it does NOT"
  echo "       satisfy the reference-environment pin flash2=$EXPECTED_FLASH2; exact-pin"
  echo "       verification is NOT passed (no equivalence claim is made)."
  FAIL=1
else
  echo "[FAIL] flash2: not found in PATH (environment not activated?)"; FAIL=1
fi

# --- python modules (AST-verified import set: Bio, regex, yaml) --------------
if python -c "import Bio, regex, yaml" 2>/dev/null; then
  echo "[OK]   python modules: Bio, regex, yaml importable (importability only — see header)"
else
  echo "[FAIL] python modules: import Bio/regex/yaml failed — wrong environment?"
  FAIL=1
fi

echo ""
if [[ "$FAIL" -eq 0 ]]; then
  echo "[INFO] Version verification PASSED (exact-pin match for all four executables; modules importable)."
else
  echo "[ERROR] Version verification FAILED — see [FAIL] lines above. On the reference"
  echo "        machine, re-check the strict solve (docs/01 §2) and the LOCK procedure's"
  echo "        drift policy (envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md)."
fi
exit "$FAIL"
