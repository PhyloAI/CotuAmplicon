#!/usr/bin/env python3
"""validate_identifier.py — shared identifier validation for CotuAmplicon V1.

R1-WP01: this module is the SINGLE SOURCE OF TRUTH for the V1 identifier
policy. It is used by:

  * scripts/divide_amplicons.py  — imported; validates barcode.csv and
    primer.csv BEFORE prepare_output_dir() creates any output.
  * workflow/run_pipeline.sh     — invoked as a CLI pre-flight
    (modes: ``lane``, ``tables``) BEFORE --outdir is created.

Do NOT re-implement these rules in Bash or in any other script; call this
module instead.

V1 identifier policy (conservative, per R1 taskbook WP01 section 1.2):

  allowed characters : A-Z  a-z  0-9  _  -  .
  first character    : must be alphanumeric (A-Z  a-z  0-9)
  length             : 1..100 characters
  forbidden          : whitespace, path separators (/ and backslash),
                       absolute paths, '.' or '..' as the whole identifier,
                       control characters, empty identifiers.

Invalid identifiers are REJECTED with a diagnostic — never silently
sanitized or renamed.
"""
from __future__ import annotations

import csv
import os
import sys
from typing import Dict, List, Tuple

MAX_LEN = 100
ALLOWED_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")


def validate_identifier(value: str) -> List[str]:
    """Return the list of policy violations for one identifier (empty = OK).

    All violations found are reported (not only the first) so the caller can
    print one complete diagnostic per offending row.
    """
    if value == "":
        return ["empty identifier"]
    errors: List[str] = []
    if len(value) > MAX_LEN:
        errors.append(f"identifier longer than {MAX_LEN} characters (got {len(value)})")
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        errors.append("contains control characters")
    if any(c.isspace() for c in value):
        errors.append("contains whitespace")
    if "/" in value or "\\" in value:
        errors.append("contains a path separator")
    bad = sorted({c for c in value if c not in ALLOWED_CHARS})
    if bad:
        errors.append("contains invalid character(s): " + " ".join(repr(c) for c in bad))
    if not (value[0].isascii() and value[0].isalnum()):
        errors.append("first character is not alphanumeric")
    if value in (".", ".."):
        errors.append("'.' / '..' must not be used as an identifier (path traversal)")
    return errors


def _read_table_rows(path: str, required: Tuple[str, ...]):
    """Yield (line_no, row) with 1-based line numbers (header = line 1)."""
    rows: List[Tuple[int, dict]] = []
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None or not set(required).issubset(set(reader.fieldnames)):
            raise ValueError(f"{path} must contain columns: {','.join(required)}")
        for line_no, row in enumerate(reader, start=2):
            rows.append((line_no, row))
    return rows


def validate_tables(barcode_csv: str, primer_csv: str) -> List[str]:
    """Validate every non-empty sample/gene identifier plus composite-name safety.

    Semantics preserved (R1 taskbook WP01 section 1.4):
      * rows with a GENUINELY EMPTY (zero-length) sample (barcode.csv) or gene
        (primer.csv) are skipped by the existing loading policy and are NOT
        rejected here; a whitespace-only field is NOT empty — R1-BC01 rejects
        it (any whitespace is illegal: leading, trailing, internal, tab);
      * duplicate-barcode last-wins and barcode normalization belong to
        read_barcode_csv() and are untouched by this function.
    R1-BC01: sample/gene are validated as RAW values (no pre-strip); the
    loader-side strip() remains a no-op for validated identifiers.
    R1-BC01-BR01 three-state semantics for the sample/gene fields:
      * ``None`` — the row ENDS before this column (missing value, e.g. the
        barcode row ``AAAAAAAA``): malformed input, REJECTED here at
        pre-flight, never treated as empty;
      * ``""`` — genuinely empty field: existing SKIP policy preserved;
      * non-empty string — existing identifier policy applied to the RAW
        value without any normalization.
    Additionally rejects input tables whose <sample>-<gene> combinations
    would write the SAME BARCODE-GENE output file.
    """
    errors: List[str] = []
    samples: Dict[str, int] = {}   # normalized sample -> first row line number
    genes: Dict[str, int] = {}     # normalized gene   -> first row line number

    for line_no, row in _read_table_rows(barcode_csv, ("barcode", "sample")):
        # R1-BC01: validate the RAW field — no pre-strip. A pre-strip silently
        # repaired invalid identifiers (e.g. ' S1' -> 'S1') and turned
        # whitespace-only fields into silent skips, contradicting the policy.
        raw = row.get("sample")
        if raw is None:
            # R1-BC01-BR01: a MISSING value (row ends before this column —
            # e.g. the row `AAAAAAAA` with no trailing comma) is malformed
            # input. Reject at pre-flight; never merge it into the
            # zero-length skip below.
            errors.append(f"{barcode_csv} field 'sample' row {line_no}: "
                          f"{raw!r} — missing field value")
            continue
        if raw == "":
            continue  # genuine (zero-length) empty field: existing skip policy
        sample = raw
        probs = validate_identifier(sample)
        if probs:
            errors.append(f"{barcode_csv} field 'sample' row {line_no}: {sample!r} — " + "; ".join(probs))
        else:
            samples.setdefault(sample, line_no)

    for line_no, row in _read_table_rows(primer_csv, ("gene", "forward", "reverse")):
        raw = row.get("gene")  # R1-BC01: RAW value; see barcode loop above
        if raw is None:
            # R1-BC01-BR01: defensive counterpart of the sample-branch check
            # above. csv.DictReader yields None only for TRAILING missing
            # values, and gene is primer.csv's FIRST column, so a standard
            # CSV cannot currently produce None here; the branch guards the
            # shared semantics for implementation consistency (unit-level
            # coverage only — see tests T26; no real-CSV claim is made).
            errors.append(f"{primer_csv} field 'gene' row {line_no}: "
                          f"{raw!r} — missing field value")
            continue
        if raw == "":
            continue  # genuine (zero-length) empty field: existing skip policy
        gene = raw
        probs = validate_identifier(gene)
        if probs:
            errors.append(f"{primer_csv} field 'gene' row {line_no}: {gene!r} — " + "; ".join(probs))
        else:
            genes.setdefault(gene, line_no)

    # Composite BARCODE-GENE output filename safety: reject combinations that
    # would map different (sample, gene) pairs onto one <sample>-<gene>.fastq.
    seen_composite: Dict[str, Tuple[str, str]] = {}
    for sample in samples:
        for gene in genes:
            composite = f"{sample}-{gene}"
            other = seen_composite.get(composite)
            if other is not None and other != (sample, gene):
                errors.append(
                    f"composite output filename collision: '{composite}.fastq' under "
                    f"BARCODE-GENE/ would be written by BOTH sample '{other[0]}' x gene "
                    f"'{other[1]}' and sample '{sample}' x gene '{gene}'; "
                    f"rename one identifier to make every output filename unique")
            else:
                seen_composite[composite] = (sample, gene)
    return errors


def validate_lane_specs(specs: List[str]) -> List[str]:
    """Validate --lane NAME:R1:R2 specifications (R1 taskbook WP01 section 1.3).

    * exactly three fields per specification;
    * NAME must satisfy the identifier policy;
    * duplicate lane names rejected (case-sensitive comparison);
    * empty R1/R2 paths rejected; read files must exist and be readable.
    """
    errors: List[str] = []
    seen: Dict[str, int] = {}
    for idx, spec in enumerate(specs, start=1):
        parts = spec.split(":")
        if len(parts) != 3:
            errors.append(f"--lane #{idx} '{spec}': malformed specification "
                          f"(expected exactly three fields NAME:R1:R2)")
            continue
        name, r1, r2 = parts
        if not name or not r1 or not r2:
            errors.append(f"--lane #{idx} '{spec}': malformed specification "
                          f"(empty field; expected NAME:R1:R2)")
            continue
        for label, path in (("R1", r1), ("R2", r2)):
            if not (os.path.isfile(path) and os.access(path, os.R_OK)):
                errors.append(f"--lane #{idx} '{spec}': {label} read file not found or unreadable: {path}")
        probs = validate_identifier(name)
        if probs:
            errors.append(f"--lane #{idx} lane name '{name}': " + "; ".join(probs))
        elif name in seen:
            errors.append(f"duplicate lane name '{name}' (lanes #{seen[name]} and #{idx}; "
                          f"names are compared case-sensitively)")
        else:
            seen[name] = idx
    return errors


def main(argv: List[str]) -> int:
    usage = ("usage: validate_identifier.py identifier <value>\n"
             "       validate_identifier.py lane <NAME:R1:R2> [...]\n"
             "       validate_identifier.py tables <barcode.csv> <primer.csv>")
    if not argv or argv[0] in ("-h", "--help"):
        print(usage, file=sys.stderr)
        return 1
    mode, args = argv[0], argv[1:]
    if mode == "identifier" and len(args) == 1:
        errors = [f"identifier '{args[0]}': " + p for p in validate_identifier(args[0])]
    elif mode == "lane" and args:
        errors = validate_lane_specs(args)
    elif mode == "tables" and len(args) == 2:
        errors = validate_tables(args[0], args[1])
    else:
        print(usage, file=sys.stderr)
        return 1
    for e in errors:
        print(f"[IDENTIFIER ERROR] {e}", file=sys.stderr)
    if errors:
        print(f"[IDENTIFIER ERROR] {len(errors)} problem(s); input rejected, "
              f"nothing was created or modified.", file=sys.stderr)
        return 2
    print(f"[OK] identifier validation passed ({mode})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
