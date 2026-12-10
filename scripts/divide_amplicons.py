#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import gzip
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import regex as re
from Bio import SeqIO
from Bio.SeqRecord import SeqRecord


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
KNOWN_DIVIDE_OUTPUTS = {
    "BARCODE", "GENE", "BARCODE-GENE", "BARCODE-MISSING-GENE", "wrong", "logs",
    "divide_summary.tsv", "barcode_info.tsv", "barcode_sequence_info.tsv", "primer_info.tsv",
}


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
    parser.add_argument("--force", action="store_true", help="Explicitly replace a previous divide output tree inside an existing --output directory. Only files created by a previous divide run are ever removed; the run aborts (and lists them) if any other file is present. Never removes anything silently.")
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
    """A1 output-directory policy (candidate B+: refuse by default, explicit --force).

    - directory absent          -> create (unchanged behavior)
    - directory exists, empty   -> adopt it (fixes orchestrator re-runs: run_pipeline.sh
                                   pre-creates <outdir>/divided before invoking this step)
    - directory exists, not empty:
        without --force         -> fatal, actionable message; NOTHING is touched
        with    --force         -> only a closed, known divide-output set is removed and
                                   recreated; any unexpected entry aborts the run and is
                                   listed. Silent deletion of user data is impossible.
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
            "            (this aborts and lists any file not created by a previous divide run).\n"
            "        No files were modified."
        )

    unknown = [e for e in entries if e not in KNOWN_DIVIDE_OUTPUTS]
    if unknown:
        shown = ", ".join(unknown[:10]) + (", ..." if len(unknown) > 10 else "")
        raise SystemExit(
            f"[ERROR] --force refused: {path} contains files not created by divide_amplicons.py:\n"
            f"        {shown}\n"
            "        Nothing was deleted. Remove or move those files yourself, or use a\n"
            "        fresh --output directory.\n"
            "        No files were modified."
        )

    for name in entries:
        target = path / name
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    _create_subdirs(path)
    print(f"[INFO] --force: replaced previous divide output inside {path}", file=sys.stderr)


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

    outdir = Path(args.output)
    prepare_output_dir(outdir, force=args.force)

    barcode_len, repeat = parse_mode(barcode_mode)
    barcode_full_len = barcode_len * repeat

    barcode_map = read_barcode_csv(args.barcode_file)
    primer_records = read_primer_csv(args.primer_file, max_mismatch)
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

    print(f"Finished. Results written to: {outdir}", file=sys.stderr)
    print(f"Summary: {outdir / 'divide_summary.tsv'}", file=sys.stderr)


if __name__ == "__main__":
    main()
