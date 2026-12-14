#!/usr/bin/env python3
"""CotuAmplicon demo verifier — check a demo pipeline run against shipped expectations.

Self-contained (Python standard library only). Exact comparison for the
deterministic divide-stage tables; structural checks for the tool-run-dependent
later stages (see demo/README.md "Expected results" for what is exact vs
structural).

Usage (from the repository root, after running the demo pipeline):

    python demo/verify_demo.py --results demo_results

Exit codes: 0 = every check passed · 1 = at least one check failed · 2 = usage.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parent

EXACT_TABLES = [
    ("divided/divide_summary.tsv", "expected/divide_summary_expected.tsv", "divide funnel"),
    ("divided/barcode_info.tsv", "expected/barcode_info_expected.tsv", "per-sample reads"),
    ("divided/primer_info.tsv", "expected/primer_info_expected.tsv", "per-gene reads"),
]

EXPECTED_TOP = ["S1-g1.top.fasta", "S2-g1.top.fasta", "S3-g1.top.fasta"]


def read_rows(path: Path):
    with path.open(newline="", encoding="utf-8") as fh:
        return [row for row in csv.reader(fh, delimiter="\t") if row]


def main() -> int:
    ap = argparse.ArgumentParser(description="verify a CotuAmplicon demo run")
    ap.add_argument("--results", required=True, help="pipeline --outdir of the demo run")
    args = ap.parse_args()
    results = Path(args.results)
    if not results.is_dir():
        print(f"[FAIL] results directory not found: {results}")
        return 2

    fails = 0

    def check(ok: bool, label: str, detail: str = "") -> None:
        nonlocal fails
        print(f"[{'OK' if ok else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))
        if not ok:
            fails += 1

    # 1) completion marker
    check((results / "run_record" / "RUN_COMPLETED").is_file(),
          "run completed (run_record/RUN_COMPLETED present)")

    # 2) exact deterministic divide tables (byte-equal after line-normalization)
    for actual_rel, expected_rel, label in EXACT_TABLES:
        actual, expected = results / actual_rel, DEMO_DIR / expected_rel
        if not actual.is_file():
            check(False, f"{label}: {actual_rel}", "file missing")
            continue
        a = read_rows(actual)
        e = read_rows(expected)
        if a == e:
            check(True, f"{label}: exact match ({len(a) - 1} rows)")
        else:
            diff = [f"actual {x!r} vs expected {y!r}"
                    for x, y in zip(a, e) if x != y]
            check(False, f"{label}: differs", "; ".join(diff) or "row count differs")

    # 3) structural checks for tool-dependent stages (documented in demo/README.md)
    cons = results / "consensus"
    for name in EXPECTED_TOP:
        f = cons / name
        n = 0
        if f.is_file():
            n = sum(1 for line in f.open(encoding="utf-8") if line.startswith(">"))
        check(f.is_file() and n >= 1, f"consensus present: consensus/{name}",
              "" if f.is_file() else "file missing" if not f.is_file() else "no records")

    flags_file = results / "reports" / "curation_flags.tsv"
    if flags_file.is_file():
        rows = read_rows(flags_file)
        data = rows[1:] if rows and rows[0] and rows[0][0] == "file" else rows
        bad = [r for r in data if not r or r[-1] != "pass"]
        check(len(data) == 3 and not bad,
              "curation flags: 3 records, all 'pass'",
              f"got {len(data)} rows" + (f", non-pass: {bad}" if bad else ""))
    else:
        check(False, "curation flags: reports/curation_flags.tsv", "file missing")

    print()
    if fails:
        print(f"[ERROR] demo verification FAILED ({fails} check(s) failed) — "
              "inputs, environment, or code changed against the shipped expectations.")
        return 1
    print("[INFO] demo verification PASSED — software behavior matches the shipped "
          "expectations (synthetic demonstration; validates wiring/behavior only, "
          "never biological correctness).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
