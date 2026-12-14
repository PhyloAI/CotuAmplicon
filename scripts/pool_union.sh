#!/usr/bin/env bash
# pool_union.sh — generation-safe multi-lane BARCODE-GENE pooling (B5 R1.1).
#
# Replaces the R1 test-log pattern (pool_union_r1.sh) as the CANONICAL repo
# location for the guide's pooling command. R1 defect fixed here: `mkdir -p
# "$POOL"` followed by direct writes never protected against files left by a
# PREVIOUS pooling generation — a stale <S3>-<G>.fastq in the pool directory
# is consumed by downstream consensus_pick.py glob("*.fastq") and leaks an
# obsolete sample downstream.
#
# Generation safety (quarantine-before-activation, mirrors the A1-R1.1 policy):
#   1. build in a UNIQUE staging directory (pool-staging-<run-id>);
#   2. pool the UNION of lane basenames in fixed lane order;
#   3. verify per file: staged bytes == sum of recorded source-lane bytes,
#      FASTQ line count % 4, total file count == union size, no foreign file;
#   4. record contributing lanes and per-lane byte sizes in a pooling manifest
#      (pooling_manifest.tsv + pooling_manifest.json inside the pool);
#   5. activate ONLY after full verification: a pre-existing pool generation is
#      MOVED (never deleted) into .pool-quarantine/ first, then staging is
#      moved into place atomically (same volume);
#   6. quarantined generations are retained indefinitely — cleanup is a
#      separate, explicit, user-performed action; this script NEVER deletes
#      pool content and never cleans quarantined history.
# Outputs NEVER silently mix generations: `ls` of the activated pool equals the
# current union (plus the two manifest files); every other generation lives
# only under .pool-quarantine/.
#
# Usage: bash pool_union.sh <lanes_parent_dir> "<lane1 lane2 ...>" <pool_out_dir>
# Lane names must not contain spaces (word-splitting by design, as in R1).
set -euo pipefail
[ "$#" -eq 3 ] || { echo "[ERROR] usage: bash pool_union.sh <lanes_parent_dir> \"<lane1 lane2 ...>\" <pool_out_dir>" >&2; exit 2; }
LANES_PARENT="$1"; LANES="$2"; POOL="$3"

RUN_ID="$(date -u +%Y%m%dT%H%M%SZ)-$$-${RANDOM}"
PARENT_DIR="$(dirname "$POOL")"; POOL_NAME="$(basename "$POOL")"
STAGING="$POOL.pool-staging-$RUN_ID"
QUAR_ROOT="$PARENT_DIR/.pool-quarantine"
STAGE_NAMES="$STAGING/.union-names.$$"

[ -d "$PARENT_DIR" ] || { echo "[ERROR] pool parent directory does not exist: $PARENT_DIR" >&2; exit 1; }
if [ -e "$STAGING" ]; then echo "[ERROR] staging path already exists: $STAGING" >&2; exit 1; fi
mkdir -p "$STAGING"
fail_exit() { # staging is script-created scratch containing no user data, but keep it for inspection
  echo "[ERROR] pooling aborted; staging kept for inspection: $STAGING" >&2
  exit 1
}

# --- 1. enumerate current union --------------------------------------------
for L in $LANES; do
  d="$LANES_PARENT/$L/divided/BARCODE-GENE"
  if [ -d "$d" ]; then
    find "$d" -maxdepth 1 -type f -name '*.fastq' -printf '%f\n'
  else
    echo "[WARN] lane divide output directory absent, lane skipped: $d" >&2
  fi
done | sort -u > "$STAGE_NAMES"
n_expected=$(wc -l < "$STAGE_NAMES")

# --- 2. pool into staging, recording sources ---------------------------------
MANI_TSV="$STAGING/pooling_manifest.tsv"
printf 'file\ttotal_bytes\tn_lanes\tper_lane_bytes\n' > "$MANI_TSV"
while IFS= read -r b; do
  out="$STAGING/$b"; : > "$out"
  per=""; bytes_all=0; nlane=0
  for L in $LANES; do
    f="$LANES_PARENT/$L/divided/BARCODE-GENE/$b"
    if [ -f "$f" ]; then
      s=$(stat -c%s "$f")
      cat "$f" >> "$out"
      bytes_all=$((bytes_all + s)); nlane=$((nlane + 1))
      per="${per:+$per,}$L:$s"
    fi
  done
  printf '%s\t%s\t%s\t%s\n' "$b" "$bytes_all" "$nlane" "$per" >> "$MANI_TSV"
done < "$STAGE_NAMES"

# --- 3. verification gate (counts + content + foreign files) -----------------
fail=0
while IFS=$'\t' read -r b bytes nlanes per; do
  actual=$(stat -c%s "$STAGING/$b")
  if [ "$actual" -ne "$bytes" ]; then
    echo "[FAIL] $b: staged $actual bytes != sum of source lanes $bytes" >&2; fail=1
  fi
  if [ "$actual" -gt 0 ]; then
    lines=$(wc -l < "$STAGING/$b")
    if [ $((lines % 4)) -ne 0 ]; then
      echo "[FAIL] $b: staged line count $lines is not a multiple of 4" >&2; fail=1
    fi
  fi
done < <(tail -n +2 "$MANI_TSV")
n_actual=$(find "$STAGING" -maxdepth 1 -type f -name '*.fastq' | wc -l)
if [ "$n_actual" -ne "$n_expected" ]; then
  echo "[FAIL] pooled file count $n_actual != union size $n_expected" >&2; fail=1
fi
# foreign-file sweep: every regular file in staging must be a union member or
# one of the two manifests (catches any accidental wrong-path write)
while IFS= read -r q; do
  qn="$(basename "$q")"
  case "$qn" in
    pooling_manifest.tsv|pooling_manifest.json|.union-names.*) continue ;;
  esac
  if ! grep -qxF "$qn" "$STAGE_NAMES"; then
    echo "[FAIL] unexpected file in staging: $qn" >&2; fail=1
  fi
done < <(find "$STAGING" -maxdepth 1 -type f)
if [ "$fail" -ne 0 ]; then fail_exit; fi

# --- 4. pooling manifest (json twin for machine use) --------------------------
{
  printf '{\n'
  printf '  "pooling_manifest_version": 1,\n'
  printf '  "run_id": "%s",\n' "$RUN_ID"
  printf '  "created_utc": "%s",\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf '  "policy": "B5 R1.1 quarantine-before-activation (phase2-wave1-r1.1)",\n'
  printf '  "lanes_parent": "%s",\n' "$LANES_PARENT"
  printf '  "lanes": ['; first=1
  for L in $LANES; do
    [ $first -eq 1 ] || printf ','
    first=0; printf '"%s"' "$L"
  done
  printf '],\n'
  printf '  "pooled_files": %s,\n' "$n_expected"
  printf '  "detail": "pooling_manifest.tsv: per-file total bytes, contributing lanes, per-lane byte sizes"\n'
  printf '}\n'
} > "$STAGING/pooling_manifest.json"
mv "$STAGE_NAMES" "$STAGING/pool_union_names.txt"

# --- 5. activation: quarantine previous generation (MOVE, never delete) ------
if [ -d "$POOL" ] && [ -n "$(ls -A "$POOL" 2>/dev/null)" ]; then
  mkdir -p "$QUAR_ROOT"
  PREV="$QUAR_ROOT/$POOL_NAME.pool-previous-$RUN_ID"
  if [ -e "$PREV" ]; then echo "[ERROR] quarantine path collision: $PREV (nothing activated)" >&2; exit 1; fi
  mv "$POOL" "$PREV"
  echo "[INFO] previous pool generation MOVED (not deleted) to $PREV" >&2
  echo "[INFO] quarantined generations are retained indefinitely; cleanup is a separate explicit user action" >&2
elif [ -d "$POOL" ]; then
  mkdir -p "$QUAR_ROOT"
  mv "$POOL" "$QUAR_ROOT/$POOL_NAME.pool-empty-$RUN_ID"   # keep even the empty dir: zero assumptions
  echo "[INFO] empty previous pool directory preserved under $QUAR_ROOT" >&2
elif [ -e "$POOL" ]; then
  echo "[ERROR] pool path exists and is not a directory: $POOL (nothing activated)" >&2; exit 1
fi
mv "$STAGING" "$POOL"
echo "[INFO] activated pooling run $RUN_ID: $n_expected pooled files in $POOL (see pooling_manifest.tsv / .json)" >&2
