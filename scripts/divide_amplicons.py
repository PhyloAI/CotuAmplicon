#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple

import regex as re
from Bio import SeqIO
from Bio.SeqRecord import SeqRecord

# R1-WP01: shared identifier-validation module (single source of truth, same
# directory). workflow/run_pipeline.sh uses the SAME module via its CLI.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_identifier as vid  # noqa: E402


# ---------------------------------------------------------------------------
# Configuration layer (A2) — precedence: CLI > config file (YAML `divide:`) > code default.
# YAML key <-> CLI flag <-> code default. CLI flag names are unchanged for
# backward compatibility; the config names come from config/config.example.yaml.
CONFIG_KEYS = {
    "adapter": dict(flag="--adapter/-a", default=14, kind="int"),
    "barcode_mode": dict(flag="--mode/-m", default="5*2", kind="str"),
    "strict_barcode": dict(flag="--strict/-s", default=False, kind="bool"),
    "barcode_required": dict(flag="--barcode-required", default=False, kind="bool"),
    "max_primer_mismatch": dict(flag="--max-mismatch", default=4, kind="int"),
    "search_window_extra": dict(flag="--search-window-extra", default=8, kind="int"),
}

# Entries that divide_amplicons.py itself creates inside --output (A1 guard:
# --force may only ever remove this exact, closed set; anything else aborts).
# NOTE (A1-R1 wording correction): this set is a CLOSED TOP-LEVEL ALLOWLIST
# (Wave-1), NOT a verified ownership manifest — it never inspected directory
# CONTENTS, so a foreign file NESTED inside e.g. BARCODE/ passed the check and
# was recursively deleted. Superseded in phase2-wave1-r1 by the ownership
# manifest below: deletion now requires a valid manifest plus full-tree
# verification; this set is retained only for messaging.
KNOWN_DIVIDE_OUTPUTS = {
    "BARCODE", "GENE", "BARCODE-GENE", "BARCODE-MISSING-GENE", "wrong", "logs",
    "divide_summary.tsv", "barcode_info.tsv", "barcode_sequence_info.tsv", "primer_info.tsv",
}

# ---------------------------------------------------------------------------
# A1-R1 ownership manifest (WP01): --force replacement is authorized ONLY by a
# valid manifest written after a fully successful divide run, plus a complete
# preflight verification of the whole output tree. Since A1-R1.1 the policy is
# stronger still: NO recursive deletion of ANY tree is ever performed — the
# verified previous generation is quarantined by MOVING it (see below).
OWNERSHIP_MANIFEST_NAME = "divide_ownership_manifest.json"
OWNERSHIP_MANIFEST_VERSION = 1
REQUIRED_OUTPUT_DIRS = ["BARCODE", "GENE", "BARCODE-GENE", "BARCODE-MISSING-GENE", "wrong", "logs"]
REQUIRED_OUTPUT_FILES = ["divide_summary.tsv", "barcode_info.tsv",
                         "barcode_sequence_info.tsv", "primer_info.tsv"]
POLICY_LABEL = "B+ R1.1 quarantine-before-cleanup policy (phase2-wave1-r1.1)"
QUARANTINE_ROOT_NAME = ".divide-quarantine"

# ---------------------------------------------------------------------------
# A1-R1.1 (WP01) final-deletion-safety revision, layered on the R1 manifest:
#  * TOCTOU gate — the whole tree is RE-VERIFIED against the manifest at swap
#    time (finalize_replacement), i.e. after the prepare_output_dir preflight.
#    Files created by an external process between the two verifications cause
#    a zero-change refusal instead of being displaced or deleted.
#  * Quarantine-before-cleanup — the re-verified previous generation is MOVED
#    to "<parent>/.divide-quarantine/<name>.divide-previous-<run>" and kept
#    there indefinitely. This tool performs NO recursive deletion of any
#    output tree. Quarantine cleanup is a separate, explicit, user-performed
#    operation; --force never removes quarantined history.
#  * Positioning — the manifest is a CONSISTENCY VERIFICATION tool (detects
#    drift, foreign or modified content), NOT anti-adversary authentication.
#    An attacker able to write into the tree between verification and the
#    rename is out of scope of application-level checks; OS-level permissions
#    are the boundary (documented in the ownership-manifest specification).


class ConfigError(Exception):
    """Invalid --config content/usage. Fatal, with the offending key named."""


def _coerce_int(key: str, value):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ConfigError(f"divide.{key}: expected an integer, got {value!r}")
    try:
        return int(str(value))
    except ValueError:
        raise ConfigError(f"divide.{key}: expected an integer, got {value!r}")


def _coerce_bool(key: str, value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str) and value.strip().lower() in {"true", "false", "yes", "no", "1", "0"}:
        return value.strip().lower() in {"true", "yes", "1"}
    raise ConfigError(f"divide.{key}: expected true/false, got {value!r}")


def _coerce_mode(key: str, value):
    text = str(value).strip()
    if re.fullmatch(r"[0-9]+\*[0-9]+", text):
        return text
    raise ConfigError(f"divide.{key}: expected a string like \"5*2\", got {value!r}")


def load_config(path: str) -> dict:
    """Load the optional YAML config file and return its `divide:` mapping."""
    try:
        import yaml  # lazy import: only required when --config is actually used
    except ImportError:
        raise ConfigError("--config requires PyYAML (conda env provides pyyaml>=6.0)")
    try:
        with open(path) as fh:
            cfg = yaml.safe_load(fh) or {}
    except FileNotFoundError:
        raise ConfigError(f"--config file not found: {path}")
    except OSError as exc:
        raise ConfigError(f"--config file not readable: {path} ({exc})")
    except yaml.YAMLError as exc:
        raise ConfigError(f"--config file is not valid YAML: {path} ({exc})")
    if not isinstance(cfg, dict):
        raise ConfigError(f"--config file must contain a YAML mapping at top level: {path}")
    section = cfg.get("divide", {})
    if section is None:
        section = {}
    if not isinstance(section, dict):
        raise ConfigError("divide: section in config must be a mapping of key/value pairs")
    unknown = sorted(set(section) - set(CONFIG_KEYS))
    for key in unknown:
        print(f"[WARN] divide: unknown key '{key}' in config ignored "
              f"(valid: {', '.join(sorted(CONFIG_KEYS))})", file=sys.stderr)
    return {k: v for k, v in section.items() if k in CONFIG_KEYS}


def resolve_settings(args: argparse.Namespace) -> dict:
    """Merge CLI > config > code defaults for every configurable divide setting."""
    file_values = load_config(args.config) if args.config else {}
    cli_values = {
        "adapter": args.adapter,
        "barcode_mode": args.mode,
        "strict_barcode": args.strict,
        "barcode_required": args.barcode_required,
        "max_primer_mismatch": args.max_mismatch,
        "search_window_extra": args.search_window_extra,
    }
    resolved = {}
    for key, spec in CONFIG_KEYS.items():
        if cli_values[key] is not None:
            value, origin = cli_values[key], "cli"
        elif key in file_values:
            value, origin = file_values[key], "config"
        else:
            value, origin = spec["default"], "code"
        if spec["kind"] == "int":
            value = _coerce_int(key, value)
        elif spec["kind"] == "bool":
            value = _coerce_bool(key, value)
        else:
            value = _coerce_mode(key, value)
        resolved[key] = value
        resolved[f"origin_{key}"] = origin
    return resolved


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Demultiplex tagged amplicon reads by barcode and primer with linker-aware logic.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("input", nargs="+", help="One merged FASTQ file, or two paired-end FASTQ files (R1 R2).")
    parser.add_argument("-b", "--barcode-file", required=True, help="CSV file with columns: barcode,sample")
    parser.add_argument("-p", "--primer-file", required=True, help="CSV file with columns: gene,forward,reverse")
    parser.add_argument("-o", "--output", required=True, help="Output directory")
    parser.add_argument("--config", default=None, help="Optional YAML config file (section: divide). Precedence: CLI > config > code default")
    parser.add_argument("--force", action="store_true", help="Explicitly replace a previous divide output tree inside an existing --output directory. Replacement requires a valid ownership manifest plus a complete-tree verification BOTH at preflight and again at swap time (TOCTOU gate). The verified previous output is MOVED to a quarantine directory (.divide-quarantine/) and NEVER deleted by this tool; quarantined history is retained indefinitely and is never cleaned by --force. Any foreign, modified or unverifiable content causes refusal with zero changes.")
    parser.add_argument("-a", "--adapter", type=int, default=None, help="Length of linker/adapter sequence between barcode and primer [code default: 14]")
    parser.add_argument("-m", "--mode", default=None, help="Barcode mode, e.g. 5*2 or 10*1 [code default: 5*2]")
    parser.add_argument("--max-mismatch", type=int, default=None, help="Maximum allowed mismatches in primer detection [code default: 4]")
    parser.add_argument("-s", "--strict", action="store_const", const=True, default=None, help="Require consistency between 5' and 3' barcode signals [code default: false]")
    parser.add_argument("--flash-tool", default=None, help="Optional path/name for FLASH executable (flash2 or flash)")
    parser.add_argument("--barcode-required", action="store_const", const=True, default=None, help="If set, reads lacking a barcode are treated as failures [code default: false]")
    parser.add_argument("--search-window-extra", type=int, default=None, help="Extra length around the expected primer start [code default: 8]")
    return parser.parse_args()


def open_text_auto(path: str):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path, "r")


def _create_subdirs(path: Path) -> None:
    for sub in ["BARCODE", "GENE", "BARCODE-GENE", "BARCODE-MISSING-GENE", "wrong", "logs"]:
        (path / sub).mkdir(parents=True, exist_ok=True)


def prepare_output_dir(path: Path, force: bool = False) -> None:
    """A1 output-directory policy — candidate B+, R1 hardened implementation.

    - directory absent          -> create (unchanged behavior); returns None
    - directory exists, empty   -> adopt it (fixes orchestrator re-runs: run_pipeline.sh
                                   pre-creates <outdir>/divided before invoking this step);
                                   returns None
    - directory exists, not empty:
        without --force         -> fatal, actionable message; NOTHING is touched
        with    --force         -> A1-R1 ownership-manifest replacement (staged):
                                   the previous tree is verified in a complete
                                   preflight against its
                                   divide_ownership_manifest.json (every entry hashed,
                                   no symlink followed, no traversal/absolute
                                   path accepted, no unlisted nested file or
                                   unexpected nested directory tolerated); the
                                   new outputs are BUILT IN A STAGING directory
                                   (returned to the caller) and the previous
                                   output at `path` is preserved until the new
                                   run fully succeeds. finalize_replacement()
                                   then RE-VERIFIES the whole tree at swap
                                   time (A1-R1.1 TOCTOU gate) and MOVES it —
                                   never deletes it — into a quarantine
                                   directory (.divide-quarantine/). Any
                                   verification issue at preflight OR at swap
                                   time -> fatal refusal with ZERO changes.
                                   Trees from before the manifest existed
                                   (legacy Wave-1 or earlier outputs) are
                                   never assumed to be divide output.
    """
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        _create_subdirs(path)
        return

    if not path.is_dir():
        raise SystemExit(
            f"[ERROR] Output path exists and is not a directory: {path}\n"
            "        Choose a different --output directory."
        )

    entries = sorted(p.name for p in path.iterdir())
    if not entries:
        _create_subdirs(path)
        return

    if not force:
        shown = ", ".join(entries[:10]) + (", ..." if len(entries) > 10 else "")
        raise SystemExit(
            f"[ERROR] Output directory already exists and is not empty: {path}\n"
            f"        Contents ({len(entries)} entries): {shown}\n"
            "        Options:\n"
            "          - run again with --output <new-directory>, or\n"
            "          - run again with --force to replace the PREVIOUS DIVIDE OUTPUT only\n"
            "            (replacement requires a valid " + OWNERSHIP_MANIFEST_NAME + " and a\n"
            "            verified complete output tree; anything else is refused untouched).\n"
            "        No files were modified."
        )

    # --- A1-R1 ownership-manifest replacement path (staged) --------------
    # Deletion authorization = valid manifest + verified whole tree.
    # Returns a staging directory; the previous output stays untouched at
    # `path` until finalize_replacement() runs after a fully successful run.
    issues, manifest = verify_ownership(path)
    if issues:
        shown = "\n".join(f"          - {msg}" for msg in issues[:10])
        more = f"\n          - … and {len(issues) - 10} further issue(s)" if len(issues) > 10 else ""
        raise SystemExit(
            f"[ERROR] --force refused: previous-output ownership could not be verified for {path}\n"
            f"        Verification issues:\n{shown}{more}\n"
            f"        --force replaces ONLY a previous divide run whose "
            f"{OWNERSHIP_MANIFEST_NAME} validates against the complete output tree.\n"
            "        Outputs produced before this manifest existed (legacy) are never\n"
            "        assumed to be divide output: move the directory aside yourself,\n"
            "        or use a fresh --output directory.\n"
            "        No files were modified."
        )
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    staging = path.with_name(path.name + f".divide-staging-{run_id}")
    aside = path.with_name(path.name + f".divide-previous-{run_id}")
    if staging.exists() or aside.exists():
        raise SystemExit(
            f"[ERROR] --force refused: staging/aside path for this replacement already exists:\n"
            f"          {staging if staging.exists() else aside}\n"
            "        A previous interrupted replacement may need manual attention\n"
            "        (inspect it, then move or remove it yourself).\n"
            "        No files were modified."
        )
    staging.mkdir(parents=True)
    _create_subdirs(staging)
    print(f"[INFO] --force: ownership verified via {OWNERSHIP_MANIFEST_NAME}; "
          f"building replacement in staging {staging.name} "
          f"(previous output at {path} stays untouched until the new run completes)", file=sys.stderr)
    return staging


def finalize_replacement(path: Path, staging: Path) -> None:
    """Swap staging -> final after a fully successful run (A1-R1.1:
    quarantine-before-cleanup — the previous generation is NEVER deleted).

    R1.1 changes (WP01):
    * TOCTOU gate: the tree originally at `path` is RE-VERIFIED in full
      against its manifest AFTER being moved aside. Files created by an
      external process between the prepare_output_dir() preflight and this
      finalization step are detected here; the swap is then refused and the
      tree is restored at its original location with ZERO deletions.
    * The re-verified previous output is MOVED (not deleted) to a unique
      quarantine directory "<parent>/.divide-quarantine/<name>.divide-previous-<run>"
      and kept there indefinitely. This tool never deletes quarantined
      content; cleanup is a separate, explicit, user-performed operation,
      and --force never cleans quarantined history.

    Filesystem semantics are honestly bounded: each os.rename() below is
    atomic on the same volume (POSIX rename / Windows MoveFile on the same
    drive), but the swap has a tiny window in which `path` does not exist.
    A failure after the re-verification restores the previous output at
    `path`. Universal atomicity across all filesystems is NOT claimed.
    """
    run_tag = staging.name.split(".divide-staging-")[-1]
    aside = path.with_name(path.name + f".divide-previous-{run_tag}")
    if aside.exists():
        raise SystemExit(
            f"[ERROR] replacement aborted before any change: {aside} already exists.\n"
            "        No files were modified."
        )
    os.rename(path, aside)

    # --- A1-R1.1 TOCTOU gate: authoritative full re-verification at swap time.
    # Anything that appeared (or changed) after the preflight refusal-check
    # invalidates the replacement; nothing is lost, nothing is displaced.
    issues, _manifest = verify_ownership(aside)
    if issues:
        try:
            os.rename(aside, path)  # restore exactly what was found (intruders included)
        except OSError as exc:
            raise SystemExit(
                f"[ERROR] CRITICAL: tree changed after preflight AND restore failed: {exc}\n"
                f"        The previous output is at {aside}. NOTHING was deleted.\n"
                f"        Staging output at {staging}. Inspect and resolve manually."
            )
        shown = "\n".join(f"          - {msg}" for msg in issues[:10])
        more = f"\n          - … and {len(issues) - 10} further issue(s)" if len(issues) > 10 else ""
        raise SystemExit(
            f"[ERROR] --force replacement refused at finalization: the output tree changed\n"
            f"        after the preflight verification (TOCTOU detected):\n{shown}{more}\n"
            f"        The tree has been restored UNTOUCHED at {path}; staging output remains\n"
            f"        at {staging} for inspection.\n"
            "        Nothing was moved to quarantine and nothing was deleted."
        )

    # --- A1-R1.1 quarantine-before-cleanup: retire the re-verified previous
    # generation by MOVING it — never deleting it — to a unique quarantine dir.
    quarantine_root = path.parent / QUARANTINE_ROOT_NAME
    quarantine_dir = quarantine_root / (path.name + f".divide-previous-{run_tag}")
    quarantine_note = None
    try:
        quarantine_root.mkdir(parents=True, exist_ok=True)
        if quarantine_dir.exists():  # uuid run_tag collision guard; never overwrite
            quarantine_dir = quarantine_root / (path.name + f".divide-previous-{run_tag}-dup{uuid.uuid4().hex[:4]}")
        os.rename(aside, quarantine_dir)
    except OSError as exc:
        quarantine_note = (
            f"[WARN] automatic quarantine move failed ({exc}); the re-verified previous\n"
            f"        output is left in place at {aside}. NOTHING was deleted — move it\n"
            f"        yourself before the next replacement.")
    try:
        os.rename(staging, path)
    except OSError as exc:
        restore_src = aside if quarantine_note is not None else quarantine_dir
        try:
            os.rename(restore_src, path)
        except OSError as exc2:
            raise SystemExit(
                f"[ERROR] CRITICAL: replacement failed ({exc}) and restore failed ({exc2}).\n"
                f"        Previous output is at {restore_src}; staging at {staging}.\n"
                "        NOTHING was deleted. Resolve manually.")
        raise SystemExit(
            f"[ERROR] replacement failed ({exc}); the previous output has been restored to\n"
            f"        {path}. Staging output remains at {staging} for inspection.\n"
            "        No files were deleted.")
    if quarantine_note:
        print(quarantine_note, file=sys.stderr)
    retired = aside if quarantine_note is not None else quarantine_dir
    print(f"[INFO] --force: previous divide output was re-verified at swap time and MOVED "
          f"(not deleted) to {retired}\n"
          "        Quarantined output is retained indefinitely; cleanup is a separate,\n"
          "        explicit user action. --force never cleans quarantined history.",
          file=sys.stderr)


# ---------------------------------------------------------------------------
# Ownership manifest helpers (A1-R1)

def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _relkey_ok(rel: str) -> bool:
    """Manifest/tree keys are stored POSIX-style; absolute paths, drives,
    leading separators, and traversal are rejected (safety rules 3-4)."""
    if not rel or rel.startswith("/") or "\\" in rel or ":" in rel:
        return False
    parts = PurePosixPath(rel).parts
    return bool(parts) and ".." not in parts and parts[0] not in ("", ".")


def _walk_tree(root: Path) -> List[Tuple[str, str, bool]]:
    """Enumerate the tree WITHOUT following symlinks (safety rules 1-2).
    Returns sorted (relkey, kind, is_symlink) for every entry incl. dirs."""
    found: List[Tuple[str, str, bool]] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(dirpath)
        for name in dirnames + filenames:
            full = base / name
            rel = full.relative_to(root).as_posix()
            is_link = full.is_symlink()
            found.append((rel, "dir" if (full.is_dir() and not is_link) else
                          ("symlink" if is_link else "file"), is_link))
    found.sort()
    return found


def verify_ownership(path: Path) -> Tuple[List[str], Optional[dict]]:
    """Complete preflight before anything is deleted (safety rules 1-11).
    Returns (issues, manifest). Non-empty issues => caller must refuse with
    zero changes."""
    issues: List[str] = []
    if path.is_symlink():
        issues.append(f"output directory itself is a symlink: {path}")
    mpath = path / OWNERSHIP_MANIFEST_NAME
    if not mpath.is_file() or mpath.is_symlink():
        if mpath.is_symlink():
            issues.append(f"{OWNERSHIP_MANIFEST_NAME} is a symlink (never followed)")
        else:
            issues.append(f"{OWNERSHIP_MANIFEST_NAME} missing — ownership of this tree cannot be "
                          "established (pre-manifest/legacy outputs are never assumed to be divide output)")
        return issues, None
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("manifest root is not an object")
    except (ValueError, OSError) as exc:
        return [f"{OWNERSHIP_MANIFEST_NAME} is unreadable or malformed: {exc}"], None
    if manifest.get("manifest_version") != OWNERSHIP_MANIFEST_VERSION:
        return [f"unsupported manifest_version: {manifest.get('manifest_version')!r} "
                f"(this tool supports {OWNERSHIP_MANIFEST_VERSION})"], None
    entries = manifest.get("entries")
    if not isinstance(entries, dict) or not entries:
        return [f"{OWNERSHIP_MANIFEST_NAME} contains no entries"], None

    for key in entries:
        if not _relkey_ok(str(key)):
            issues.append(f"illegal path in manifest: {key!r}")
    declared = {str(k) for k in entries if _relkey_ok(str(k))}
    for d in REQUIRED_OUTPUT_DIRS:
        if entries.get(d, {}).get("kind") != "dir":
            issues.append(f"required output directory missing from manifest: {d}")
    for f in REQUIRED_OUTPUT_FILES:
        if entries.get(f, {}).get("kind") != "file":
            issues.append(f"required output file missing from manifest: {f}")

    actual = _walk_tree(path)
    actual_keys = {rel for rel, _kind, _l in actual}
    for rel, kind, is_link in actual:
        if is_link:
            issues.append(f"symlink present in output tree (refused, never followed): {rel}")
            continue
        if rel == OWNERSHIP_MANIFEST_NAME:
            continue
        if rel not in declared:
            issues.append(f"entry not listed in manifest (foreign): {rel}")
            continue
        ent = entries[rel]
        want = ent.get("kind")
        if want != kind:
            issues.append(f"kind mismatch: {rel} (manifest says {want}, filesystem says {kind})")
            continue
        if kind == "file":
            full = path / Path(*PurePosixPath(rel).parts)
            try:
                size = full.stat().st_size
            except OSError as exc:
                issues.append(f"cannot stat {rel}: {exc}")
                continue
            if size != ent.get("size"):
                issues.append(f"modified generated file (size differs): {rel} "
                              f"(manifest {ent.get('size')}, actual {size})")
            elif _sha256_file(full) != ent.get("sha256"):
                issues.append(f"modified generated file (sha256 differs): {rel}")
    for rel in sorted(declared - actual_keys):
        if rel == OWNERSHIP_MANIFEST_NAME:
            continue
        issues.append(f"manifest-declared entry missing from the tree: {rel}")
    return issues, None if issues else manifest


def write_ownership_manifest(path: Path) -> None:
    """Write the ownership manifest AFTER a fully successful run (all
    outputs are final). The manifest describes every file and directory in
    the tree (itself excluded); it is never written for interrupted runs."""
    entries: Dict[str, dict] = {}
    for rel, kind, _l in _walk_tree(path):
        if rel == OWNERSHIP_MANIFEST_NAME:
            continue
        if kind == "dir":
            entries[rel] = {"kind": "dir"}
        else:
            full = path / Path(*PurePosixPath(rel).parts)
            entries[rel] = {"kind": "file", "size": full.stat().st_size,
                            "sha256": _sha256_file(full)}
    try:
        tool_sha = _sha256_file(Path(__file__).resolve())
    except OSError:
        tool_sha = "unavailable"
    manifest = {
        "manifest_version": OWNERSHIP_MANIFEST_VERSION,
        "tool": {"script": Path(__file__).name, "policy": POLICY_LABEL,
                 "tool_source_sha256": tool_sha},
        "run": {"created_utc": datetime.now(timezone.utc).isoformat(),
                "argv": sys.argv, "cwd": os.getcwd(),
                "hostname": platform.node(), "platform": platform.platform()},
        "entries": entries,
    }
    (path / OWNERSHIP_MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"[INFO] ownership manifest written: {path / OWNERSHIP_MANIFEST_NAME}", file=sys.stderr)


def parse_mode(mode: str) -> Tuple[int, int]:
    barcode_len, repeat = mode.split("*")
    return int(barcode_len), int(repeat)


def read_barcode_csv(path: str) -> Dict[str, str]:
    """Load barcode->sample map. Normalization: strip + upper (duplicates are
    therefore case/whitespace insensitive). Duplicate policy (A8, Wave 1):

    - assignment semantics UNCHANGED: last valid row wins (existing behavior,
      frozen by the A8 runtime probe, see A8_Duplicate_Barcode report).
    - added here: NON-DESTRUCTIVE visibility — every duplicate mapping after
      the first one produces a [WARN] on stderr naming rows, samples and the
      effective winner. Conflicting duplicates (same barcode, different
      sample) get the strong wording because they silently reassign reads.
      Whether conflicting duplicates should instead be a hard error is a PI
      policy decision (OPEN-ISSUES A8-P1); nothing here changes outputs.
    """
    barcode_map: Dict[str, str] = {}
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"barcode", "sample"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"{path} must contain columns: barcode,sample")
        seen: Dict[str, tuple] = {}  # barcode -> (first_row_number, first_sample)
        for row_no, row in enumerate(reader, start=2):  # header occupies line 1
            barcode = row["barcode"].strip().upper()
            sample = row["sample"].strip()
            if barcode and sample:
                if barcode in seen:
                    prev_row, prev_sample = seen[barcode]
                    if prev_sample == sample:
                        print(f"[WARN] barcode.csv: duplicate mapping {barcode} -> {sample} "
                              f"(rows {prev_row} and {row_no}) — identical, deduplicated; "
                              f"assignment unchanged.", file=sys.stderr)
                    else:
                        print(f"[WARN] barcode.csv: CONFLICTING mapping for barcode {barcode}: "
                              f"row {prev_row} -> {prev_sample}, row {row_no} -> {sample}. "
                              f"Current policy (last-wins): reads will be assigned to {sample}; "
                              f"{prev_sample} loses this barcode silently. Fix the table unless "
                              f"this reassignment is intended.", file=sys.stderr)
                seen[barcode] = (row_no, sample)
                barcode_map[barcode] = sample
    if not barcode_map:
        raise ValueError(f"No valid barcode entries found in {path}")
    return barcode_map


def read_primer_csv(path: str, max_mismatch: int):
    primer_records = []
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"gene", "forward", "reverse"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"{path} must contain columns: gene,forward,reverse")
        for row in reader:
            gene = row["gene"].strip()
            forward = row["forward"].strip().upper()
            reverse = row["reverse"].strip().upper()
            if not gene or not forward:
                continue
            fpat = re.compile(rf"({forward}){{e<={max_mismatch}}}", re.BESTMATCH)
            rpat = re.compile(rf"({reverse}){{e<={max_mismatch}}}", re.BESTMATCH) if reverse else None
            primer_records.append({
                "gene": gene,
                "forward_pattern": fpat,
                "reverse_pattern": rpat,
                "window_len": max(len(forward), len(reverse), 50),
            })
    return primer_records


def detect_flash_tool(user_choice: Optional[str] = None) -> str:
    candidates = [user_choice] if user_choice else ["flash2", "flash"]
    for candidate in candidates:
        if candidate and shutil.which(candidate):
            return candidate
    raise RuntimeError("FLASH executable not found.")


def run_flash(r1: str, r2: str, outdir: Path, flash_tool: Optional[str]) -> Path:
    tool = detect_flash_tool(flash_tool)
    cmd = [tool, r1, r2, "-d", str(outdir), "-o", "out"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    log_path = outdir / "logs" / "flash.log"
    with open(log_path, "w") as log:
        log.write("COMMAND:\n" + " ".join(cmd) + "\n\n")
        log.write("STDOUT:\n" + result.stdout + "\nSTDERR:\n" + result.stderr + "\n")
    if result.returncode != 0:
        raise RuntimeError(f"FLASH failed. See log: {log_path}")
    merged = outdir / "out.extendedFrags.fastq"
    if not merged.exists():
        raise FileNotFoundError(f"Merged file not found: {merged}")
    return merged


def normalize_input_files(inputs: List[str], outdir: Path, flash_tool: Optional[str]) -> Path:
    if len(inputs) == 1:
        return Path(inputs[0])
    if len(inputs) == 2:
        return run_flash(inputs[0], inputs[1], outdir, flash_tool)
    raise ValueError("Provide either one merged FASTQ or two paired-end FASTQ files.")


def chunk_barcode(seq: str, barcode_len: int, repeat: int) -> List[str]:
    return [seq[i * barcode_len:(i + 1) * barcode_len] for i in range(repeat)]


def barcode_repeat_is_valid(barcode_seq: str, barcode_len: int, repeat: int) -> bool:
    parts = chunk_barcode(barcode_seq, barcode_len, repeat)
    return len(parts) > 0 and all(part == parts[0] for part in parts)


def assign_primer(record: SeqRecord, primer_records, barcode_full_len: int, adapter_len: int, extra: int = 8):
    seq = str(record.seq).upper()
    expected_start = barcode_full_len + adapter_len
    for pr in primer_records:
        left = max(0, expected_start - extra)
        right = expected_start + pr["window_len"] + extra
        window = seq[left:right]
        match = re.search(pr["forward_pattern"], window)
        if match is not None:
            return pr["gene"], left + match.start()
    return None, None


def assign_barcode_from_prefix(
    record: SeqRecord,
    barcode_map: Dict[str, str],
    barcode_len: int,
    repeat: int,
    strict: bool,
    primer_start: int,
    adapter_len: int,
):
    barcode_full_len = barcode_len * repeat
    expected_prefix_end = barcode_full_len + adapter_len

    if primer_start < expected_prefix_end:
        if primer_start < adapter_len:
            return None, None, "barcode_missing"
        return None, None, "barcode_incomplete"

    prefix_barcode = str(record.seq[:barcode_full_len]).upper()
    if len(prefix_barcode) < barcode_full_len:
        return None, None, "barcode_incomplete"

    if repeat > 1 and not barcode_repeat_is_valid(prefix_barcode, barcode_len, repeat):
        return None, prefix_barcode, "barcode_mode_wrong"

    if prefix_barcode not in barcode_map:
        return None, prefix_barcode, "barcode_not_in_table"

    if strict:
        tail_bc_rc = str(record.seq[-barcode_full_len:].reverse_complement()).upper()
        if tail_bc_rc != prefix_barcode:
            return None, prefix_barcode, "head_tail_barcode_unequal"
        if repeat > 1 and not barcode_repeat_is_valid(tail_bc_rc, barcode_len, repeat):
            return None, prefix_barcode, "tail_barcode_mode_wrong"

    return barcode_map[prefix_barcode], prefix_barcode, None


def write_record_append(path: Path, record: SeqRecord, fmt: str = "fastq") -> None:
    with open(path, "a") as handle:
        SeqIO.write(record, handle, fmt)


def safe_id(text: Optional[str], default: str = "UNKNOWN") -> str:
    return default if not text else text.replace(" ", "_")


def main() -> None:
    args = parse_args()

    try:
        settings = resolve_settings(args)
    except ConfigError as exc:
        raise SystemExit(f"[CONFIG ERROR] {exc}")
    if args.config:
        print(f"[INFO] Using configuration file: {args.config}", file=sys.stderr)
    print("[INFO] divide settings (value <- cli|config|code-default): " + "; ".join(
        f"{k}={settings[k]} <- {settings['origin_' + k]}" for k in CONFIG_KEYS
    ), file=sys.stderr)

    adapter = settings["adapter"]
    barcode_mode = settings["barcode_mode"]
    strict = settings["strict_barcode"]
    barcode_required = settings["barcode_required"]
    max_mismatch = settings["max_primer_mismatch"]
    search_window_extra = settings["search_window_extra"]

    final_outdir = Path(args.output)

    # R1-WP01: validate identifier tables BEFORE prepare_output_dir() and
    # before ANY output directory/file is created (zero-change refusal).
    # R1-BC01: validation additionally runs BEFORE the loaders, so raw
    # identifier validation precedes any identifier normalization (the loaders
    # strip sample/gene); for validated identifiers the loader-side strip() is
    # a no-op and processing results for valid inputs are unchanged. The
    # validation module reads the same tables through its own parser so the
    # policy lives in exactly one place (scripts/validate_identifier.py).
    table_errors = vid.validate_tables(args.barcode_file, args.primer_file)
    if table_errors:
        for e in table_errors:
            print(f"[IDENTIFIER ERROR] {e}", file=sys.stderr)
        raise SystemExit(
            f"[IDENTIFIER ERROR] {len(table_errors)} identifier validation problem(s) "
            f"in the input tables; input rejected, no output was created.")
    barcode_map = read_barcode_csv(args.barcode_file)
    primer_records = read_primer_csv(args.primer_file, max_mismatch)

    staging = prepare_output_dir(final_outdir, force=args.force)
    outdir = staging if staging is not None else final_outdir

    barcode_len, repeat = parse_mode(barcode_mode)
    barcode_full_len = barcode_len * repeat

    merged_path = normalize_input_files(args.input, outdir, args.flash_tool)

    wrong_barcode_path = outdir / "wrong" / "barcode_wrong.fastq"
    wrong_primer_path = outdir / "wrong" / "primer_wrong.fastq"

    stats = Counter()
    primer_counts = Counter()
    barcode_counts = Counter()
    barcode_seq_counts = Counter()

    with open_text_auto(str(merged_path)) as handle:
        for record in SeqIO.parse(handle, "fastq"):
            stats["total_reads"] += 1

            gene, primer_start = assign_primer(
                record, primer_records, barcode_full_len, adapter, search_window_extra
            )
            if gene is None:
                stats["primer_not_found"] += 1
                write_record_append(wrong_primer_path, record)
                continue

            stats["primer_pass"] += 1
            primer_counts[gene] += 1

            sample, barcode_seq, barcode_error = assign_barcode_from_prefix(
                record=record,
                barcode_map=barcode_map,
                barcode_len=barcode_len,
                repeat=repeat,
                strict=strict,
                primer_start=primer_start,
                adapter_len=adapter,
            )

            if barcode_error is None:
                stats["barcode_valid"] += 1
                barcode_counts[sample] += 1
                barcode_seq_counts[barcode_seq] += 1

                rec1 = record[:]
                rec1.id = f"{sample}-{rec1.id}"
                rec1.description = ""
                write_record_append(outdir / "BARCODE" / f"{sample}.fastq", rec1)

                rec2 = record[:]
                rec2.id = f"{gene}-{rec2.id}"
                rec2.description = ""
                write_record_append(outdir / "GENE" / f"{gene}.fastq", rec2)

                rec3 = record[:]
                rec3.id = f"{gene}-{sample}-{rec3.id}"
                rec3.description = ""
                write_record_append(outdir / "BARCODE-GENE" / f"{sample}-{gene}.fastq", rec3)
                continue

            stats[barcode_error] += 1
            if barcode_required:
                write_record_append(wrong_barcode_path, record)
                continue

            if barcode_error in {"barcode_missing", "barcode_incomplete", "barcode_mode_wrong", "barcode_not_in_table"}:
                rec = record[:]
                rec.id = f"{gene}-UNASSIGNED-{safe_id(barcode_error)}-{rec.id}"
                rec.description = ""
                write_record_append(outdir / "BARCODE-MISSING-GENE" / f"UNASSIGNED-{gene}.fastq", rec)
            else:
                write_record_append(wrong_barcode_path, record)

    with open(outdir / "divide_summary.tsv", "w") as out:
        out.write("metric\tvalue\n")
        for key in [
            "total_reads",
            "primer_pass",
            "primer_not_found",
            "barcode_valid",
            "barcode_missing",
            "barcode_incomplete",
            "barcode_mode_wrong",
            "barcode_not_in_table",
            "head_tail_barcode_unequal",
            "tail_barcode_mode_wrong",
        ]:
            out.write(f"{key}\t{stats.get(key, 0)}\n")

    with open(outdir / "barcode_info.tsv", "w") as out:
        out.write("sample\treads\n")
        for sample, n in sorted(barcode_counts.items()):
            out.write(f"{sample}\t{n}\n")

    with open(outdir / "barcode_sequence_info.tsv", "w") as out:
        out.write("barcode\treads\n")
        for bc, n in sorted(barcode_seq_counts.items(), key=lambda x: (-x[1], x[0])):
            out.write(f"{bc}\t{n}\n")

    with open(outdir / "primer_info.tsv", "w") as out:
        out.write("gene\treads\n")
        for gene, n in sorted(primer_counts.items()):
            out.write(f"{gene}\t{n}\n")

    # A1-R1: ownership manifest only ever written after a FULLY successful run
    # (interrupted runs leave no manifest -> a later --force refuses instead of
    # assuming ownership of an incomplete tree).
    write_ownership_manifest(outdir)
    if staging is not None:
        finalize_replacement(final_outdir, staging)
    print(f"Finished. Results written to: {final_outdir}", file=sys.stderr)
    print(f"Summary: {final_outdir / 'divide_summary.tsv'}", file=sys.stderr)


if __name__ == "__main__":
    main()
