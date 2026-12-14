#!/usr/bin/env bash
# CotuAmplicon — BC02 exact-version-checker tests (FINAL-CLOSURE-01 WP01)
# ----------------------------------------------------------------------------
# Standalone test program for envs/verify_versions.sh (exact-pin semantics).
# Isolation contract: every case runs the checker with PATH set to a freshly
# built stub directory + the bash utility dir only (no system software is
# consulted or modified; no venv required — the driver is pure bash).
# Registered cases (FINAL-CLOSURE-01 §4.4):
#   T-P-01                 all four pins exact-match (real vsearch banner format)
#   T-N-01..T-N-04         wrong versions 3.11.130 / 2.28.10 / 0.12.10 / 2.2.001
#   T-A-01 tool missing    T-A-02 empty version output
#   T-A-03 unparseable banner  T-A-04 --version exits non-zero
#   T-A-05 version token polluted (3.11.13rc1)
#   T-A-06 flash-only fallback -> pin NOT satisfied, non-zero exit
#   T-A-07 trailing text after version field  T-A-08 module import failure
#   T-L-01..T-L-04         legacy substring fixture MUST reproduce the
#                          wrong-acceptance (exit 0) — defect evidence
# Each case checks: exit code, stdout/stderr markers, and the parsed version
# token reported by the checker.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
CHECKER="${BC02_CHECKER:-$REPO/envs/verify_versions.sh}"
LEGACY="${BC02_LEGACY:-$HERE/fixtures/bc02/verify_versions_substring_legacy.sh}"

TAIL="$(dirname "$(command -v bash)")"
for need in awk head; do
  command -v "$need" >/dev/null 2>&1 || { echo "driver: need '$need' next to bash"; exit 2; }
done
# Force a POSIX temp root: on MINGW hosts TMPDIR may point at a Windows
# drive-prefixed path (C:\...\Temp), which breaks PATH stub resolution.
TMPDIR=/tmp
export TMPDIR
BASE="$(mktemp -d)"
trap 'rm -rf "$BASE"' EXIT
STUBDIR="$BASE/stubs"

PASS=0
FAILC=0

reset_env() {
  STUB_PYTHON_LINE=""; STUB_PYTHON_RC=0; STUB_PYTHON_MODRC=0
  STUB_VSEARCH_LINE=""; STUB_VSEARCH_RC=0
  STUB_FASTQC_LINE=""; STUB_FASTQC_RC=0
  STUB_FLASH2_LINE=""; STUB_FLASH2_RC=0
  STUB_FLASH_LINE=""; STUB_FLASH_RC=0
  export STUB_PYTHON_LINE STUB_PYTHON_RC STUB_PYTHON_MODRC \
         STUB_VSEARCH_LINE STUB_VSEARCH_RC \
         STUB_FASTQC_LINE STUB_FASTQC_RC \
         STUB_FLASH2_LINE STUB_FLASH2_RC \
         STUB_FLASH_LINE STUB_FLASH_RC
}

# canonical GREEN banners (real-tool formats)
G_PY="Python 3.11.13"
G_VS="vsearch v2.28.1_Linux_x86_64, 8.3 GB RAM, 16 cores"
G_FQ="FastQC v0.12.1"
G_FL2="FLASH2 v2.2.00"

make_stub() { # make_stub <name> — reads STUB_<UPPER>_LINE/_RC at runtime
  local n="$1" up
  up="$(printf '%s' "$n" | tr 'a-z' 'A-Z')"
  cat >"$STUBDIR/$n" <<EOF
#!/usr/bin/env bash
if [[ "\${1:-}" == "--version" ]]; then
  if [[ -n "\${STUB_${up}_LINE:-}" ]]; then printf '%s\n' "\$STUB_${up}_LINE"; fi
  exit "\${STUB_${up}_RC:-0}"
fi
EOF
  if [ "$n" = "python" ]; then
    printf 'exit "${STUB_PYTHON_MODRC:-0}"\n' >>"$STUBDIR/$n"
  else
    printf 'exit 0\n' >>"$STUBDIR/$n"
  fi
  chmod +x "$STUBDIR/$n"
}

prep() { # prep <tool>...  (tools to create; absent tools are simply not created)
  rm -rf "$STUBDIR"; mkdir -p "$STUBDIR"
  local t
  for t in "$@"; do make_stub "$t"; done
}

run_case() { # run_case <id> <script> <want_rc> <pattern>...
  local id="$1" script="$2" want="$3"; shift 3
  local out rc ok=1
  out="$(PATH="$STUBDIR:$TAIL" bash "$script" 2>&1)"; rc=$?
  [[ "$rc" -eq "$want" ]] || { echo "  [$id] exit $rc != want $want"; ok=0; }
  local p
  for p in "$@"; do
    printf '%s\n' "$out" | grep -F -- "$p" >/dev/null || { echo "  [$id] missing marker: $p"; ok=0; }
  done
  if [[ "$ok" -eq 1 ]]; then
    PASS=$((PASS+1)); echo "PASS $id"
  else
    FAILC=$((FAILC+1)); echo "FAIL $id"
    printf '%s\n' "$out" | sed 's/^/    | /'
  fi
}

echo "== BC02 exact-version-checker tests :: checker=$CHECKER =="

# ---- positive: all pins exact (real vsearch banner carries metadata) --------
reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-P-01 "$CHECKER" 0 \
  "[OK]   python: exact-pin match 3.11.13" \
  "[OK]   vsearch: exact-pin match 2.28.1" \
  "[OK]   fastqc: exact-pin match 0.12.1" \
  "[OK]   flash2: exact-pin match 2.2.00" \
  "Version verification PASSED"

# ---- negative: the four taskbook wrong-acceptance cases ---------------------
reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="Python 3.11.130"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-N-01 "$CHECKER" 1 "parsed '3.11.130' != expected exact '3.11.13'"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="vsearch v2.28.10_Linux_x86_64, 8.3 GB RAM, 16 cores"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-N-02 "$CHECKER" 1 "parsed '2.28.10' != expected exact '2.28.1'"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="FastQC v0.12.10"; STUB_FLASH2_LINE="$G_FL2"
run_case T-N-03 "$CHECKER" 1 "parsed '0.12.10' != expected exact '0.12.1'"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="FLASH2 v2.2.001"
run_case T-N-04 "$CHECKER" 1 "parsed '2.2.001' != expected exact '2.2.00'"

# ---- additional §4.4 coverage -----------------------------------------------
reset_env; prep python fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-A-01 "$CHECKER" 1 "[FAIL] vsearch: not found in PATH"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE=""; STUB_FLASH2_LINE="$G_FL2"
run_case T-A-02 "$CHECKER" 1 "fastqc: no version output (FAIL CLOSED)"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="vsearch version unknown!!"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-A-03 "$CHECKER" 1 "vsearch: could not parse a version token from output (FAIL CLOSED)"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_PYTHON_RC=3; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-A-04 "$CHECKER" 1 "python: 'python --version' exited rc=3"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="Python 3.11.13rc1"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-A-05 "$CHECKER" 1 "could not parse a version token from output (FAIL CLOSED) (raw: Python 3.11.13rc1)"

reset_env; prep python vsearch fastqc flash
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH_LINE="FLASH v1.2.11"
run_case T-A-06 "$CHECKER" 1 \
  "flash2: not found — runtime merger fallback 'flash' detected (raw: FLASH v1.2.11)" \
  "satisfy the reference-environment pin flash2=2.2.00" \
  "verification is NOT passed (no equivalence claim is made)"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="FLASH2 v2.2.00 beta"
run_case T-A-07 "$CHECKER" 1 "could not parse a version token from output (FAIL CLOSED) (raw: FLASH2 v2.2.00 beta)"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_PYTHON_MODRC=1; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-A-08 "$CHECKER" 1 "python modules: import Bio/regex/yaml failed"

# ---- legacy defect reproduction (fixture must WRONGLY ACCEPT) ---------------
reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="Python 3.11.130"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-L-01 "$LEGACY" 0 "[OK]   python: 3.11.130"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="vsearch v2.28.10_Linux_x86_64, 8.3 GB RAM, 16 cores"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="$G_FL2"
run_case T-L-02 "$LEGACY" 0 "[OK]   vsearch: vsearch v2.28.10_Linux_x86_64"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="FastQC v0.12.10"; STUB_FLASH2_LINE="$G_FL2"
run_case T-L-03 "$LEGACY" 0 "[OK]   fastqc: FastQC v0.12.10"

reset_env; prep python vsearch fastqc flash2
STUB_PYTHON_LINE="$G_PY"; STUB_VSEARCH_LINE="$G_VS"; STUB_FASTQC_LINE="$G_FQ"; STUB_FLASH2_LINE="FLASH2 v2.2.001"
run_case T-L-04 "$LEGACY" 0 "[OK]   flash2: FLASH2 v2.2.001"

echo ""
echo "== BC02 TESTS: $PASS PASS / $FAILC FAIL =="
[[ "$FAILC" -eq 0 ]] || exit 1
exit 0
