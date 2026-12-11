#!/usr/bin/env python3
from __future__ import annotations
import argparse
from pathlib import Path
import yaml
from Bio import SeqIO

def parse_args():
    p = argparse.ArgumentParser(description="Flag suspicious consensus sequences for manual review.")
    p.add_argument("--input-dir", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--min-length", type=int, default=None)
    p.add_argument("--max-n-frac", type=float, default=None)
    p.add_argument("--config", default=None)
    return p.parse_args()

def load_config(path):
    # WP02: friendly, fatal config errors (same posture as divide's ConfigError);
    # parsing semantics unchanged.
    if not path:
        return {}
    try:
        with open(path) as fh:
            cfg = yaml.safe_load(fh) or {}
    except Exception as exc:
        raise SystemExit(f"[CONFIG ERROR] cannot read --config {path}: {exc}")
    if not isinstance(cfg, dict):
        raise SystemExit(f"[CONFIG ERROR] --config must contain a YAML mapping at top level: {path}")
    return cfg

def main():
    args = parse_args()
    cfg = load_config(args.config)
    ccfg = cfg.get("curation", {})
    min_length = args.min_length if args.min_length is not None else ccfg.get("min_length", 80)
    max_n_frac = args.max_n_frac if args.max_n_frac is not None else ccfg.get("max_n_fraction", 0.05)
    input_dir = Path(args.input_dir)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rows = ["file\trecord_id\tlength\tn_frac\tflags"]
    files = sorted(input_dir.glob("*.top.fasta"))
    if not files:
        raise FileNotFoundError(f"No *.top.fasta files found in {input_dir}")
    for fa in files:
        for rec in SeqIO.parse(fa, "fasta"):
            seq = str(rec.seq).upper()
            length = len(seq)
            n_frac = (seq.count("N") / length) if length > 0 else 1.0
            flags = []
            if length < min_length: flags.append("short")
            if n_frac > max_n_frac: flags.append("too_many_N")
            if seq.startswith("N") or seq.endswith("N"): flags.append("edge_N")
            if "-" in seq: flags.append("contains_gap")
            if not flags: flags.append("pass")
            rows.append(f"{fa.name}\t{rec.id}\t{length}\t{n_frac:.4f}\t{','.join(flags)}")
    with open(outdir / "curation_flags.tsv", "w") as out:
        out.write("\n".join(rows) + "\n")
    print(f"Curation flag report written to: {outdir / 'curation_flags.tsv'}")

if __name__ == "__main__":
    main()
